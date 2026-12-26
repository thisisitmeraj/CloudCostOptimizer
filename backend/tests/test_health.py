import os
import secrets
import unittest
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from httpx import ASGITransport, AsyncClient

os.environ.setdefault("SECRET_KEY", secrets.token_urlsafe(48))

from app.core.deps import get_current_user
from app.models.user import User, UserRole
from app.core.security import create_access_token, create_refresh_token, decode_token
from app.main import app
from app.models.subscription import AzureSubscription, DEMO_SUBSCRIPTION_ID


class BackendTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = AsyncClient(transport=ASGITransport(app=app), base_url="http://test")

    async def asyncTearDown(self):
        await self.client.aclose()

    async def test_health_check(self):
        response = await self.client.get("/api/v1/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "healthy")

    async def test_protected_costs_require_access_token(self):
        response = await self.client.get("/api/v1/costs/summary")
        self.assertEqual(response.status_code, 401)
        token = create_refresh_token({"sub": str(uuid4())}, datetime.now(timezone.utc) + timedelta(minutes=1))
        response = await self.client.get("/api/v1/costs/summary", headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(response.status_code, 401)

    def test_malformed_subject_rejected(self):
        self.assertIsNone(decode_token(create_access_token({"sub": "invalid"})))

    def test_data_source_uses_reserved_id(self):
        self.assertEqual(AzureSubscription(subscription_id=DEMO_SUBSCRIPTION_ID).data_source, "demo")
        self.assertEqual(AzureSubscription(subscription_id=str(uuid4())).data_source, "azure")

    async def test_openapi_subscription_source(self):
        response = await self.client.get("/api/openapi.json")
        self.assertEqual(response.status_code, 200)
        schema = response.json()["components"]["schemas"]["SubscriptionResponse"]
        self.assertIn("data_source", schema["required"])

    async def test_viewer_cannot_generate_reports(self):
        app.dependency_overrides[get_current_user] = lambda: User(role=UserRole.VIEWER)
        try:
            response = await self.client.post("/api/v1/reports/generate",
                                              json={"subscription_id": str(uuid4())})
        finally:
            del app.dependency_overrides[get_current_user]
        self.assertEqual(response.status_code, 403)
