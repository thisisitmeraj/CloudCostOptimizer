from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.subscription_access import require_subscription_access
from app.core.deps import get_current_user
from app.models.user import User
from app.schemas.common import PaginatedResponse, ResponseMeta
from app.schemas.cost import (
    CostRecordResponse,
    CostSummary,
    DailyCostTrend,
    ResourceGroupCost,
    ServiceCost,
    TopResource,
)
from app.services.cost_service import CostService

router = APIRouter(dependencies=[Depends(require_subscription_access)])


@router.get("/summary", response_model=CostSummary)
async def get_cost_summary(
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    _: Annotated[User, Depends(get_current_user)],
    subscription_id: UUID | None = None,
):
    return await CostService(db).get_summary(subscription_id)


@router.get("/by-service", response_model=list[ServiceCost])
async def get_costs_by_service(
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    _: Annotated[User, Depends(get_current_user)],
    subscription_id: UUID | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
):
    return await CostService(db).get_by_service(subscription_id, start_date, end_date)


@router.get("/by-resource-group", response_model=list[ResourceGroupCost])
async def get_costs_by_resource_group(
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    _: Annotated[User, Depends(get_current_user)],
    subscription_id: UUID | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
):
    return await CostService(db).get_by_resource_group(subscription_id, start_date, end_date)


@router.get("/daily-trend", response_model=list[DailyCostTrend])
async def get_daily_trend(
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    _: Annotated[User, Depends(get_current_user)],
    subscription_id: UUID | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
):
    return await CostService(db).get_daily_trend(subscription_id, start_date, end_date)


@router.get("/top-resources", response_model=list[TopResource])
async def get_top_resources(
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    _: Annotated[User, Depends(get_current_user)],
    subscription_id: UUID | None = None,
    limit: int = Query(default=10, ge=1, le=50),
    start_date: date | None = None,
    end_date: date | None = None,
):
    return await CostService(db).get_top_resources(subscription_id, limit, start_date, end_date)


@router.get("/records", response_model=PaginatedResponse[CostRecordResponse])
async def get_cost_records(
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    _: Annotated[User, Depends(get_current_user)],
    subscription_id: UUID | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    records, total = await CostService(db).get_records(
        subscription_id, start_date, end_date, page, page_size
    )
    return PaginatedResponse(
        data=records,
        meta=ResponseMeta(page=page, page_size=page_size, total=total),
    )
