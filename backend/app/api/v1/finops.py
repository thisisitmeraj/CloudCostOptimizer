"""Subscription-scoped, read-only M5 analysis and local action tracking."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import require_roles
from app.core.subscription_access import require_subscription_access
from app.models.budget import Budget, BudgetPeriod
from app.models.cost import CostRecord
from app.models.optimization_action import ActionStatus, OptimizationAction
from app.models.resource import ResourceInventory, ResourceMetric
from app.models.user import User, UserRole
from app.services.finops_m5 import Scenario, assess_waste, budget_prediction, observed_savings, rank_scenarios, simulate
from app.services.forecast_service import ForecastService

router = APIRouter(dependencies=[Depends(require_subscription_access)])


@router.get("/resources")
async def resources(subscription_id: UUID, db: Annotated[AsyncSession, Depends(get_db, scope="function")]):
    rows = (await db.scalars(select(ResourceInventory).where(ResourceInventory.subscription_id == subscription_id))).all()
    return [{"id": row.id, "name": row.resource_name, "monthly_cost": row.monthly_cost} for row in rows]


class SimulationRequest(BaseModel):
    subscription_id: UUID
    resource_id: UUID
    action: Literal["shutdown", "resize", "schedule", "remove"]
    reduction_fraction: Decimal = Field(ge=0, le=1)
    confidence: Decimal = Field(ge=0, le=1)
    operational_risk: Literal["low", "medium", "high"]
    effort: Literal["low", "medium", "high"]


async def _scenario(db: AsyncSession, data: SimulationRequest) -> Scenario:
    resource = await db.get(ResourceInventory, data.resource_id)
    if resource is None or resource.subscription_id != data.subscription_id:
        raise HTTPException(404, "Resource not found in subscription")
    return Scenario(str(resource.id), data.action, resource.monthly_cost or Decimal(0),
                    data.reduction_fraction, data.confidence, data.operational_risk, data.effort)


@router.post("/simulate")
async def simulate_cost(data: SimulationRequest, db: Annotated[AsyncSession, Depends(get_db, scope="function")]):
    try:
        return simulate(await _scenario(db, data))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/rank")
async def rank(data: list[SimulationRequest], subscription_id: UUID,
               db: Annotated[AsyncSession, Depends(get_db, scope="function")]):
    if len(data) > 100 or any(item.subscription_id != subscription_id for item in data):
        raise HTTPException(422, "Use one subscription and at most 100 scenarios")
    try:
        return rank_scenarios([await _scenario(db, item) for item in data])
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/waste-evidence")
async def waste_evidence(subscription_id: UUID, db: Annotated[AsyncSession, Depends(get_db, scope="function")]):
    resources = (await db.scalars(select(ResourceInventory).where(ResourceInventory.subscription_id == subscription_id))).all()
    latest_metrics = (await db.scalars(
        select(ResourceMetric).join(ResourceInventory, ResourceMetric.resource_id == ResourceInventory.id)
        .where(ResourceInventory.subscription_id == subscription_id, ResourceMetric.metric_name == "cpu_percent")
        .distinct(ResourceMetric.resource_id)
        .order_by(ResourceMetric.resource_id, ResourceMetric.collected_at.desc())
    )).all() if resources else []
    metrics_by_resource = {metric.resource_id: metric for metric in latest_metrics}
    results = []
    for resource in resources:
        metric = metrics_by_resource.get(resource.id)
        attached = resource.metadata_.get("managed_by") if resource.metadata_ and resource.resource_type == "Microsoft.Compute/disks" else None
        unattached = attached == "" if resource.resource_type == "Microsoft.Compute/disks" and attached is not None else None
        assessment = assess_waste(unattached=unattached,
                                  utilization=float(metric.metric_value) if metric else None,
                                  utilization_days=metric.period_days if metric else 0)
        results.append({"resource_id": resource.id, "level": assessment.level,
                        "reasons": assessment.reasons, "source": "observed_inventory_and_metrics"})
    return results


@router.get("/budget-outlook")
async def budget_outlook(subscription_id: UUID, db: Annotated[AsyncSession, Depends(get_db, scope="function")]):
    today = date.today()
    budgets = (await db.scalars(select(Budget).where(Budget.subscription_id == subscription_id))).all()
    if not budgets:
        return []
    forecast = await ForecastService(db).evaluate(subscription_id, 30)
    result = []
    for budget in budgets:
        if budget.period == BudgetPeriod.MONTHLY:
            start = today.replace(day=1)
            end = (start + timedelta(days=32)).replace(day=1) - timedelta(days=1)
        elif budget.period == BudgetPeriod.QUARTERLY:
            start = date(today.year, ((today.month - 1) // 3) * 3 + 1, 1)
            end = (start + timedelta(days=100)).replace(day=1) - timedelta(days=1)
        else:
            start, end = date(today.year, 1, 1), date(today.year, 12, 31)
        spent = await db.scalar(select(func.coalesce(func.sum(CostRecord.amount), 0)).where(
            CostRecord.subscription_id == subscription_id, CostRecord.usage_date.between(start, today)))
        prediction = budget_prediction(as_of=today, period_end=end, budget=budget.amount,
            spent=Decimal(spent), daily_expected=Decimal(str(forecast.predicted / 30)) if forecast else None,
            daily_lower=Decimal(str(forecast.lower / 30)) if forecast else None,
            daily_upper=Decimal(str(forecast.upper / 30)) if forecast else None)
        result.append({"budget_id": budget.id, "name": budget.name, "amount": budget.amount,
                       "spent": spent, **prediction})
    return result


class ActionCreate(BaseModel):
    subscription_id: UUID
    resource_id: UUID
    scenario: Literal["shutdown", "resize", "schedule", "remove"]
    projected_savings: Decimal = Field(ge=0)
    currency: str = Field(min_length=3, max_length=3)


@router.get("/actions")
async def actions(subscription_id: UUID, db: Annotated[AsyncSession, Depends(get_db, scope="function")]):
    return (await db.scalars(select(OptimizationAction).where(OptimizationAction.subscription_id == subscription_id))).all()


@router.post("/actions", status_code=201)
async def propose(data: ActionCreate, db: Annotated[AsyncSession, Depends(get_db, scope="function")],
                  _: Annotated[User, Depends(require_roles(UserRole.ADMIN, UserRole.CLOUD_ENGINEER))]):
    resource = await db.get(ResourceInventory, data.resource_id)
    if resource is None or resource.subscription_id != data.subscription_id:
        raise HTTPException(404, "Resource not found in subscription")
    action = OptimizationAction(**data.model_dump())
    db.add(action)
    await db.flush()
    return action


@router.patch("/actions/{action_id}")
async def advance(action_id: UUID, subscription_id: UUID, status: ActionStatus,
                  db: Annotated[AsyncSession, Depends(get_db, scope="function")],
                  _: Annotated[User, Depends(require_roles(UserRole.ADMIN, UserRole.CLOUD_ENGINEER))]):
    action = await db.get(OptimizationAction, action_id)
    if action is None or action.subscription_id != subscription_id:
        raise HTTPException(404, "Action not found")
    next_status = {ActionStatus.PROPOSED: ActionStatus.APPROVED,
                   ActionStatus.APPROVED: ActionStatus.IMPLEMENTED,
                   ActionStatus.IMPLEMENTED: ActionStatus.VERIFIED}
    if next_status.get(action.status) != status:
        raise HTTPException(409, "Invalid action transition")
    now = datetime.now(timezone.utc)
    if status == ActionStatus.VERIFIED:
        resource = await db.get(ResourceInventory, action.resource_id)
        day = action.implemented_at.date()
        start = day - timedelta(days=30)
        end = day + timedelta(days=29)
        rows = (await db.execute(select(CostRecord.usage_date, func.sum(CostRecord.amount)).where(
            CostRecord.subscription_id == subscription_id, CostRecord.resource_id == resource.azure_resource_id,
            CostRecord.usage_date.between(start, end)).group_by(CostRecord.usage_date))).all()
        costs = {d: Decimal(v) for d, v in rows}
        before = [costs[start + timedelta(days=i)] for i in range(30) if start + timedelta(days=i) in costs]
        after = [costs[day + timedelta(days=i)] for i in range(30) if day + timedelta(days=i) in costs]
        if len(before) != 30 or len(after) != 30:
            raise HTTPException(409, "Complete equivalent observed periods are required")
        action.observed_savings = observed_savings(before, after)
    action.status = status
    setattr(action, f"{status.value}_at", now)
    await db.flush()
    return action
