# Milestones

The current verification checkpoint is [HANDOFF.md](../HANDOFF.md). Completion requires the evidence in the corresponding row.

| Milestone | Scope | Exit evidence |
| --- | --- | --- |
| M0 | Recover the existing project | Baseline identified, dependencies inventoried, data preserved and sequential build procedure documented. |
| M1 | Functional local application | PostgreSQL and Redis healthy, both images built, sign-in and protected pages exercised through the frontend, core API workflows tested with synthetic data. |
| M2 | Engineering reliability | Security and permission regressions covered by tests, repeatable builds, migration and upgrade checks against a populated test database. Essential fixes accompany M0 and M1. |
| M3 | Live Azure integration | Read-only ingestion reconciled against an authorized subscription with date, currency and source provenance checks. |
| M4 | Forecasts and anomalies | Model and anomaly assessments on time-separated validation data, documented error metrics and comparison with simple baselines. |
| M5 | Advanced FinOps | Kubernetes workload allocation, rightsizing and what-if estimates validated with representative usage and pricing. |
| M6 | Agent-assisted optimization | Auditable investigations, explicit approval before remediation and post-change savings verification. |
| M7 | Production operations | Deployment, rollback, backups, monitoring, load and recovery tests under documented resource targets. |

M3A covers offline Azure contract work and mocked verification. M3B requires an active Azure subscription for read-only reconciliation and credential, permission, pagination, currency, and metric checks against live responses.

M3A offline acceptance has disposable-database tests for duplicate and revised costs, overlapping windows, transaction rollback, checkpoint preservation, retry, and demo separation. Browser-only interaction remains an M2 follow-up. M3B remains blocked on an active Azure subscription.

M4 offline acceptance: [ML_EVALUATION.md](ML_EVALUATION.md) records reproducible synthetic forecast and anomaly benchmarks, leakage controls, selected model, and limits. The current backend suite passed 27 tests in a disposable database, Alembic found no drift, and the local proxy smoke test exercised forecast regeneration and intelligence endpoints. Live-model accuracy remains unverified.

M5 offline work adds evidence levels, conservative/expected/optimistic scenario estimates, conflict-aware ranking, uncertainty-aware budget outlook, local action lifecycle tracking and held-out anomaly evaluation. See [M5_FINOPS.md](M5_FINOPS.md). M6 remains a contract only: no autonomous remediation is enabled. M3B remains deferred.

M6 offline work adds fixed-goal deterministic specialist orchestration, durable workflow and approval records, subscription-scoped control endpoints, and a React control center. [M6_AGENTIC.md](M6_AGENTIC.md) records the engine decision, approval policy and measured overlap. Simulated execution remains local; M3B remains deferred.

M7A UI recovery from clean `a8ca783` adds the hybrid design shell and subscription-safe page behavior described in [M7A_DESIGN_SYSTEM.md](M7A_DESIGN_SYSTEM.md). Final offline verification passed current 39/39 backend tests in a disposable database, Alembic upgrade/check, sequential cached Docker builds, frontend type checking/build, authenticated demo smoke, browser login, report generation/download, and approval-bound simulated workflow execution. Browser light/dark persistence and desktop/tablet/mobile navigation were exercised. Browser switching and stale-response races between two subscriptions remain unverified because the demo account has only one active subscription; backend foreign-subscription denial tests passed. M7B and M3B remain deferred.

M7B adds an optional disabled-by-default LLM advisory boundary to the existing six-role engine. [M7B_LLM_INTEGRATION.md](M7B_LLM_INTEGRATION.md) records the direct-adapter decision, schemas, provider configuration, fallback and security checks. Offline verification passed 50/50 backend tests, Alembic checks, sequential Docker builds, frontend type checking/build, authenticated demo/workflow/fallback smokes and a browser check of the new Agent Control controls. Genuine external-provider acceptance is pending owner-authorized credentials; M3B and M7C remain deferred.

M7C adds a repeatable, isolated [Playwright E2E suite](M7C_E2E_TESTING.md). Two freshly reset database runs passed 16/16 browser tests, including two owned subscriptions and a controlled stale-response race; backend regression passed 50/50 with Alembic in another disposable database. Some browser LLM, failure-state, accessibility and rapid-switch coverage remains open. Existing state-mutating smoke scripts were not rerun against the preserved application database because automatic approval review rejected that target. M3B and live LLM verification remain deferred.

M7D offline verification later passed 67/67 backend and 21/21 isolated browser tests. The Pillow advisory and Docker Scout image scan remain open. [M7E deployment templates](M7E_DEPLOYMENT.md) extend the existing Azure infrastructure and add a default-disabled, approval-gated pipeline; provider validation and a cloud rollout remain prerequisites. M3B remains deferred.

M7F consolidates the offline project into the [README](../README.md), six [architecture diagrams](architecture.md) and [portfolio notes](PORTFOLIO.md). It adds no application capability or new runtime test evidence. The next acceptance gates remain live Azure and LLM verification, provider and Kubernetes runtime validation, executed CI/CD, dependency and container scanning, representative capacity testing, and fuller accessibility/error-state coverage.
