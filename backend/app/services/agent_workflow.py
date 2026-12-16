"""Bounded deterministic offline workflow; no cloud mutation or model-generated tool calls."""
import asyncio
import hashlib
import json
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Literal, Protocol
from uuid import UUID

from fastapi.encoders import jsonable_encoder
from sqlalchemy import func, select

from app.core.database import AsyncSessionLocal
from app.models.budget import Budget
from app.models.cost import CostRecord
from app.models.optimization_action import OptimizationAction
from app.models.resource import ResourceInventory
from app.models.workflow import AgentOutput, WorkflowCheckpoint, WorkflowEvent, WorkflowRun
from app.services.attribution_service import cost_attribution
from app.services.finops_m5 import Scenario, rank_scenarios, simulate
from app.services.forecast_service import ForecastService

Goal = Literal["investigate_spending", "reduce_monthly_cost", "prevent_budget_breach", "low_risk_savings"]
GOALS = frozenset(("investigate_spending", "reduce_monthly_cost", "prevent_budget_breach", "low_risk_savings"))
CAPABILITIES = {
    "investigation": frozenset(("cost_attribution",)),
    "forecast": frozenset(("forecast_evaluation",)),
    "optimization": frozenset(("inventory", "simulate", "rank")),
    "risk": frozenset(("budget", "plan_review")),
    "verification": frozenset(("observed_action_status",)),
    "coordinator": frozenset(("compose_plan",)),
}


class OptionalLLMProvider(Protocol):
    async def explain(self, evidence: dict) -> str: ...


@dataclass(frozen=True)
class WorkflowContext:
    run_id: UUID
    subscription_id: UUID
    goal: Goal
    plan_version: int


