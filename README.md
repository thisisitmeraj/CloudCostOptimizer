# Cloud Cost Optimization Platform

A production-grade platform for monitoring, analyzing, forecasting, and optimizing Microsoft Azure cloud costs.

![Architecture](docs/architecture.md)

## Features

- **Authentication** — JWT + Azure AD OAuth2 with RBAC (Admin, Cloud Engineer, Viewer)
- **Cost Ingestion** — Azure Cost Management API integration with daily sync
- **Dashboard** — Interactive charts: monthly spend, service breakdown, trends, top resources
- **Waste Detection** — Idle VMs, underutilized resources, unused storage, orphaned resources
- **Recommendations** — Rightsizing, stop/delete suggestions with savings estimates
- **Forecasting** — Prophet + scikit-learn ML predictions with confidence intervals
- **Alerting** — Budget thresholds (80%/90%), cost spikes, email + Teams notifications
- **Reporting** — PDF, Excel, CSV export with executive summaries

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React, TypeScript, Material UI, Recharts |
| Backend | FastAPI, SQLAlchemy, Pydantic |
| Database | PostgreSQL 15 |
| Cloud | Microsoft Azure |
| Containers | Docker |
| Orchestration | Kubernetes (AKS) |
| IaC | Terraform |
| CI/CD | Azure DevOps |

## Quick Start

```bash
# Clone and start full stack
docker-compose up --build

# Seed demo data (in another terminal)
cd backend && pip install -r requirements.txt
python scripts/seed_demo_data.py
```

| Service | URL |
|---------|-----|
| Dashboard | http://localhost:3000 |
| API Docs | http://localhost:8000/api/docs |
| Demo Login | admin@costoptimizer.local / Admin123! |

## Project Structure

```
├── backend/          FastAPI API server
├── frontend/         React dashboard
├── terraform/        Azure infrastructure (AKS, PostgreSQL, networking)
├── kubernetes/       K8s deployment manifests
├── pipelines/        Azure DevOps CI/CD
└── docs/             Architecture, API, deployment guides
```

## Documentation

- [Architecture](docs/architecture.md) — System design and data flows
- [API Design](docs/api-design.md) — REST API reference
- [Database Schema](docs/database-schema.md) — PostgreSQL tables and relationships
- [Azure Integration](docs/azure-integration.md) — Cost Management API strategy
- [Deployment Guide](docs/deployment-guide.md) — Local, Docker, K8s, production
- [Developer Guide](docs/developer-guide.md) — Contributing and extending

## API Overview

```
POST   /api/v1/auth/login              Login
GET    /api/v1/costs/summary           Monthly spend summary
GET    /api/v1/costs/daily-trend       Daily cost chart data
GET    /api/v1/waste/findings          Waste detection results
GET    /api/v1/recommendations         Cost optimization suggestions
GET    /api/v1/forecast/monthly        ML cost forecast
GET    /api/v1/alerts                  Budget and spike alerts
POST   /api/v1/reports/generate        Export PDF/Excel/CSV
```

## Security

- JWT authentication with refresh tokens
- Azure AD SSO integration
- Role-based access control
- Rate limiting (60 req/min)
- OWASP security headers
- Input validation via Pydantic
- Secrets via K8s Secrets + Azure Key Vault

## License

MIT
