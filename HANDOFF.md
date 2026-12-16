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

## M3A offline checkpoint — 2026-12-14

The Azure integration was reviewed at commit `f3fd284` with a clean worktree. The existing SDK inventory methods and REST cost query were retained. A read-only provider protocol now defines the inputs to ingestion. The demo seeder remains isolated from the Azure sync path, and Azure failures never select demo data.

The cost query now follows validated ARM continuation links, limits pages to 100, and retries 429 and transient server responses up to four attempts with bounded delays. Subscription discovery uses the ARM list contract and follows validated links. Inventory uses SDK pagers. Sync starts from a two-day overlap after the last successful run, and cost/resource upserts retain their unique keys. Empty resource IDs are normalized for repeatable cost upserts. Ingestion failures roll back partial writes, record a generic error without credential text, and skip downstream analysis. Unavailable VM CPU metrics raise an error instead of inventing idle utilization. These are local implementation checks only.

Offline tests passed 12/12 in Docker after the final backend build. The new mocked contract tests exercised paginated cost results, a 429 retry, and 401/403 failures without demo fallback. Docker was restarted for this test run. The demo smoke test passed after restarting the frontend; its first attempt ran while the proxy was still starting and failed. Live Azure authentication, discovery, cost ingestion, inventory, metrics, and end-to-end idempotence remain unverified because there is no active subscription. Browser flows remain pending from M2. The user requested M3B be deferred until a subscription is active.

## M3A offline acceptance follow-up

A disposable PostgreSQL database was migrated with Alembic and used for the full backend suite. The final run passed 17/17 tests. Three integration tests synchronized real SQLAlchemy records repeatedly, revised an overlapping cost value, checked counts and expenditure, rejected the reserved demo subscription, and confirmed other subscriptions stayed empty. They also injected inventory and database-write failures, verified that costs and checkpoints rolled back, and successfully retried. A separate test failed the provider after a prior successful sync and confirmed its checkpoint and total were unchanged. A mocked Azure query failed on its second page and raised without returning partial rows. The disposable database was removed after each test run.

The failure path originally called `rollback()` inside a caller-managed transaction and could not persist its failure log. It now uses a nested transaction so partial ingestion rolls back while the failure record remains writable. The final cached backend image was started. `alembic check` reported no upgrade operations, the local demo smoke test passed, and `git diff --check` passed.

Browser flows remain pending because the available browser session could not complete login autonomously without exposing the private demo password. The authenticated proxy smoke test covers the application API behavior. Live Azure verification remains deferred to M3B.

## M4 offline checkpoint — 2026-12-15

The repository was clean at commit `7547ab5` on `main`; origin was `https://github.com/thisisitmeraj/CloudCostOptimizer.git`. M4.1 added reproducible synthetic forecast and labelled anomaly datasets with trend, weekly seasonality, noise, spikes, missing days, and a spending shift. M4.2 added rolling-origin comparison of naive, seasonal naive, linear regression, and lightweight gradient boosting. Validation scores observed dates only; missing history uses past observations. The seed-42 five-fold benchmark selected seasonal naive: MAE 9.40, RMSE 20.35, WAPE 4.98%. M4.3 compared MAD with Isolation Forest on seed-17 labels: MAD precision 0.571, recall 0.471, F1 0.516; Isolation Forest 0.438, 0.412, 0.424. These are synthetic results only. Detailed metrics and limits are in [docs/ML_EVALUATION.md](docs/ML_EVALUATION.md).

M4.4 added observed seven-day service/resource cost attribution without inferred utilization or savings. M4.5 added guarded forecast-evaluation and intelligence endpoints and React views. Cross-subscription requests to the new routes returned 403 in the authorization suite. No migration or new Python dependency was needed.

Verification: the backend suite passed 27/27 tests in a disposable PostgreSQL database; `alembic upgrade head` and `alembic check` passed with no drift. The local frontend built successfully with the existing large-bundle warning. The authenticated proxy smoke test passed readiness, login, refresh, access control, analytics, waste, recommendations, M4 forecast generation/evaluation, anomalies, attribution, three forecast periods, and CSV download. The Docker registry timed out resolving `python:3.12-slim` on two build attempts, so runtime verification used the existing backend and frontend images with current source and built assets mounted via `docker-compose.m4-verify.yml`. This verifies the local code path but does not constitute a fresh Docker image build.

