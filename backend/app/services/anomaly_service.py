"""Offline daily-cost anomaly detection with explainable robust scores."""
from dataclasses import dataclass
from datetime import date
from typing import Sequence

import numpy as np
from sklearn.ensemble import IsolationForest


@dataclass(frozen=True)
class CostAnomaly:
    day: date
    amount: float
    expected: float
    deviation: float
    severity: str
    explanation: str
    source: str


def _baseline(values: np.ndarray, index: int, window: int = 28) -> tuple[float, float] | None:
    # The current day and all later observations are excluded.
    history = values[max(0, index - window):index]
    history = history[np.isfinite(history)]
    if len(history) < 14:
        return None
    center = float(np.median(history))
    scale = max(float(1.4826 * np.median(np.abs(history - center))), center * 0.03, 1.0)
    return center, scale


def detect_mad(days: Sequence[date], costs: Sequence[float | None],
               *, source: str = "synthetic", threshold: float = 3.5) -> list[CostAnomaly]:
    if len(days) != len(costs):
        raise ValueError("days and costs must have equal length")
    values = np.array([float(value) if value is not None else np.nan for value in costs])
    findings = []
    for index, amount in enumerate(values):
        if not np.isfinite(amount):
            continue
        baseline = _baseline(values, index)
        if baseline is None:
            continue
        expected, scale = baseline
        score = abs(float(amount) - expected) / scale
        if score < threshold:
            continue
        deviation = float(amount) - expected
        severity = "critical" if score >= 6 else "warning"
        direction = "above" if deviation > 0 else "below"
        findings.append(CostAnomaly(
            day=days[index], amount=float(amount), expected=expected,
            deviation=deviation, severity=severity,
            explanation=f"Observed cost is {abs(deviation):.2f} {direction} the prior 28-day median",
            source=source,
        ))
    return findings


def detect_seasonal_residuals(days: Sequence[date], costs: Sequence[float | None],
                              *, source: str = "synthetic", threshold: float = 3.0) -> list[CostAnomaly]:
    """Compare a day with prior observations on the same weekday only."""
    if len(days) != len(costs):
        raise ValueError("days and costs must have equal length")
    if threshold <= 0:
        raise ValueError("threshold must be positive")
    values = np.array([float(value) if value is not None else np.nan for value in costs])
    findings = []
    for index, amount in enumerate(values):
        if not np.isfinite(amount):
            continue
        previous = [float(values[pos]) for pos in range(max(0, index - 56), index)
                    if days[pos].weekday() == days[index].weekday() and np.isfinite(values[pos])]
        if len(previous) < 4:
            continue
        expected = float(np.median(previous))
        scale = max(1.4826 * float(np.median(np.abs(np.asarray(previous) - expected))),
                    expected * 0.04, 1.0)
        deviation = float(amount) - expected
        score = abs(deviation) / scale
        if score < threshold:
            continue
        direction = "above" if deviation > 0 else "below"
        findings.append(CostAnomaly(
            day=days[index], amount=float(amount), expected=expected,
            deviation=deviation, severity="critical" if score >= 6 else "warning",
            explanation=f"Observed cost is {abs(deviation):.2f} {direction} the prior same-weekday median",
            source=source,
        ))
    return findings


def detect_isolation_forest(days: Sequence[date], costs: Sequence[float | None],
                            *, source: str = "synthetic") -> list[CostAnomaly]:
    if len(days) != len(costs):
        raise ValueError("days and costs must have equal length")
    values = np.array([float(value) if value is not None else np.nan for value in costs])
    findings = []
    for index, amount in enumerate(values):
        baseline = _baseline(values, index)
        if baseline is None or not np.isfinite(amount):
            continue
        expected, scale = baseline
        history = values[max(0, index - 56):index]
        history = history[np.isfinite(history)]
        if len(history) < 21:
            continue
        model = IsolationForest(n_estimators=64, contamination=0.05, random_state=17, n_jobs=1)
        model.fit(history.reshape(-1, 1))
        if model.predict([[amount]])[0] != -1:
            continue
        deviation = float(amount) - expected
        findings.append(CostAnomaly(
            day=days[index], amount=float(amount), expected=expected,
            deviation=deviation,
            severity="critical" if abs(deviation) >= 6 * scale else "warning",
            explanation=f"Observed cost differs by {abs(deviation):.2f} from the prior 28-day median",
            source=source,
        ))
    return findings


def classification_metrics(actual: set[date], predicted: set[date]) -> dict[str, float]:
    true_positive = len(actual & predicted)
    precision = true_positive / len(predicted) if predicted else 0.0
    recall = true_positive / len(actual) if actual else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": precision, "recall": recall, "f1": f1}
