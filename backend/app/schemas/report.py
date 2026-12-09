from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.models.report import ReportFormat, ReportType
from app.schemas.common import BaseSchema


class ReportGenerateRequest(BaseModel):
    subscription_id: UUID
    report_type: ReportType = ReportType.MONTHLY
    format: ReportFormat = ReportFormat.PDF


class ReportResponse(BaseSchema):
    id: UUID
    subscription_id: UUID
    report_type: ReportType
    title: str
    format: ReportFormat
    generated_at: datetime
