"""Approval-first offline optimization workflows. No Azure mutation endpoints."""
import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.core.limits import analysis_rate_limit
from app.core.subscription_access import require_subscription_access
from app.models.cost import CostRecord
from app.models.optimization_action import ActionStatus, OptimizationAction
from app.models.resource import ResourceInventory
from app.models.user import User, UserRole
from app.models.workflow import AgentOutput, WorkflowApproval, WorkflowCheckpoint, WorkflowEvent, WorkflowRun
from app.services.agent_workflow import GOALS, digest, execute_workflow
from app.services.llm_provider import ProviderError, SECRET_PATTERN, build_provider

router = APIRouter(dependencies=[Depends(require_subscription_access)])


class RunCreate(BaseModel):
    subscription_id: UUID
    goal: Literal["investigate_spending", "reduce_monthly_cost", "prevent_budget_breach", "low_risk_savings"] | None = None
    goal_text: str | None = Field(default=None, min_length=1, max_length=500)
    reasoning_mode: Literal["deterministic", "llm_assisted"] = "deterministic"
    idempotency_key: str | None = Field(default=None, max_length=100)


class ApprovalInput(BaseModel):
    plan_version: int


class RejectInput(BaseModel):
    reason: str = Field(min_length=1, max_length=250)


class RevisionInput(BaseModel):
    goal: Literal["investigate_spending", "reduce_monthly_cost", "prevent_budget_breach", "low_risk_savings"]


class ExecuteInput(BaseModel):
    approval_id: UUID


def approval_is_valid(run: WorkflowRun, approval: WorkflowApproval | None,
                      user_id: UUID, now: datetime) -> bool:
    proposals = run.plan_json.get("proposals", [])
    return bool(run.status == "approved" and approval is not None and proposals
                and approval.run_id == run.id and approval.approved_by == user_id
                and approval.plan_version == run.plan_version
                and approval.plan_digest == digest(run.plan_json)
                and approval.action_digest == digest(proposals[0])
                and approval.expires_at > now and approval.consumed_at is None
                and approval.decision == "approved")


def classify_goal(text: str) -> str:
    """Bounded offline interpretation; unsupported requests cannot become actions."""
    words = text.casefold()
    if any(term in words for term in ("budget", "breach", "limit", "overspend")):
        return "prevent_budget_breach"
    if any(term in words for term in ("anomaly", "unexpected", "spike", "investigat", "why")):
        return "investigate_spending"
    if any(term in words for term in ("low risk", "safe", "conservative")):
        return "low_risk_savings"
    if any(term in words for term in ("reduce", "save", "saving", "optim", "lower", "cut")):
        return "reduce_monthly_cost"
    raise HTTPException(422, "Goal is unsupported; choose one of the four supported goals")


async def _run(db: AsyncSession, run_id: UUID, subscription_id: UUID) -> WorkflowRun:
    run = await db.get(WorkflowRun, run_id, with_for_update=True)
    if run is None or run.subscription_id != subscription_id:
        raise HTTPException(404, "Workflow not found")
    return run


@router.post("", status_code=201)
async def create(data: RunCreate, db: Annotated[AsyncSession, Depends(get_db, scope="function")],
                 user: Annotated[User, Depends(require_roles(UserRole.ADMIN, UserRole.CLOUD_ENGINEER))]):
    if data.goal_text and SECRET_PATTERN.search(data.goal_text):
        raise HTTPException(422, "Goal text contains credential-like content")
    goal = classify_goal(data.goal_text) if data.goal_text else data.goal
    if goal is None:
        raise HTTPException(422, "A goal or goal_text is required")
    key = data.idempotency_key or str(uuid4())
    metadata = {"requested_mode": data.reasoning_mode, "goal_text": data.goal_text or ""}
    run = await db.scalar(insert(WorkflowRun).values(
        subscription_id=data.subscription_id, created_by=user.id, goal=goal,
        status="queued", stage="queued", plan_version=1, plan_json=metadata, idempotency_key=key,
    ).on_conflict_do_nothing(constraint="uq_workflow_run_idempotency").returning(WorkflowRun))
    if run is not None:
        db.add(WorkflowEvent(run_id=run.id, kind="queued", detail_json={"goal": goal, "requested_mode": data.reasoning_mode}))
        return run
    existing = await db.scalar(select(WorkflowRun).where(WorkflowRun.subscription_id == data.subscription_id,
                                                       WorkflowRun.idempotency_key == key))
    if existing:
        if (existing.goal != goal or existing.created_by != user.id
                or existing.plan_json.get("requested_mode", "deterministic") != data.reasoning_mode
                or existing.plan_json.get("goal_text", "") != (data.goal_text or "")):
            raise HTTPException(409, "Idempotency key conflict")
        return existing
    raise HTTPException(409, "Idempotency key conflict")


