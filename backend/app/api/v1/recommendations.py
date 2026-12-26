from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.subscription_access import require_subscription_access
from app.core.deps import get_current_user, require_roles
from app.models.recommendation import RecommendationStatus
from app.models.user import User, UserRole
from app.schemas.recommendation import (
    RecommendationResponse,
    RecommendationSummary,
    RecommendationUpdate,
)
from app.schemas.common import PaginatedResponse, ResponseMeta
from app.services.recommendation_service import RecommendationService

router = APIRouter(dependencies=[Depends(require_subscription_access)])


@router.get("", response_model=PaginatedResponse[RecommendationResponse])
async def list_recommendations(
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    _: Annotated[User, Depends(get_current_user)],
    subscription_id: UUID | None = None,
    status: RecommendationStatus | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    recs, total = await RecommendationService(db).get_recommendations(
        subscription_id, status, page, page_size
    )
    return PaginatedResponse(
        data=recs,
        meta=ResponseMeta(page=page, page_size=page_size, total=total),
    )


@router.get("/summary", response_model=RecommendationSummary)
async def get_summary(
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    _: Annotated[User, Depends(get_current_user)],
    subscription_id: UUID | None = None,
):
    return await RecommendationService(db).get_summary(subscription_id)


@router.get("/{rec_id}", response_model=RecommendationResponse)
async def get_recommendation(
    rec_id: UUID,
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    _: Annotated[User, Depends(get_current_user)],
):
    from app.models.recommendation import Recommendation
    rec = await db.get(Recommendation, rec_id)
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    return rec


@router.patch("/{rec_id}", response_model=RecommendationResponse)
async def update_recommendation(
    rec_id: UUID,
    data: RecommendationUpdate,
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    _: Annotated[User, Depends(require_roles(UserRole.ADMIN, UserRole.CLOUD_ENGINEER))],
):
    rec = await RecommendationService(db).update_status(rec_id, data.status)
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    return rec
