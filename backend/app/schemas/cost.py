from datetime import date
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import BaseSchema


class CostSummary(BaseModel):
    total_monthly_spend: Decimal
    previous_month_spend: Decimal
    growth_percent: Decimal
    currency: str = "USD"


class ServiceCost(BaseModel):
    service_name: str
    amount: Decimal
    percentage: Decimal


class ResourceGroupCost(BaseModel):
    resource_group: str
    amount: Decimal
    percentage: Decimal


class DailyCostTrend(BaseModel):
    date: date
    amount: Decimal


class TopResource(BaseModel):
    resource_id: str | None
    resource_name: str | None
    service_name: str
    resource_group: str | None
    amount: Decimal


class CostRecordResponse(BaseSchema):
    id: UUID
    usage_date: date
    service_name: str
    resource_group: str | None
    resource_id: str | None
    resource_name: str | None
    amount: Decimal
    currency: str


class CostQueryParams(BaseModel):
    subscription_id: UUID | None = None
    start_date: date | None = None
    end_date: date | None = None
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)
