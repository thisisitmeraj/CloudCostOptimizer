import os
import secrets
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from sqlalchemy import event

os.environ.setdefault("SECRET_KEY", secrets.token_urlsafe(48))

from app.api.v1.finops import budget_outlook, waste_evidence
from app.core.database import AsyncSessionLocal, engine
from app.models.resource import ResourceInventory, ResourceMetric
from app.models.subscription import AzureSubscription
from app.models.user import User, UserRole


class EmptyBudgetPerformanceTests(unittest.IsolatedAsyncioTestCase):
    async def test_no_budgets_do_not_run_forecast_evaluation(self):
        db = SimpleNamespace(scalars=AsyncMock(return_value=SimpleNamespace(all=lambda: [])))
        with patch("app.api.v1.finops.ForecastService.evaluate", new_callable=AsyncMock) as evaluate:
            self.assertEqual(await budget_outlook(uuid4(), db), [])
        evaluate.assert_not_awaited()


@unittest.skipUnless(os.getenv("M3A_TEST_DATABASE") == "1", "requires disposable test database")
class WasteEvidencePerformanceTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await engine.dispose(close=False)

    async def asyncTearDown(self):
        await engine.dispose()

    async def test_latest_metrics_use_one_scoped_query(self):
        now = datetime.now(timezone.utc)
        async with AsyncSessionLocal.begin() as db:
            owner = User(email=f"perf-{uuid4()}@example.test", full_name="Performance fixture",
                         role=UserRole.CLOUD_ENGINEER, is_active=True)
            db.add(owner)
            await db.flush()
            owned = AzureSubscription(subscription_id=str(uuid4()), tenant_id="perf",
                                      display_name="Owned", created_by=owner.id)
            other = AzureSubscription(subscription_id=str(uuid4()), tenant_id="perf",
                                      display_name="Other", created_by=owner.id)
            db.add_all([owned, other])
            await db.flush()
            resources = [ResourceInventory(subscription_id=sub.id, azure_resource_id=f"/perf/{uuid4()}",
                                           resource_name="VM", resource_type="Microsoft.Compute/virtualMachines",
                                           monthly_cost=Decimal("10"), metadata_={})
                         for sub in (owned, owned, owned, other)]
            db.add_all(resources)
            await db.flush()
            db.add_all([
                ResourceMetric(resource_id=resources[0].id, metric_name="cpu_percent",
                               metric_value=Decimal("30"), collected_at=now - timedelta(days=2), period_days=7),
                ResourceMetric(resource_id=resources[0].id, metric_name="cpu_percent",
                               metric_value=Decimal("2"), collected_at=now - timedelta(days=1), period_days=7),
                ResourceMetric(resource_id=resources[1].id, metric_name="cpu_percent",
                               metric_value=Decimal("40"), collected_at=now - timedelta(days=1), period_days=7),
                ResourceMetric(resource_id=resources[3].id, metric_name="cpu_percent",
                               metric_value=Decimal("1"), collected_at=now - timedelta(days=1), period_days=7),
            ])
            await db.flush()
            metric_queries = []
            def count_metrics(connection, cursor, statement, parameters, context, executemany):
                if "from resource_metrics" in statement.lower():
                    metric_queries.append(statement)
            event.listen(engine.sync_engine, "before_cursor_execute", count_metrics)
            try:
                rows = await waste_evidence(owned.id, db)
            finally:
                event.remove(engine.sync_engine, "before_cursor_execute", count_metrics)
            by_id = {row["resource_id"]: row for row in rows}
            self.assertEqual(len(rows), 3)
            self.assertEqual(by_id[resources[0].id]["level"], "suspected")
            self.assertEqual(by_id[resources[1].id]["level"], "insufficient_evidence")
            self.assertEqual(by_id[resources[2].id]["level"], "insufficient_evidence")
            self.assertNotIn(resources[3].id, by_id)
            self.assertEqual(len(metric_queries), 1)
