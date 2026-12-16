import unittest

from app.services.anomaly_service import detect_seasonal_residuals
from scripts.benchmark_anomaly_m5 import benchmark
from scripts.generate_synthetic_costs import generate


class AnomalyM5Tests(unittest.TestCase):
    def test_separate_calibration_and_evaluation(self):
        result = benchmark()
        self.assertIn(result["threshold"], (2.0, 2.5, 3.0, 3.5, 4.0))
        self.assertIn(result["selected"], ("mad", "seasonal_residuals"))
        self.assertEqual(result, benchmark())

    def test_future_data_cannot_change_prior_findings(self):
        fixture = generate()
        first = detect_seasonal_residuals(fixture.days[:100], fixture.costs[:100])
        full = detect_seasonal_residuals(fixture.days, fixture.costs)
        self.assertEqual(first, [finding for finding in full if finding.day < fixture.days[100]])

    def test_missing_and_insufficient_evidence(self):
        fixture = generate()
        self.assertEqual(detect_seasonal_residuals(fixture.days[:20], fixture.costs[:20]), [])
        self.assertTrue(all(item.day != fixture.days[11] for item in
                            detect_seasonal_residuals(fixture.days, fixture.costs)))
