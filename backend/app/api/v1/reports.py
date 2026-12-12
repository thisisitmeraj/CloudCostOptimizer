from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.subscription_access import require_subscription_access
from app.core.deps import get_current_user, require_roles
from app.models.user import User, UserRole
from app.schemas.common import PaginatedResponse, ResponseMeta
from app.schemas.report import ReportGenerateRequest, ReportResponse
from app.services.report_service import ReportService

router = APIRouter(dependencies=[Depends(require_subscription_access)])


@router.get("", response_model=PaginatedResponse[ReportResponse])
async def list_reports(
    db: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(get_current_user)],
    subscription_id: UUID | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    reports, total = await ReportService(db).get_reports(subscription_id, page, page_size)
    return PaginatedResponse(
        data=reports,
        meta=ResponseMeta(page=page, page_size=page_size, total=total),
    )


@router.post("/generate", response_model=ReportResponse, status_code=status.HTTP_201_CREATED)
async def generate_report(
    data: ReportGenerateRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.ADMIN, UserRole.CLOUD_ENGINEER))],
):
    return await ReportService(db).generate(
        data.subscription_id, data.report_type, data.format, current_user.id
    )


@router.get("/{report_id}/download")
async def download_report(
    report_id: UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(get_current_user)],
):
    from app.models.report import Report
    report = await db.get(Report, report_id)
    if not report or not report.file_path or not Path(report.file_path).is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

    media_types = {"pdf": "application/pdf", "excel": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "csv": "text/csv"}
    extension = "xlsx" if report.format.value == "excel" else report.format.value
    return FileResponse(
        report.file_path,
        media_type=media_types.get(report.format.value, "application/octet-stream"),
        filename=f"{report.title}.{extension}",
    )
