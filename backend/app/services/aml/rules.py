"""AML rule *types*.

Rule instances (thresholds, windows, severity, weights, enabled flag) live in MongoDB and
are edited by administrators from the UI — no code changes needed. A new rule type is
added by writing one class below and registering it in ``RULE_TYPES``.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, ClassVar

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.core.exceptions import AppError
from app.services.aml.context import TxnContext


def inr(x: float) -> str:
    """Indian-style grouping e.g. 12,34,567."""
    x = round(float(x))
    s = str(abs(int(x)))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts + [tail])
    return ("-" if x < 0 else "") + "₹" + s


@dataclass
class RuleResult:
    triggered: bool
    reason: str | None = None
    evidence: dict = field(default_factory=dict)


class _Params(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RuleType:
    key: ClassVar[str]
    label: ClassVar[str]
    params_model: ClassVar[type[_Params]]

    @classmethod
    def validate_params(cls, params: dict[str, Any]) -> dict[str, Any]:
        try:
            return cls.params_model(**params).model_dump()
        except ValidationError as exc:
            raise AppError("Invalid rule parameters.", code="INVALID_RULE_PARAMETERS",
                           details=[{"field": ".".join(map(str, e["loc"])), "message": e["msg"]} for e in exc.errors()],
                           status_code=422) from exc

    @classmethod
    def schema(cls) -> dict:
        return {"key": cls.key, "label": cls.label, "parameters": cls.params_model.model_json_schema()["properties"]}

    def evaluate(self, ctx: TxnContext, p: dict) -> RuleResult:  # pragma: no cover - interface
        raise NotImplementedError


class LargeTransaction(RuleType):
    key = "LARGE_TRANSACTION"
    label = "Large transaction"

    class params_model(_Params):
        threshold: float = Field(1_000_000, gt=0, description="Amount above which a transaction is reportable (INR)")

    def evaluate(self, ctx, p):
        amt, thr = ctx.txn["amount"], p["threshold"]
        if amt > thr:
            return RuleResult(True, f"Amount {inr(amt)} is above the large-transaction threshold of {inr(thr)}.",
                              {"amount": amt, "threshold": thr})
        return RuleResult(False)


class HighFrequency(RuleType):
    key = "HIGH_FREQUENCY"
    label = "High transaction velocity"

    class params_model(_Params):
        window_minutes: int = Field(10, ge=1, le=1440)
        min_count: int = Field(6, ge=2, le=100, description="Transactions in the window (including this one) that trigger the rule")

    def evaluate(self, ctx, p):
        n = ctx.count_in_window(p["window_minutes"])
        if n >= p["min_count"]:
            return RuleResult(True, f"{n} transactions by this customer within {p['window_minutes']} minutes (trigger: {p['min_count']}+).",
                              {"count": n, **p})
        return RuleResult(False, evidence={"count": n})


class Structuring(RuleType):
    key = "STRUCTURING"
    label = "Structuring / threshold avoidance"

    class params_model(_Params):
        threshold: float = Field(1_000_000, gt=0)
        band_percent: float = Field(10, gt=0, le=50, description="How far below the threshold counts as 'just below' (%)")
        min_count: int = Field(3, ge=2, le=50)
        window_minutes: int = Field(1440, ge=10, le=43200)

    def evaluate(self, ctx, p):
        low = p["threshold"] * (1 - p["band_percent"] / 100)
        amt = ctx.txn["amount"]
        if not (low <= amt < p["threshold"]):
            return RuleResult(False)
        n = ctx.count_in_band(p["window_minutes"], low, p["threshold"])
        if n >= p["min_count"]:
            return RuleResult(True, (f"{n} transactions between {inr(low)} and {inr(p['threshold'])} within "
                                     f"{p['window_minutes'] // 60 or p['window_minutes']} {'hours' if p['window_minutes'] >= 60 else 'minutes'}, "
                                     "consistent with splitting funds to stay under the reporting threshold."),
                              {"count": n, "band_low": low, **p})
        return RuleResult(False, evidence={"count": n})


class HighRiskGeography(RuleType):
    key = "HIGH_RISK_GEOGRAPHY"
    label = "High-risk geography"

    class params_model(_Params):
        min_location_risk: int = Field(10, ge=1, le=15, description="Location risk score (0-15) at or above which the rule triggers")

    def evaluate(self, ctx, p):
        loc = ctx.location
        if loc and loc["risk_score"] >= p["min_location_risk"]:
            return RuleResult(True, f"Transaction originates from {loc['country_name']} ({loc['country']}), rated "
                                    f"{loc['category'].replace('_', ' ').lower()} with location risk {loc['risk_score']}/15.",
                              {"country": loc["country"], "location_risk": loc["risk_score"]})
        return RuleResult(False)


class RapidMovement(RuleType):
    key = "RAPID_MOVEMENT"
    label = "Rapid movement of funds (pass-through)"

    class params_model(_Params):
        window_hours: int = Field(48, ge=1, le=720)
        min_incoming: float = Field(200_000, gt=0)
        outflow_ratio: float = Field(0.8, gt=0, le=1.5, description="Outgoing / incoming ratio that triggers the rule")

    def evaluate(self, ctx, p):
        if not ctx.is_debit:
            return RuleResult(False)
        credits, debits = ctx.flows_in_window(p["window_hours"])
        out_total = debits + ctx.txn["amount"]
        if credits >= p["min_incoming"] and out_total >= p["outflow_ratio"] * credits:
            pct = round(100 * out_total / credits)
            return RuleResult(True, f"{inr(credits)} received and {inr(out_total)} ({pct}%) moved out of the account within "
                                    f"{p['window_hours']} hours, a pass-through pattern.",
                              {"incoming": credits, "outgoing": out_total, **p})
        return RuleResult(False)


class DormantReactivation(RuleType):
    key = "DORMANT_REACTIVATION"
    label = "Dormant account reactivation"

    class params_model(_Params):
        dormant_days: int = Field(180, ge=30, le=1825)
        min_amount: float = Field(50_000, gt=0)

    def evaluate(self, ctx, p):
        idle = ctx.days_since_last_activity()
        if idle >= p["dormant_days"] and ctx.txn["amount"] >= p["min_amount"]:
            return RuleResult(True, f"Account was inactive for {int(idle)} days and is now moving {inr(ctx.txn['amount'])}.",
                              {"idle_days": int(idle), **p})
        return RuleResult(False)


class IncomeMismatch(RuleType):
    key = "INCOME_PROFILE_MISMATCH"
    label = "Transaction inconsistent with declared income"

    class params_model(_Params):
        income_multiple: float = Field(3.0, gt=0, le=100, description="Single transaction larger than N x declared monthly income")
        min_amount: float = Field(100_000, ge=0)

    def evaluate(self, ctx, p):
        monthly = ctx.monthly_income()
        amt = ctx.txn["amount"]
        if monthly > 0 and amt >= p["min_amount"] and amt > p["income_multiple"] * monthly:
            mult = amt / monthly
            return RuleResult(True, f"Amount {inr(amt)} equals {mult:.1f}x the customer's declared monthly income of {inr(monthly)}.",
                              {"monthly_income": monthly, "multiple": round(mult, 2), **p})
        return RuleResult(False)


class NewAccountHighValue(RuleType):
    key = "NEW_ACCOUNT_HIGH_VALUE"
    label = "High value on a new account"

    class params_model(_Params):
        account_age_days: int = Field(30, ge=1, le=365)
        min_amount: float = Field(300_000, gt=0)

    def evaluate(self, ctx, p):
        age = ctx.account_age_days()
        if age < p["account_age_days"] and ctx.txn["amount"] >= p["min_amount"]:
            return RuleResult(True, f"Account opened {int(age)} day(s) ago is moving {inr(ctx.txn['amount'])} "
                                    f"(threshold {inr(p['min_amount'])} within the first {p['account_age_days']} days).",
                              {"account_age_days": round(age, 1), **p})
        return RuleResult(False)


RULE_TYPES: dict[str, RuleType] = {cls.key: cls() for cls in (
    LargeTransaction, HighFrequency, Structuring, HighRiskGeography, RapidMovement,
    DormantReactivation, IncomeMismatch, NewAccountHighValue)}


DEFAULT_RULES = [
    {"code": "AML_LARGE_TXN", "name": "Large transaction", "rule_type": "LARGE_TRANSACTION", "severity": "HIGH", "score_weight": 12,
     "description": "Flags any single transaction above the reportable cash/transfer threshold.", "parameters": {"threshold": 1_000_000}},
    {"code": "AML_VELOCITY", "name": "High transaction velocity", "rule_type": "HIGH_FREQUENCY", "severity": "MEDIUM", "score_weight": 8,
     "description": "Flags customers making an unusually high number of transactions in a short window.",
     "parameters": {"window_minutes": 10, "min_count": 6}},
    {"code": "AML_STRUCTURING", "name": "Structuring below threshold", "rule_type": "STRUCTURING", "severity": "CRITICAL", "score_weight": 18,
     "description": "Detects repeated amounts just below the reporting threshold within a day (smurfing).",
     "parameters": {"threshold": 1_000_000, "band_percent": 10, "min_count": 3, "window_minutes": 1440}},
    {"code": "AML_GEO_RISK", "name": "High-risk geography", "rule_type": "HIGH_RISK_GEOGRAPHY", "severity": "HIGH", "score_weight": 10,
     "description": "Flags transactions initiated from jurisdictions rated high-risk in the location risk table.",
     "parameters": {"min_location_risk": 10}},
    {"code": "AML_PASS_THROUGH", "name": "Rapid movement of funds", "rule_type": "RAPID_MOVEMENT", "severity": "HIGH", "score_weight": 12,
     "description": "Flags accounts where most incoming funds are moved out again within a short period.",
     "parameters": {"window_hours": 48, "min_incoming": 200_000, "outflow_ratio": 0.8}},
    {"code": "AML_DORMANT", "name": "Dormant account reactivation", "rule_type": "DORMANT_REACTIVATION", "severity": "MEDIUM", "score_weight": 8,
     "description": "Flags significant activity on an account that has been inactive for a long time.",
     "parameters": {"dormant_days": 180, "min_amount": 50_000}},
    {"code": "AML_INCOME_MISMATCH", "name": "Income profile mismatch", "rule_type": "INCOME_PROFILE_MISMATCH", "severity": "MEDIUM", "score_weight": 8,
     "description": "Flags single transactions far larger than the customer's declared income supports.",
     "parameters": {"income_multiple": 3.0, "min_amount": 100_000}},
    {"code": "AML_NEW_ACCOUNT", "name": "High value on new account", "rule_type": "NEW_ACCOUNT_HIGH_VALUE", "severity": "MEDIUM", "score_weight": 6,
     "description": "Flags large movements on accounts opened very recently.",
     "parameters": {"account_age_days": 30, "min_amount": 300_000}},
]

DEFAULT_LOCATIONS = [
    {"country": "IN", "country_name": "India", "risk_score": 0, "category": "STANDARD"},
    {"country": "GB", "country_name": "United Kingdom", "risk_score": 2, "category": "STANDARD"},
    {"country": "US", "country_name": "United States", "risk_score": 2, "category": "STANDARD"},
    {"country": "SG", "country_name": "Singapore", "risk_score": 2, "category": "STANDARD"},
    {"country": "AE", "country_name": "United Arab Emirates", "risk_score": 6, "category": "INCREASED_MONITORING"},
    {"country": "PA", "country_name": "Panama", "risk_score": 9, "category": "INCREASED_MONITORING"},
    {"country": "KY", "country_name": "Cayman Islands", "risk_score": 10, "category": "HIGH_RISK"},
    {"country": "MM", "country_name": "Myanmar", "risk_score": 14, "category": "HIGH_RISK"},
    {"country": "KP", "country_name": "North Korea", "risk_score": 15, "category": "HIGH_RISK"},
    {"country": "IR", "country_name": "Iran", "risk_score": 15, "category": "HIGH_RISK"},
]
# Note: the location ratings above are illustrative demo configuration for an academic
# project, loosely inspired by public FATF list categories. Administrators maintain the
# real table from the Admin > Location risk screen.
