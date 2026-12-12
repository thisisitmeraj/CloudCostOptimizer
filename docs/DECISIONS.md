# Recovery decisions

| Decision | Reason and consequence |
| --- | --- |
| Retain the React/FastAPI/PostgreSQL design and Compose services. | The baseline already defines the user workflows. A local recovery can exercise the existing API contracts and retain the data volume. |
| Build application images sequentially. | Concurrent Node and Python builds compete for memory on the 8 GB development machine. Separate builds also identify the failing dependency stage. |
| Use synthetic records for M1. | Exercises SQL queries, charts and reports without Azure credentials or cloud charges. Real ingestion and billing reconciliation belong to M3. |
| Identify the demo by a reserved subscription ID. | The API can label the existing baseline demo subscription and new simulated records without modifying the persisted schema. |
| Generate credentials locally and publish ports on IPv4 loopback. | The ignored root `.env` supplies the JWT key and local passwords. Existing PostgreSQL volumes retain their initialized password until the database role itself is updated. |
| Treat startup table creation and schema upgrades separately. | SQLAlchemy can create missing tables. Existing columns and constraints require explicit upgrade handling. |
| Track evidence in the handoff. | Source files and design diagrams describe intent. Runtime results must identify the endpoint, test or operation that succeeded. |
