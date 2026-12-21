"""Untrusted provider output; financial values and executable instructions are excluded."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Goal = Literal["investigate_spending", "reduce_monthly_cost", "prevent_budget_breach", "low_risk_savings"]


class TokenUsage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)


class ReasoningResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    summary: str = Field(min_length=1, max_length=600)
    evidence_refs: list[str] = Field(default_factory=list, max_length=12)
    confidence_limitation: str = Field(min_length=1, max_length=300)
    suggested_goal: Goal | None = None
    usage: TokenUsage | None = None
    latency_ms: int | None = Field(default=None, ge=0)
