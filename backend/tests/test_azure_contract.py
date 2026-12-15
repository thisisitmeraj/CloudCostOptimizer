import os
import secrets
import unittest
from datetime import date
from types import SimpleNamespace
from unittest.mock import patch

import httpx

os.environ.setdefault("SECRET_KEY", secrets.token_urlsafe(48))

from app.services.azure_client import AzureClient


class AzureContractTests(unittest.IsolatedAsyncioTestCase):
    async def test_paginated_cost_query_and_throttle(self):
        calls = []
        def response(request):
            calls.append(request)
            if len(calls) == 1:
                return httpx.Response(429, headers={"Retry-After": "0"})
            link = "https://management.azure.com/next" if len(calls) == 2 else None
            return httpx.Response(200, json={"properties": {
                "columns": [{"name": "PreTaxCost"}, {"name": "UsageDate"}, {"name": "Currency"}],
                "rows": [[12.5, 20261213, "USD"]], "nextLink": link,
            }})
        original = httpx.AsyncClient
        with patch("httpx.AsyncClient", side_effect=lambda **kwargs: original(
            transport=httpx.MockTransport(response), **kwargs
        )):
            client = AzureClient(subscription_id="00000000-0000-0000-0000-000000000002",
                                 credential=SimpleNamespace(get_token=lambda _: SimpleNamespace(token="opaque")))
            records = await client.query_costs(date(2026, 12, 1), date(2026, 12, 13))
        self.assertEqual(len(records), 2)
        self.assertEqual(len(calls), 3)
        self.assertEqual(records[0]["UsageDate"], 20261213)

    async def test_expired_and_forbidden_fail_without_demo_fallback(self):
        for status in (401, 403):
            with self.subTest(status=status):
                original = httpx.AsyncClient
                with patch("httpx.AsyncClient", side_effect=lambda **kwargs: original(
                    transport=httpx.MockTransport(lambda _: httpx.Response(status)), **kwargs
                )):
                    client = AzureClient(subscription_id="00000000-0000-0000-0000-000000000002",
                                         credential=SimpleNamespace(get_token=lambda _: SimpleNamespace(token="opaque")))
                    with self.assertRaises(httpx.HTTPStatusError):
                        await client.query_costs(date(2026, 12, 1), date(2026, 12, 13))

    async def test_second_page_failure_does_not_return_partial_rows(self):
        def response(request):
            if "CostManagement" in str(request.url):
                return httpx.Response(200, json={"properties": {
                    "columns": [{"name": "PreTaxCost"}], "rows": [[10]],
                    "nextLink": "https://management.azure.com/continuation",
                }})
            return httpx.Response(503)
        original = httpx.AsyncClient
        with patch("httpx.AsyncClient", side_effect=lambda **kwargs: original(
            transport=httpx.MockTransport(response), **kwargs
        )), patch("app.services.azure_client.asyncio.sleep"):
            client = AzureClient(subscription_id="00000000-0000-0000-0000-000000000002",
                                 credential=SimpleNamespace(get_token=lambda _: SimpleNamespace(token="opaque")))
            with self.assertRaises(httpx.HTTPStatusError):
                await client.query_costs(date(2026, 12, 1), date(2026, 12, 13))
