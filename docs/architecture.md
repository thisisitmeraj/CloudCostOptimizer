# Architecture and trust boundaries

**Legend:** solid arrows describe implemented local paths; dotted arrows and nodes labelled *unverified* describe Azure or optional provider integration. Diagrams reflect source and offline test evidence, not a live cloud deployment.

## Local system

```mermaid
flowchart LR
  Browser[React SPA] --> Nginx[Nginx frontend and API proxy]
  Nginx --> API[FastAPI routes]
  API --> Services[Cost, ML, FinOps and workflow services]
  Services --> PG[(PostgreSQL: records and workflow audit)]
  API --> Redis[(Redis: rate limits)]
  Services --> Reports[(Local report volume)]
  API -. optional, unverified .-> LLM[External LLM advice provider]
```

## Ingestion and FinOps processing

```mermaid
flowchart LR
  Demo[Synthetic demo generator] --> Ingest[Scoped ingestion contracts]
  Azure[Azure SDK adapter: mocked offline] -. live calls unverified .-> Ingest
  Ingest --> Costs[(Cost records)]
  Ingest --> Inventory[(Resource inventory and measured metrics)]
  Costs --> Forecast[Rolling-origin forecast evaluation]
  Costs --> Anomaly[Anomaly detection and attribution]
  Inventory --> Waste[Evidence-based waste assessment]
  Forecast --> FinOps[Budgets, recommendations and read-only scenarios]
  Anomaly --> FinOps
  Waste --> FinOps
  FinOps --> UI[Subscription-scoped API and dashboard]
```

## Deterministic specialist workflow

```mermaid
flowchart TD
  Goal[Authorized goal] --> Coordinator[Coordinator: validate goal and context]
  Coordinator --> Investigation[Investigation: cost changes]
  Coordinator --> Forecast[Forecast: evaluated outlook]
  Coordinator --> Optimization[Optimization: ranked scenarios]
  Investigation --> Risk[Risk: dependencies and budget]
  Forecast --> Risk
  Optimization --> Risk
  Risk --> Verification[Verification: evidence and outcome status]
  Verification --> Plan[(PostgreSQL: plan, attempts, checkpoints, audit)]
  LLM[Optional LLM advice: live unverified] -. advisory only .-> Coordinator
```

The first three specialists can overlap under a maximum-three semaphore; risk and verification follow. The recorded demo run showed timestamped overlap but no speedup (0.207 s sequential, 0.208 s concurrent). The engine is deterministic offline; it does not grant an LLM tools or financial authority. [Workflow contract](M6_AGENTIC.md).

## Authentication and subscription isolation

```mermaid
sequenceDiagram
  participant User as Browser
  participant API as FastAPI
  participant Session as PostgreSQL session
  participant Scope as Ownership guard
  participant Data as Subscription data
  User->>API: Login with credentials
  API->>Session: Create revocable session
  API-->>User: Access and refresh tokens
  User->>API: Request with bearer token and subscription ID
  API->>Session: Validate signed token and live session
  API->>Scope: Match requested and record subscription
  alt Owned or authorized role
    Scope->>Data: Query scoped rows
    Data-->>User: Authorized response
  else Foreign subscription
    Scope-->>User: Access denied
  end
```

Refresh rotates a single-use identifier under a row lock; replay revokes the session family. Redis limits selected routes, and a refresh fails closed during an isolated Redis outage. [Security evidence](M7D_HARDENING.md).

## Approval-first optimization

```mermaid
stateDiagram-v2
  [*] --> queued
  queued --> running: start
  running --> awaiting_approval: evidence-backed plan
  running --> failed: bounded failure
  failed --> running: authorized retry
  awaiting_approval --> rejected: human rejection
  awaiting_approval --> awaiting_approval: revision invalidates old approval
  awaiting_approval --> approved: bound approval
  approved --> simulated: one-time local execution
  simulated --> [*]
  rejected --> [*]
```

Approval binds the user, subscription, plan version and action digest and expires. A simulation writes a local audit event; it never mutates Azure or claims realized savings. [M6 details](M6_AGENTIC.md).

## Intended Azure deployment — **unverified**

```mermaid
flowchart LR
  DevOps[Azure DevOps: default-off release, manual approval] -. unexecuted .-> ACR[Azure Container Registry]
  DevOps -. unexecuted .-> AKS[AKS: frontend, backend, migration Job]
  ACR -. images .-> AKS
  AKS -. private network .-> PG[Managed PostgreSQL]
  AKS -. private TLS .-> Redis[Managed Redis]
  AKS -. federated identity .-> KV[Key Vault]
  Terraform[Terraform templates] -. provider validation pending .-> AKS
  Terraform -. templates .-> PG
  Terraform -. templates .-> Redis
  Terraform -. templates .-> KV
```

Kubernetes structure parsed offline, but no cluster scheduling, secret sync, migration Job, Terraform provider validation or Azure DevOps run was verified. [Deployment prerequisites](M7E_DEPLOYMENT.md).
