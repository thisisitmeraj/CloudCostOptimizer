"""Deterministic labelled daily cloud-cost fixture for offline evaluation."""
from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np


@dataclass(frozen=True)
class SyntheticCosts:
    days: list[date]
    costs: list[float | None]
    anomalies: set[date]
    source: str = "synthetic"


def generate(seed: int = 17, count: int = 180) -> SyntheticCosts:
    if count < 60:
        raise ValueError("count must be at least 60")
    rng = np.random.default_rng(seed)
    start = date(2026, 1, 1)
    days = [start + timedelta(days=index) for index in range(count)]
    costs = []
    anomalies = set()
    for index, day in enumerate(days):
        weekly = 12 if day.weekday() < 5 else -8
        shift = 35 if index >= count // 2 else 0
        amount = 100 + index * 0.15 + weekly + shift + rng.normal(0, 3)
        if count // 2 <= index < count // 2 + 14:
            anomalies.add(day)
        if index in (count // 3, count // 3 + 17, count - 23):
            amount += 115
            anomalies.add(day)
        costs.append(round(max(amount, 0), 2))
    for index in (11, count // 2 + 9, count - 8):
        costs[index] = None
    return SyntheticCosts(days, costs, anomalies)
