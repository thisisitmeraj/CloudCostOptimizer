"""Authorize subscription-scoped API requests before endpoint service calls."""
from json import JSONDecodeError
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
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    user: Annotated[User, Depends(get_current_user)],
) -> None:
    if user.role == UserRole.ADMIN:
        return

    params = request.path_params
    scopes = list(request.query_params.getlist("subscription_id"))
    if "subscription_id" in params:
        scopes.append(params["subscription_id"])
    if request.method == "POST" and await request.body():
        try:
            body = await request.json()
        except (JSONDecodeError, UnicodeDecodeError):
            raise HTTPException(status_code=422, detail="Invalid request body") from None
        if isinstance(body, dict) and "subscription_id" in body:
            scopes.append(body["subscription_id"])

    for parameter, model in (("rec_id", Recommendation), ("alert_id", Alert), ("report_id", Report)):
        if parameter not in params:
            continue
        try:
            record_id = UUID(str(params[parameter]))
        except ValueError:
            raise HTTPException(status_code=422, detail="Invalid record ID") from None
        record = await db.get(model, record_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Record not found")
        if model is Recommendation:
            record = await db.get(ResourceInventory, record.resource_id)
        if record is None or record.subscription_id is None:
            raise HTTPException(status_code=403, detail="Subscription access denied")
        scopes.append(record.subscription_id)

    if not scopes:
        raise HTTPException(status_code=400, detail="subscription_id is required")
    try:
        identifiers = {UUID(str(scope)) for scope in scopes}
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid subscription_id") from None
    if len(identifiers) != 1:
        raise HTTPException(status_code=403, detail="Conflicting subscription scopes")
    identifier = identifiers.pop()
    owner = await db.scalar(select(AzureSubscription.created_by).where(
        AzureSubscription.id == identifier, AzureSubscription.is_active.is_(True)
    ))
    if owner != user.id:
        raise HTTPException(status_code=403, detail="Subscription access denied")
