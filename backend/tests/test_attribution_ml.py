import unittest
from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

from app.services.attribution_service import cost_attribution


class _DB:
    def __init__(self, rows):
        self.rows = rows

    async def scalars(self, statement):
        return self

    def all(self):
        return self.rows


def _record(day, service, resource, amount, currency="USD"):
    return SimpleNamespace(usage_date=day, service_name=service,
                           resource_id=resource, amount=Decimal(amount), currency=currency)


class AttributionTests(unittest.IsolatedAsyncioTestCase):
    async def test_observed_change_by_service_and_resource(self):
        end = date(2025, 6, 14)
        rows = [
            _record(end - timedelta(days=7), "Compute", "vm1", "10"),
            _record(end, "Compute", "vm1", "18"),
            _record(end, "Storage", "disk1", "5"),
        ]
        result = await cost_attribution(_DB(rows), uuid4(), end)
        self.assertEqual(result["total_change"], Decimal("13"))
        self.assertEqual(result["contributors"][0]["change_amount"], Decimal("8"))
        self.assertEqual(result["contributors"][0]["evidence"], "observed_cost_records")

    async def test_mixed_currency_is_rejected(self):
        end = date(2025, 6, 14)
        with self.assertRaises(ValueError):
            await cost_attribution(_DB([_record(end, "A", "a", "1"),
                                        _record(end, "B", "b", "1", "EUR")]), uuid4(), end)
