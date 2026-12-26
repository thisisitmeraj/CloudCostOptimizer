import asyncio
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
        calls = []

        def reply(request):
            calls.append(request)
            if len(calls) == 1:
                return httpx.Response(429)
            return httpx.Response(200, json={"choices": [{"message": {"content":
                '{"summary":"Observed evidence merits review","evidence_refs":["forecast:computed"],"confidence_limitation":"Synthetic observations only"}'}}],
                "usage": {"prompt_tokens": 14, "completion_tokens": 19}})

        client = httpx.AsyncClient(transport=httpx.MockTransport(reply))
        provider = OpenAICompatibleProvider(base_url="https://example.com/v1", api_key="private",
            model="test", max_tokens=100, timeout_seconds=2, max_retries=1)
        with patch("app.services.llm_provider.httpx.AsyncClient", return_value=client), \
             patch("app.services.llm_provider.asyncio.sleep", new_callable=AsyncMock):
            result = await provider.reason("forecast", {"reference": "forecast:computed"})
        self.assertEqual(len(calls), 2)
        self.assertEqual(result.usage.output_tokens, 19)
        self.assertEqual(validate_reasoning(result, {"forecast:computed"}), result)

    async def test_transport_failure_is_generic(self):
        def reply(request):
            raise httpx.ConnectError("private transport detail")

        client = httpx.AsyncClient(transport=httpx.MockTransport(reply))
        provider = OpenAICompatibleProvider(base_url="https://example.com/v1", api_key="private",
            model="test", max_tokens=100, timeout_seconds=2, max_retries=0)
        with patch("app.services.llm_provider.httpx.AsyncClient", return_value=client):
            with self.assertRaises(ProviderError) as caught:
                await provider.reason("risk", {"reference": "risk:computed"})
        self.assertEqual(str(caught.exception), "provider unavailable")

    async def test_oversized_provider_body_stops_streaming(self):
        class Body(httpx.AsyncByteStream):
            chunks = 0

            async def __aiter__(self):
                for _ in range(20):
                    self.chunks += 1
                    yield b" " * 4096

        body = Body()
        client = httpx.AsyncClient(transport=httpx.MockTransport(
            lambda request: httpx.Response(200, stream=body)
        ))
        provider = OpenAICompatibleProvider(base_url="https://example.com/v1", api_key="private",
            model="test", max_tokens=100, timeout_seconds=2, max_retries=0)
        with patch("app.services.llm_provider.httpx.AsyncClient", return_value=client):
            with self.assertRaisesRegex(ProviderError, "exceeds limit"):
                await provider.reason("risk", {})
        self.assertEqual(body.chunks, 4)

    def test_provider_rejects_internal_address_and_untrusted_usage(self):
        with self.assertRaises(ProviderError):
            OpenAICompatibleProvider(base_url="https://127.0.0.1/v1", api_key="private",
                model="test", max_tokens=100, timeout_seconds=2, max_retries=0)
        with self.assertRaises(ProviderError):
            parse_reasoning('{"summary":"Observation","confidence_limitation":"Synthetic",'
                            '"usage":{"input_tokens":0,"output_tokens":0}}')
        with self.assertRaises(ProviderError):
            validate_reasoning(ReasoningResult(summary="token=private_value",
                confidence_limitation="Synthetic"), set())

    async def test_provider_has_one_deadline_for_the_whole_stream(self):
        class SlowBody(httpx.AsyncByteStream):
            async def __aiter__(self):
                await asyncio.sleep(10)
                yield b"{}"

        client = httpx.AsyncClient(transport=httpx.MockTransport(
            lambda request: httpx.Response(200, stream=SlowBody())
        ))
        provider = OpenAICompatibleProvider(base_url="https://example.com/v1", api_key="private",
            model="test", max_tokens=100, timeout_seconds=1, max_retries=1)
        with patch("app.services.llm_provider.httpx.AsyncClient", return_value=client):
            with self.assertRaisesRegex(ProviderError, "provider unavailable"):
                await asyncio.wait_for(provider.reason("risk", {}), timeout=2)


if __name__ == "__main__":
    unittest.main()
