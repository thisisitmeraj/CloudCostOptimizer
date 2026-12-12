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

The local API provides `/api/v1/health` for liveness, `/api/v1/health/ready` for the database check and `/api/openapi.json` for the current request and response schemas. An authenticated browser requests dashboard data from `/api/v1/costs`. Waste detection reads stored resource inventory and metrics. Forecasting consumes historical daily totals and requires at least 14 observed dates. A displayed savings estimate is a projection.

SQLAlchemy startup creates missing tables. Changes to an existing table need a versioned migration and an upgrade test. The repository includes deployment design material for a scheduler, workers and Azure services. Compose currently defines four services and runs background API tasks in the API process.

## Local-use boundaries

- Authorization uses application roles. Multiple customers sharing an installation would require organization and subscription access controls for queries and exports.
- Forecast values and estimated savings from the demo are synthetic. Forecast error, interval calibration and realized savings require separate evaluation.
- The default image omits the Azure SDK and Prophet packages. The optional dependency group in `backend/requirements-azure-ml.txt` preserves the future integration path. Live ingestion, organizational sign-in, external notifications and infrastructure deployment require independent validation.
