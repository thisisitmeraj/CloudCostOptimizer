"""Authorize subscription-scoped API requests before endpoint service calls."""
from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.alert import Alert
from app.models.recommendation import Recommendation
from app.models.report import Report
from app.models.resource import ResourceInventory
from app.models.subscription import AzureSubscription
from app.models.user import User, UserRole


async def require_subscription_access(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
) -> None:
    if user.role == UserRole.ADMIN:
        return

    params = request.path_params
    subscription_id = request.query_params.get("subscription_id") or params.get("subscription_id")
    if not subscription_id and request.method == "POST":
        raw_body = await request.body()
        if raw_body:
            body = await request.json()
            subscription_id = body.get("subscription_id")

    if not subscription_id:
        record_id = params.get("rec_id") or params.get("alert_id") or params.get("report_id")
        if record_id:
            model = Recommendation if "rec_id" in params else Alert if "alert_id" in params else Report
            record = await db.get(model, UUID(record_id))
            if record is None:
                raise HTTPException(status_code=404, detail="Record not found")
            if model is Recommendation:
                resource = await db.get(ResourceInventory, record.resource_id)
                subscription_id = resource.subscription_id if resource else None
            else:
                subscription_id = record.subscription_id

    if not subscription_id:
        raise HTTPException(status_code=400, detail="subscription_id is required")
    try:
        identifier = UUID(str(subscription_id))
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid subscription_id")
    owner = await db.scalar(select(AzureSubscription.created_by).where(
        AzureSubscription.id == identifier, AzureSubscription.is_active.is_(True)
    ))
    if owner != user.id:
        raise HTTPException(status_code=403, detail="Subscription access denied")
