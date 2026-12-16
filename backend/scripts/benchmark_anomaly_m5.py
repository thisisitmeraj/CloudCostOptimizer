"""Calibrate on one labelled synthetic fixture; evaluate on a separate seed."""
from app.services.anomaly_service import classification_metrics, detect_mad, detect_seasonal_residuals
from scripts.generate_synthetic_costs import generate


def score(fixture, detector, **options):
    findings = detector(fixture.days, fixture.costs, **options)
    observed_labels = {day for day, value in zip(fixture.days, fixture.costs)
                       if value is not None and day in fixture.anomalies}
    return classification_metrics(observed_labels, {item.day for item in findings})


def benchmark():
    calibration = generate(seed=17)
    evaluation = generate(seed=29)
    thresholds = (2.0, 2.5, 3.0, 3.5, 4.0)
    chosen = max(thresholds, key=lambda value: (score(calibration, detect_seasonal_residuals,
                                                     threshold=value)["f1"], -value))
    baseline = score(evaluation, detect_mad)
    candidate = score(evaluation, detect_seasonal_residuals, threshold=chosen)
    retain_candidate = candidate["f1"] > baseline["f1"] and candidate["recall"] > baseline["recall"]
    return {"threshold": chosen, "calibration": score(calibration, detect_seasonal_residuals,
                                                       threshold=chosen), "baseline": baseline,
            "candidate": candidate, "selected": "seasonal_residuals" if retain_candidate else "mad"}


if __name__ == "__main__":
    print(benchmark())
