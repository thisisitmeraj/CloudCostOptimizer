"""Populate the reserved simulated subscription for local development."""
import asyncio
import os
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select, text

from app.core.database import AsyncSessionLocal, engine
from app.core.security import get_password_hash, verify_password
from app.models.cost import CostRecord
from app.models.forecast import ForecastType
from app.models.resource import ResourceInventory
from app.models.subscription import AzureSubscription, DEMO_SUBSCRIPTION_ID
from app.models.user import User, UserRole
from app.services.forecast_service import ForecastService
from app.services.recommendation_service import RecommendationService
from app.services.waste_service import WasteDetectionService


async def seed():
    password = os.environ.get("DEMO_PASSWORD", "")
    if len(password) < 12 or len(password.encode()) > 72:
        raise ValueError("Set DEMO_PASSWORD to a private password of 12 or more characters, up to 72 UTF-8 bytes")

    async with AsyncSessionLocal.begin() as db:
        # Serialize concurrent seed invocations until the transaction completes.
        await db.execute(text("SELECT pg_advisory_xact_lock(20492371)"))
        user = await db.scalar(select(User).where(User.email == "demo@example.com"))
        if user is None:
            user = User(email="demo@example.com", full_name="Demo Engineer",
                        hashed_password=get_password_hash(password), role=UserRole.CLOUD_ENGINEER)
            db.add(user)
            await db.flush()
        elif (user.role != UserRole.CLOUD_ENGINEER or not user.is_active
              or not user.hashed_password or not verify_password(password, user.hashed_password)):
            raise ValueError("The demo email already belongs to a different account or password")

        sub = await db.scalar(select(AzureSubscription).where(
            AzureSubscription.subscription_id == DEMO_SUBSCRIPTION_ID
        ))
        if sub is None:
            sub = AzureSubscription(subscription_id=DEMO_SUBSCRIPTION_ID,
                                    display_name="Demo Subscription (simulated)",
                                    tenant_id="00000000-0000-0000-0000-000000000000",
                                    created_by=user.id)
            db.add(sub)
            await db.flush()

        existing_days = set((await db.scalars(select(CostRecord.usage_date).where(
            CostRecord.subscription_id == sub.id
        ).distinct())).all())
        for days_ago in range(59, -1, -1):
            day = date.today() - timedelta(days=days_ago)
            if day in existing_days:
                continue
            for service, name, base in [("Virtual Machines", "demo-vm", 48),
                                        ("Storage", "demo-disk", 12),
                                        ("SQL Database", "demo-db", 24)]:
                db.add(CostRecord(subscription_id=sub.id, usage_date=day, service_name=service,
                                  resource_group="rg-demo", resource_id=f"/demo/{name}",
                                  resource_name=name, amount=Decimal(base + day.weekday())))

        disk = await db.scalar(select(ResourceInventory).where(
            ResourceInventory.subscription_id == sub.id,
            ResourceInventory.azure_resource_id == "/demo/demo-disk"
        ))
        if disk is None:
            db.add(ResourceInventory(subscription_id=sub.id, azure_resource_id="/demo/demo-disk",
                                     resource_name="demo-disk", resource_group="rg-demo",
                                     resource_type="Microsoft.Compute/disks", monthly_cost=Decimal("36"),
                                     metadata_={"managed_by": None}))
        await db.flush()
        await WasteDetectionService(db).run_scan(sub.id)
        await RecommendationService(db).generate_from_waste(sub.id)
        service = ForecastService(db)
        latest = await service.get_latest(sub.id, ForecastType.MONTHLY)
        if latest is None or latest.generated_at.date() < date.today():
            await service.generate_forecasts(sub.id)

    print("Simulated subscription ready. Sign in as demo@example.com with your local DEMO_PASSWORD.")


async def main():
    try:
        await seed()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
