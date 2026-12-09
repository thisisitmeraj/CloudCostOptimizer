from datetime import datetime
from decimal import Decimal
from uuid import UUID

from app.models.waste import WasteFindingType, WasteSeverity, WasteStatus
from app.schemas.common import BaseSchema


class WasteFindingResponse(BaseSchema):
    id: UUID
    resource_id: UUID
    finding_type: WasteFindingType
    severity: WasteSeverity
    description: str
    estimated_monthly_savings: Decimal
    evidence: dict
    status: WasteStatus
    detected_at: datetime


class WasteSummary(BaseSchema):
    total_findings: int
    total_monthly_savings: Decimal
    by_type: dict[str, int]
