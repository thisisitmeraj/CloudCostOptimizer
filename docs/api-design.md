# API Design

Base URL: `/api/v1`

## Authentication

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/auth/register` | Public | Register local user |
| POST | `/auth/login` | Public | Login, returns JWT |
| POST | `/auth/refresh` | JWT | Refresh access token |
| GET | `/auth/me` | JWT | Current user profile |
| GET | `/auth/azure/login` | Public | Redirect to Azure AD |
| GET | `/auth/azure/callback` | Public | Azure AD OAuth callback |

## Users & RBAC

| Method | Endpoint | Roles | Description |
|--------|----------|-------|-------------|
| GET | `/users` | Admin | List users |
| GET | `/users/{id}` | Admin | Get user |
| PATCH | `/users/{id}` | Admin | Update user role/status |
| DELETE | `/users/{id}` | Admin | Deactivate user |

## Azure Subscriptions

| Method | Endpoint | Roles | Description |
|--------|----------|-------|-------------|
| GET | `/subscriptions` | All | List connected subscriptions |
| POST | `/subscriptions` | Admin, Cloud Engineer | Connect subscription |
| DELETE | `/subscriptions/{id}` | Admin | Disconnect subscription |
| POST | `/subscriptions/{id}/sync` | Admin, Cloud Engineer | Trigger manual sync |

## Cost Data

| Method | Endpoint | Roles | Description |
|--------|----------|-------|-------------|
| GET | `/costs/summary` | All | Monthly total, growth % |
| GET | `/costs/by-service` | All | Spend grouped by service |
| GET | `/costs/by-resource-group` | All | Spend by resource group |
| GET | `/costs/daily-trend` | All | Daily cost time series |
| GET | `/costs/top-resources` | All | Top N expensive resources |
| GET | `/costs/records` | All | Paginated raw records |

Query params: `subscription_id`, `start_date`, `end_date`, `granularity`

## Waste Detection

| Method | Endpoint | Roles | Description |
|--------|----------|-------|-------------|
| GET | `/waste/findings` | All | List waste findings |
| GET | `/waste/summary` | All | Total savings potential |
| POST | `/waste/scan` | Admin, Cloud Engineer | Trigger waste scan |

## Recommendations

| Method | Endpoint | Roles | Description |
|--------|----------|-------|-------------|
| GET | `/recommendations` | All | List recommendations |
| GET | `/recommendations/{id}` | All | Recommendation detail |
| PATCH | `/recommendations/{id}` | Admin, Cloud Engineer | Accept/dismiss |
| GET | `/recommendations/summary` | All | Total savings summary |

## Forecasting

| Method | Endpoint | Roles | Description |
|--------|----------|-------|-------------|
| GET | `/forecast/monthly` | All | Next month prediction |
| GET | `/forecast/quarterly` | All | Next quarter prediction |
| GET | `/forecast/annual` | All | Annual projection |
| POST | `/forecast/generate` | Admin, Cloud Engineer | Regenerate forecasts |

## Alerts

| Method | Endpoint | Roles | Description |
|--------|----------|-------|-------------|
| GET | `/alerts` | All | List alerts |
| GET | `/alerts/{id}` | All | Alert detail |
| PATCH | `/alerts/{id}/acknowledge` | Admin, Cloud Engineer | Acknowledge alert |
| GET | `/budgets` | All | List budgets |
| POST | `/budgets` | Admin, Cloud Engineer | Create budget |
| PATCH | `/budgets/{id}` | Admin, Cloud Engineer | Update budget |
| DELETE | `/budgets/{id}` | Admin | Delete budget |

## Reports

| Method | Endpoint | Roles | Description |
|--------|----------|-------|-------------|
| GET | `/reports` | All | List generated reports |
| POST | `/reports/generate` | Admin, Cloud Engineer | Generate report |
| GET | `/reports/{id}/download` | All | Download PDF/Excel/CSV |

## Health

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/health` | Public | Liveness probe |
| GET | `/health/ready` | Public | Readiness (DB check) |

## Response Envelope

```json
{
  "data": {},
  "meta": {
    "page": 1,
    "page_size": 20,
    "total": 100
  }
}
```

## Error Format

```json
{
  "detail": "Human-readable message",
  "code": "VALIDATION_ERROR",
  "errors": []
}
```

## HTTP Status Codes

- `200` Success
- `201` Created
- `204` No Content
- `400` Bad Request
- `401` Unauthorized
- `403` Forbidden
- `404` Not Found
- `429` Rate Limited
- `500` Internal Server Error
