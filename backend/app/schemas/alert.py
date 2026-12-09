from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.alert import AlertSeverity, AlertType
from app.models.budget import BudgetPeriod
from app.schemas.common import BaseSchema


class BudgetCreate(BaseModel):
    subscription_id: UUID
    name: str = Field(min_length=1, max_length=255)
    amount: Decimal = Field(gt=0)
    period: BudgetPeriod = BudgetPeriod.MONTHLY
    alert_threshold_80: bool = True
    alert_threshold_90: bool = True


class BudgetResponse(BaseSchema):
    id: UUID
    subscription_id: UUID
    name: str
    amount: Decimal
    period: BudgetPeriod
    alert_threshold_80: bool
    alert_threshold_90: bool
    created_at: datetime


class AlertResponse(BaseSchema):
    id: UUID
    subscription_id: UUID
    budget_id: UUID | None
    alert_type: AlertType
    severity: AlertSeverity
    title: str
    message: str
    is_acknowledged: bool
    triggered_at: datetime
