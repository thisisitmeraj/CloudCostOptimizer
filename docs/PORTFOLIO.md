# CloudCostOptimizer — portfolio notes

## Project descriptions

**Short:** Built a subscription-scoped FinOps dashboard that explains synthetic cloud costs, evaluates forecasts and anomalies, and requires human approval before any locally simulated optimization action.

**Detailed:** CloudCostOptimizer combines React/TypeScript charts with a FastAPI, PostgreSQL and Redis backend. Cost ingestion, inventory and measured utilization feed forecasting, anomaly detection, attribution and evidence-based waste assessment. A durable six-specialist deterministic workflow records attempts, plans and audit history; approval binds a user and plan version before a one-time simulation. Offline Azure SDK contract tests and deployment templates describe the path toward cloud integration, while live Azure, external LLM and production deployment remain unverified.

## Resume bullets

- Built a subscription-isolated FastAPI/React FinOps platform and verified **67/67 backend tests** plus **21/21 isolated Playwright tests**, including authorization, refresh replay, approval gates and synthetic report downloads.
- Removed a resource-metric N+1 query and added a query-plan-backed PostgreSQL index; in two bounded synthetic local runs, mixed throughput measured **10.09 → 16.65 requests/s** (+65.0%) and waste-evidence median latency **684.26 → 34.13 ms** (95.0% lower). Small samples and host variance limit causal claims.
- Implemented rolling-origin forecast selection and held-out anomaly evaluation: seasonal naive achieved **MAE 9.40** on a synthetic series; a seasonal-residual detector reached **F1 0.744** versus the earlier MAD baseline **0.516** on documented synthetic evaluation data. These are not live Azure accuracy claims.

## Interview questions and answers

**Why not call this an autonomous cloud optimizer?** The application can rank and simulate actions, but execution is local. Real Azure mutation would require separate cloud authorization, review, rollback and outcome measurement. Approval is bound to the user, subscription, plan version and action digest.

**How do you prevent cross-tenant reads?** Route guards resolve the requested subscription and the actual record parent, validate ownership or privileged role, and scope data queries. Backend tests and the isolated browser suite include foreign-subscription denial and rapid switching.

**Why choose seasonal naive over a more complex forecast model?** Five rolling-origin folds on the seed-42 synthetic fixture gave seasonal naive the lowest measured MAE (9.40 versus 12.25 for linear regression and 11.85 for gradient boosting). Model selection uses observed validation errors, not model complexity. It may change on real data.

**What does “six agents” mean here?** Six bounded specialist roles run a deterministic orchestration engine with typed capabilities and persisted evidence. Three independent roles can overlap; risk and verification follow. A recorded local run showed overlap but no speedup. The optional LLM adapter is advisory and unverified with a real provider.

**How are outages and retries handled?** PostgreSQL persists sessions, workflow attempts, checkpoints and audit events. Refresh fails closed when Redis is unavailable, while existing authenticated reads and logout can continue; an isolated backend restart recovered authenticated reads. Idempotency keys and one-time approvals prevent duplicate simulated actions.

**What would you verify before production?** Live subscription ownership and ingestion, real forecast calibration, dependency and container scans, Terraform provider validation, Kubernetes rollout and secret sync, database restore, release rollback, capacity, and accessibility/error states. The Pillow advisory is still open.

## Trade-offs and challenges

| Choice or challenge | Engineering response | Limit |
| --- | --- | --- |
| 8 GB development machine | Sequential image builds, one-worker browser tests, bounded two-client benchmark | No production load claim |
| Synthetic costs versus live credentials | Reproducible fixtures, isolated databases, explicit source labels | Live Azure reconciliation deferred |
| Specialist orchestration | Lightweight deterministic asyncio engine and durable SQL records | No measured concurrency speedup in the recorded run |
| Fast report and waste reads | Scoped SQL query and plan-backed `(subscription_id, usage_date)` index | Individual EXPLAIN runs do not prove production gain |
| Approval and replay safety | Revocable sessions, plan-bound approval, one-time simulation | No real remediation workflow |
| Cloud release templates | Default-off pipeline and offline manifest checks | Terraform provider, AKS runtime and release pipeline unverified |

## Five-minute demonstration

1. **0:00–0:45 — Set scope.** Show the demo subscription badge and explain that every displayed financial value is synthetic. Point to the local-only architecture.
2. **0:45–1:30 — Explore costs.** Open Overview and Cost Explorer. Show the selected subscription, trend and service/resource attribution without claiming a root cause from cost alone.
3. **1:30–2:15 — Show intelligence.** Open Forecast and Intelligence. Explain rolling-origin backtesting, selected model, interval and anomaly evidence. Cite the synthetic MAE/F1 values and their limits.
4. **2:15–3:15 — Investigate waste.** Show evidence levels, recommendation assumptions and a read-only what-if scenario. Distinguish projected savings from observed savings.
5. **3:15–4:30 — Run a workflow.** Submit an investigation goal in Agent Control. Inspect six specialist outputs and the checkpoint, then show that execution is unavailable until approval. Approve and run only the labelled local simulation; show the audit event.
6. **4:30–5:00 — Close with verification.** Show the isolated 67/67 backend and 21/21 browser checkpoint in [HANDOFF.md](../HANDOFF.md), then identify open cloud, scan and production-capacity gates.

**Elevator pitch:** “CloudCostOptimizer turns cloud cost records into explainable, subscription-safe FinOps decisions. It compares lightweight ML against baselines, exposes evidence behind recommendations, and records approval-first simulations—while clearly separating verified offline behavior from future Azure deployment.”

Source evidence: [ML evaluation](ML_EVALUATION.md), [M5 anomaly results](M5_FINOPS.md), [M6 workflow contract](M6_AGENTIC.md), [M7D performance](M7D_PERFORMANCE.md) and [deployment limits](M7E_DEPLOYMENT.md).
