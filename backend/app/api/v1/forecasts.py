from typing import Annotated
from dataclasses import asdict
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.subscription_access import require_subscription_access
from app.core.deps import get_current_user, require_roles
from app.core.limits import analysis_rate_limit
from app.models.forecast import ForecastType
from app.models.user import User, UserRole
from app.models.subscription import AzureSubscription
from app.schemas.common import MessageResponse
from app.schemas.forecast import ForecastResponse
from app.services.forecast_service import ForecastService

router = APIRouter(dependencies=[Depends(require_subscription_access)])


@router.get("/evaluation", dependencies=[Depends(analysis_rate_limit)])
async def get_forecast_evaluation(
    subscription_id: UUID,
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
):
    result = await ForecastService(db).evaluate(subscription_id, horizon=30)
    sub = await db.get(AzureSubscription, subscription_id)
    return {
        "subscription_id": subscription_id,
        "source": sub.data_source if sub else "unknown",
        "evaluation": asdict(result) if result else None,
    }


@router.get("/monthly", response_model=ForecastResponse)
async def get_monthly_forecast(
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    _: Annotated[User, Depends(get_current_user)],
    subscription_id: UUID,
):
    forecast = await ForecastService(db).get_latest(subscription_id, ForecastType.MONTHLY)
    if not forecast:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No forecast available")
    return forecast


@router.get("/quarterly", response_model=ForecastResponse)
async def get_quarterly_forecast(
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    _: Annotated[User, Depends(get_current_user)],
    subscription_id: UUID,
):
    forecast = await ForecastService(db).get_latest(subscription_id, ForecastType.QUARTERLY)
    if not forecast:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No forecast available")
    return forecast


@router.get("/annual", response_model=ForecastResponse)
async def get_annual_forecast(
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    _: Annotated[User, Depends(get_current_user)],
    subscription_id: UUID,
):
    forecast = await ForecastService(db).get_latest(subscription_id, ForecastType.ANNUAL)
    if not forecast:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No forecast available")
    return forecast


@router.post("/generate", response_model=MessageResponse, dependencies=[Depends(analysis_rate_limit)])
async def generate_forecasts(
    subscription_id: UUID,
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    _: Annotated[User, Depends(require_roles(UserRole.ADMIN, UserRole.CLOUD_ENGINEER))],
):
    forecasts = await ForecastService(db).generate_forecasts(subscription_id)
    return MessageResponse(message=f"Generated {len(forecasts)} forecasts")
