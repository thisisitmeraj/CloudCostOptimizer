# Recovery checkpoint

## 2026-12-12

Initial inspection found a clean checkout of `main` at `c49116c`. The existing database contained 13 tables and zero users or subscriptions before seeding. Existing modifications from the recovery session are uncommitted.

The root `.env` has been initialized on this checkout. Compose now reads local secrets, binds ports to loopback and retains the existing named volumes. The API contract, current architecture and milestone criteria have been documented. All 17 relative Markdown links in the root guides and `docs/` resolved when checked.

## Verified local runtime

- The old backend container pointed to an unavailable image digest and had exited with code 255. `docker compose build backend` succeeded with cached dependency layers. `docker compose up -d --no-build backend` recreated it.
- An unrelated `gov-bridge` Python process occupied host port 8000. The root `.env` now sets `BACKEND_HOST_PORT=8001`, and Compose publishes the backend only at `127.0.0.1:8001`. Container networking and the frontend proxy still use backend port 8000.
- PostgreSQL, Redis, backend and frontend are all healthy in `docker compose ps`. Backend `/api/v1/health/ready` returned `{"status":"ready","database":"connected"}`; `/api/docs` returned 200.
- `docker compose build frontend` succeeded. Frontend routes `/`, `/login`, `/waste`, `/recommendations`, `/forecast`, `/alerts`, and `/reports` returned 200. The frontend proxy readiness endpoint returned 200.
- `docker compose exec -T backend python -m unittest discover -s tests -v` passed all 6 tests.
- `docker compose exec -T backend python -m scripts.seed_demo_data` created the reserved simulated subscription. `python scripts/check_local_demo.py` passed readiness, login, refresh, unauthenticated denial, costs, waste, recommendations, three forecast periods, and CSV report download through the frontend proxy.
- `git diff --check` found no whitespace errors. The source tree remains uncommitted.

Local URLs are http://127.0.0.1:3000 for the dashboard, http://127.0.0.1:8001/api/docs for API documentation, and http://127.0.0.1:8001/api/v1/health/ready for direct readiness. Sign in as `demo@example.com` using the private `DEMO_PASSWORD` in root `.env`.

## Remaining scope

The local forecast used the sklearn fallback because the lightweight backend image omits Prophet. Live Azure integration, cross-user subscription isolation and schema migration tooling remain for later milestones. Browser interaction was not exercised; route delivery and API behavior were verified by HTTP requests. The Vite build reported a bundle size warning.

Run commands from the repository root. Preserve the existing Compose project name and data volumes when resuming on the same machine. See [README.md](README.md) for startup and [docs/ROADMAP.md](docs/ROADMAP.md) for milestone criteria.
