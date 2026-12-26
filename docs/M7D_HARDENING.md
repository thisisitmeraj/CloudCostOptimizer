# M7D security and performance checkpoint

## Scope and baseline

The clean starting commit was `5abc519` in the CloudCostOptimizer checkout. Docker Engine 29.5.3 reported four healthy application services, and readiness through the frontend proxy returned HTTP 200 with PostgreSQL connected. Runtime tests that write data use the existing `cco_m7c` project and its disposable databases.

## Threat model and priorities

| Priority | Trust boundary | Finding and treatment |
| --- | --- | --- |
| High | Authenticated users and another subscription's records | The authorization dependency previously trusted the first scope it found. It now resolves the record's actual parent and checks that path, query, and body scopes agree before selecting the owner. |
| Medium | Untrusted authentication requests and API errors | Authentication validation errors returned submitted input. These responses now use a generic 422 message. |
| Medium | Password input and stored bcrypt hashes | Verification now applies the same 72 UTF-8 byte limit as password creation. Existing hashes remain usable. |
| Medium | JWT lifetime and test service isolation | Explicit zero lifetime now expires as requested, and tokens at their expiry boundary are rejected. Test runs generate an independent signing key and clear demo and LLM credentials from the test backend environment. |
| High | Browser token storage and server-side session lifetime | Access tokens now require a live PostgreSQL session. Refresh tokens rotate under a row lock. Reuse revokes the session family, and logout deletes its session. |
| Open | External Azure, LLM, and deployment boundaries | Azure ingestion and LLM advice remain outside the runtime checks. Subscription-scoped API access, explicit simulated-action approval, and provider isolation are existing boundaries. |

Prioritization follows OWASP object authorization and password storage guidance. The JWT expiry check follows RFC 7519. [Object authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/) · [Password storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) · [JWT expiry](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.4)

## Frontend performance

The baseline production entry was 1,049,631 bytes of JavaScript, 311,945 bytes when compressed locally with gzip level 6. All authenticated pages were statically imported. Authenticated route modules now load on demand. The shell stays visible while each page loads. These sizes characterize build artifacts. They do not measure page load latency or throughput.

| Build | Initial JavaScript bytes | Gzip level 6 bytes |
| --- | ---: | ---: |
| Baseline | 1,049,631 | 311,945 |
| Route splitting | 576,485 | 185,115 |
| Reduction | 45.1% | 40.7% |

The entry remains above Vite's 500 kB warning threshold. The authenticated dashboard loads a separate chart chunk.

## Verification

The original image passed 50 backend tests in 32.556 seconds and 16 Playwright tests in 2.5 minutes. The disposable PostgreSQL database passed Alembic upgrade and drift checks. Fresh defensive tests against that image failed at the expected ownership, password length, response redaction, and expiry assertions.

The rebuilt images passed 56 backend tests in 23.474 seconds and all 16 Playwright tests in 1.8 minutes, with zero failures or skips. Alembic upgrade and drift checks and frontend TypeScript and production builds passed. Suite timings include host variability and are recorded as verification evidence.

The first pass reported zero npm production dependency advisories with `npm audit --omit=dev`.

## Security continuation

