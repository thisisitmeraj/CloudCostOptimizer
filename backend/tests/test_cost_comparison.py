import unittest
from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

from app.services.cost_service import CostService


class CostComparisonTests(unittest.IsolatedAsyncioTestCase):
    async def test_previous_month_uses_same_elapsed_days(self):
        calls = []
        service = CostService(None)

        async def sum_period(start, end, subscription_id):
            calls.append((start, end))
            return Decimal("100")

        service._sum_period = sum_period
        today = date(2026, 12, 12)
        with patch("app.services.cost_service.date") as mocked_date:
            mocked_date.today.return_value = today
            result = await service.get_summary()
        self.assertEqual(calls[0], (date(2026, 12, 1), today))
        self.assertEqual(calls[1], (date(2026, 11, 1), date(2026, 11, 12)))
        self.assertEqual(result.growth_percent, Decimal("0.00"))
