# CloudCostOptimizer

CloudCostOptimizer is a local Azure FinOps dashboard backed by FastAPI and PostgreSQL. It has pages for spend, forecasts, waste findings, savings recommendations, alerts and downloadable reports. The recovery workflow uses synthetic data. See the [verification checkpoint](HANDOFF.md) for the features exercised on the development machine.

## Run locally

Use Docker Desktop with a running Linux engine, Docker Compose and PowerShell. Run these commands from the repository root. Build one application image at a time on the 8 GB development machine.

On a new database, run `.\init-local.ps1` once. When recovering a volume created by the original Compose file with its stock PostgreSQL password, use `.\init-local.ps1 -ExistingBaselineDatabase` instead. Both commands preserve an existing root `.env`. If the database password was previously customized, use its current value in `POSTGRES_PASSWORD`. For a password containing URI-reserved characters also set `POSTGRES_PASSWORD_URLENCODED` to its percent-encoded value. Keep this file private.

```powershell
docker compose up -d --pull never postgres redis
docker compose build backend
docker compose up -d --no-build backend
docker compose exec -T backend alembic upgrade head
docker compose build frontend
docker compose up -d --no-build frontend
docker compose ps
Invoke-RestMethod http://localhost:8000/api/v1/health/ready
Invoke-RestMethod http://localhost:3000/api/v1/health/ready
```

The first check reaches the API directly. The second passes through the frontend proxy to the API and database. The infrastructure command reuses the downloaded PostgreSQL and Redis images. A fresh machine must pull those two images once.

If port 8000 is occupied, set `BACKEND_HOST_PORT=8001` in the private root `.env` and use port 8001 for direct API and documentation URLs. The frontend proxy keeps using container port 8000.

## Try the local demo

Run the seeder inside the running backend container so it uses the same database configuration as the API.

```powershell
docker compose exec backend python -m scripts.seed_demo_data
```

At the dashboard, sign in as `demo@example.com` with the `DEMO_PASSWORD` from your private root `.env`. The demo account has the Cloud Engineer role. Use the demo subscription to review simulated spend, waste, forecasts and reports. Treat the displayed costs and savings as sample values.

With Python available on the host, run `python scripts/check_local_demo.py` from the repository root after seeding. This exercises the running local stack and generates one CSV report per run.

| Local entry point | Address |
| --- | --- |
| Dashboard | [localhost:3000](http://localhost:3000) |
| Interactive API documentation | [localhost:8000/api/docs](http://localhost:8000/api/docs) |
| API schema | [localhost:8000/api/openapi.json](http://localhost:8000/api/openapi.json) |

For routine restarts with the existing images and volumes, run the following from the same checkout.

```powershell
docker compose stop
docker compose up -d --no-build
```

## Project references

- [Project context](docs/PROJECT_CONTEXT.md) describes the running topology, data flow and database initialization.
- [Roadmap](docs/ROADMAP.md) defines M0 through M7 and their acceptance criteria.
- [Decisions](docs/DECISIONS.md) records implementation tradeoffs.
- [Contributor instructions](AGENTS.md) and [handoff](HANDOFF.md) cover recovery constraints and verification.
