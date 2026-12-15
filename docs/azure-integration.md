# Azure Integration Strategy

This design reference describes M3 and later work. The local recovery uses synthetic data. The schedules, cloud permissions and production integrations below still require validation in an authorized Azure environment.

## Authentication to Azure

### Service Principal (Recommended for Production)

```
AZURE_TENANT_ID=<tenant-id>
AZURE_CLIENT_ID=<app-registration-client-id>
AZURE_CLIENT_SECRET=<client-secret>
AZURE_SUBSCRIPTION_ID=<subscription-id>
```

**Required API Permissions (Microsoft Graph / Azure Management):**
- `Cost Management Reader` on subscription scope
- `Reader` on subscription scope (resource inventory)
- `Monitoring Reader` (metrics for waste detection)

### Managed Identity (AKS Production)

When deployed on AKS, use Workload Identity Federation:
- Assign `Cost Management Reader` + `Reader` + `Monitoring Reader` to the managed identity
- No client secret in environment variables

## APIs Used

### 1. Azure Cost Management — Query API

**Endpoint:** `POST https://management.azure.com/subscriptions/{subscriptionId}/providers/Microsoft.CostManagement/query?api-version=2023-11-01`

**Purpose:** Daily cost records by resource, service, resource group.

**Query Example:**
```json
{
  "type": "ActualCost",
  "timeframe": "Custom",
  "timePeriod": { "from": "2026-05-01", "to": "2026-05-31" },
  "dataset": {
    "granularity": "Daily",
    "aggregation": { "totalCost": { "name": "Cost", "function": "Sum" } },
    "grouping": [
      { "type": "Dimension", "name": "ServiceName" },
      { "type": "Dimension", "name": "ResourceGroup" },
      { "type": "Dimension", "name": "ResourceId" }
    ]
  }
}
```

### 2. Azure Resource Manager (ARM)

**Purpose:** Inventory of VMs, storage accounts, disks, public IPs, databases, AKS clusters.

| Resource | API |
|----------|-----|
| VMs | `Microsoft.Compute/virtualMachines` |
| Disks | `Microsoft.Compute/disks` |
| Public IPs | `Microsoft.Network/publicIPAddresses` |
| Storage | `Microsoft.Storage/storageAccounts` |
| Databases | `Microsoft.Sql/servers`, `Microsoft.DBforPostgreSQL/flexibleServers` |
| AKS | `Microsoft.ContainerService/managedClusters` |

### 3. Azure Monitor — Metrics API

**Purpose:** CPU and network metrics for waste detection.

**Metrics:**
- `Percentage CPU` (VMs) — threshold: idle < 5%, underutilized < 20%
- `Network In Total` + `Network Out Total` — low network = idle indicator
- `UsedCapacity` (storage) — access patterns via blob metrics

**Endpoint:** `GET .../providers/Microsoft.Insights/metrics?api-version=2023-10-01`

### 4. Azure AD — OAuth2 / OIDC

**Purpose:** User authentication via organizational Azure AD.

**Flow:** Authorization Code with PKCE
- Redirect URI: `https://{domain}/api/v1/auth/azure/callback`
- Scopes: `openid profile email`

## Ingestion Schedule

| Job | Frequency | Data |
|-----|-----------|------|
| Cost Sync | Daily 02:00 UTC | Previous day's costs |
| Resource Inventory | Daily 02:30 UTC | All resource metadata |
| Metrics Collection | Daily 03:00 UTC | 7-day rolling CPU/network |
| Waste Scan | Daily 04:00 UTC | Post-metrics analysis |
| Forecast Regeneration | Weekly Sunday 05:00 UTC | ML model refresh |
| Budget Check | Hourly | Threshold alerts |

## Data Mapping

```
Azure API Response → cost_records table
  ServiceName → service_name
  ResourceGroup → resource_group
  ResourceId → resource_id
  Cost → amount
  Date → usage_date
  Currency → currency

ARM Resource → resource_inventory table
  id → azure_resource_id
  type → resource_type
  location → region
  properties → metadata (JSONB)

Monitor Metrics → resource_metrics table
  resource_id → FK to resource_inventory
  metric_name → cpu_percent, network_bytes
  timestamp → collected_at
  value → metric_value
```

## Error Handling & Resilience

- **Retry**: Exponential backoff (3 retries, 2^n seconds)
- **Rate Limits**: Azure Cost API — 20 requests/minute; batch by resource group
- **Partial Failures**: Log failed resource groups, continue with others
- **Idempotency**: Upsert on `(subscription_id, resource_id, usage_date)`

## Multi-Subscription Support

Each organization can connect multiple Azure subscriptions. Ingestion runs per-subscription in parallel (max 5 concurrent).

## Security

- Service principal credentials stored in Azure Key Vault
- Tokens cached in Redis with TTL matching Azure token expiry
- Audit log for all sync operations in `ingestion_logs` table
# M3A offline status

The Azure client uses the ARM subscription list and Cost Management query contracts. Mocked tests cover cost pagination, throttling, and authorization failures. Azure inventory uses SDK pagers. The local demo seeder is a separate source path. Live behavior remains unverified until an active subscription is available. Do not enable synchronization based solely on the offline tests.
