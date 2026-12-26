import csv
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock, patch

from httpx import ASGITransport, AsyncClient
from redis.exceptions import ConnectionError as RedisConnectionError

from app.core.request_limits import MAX_REQUEST_BYTES
from app.core.database import get_db
from app.main import app
from app.services.report_service import safe_csv_rows, safe_spreadsheet_text


class HTTPSecurityTests(unittest.IsolatedAsyncioTestCase):
    async def test_database_cleanup_precedes_response_headers(self):
        events = []

        async def database():
            yield AsyncMock()
            events.append("commit")

        async def observed_app(scope, receive, send):
            async def observe(message):
                if message["type"] == "http.response.start":
                    events.append("headers")
                await send(message)
            await app(scope, receive, observe)

        with patch.dict(app.dependency_overrides, {get_db: database}):
            async with AsyncClient(transport=ASGITransport(app=observed_app), base_url="http://test") as client:
                response = await client.get("/api/v1/health/ready")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(events, ["commit", "headers"])

    async def test_rate_limit_recovers_without_leaking_redis_error(self):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            with patch("app.core.limits.redis.eval", AsyncMock(side_effect=[
                RedisConnectionError("private endpoint"), (999, 17), (1, 60),
            ])):
                path = "/api/v1/auth/azure/login"
                outage = await client.get(path)
                limited = await client.get(path)
                recovered = await client.get(path)
            health = await client.get("/api/v1/health")
        self.assertEqual(outage.status_code, 503)
        self.assertNotIn("private endpoint", outage.text)
        self.assertEqual(limited.status_code, 429)
        self.assertEqual(limited.headers["retry-after"], "17")
        self.assertEqual(recovered.status_code, 501)  # Optional provider is off.
        self.assertEqual(health.status_code, 200)

    async def test_chunked_body_is_rejected_before_authentication(self):
        async def overflow():
            yield b" " * MAX_REQUEST_BYTES
            yield b" "
        with patch("app.core.limits.redis.eval", AsyncMock()) as counter:
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                response = await client.post("/api/v1/auth/login", content=overflow())
        self.assertEqual(response.status_code, 413)
        self.assertEqual(response.headers["cache-control"], "no-store")
        counter.assert_not_awaited()

    async def test_cors_policy_and_api_headers(self):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            headers = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "authorization"}
            allowed = await client.options("/api/v1/auth/refresh", headers={**headers, "Origin": "http://localhost:3000"})
            denied = await client.options("/api/v1/auth/refresh", headers={**headers, "Origin": "https://example.invalid"})
        self.assertEqual(allowed.headers["access-control-allow-origin"], "http://localhost:3000")
        self.assertNotIn("access-control-allow-credentials", allowed.headers)
        self.assertNotIn("access-control-allow-origin", denied.headers)
        self.assertEqual(denied.headers["x-content-type-options"], "nosniff")

    def test_csv_safety_on_new_and_legacy_exports(self):
        with TemporaryDirectory() as name:
            path = Path(name) / "report.csv"
            row = ["2026-01-01", "=1+1", " +1", "＠literal", "-12.99", "USD", "azure"]
            with path.open("w", newline="", encoding="utf-8") as file:
                csv.writer(file).writerow(row)
            sanitized, = csv.reader(io.StringIO("".join(safe_csv_rows(path))))
        self.assertEqual(sanitized, [row[0], "'=1+1", "' +1", "'＠literal", "-12.99", "USD", "azure"])
        self.assertEqual(safe_spreadsheet_text("'=1+1"), "'=1+1")
