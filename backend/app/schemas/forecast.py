from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from app.models.forecast import ForecastType
from app.schemas.common import BaseSchema


class ForecastResponse(BaseSchema):
    id: UUID
    subscription_id: UUID
    forecast_type: ForecastType
    period_start: date
    period_end: date
    predicted_cost: Decimal
    lower_bound: Decimal
    upper_bound: Decimal
    confidence_level: Decimal
    model_used: str
    generated_at: datetime
