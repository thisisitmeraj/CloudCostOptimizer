from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.subscription_access import require_subscription_access
from app.core.deps import get_current_user, require_roles
from app.models.user import User, UserRole
from app.schemas.alert import AlertResponse, BudgetCreate, BudgetResponse
from app.schemas.common import PaginatedResponse, ResponseMeta
from app.services.alert_service import AlertService

router = APIRouter(dependencies=[Depends(require_subscription_access)])


@router.get("", response_model=PaginatedResponse[AlertResponse])
async def list_alerts(
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    _: Annotated[User, Depends(get_current_user)],
    subscription_id: UUID | None = None,
    acknowledged: bool | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    alerts, total = await AlertService(db).get_alerts(subscription_id, acknowledged, page, page_size)
    return PaginatedResponse(
        data=alerts,
        meta=ResponseMeta(page=page, page_size=page_size, total=total),
    )


@router.patch("/{alert_id}/acknowledge", response_model=AlertResponse)
async def acknowledge_alert(
    alert_id: UUID,
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    _: Annotated[User, Depends(require_roles(UserRole.ADMIN, UserRole.CLOUD_ENGINEER))],
):
    alert = await AlertService(db).acknowledge(alert_id)
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")
    return alert


budgets_router = APIRouter(prefix="/budgets", tags=["Budgets"], dependencies=[Depends(require_subscription_access)])


@budgets_router.get("", response_model=list[BudgetResponse])
async def list_budgets(
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    _: Annotated[User, Depends(get_current_user)],
    subscription_id: UUID | None = None,
):
    return await AlertService(db).get_budgets(subscription_id)


@budgets_router.post("", response_model=BudgetResponse, status_code=status.HTTP_201_CREATED)
async def create_budget(
    data: BudgetCreate,
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    current_user: Annotated[User, Depends(require_roles(UserRole.ADMIN, UserRole.CLOUD_ENGINEER))],
):
    return await AlertService(db).create_budget({
        **data.model_dump(),
        "created_by": current_user.id,
    })
