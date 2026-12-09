"""Seed demo data for local development and dashboard testing."""
import asyncio
import random
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select

from app.core.database import AsyncSessionLocal, Base, engine
from app.core.security import get_password_hash
from app.models.cost import CostRecord
from app.models.subscription import AzureSubscription
from app.models.user import User, UserRole


SERVICES = [
    "Virtual Machines", "Storage", "SQL Database", "Azure Kubernetes Service",
    "Virtual Network", "Load Balancer", "App Service", "Key Vault",
]
RESOURCE_GROUPS = ["rg-production", "rg-staging", "rg-dev", "rg-shared", "rg-data"]


async def seed():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as db:
        admin = (await db.execute(select(User).where(User.email == "admin@costoptimizer.local"))).scalar_one_or_none()
        if not admin:
            admin = User(
                email="admin@costoptimizer.local",
                hashed_password=get_password_hash("Admin123!"),
                full_name="Platform Admin",
                role=UserRole.ADMIN,
            )
            db.add(admin)
            await db.flush()

        sub = (await db.execute(select(AzureSubscription))).scalar_one_or_none()
        if not sub:
            sub = AzureSubscription(
                subscription_id="00000000-0000-0000-0000-000000000001",
                display_name="Demo Subscription",
                tenant_id="00000000-0000-0000-0000-000000000000",
                created_by=admin.id,
                last_synced_at=datetime.now(timezone.utc),
            )
            db.add(sub)
            await db.flush()

        existing = (await db.execute(select(CostRecord).limit(1))).scalar_one_or_none()
        if not existing:
            today = date.today()
            for days_ago in range(60, 0, -1):
                usage_date = today - timedelta(days=days_ago)
                for _ in range(random.randint(5, 15)):
                    service = random.choice(SERVICES)
                    rg = random.choice(RESOURCE_GROUPS)
                    amount = Decimal(str(round(random.uniform(10, 500), 2)))
                    record = CostRecord(
                        subscription_id=sub.id,
                        usage_date=usage_date,
                        service_name=service,
                        resource_group=rg,
                        resource_id=f"/subscriptions/demo/resourceGroups/{rg}/providers/Microsoft.{service.replace(' ', '')}/resource-{random.randint(1, 100)}",
                        resource_name=f"{service.lower().replace(' ', '-')}-{random.randint(1, 50)}",
                        amount=amount,
                    )
                    db.add(record)

        await db.commit()
        print("Demo data seeded successfully!")
        print("  Admin: admin@costoptimizer.local / Admin123!")


if __name__ == "__main__":
    asyncio.run(seed())
