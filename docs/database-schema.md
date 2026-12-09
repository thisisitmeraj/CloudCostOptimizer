# Database Schema

PostgreSQL 15+ with UUID primary keys and JSONB for flexible metadata.

## Entity Relationship Diagram

```mermaid
erDiagram
    users ||--o{ azure_subscriptions : manages
    users ||--o{ audit_logs : creates
    azure_subscriptions ||--o{ cost_records : has
    azure_subscriptions ||--o{ resource_inventory : has
    azure_subscriptions ||--o{ budgets : has
    resource_inventory ||--o{ resource_metrics : has
    resource_inventory ||--o{ waste_findings : generates
    resource_inventory ||--o{ recommendations : generates
    azure_subscriptions ||--o{ forecasts : has
    azure_subscriptions ||--o{ alerts : triggers
    azure_subscriptions ||--o{ reports : generates
    azure_subscriptions ||--o{ ingestion_logs : tracks
```

## Tables

### users
| Column | Type | Constraints |
|--------|------|-------------|
| id | UUID | PK, default gen_random_uuid() |
| email | VARCHAR(255) | UNIQUE, NOT NULL |
| hashed_password | VARCHAR(255) | NULL (Azure AD users) |
| full_name | VARCHAR(255) | NOT NULL |
| role | ENUM(admin, cloud_engineer, viewer) | NOT NULL, default viewer |
| is_active | BOOLEAN | NOT NULL, default true |
| azure_ad_oid | VARCHAR(255) | UNIQUE, NULL |
| created_at | TIMESTAMPTZ | NOT NULL, default now() |
| updated_at | TIMESTAMPTZ | NOT NULL, default now() |

### azure_subscriptions
| Column | Type | Constraints |
|--------|------|-------------|
| id | UUID | PK |
| subscription_id | VARCHAR(255) | UNIQUE, NOT NULL |
| display_name | VARCHAR(255) | NOT NULL |
| tenant_id | VARCHAR(255) | NOT NULL |
| is_active | BOOLEAN | default true |
| last_synced_at | TIMESTAMPTZ | NULL |
| created_by | UUID | FK → users.id |
| created_at | TIMESTAMPTZ | default now() |

### cost_records
| Column | Type | Constraints |
|--------|------|-------------|
| id | UUID | PK |
| subscription_id | UUID | FK → azure_subscriptions.id |
| usage_date | DATE | NOT NULL |
| service_name | VARCHAR(255) | NOT NULL |
| resource_group | VARCHAR(255) | |
| resource_id | VARCHAR(512) | |
| resource_name | VARCHAR(255) | |
| amount | DECIMAL(18,4) | NOT NULL |
| currency | VARCHAR(3) | default 'USD' |
| tags | JSONB | default '{}' |
| created_at | TIMESTAMPTZ | default now() |

**Indexes:** `(subscription_id, usage_date)`, `(service_name)`, `(resource_group)`, UNIQUE `(subscription_id, resource_id, usage_date, service_name)`

### resource_inventory
| Column | Type | Constraints |
|--------|------|-------------|
| id | UUID | PK |
| subscription_id | UUID | FK |
| azure_resource_id | VARCHAR(512) | NOT NULL |
| resource_name | VARCHAR(255) | NOT NULL |
| resource_type | VARCHAR(255) | NOT NULL |
| resource_group | VARCHAR(255) | |
| region | VARCHAR(100) | |
| sku | VARCHAR(255) | |
| status | VARCHAR(50) | |
| monthly_cost | DECIMAL(18,4) | default 0 |
| metadata | JSONB | default '{}' |
| last_seen_at | TIMESTAMPTZ | |
| created_at | TIMESTAMPTZ | default now() |

**Indexes:** UNIQUE `(subscription_id, azure_resource_id)`, `(resource_type)`

### resource_metrics
| Column | Type | Constraints |
|--------|------|-------------|
| id | UUID | PK |
| resource_id | UUID | FK → resource_inventory.id |
| metric_name | VARCHAR(100) | NOT NULL |
| metric_value | DECIMAL(18,4) | NOT NULL |
| unit | VARCHAR(50) | |
| collected_at | TIMESTAMPTZ | NOT NULL |
| period_days | INTEGER | default 7 |

**Indexes:** `(resource_id, metric_name, collected_at)`

