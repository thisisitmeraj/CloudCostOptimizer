from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel

from app.models.recommendation import RecommendationStatus, RecommendationType
from app.schemas.common import BaseSchema


class RecommendationResponse(BaseSchema):
    id: UUID
    resource_id: UUID
    recommendation_type: RecommendationType
    title: str
    description: str
    current_cost: Decimal
    recommended_cost: Decimal
    monthly_savings: Decimal
    annual_savings: Decimal
    confidence: Decimal
    status: RecommendationStatus
    created_at: datetime


class RecommendationUpdate(BaseModel):
    status: RecommendationStatus


class RecommendationSummary(BaseSchema):
    total_recommendations: int
    total_monthly_savings: Decimal
    total_annual_savings: Decimal
