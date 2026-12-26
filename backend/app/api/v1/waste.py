from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.subscription_access import require_subscription_access
from app.core.deps import get_current_user, require_roles
from app.core.limits import analysis_rate_limit
from app.models.user import User, UserRole
from app.models.waste import WasteStatus
from app.schemas.common import MessageResponse, PaginatedResponse, ResponseMeta
from app.schemas.waste import WasteFindingResponse, WasteSummary
from app.services.waste_service import WasteDetectionService

router = APIRouter(dependencies=[Depends(require_subscription_access)])


@router.get("/findings", response_model=PaginatedResponse[WasteFindingResponse])
async def list_findings(
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    _: Annotated[User, Depends(get_current_user)],
    subscription_id: UUID | None = None,
    status: WasteStatus | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    findings, total = await WasteDetectionService(db).get_findings(
        subscription_id, status, page, page_size
    )
    return PaginatedResponse(
        data=findings,
        meta=ResponseMeta(page=page, page_size=page_size, total=total),
    )


@router.get("/summary", response_model=WasteSummary)
async def get_waste_summary(
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    _: Annotated[User, Depends(get_current_user)],
    subscription_id: UUID | None = None,
):
    return await WasteDetectionService(db).get_summary(subscription_id)


async def _run_scan(subscription_id: UUID | None):
    from app.core.database import AsyncSessionLocal
    async with AsyncSessionLocal() as db:
        await WasteDetectionService(db).run_scan(subscription_id)
        await db.commit()


@router.post("/scan", response_model=MessageResponse, dependencies=[Depends(analysis_rate_limit)])
async def trigger_scan(
    background_tasks: BackgroundTasks,
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    user: Annotated[User, Depends(require_roles(UserRole.ADMIN, UserRole.CLOUD_ENGINEER))],
    subscription_id: UUID | None = None,
):
    if subscription_id is None and user.role != UserRole.ADMIN:
        raise HTTPException(400, "subscription_id query parameter is required")
    background_tasks.add_task(_run_scan, subscription_id)
    return MessageResponse(message="Waste scan started")
