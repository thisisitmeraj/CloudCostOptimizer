from datetime import date, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.subscription_access import require_subscription_access
from app.models.cost import CostRecord
from app.models.subscription import AzureSubscription
from app.services.attribution_service import cost_attribution
from app.services.anomaly_service import detect_seasonal_residuals

router = APIRouter(dependencies=[Depends(require_subscription_access)])


@router.get("/attribution")
async def attribution(subscription_id: UUID, db: Annotated[AsyncSession, Depends(get_db, scope="function")]):
    return await cost_attribution(db, subscription_id)


@router.get("/anomalies")
async def anomalies(
    subscription_id: UUID,
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    days: int = Query(default=90, ge=30, le=365),
):
    sub = await db.get(AzureSubscription, subscription_id)
    end = date.today()
    start = end - timedelta(days=days - 1)
    rows = (await db.execute(select(
        CostRecord.usage_date, func.sum(CostRecord.amount)
    ).where(
        CostRecord.subscription_id == subscription_id,
        CostRecord.usage_date.between(start, end),
    ).group_by(CostRecord.usage_date).order_by(CostRecord.usage_date))).all()
    by_day = {day: float(amount) for day, amount in rows}
    dates = [start + timedelta(days=offset) for offset in range(days)]
    values = [by_day.get(day) for day in dates]
    source = sub.data_source if sub else "unknown"
    findings = detect_seasonal_residuals(dates, values, source=source, threshold=4.0)
    return {
        "subscription_id": subscription_id,
        "source": source,
        "observed_days": len(rows),
        "missing_days": days - len(rows),
        "method": "seasonal_residuals",
        "anomalies": findings,
    }
