# M6 offline approval-first workflows

## Engine decision

[LangGraph](https://langchain-ai.github.io/langgraph/concepts/persistence/) provides checkpointers, durable execution and human-in-the-loop controls. M6 uses a small deterministic asyncio workflow with PostgreSQL records because its fixed six-agent sequence and local simulation need no LLM graph runtime or paid provider. This avoids a new dependency on the 8 GB laptop. `OptionalLLMProvider` is a typed extension point only; no LLM reasoning ran. All current plans are labelled `deterministic_offline`.

## Contracts and permissions

The coordinator accepts one of four fixed goals and builds a structured plan. Investigation reads cost attribution, Forecast reads the existing evaluated forecast, Optimization ranks explicit M5 schedule scenarios, Risk reports budget and approval requirements, and Verification separates previously observed savings from simulations. A fixed capability registry lists each role's allowed operations. No role can call arbitrary tools or mutate Azure resources. External strings and stored labels are treated as data; goal validation and the sealed tool map prevent them from changing execution policy.

Three independent specialists run under a semaphore of three with separate database sessions. Risk and Verification run after those results. Each specialist has a 15-second timeout and one retry; attempts, error codes and timestamps are persisted. The coordinator persists the plan, events and a checkpoint. Interrupted or failed runs can restart with new attempt numbers. Failed specialist evidence remains visible in the run history.

## Approval and simulation

Runs progress from queued to running, then awaiting approval, completed without an action, or failed. Approval is restricted to an authorized engineer or admin and binds the approving user, subscription through the run, plan version, SHA-256 digest of the plan and top action, and a 15-minute expiry. Execution checks all bindings and consumes the approval once. Revision increments the plan version, invalidating prior approvals. Execution writes only a local `simulated_execution` event and an approved M5 action record; it does not implement the action or claim verified savings. A real-world outcome still requires the existing equivalent-period verification path.

## Measured offline behavior

The demo workflow produced six structured agent outputs and a durable checkpoint. Proxy smoke tests passed idempotent submission, revision/restart with additional checkpoint and outputs, approval, labelled simulated execution, replay denial and stale-plan denial. A Docker benchmark on the demo subscription measured sequential specialists at **0.207 s** and concurrent specialists at **0.208 s**. Timestamped intervals overlapped; CPU-bound forecasting meant this run showed no speedup. This is one local measurement, not a throughput claim.

M3B, live Azure execution and actual LLM reasoning remain unverified and deferred. No cloud remediation is enabled.