The stack was started with the M4 verification override; all four containers were healthy. `/intelligence` returned HTTP 200 through the frontend. The final smoke test passed after the last frontend build, and `git diff --check` found no whitespace errors. The disposable M4 database was dropped; named application volumes were preserved. Browser interactions remain unverified. M3B and any live Azure accuracy assessment remain deferred until an active subscription exists. No commit or push was made.

## M5 offline checkpoint — 2026-12-15

Before editing, path `C:\Users\LENOVO\Desktop\Cost optimizer`, project `CloudCostOptimizer`, origin `https://github.com/thisisitmeraj/CloudCostOptimizer.git`, and HEAD `a74f47e` matched the request; the worktree was clean. Two bounded workers ran concurrently on the anomaly benchmark and pure FinOps calculations while the root handled API, persistence and UI.

Evidence-based waste analysis now distinguishes confirmed attachment evidence, suspected low measured utilization, and insufficient telemetry. Legacy waste descriptions no longer assert inactivity from stale inventory or invent a fallback disk cost. Read-only FinOps endpoints expose budget outlook, scenarios, conflict-aware ranking and action status. Action tracking is local only, with transitions from proposed through verified; verification requires complete equivalent 30-day observed periods. The additive `0002_optimization_actions` migration was validated in a disposable database and applied to the preserved local database, which reports `0002_optimization_actions (head)`.

The seasonal residual anomaly detector used seed 17 for threshold calibration (4.0) and separate seed 29 for evaluation. In Docker it achieved precision 0.593, recall 1.000 and F1 0.744; MAD on the same evaluation set achieved F1 0.563. The API selected the seasonal detector. These are synthetic results only. See [docs/M5_FINOPS.md](docs/M5_FINOPS.md).

Fresh backend and frontend Docker builds passed sequentially using cached dependencies. The disposable database passed `alembic upgrade head`, `alembic check` and 34/34 backend tests, including existing ingestion tests. A targeted rerun passed three subscription-authorization tests after adding FinOps mutation denial cases. All four local containers were healthy. Authenticated proxy smoke passed readiness, login, refresh, costs, waste, recommendations, forecasts, anomaly and attribution, FinOps endpoints including simulation and conflict-aware ranking, and CSV report download. `git diff --check` found no whitespace errors. New files were scanned for credential patterns without printing values; no matches were found. The disposable database was dropped and named volumes preserved. Browser authentication and action status transitions were not exercised end to end. M3B and live Azure accuracy remain deferred. No cloud mutations, volume deletion, commit or push occurred.

## M6 offline checkpoint — 2026-12-16

Before editing, path `C:\Users\LENOVO\Desktop\Cost optimizer`, project CloudCostOptimizer, origin `https://github.com/thisisitmeraj/CloudCostOptimizer.git`, and HEAD `766405b` matched the request; the worktree was clean. Two development workers used separate persistence and frontend files while the root implemented orchestration and API endpoints.

M6.1–M6.2: fixed typed goals, a sealed capability registry, structured specialist outputs and an optional unused LLM provider interface were added. The current engine is deterministic and offline. M6.3: three independent specialists run with separate database sessions under a semaphore; risk and verification follow. Timeout, retry and cancellation handling are bounded. The demo benchmark measured 0.207 s sequential and 0.208 s concurrent with timestamped overlap; no speedup was observed. M6.4: revision `0003_workflows` adds runs, outputs, attempts, checkpoints, events and approval records. The application database is at `0003_workflows (head)`. M6.5–M6.6: approval binds user, run/subscription, plan version, plan/action digests and a 15-minute expiry. Simulated execution is one-time and never mutates Azure. M6.7: the React Agent Control Center was built and its page rendered in an isolated browser; that browser session had no active subscription, so authenticated browser controls were not exercised.

Disposable-database Alembic upgrade/check and the final **39/39 backend tests** passed, including plan tampering, user mismatch, expiry, replay, timeout, retry and execution overlap. The disposable database was dropped. Fresh backend/frontend images built sequentially. Authenticated proxy smoke passed the six-agent workflow, checkpoint, idempotent submission, approval, labelled local simulation, replay denial, stale-plan denial and restart with a second checkpoint; the existing demo smoke also passed. The first smoke attempt immediately after backend replacement received a transient 502 during startup; the repeat passed. `git diff --check` passed. Credential-pattern scanning found a password variable reference in the smoke script, which reads the private local `.env` at runtime; no credential value was added to tracked files or output. See [docs/M6_AGENTIC.md](docs/M6_AGENTIC.md). Real LLM reasoning, browser-authenticated workflow controls, live Azure and M3B remain unverified/deferred. No commit or push was made.
