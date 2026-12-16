import asyncio
import unittest
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from app.services.agent_workflow import CAPABILITIES, WorkflowContext, _run_one, digest


class _Session:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def scalar(self, statement):
        return 0


class WorkflowEngineTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.context = WorkflowContext(uuid4(), uuid4(), "reduce_monthly_cost", 1)

    def test_capabilities_and_digest_are_fixed(self):
        self.assertNotIn("azure_mutation", set().union(*CAPABILITIES.values()))
        self.assertEqual(digest({"a": 1, "b": 2}), digest({"b": 2, "a": 1}))
        self.assertNotEqual(digest({"a": 1}), digest({"a": 2}))

    async def test_failure_retries_and_persists_both_attempts(self):
        specialist = AsyncMock(side_effect=[RuntimeError("untrusted text"), {"evidence": 1}])
        persisted = AsyncMock()
        with patch("app.services.agent_workflow.AsyncSessionLocal", return_value=_Session()), \
             patch("app.services.agent_workflow._specialist", specialist), \
             patch("app.services.agent_workflow._persist", persisted):
            result = await _run_one(self.context, "investigation", asyncio.Semaphore(3), retries=1)
        self.assertEqual(result, {"evidence": 1})
        self.assertEqual([call.args[3] for call in persisted.await_args_list], ["failed", "completed"])
        self.assertEqual(persisted.await_args_list[0].args[5], "specialist_failed")

    async def test_timeout_is_bounded(self):
        async def slow(*args):
            await asyncio.sleep(1)
        persisted = AsyncMock()
        with patch("app.services.agent_workflow.AsyncSessionLocal", return_value=_Session()), \
             patch("app.services.agent_workflow._specialist", slow), \
             patch("app.services.agent_workflow._persist", persisted):
            result = await _run_one(self.context, "forecast", asyncio.Semaphore(3), timeout_s=0.01, retries=0)
        self.assertEqual(result["error"], "timeout")
        self.assertEqual(persisted.await_args_list[0].args[5], "timeout")

    async def test_three_workers_actually_overlap(self):
        intervals = []
        async def worker(name, context):
            start = asyncio.get_running_loop().time()
            await asyncio.sleep(0.05)
            intervals.append((start, asyncio.get_running_loop().time()))
            return {"agent": name}
        with patch("app.services.agent_workflow.AsyncSessionLocal", return_value=_Session()), \
             patch("app.services.agent_workflow._specialist", worker), \
             patch("app.services.agent_workflow._persist", AsyncMock()):
            semaphore = asyncio.Semaphore(3)
            await asyncio.gather(*(_run_one(self.context, name, semaphore, retries=0)
                                   for name in ("investigation", "forecast", "optimization")))
        self.assertEqual(len(intervals), 3)
        self.assertLess(max(start for start, _ in intervals), min(end for _, end in intervals))
