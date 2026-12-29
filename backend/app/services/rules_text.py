"""Human-readable alert summaries built from engine output (no AI involved)."""
from __future__ import annotations

from app.services.aml.rules import inr


def alert_summary(txn: dict, result: dict) -> str:
    parts = [f"{txn['type'].title()} of {inr(txn['amount'])} scored {result['risk']['score']}/100 ({result['risk']['level']})."]
    for r in result["triggered_rules"]:
        parts.append(f"{r['name']}: {r['reason']}")
    ml = result["ml"]
    if "ML_MODEL" in result["alert_reasons"] and ml.get("available"):
        parts.append(f"ML model ({ml['algorithm']}) estimated a {ml['probability_suspicious']:.0%} probability of suspicious activity.")
    if result["alert_reasons"] == ["RISK_SCORE"]:
        parts.append("No single rule triggered, but the combined risk score crossed the alert threshold.")
    return " ".join(parts)
