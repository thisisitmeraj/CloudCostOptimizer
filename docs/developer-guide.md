# Developer Guide

## Project Structure

```
Cost optimizer/
├── backend/                 # FastAPI application
│   ├── app/
│   │   ├── api/v1/         # REST API route handlers
│   │   ├── core/           # Config, security, database, deps
│   │   ├── models/         # SQLAlchemy ORM models
│   │   ├── schemas/        # Pydantic request/response schemas
│   │   └── services/       # Business logic layer
│   ├── scripts/            # Utility scripts (seed data)
│   └── tests/              # pytest test suite
├── frontend/               # React + TypeScript SPA
│   └── src/
│       ├── api/            # Axios HTTP client
│       ├── components/     # Reusable UI components
│       ├── context/        # React context (auth)
│       ├── pages/          # Route page components
│       └── types/          # TypeScript interfaces
├── terraform/              # Azure infrastructure modules
├── kubernetes/             # K8s manifests
├── pipelines/              # Azure DevOps CI/CD
└── docs/                   # Documentation
```

## Backend Development

### Adding a new API endpoint

1. Create Pydantic schema in `app/schemas/`
2. Implement business logic in `app/services/`
3. Add route handler in `app/api/v1/`
4. Register router in `app/api/v1/router.py`

### Database changes

Models auto-create on startup via `Base.metadata.create_all`. For production, use Alembic migrations.

### Running tests

```powershell
docker compose exec backend python -m unittest discover -s tests -v
```

Run this from the repository root. For the seeded end-to-end check through nginx, use `python scripts/check_local_demo.py` from the same directory.

### API documentation

Swagger UI: http://localhost:8000/api/docs

## Frontend Development

### Adding a new page

1. Create page component in `src/pages/`
2. Add route in `src/App.tsx`
3. Add navigation item in `src/components/Layout.tsx`
4. Define types in `src/types/index.ts`

### API calls

Use the shared Axios client in `src/api/client.ts` — it handles JWT injection and token refresh.

## Role-Based Access Control

| Role | Permissions |
|------|------------|
| Admin | Full access, user management, delete subscriptions |
| Cloud Engineer | Sync, scan, generate reports, manage budgets |
| Viewer | Read-only access to dashboards and data |

Use `require_roles()` dependency in route handlers:

```python
@router.post("/sync")
async def sync(_: User = Depends(require_roles(UserRole.ADMIN, UserRole.CLOUD_ENGINEER))):
    ...
```

## Waste Detection Rules

| Rule | Threshold | Action |
|------|-----------|--------|
| Idle VM | CPU < 5%, low network | Stop VM recommendation |
| Underutilized | CPU < 20% | Resize VM recommendation |
| Unused Storage | No access 60 days | Delete storage |
| Unattached Disk | No managed_by | Delete disk |

## Forecasting Models

The default Compose image uses scikit-learn linear regression. When the optional Prophet package is installed, the service attempts a Prophet fit first and falls back to linear regression if it fails.

Minimum 14 days of cost data required.

## Code Style

- Python: Follow PEP 8, use type hints
- TypeScript: Strict mode enabled
- Keep services thin in routes, fat in service layer
- Validate all inputs with Pydantic

## Environment Variables

See `backend/.env.example` for full list. Never commit secrets.