def digest(value: object) -> str:
    return hashlib.sha256(json.dumps(jsonable_encoder(value), sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


async def _specialist(name: str, context: WorkflowContext) -> dict:
    async with AsyncSessionLocal() as db:
        if name == "investigation":
            attribution = await cost_attribution(db, context.subscription_id)
            return {"evidence": jsonable_encoder(attribution), "inference": None,
                    "capability": "cost_attribution"}
        if name == "forecast":
            result = await ForecastService(db).evaluate(context.subscription_id, 30)
            return {"evidence": jsonable_encoder(result) if result else None,
                    "capability": "forecast_evaluation"}
        if name == "optimization":
            resources = (await db.scalars(select(ResourceInventory).where(
                ResourceInventory.subscription_id == context.subscription_id).limit(100))).all()
            candidates = [Scenario(str(row.id), "schedule", row.monthly_cost or Decimal(0),
                                   Decimal("0.4"), Decimal("0.7"), "medium", "medium")
                          for row in resources if row.monthly_cost and row.monthly_cost > 0]
            return {"proposals": jsonable_encoder(rank_scenarios(candidates)),
                    "capability": "inventory,simulate,rank",
                    "assumptions": "40% schedule reduction, 70% confidence; human review required"}
        if name == "risk":
            budgets = (await db.scalars(select(Budget).where(Budget.subscription_id == context.subscription_id))).all()
            return {"budget_count": len(budgets), "requires_approval": True,
                    "cloud_mutation_allowed": False, "capability": "budget,plan_review"}
        if name == "verification":
            actions = (await db.scalars(select(OptimizationAction).where(
                OptimizationAction.subscription_id == context.subscription_id))).all()
            return {"verified_actions": sum(a.observed_savings is not None for a in actions),
                    "simulated_outcomes_are_verified_savings": False,
                    "capability": "observed_action_status"}
    raise ValueError("Unregistered specialist")


async def _persist(run_id: UUID, agent: str, attempt: int, status: str,
                   output: dict | None, error_code: str | None, started_at: datetime) -> None:
    async with AsyncSessionLocal.begin() as db:
        db.add(AgentOutput(run_id=run_id, agent=agent, attempt=attempt, status=status,
                           output_json=jsonable_encoder(output or {}), error_code=error_code,
                           started_at=started_at, finished_at=datetime.now(timezone.utc)))


async def _run_one(context: WorkflowContext, name: str, semaphore: asyncio.Semaphore,
                   timeout_s: float = 15.0, retries: int = 1) -> dict:
    async with semaphore:
        async with AsyncSessionLocal() as db:
            previous = await db.scalar(select(func.coalesce(func.max(AgentOutput.attempt), 0)).where(
                AgentOutput.run_id == context.run_id, AgentOutput.agent == name))
        for attempt in range(1, retries + 2):
            started = datetime.now(timezone.utc)
            try:
                output = await asyncio.wait_for(_specialist(name, context), timeout=timeout_s)
                await _persist(context.run_id, name, previous + attempt, "completed", output, None, started)
                return output
            except asyncio.CancelledError:
                await _persist(context.run_id, name, previous + attempt, "cancelled", None, "cancelled", started)
                raise
            except (TimeoutError, Exception) as exc:
                code = "timeout" if isinstance(exc, TimeoutError) else "specialist_failed"
                await _persist(context.run_id, name, previous + attempt, "failed", None, code, started)
                if attempt > retries:
                    return {"error": code, "agent": name}
        return {"error": "specialist_failed", "agent": name}


async def execute_workflow(run_id: UUID) -> None:
    async with AsyncSessionLocal.begin() as db:
        run = await db.get(WorkflowRun, run_id, with_for_update=True)
        if run is None or run.status not in ("queued", "interrupted", "failed"):
            return
        run.status = "running"
        context = WorkflowContext(run.id, run.subscription_id, run.goal, run.plan_version)
        db.add(WorkflowEvent(run_id=run.id, kind="started", detail_json={"version": run.plan_version}))
    semaphore = asyncio.Semaphore(3)
    names = ("investigation", "forecast", "optimization")
    try:
        first = await asyncio.gather(*(_run_one(context, name, semaphore) for name in names))
        risk = await _run_one(context, "risk", semaphore)
        verification = await _run_one(context, "verification", semaphore)
        outputs = dict(zip(names, first)) | {"risk": risk, "verification": verification}
        proposals = outputs["optimization"].get("proposals", [])
        plan = {"goal": context.goal, "version": context.plan_version,
                "source": "deterministic_offline", "agents": outputs,
                "proposals": proposals, "estimated_savings": str(sum(
                    (Decimal(str(item["expected"])) for item in proposals), Decimal(0))),
                "approval_required": True, "cloud_mutation_allowed": False}
        async with AsyncSessionLocal.begin() as db:
            run = await db.get(WorkflowRun, run_id, with_for_update=True)
            if run.status != "running":
                return
            run.plan_json = jsonable_encoder(plan)
            run.status = ("failed" if any("error" in value for value in outputs.values()) else
                          "awaiting_approval" if proposals else "completed_no_action")
            run.stage = run.status
            run.updated_at = datetime.now(timezone.utc)
            previous = await db.scalar(select(func.coalesce(func.max(AgentOutput.attempt), 0)).where(
                AgentOutput.run_id == run_id, AgentOutput.agent == "coordinator"))
            db.add(AgentOutput(run_id=run_id, agent="coordinator", attempt=previous + 1,
                               status="completed", output_json=jsonable_encoder(plan),
                               started_at=run.updated_at, finished_at=run.updated_at))
            db.add(WorkflowCheckpoint(run_id=run_id, stage=run.status, snapshot_json=jsonable_encoder(plan)))
            db.add(WorkflowEvent(run_id=run_id, kind=run.status, detail_json={"plan_digest": digest(plan)}))
    except asyncio.CancelledError:
        async with AsyncSessionLocal.begin() as db:
            run = await db.get(WorkflowRun, run_id, with_for_update=True)
            run.status = "interrupted"
            db.add(WorkflowEvent(run_id=run_id, kind="interrupted", detail_json={}))
        raise
