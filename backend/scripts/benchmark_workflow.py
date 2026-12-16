"""Measure actual read-only specialist overlap on the local demo subscription."""
import asyncio
from time import perf_counter
from uuid import uuid4

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.subscription import AzureSubscription, DEMO_SUBSCRIPTION_ID
from app.services.agent_workflow import WorkflowContext, _specialist


async def main():
    async with AsyncSessionLocal() as db:
        sub = await db.scalar(select(AzureSubscription).where(
            AzureSubscription.subscription_id == DEMO_SUBSCRIPTION_ID))
    if sub is None:
        raise SystemExit("Synthetic demo subscription is required")
    context = WorkflowContext(uuid4(), sub.id, "reduce_monthly_cost", 1)
    names = ("investigation", "forecast", "optimization")

    async def timed(name):
        started = perf_counter()
        await _specialist(name, context)
        ended = perf_counter()
        return name, started, ended

    start = perf_counter()
    sequential = [await timed(name) for name in names]
    sequential_seconds = perf_counter() - start
    start = perf_counter()
    concurrent = await asyncio.gather(*(timed(name) for name in names))
    concurrent_seconds = perf_counter() - start
    overlap = any(max(a[1], b[1]) < min(a[2], b[2]) for i, a in enumerate(concurrent)
                  for b in concurrent[i + 1:])
    print({"sequential_seconds": round(sequential_seconds, 3),
           "concurrent_seconds": round(concurrent_seconds, 3), "overlap": overlap,
           "sequential_trace": [(n, round(s - sequential[0][1], 3), round(e - sequential[0][1], 3))
                                for n, s, e in sequential],
           "concurrent_trace": [(n, round(s - start, 3), round(e - start, 3))
                                for n, s, e in concurrent]})


if __name__ == "__main__":
    asyncio.run(main())
