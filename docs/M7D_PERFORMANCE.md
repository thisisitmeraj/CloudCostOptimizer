# M7D Prompt 2 — Performance and resilience (2026-12-25)

## Scope and reproducibility

All intrusive work used the separate `cco_m7c` Compose project and its disposable `costoptimizer_e2e` database. The preserved `costoptimizer` database and named volumes were not benchmarked, reset or deleted. The old M7D Prompt 1 image supplied the baseline; the rebuilt Prompt 2 backend supplied the comparison. Before each run, only the E2E database was recreated, migrated, seeded with `python -m scripts.seed_e2e_data`, then extended with [seed_m7d.sql](../scripts/perf/seed_m7d.sql) and `ANALYZE`. The resulting shape was 27,180 cost rows, 303 resources and 600 CPU observations across Alice's two subscriptions and a foreign user's subscription. UUIDs were fresh in each reset; the shape and dates were equivalent, not byte-identical. No live Azure data or paid API was used.

Run the disposable fixture setup in [run.ps1](../scripts/e2e/run.ps1) with `-KeepStack`, then, **only on `cco_m7c-postgres-1`**, load the synthetic extension with `Get-Content scripts/perf/seed_m7d.sql -Raw | docker exec -i cco_m7c-postgres-1 psql -v ON_ERROR_STOP=1 -U postgres -d costoptimizer_e2e`. Set `E2E_TEST_PASSWORD` to the same private value used by that isolated fixture, then run `python scripts/perf/benchmark_local.py --output docs/perf/<run>.json`. The script refuses other URLs, caps iterations at 30 and concurrency at 3, checks readiness and foreign-subscription denial, and sends no real cloud request. Default measured workload: 20 iterations, two concurrent requests, ten login requests, ten dashboard composites of eight requests, 20 requests for each of six feature endpoints, and three workflow create/start pairs: **216 HTTP requests**. Throughput counts HTTP requests; dashboard percentiles measure the full eight-request composite. Workflow writes are synthetic and disposable. The baseline JSON was captured before optimizing; rerunning current code produces a new optimized run, not the historical baseline.

Raw captures: [baseline.json](perf/baseline.json), [optimized.json](perf/optimized.json), [SQL plan before](perf/explain_before.txt), [SQL plan after](perf/explain_after.txt). Percentiles use nearest rank. With 20 endpoint samples, ten composites, and six workflow requests, p99 is essentially the maximum and cannot establish a stable tail latency. Measurements include local proxy, Docker scheduling and client overhead. No historical measurements were inferred.

## Bounded HTTP results

All values are actual captured results in milliseconds. Each cell is baseline → optimized. RPS is measured within that workload batch, rather than a production capacity claim.

| Workload | p50 | p95 | p99 | RPS | Errors |
| --- | ---: | ---: | ---: | ---: | ---: |
| Login | 569.37 → 340.76 | 1211.26 → 1482.31 | 1211.26 → 1482.31 | 3.34 → 3.40 | 0 → 0 |
| Dashboard composite (8 requests) | 2343.65 → 1008.98 | 3999.97 → 2024.14 | 3999.97 → 2024.14 | 19.99 → 39.50 | 0 → 0 |
| Cost summary | 24.48 → 20.00 | 27.50 → 23.78 | 27.93 → 24.98 | 78.90 → 95.62 | 0 → 0 |
| Paginated cost records | 22.41 → 16.87 | 29.93 → 21.50 | 30.95 → 21.95 | 82.06 → 110.92 | 0 → 0 |
| Daily cost trend | 26.70 → 17.77 | 41.98 → 19.79 | 50.27 → 19.81 | 65.07 → 107.63 | 0 → 0 |
| Forecast evaluation | 382.23 → 342.89 | 524.74 → 461.22 | 527.98 → 482.79 | 5.06 → 5.57 | 0 → 0 |
| Recommendations | 24.73 → 16.10 | 29.83 → 18.67 | 30.27 → 19.78 | 78.30 → 117.35 | 0 → 0 |
| Waste evidence | 684.26 → 34.13 | 764.24 → 125.34 | 766.00 → 130.93 | 2.95 → 38.10 | 0 → 0 |
| Workflow create/start | 73.71 → 191.45 | 1021.69 → 1501.64 | 1021.69 → 1501.64 | 2.29 → 1.91 | 0 → 0 |

Overall: **216/216 successful**, 10.09 → 16.65 HTTP requests/s (**+65.0%**) in the mixed sequential batches. Waste evidence improved sharply after removing its N+1 queries. Workflow p50/p95 and login p95 regressed in these small samples; no uniform latency improvement is claimed. An image rebuild resolved a newer digest for floating `python:3.12-slim`, and host scheduling/cache state also varied, so the aggregate change cannot be assigned solely to code.

Single `docker stats --no-stream` samples while each run was active, not peak or time-matched resource curves:

| Container | Baseline CPU / RAM | Optimized CPU / RAM |
| --- | ---: | ---: |
| Backend | 102.28% / 189.8 MiB | 66.48% / 179.5 MiB |
| PostgreSQL | 27.13% / 64.73 MiB | 19.40% / 69.89 MiB |
| Redis | 9.00% / 4.227 MiB | 0.68% / 4.508 MiB |
| Frontend | 0.20% / 7.793 MiB | 0.29% / 7.59 MiB |

