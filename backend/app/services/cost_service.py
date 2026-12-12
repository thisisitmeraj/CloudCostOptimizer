from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.cost import CostRecord
from app.schemas.cost import (
    CostSummary,
    DailyCostTrend,
    ResourceGroupCost,
    ServiceCost,
    TopResource,
)


class CostService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_summary(
        self, subscription_id: UUID | None = None
    ) -> CostSummary:
        today = date.today()
        current_start = today.replace(day=1)
        prev_end = current_start - timedelta(days=1)
        prev_start = prev_end.replace(day=1)

        current = await self._sum_period(current_start, today, subscription_id)
        elapsed_days = (today - current_start).days
        comparable_end = min(prev_start + timedelta(days=elapsed_days), prev_end)
        previous = await self._sum_period(prev_start, comparable_end, subscription_id)

        growth = Decimal("0")
        if previous > 0:
            growth = ((current - previous) / previous * 100).quantize(Decimal("0.01"))

        return CostSummary(
            total_monthly_spend=current,
            previous_month_spend=previous,
            growth_percent=growth,
        )

    async def get_by_service(
        self, subscription_id: UUID | None = None, start_date: date | None = None, end_date: date | None = None
    ) -> list[ServiceCost]:
        start, end = self._date_range(start_date, end_date)
        query = (
            select(CostRecord.service_name, func.sum(CostRecord.amount).label("total"))
            .where(CostRecord.usage_date.between(start, end))
            .group_by(CostRecord.service_name)
            .order_by(func.sum(CostRecord.amount).desc())
        )
        if subscription_id:
            query = query.where(CostRecord.subscription_id == subscription_id)

        result = await self.db.execute(query)
        rows = result.all()
        grand_total = sum(r.total for r in rows) or Decimal("1")

        return [
            ServiceCost(
                service_name=row.service_name,
                amount=row.total,
                percentage=(row.total / grand_total * 100).quantize(Decimal("0.01")),
            )
            for row in rows
        ]

    async def get_by_resource_group(
        self, subscription_id: UUID | None = None, start_date: date | None = None, end_date: date | None = None
    ) -> list[ResourceGroupCost]:
        start, end = self._date_range(start_date, end_date)
        query = (
            select(CostRecord.resource_group, func.sum(CostRecord.amount).label("total"))
            .where(CostRecord.usage_date.between(start, end))
            .where(CostRecord.resource_group.isnot(None))
            .group_by(CostRecord.resource_group)
            .order_by(func.sum(CostRecord.amount).desc())
        )
        if subscription_id:
            query = query.where(CostRecord.subscription_id == subscription_id)

        result = await self.db.execute(query)
        rows = result.all()
        grand_total = sum(r.total for r in rows) or Decimal("1")

        return [
            ResourceGroupCost(
                resource_group=row.resource_group,
                amount=row.total,
                percentage=(row.total / grand_total * 100).quantize(Decimal("0.01")),
            )
            for row in rows
        ]

    async def get_daily_trend(
        self, subscription_id: UUID | None = None, start_date: date | None = None, end_date: date | None = None
    ) -> list[DailyCostTrend]:
        start, end = self._date_range(start_date, end_date)
        query = (
            select(CostRecord.usage_date, func.sum(CostRecord.amount).label("total"))
            .where(CostRecord.usage_date.between(start, end))
            .group_by(CostRecord.usage_date)
            .order_by(CostRecord.usage_date)
        )
        if subscription_id:
            query = query.where(CostRecord.subscription_id == subscription_id)

        result = await self.db.execute(query)
        return [DailyCostTrend(date=row.usage_date, amount=row.total) for row in result.all()]

    async def get_top_resources(
        self, subscription_id: UUID | None = None, limit: int = 10,
        start_date: date | None = None, end_date: date | None = None,
    ) -> list[TopResource]:
        start, end = self._date_range(start_date, end_date)
        query = (
            select(
                CostRecord.resource_id,
                CostRecord.resource_name,
                CostRecord.service_name,
                CostRecord.resource_group,
                func.sum(CostRecord.amount).label("total"),
            )
            .where(CostRecord.usage_date.between(start, end))
            .where(CostRecord.resource_id.isnot(None))
            .group_by(
                CostRecord.resource_id,
                CostRecord.resource_name,
                CostRecord.service_name,
                CostRecord.resource_group,
            )
            .order_by(func.sum(CostRecord.amount).desc())
            .limit(limit)
        )
        if subscription_id:
            query = query.where(CostRecord.subscription_id == subscription_id)

        result = await self.db.execute(query)
        return [
            TopResource(
                resource_id=row.resource_id,
                resource_name=row.resource_name,
                service_name=row.service_name,
                resource_group=row.resource_group,
                amount=row.total,
            )
            for row in result.all()
        ]

    async def get_records(
        self, subscription_id: UUID | None, start_date: date | None, end_date: date | None,
        page: int, page_size: int,
    ) -> tuple[list[CostRecord], int]:
        start, end = self._date_range(start_date, end_date)
        query = select(CostRecord).where(CostRecord.usage_date.between(start, end))
        count_query = select(func.count()).select_from(CostRecord).where(
            CostRecord.usage_date.between(start, end)
        )

        if subscription_id:
            query = query.where(CostRecord.subscription_id == subscription_id)
            count_query = count_query.where(CostRecord.subscription_id == subscription_id)

        total = (await self.db.execute(count_query)).scalar() or 0
        result = await self.db.execute(
            query.order_by(CostRecord.usage_date.desc()).offset((page - 1) * page_size).limit(page_size)
        )
        return list(result.scalars().all()), total

    async def _sum_period(
        self, start: date, end: date, subscription_id: UUID | None
    ) -> Decimal:
        query = select(func.coalesce(func.sum(CostRecord.amount), 0)).where(
            CostRecord.usage_date.between(start, end)
        )
        if subscription_id:
            query = query.where(CostRecord.subscription_id == subscription_id)
        result = await self.db.execute(query)
        return Decimal(str(result.scalar() or 0))

    def _date_range(self, start_date: date | None, end_date: date | None) -> tuple[date, date]:
        end = end_date or date.today()
        start = start_date or (end - timedelta(days=30))
        return start, end
