from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.recommendation import Recommendation, RecommendationStatus, RecommendationType
from app.models.resource import ResourceInventory
from app.models.waste import WasteFinding, WasteFindingType, WasteStatus
from app.schemas.recommendation import RecommendationSummary


class RecommendationService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def generate_from_waste(self, subscription_id: UUID | None = None) -> int:
        query = (
            select(WasteFinding, ResourceInventory)
            .join(ResourceInventory)
            .where(WasteFinding.status == WasteStatus.OPEN)
        )
        if subscription_id:
            query = query.where(ResourceInventory.subscription_id == subscription_id)

        results = await self.db.execute(query)
        count = 0

        for finding, resource in results.all():
            rec_type, title, desc = self._map_finding_to_recommendation(finding, resource)
            if not rec_type:
                continue

            existing = await self.db.execute(
                select(Recommendation).where(
                    Recommendation.resource_id == resource.id,
                    Recommendation.recommendation_type == rec_type,
                    Recommendation.status == RecommendationStatus.PENDING,
                )
            )
            if existing.scalar_one_or_none():
                continue

            current_cost = resource.monthly_cost or finding.estimated_monthly_savings
            monthly_savings = finding.estimated_monthly_savings
            recommended_cost = max(current_cost - monthly_savings, Decimal("0"))

            rec = Recommendation(
                resource_id=resource.id,
                recommendation_type=rec_type,
                title=title,
                description=desc,
                current_cost=current_cost,
                recommended_cost=recommended_cost,
                monthly_savings=monthly_savings,
                annual_savings=monthly_savings * 12,
                confidence=Decimal("85.0"),
            )
            self.db.add(rec)
            count += 1

        return count

    async def get_recommendations(
        self, subscription_id: UUID | None = None, status: RecommendationStatus | None = None,
        page: int = 1, page_size: int = 20,
    ) -> tuple[list[Recommendation], int]:
        query = select(Recommendation).join(ResourceInventory)
        count_query = select(func.count()).select_from(Recommendation).join(ResourceInventory)

        if subscription_id:
            query = query.where(ResourceInventory.subscription_id == subscription_id)
            count_query = count_query.where(ResourceInventory.subscription_id == subscription_id)
        if status:
            query = query.where(Recommendation.status == status)
            count_query = count_query.where(Recommendation.status == status)

        total = (await self.db.execute(count_query)).scalar() or 0
        result = await self.db.execute(
            query.order_by(Recommendation.monthly_savings.desc())
            .offset((page - 1) * page_size).limit(page_size)
        )
        return list(result.scalars().all()), total

    async def get_summary(self, subscription_id: UUID | None = None) -> RecommendationSummary:
        query = (
            select(
                func.count().label("count"),
                func.coalesce(func.sum(Recommendation.monthly_savings), 0).label("monthly"),
                func.coalesce(func.sum(Recommendation.annual_savings), 0).label("annual"),
            )
            .join(ResourceInventory)
            .where(Recommendation.status == RecommendationStatus.PENDING)
        )
        if subscription_id:
            query = query.where(ResourceInventory.subscription_id == subscription_id)

        row = (await self.db.execute(query)).one()
        return RecommendationSummary(
            total_recommendations=row.count,
            total_monthly_savings=Decimal(str(row.monthly)),
            total_annual_savings=Decimal(str(row.annual)),
        )

    async def update_status(
        self, rec_id: UUID, status: RecommendationStatus
    ) -> Recommendation | None:
        rec = await self.db.get(Recommendation, rec_id)
        if rec:
            rec.status = status
            await self.db.flush()
        return rec

    def _map_finding_to_recommendation(
        self, finding: WasteFinding, resource: ResourceInventory
    ) -> tuple[RecommendationType | None, str, str]:
        mapping = {
            WasteFindingType.IDLE_VM: (
                RecommendationType.STOP_VM,
                f"Stop idle VM: {resource.resource_name}",
                f"This VM has been idle. Stopping it could save ${finding.estimated_monthly_savings}/month.",
            ),
            WasteFindingType.UNDERUTILIZED: (
                RecommendationType.RESIZE_VM,
                f"Resize VM: {resource.resource_name}",
                f"CPU utilization is low. Downsizing could save ${finding.estimated_monthly_savings}/month.",
            ),
            WasteFindingType.UNUSED_STORAGE: (
                RecommendationType.DELETE_STORAGE,
                f"Delete unused storage: {resource.resource_name}",
                f"No access in 60+ days. Deleting could save ${finding.estimated_monthly_savings}/month.",
            ),
            WasteFindingType.UNATTACHED_DISK: (
                RecommendationType.DELETE_DISK,
                f"Delete unattached disk: {resource.resource_name}",
                f"Disk is not attached to any VM. Deleting could save ${finding.estimated_monthly_savings}/month.",
            ),
            WasteFindingType.ORPHANED_IP: (
                RecommendationType.DELETE_DISK,
                f"Delete orphaned resource: {resource.resource_name}",
                f"Resource appears orphaned. Removing could save ${finding.estimated_monthly_savings}/month.",
            ),
        }
        return mapping.get(finding.finding_type, (None, "", ""))
