# Working on CloudCostOptimizer

Read [HANDOFF.md](HANDOFF.md) for the latest verified state and [docs/PROJECT_CONTEXT.md](docs/PROJECT_CONTEXT.md) for the application layout. Update the handoff when verification results or blockers change.

- Use Docker Compose from the repository root. Build the backend and frontend sequentially on the 8 GB development machine. Reuse the local image cache.
- Preserve the existing Compose project name and named volumes. Use `docker compose stop` to pause the stack. Removing the database volume destroys its contents.
- Use synthetic data for local recovery. Keep real Azure credentials, tenant data and remediation outside this workflow. Keep tokens, passwords and rendered Compose secrets out of logs and commits.
- Place route handling in `backend/app/api/v1`, validation in `schemas`, database records in `models` and calculations in `services`. Use the shared API client in `frontend/src/api`.
- Check both an authorized request and an access-denied case after authentication or authorization changes. Use an isolated database for tests that mutate data.
- Verify startup using the readiness endpoint, exercise the frontend API proxy and record which features actually ran. Label source inspection separately from runtime evidence.
- Obtain owner approval before committing or pushing. Cloud deployment, infrastructure creation and live remediation are outside the recovery scope.
