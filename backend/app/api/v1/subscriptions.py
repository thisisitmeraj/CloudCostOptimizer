from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.core.subscription_access import require_subscription_access
from app.models.subscription import AzureSubscription
from app.models.ingestion import IngestionStatus
from app.models.user import User, UserRole
from app.schemas.common import MessageResponse
from app.schemas.subscription import SubscriptionCreate, SubscriptionResponse
from app.services.ingestion_service import IngestionService
from app.services.recommendation_service import RecommendationService
from app.services.waste_service import WasteDetectionService

router = APIRouter()


@router.get("", response_model=list[SubscriptionResponse])
async def list_subscriptions(
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    current_user: Annotated[User, Depends(get_current_user)],
):
    query = select(AzureSubscription).where(AzureSubscription.is_active.is_(True))
    if current_user.role != UserRole.ADMIN:
        query = query.where(AzureSubscription.created_by == current_user.id)
    result = await db.execute(query)
    return result.scalars().all()


@router.post("", response_model=SubscriptionResponse, status_code=status.HTTP_201_CREATED)
async def create_subscription(
    data: SubscriptionCreate,
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    current_user: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
):
    sub = AzureSubscription(
        subscription_id=data.subscription_id,
        display_name=data.display_name,
        tenant_id=data.tenant_id,
        created_by=current_user.id,
    )
    db.add(sub)
    await db.flush()
    return sub


@router.delete("/{subscription_id}", response_model=MessageResponse)
async def delete_subscription(
    subscription_id: UUID,
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    _: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
):
    sub = await db.get(AzureSubscription, subscription_id)
    if not sub:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subscription not found")
    sub.is_active = False
    return MessageResponse(message="Subscription deactivated")


async def _run_full_sync(subscription_id: UUID):
    from app.core.database import AsyncSessionLocal
    async with AsyncSessionLocal() as db:
        log = await IngestionService(db).sync_subscription(subscription_id)
        if log.status != IngestionStatus.COMPLETED:
            await db.commit()
            return
        await WasteDetectionService(db).run_scan(subscription_id)
        await RecommendationService(db).generate_from_waste(subscription_id)
        await db.commit()


@router.post("/{subscription_id}/sync", response_model=MessageResponse)
async def trigger_sync(
    subscription_id: UUID,
    background_tasks: BackgroundTasks,
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    _: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    access: Annotated[None, Depends(require_subscription_access)],
):
    sub = await db.get(AzureSubscription, subscription_id)
    if not sub:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subscription not found")

    if sub.data_source == "demo" or not get_settings().ENABLE_AZURE_SYNC:
        raise HTTPException(status_code=409, detail="Azure sync is disabled for this subscription")
    background_tasks.add_task(_run_full_sync, subscription_id)
    return MessageResponse(message="Sync started in background")
