"""Read-only FinOps calculations. Inputs are observed costs and explicit assumptions."""
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Literal


@dataclass(frozen=True)
class WasteAssessment:
    level: Literal["confirmed", "suspected", "insufficient_evidence"]
    reasons: tuple[str, ...]


def assess_waste(*, unattached: bool | None = None,
                 utilization: float | None = None, utilization_days: int = 0,
                 idle_threshold: float = 5.0) -> WasteAssessment:
    if unattached is True:
        return WasteAssessment("confirmed", ("Inventory reports resource unattached",))
    if utilization is None or utilization_days < 7:
        return WasteAssessment("insufficient_evidence", ("Seven days of measured utilization are required",))
    if not 0 <= utilization <= 100:
        raise ValueError("utilization must be a percentage")
    if utilization < idle_threshold:
        return WasteAssessment("suspected", (f"Measured utilization {utilization:.1f}% for {utilization_days} days",))
    return WasteAssessment("insufficient_evidence", ("Measured utilization does not indicate waste",))


@dataclass(frozen=True)
class Scenario:
    resource_id: str
    action: Literal["shutdown", "resize", "schedule", "remove"]
    monthly_cost: Decimal
    reduction_fraction: Decimal
    confidence: Decimal
    operational_risk: Literal["low", "medium", "high"]
    effort: Literal["low", "medium", "high"]


def simulate(scenario: Scenario) -> dict:
    """Estimate savings only; never mutate inventory or resources."""
    if scenario.monthly_cost < 0 or not 0 <= scenario.reduction_fraction <= 1:
        raise ValueError("cost must be nonnegative and reduction between zero and one")
    if not 0 <= scenario.confidence <= 1:
        raise ValueError("confidence must be between zero and one")
    if scenario.action in ("shutdown", "remove") and scenario.reduction_fraction != 1:
        raise ValueError("shutdown and removal require full cost reduction assumption")
    if scenario.action in ("resize", "schedule") and scenario.reduction_fraction == 1:
        raise ValueError("resize and schedule require a partial reduction assumption")
    gross = scenario.monthly_cost * scenario.reduction_fraction
    return {
        "resource_id": scenario.resource_id, "action": scenario.action,
        "conservative": gross * Decimal("0.5") * scenario.confidence,
        "expected": gross * scenario.confidence,
        "optimistic": gross,
        "assumptions": {"monthly_cost": scenario.monthly_cost,
                        "reduction_fraction": scenario.reduction_fraction,
                        "confidence": scenario.confidence},
        "read_only": True,
    }


def rank_scenarios(scenarios: list[Scenario]) -> list[dict]:
    """Keep one action per resource to avoid overlapping projected savings."""
    risk = {"low": 1, "medium": 0.7, "high": 0.4}
    effort = {"low": 1, "medium": 0.8, "high": 0.6}
    ranked = []
    for scenario in scenarios:
        estimate = simulate(scenario)
        score = estimate["expected"] * Decimal(str(risk[scenario.operational_risk])) * Decimal(str(effort[scenario.effort]))
        ranked.append({**estimate, "score": score, "risk": scenario.operational_risk,
                       "effort": scenario.effort,
                       "explanation": "Expected savings adjusted for operational risk and implementation effort"})
    ranked.sort(key=lambda row: (-row["score"], row["resource_id"], row["action"]))
    chosen = []
    used = set()
    for row in ranked:
        if row["resource_id"] not in used:
            chosen.append(row)
            used.add(row["resource_id"])
    return chosen


def budget_prediction(*, as_of: date, period_end: date, budget: Decimal,
                      spent: Decimal, daily_expected: Decimal | None,
                      daily_lower: Decimal | None = None,
                      daily_upper: Decimal | None = None) -> dict:
    if budget < 0 or spent < 0 or period_end < as_of:
        raise ValueError("invalid budget period or amount")
    if spent >= budget:
        return {"status": "already_breached", "predicted_breach_date": as_of,
                "expected_total": None, "lower_total": None, "upper_total": None}
    if daily_expected is None or daily_lower is None or daily_upper is None:
        return {"status": "insufficient_evidence", "predicted_breach_date": None}
    if not 0 <= daily_lower <= daily_expected <= daily_upper:
        raise ValueError("forecast bounds must be ordered and nonnegative")
    remaining_days = (period_end - as_of).days
    expected_total = spent + daily_expected * remaining_days
    lower_total = spent + daily_lower * remaining_days
    upper_total = spent + daily_upper * remaining_days
    if spent >= budget:
        breach = as_of
    elif daily_expected > 0:
        days_to_breach = int((budget - spent) / daily_expected) + 1
        breach = as_of + timedelta(days=days_to_breach) if days_to_breach <= remaining_days else None
    else:
        breach = None
    status = ("likely_breach" if lower_total > budget else
              "possible_breach" if upper_total > budget else "within_budget")
    return {"status": status, "predicted_breach_date": breach,
            "expected_total": expected_total, "lower_total": lower_total,
            "upper_total": upper_total}


def observed_savings(before: list[Decimal], after: list[Decimal]) -> Decimal | None:
    """Compare equivalent observed periods; missing days invalidate verification."""
    if not before or len(before) != len(after):
        return None
    return sum(before) - sum(after)
