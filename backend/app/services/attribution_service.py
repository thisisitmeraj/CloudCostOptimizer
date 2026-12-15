"""Observed contribution to a subscription's recent cost change."""
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.cost import CostRecord


async def cost_attribution(db: AsyncSession, subscription_id: UUID, as_of: date | None = None):
    end = as_of or date.today()
    start = end - timedelta(days=13)
    rows = (await db.scalars(select(CostRecord).where(
        CostRecord.subscription_id == subscription_id,
        CostRecord.usage_date.between(start, end),
    ))).all()
    if len({row.currency for row in rows}) > 1:
        raise ValueError("Attribution requires one currency per subscription")
    split = end - timedelta(days=6)
    amounts = {}
    for row in rows:
        key = (row.service_name, row.resource_id or "")
        previous, current = amounts.get(key, (Decimal("0"), Decimal("0")))
        value = Decimal(row.amount)
        amounts[key] = (previous + value, current) if row.usage_date < split else (previous, current + value)
    contributors = [
        {
            "service_name": service,
            "resource_id": resource or None,
            "previous_amount": previous,
            "current_amount": current,
            "change_amount": current - previous,
            "evidence": "observed_cost_records",
        }
        for (service, resource), (previous, current) in amounts.items()
    ]
    contributors.sort(key=lambda item: abs(item["change_amount"]), reverse=True)
    return {
        "subscription_id": subscription_id,
        "previous_start": start,
        "previous_end": split - timedelta(days=1),
        "current_start": split,
        "current_end": end,
        "currency": rows[0].currency if rows else "USD",
        "contributors": contributors[:20],
        "total_change": sum((item["change_amount"] for item in contributors), Decimal("0")),
        "evidence": "observed_cost_records",
    }
