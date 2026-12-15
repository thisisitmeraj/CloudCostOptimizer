"""CPU-light daily cost forecasting with rolling-origin evaluation."""
from dataclasses import dataclass
from datetime import date, timedelta
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import LinearRegression


@dataclass(frozen=True)
class ForecastEvaluation:
    model: str
    mae: float
    rmse: float
    wape: float | None
    folds: int


@dataclass(frozen=True)
class ForecastResult:
    model: str
    predicted: float
    lower: float
    upper: float
    evaluations: list[ForecastEvaluation]
    observed_days: int
    missing_days: int


def daily_series(observations: list[tuple[date, float]]) -> tuple[np.ndarray, int]:
    """Fill missing dates using only the most recent observed value."""
    if not observations:
        raise ValueError("At least 28 observed days are required")
    values = dict(sorted(observations))
    first, last = min(values), max(values)
    series = []
    missing = 0
    previous = values[first]
    day = first
    while day <= last:
        if day in values:
            previous = max(0.0, float(values[day]))
        else:
            missing += 1
        series.append(previous)
        day += timedelta(days=1)
    return np.asarray(series, dtype=float), missing


def _observed_mask(observations: list[tuple[date, float]], days: int) -> np.ndarray:
    first = min(day for day, _ in observations)
    observed = {day for day, _ in observations}
    return np.asarray([first + timedelta(days=index) in observed for index in range(days)])


def _features(indices: np.ndarray) -> np.ndarray:
    days = indices % 7
    return np.column_stack((indices, np.sin(days * 2 * np.pi / 7), np.cos(days * 2 * np.pi / 7)))


def _predict(model: str, history: np.ndarray, horizon: int) -> np.ndarray:
    if model == "naive":
        return np.repeat(history[-1], horizon)
    if model == "seasonal_naive":
        return np.resize(history[-7:], horizon)
    indices = np.arange(len(history))
    future = np.arange(len(history), len(history) + horizon)
    if model == "linear_regression":
        fitted = LinearRegression().fit(_features(indices), history)
    else:
        fitted = HistGradientBoostingRegressor(
            max_iter=30, max_leaf_nodes=7, min_samples_leaf=7,
            learning_rate=0.06, early_stopping=False, random_state=42
        ).fit(_features(indices), history)
    return np.maximum(fitted.predict(_features(future)), 0)


def benchmark(observations: list[tuple[date, float]], horizon: int) -> ForecastResult:
    if horizon < 1:
        raise ValueError("Forecast horizon must be positive")
    series, missing = daily_series(observations)
    observed = _observed_mask(observations, len(series))
    if len(observations) < 28 or len(series) < 35:
        raise ValueError("At least 28 observed days spanning 35 days are required")

    models = ("naive", "seasonal_naive", "linear_regression", "gradient_boosting")
    validation_days = 7
    cutoffs = list(range(max(28, len(series) - 35), len(series) - validation_days + 1, 7))
    errors: dict[str, list[float]] = {model: [] for model in models}
    totals: dict[str, list[float]] = {model: [] for model in models}
    actuals: list[float] = []
    for cutoff in cutoffs:
        train = series[:cutoff]
        actual = series[cutoff:cutoff + validation_days]
        held_out = observed[cutoff:cutoff + validation_days]
        if not held_out.any():
            continue
        actuals.extend(actual[held_out].tolist())
        for model in models:
            predicted = _predict(model, train, validation_days)
            errors[model].extend((predicted[held_out] - actual[held_out]).tolist())
            totals[model].append(float(predicted[held_out].sum() - actual[held_out].sum()))

    denominator = sum(abs(value) for value in actuals)
    if not actuals:
        raise ValueError("No observed validation dates")
    evaluations = []
    for model in models:
        error = np.asarray(errors[model])
        evaluations.append(ForecastEvaluation(
            model=model,
            mae=float(np.mean(np.abs(error))),
            rmse=float(np.sqrt(np.mean(error ** 2))),
            wape=float(np.sum(np.abs(error)) / denominator * 100) if denominator else None,
            folds=len(totals[model]),
        ))
    selected = min(evaluations, key=lambda item: (item.mae, item.rmse, item.model))
    predicted_total = max(0.0, float(_predict(selected.model, series, horizon).sum()))
    residuals = np.abs(np.asarray(totals[selected.model]))
    weekly_error = float(np.quantile(residuals, 0.95))
    margin = weekly_error * (horizon / validation_days) ** 0.5
    return ForecastResult(
        model=selected.model,
        predicted=predicted_total,
        lower=max(0.0, predicted_total - margin),
        upper=predicted_total + margin,
        evaluations=evaluations,
        observed_days=len(observations),
        missing_days=missing,
    )
