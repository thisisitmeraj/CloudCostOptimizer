import unittest
from datetime import date
from decimal import Decimal

from app.services.finops_m5 import (Scenario, assess_waste, budget_prediction,
                                     observed_savings, rank_scenarios, simulate)


class FinopsM5Tests(unittest.TestCase):
    def test_missing_utilization_is_not_invented(self):
        self.assertEqual(assess_waste().level, "insufficient_evidence")
        self.assertEqual(assess_waste(utilization=2, utilization_days=8).level, "suspected")
        self.assertEqual(assess_waste(unattached=True).level, "confirmed")

    def test_scenarios_and_conflict_deduplication(self):
        base = dict(resource_id="vm1", monthly_cost=Decimal("100"), confidence=Decimal("0.8"),
                    operational_risk="low", effort="low")
        shutdown = Scenario(action="shutdown", reduction_fraction=Decimal("1"), **base)
        resize = Scenario(action="resize", reduction_fraction=Decimal("0.4"), **base)
        self.assertEqual(simulate(shutdown)["expected"], Decimal("80.0"))
        self.assertEqual(len(rank_scenarios([shutdown, resize])), 1)
        self.assertEqual(rank_scenarios([shutdown, resize])[0]["action"], "shutdown")
        with self.assertRaises(ValueError):
            simulate(Scenario(action="schedule", reduction_fraction=Decimal("1"), **base))

    def test_budget_uncertainty_and_breach_date(self):
        result = budget_prediction(as_of=date(2026, 1, 1), period_end=date(2026, 1, 11),
                                   budget=Decimal("100"), spent=Decimal("40"),
                                   daily_expected=Decimal("7"), daily_lower=Decimal("5"),
                                   daily_upper=Decimal("9"))
        self.assertEqual(result["status"], "possible_breach")
        self.assertEqual(result["predicted_breach_date"], date(2026, 1, 10))
        self.assertEqual(budget_prediction(as_of=date(2026, 1, 1), period_end=date(2026, 1, 2),
                                           budget=Decimal("10"), spent=Decimal("1"),
                                           daily_expected=None)["status"], "insufficient_evidence")

    def test_observed_savings_requires_equivalent_periods(self):
        self.assertIsNone(observed_savings([Decimal("10")], []))
        self.assertEqual(observed_savings([Decimal("10"), Decimal("10")],
                                          [Decimal("8"), Decimal("7")]), Decimal("5"))
