# API Design

Routes use the `/api/v1` prefix. The running FastAPI service exposes the [interactive reference](http://localhost:8000/api/docs) and [request and response schemas](http://localhost:8000/api/openapi.json). Subscription filters use the database UUID returned as `id` by `GET /subscriptions`.

## Authentication

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/auth/register` | Public | Register local user |
| POST | `/auth/login` | Public | Login, returns JWT |
| POST | `/auth/refresh` | Refresh token | Exchange a refresh token in the JSON body |
| GET | `/auth/me` | JWT | Current user profile |
| GET | `/auth/azure/login` | Public | Redirect to Azure AD |
| GET | `/auth/azure/callback` | Public | Azure AD OAuth callback |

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

Cost routes support optional subscription filtering. Date filters, result limits and pagination depend on the operation.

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
| PATCH | `/alerts/{id}/acknowledge` | Admin, Cloud Engineer | Acknowledge alert |
| GET | `/budgets` | All | List budgets |
| POST | `/budgets` | Admin, Cloud Engineer | Create budget |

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

## Paginated responses

```json
{
  "data": [],
  "meta": {
    "page": 1,
    "page_size": 20,
    "total": 100
  }
}
```

## Errors

The response body contains a `detail` field. FastAPI returns structured details for request-validation errors.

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
