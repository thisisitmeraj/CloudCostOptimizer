# M7C isolated end-to-end testing

## Architecture and reproduction

`scripts/e2e/run.ps1` starts Compose project `cco_m7c` with `docker-compose.e2e.yml`. It uses separate named volumes, ports 3100/8101/5543/6389, and the `costoptimizer_e2e` database. Each run stops the E2E application, resets only that database, applies Alembic, seeds two synthetic users and three subscriptions, builds backend then frontend, and runs Playwright with one worker. It generates a fresh test password in memory. The default command stops the isolated stack afterward:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/e2e/run.ps1
```

Use `-KeepStack` only for investigation, then stop it with `docker compose -p cco_m7c -f docker-compose.yml -f docker-compose.e2e.yml stop` after setting an ephemeral `E2E_TEST_PASSWORD` for Compose interpolation. `scripts/e2e/check_backend.ps1` creates and drops a second disposable database for Alembic and the complete backend suite. The application project's `costoptimizer` database and named volumes were preserved.

Playwright uses the installed Chrome Chromium engine, one worker, accessible role selectors, response interception instead of sleeps, and failure-only screenshots and traces in ignored `frontend/test-results`. `frontend/playwright-report` is ignored. The bundled Chromium download stalled and was not used. Run commands from the repository root.

## Coverage matrix

| Area | Automated evidence | Limits |
| --- | --- | --- |
| Auth and ownership | Login/logout, invalid credentials/token, protected route, account switch, authorized/foreign/anonymous cost API, selector ownership | Expired real JWT clock path not exercised in browser |
| Subscription races | Two owned subscriptions, persisted selection, held Alpha response released after switching to Beta, Beta amount remains displayed | One controlled late response; no repeated rapid-switch stress run |
| Financial UI | Overview and Cost Explorer amount compared with authenticated API, forecast/anomaly analysis, waste, recommendations, alerts, read-only scenario, CSV generation/download | Some empty/error states and every numeric card not asserted |
| Agent workflows | Natural goal, six-role evidence, persisted checkpoint, approval, rejection, simulated execution and one-time control disappearance | Mock LLM advice, malformed provider, timeout, forged references, stale plan and restart recovery remain backend contract tests, not browser E2E |
| UI and accessibility | Ten routes, no page exceptions or HTTP 5xx during navigation, desktop/tablet/mobile navigation, mobile overflow, theme persistence, skip link, accessible labels | Focus management beyond skip link, full accessibility audit, and all pages at all widths not covered |

The pre-existing 50 backend tests cover provider validation/fallback, approval replay/tampering, authorization and recovery. Browser tests do not imply real LLM connectivity or live Azure verification.

## Observed verification

At clean baseline `5647a5f`, path and origin matched CloudCostOptimizer. Docker Engine 29.5.3 and the preserved four-service application stack were healthy. The first E2E attempt hit Compose port merging; `!override` isolated all host ports. The next run exposed test emails rejected by login validation. Subsequent runs revealed a synthetic resource lacking a matching cost record for simulated execution, ambiguous selectors, and a 30-second whole-test limit for a multi-page analysis test under host load. These fixture/test defects were corrected without changing product code.

After correction, the full suite passed **16/16 in 1.8 minutes**, then **16/16 in 2.4 minutes** from a newly reset E2E database. No skips or retries were configured. An earlier 15/16 pass timed out in the multi-page financial test, so that test has a 90-second limit; its two final runs took 12.3 and 15.5 seconds. No failure screenshot is presented as a product defect. Frontend TypeScript checking and production Docker build passed; Vite retained its existing 1,049.63 kB chunk warning. Alembic upgrade and drift check passed in `costoptimizer_m7c_pytest`; **50/50 backend tests passed in 29.5 seconds**, and that disposable database was dropped.

The preserved application frontend answered readiness, but automatic approval review rejected running the existing M6/M7B smoke scripts against it because they create workflow records in the application database. Those exact scripts were not completed in M7C. The isolated Playwright suite exercised corresponding approval and simulation behavior. Genuine external LLM calls and live Azure checks remain deferred.

Final `git diff --check` passed, and a filename-only credential-pattern scan of changed and new source files found no credential-like literals. The isolated stack was stopped with volumes retained; the preserved application stack remained healthy. Milestone acceptance is **conditional** on the owner accepting the documented browser coverage gaps and the unrun preserved-stack smoke scripts.

M7D follow-up closed two specific browser gaps in an isolated 21/21 Playwright run: repeated Alpha/Beta selection settled on the last subscription after reload, and a mocked advisory API response was labelled as partial LLM advice while execution controls remained gated. The latter verifies frontend rendering only, not a real provider or backend validation. The M6 and M7B smoke scripts passed against the isolated synthetic fixture. Other error/empty states, full accessibility coverage, and live provider behavior remain outside that run.
