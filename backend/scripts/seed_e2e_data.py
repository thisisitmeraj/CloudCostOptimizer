"""Idempotent synthetic data for the isolated M7C Compose project only."""
import asyncio
import os
import uuid
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select

from app.core.database import AsyncSessionLocal, engine
from app.core.security import get_password_hash
from app.models.cost import CostRecord
from app.models.resource import ResourceInventory
from app.models.subscription import AzureSubscription
from app.models.user import User, UserRole

USERS = (
    ("e2e-alice@example.com", "E2E Alice", uuid.UUID("20000000-0000-0000-0000-000000000001")),
    ("e2e-bob@example.com", "E2E Bob", uuid.UUID("20000000-0000-0000-0000-000000000002")),
)
SUBS = (
    ("10000000-0000-0000-0000-000000000001", "E2E Alpha", 0, Decimal("11.00")),
    ("10000000-0000-0000-0000-000000000002", "E2E Beta", 0, Decimal("29.00")),
    ("10000000-0000-0000-0000-000000000003", "E2E Foreign", 1, Decimal("53.00")),
)


async def seed():
    url = os.environ.get("DATABASE_URL", "")
    password = os.environ.get("E2E_TEST_PASSWORD", "")
    if not url.endswith("/costoptimizer_e2e") or len(password) < 12:
        raise RuntimeError("E2E seeding requires the isolated costoptimizer_e2e database and password")
    async with AsyncSessionLocal.begin() as db:
        owners = []
        for email, name, id_ in USERS:
            user = await db.get(User, id_)
            if user is None:
                user = User(id=id_, email=email, full_name=name, role=UserRole.CLOUD_ENGINEER)
                db.add(user)
            user.hashed_password = get_password_hash(password)
            user.is_active = True
            owners.append(user)
        await db.flush()
        for external_id, name, owner_index, amount in SUBS:
            sub_id = uuid.UUID(external_id)
            sub = await db.get(AzureSubscription, sub_id)
            if sub is None:
                sub = AzureSubscription(id=sub_id, subscription_id=external_id,
                                        display_name=name, tenant_id="e2e-synthetic",
                                        created_by=owners[owner_index].id)
                db.add(sub)
            await db.flush()
            existing = set((await db.scalars(select(CostRecord.usage_date).where(
                CostRecord.subscription_id == sub_id))).all())
            for days_ago in range(59, -1, -1):
                day = date.today() - timedelta(days=days_ago)
                if day not in existing:
                    db.add(CostRecord(subscription_id=sub_id, usage_date=day,
                                      service_name="E2E Compute", resource_group="rg-e2e",
                                      resource_id=f"/e2e/{external_id}/disk", resource_name=f"{name} disk",
                                      amount=amount))
            resource_id = f"/e2e/{external_id}/disk"
            resource = await db.scalar(select(ResourceInventory).where(
                ResourceInventory.subscription_id == sub_id,
                ResourceInventory.azure_resource_id == resource_id))
            if resource is None:
                db.add(ResourceInventory(subscription_id=sub_id, azure_resource_id=resource_id,
                                         resource_name=f"{name} disk", resource_group="rg-e2e",
                                         resource_type="Microsoft.Compute/disks",
                                         monthly_cost=amount, metadata_={"managed_by": None}))


async def main():
    try:
        await seed()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
