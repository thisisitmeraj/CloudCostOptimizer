# Local application architecture

The recovery baseline is `main` at `c49116c`. The application runs as a React SPA and a FastAPI service with PostgreSQL and Redis in Docker Compose. See [the handoff](../HANDOFF.md) for runtime evidence.

| Component | Implementation | Responsibility |
| --- | --- | --- |
| Dashboard | `frontend/src`, Vite, React, Material UI, Recharts | Sign-in, cost charts, waste findings, recommendations, forecasts, alerts and reports. |
| HTTP entry point | `frontend/nginx.conf`, `frontend/src/api/client.ts` | Serve the built SPA and forward API requests to the backend. |
| API | `backend/app/main.py`, `api/v1`, `schemas` | FastAPI lifespan, request validation, authentication and role checks. |
| Analysis and exports | `backend/app/services` | Aggregate cost records, apply waste rules to inventory and metrics, derive recommendations and forecasts, generate report files. |
| Persistence | `backend/app/models`, `core/database.py` | SQLAlchemy models and async PostgreSQL sessions. Named Compose volumes hold PostgreSQL data and generated reports. |
| Infrastructure references | `terraform`, `kubernetes`, `pipelines` | Azure resources, deployment manifests and an Azure DevOps pipeline for later validation. |

The local API provides `/api/v1/health` for liveness, `/api/v1/health/ready` for the database check and `/api/openapi.json` for the current request and response schemas. An authenticated browser requests dashboard data from `/api/v1/costs`. Waste detection reads stored resource inventory and metrics. Forecasting consumes historical daily totals and requires at least 28 observed dates spanning 35 days. `/api/v1/forecast/evaluation` exposes rolling backtest scores; `/api/v1/intelligence/anomalies` and `/api/v1/intelligence/attribution` expose observed spending findings for an authorized subscription. A displayed savings estimate is a projection.

`/api/v1/finops` exposes evidence levels, budget outlook, read-only cost scenarios, conflict-aware rankings and local optimization action records. [M5 contracts](M5_FINOPS.md) describe their assumptions and verification requirements. No API endpoint remediates a cloud resource.

`/api/v1/workflows` provides [M6 deterministic offline workflows](M6_AGENTIC.md) and approval-bound local simulations. The React Agent Control Center displays the persisted plan, agent outputs, checkpoints and audit events. It does not issue Azure mutations. Optional LLM advice is disabled by default and has not been verified with a real provider.

Alembic manages the database schema. New installations run `alembic upgrade head` before the API starts. Existing installations run `python -m scripts.stamp_existing_schema` once after validating the baseline schema. Changes to an existing table need a versioned migration and an upgrade test. The repository includes deployment design material for a scheduler, workers and Azure services. Compose currently defines four services and runs background API tasks in the API process.

## Local-use boundaries

- Collection and mutation routes require a subscription owned by the current user. Administrators can access all subscriptions. Records with no owner are accessible only to administrators. The current ownership model does not support shared subscriptions or organization membership.
- Forecast values and estimated savings from the demo are synthetic. [M4 offline evaluation](ML_EVALUATION.md) compares models and anomaly detectors on reproducible synthetic costs. Live forecast accuracy, interval calibration and realized savings require separate evaluation.
- The default image omits the Azure SDK and Prophet packages. The optional dependency group in `backend/requirements-azure-ml.txt` preserves the future integration path. Live ingestion, organizational sign-in, external notifications and infrastructure deployment require independent validation.

## M7A frontend map

The React shell in `frontend/src/components/Layout.tsx` owns navigation, the active subscription, source badge and connection indicator. `AppearanceContext.tsx` persists the light/dark preference. Pages use `SubscriptionSelect.tsx` and the shared API client; changing subscriptions remounts the active route so old results do not remain visible. Routes are Overview (`/`), Cost Explorer (`/costs`), Resources & waste (`/waste`), Intelligence (`/intelligence`), Optimization (`/recommendations`), Forecasting (`/forecast`), Agent Control (`/agents`), Budgets & alerts (`/alerts`), Reports (`/reports`) and Settings (`/settings`). [The design system](M7A_DESIGN_SYSTEM.md) records behavior and remaining runtime checks.

## M7B advisory reasoning boundary

The existing `backend/app/services/agent_workflow.py` remains the durable six-role engine. `llm_provider.py` is an optional, disabled-by-default adapter used only for evidence-linked advice. `schemas/llm.py` validates its structured result. The workflow API accepts fixed goals or bounded natural-language goals, and the Agent Control Center displays the persisted reasoning mode and limits. All savings, forecasts, actions, approvals and simulation outcomes continue to come from deterministic services and PostgreSQL records. [M7B contracts](M7B_LLM_INTEGRATION.md) describe configuration and security boundaries.

## M7C test layout

`docker-compose.e2e.yml` and `scripts/e2e/run.ps1` run a separate `cco_m7c` project with disposable synthetic users, subscriptions and costs. `backend/scripts/seed_e2e_data.py` refuses any database other than `costoptimizer_e2e`. `frontend/e2e` contains one-worker Playwright tests for auth, subscription isolation and stale responses, financial pages, workflows, navigation and basic accessibility. [M7C evidence](M7C_E2E_TESTING.md) records reproduction commands, actual results and remaining coverage limits. This test stack does not alter the preserved application database.

## M7E deployment layout

Local deployment remains Docker Compose with local PostgreSQL and Redis. The Azure template in `kubernetes/` runs the API and SPA against managed PostgreSQL and Redis declared in `terraform/`; Kubernetes Secret values must be provisioned outside Git. `pipelines/azure-pipelines.yml` validates the application and infrastructure, with cloud deployment disabled by default and a separate human approval gate. [M7E deployment record](M7E_DEPLOYMENT.md) lists prerequisites, migration order, rollback and unverified cloud behavior.

## M7F documentation map

The [README](../README.md) is the entry point for local setup, the synthetic demo, screenshots and measured offline evidence. [Architecture diagrams](architecture.md) distinguish implemented local services from unverified Azure templates and optional LLM advice. [Portfolio notes](PORTFOLIO.md) provide interview explanations and a five-minute demo path. [HANDOFF.md](../HANDOFF.md) remains the authoritative verification checkpoint; M7F changes documentation only.