| Area | Implemented or inspected |
| --- | --- |
| Session and signing | Migration `0004_auth_sessions` adds one table. Access checks bind the signed user and session to a live database row. Refresh rotates a single-use identifier under a row lock with a fixed seven-day default session lifetime. Replay deletes the session and commits before returning 401. Logout is idempotent and works with a valid refresh token after access expiry. Chrome and other browsers with Web Locks serialize refresh across tabs. [OAuth security guidance](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.14.2) |
| Roles and object access | Reviewed route registration and ownership for costs, waste, recommendations, forecasts, alerts, budgets, reports, intelligence, FinOps, subscriptions, and workflows. Collection and record reads retain subscription scoping. Mutations keep role and object checks. Admins now provision and initiate Azure ingestion because the service principal and subscription registry are platform-wide. Unscoped waste scans are Admin-only. |
| Request and browser protections | Both ingress and backend cap request bodies at 256 KiB, including streamed input at the backend. API responses use `no-store`, and FastAPI validation errors omit submitted values. API responses deny framing. The frontend policy also restricts scripts and frames. Cross-origin credentials are disabled. Protected operations use explicit Authorization headers or refresh tokens in JSON. The Azure redirect uses a same-site state cookie and clears it after success. |
| Redis | Atomic counters cover login, registration, refresh, Azure sign-in and selected costly analysis operations. Login limits key by trusted connection IP and route. Analysis limits key by authenticated user and route. A bounded connection timeout leads to 503 on limited routes during an outage. Existing session reads and logout use PostgreSQL. |
| Reports | New and previously generated CSVs neutralize spreadsheet formulas at export or download. XLSX writer marks service labels as text. Report downloads resolve paths inside the configured report directory. |
| SQL, logs and rendering | Reviewed ORM filters and the static readiness query for parameter binding. No application HTML injection sink was found in the React source review. SQLAlchemy hides bind parameters, auth validation suppresses input, and Nginx access logging omits query strings. Uvicorn access logging is disabled to avoid duplicating credential-bearing callback queries. |
| LLM | HTTPS destination configuration remains operator-only. Local names and non-public IP literals are refused. Responses are streamed with an envelope size limit and an overall deadline. Automatic redirects and proxy environment inheritance are disabled. The provider receives the classified goal and allowlisted aggregates. Raw goal text stays local. Embedded usage metadata, credential-like output, unbacked numeric claims, and executable fields are rejected. Advice remains separate from approvals and financial calculations. |
| Workflows | Concurrent submissions share the database uniqueness constraint without generating duplicate run records. Execute requires a current approval bound to its run, user, plan and action. Row locks serialize execution and consume approval once. A PostgreSQL transaction advisory lock distinguishes active work from a run abandoned after worker disconnection so an operator can retry. |
| Dependencies and containers | Initial PyPA audit reported findings in ecdsa, python-jose, python-multipart, Starlette and pip. Replaced the JWT library with PyJWT, updated FastAPI/Starlette and pip, and removed unused multipart and SlowAPI packages. Full npm audit returned zero advisories. Compose API and frontend set `no-new-privileges`; the API runs as `appuser`. Host bindings are loopback. Reviewed the Kubernetes templates without deploying them. [PyPA pip-audit](https://github.com/pypa/pip-audit) |

### Deployment notes and remaining risks

- Apply `alembic upgrade head` before starting the updated backend. Pre-migration token pairs require sign-in again because they lack a server-side session. An access token remains a bearer credential while its session is active. Browser storage remains accessible to same-origin scripts.
- Configure an explicit trusted proxy in production. Local Compose limits may share a bucket for clients behind the same proxy. Use private, authenticated Redis and PostgreSQL, and terminate TLS at deployment ingress. Kubernetes templates still need production security contexts, secret provisioning, and pinned image digests. The Nginx master uses the upstream image's root default.
- Docker Scout 1.21.0 required a Docker ID login for the CVE scan. No OS/package CVE clearance is claimed. Optional Azure dependencies and Azure sign-in were outside runtime verification. Azure PKCE and live ownership reconciliation remain deployment follow-ups.
- The LLM URL is an operator trust boundary. DNS is not pinned, and a production egress allowlist is still needed for a deployment with the provider enabled. Existing XLSX files created before this change should be regenerated before use. Spreadsheet CSV re-saving policies vary by client.

### Build and advisory evidence

The patched backend image built. The earlier installed Python environment scan returned no known vulnerabilities at that time. A new scan during this continuation found one Pillow advisory, detailed below. The full npm audit returned zero advisories. Docker Hub timed out while resolving the frontend Node base image. The local production build and TypeScript check passed, and the isolated browser run uses those assets and the updated proxy configuration mounted into the cached Nginx image.

The first fresh migration exposed revision `0001` creating the new table from live metadata. Revision `0001` is restored byte-for-byte to its committed form. Revision `0004` now creates `auth_sessions` only if the table is absent. This accommodates both the baseline's fresh-install behavior and an existing `0003` database without rewriting an applied migration. The baseline design still uses live model metadata, so a future migration program should freeze that schema. The existing application databases and volumes were not migrated or reset during security testing.

### Security continuation verification

The FastAPI upgrade changed request-scoped dependency cleanup timing. A browser workflow creation returned 201 before its database transaction committed, followed by 404 on immediate start. All route database dependencies now use function scope so the commit finishes before response headers. A regression test observes that order, and the formerly failing natural-language workflow passed in the full browser rerun.

In the isolated `cco_m7c` project, fresh Alembic installation and `alembic check` passed. A disposable database was downgraded to `0003`, seeded with an existing user, upgraded to `0004`, checked for drift, and confirmed to retain the user. The complete backend suite passed **65/65** in 21.470 seconds. It covers session expiry and validation, Redis failure responses, body limits, CORS, CSV escaping, LLM boundary cases, ownership, workflow locks and recovery. The real Redis outage probe used two independent clients, whose shared counter returned 1 then 2. During the outage readiness and authenticated reads returned 200, refresh returned 503 with `Retry-After: 5`, logout returned 204, and the revoked access token returned 401. Login returned 200 after Redis restarted.

The first full Playwright run passed 17/19 in 3.0 minutes. One login stalled under host load and one browser-context teardown exceeded its timeout. Neither repeated in a freshly seeded rerun: **19/19 passed in 1.9 minutes**. The suite covered account and subscription isolation, delayed stale responses, report downloads, session replay, idempotent workflow submission, approval and simulated execution, privileged Azure route denial, all desktop routes, responsive navigation, theme persistence and keyboard entry. This is local synthetic verification, not live Azure or LLM execution.

Frontend type checking and the production build passed; Vite retained its large-entry warning. The isolated backend image rebuilt from cached dependencies. The frontend Docker build remained blocked by Docker Hub TLS timeout, so Playwright used the current local production assets and Nginx configuration mounted into the cached isolated frontend image. All four isolated services were healthy after tests, then stopped without deleting volumes to free RAM. Docker Desktop's interruption stopped the preserved application containers; those existing containers were restarted without rebuilding or migration and all four then reported healthy. Preserved backend readiness and frontend HTTP each returned 200. No preserved database was used for mutating tests.

The entire uncommitted source patch was reviewed at its security boundaries. `git diff --check` passed, revision `0001` matched the committed baseline, and a high-confidence literal scan of changed and new files found zero credential matches. The installed frontend lockfile's full npm audit returned zero advisories across all severity levels. Docker Scout 1.21.0 still required a Docker ID login, so no container OS CVE result is claimed. The package audit excludes optional Azure ML dependencies and cannot establish safety of live provider or deployment configurations.

A fresh `pip-audit` in a disposable container from the rebuilt backend image reported **one finding: Pillow 13.0.0, CVE-2026-137940**. The [upstream advisory](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9) describes a process crash only when an application divides or takes the modulo of untrusted mode-I image pixels by `-1` in `ImageMath`. This application imports ReportLab for PDF generation and has no image upload or `ImageMath` call in its source, so that trigger was not found during the source review. The advisory names 13.1.0 as patched, while the [current PyPI release](https://pypi.org/project/pillow/) is 13.0.0. The issue therefore remains open pending a published fixed release and rebuild; the prior clean scan is superseded.

## Final M7D security status — 2026-12-25

The [PyPI release page](https://pypi.org/project/pillow/) was checked again and still listed Pillow 13.0.0 as latest. The advisory remains open; no unverified downgrade or source patch was applied. Docker Scout remains blocked by Docker ID sign-in, so container OS CVEs are not cleared. The final isolated backend suite passed 67/67, including the Prompt 1 security regressions. Both existing M6 and M7B smoke scripts passed using an isolated synthetic account and proxy; they exercised approval, replay denial, simulated execution, disabled-provider fallback, and cross-subscription denial. The M7B result does not verify a real LLM provider.
