import logging
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.resource import ResourceInventory, ResourceMetric
from app.models.waste import WasteFinding, WasteFindingType, WasteSeverity, WasteStatus
from app.schemas.waste import WasteSummary

logger = logging.getLogger(__name__)

IDLE_CPU_THRESHOLD = Decimal("5.0")
UNDERUTILIZED_CPU_THRESHOLD = Decimal("20.0")
LOW_NETWORK_BYTES = Decimal("1048576")  # 1 MB over 7 days


class WasteDetectionService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def run_scan(self, subscription_id: UUID | None = None) -> int:
        findings_count = 0
        findings_count += await self._detect_idle_vms(subscription_id)
        findings_count += await self._detect_underutilized(subscription_id)
        findings_count += await self._detect_unused_storage(subscription_id)
        findings_count += await self._detect_orphaned_resources(subscription_id)
        return findings_count

    async def get_findings(
        self, subscription_id: UUID | None = None, status: WasteStatus | None = None,
        page: int = 1, page_size: int = 20,
    ) -> tuple[list[WasteFinding], int]:
        query = select(WasteFinding).join(ResourceInventory)
        count_query = select(func.count()).select_from(WasteFinding).join(ResourceInventory)

        if subscription_id:
            query = query.where(ResourceInventory.subscription_id == subscription_id)
            count_query = count_query.where(ResourceInventory.subscription_id == subscription_id)
        if status:
            query = query.where(WasteFinding.status == status)
            count_query = count_query.where(WasteFinding.status == status)

        total = (await self.db.execute(count_query)).scalar() or 0
        result = await self.db.execute(
            query.order_by(WasteFinding.detected_at.desc())
            .offset((page - 1) * page_size).limit(page_size)
        )
        return list(result.scalars().all()), total

    async def get_summary(self, subscription_id: UUID | None = None) -> WasteSummary:
        query = (
            select(
                WasteFinding.finding_type,
                func.count().label("count"),
                func.coalesce(func.sum(WasteFinding.estimated_monthly_savings), 0).label("savings"),
            )
            .join(ResourceInventory)
            .where(WasteFinding.status == WasteStatus.OPEN)
            .group_by(WasteFinding.finding_type)
        )
        if subscription_id:
            query = query.where(ResourceInventory.subscription_id == subscription_id)

        result = await self.db.execute(query)
        rows = result.all()
        by_type = {row.finding_type.value: row.count for row in rows}
        total_savings = sum(row.savings for row in rows)

        return WasteSummary(
            total_findings=sum(by_type.values()),
            total_monthly_savings=Decimal(str(total_savings)),
            by_type=by_type,
        )

    async def _detect_idle_vms(self, subscription_id: UUID | None) -> int:
        query = select(ResourceInventory).where(
            ResourceInventory.resource_type == "Microsoft.Compute/virtualMachines"
        )
        if subscription_id:
            query = query.where(ResourceInventory.subscription_id == subscription_id)

        vms = (await self.db.execute(query)).scalars().all()
        count = 0

        for vm in vms:
            metrics = await self._get_latest_metrics(vm.id)
            cpu = metrics.get("cpu_percent", Decimal("100"))
            network = metrics.get("network_bytes", Decimal("9999999"))

            if cpu < IDLE_CPU_THRESHOLD and network < LOW_NETWORK_BYTES:
                await self._create_finding(
                    vm, WasteFindingType.IDLE_VM, WasteSeverity.HIGH,
                    f"VM '{vm.resource_name}' may be idle based on the latest CPU and network observations",
                    vm.monthly_cost * Decimal("0.9"),
                    {"cpu_percent": float(cpu), "network_bytes": float(network), "evidence_level": "suspected"},
                )
                count += 1
        return count

    async def _detect_underutilized(self, subscription_id: UUID | None) -> int:
        query = select(ResourceInventory).where(
            ResourceInventory.resource_type == "Microsoft.Compute/virtualMachines"
        )
        if subscription_id:
            query = query.where(ResourceInventory.subscription_id == subscription_id)

        vms = (await self.db.execute(query)).scalars().all()
        count = 0

        for vm in vms:
            metrics = await self._get_latest_metrics(vm.id)
            cpu = metrics.get("cpu_percent", Decimal("100"))

            if IDLE_CPU_THRESHOLD <= cpu < UNDERUTILIZED_CPU_THRESHOLD:
                savings = vm.monthly_cost * Decimal("0.4")
                await self._create_finding(
                    vm, WasteFindingType.UNDERUTILIZED, WasteSeverity.MEDIUM,
                    f"VM '{vm.resource_name}' may be underutilized based on its latest CPU observation",
                    savings,
                    {"cpu_percent": float(cpu), "evidence_level": "suspected"},
                )
                count += 1
        return count

    async def _detect_unused_storage(self, subscription_id: UUID | None) -> int:
        cutoff = datetime.now(timezone.utc) - timedelta(days=60)
        query = select(ResourceInventory).where(
            ResourceInventory.resource_type == "Microsoft.Storage/storageAccounts",
            ResourceInventory.last_seen_at < cutoff,
        )
        if subscription_id:
            query = query.where(ResourceInventory.subscription_id == subscription_id)

        accounts = (await self.db.execute(query)).scalars().all()
        count = 0

        for account in accounts:
            await self._create_finding(
                account, WasteFindingType.UNUSED_STORAGE, WasteSeverity.MEDIUM,
                f"Storage account '{account.resource_name}' has stale inventory; access telemetry is unavailable",
                Decimal("0"),
                {"last_seen": account.last_seen_at.isoformat() if account.last_seen_at else None,
                 "evidence_level": "insufficient_evidence"},
            )
            count += 1
        return count

    async def _detect_orphaned_resources(self, subscription_id: UUID | None) -> int:
        count = 0

        disk_query = select(ResourceInventory).where(
            ResourceInventory.resource_type == "Microsoft.Compute/disks"
        )
        if subscription_id:
            disk_query = disk_query.where(ResourceInventory.subscription_id == subscription_id)

        for disk in (await self.db.execute(disk_query)).scalars().all():
            managed_by = disk.metadata_.get("managed_by")
            if managed_by is None:
                await self._create_finding(
                    disk, WasteFindingType.UNATTACHED_DISK, WasteSeverity.HIGH,
                    f"Disk '{disk.resource_name}' may be unattached; verify attachment metadata",
                    disk.monthly_cost or Decimal("0"),
                    {"managed_by": managed_by, "evidence_level": "suspected"},
                )
                count += 1

        return count

    async def _get_latest_metrics(self, resource_id: UUID) -> dict[str, Decimal]:
        result = await self.db.execute(
            select(ResourceMetric)
            .where(ResourceMetric.resource_id == resource_id)
            .order_by(ResourceMetric.collected_at.desc())
            .limit(10)
        )
        metrics: dict[str, Decimal] = {}
        for m in result.scalars().all():
            if m.metric_name not in metrics:
                metrics[m.metric_name] = m.metric_value
        return metrics

    async def _create_finding(
        self, resource: ResourceInventory, finding_type: WasteFindingType,
        severity: WasteSeverity, description: str, savings: Decimal, evidence: dict,
    ) -> None:
        existing = await self.db.execute(
            select(WasteFinding).where(
                WasteFinding.resource_id == resource.id,
                WasteFinding.finding_type == finding_type,
                WasteFinding.status == WasteStatus.OPEN,
            )
        )
        if existing.scalar_one_or_none():
            return

        finding = WasteFinding(
            resource_id=resource.id,
            finding_type=finding_type,
            severity=severity,
            description=description,
            estimated_monthly_savings=savings,
            evidence=evidence,
        )
        self.db.add(finding)
