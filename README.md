# CloudCostOptimizer

**Evidence-based cloud cost analysis with approval-first, offline optimization workflows.**

![Backend tests](https://img.shields.io/badge/backend-67%2F67%20passed-246B4A?style=flat-square) ![Browser tests](https://img.shields.io/badge/isolated%20browser-21%2F21%20passed-246B4A?style=flat-square) ![Cloud deployment](https://img.shields.io/badge/Azure%20deployment-unverified-6B7280?style=flat-square)

Cloud expenditure is hard to explain when cost records, resource inventory, utilization evidence and operational decisions live in separate places. CloudCostOptimizer brings those signals into a subscription-scoped FinOps dashboard. It can investigate changes, forecast spending, rank possible savings and record human-approved **simulations**. The reproducible local path uses synthetic data; no Azure resource is changed by a workflow.

| Overview | Agent Control Center |
| --- | --- |
| ![CloudCostOptimizer overview with cost and forecast panels](docs/screenshots/m7a-overview-final.jpg) | ![Approval-first agent plan in the control center](docs/screenshots/m7a-agents-plan.jpg) |

More captured application views: [mobile overview](docs/screenshots/m7a-overview-mobile.jpg), [reports](docs/screenshots/m7a-reports-light.jpg), [simulated action](docs/screenshots/m7a-agents-simulated.jpg). These are existing local screenshots, not live Azure evidence.

## What it does

- **Explore and attribute costs:** scoped spend history, equivalent-period comparisons, service/resource contributions, reports and CSV export.
- **Forecast and detect anomalies:** rolling-origin model comparison, empirical intervals, budget outlook and evidence-backed anomaly explanations.
- **Assess waste and savings:** distinguish confirmed/suspected/insufficient evidence, simulate scenarios without changing infrastructure, and avoid overlapping savings estimates.
- **Investigate with bounded specialists:** six deterministic roles create durable evidence, plans and audit events. A human must approve a plan-bound action before a labelled local simulation. The optional LLM adapter is disabled by default and has not been verified with a real provider.
- **Protect tenant data:** subscription ownership checks, role gates, revocable sessions, refresh replay handling, Redis-backed rate limits, bounded requests and CSV formula neutralization.

**Stack:** React, TypeScript, Material UI and Recharts; FastAPI, SQLAlchemy, Alembic and PostgreSQL; Redis; Docker Compose. Azure SDK integration has mocked offline tests. Terraform, Kubernetes and Azure DevOps files are deployment templates that have not been run in Azure. See [architecture and trust boundaries](docs/architecture.md).

## Quick start: Windows and Docker

Use PowerShell from the repository root with Docker Desktop's Linux engine running. Build the two application images sequentially on an 8 GB machine. Keep the generated `.env` private and retain existing named volumes.

```powershell
.\init-local.ps1
docker compose up -d postgres redis
docker compose build backend
docker compose run --rm --no-deps backend alembic upgrade head
docker compose up -d --no-build backend
docker compose build frontend
docker compose up -d --no-build frontend
docker compose ps
Invoke-RestMethod http://localhost:3000/api/v1/health/ready
```

For a **known pre-existing baseline database** from the original Compose configuration, use `.\init-local.ps1 -ExistingBaselineDatabase` in place of the first command. The script leaves an existing `.env` unchanged. For customized existing PostgreSQL credentials, use the current password; URI-reserved characters also require `POSTGRES_PASSWORD_URLENCODED` in the private `.env`. Do not reset or remove the PostgreSQL volume to troubleshoot startup.

The frontend is [localhost:3000](http://localhost:3000), the direct API is normally [localhost:8000](http://localhost:8000), and interactive API documentation is at [localhost:8000/api/docs](http://localhost:8000/api/docs). If port 8000 is occupied, set `BACKEND_HOST_PORT=8001` in `.env` and use that port for direct API links. The frontend proxy remains on port 3000. To pause without deleting data, run `docker compose stop`.

### Try the synthetic demo

```powershell
docker compose exec backend python -m scripts.seed_demo_data
python scripts/check_local_demo.py
```

Sign in at the frontend with `demo@example.com` and the `DEMO_PASSWORD` from your private `.env`. Choose the demo subscription to explore cost trends, forecasts, waste evidence, recommendations, reports and Agent Control. The smoke script uses that account and generates a local CSV report. Displayed expenditure and projected savings are synthetic; simulated actions do not report realized cloud savings.

## Engineering evidence

| Area | Recorded offline result | What it means |
| --- | --- | --- |
| Regression | **67/67** backend tests; **21/21** isolated Playwright tests | Disposable databases and synthetic browser fixture; [handoff](HANDOFF.md) |
| Forecast | Seasonal naive MAE **9.40**, RMSE **20.35**, WAPE **4.98%** | Lowest measured MAE across four models on five rolling-origin folds of one synthetic series; [method](docs/ML_EVALUATION.md) |
| Anomalies | Seasonal residual precision **0.593**, recall **1.000**, F1 **0.744** | Held-out synthetic M5 evaluation; M4 MAD baseline F1 **0.516**; [evaluation](docs/M5_FINOPS.md) |
| Performance | Mixed workload **10.09 → 16.65 requests/s** (+65.0%); waste-evidence p50 **684.26 → 34.13 ms** (95.0% lower) | Two 216-request local synthetic runs; small samples and changing image/cache conditions limit attribution; [raw results](docs/M7D_PERFORMANCE.md) |
| Frontend | Initial entry JavaScript **1,049,631 → 576,485 bytes** (45.1% lower) | Recorded route-splitting artifact comparison; a later build was 577,783 bytes (45.0% lower); [build record](docs/M7D_HARDENING.md) |
| Recovery | Redis-outage reads survived, refresh failed closed, logout revoked access; backend restart recovered | Isolated local probe, not production failover; [details](docs/M7D_PERFORMANCE.md) |
| Schema | Fresh Alembic install, drift check and populated `0003`→head upgrade passed | Disposable PostgreSQL only; [checkpoint](HANDOFF.md) |

The model scores do **not** estimate accuracy on real Azure tenants. The dashboard's estimates are projections, not verified savings. More workflow details and measured specialist overlap are in [M6_AGENTIC.md](docs/M6_AGENTIC.md).

## Testing and deployment status

The [isolated E2E guide](docs/M7C_E2E_TESTING.md) describes the one-worker Playwright suite and its fixture. [M7D security](docs/M7D_HARDENING.md) and [performance](docs/M7D_PERFORMANCE.md) record test boundaries and unresolved findings. Local Docker Compose is the verified runtime. [M7E deployment templates](docs/M7E_DEPLOYMENT.md) describe Terraform, Kubernetes, a default-disabled Azure DevOps release gate, migration order and rollback prerequisites. No Azure infrastructure was provisioned or deployed by this project checkpoint.

## Limits and next steps

Live Azure ingestion and accuracy, genuine LLM advice, Terraform provider validation, Kubernetes runtime validation and the Azure DevOps release pipeline are unverified. A Pillow advisory and incomplete container vulnerability scanning remain open. Production capacity, full accessibility and error-state coverage also remain unverified. The next work is to resolve those gates with an authorized subscription and controlled infrastructure, then measure on representative tenant data. [Roadmap](docs/ROADMAP.md) · [project context](docs/PROJECT_CONTEXT.md) · [portfolio notes](docs/PORTFOLIO.md).