@router.get("/llm-status")
async def llm_status(subscription_id: UUID):
    try:
        configured = build_provider() is not None
    except ProviderError:
        configured = False
    return {"configured": configured, "available": configured,
            "reasoning_mode": "llm_assisted" if configured else "deterministic",
            "connectivity_verified": False}


@router.get("")
async def list_runs(subscription_id: UUID, db: Annotated[AsyncSession, Depends(get_db, scope="function")]):
    return (await db.scalars(select(WorkflowRun).where(WorkflowRun.subscription_id == subscription_id)
                             .order_by(WorkflowRun.created_at.desc()).limit(100))).all()


@router.get("/{run_id}")
async def detail(run_id: UUID, subscription_id: UUID, db: Annotated[AsyncSession, Depends(get_db, scope="function")]):
    run = await _run(db, run_id, subscription_id)
    outputs = (await db.scalars(select(AgentOutput).where(AgentOutput.run_id == run_id)
                                .order_by(AgentOutput.started_at))).all()
    events = (await db.scalars(select(WorkflowEvent).where(WorkflowEvent.run_id == run_id)
                               .order_by(WorkflowEvent.created_at))).all()
    checkpoints = (await db.scalars(select(WorkflowCheckpoint).where(WorkflowCheckpoint.run_id == run_id))).all()
    approvals = (await db.scalars(select(WorkflowApproval).where(WorkflowApproval.run_id == run_id))).all()
    return {"run": run, "outputs": outputs, "events": events, "checkpoints": checkpoints,
            "approvals": approvals, "source": run.plan_json.get("reasoning", {}).get("mode", "deterministic")}


@router.post("/{run_id}/start", dependencies=[Depends(analysis_rate_limit)])
async def start(run_id: UUID, subscription_id: UUID, db: Annotated[AsyncSession, Depends(get_db, scope="function")],
                _: Annotated[User, Depends(require_roles(UserRole.ADMIN, UserRole.CLOUD_ENGINEER))]):
    run = await _run(db, run_id, subscription_id)
    if run.status not in ("queued", "interrupted", "failed", "running"):
        raise HTTPException(409, "Workflow is not restartable")
    await db.commit()
    if not await execute_workflow(run_id):
        raise HTTPException(409, "Workflow is already active or no longer restartable")
    await db.refresh(run)
    return run


@router.post("/{run_id}/approve")
async def approve(run_id: UUID, subscription_id: UUID, data: ApprovalInput,
                  db: Annotated[AsyncSession, Depends(get_db, scope="function")],
                  user: Annotated[User, Depends(require_roles(UserRole.ADMIN, UserRole.CLOUD_ENGINEER))]):
    run = await _run(db, run_id, subscription_id)
    if run.status != "awaiting_approval" or run.plan_version != data.plan_version:
        raise HTTPException(409, "Stale or unavailable plan")
    proposals = run.plan_json.get("proposals", [])
    if not proposals:
        raise HTTPException(409, "No action to approve")
    action_digest = digest(proposals[0])
    existing = await db.scalar(select(WorkflowApproval).where(WorkflowApproval.run_id == run.id,
        WorkflowApproval.plan_version == run.plan_version, WorkflowApproval.action_digest == action_digest))
    if existing:
        raise HTTPException(409, "Plan was already decided")
    approval = WorkflowApproval(run_id=run.id, plan_version=run.plan_version,
        plan_digest=digest(run.plan_json), action_digest=action_digest,
        approved_by=user.id, expires_at=datetime.now(timezone.utc) + timedelta(minutes=15), decision="approved")
    db.add(approval)
    await db.flush()
    run.status = "approved"
    db.add(WorkflowEvent(run_id=run.id, kind="approved", detail_json={"approval_id": str(approval.id)}))
    await db.flush()
    return approval