### waste_findings
| Column | Type | Constraints |
|--------|------|-------------|
| id | UUID | PK |
| resource_id | UUID | FK |
| finding_type | ENUM(idle_vm, underutilized, unused_storage, orphaned_ip, unattached_disk) | |
| severity | ENUM(low, medium, high, critical) | |
| description | TEXT | |
| estimated_monthly_savings | DECIMAL(18,4) | |
| evidence | JSONB | |
| status | ENUM(open, resolved, dismissed) | default open |
| detected_at | TIMESTAMPTZ | default now() |

### recommendations
| Column | Type | Constraints |
|--------|------|-------------|
| id | UUID | PK |
| resource_id | UUID | FK |
| recommendation_type | ENUM(resize_vm, stop_vm, delete_storage, delete_disk, rightsize_db) | |
| title | VARCHAR(255) | |
| description | TEXT | |
| current_cost | DECIMAL(18,4) | |
| recommended_cost | DECIMAL(18,4) | |
| monthly_savings | DECIMAL(18,4) | |
| annual_savings | DECIMAL(18,4) | |
| confidence | DECIMAL(5,2) | |
| status | ENUM(pending, accepted, dismissed, implemented) | default pending |
| created_at | TIMESTAMPTZ | default now() |

### forecasts
| Column | Type | Constraints |
|--------|------|-------------|
| id | UUID | PK |
| subscription_id | UUID | FK |
| forecast_type | ENUM(monthly, quarterly, annual) | |
| period_start | DATE | |
| period_end | DATE | |
| predicted_cost | DECIMAL(18,4) | |
| lower_bound | DECIMAL(18,4) | |
| upper_bound | DECIMAL(18,4) | |
| confidence_level | DECIMAL(5,2) | default 95.0 |
| model_used | VARCHAR(50) | |
| generated_at | TIMESTAMPTZ | default now() |

### budgets
| Column | Type | Constraints |
|--------|------|-------------|
| id | UUID | PK |
| subscription_id | UUID | FK |
| name | VARCHAR(255) | |
| amount | DECIMAL(18,4) | |
| period | ENUM(monthly, quarterly, annual) | |
| alert_threshold_80 | BOOLEAN | default true |
| alert_threshold_90 | BOOLEAN | default true |
| created_by | UUID | FK → users.id |
| created_at | TIMESTAMPTZ | default now() |

### alerts
| Column | Type | Constraints |
|--------|------|-------------|
| id | UUID | PK |
| subscription_id | UUID | FK |
| budget_id | UUID | FK, NULL |
| alert_type | ENUM(budget_80, budget_90, cost_spike, resource_anomaly) | |
| severity | ENUM(info, warning, critical) | |
| title | VARCHAR(255) | |
| message | TEXT | |
| is_acknowledged | BOOLEAN | default false |
| notified_email | BOOLEAN | default false |
| notified_teams | BOOLEAN | default false |
| triggered_at | TIMESTAMPTZ | default now() |

### reports
| Column | Type | Constraints |
|--------|------|-------------|
| id | UUID | PK |
| subscription_id | UUID | FK |
| report_type | ENUM(monthly, executive, custom) | |
| title | VARCHAR(255) | |
| file_path | VARCHAR(512) | |
| format | ENUM(pdf, excel, csv) | |
| generated_by | UUID | FK → users.id |
| generated_at | TIMESTAMPTZ | default now() |

### ingestion_logs
| Column | Type | Constraints |
|--------|------|-------------|
| id | UUID | PK |
| subscription_id | UUID | FK |
| job_type | VARCHAR(100) | |
| status | ENUM(running, completed, failed) | |
| records_processed | INTEGER | default 0 |
| error_message | TEXT | NULL |
| started_at | TIMESTAMPTZ | |
| completed_at | TIMESTAMPTZ | NULL |

### audit_logs
| Column | Type | Constraints |
|--------|------|-------------|
| id | UUID | PK |
| user_id | UUID | FK → users.id |
| action | VARCHAR(255) | |
| resource_type | VARCHAR(100) | |
| resource_id | VARCHAR(255) | |
| details | JSONB | |
| ip_address | VARCHAR(45) | |
| created_at | TIMESTAMPTZ | default now() |

## Partitioning Strategy (Production)

`cost_records` partitioned by `usage_date` (monthly partitions) for query performance at scale.

```sql
CREATE TABLE cost_records (
    ...
) PARTITION BY RANGE (usage_date);
```
