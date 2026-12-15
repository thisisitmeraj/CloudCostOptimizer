import unittest
from datetime import date

from app.services.anomaly_service import classification_metrics, detect_isolation_forest, detect_mad
from scripts.generate_synthetic_costs import generate


class AnomalyTests(unittest.TestCase):
    def test_fixture_reproducible_with_missing_values(self):
        first, second = generate(), generate()
        self.assertEqual(first, second)
        self.assertEqual(first.source, "synthetic")
        self.assertEqual(sum(value is None for value in first.costs), 3)

    def test_mad_and_isolation_forest_benchmarks(self):
        fixture = generate()
        for detector in (detect_mad, detect_isolation_forest):
            with self.subTest(detector=detector.__name__):
                findings = detector(fixture.days, fixture.costs)
                metrics = classification_metrics(fixture.anomalies, {item.day for item in findings})
                self.assertGreater(metrics["recall"], 0)
                self.assertTrue(all(item.source == "synthetic" and item.explanation for item in findings))
                print(detector.__name__, metrics)

    def test_insufficient_and_zero_denominator(self):
        fixture = generate()
        self.assertEqual(detect_mad(fixture.days[:10], fixture.costs[:10]), [])
        self.assertEqual(classification_metrics(set(), set())["f1"], 0)
