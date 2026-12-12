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
