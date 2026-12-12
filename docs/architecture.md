# Cloud Cost Optimization Platform — Architecture

## Overview

This document describes the proposed Azure deployment. The worker, scheduled ingestion, Redis dashboard cache and production topology below are design targets. See [local project context](PROJECT_CONTEXT.md) for the implemented Compose stack and [the handoff](../HANDOFF.md) for verification.

## High-Level Architecture

```mermaid
flowchart TB
    subgraph Clients
        Web[React SPA]
        API_Consumers[API Consumers]
    end

    subgraph Ingress
        Ingress[NGINX Ingress / Azure Front Door]
    end

    subgraph AKS[Azure Kubernetes Service]
        FE[Frontend Pod]
        BE[Backend API Pod]
        Worker[Background Worker Pod]
    end

    subgraph Data
        PG[(PostgreSQL)]
        Redis[(Redis Cache)]
    end

    subgraph Azure
        AAD[Azure AD]
        CostAPI[Cost Management API]
        Monitor[Azure Monitor]
        ARM[Azure Resource Manager]
    end

    subgraph Notifications
        Email[SMTP / SendGrid]
        Teams[Microsoft Teams Webhook]
    end

    Web --> Ingress
    API_Consumers --> Ingress
    Ingress --> FE
    Ingress --> BE
    BE --> PG
    BE --> Redis
    Worker --> PG
    Worker --> CostAPI
    Worker --> Monitor
    Worker --> ARM
    BE --> AAD
    Worker --> Email
    Worker --> Teams
```

## Component Responsibilities

| Layer | Technology | Responsibility |
|-------|-----------|----------------|
| Frontend | React, TypeScript, MUI, Recharts | Dashboards, auth UI, reports |
| API Gateway | FastAPI + Uvicorn | REST API, JWT validation, RBAC |
| Ingestion Worker | Celery/APScheduler | Daily Azure cost & metrics sync |
| Analytics Engine | Python (pandas, numpy) | Aggregations, trends, growth % |
| Waste Detection | Python rules engine | Idle VMs, orphaned resources |
| Recommendation Engine | Python | Rightsizing, delete/stop suggestions |
| Forecasting | Prophet + scikit-learn | Monthly/quarterly/annual projections |
| Alerting | Background jobs | Budget thresholds, spikes, anomalies |
| Reporting | ReportLab, openpyxl | PDF, Excel, CSV exports |
| Database | PostgreSQL 15+ | Persistent storage |
| Cache | Redis | Session cache, rate-limit counters |
| IaC | Terraform | AKS, PostgreSQL, networking, monitoring |
| CI/CD | Azure DevOps | Build, test, scan, deploy |

## Security Architecture

```
┌─────────────────────────────────────────────────────────┐
│  Client → HTTPS → Ingress (TLS termination)             │
│         → Rate Limiter → JWT Middleware → RBAC Guard    │
│         → Input Validation (Pydantic) → Handler         │
└─────────────────────────────────────────────────────────┘
```

- **Authentication**: Local JWT (HS256) + Azure AD OAuth2 (OIDC)
- **Authorization**: Role-based (Admin, Cloud Engineer, Viewer)
- **Secrets**: Kubernetes Secrets + Azure Key Vault (production)
- **Rate Limiting**: slowapi (per-IP, per-user)
- **OWASP**: CORS whitelist, security headers, parameterized queries, no sensitive data in logs

## Data Flow — Cost Ingestion

```
Azure Cost Management API
        │
        ▼ (daily cron @ 02:00 UTC)
  Ingestion Service
        │
        ├──► cost_records (daily granularity)
        ├──► resource_inventory (VMs, storage, DBs, AKS)
        └──► resource_metrics (CPU, network from Monitor)
        │
        ▼
  Waste Detection Engine (post-ingestion)
        │
        ▼
  recommendations + waste_findings tables
```

## Deployment Topology (Production)

```
Azure Region (e.g., East US)
├── Resource Group: rg-costoptimizer-prod
│   ├── AKS Cluster (3 nodes, autoscale 3-10)
│   ├── Azure Database for PostgreSQL (Flexible Server)
│   ├── Azure Container Registry
│   ├── Log Analytics Workspace
│   ├── Application Insights
│   ├── Virtual Network (10.0.0.0/16)
│   │   ├── AKS Subnet
│   │   └── PostgreSQL Subnet (delegated)
│   └── Key Vault
```

## Scalability Considerations

- **Horizontal scaling**: Stateless API pods behind K8s HPA (CPU > 70%)
- **Database**: Read replicas for reporting queries (future)
- **Ingestion**: Partitioned `cost_records` by month
- **Caching**: Dashboard aggregates cached 15 minutes in Redis

## Module Dependencies

```
auth ──► all API routes
ingestion ──► analytics ──► dashboard
ingestion ──► waste_detection ──► recommendations
cost_records ──► forecasting
cost_records + budgets ──► alerting
all data ──► reporting
```
