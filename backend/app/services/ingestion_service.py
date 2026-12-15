import logging
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.cost import CostRecord
from app.models.ingestion import IngestionLog, IngestionStatus
from app.models.resource import ResourceInventory, ResourceMetric
from app.models.subscription import AzureSubscription
from typing import TYPE_CHECKING
from app.services.cost_provider import CostProvider

if TYPE_CHECKING:
    from app.services.azure_client import AzureClient

logger = logging.getLogger(__name__)


class IngestionService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def sync_subscription(self, subscription_id: UUID, provider: CostProvider | None = None) -> IngestionLog:
        sub = await self.db.get(AzureSubscription, subscription_id)
        if not sub or sub.data_source == "demo":
            raise ValueError("Subscription not found")

        log = IngestionLog(
            subscription_id=subscription_id,
            job_type="full_sync",
            status=IngestionStatus.RUNNING,
            started_at=datetime.now(timezone.utc),
        )
        self.db.add(log)
        await self.db.flush()

        try:
            async with self.db.begin_nested():
                from app.services.azure_client import AzureClient

                client = provider or AzureClient(tenant_id=sub.tenant_id, subscription_id=sub.subscription_id)

                cost_count = await self._sync_costs(client, sub.id)
                resource_count = await self._sync_resources(client, sub.id)
                await self._sync_metrics(client, sub.id)

                sub.last_synced_at = datetime.now(timezone.utc)
                log.status = IngestionStatus.COMPLETED
                log.records_processed = cost_count + resource_count
                log.completed_at = datetime.now(timezone.utc)
        except Exception:
            logger.error("Ingestion failed for subscription %s", subscription_id)
            log.status = IngestionStatus.FAILED
            log.error_message = "Azure ingestion failed; review server diagnostics"
            log.completed_at = datetime.now(timezone.utc)

        await self.db.flush()
        return log

    async def _sync_costs(self, client: "AzureClient", sub_id: UUID) -> int:
        end_date = date.today() - timedelta(days=1)
        sub = await self.db.get(AzureSubscription, sub_id)
        start_date = min(sub.last_synced_at.date() - timedelta(days=2), end_date) if sub.last_synced_at else end_date - timedelta(days=30)
        records = await client.query_costs(start_date, end_date)
        count = 0

        for row in records:
            usage_date_str = row.get("UsageDate") or row.get("Date")
            if not usage_date_str:
                continue

            if isinstance(usage_date_str, int):
                usage_date = date.fromisoformat(str(usage_date_str))
            else:
                usage_date = date.fromisoformat(str(usage_date_str)[:10])

            amount = Decimal(str(row.get("Cost", 0) or row.get("PreTaxCost", 0) or 0))
            if amount <= 0:
                continue

            stmt = insert(CostRecord).values(
                subscription_id=sub_id,
                usage_date=usage_date,
                service_name=str(row.get("ServiceName", "Unknown")),
                resource_group=row.get("ResourceGroup"),
                resource_id=row.get("ResourceId") or "",
                resource_name=row.get("ResourceId", "").split("/")[-1] if row.get("ResourceId") else None,
                amount=amount,
                currency=str(row.get("Currency", "USD")),
            ).on_conflict_do_update(
                constraint="uq_cost_record_daily",
                set_={"amount": amount},
            )
            await self.db.execute(stmt)
            count += 1

        return count

    async def _sync_resources(self, client: "AzureClient", sub_id: UUID) -> int:
        all_resources = (
            client.list_virtual_machines()
            + client.list_disks()
            + client.list_storage_accounts()
            + client.list_aks_clusters()
        )
        count = 0
        now = datetime.now(timezone.utc)

        for res in all_resources:
            stmt = insert(ResourceInventory).values(
                subscription_id=sub_id,
                azure_resource_id=res["id"],
                resource_name=res["name"],
                resource_type=res["type"],
                resource_group=res.get("resource_group"),
                region=res.get("location"),
                sku=res.get("sku"),
                status=res.get("status", "active"),
                metadata_=res,
                last_seen_at=now,
            ).on_conflict_do_update(
                constraint="uq_resource",
                set_={
                    "resource_name": res["name"],
                    "sku": res.get("sku"),
                    "status": res.get("status", "active"),
                    "metadata": res,
                    "last_seen_at": now,
                },
            )
            await self.db.execute(stmt)
            count += 1

        return count

    async def _sync_metrics(self, client: "AzureClient", sub_id: UUID) -> None:
        result = await self.db.execute(
            select(ResourceInventory).where(
                ResourceInventory.subscription_id == sub_id,
                ResourceInventory.resource_type == "Microsoft.Compute/virtualMachines",
            )
        )
        vms = result.scalars().all()
        now = datetime.now(timezone.utc)

        for vm in vms:
            metrics = client.get_vm_metrics(vm.azure_resource_id)
            for metric_name, value in metrics.items():
                metric = ResourceMetric(
                    resource_id=vm.id,
                    metric_name=metric_name,
                    metric_value=Decimal(str(value)),
                    unit="percent" if "cpu" in metric_name else "bytes",
                    collected_at=now,
                    period_days=7,
                )
                self.db.add(metric)
