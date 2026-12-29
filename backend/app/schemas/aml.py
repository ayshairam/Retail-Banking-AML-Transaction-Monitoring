from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from app.schemas.common import StrictModel

Severity = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]


class RuleCreate(StrictModel):
    code: str = Field(pattern=r"^[A-Z][A-Z0-9_]{2,40}$")
    name: str = Field(min_length=3, max_length=100)
    description: str = Field(min_length=5, max_length=500)
    rule_type: str
    enabled: bool = True
    severity: Severity
    score_weight: int = Field(ge=0, le=40, description="Points added to the rule component of the risk score when triggered")
    parameters: dict[str, Any]


class RuleUpdate(StrictModel):
    name: str | None = Field(default=None, min_length=3, max_length=100)
    description: str | None = Field(default=None, min_length=5, max_length=500)
    enabled: bool | None = None
    severity: Severity | None = None
    score_weight: int | None = Field(default=None, ge=0, le=40)
    parameters: dict[str, Any] | None = None
    change_reason: str = Field(min_length=5, max_length=300)


class AlertStatusUpdate(StrictModel):
    status: Literal["UNDER_REVIEW", "ESCALATED", "CLEARED", "CONFIRMED_SUSPICIOUS"]
    note: str = Field(min_length=5, max_length=2000)


class AlertAssign(StrictModel):
    assignee_id: str | None = None  # None = assign to me


class AlertComment(StrictModel):
    text: str = Field(min_length=2, max_length=2000)


class LocationRiskUpsert(StrictModel):
    country: str = Field(min_length=2, max_length=2)
    country_name: str = Field(min_length=2, max_length=80)
    risk_score: int = Field(ge=0, le=15)
    category: Literal["STANDARD", "INCREASED_MONITORING", "HIGH_RISK"]


class SettingsUpdate(StrictModel):
    alert_ml_probability_threshold: float | None = Field(default=None, ge=0.5, le=0.99)
    hold_risk_score_threshold: int | None = Field(default=None, ge=50, le=100)
    hold_enabled: bool | None = None
    alert_min_risk_score_without_rule: int | None = Field(default=None, ge=40, le=100)
