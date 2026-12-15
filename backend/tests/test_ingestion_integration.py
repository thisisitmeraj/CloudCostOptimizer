import os
import secrets
import unittest
from datetime import date, timedelta
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import func, select

os.environ.setdefault("SECRET_KEY", secrets.token_urlsafe(48))

from app.core.database import AsyncSessionLocal, engine
from app.models.cost import CostRecord
from app.models.ingestion import IngestionStatus
from app.models.subscription import AzureSubscription, DEMO_SUBSCRIPTION_ID
from app.models.user import User, UserRole
from app.services.ingestion_service import IngestionService


class FakeProvider:
    def __init__(self, rows):
        self.rows = rows
        self.windows = []
        self.fail_inventory = False
        self.fail_query = False

    async def query_costs(self, start_date, end_date):
        self.windows.append((start_date, end_date))
        if self.fail_query:
            raise RuntimeError("page-two-failure")
        return self.rows

    def list_virtual_machines(self):
        if self.fail_inventory:
            raise RuntimeError("private-provider-detail")
        return []

    def list_disks(self):
        return []

    def list_storage_accounts(self):
        return []

    def list_aks_clusters(self):
        return []

    def get_vm_metrics(self, resource_id, days=7):
        return {}


@unittest.skipUnless(os.getenv("M3A_TEST_DATABASE") == "1", "requires disposable test database")
class IngestionIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await engine.dispose(close=False)
        async with AsyncSessionLocal.begin() as db:
            owner = User(email=f"m3a-{uuid4()}@example.test", full_name="M3A",
                         role=UserRole.CLOUD_ENGINEER, is_active=True)
            db.add(owner)
            await db.flush()
            self.owner_id = owner.id
            self.live = AzureSubscription(subscription_id=str(uuid4()), tenant_id=str(uuid4()),
                                          display_name="Offline Azure fixture", created_by=owner.id)
            self.other = AzureSubscription(subscription_id=str(uuid4()), tenant_id=str(uuid4()),
                                           display_name="Other fixture", created_by=owner.id)
            self.demo = await db.scalar(select(AzureSubscription).where(
                AzureSubscription.subscription_id == DEMO_SUBSCRIPTION_ID
            ))
            if self.demo is None:
                self.demo = AzureSubscription(subscription_id=DEMO_SUBSCRIPTION_ID,
                                              tenant_id=str(uuid4()), display_name="Demo fixture", created_by=owner.id)
                db.add(self.demo)
            db.add_all([self.live, self.other])
            await db.flush()
            self.live_id, self.other_id, self.demo_id = self.live.id, self.other.id, self.demo.id

    async def asyncTearDown(self):
        await engine.dispose()

    async def sync(self, provider):
        async with AsyncSessionLocal.begin() as db:
            return await IngestionService(db).sync_subscription(self.live_id, provider)

    async def state(self):
        async with AsyncSessionLocal() as db:
            count, total = (await db.execute(select(func.count(), func.coalesce(func.sum(CostRecord.amount), 0))
                                             .where(CostRecord.subscription_id == self.live_id))).one()
            checkpoint = (await db.get(AzureSubscription, self.live_id)).last_synced_at
            other_count = await db.scalar(select(func.count()).select_from(CostRecord)
                                          .where(CostRecord.subscription_id.in_([self.other_id, self.demo_id])))
            return count, Decimal(total), checkpoint, other_count

    async def test_repeated_overlap_revision_and_isolation(self):
        row = {"UsageDate": int(date.today().strftime("%Y%m%d")), "PreTaxCost": 10,
               "Currency": "USD", "ServiceName": "Compute"}
        provider = FakeProvider([row])
        self.assertEqual((await self.sync(provider)).status, IngestionStatus.COMPLETED)
        first = await self.state()
        self.assertEqual(first[:2], (1, Decimal("10")))
        self.assertEqual((await self.sync(provider)).status, IngestionStatus.COMPLETED)
        self.assertEqual((await self.state())[:2], first[:2])
        self.assertEqual(provider.windows[1][0], first[2].date() - timedelta(days=2))
        provider.rows = [{**row, "PreTaxCost": 12}]
        self.assertEqual((await self.sync(provider)).status, IngestionStatus.COMPLETED)
        count, total, _, other_count = await self.state()
        self.assertEqual((count, total, other_count), (1, Decimal("12"), 0))
        async with AsyncSessionLocal.begin() as db:
            with self.assertRaises(ValueError):
                await IngestionService(db).sync_subscription(self.demo_id, provider)

    async def test_partial_failure_rolls_back_and_retry_recovers(self):
        row = {"UsageDate": int(date.today().strftime("%Y%m%d")), "PreTaxCost": 7,
               "Currency": "USD", "ServiceName": "Storage"}
        provider = FakeProvider([row])
        provider.fail_inventory = True
        log = await self.sync(provider)
        self.assertEqual(log.status, IngestionStatus.FAILED)
        self.assertNotIn("private-provider-detail", log.error_message)
        self.assertEqual((await self.state())[:3], (0, Decimal("0"), None))
        provider.fail_inventory = False
        self.assertEqual((await self.sync(provider)).status, IngestionStatus.COMPLETED)
        self.assertEqual((await self.state())[:2], (1, Decimal("7")))

    async def test_database_write_failure_rolls_back(self):
        day = int(date.today().strftime("%Y%m%d"))
        provider = FakeProvider([
            {"UsageDate": day, "PreTaxCost": 8, "ServiceName": "Storage"},
            {"UsageDate": day, "PreTaxCost": "invalid", "ServiceName": "Compute"},
        ])
        self.assertEqual((await self.sync(provider)).status, IngestionStatus.FAILED)
        self.assertEqual((await self.state())[:3], (0, Decimal("0"), None))
        provider.rows = provider.rows[:1]
        self.assertEqual((await self.sync(provider)).status, IngestionStatus.COMPLETED)
        self.assertEqual((await self.state())[:2], (1, Decimal("8")))

    async def test_query_failure_preserves_previous_checkpoint(self):
        row = {"UsageDate": int(date.today().strftime("%Y%m%d")),
               "PreTaxCost": 9, "ServiceName": "Compute"}
        provider = FakeProvider([row])
        self.assertEqual((await self.sync(provider)).status, IngestionStatus.COMPLETED)
        before = await self.state()
        provider.fail_query = True
        self.assertEqual((await self.sync(provider)).status, IngestionStatus.FAILED)
        self.assertEqual(await self.state(), before)
        provider.fail_query = False
        self.assertEqual((await self.sync(provider)).status, IngestionStatus.COMPLETED)
        self.assertEqual((await self.state())[:2], before[:2])
