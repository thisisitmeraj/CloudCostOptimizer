from fastapi import APIRouter

from app.api.v1 import auth, costs, subscriptions, waste, recommendations, forecasts, alerts, reports, health, intelligence, finops, workflows

api_router = APIRouter()
api_router.include_router(health.router, tags=["Health"])
api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(subscriptions.router, prefix="/subscriptions", tags=["Subscriptions"])
api_router.include_router(costs.router, prefix="/costs", tags=["Costs"])
api_router.include_router(waste.router, prefix="/waste", tags=["Waste Detection"])
api_router.include_router(recommendations.router, prefix="/recommendations", tags=["Recommendations"])
api_router.include_router(forecasts.router, prefix="/forecast", tags=["Forecasting"])
api_router.include_router(alerts.router, prefix="/alerts", tags=["Alerts"])
api_router.include_router(reports.router, prefix="/reports", tags=["Reports"])
api_router.include_router(intelligence.router, prefix="/intelligence", tags=["Intelligence"])
api_router.include_router(finops.router, prefix="/finops", tags=["FinOps"])
api_router.include_router(workflows.router, prefix="/workflows", tags=["Workflows"])
