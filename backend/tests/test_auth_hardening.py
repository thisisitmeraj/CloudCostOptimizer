import os
import secrets
import unittest
from datetime import timedelta
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from httpx import ASGITransport, AsyncClient

os.environ.setdefault("SECRET_KEY", secrets.token_urlsafe(48))

from app.core.security import create_access_token, decode_token, get_password_hash, verify_password
from app.main import app


class AuthHardeningTests(unittest.IsolatedAsyncioTestCase):
    def test_access_token_honors_zero_lifetime_and_rejects_expired_claim(self):
        claims = {"sub": str(uuid4())}
        self.assertIsNotNone(decode_token(create_access_token(claims)))
        self.assertIsNone(decode_token(create_access_token(claims, timedelta(0))))

    def test_bcrypt_limit_applies_during_verification(self):
        password = "é" * 36
        password_hash = get_password_hash(password)
        self.assertTrue(verify_password(password, password_hash))
        self.assertFalse(verify_password(password + "x", password_hash))

    async def test_auth_validation_errors_do_not_echo_input(self):
        invalid_input = secrets.token_urlsafe(12)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            with patch("app.core.limits.redis.eval", AsyncMock(return_value=(1, 60))):
                response = await client.post(
                    "/api/v1/auth/register",
                    json={"email": "test@example.com", "password": {"value": invalid_input}, "full_name": "Test"},
                )
        self.assertEqual(response.status_code, 422)
        self.assertFalse(invalid_input in response.text)
