import unittest
from datetime import date, timedelta
from unittest.mock import patch

import numpy as np

from app.services.forecast_models import benchmark, daily_series


class ForecastModelTests(unittest.TestCase):
    def test_missing_dates_use_past_observation(self):
        start = date(2025, 1, 1)
        series, missing = daily_series([(start, 10), (start + timedelta(days=2), 20)])
        self.assertEqual(series.tolist(), [10, 10, 20])
        self.assertEqual(missing, 1)

    def test_insufficient_data_is_explicit(self):
        observations = [(date(2025, 1, 1) + timedelta(days=i), 10) for i in range(20)]
        with self.assertRaises(ValueError):
            benchmark(observations, 30)

    def test_zero_denominator_wape_is_none(self):
        observations = [(date(2025, 1, 1) + timedelta(days=i), 0) for i in range(60)]
        result = benchmark(observations, 7)
        self.assertTrue(all(item.wape is None for item in result.evaluations))
        self.assertEqual(result.predicted, 0)

    def test_result_is_reproducible_and_interval_ordered(self):
        observations = [(date(2025, 1, 1) + timedelta(days=i),
                         float(100 + 20 * (i % 7 < 5) + i * 0.2)) for i in range(70)]
        first = benchmark(observations, 30)
        second = benchmark(observations, 30)
        self.assertEqual(first, second)
        self.assertLessEqual(first.lower, first.predicted)
        self.assertGreaterEqual(first.upper, first.predicted)
        self.assertEqual(len(first.evaluations), 4)

    def test_imputed_validation_day_is_not_scored(self):
        start = date(2025, 1, 1)
        observations = [(start + timedelta(days=i), 100.0 if i == 27 else 10.0)
                        for i in range(35) if i != 28]
        with patch("app.services.forecast_models._predict",
                   side_effect=lambda model, history, horizon: np.zeros(horizon)):
            result = benchmark(observations, 7)
        self.assertTrue(all(item.mae == 10 for item in result.evaluations))
