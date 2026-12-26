import os
import secrets
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

from fastapi import HTTPException, Request
from httpx import ASGITransport, AsyncClient

os.environ.setdefault("SECRET_KEY", secrets.token_urlsafe(48))

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.subscription_access import require_subscription_access
from app.main import app
from app.models.recommendation import Recommendation
from app.models.user import User, UserRole


class ForeignSubscriptionDB:
    async def scalar(self, statement):
        return uuid4()  # A different owner for every requested subscription.

    async def get(self, model, identifier):
        return SimpleNamespace(subscription_id=uuid4(), resource_id=uuid4(), file_path=None)


class SubscriptionAccessTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.user = User(id=uuid4(), role=UserRole.CLOUD_ENGINEER, is_active=True)
        app.dependency_overrides[get_current_user] = lambda: self.user
        async def foreign_db():
            yield ForeignSubscriptionDB()
        app.dependency_overrides[get_db] = foreign_db
        self.client = AsyncClient(transport=ASGITransport(app=app), base_url="http://test")

    async def asyncTearDown(self):
        await self.client.aclose()
        app.dependency_overrides.clear()

    async def test_foreign_subscription_rejected_across_collections(self):
        identifier = uuid4()
        paths = (
            "/costs/summary", "/costs/records", "/waste/findings",
            "/recommendations", "/forecast/monthly", "/forecast/evaluation", "/alerts",
            "/intelligence/anomalies", "/intelligence/attribution",
            "/finops/resources", "/finops/waste-evidence", "/finops/budget-outlook", "/finops/actions",
            "/workflows", "/workflows/llm-status",
            "/budgets", "/reports",
        )
        for path in paths:
            with self.subTest(path=path):
                response = await self.client.get("/api/v1" + path, params={"subscription_id": str(identifier)})
                self.assertEqual(response.status_code, 403)

    async def test_foreign_record_and_mutation_rejected(self):
        identifier = uuid4()
        cases = (
            ("GET", f"/recommendations/{identifier}", None),
            ("PATCH", f"/recommendations/{identifier}", {"status": "accepted"}),
            ("PATCH", f"/alerts/{identifier}/acknowledge", None),
            ("GET", f"/reports/{identifier}/download", None),
            ("POST", "/reports/generate", {"subscription_id": str(identifier)}),
            ("POST", "/budgets", {"subscription_id": str(identifier), "name": "x", "amount": 10}),
            ("POST", "/finops/simulate", {"subscription_id": str(identifier), "resource_id": str(uuid4()),
                                          "action": "schedule", "reduction_fraction": 0.4, "confidence": 0.7,
                                          "operational_risk": "medium", "effort": "medium"}),
            ("POST", "/finops/actions", {"subscription_id": str(identifier), "resource_id": str(uuid4()),
                                         "scenario": "schedule", "projected_savings": 10, "currency": "USD"}),
            ("POST", "/workflows", {"subscription_id": str(identifier), "goal": "reduce_monthly_cost"}),
            ("POST", "/workflows", {"subscription_id": str(identifier), "goal_text": "Reduce monthly spend", "reasoning_mode": "llm_assisted"}),
            ("POST", f"/workflows/{uuid4()}/approve?subscription_id={identifier}", {"plan_version": 1}),
            ("POST", f"/workflows/{uuid4()}/execute?subscription_id={identifier}", {"approval_id": str(uuid4())}),
            ("POST", f"/subscriptions/{identifier}/sync", None),
        )
        for method, path, body in cases:
            with self.subTest(path=path):
                response = await self.client.request(method, "/api/v1" + path, json=body)
                self.assertEqual(response.status_code, 403)

    async def test_unscoped_collection_rejected(self):
        response = await self.client.get("/api/v1/costs/summary")
        self.assertEqual(response.status_code, 400)

    async def test_record_owner_is_resolved_from_the_record(self):
        owned, foreign, record_id = uuid4(), uuid4(), uuid4()
        db = AsyncMock()
        db.scalar.return_value = self.user.id
        db.get.side_effect = [
            SimpleNamespace(resource_id=uuid4()),
            SimpleNamespace(subscription_id=owned),
            SimpleNamespace(resource_id=uuid4()),
            SimpleNamespace(subscription_id=foreign),
        ]

        def request():
            return Request({
                "type": "http", "method": "GET",
                "path_params": {"rec_id": str(record_id)},
                "query_string": f"subscription_id={owned}".encode(),
            })

        await require_subscription_access(request(), db, self.user)
        with self.assertRaises(HTTPException) as denied:
            await require_subscription_access(request(), db, self.user)
        self.assertEqual(denied.exception.status_code, 403)
        self.assertEqual(db.get.await_args_list[0].args, (Recommendation, record_id))

    async def test_body_and_query_subscription_must_agree(self):
        owned = uuid4()
        response = await self.client.post(
            "/api/v1/workflows",
            params={"subscription_id": str(owned)},
            json={"subscription_id": str(uuid4()), "goal": "reduce_monthly_cost"},
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["detail"], "Conflicting subscription scopes")

    async def test_rank_accepts_a_json_list_with_an_owned_query_scope(self):
        async def owned_db():
            db = AsyncMock()
            db.scalar.return_value = self.user.id
            yield db

        app.dependency_overrides[get_db] = owned_db
        response = await self.client.post(
            "/api/v1/finops/rank", params={"subscription_id": str(uuid4())}, json=[],
        )
        self.assertEqual(response.status_code, 200)
