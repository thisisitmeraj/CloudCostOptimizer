from __future__ import annotations

import logging
import asyncio
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any
from urllib.parse import urlparse


from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class AzureClient:
    """Azure SDK client wrapper for cost ingestion and resource inventory."""

    def __init__(self, tenant_id: str | None = None, subscription_id: str | None = None, credential=None):
        self.tenant_id = tenant_id or settings.AZURE_TENANT_ID
        self.subscription_id = subscription_id or settings.AZURE_SUBSCRIPTION_ID
        self._credential = credential or self._get_credential()

    def _get_credential(self):
        from azure.identity import ClientSecretCredential, DefaultAzureCredential
        if settings.AZURE_CLIENT_ID and settings.AZURE_CLIENT_SECRET:
            return ClientSecretCredential(
                tenant_id=self.tenant_id,
                client_id=settings.AZURE_CLIENT_ID,
                client_secret=settings.AZURE_CLIENT_SECRET,
            )
        return DefaultAzureCredential()

    async def discover_subscriptions(self) -> list[dict[str, str]]:
        """Read accessible ARM subscriptions without storing credentials."""
        import httpx

        token = self._credential.get_token("https://management.azure.com/.default")
        url = "https://management.azure.com/subscriptions?api-version=2022-12-01"
        subscriptions = []
        async with httpx.AsyncClient(timeout=30.0) as client:
            for _ in range(100):
                response = await client.get(url, headers={"Authorization": f"Bearer {token.token}"})
                response.raise_for_status()
                data = response.json()
                subscriptions.extend({
                    "subscription_id": item["subscriptionId"],
                    "display_name": item.get("displayName", ""),
                    "state": item.get("state", ""),
                } for item in data.get("value", []))
                next_link = data.get("nextLink")
                if not next_link:
                    return subscriptions
                parsed = urlparse(next_link)
                if parsed.scheme != "https" or parsed.netloc != "management.azure.com":
                    raise ValueError("Invalid Azure continuation URL")
                url = next_link
        raise RuntimeError("Azure subscription discovery exceeded page limit")

    @property
    def resource_client(self) -> ResourceManagementClient:
        from azure.mgmt.resource import ResourceManagementClient
        return ResourceManagementClient(self._credential, self.subscription_id)

    @property
    def compute_client(self) -> ComputeManagementClient:
        from azure.mgmt.compute import ComputeManagementClient
        return ComputeManagementClient(self._credential, self.subscription_id)

    @property
    def storage_client(self) -> StorageManagementClient:
        from azure.mgmt.storage import StorageManagementClient
        return StorageManagementClient(self._credential, self.subscription_id)

    @property
    def monitor_client(self) -> MonitorManagementClient:
        from azure.mgmt.monitor import MonitorManagementClient
        return MonitorManagementClient(self._credential, self.subscription_id)

    @property
    def aks_client(self) -> ContainerServiceClient:
        from azure.mgmt.containerservice import ContainerServiceClient
        return ContainerServiceClient(self._credential, self.subscription_id)

    async def query_costs(
        self, start_date: date, end_date: date
    ) -> list[dict[str, Any]]:
        """Query Azure Cost Management API for daily costs."""
        import httpx

        token = self._credential.get_token("https://management.azure.com/.default")
        url = (
            f"https://management.azure.com/subscriptions/{self.subscription_id}"
            "/providers/Microsoft.CostManagement/query?api-version=2023-11-01"
        )

        payload = {
            "type": "ActualCost",
            "timeframe": "Custom",
            "timePeriod": {
                "from": start_date.isoformat(),
                "to": end_date.isoformat(),
            },
            "dataset": {
                "granularity": "Daily",
                "aggregation": {
                    "totalCost": {"name": "Cost", "function": "Sum"},
                },
                "grouping": [
                    {"type": "Dimension", "name": "ServiceName"},
                    {"type": "Dimension", "name": "ResourceGroup"},
                    {"type": "Dimension", "name": "ResourceId"},
                ],
            },
        }

        records = []
        async with httpx.AsyncClient(timeout=120.0) as client:
            for _ in range(100):
                for attempt in range(4):
                    response = await client.post(
                        url, json=payload, headers={"Authorization": f"Bearer {token.token}"}
                    )
                    if response.status_code not in (429, 500, 502, 503, 504):
                        break
                    if attempt == 3:
                        response.raise_for_status()
                    retry_after = response.headers.get("Retry-After", "")
                    delay = min(int(retry_after), 8) if retry_after.isdigit() else min(2 ** attempt, 8)
                    await asyncio.sleep(delay)
                response.raise_for_status()
                data = response.json().get("properties", {})
                columns = [column["name"] for column in data.get("columns", [])]
                records.extend(dict(zip(columns, row)) for row in data.get("rows", []))
                next_link = data.get("nextLink")
                if not next_link:
                    return records
                parsed = urlparse(next_link)
                if parsed.scheme != "https" or parsed.netloc != "management.azure.com":
                    raise ValueError("Invalid Azure continuation URL")
                url = next_link
            raise RuntimeError("Azure cost query exceeded page limit")
        return records

    def list_resource_groups(self) -> list[dict[str, Any]]:
        groups = []
        for rg in self.resource_client.resource_groups.list():
            groups.append({
                "name": rg.name,
                "location": rg.location,
                "id": rg.id,
            })
        return groups

    def list_virtual_machines(self) -> list[dict[str, Any]]:
        vms = []
        for vm in self.compute_client.virtual_machines.list_all():
            vms.append({
                "id": vm.id,
                "name": vm.name,
                "type": "Microsoft.Compute/virtualMachines",
                "resource_group": vm.id.split("/")[4] if vm.id else None,
                "location": vm.location,
                "sku": vm.hardware_profile.vm_size if vm.hardware_profile else None,
                "status": "unknown",
            })
        return vms

    def list_disks(self) -> list[dict[str, Any]]:
        disks = []
        for disk in self.compute_client.disks.list():
            disks.append({
                "id": disk.id,
                "name": disk.name,
                "type": "Microsoft.Compute/disks",
                "resource_group": disk.id.split("/")[4] if disk.id else None,
                "location": disk.location,
                "sku": str(disk.sku.name) if disk.sku else None,
                "managed_by": disk.managed_by,
            })
        return disks

    def list_storage_accounts(self) -> list[dict[str, Any]]:
        accounts = []
        for account in self.storage_client.storage_accounts.list():
            accounts.append({
                "id": account.id,
                "name": account.name,
                "type": "Microsoft.Storage/storageAccounts",
                "resource_group": account.id.split("/")[4] if account.id else None,
                "location": account.location,
                "sku": str(account.sku.name) if account.sku else None,
            })
        return accounts

    def list_aks_clusters(self) -> list[dict[str, Any]]:
        clusters = []
        for cluster in self.aks_client.managed_clusters.list():
            clusters.append({
                "id": cluster.id,
                "name": cluster.name,
                "type": "Microsoft.ContainerService/managedClusters",
                "resource_group": cluster.id.split("/")[4] if cluster.id else None,
                "location": cluster.location,
                "sku": cluster.kubernetes_version,
            })
        return clusters

    def get_vm_metrics(self, resource_id: str, days: int = 7) -> dict[str, float]:
        end_time = datetime.now(timezone.utc)
        start_time = end_time - timedelta(days=days)

        metrics_data: dict[str, float] = {}

        try:
            cpu_response = self.monitor_client.metrics.list(
                resource_id,
                timespan=f"{start_time.isoformat()}/{end_time.isoformat()}",
                interval="P1D",
                metricnames="Percentage CPU",
                aggregation="Average",
            )
            for metric in cpu_response.value:
                for ts in metric.timeseries:
                    values = [d.average for d in ts.data if d.average is not None]
                    if values:
                        metrics_data["cpu_percent"] = sum(values) / len(values)

            net_response = self.monitor_client.metrics.list(
                resource_id,
                timespan=f"{start_time.isoformat()}/{end_time.isoformat()}",
                interval="P1D",
                metricnames="Network In Total,Network Out Total",
                aggregation="Total",
            )
            total_network = 0.0
            for metric in net_response.value:
                for ts in metric.timeseries:
                    for d in ts.data:
                        if d.total is not None:
                            total_network += d.total
            metrics_data["network_bytes"] = total_network
            if "cpu_percent" not in metrics_data:
                raise ValueError("Azure CPU metrics unavailable")
        except Exception:
            logger.warning("Failed to fetch Azure metrics")
            raise

        return metrics_data
