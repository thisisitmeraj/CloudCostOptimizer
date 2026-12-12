from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import BaseSchema


class SubscriptionCreate(BaseModel):
    subscription_id: str = Field(min_length=1, max_length=255)
    display_name: str = Field(min_length=1, max_length=255)
    tenant_id: str = Field(min_length=1, max_length=255)


class SubscriptionResponse(BaseSchema):
    data_source: str
    id: UUID
    subscription_id: str
    display_name: str
    tenant_id: str
    is_active: bool
    last_synced_at: datetime | None