@router.post("/{run_id}/reject")
async def reject(run_id: UUID, subscription_id: UUID, data: RejectInput,
                 db: Annotated[AsyncSession, Depends(get_db, scope="function")],
                 _: Annotated[User, Depends(require_roles(UserRole.ADMIN, UserRole.CLOUD_ENGINEER))]):
    run = await _run(db, run_id, subscription_id)
    if run.status != "awaiting_approval":
        raise HTTPException(409, "Plan is not awaiting approval")
    run.status = "rejected"
    db.add(WorkflowEvent(run_id=run.id, kind="rejected", detail_json={"reason": data.reason}))
    return run


@router.post("/{run_id}/revise")
async def revise(run_id: UUID, subscription_id: UUID, data: RevisionInput,
                 db: Annotated[AsyncSession, Depends(get_db, scope="function")],
                 _: Annotated[User, Depends(require_roles(UserRole.ADMIN, UserRole.CLOUD_ENGINEER))]):
    run = await _run(db, run_id, subscription_id)
    if run.status not in ("awaiting_approval", "rejected", "failed", "approved"):
        raise HTTPException(409, "Plan cannot be revised")
    run.goal = data.goal
    run.plan_version += 1
    run.plan_json = {"requested_mode": run.plan_json.get("requested_mode", "deterministic"), "goal_text": ""}
    run.status = "queued"
    db.add(WorkflowEvent(run_id=run.id, kind="revised", detail_json={"version": run.plan_version}))
    return run


@router.post("/{run_id}/execute")
async def execute_simulation(run_id: UUID, subscription_id: UUID, data: ExecuteInput,
                             db: Annotated[AsyncSession, Depends(get_db, scope="function")],
                             user: Annotated[User, Depends(require_roles(UserRole.ADMIN, UserRole.CLOUD_ENGINEER))]):
    run = await _run(db, run_id, subscription_id)
    approval = await db.get(WorkflowApproval, data.approval_id, with_for_update=True)
    now = datetime.now(timezone.utc)
    if not approval_is_valid(run, approval, user.id, now):
        raise HTTPException(409, "Approval is invalid, expired, changed or consumed")
    proposal = run.plan_json["proposals"][0]
    resource = await db.get(ResourceInventory, UUID(proposal["resource_id"]))
    if resource is None or resource.subscription_id != subscription_id:
        raise HTTPException(409, "Approved resource changed")
    currency = await db.scalar(select(CostRecord.currency).where(CostRecord.subscription_id == subscription_id,
        CostRecord.resource_id == resource.azure_resource_id).order_by(CostRecord.usage_date.desc()).limit(1))
    if not currency:
        raise HTTPException(409, "Observed resource currency is required")
    action = OptimizationAction(subscription_id=subscription_id, resource_id=resource.id,
        scenario=proposal["action"], status=ActionStatus.APPROVED,
        projected_savings=Decimal(str(proposal["expected"])), currency=currency,
        approved_at=now)
    db.add(action)
    await db.flush()
    approval.consumed_at = now
    run.status = "simulated"
    db.add(WorkflowEvent(run_id=run.id, kind="simulated_execution",
        detail_json={"action_id": str(action.id), "real_cloud_mutation": False,
                     "observed_savings": None}))
    await db.flush()
    return {"status": "simulated", "action_id": action.id, "real_cloud_mutation": False,
            "observed_savings": None}