These snapshots show no sustained memory pressure, but cannot support a CPU efficiency conclusion. The local container memory limit reported 3.772 GiB; the machine has 8 GB RAM.

## Query and application changes

- `waste-evidence` previously loaded all scoped resources then queried the latest CPU metric once per resource (201 metrics selects for Alice's 200 synthetic resources plus one fixture resource). It now loads the latest CPU row for each scoped resource with one joined PostgreSQL `DISTINCT ON` query and maps those rows within the request. The new regression test asserts one metric SELECT, latest-value semantics, missing-metric handling and exclusion of a foreign subscription. No utilization or savings is fabricated.
- `budget-outlook` now returns immediately when the subscription has no budgets, avoiding an unnecessary forecast evaluation. A regression test asserts evaluation is skipped.
- PostgreSQL `EXPLAIN (ANALYZE, BUFFERS)` on the isolated data showed a date-only index scan for the scoped paginated cost query: 122 shared buffer hits, 0.852 ms execution, and 100 filtered rows; its count used 487 buffer hits, 3.691 ms. A trial `(subscription_id, usage_date)` index produced a scoped backward scan and index-only count, so new revision `0005_cost_scope_date_index` and model metadata add it. On the fresh migrated database, the same query shapes used 22 hits/0.294 ms and 10 hits/2.274 ms respectively; count had zero heap fetches. Single warmed plan runs are evidence of access-path improvement, not production latency guarantees. Previously applied migration files were untouched; `0005` tolerates the index already existing on a fresh metadata-driven `0001` install.
- Existing cost records are paginated with `page` and `page_size`; the benchmark exercised page 1 of 20 rows. Other bounded endpoint payloads and schema contracts were left intact. Database session dependencies continue to commit before response and maintain Prompt 1 authorization behavior. The new metric query is bound to the authorized subscription.
- SQLAlchemy's existing `pool_size=10`, `max_overflow=20` and one Uvicorn worker were retained. At two concurrent clients there was no measured pool exhaustion or memory pressure. Raising worker counts or pool size on an 8 GB laptop would increase resource use without a demonstrated bottleneck.
- A cross-request subscription cache was not added. Cost ingest, workflow actions and budget state change; safe invalidation and tenant keying would add complexity without an observed repeated-read bottleneck. The only map added is request-local.
- Source review found eight distinct overview API requests and four distinct Cost Explorer requests; no duplicate identical request was confirmed. Recharts renders bounded day series in responsive containers. No frontend source or API contract changed in Prompt 2. TypeScript and production build passed. Current initial entry file is 577,783 bytes versus the pre-split 1,049,631-byte file (45.0% smaller); the prior Prompt 1 measurement was 576,485 bytes (45.1% smaller). Vite still warns about a chunk above 500 kB. No browser rendering benchmark was performed.

## Resilience and verification

The [isolated resilience probe](../scripts/perf/check_resilience.ps1) authenticated, then stopped **only** `cco_m7c-redis-1`: readiness 200, existing authenticated read 200, refresh 503 (fail closed), logout 204, and the logged-out access token then returned 401 after Redis restarted. Restarting **only** the isolated backend returned it to healthy; readiness, new login and authenticated scoped cost read returned 200. Provider timeout behavior was exercised in the 67-test backend suite with mocked provider calls; no paid provider was contacted. These tests do not establish behavior under prolonged outage or high concurrency.

The rebuilt backend passed **67/67 tests**; disposable Alembic fresh upgrade, drift check, downgrade to `0003`, re-upgrade with an existing user retained, and second drift check passed. The full isolated Playwright suite passed **19/19** after resetting only the E2E database to its standard fixture. Frontend `npx tsc --noEmit` and `npm run build` passed. Both benchmark runs returned foreign-subscription denial 403 and zero request errors. Security and approval paths were exercised by existing backend and browser regressions; no Prompt 1 security control was relaxed. Docker Scout image CVE scanning and the Pillow advisory remain open from [Prompt 1](M7D_HARDENING.md). No real Azure action or LLM call was performed.

The production performance impact remains unverified. In particular, these small synthetic datasets do not represent real tenant distributions, p99 tails, multi-worker contention, cold caches or remote network latency. Further capacity tuning should wait for representative data and a controlled environment.

## Final workflow latency follow-up — 2026-12-25

The six-request workflow create/start batch in the main benchmark had p50 73.71 → 191.45 ms and max 1021.69 → 1501.64 ms. A separate six-request follow-up on the isolated standard E2E fixture returned zero errors, individual latencies 131.54, 639.89, 59.88, 690.62, 81.28 and 395.55 ms, nearest-rank p50 131.54 ms, and max 690.62 ms. It used [check_workflow_latency.py](../scripts/perf/check_workflow_latency.py) after the final browser suite. The fixture was smaller than the performance fixture and host conditions differed, so this check neither proves nor eliminates a workflow regression. No workflow optimization was made without stronger evidence.
