import unittest
from types import SimpleNamespace
from unittest.mock import patch, AsyncMock

import httpx

from app.schemas.llm import ReasoningResult
from app.services.llm_provider import (
    DeterministicFallbackProvider, MockLLMProvider, OpenAICompatibleProvider,
    ProviderError, build_provider, parse_reasoning, validate_reasoning,
)


class ProviderContractTests(unittest.IsolatedAsyncioTestCase):
    def test_disabled_default_and_https_boundary(self):
        self.assertIsNone(build_provider(SimpleNamespace(LLM_ENABLED=False)))
        with self.assertRaises(ProviderError):
            OpenAICompatibleProvider(base_url="http://example.com/v1", api_key="secret",
                model="test", max_tokens=100, timeout_seconds=5, max_retries=0)

    def test_invalid_json_schema_and_hallucinated_reference(self):
        for content in ('not json', '{"summary":"x"}',
                        '{"summary":"x","confidence_limitation":"x","tool_call":"shell"}'):
            with self.subTest(content=content), self.assertRaises(ProviderError):
                parse_reasoning(content)
        result = ReasoningResult(summary="Observed change", confidence_limitation="Synthetic only",
                                 evidence_refs=["missing"])
        with self.assertRaises(ProviderError):
            validate_reasoning(result, {"cost:1"})

    def test_token_budget(self):
        content = '{"summary":"Observed change","confidence_limitation":"Synthetic only"}'
        with self.assertRaises(ProviderError):
            parse_reasoning(content, {"prompt_tokens": 10, "completion_tokens": 101}, max_output_tokens=100)

    def test_numeric_or_currency_claims_rejected(self):
        for summary in ("Save $120 monthly", "Reduce by 20 percent", "USD savings likely"):
            with self.subTest(summary=summary), self.assertRaises(ProviderError):
                validate_reasoning(ReasoningResult(summary=summary,
                    confidence_limitation="This is advisory only."), set())
        with self.assertRaises(ProviderError):
            validate_reasoning(ReasoningResult(summary="Evidence suggests review.",
                confidence_limitation="Confidence is 80%."), set())

    async def test_mock_fallback_and_secret_rejection(self):
        result = ReasoningResult(summary="Evidence available", confidence_limitation="Synthetic only",
                                 evidence_refs=["cost:1"])
        mock = MockLLMProvider(result)
        self.assertEqual(validate_reasoning(await mock.reason("forecast", {"cost:1": 42}), {"cost:1"}), result)
        self.assertEqual(len(mock.calls), 1)
        with self.assertRaises(ProviderError):
            await mock.reason("coordinator", {}, "my api_key=very-secret-value")
        with self.assertRaises(ProviderError):
            await mock.reason("coordinator", {}, "inspect postgresql+asyncpg://user:pass@host/db")
        fallback = await DeterministicFallbackProvider().reason("risk", {})
        self.assertIn("not used", fallback.summary)

    async def test_http_envelope_and_throttle_retry(self):
        class Client:
            def __init__(self, *args, **kwargs):
                self.calls = 0

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            async def post(self, endpoint, json, headers):
                self.calls += 1
                if self.calls == 1:
                    return httpx.Response(429)
                return httpx.Response(200, json={"choices": [{"message": {"content":
                    '{"summary":"Observed evidence merits review","evidence_refs":["forecast:computed"],"confidence_limitation":"Synthetic observations only"}'}}],
                    "usage": {"prompt_tokens": 14, "completion_tokens": 19}})

        client = Client()
        provider = OpenAICompatibleProvider(base_url="https://example.com/v1", api_key="private",
            model="test", max_tokens=100, timeout_seconds=2, max_retries=1)
        with patch("app.services.llm_provider.httpx.AsyncClient", return_value=client), \
             patch("app.services.llm_provider.asyncio.sleep", new_callable=AsyncMock):
            result = await provider.reason("forecast", {"reference": "forecast:computed"})
        self.assertEqual(client.calls, 2)
        self.assertEqual(result.usage.output_tokens, 19)
        self.assertEqual(validate_reasoning(result, {"forecast:computed"}), result)

    async def test_transport_failure_is_generic(self):
        class Client:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            async def post(self, *args, **kwargs):
                raise httpx.ConnectError("secret details")

        provider = OpenAICompatibleProvider(base_url="https://example.com/v1", api_key="private",
            model="test", max_tokens=100, timeout_seconds=2, max_retries=0)
        with patch("app.services.llm_provider.httpx.AsyncClient", return_value=Client()):
            with self.assertRaises(ProviderError) as caught:
                await provider.reason("risk", {"reference": "risk:computed"})
        self.assertEqual(str(caught.exception), "provider unavailable")


if __name__ == "__main__":
    unittest.main()
