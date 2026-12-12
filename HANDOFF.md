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

## M2 checkpoint from commit 271cafa

1. Credential audit. Scanned committed paths for private key blocks, common cloud key patterns, and credential assignments without printing values. No actual committed credential was identified. Matches were configuration defaults and the example environment file.
2. Data isolation. Protected cost, waste, recommendation, forecast, alert, budget, and report routes by subscription ownership. Collection requests from non-administrators require a subscription ID. Direct record routes resolve the parent subscription before access. Subscription listing returns only owned entries for non-administrators. The frontend supplies a scoped subscription for its collection calls.
3. Tests. Cross-user requests to eight collections and seven direct record or mutation routes returned 403 in isolated API tests. The backend suite passed 10 tests. The local API smoke test passed after rebuilding both application images.
4. Migrations. Added an Alembic baseline. Validated and stamped the populated application schema at `0001_baseline`; `alembic check` found no drift. A disposable database accepted `alembic upgrade head` and contained 14 tables, including Alembic's version table. The disposable database was removed.
5. Authentication review. Access tokens require a valid UUID subject, expiry, and access type. Role checks protect mutations. Login, registration, and refresh have per-IP rate limits in process memory. Azure sign-in checks a short-lived state cookie. Shared Redis-backed limits, PKCE, refresh-token revocation, and organization membership remain future security work.
6. Cost comparison. The previous-month baseline now covers the same elapsed day count as the current month, capped at the previous month's end. A regression test passed for December 12 versus November 12.
7. Browser verification. The local login form rendered in both the in-app browser and Brave. Browser control in Brave was interrupted by user input before authentication completed, so dashboard, forecast, recommendation, and report download browser interactions remain unverified. The demo password was cleared from the host clipboard. API-level flows and frontend proxy were verified by `scripts/check_local_demo.py`.

The backend remains at localhost port 8001 and the frontend at port 3000. All changes from this M2 pass are uncommitted. The frontend build retained its existing large-bundle warning.
