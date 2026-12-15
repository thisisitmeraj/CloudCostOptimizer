"""Reproducible synthetic forecast benchmark. No Azure calls."""
from datetime import date, timedelta

import numpy as np

from app.services.forecast_models import benchmark


def synthetic_costs(seed: int = 42, days: int = 140) -> list[tuple[date, float]]:
    rng = np.random.default_rng(seed)
    start = date(2025, 1, 1)
    observations = []
    for index in range(days):
        if index % 19 == 0:
            continue
        weekly = 18 if index % 7 < 5 else -14
        shift = 22 if index >= 95 else 0
        spike = 80 if index in (47, 112) else 0
        value = 120 + index * 0.3 + weekly + shift + spike + rng.normal(0, 4)
        observations.append((start + timedelta(days=index), max(0.0, value)))
    return observations


if __name__ == "__main__":
    result = benchmark(synthetic_costs(), 30)
    print("Synthetic dataset, seed=42; rolling-origin validation only")
    for item in result.evaluations:
        print(f"{item.model}: MAE={item.mae:.2f}, RMSE={item.rmse:.2f}, "
              f"WAPE={item.wape:.2f}% folds={item.folds}")
    print(f"Selected={result.model}; 30-day cost={result.predicted:.2f}, "
          f"interval=[{result.lower:.2f}, {result.upper:.2f}]")
