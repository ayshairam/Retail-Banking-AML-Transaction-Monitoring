"""Deterministic, explainable 0-100 risk score.

    total = amount (0-20) + velocity (0-15) + geography (0-15) + customer (0-10)
          + behaviour (0-10) + rules (0-20) + ml (0-10)

Every point traces back to stored data, stored rule configuration or the stored ML
prediction; the breakdown is saved with each transaction and shown to investigators.
"""
from __future__ import annotations

import math

from app.services.aml.context import TxnContext

CUSTOMER_BASE = {"LOW": 0, "MEDIUM": 3, "HIGH": 6, "CRITICAL": 8}
LEVELS = (("LOW", 30), ("MEDIUM", 55), ("HIGH", 75), ("CRITICAL", 100))
COMPONENT_MAX = {"amount": 20, "velocity": 15, "geography": 15, "customer": 10, "behaviour": 10, "rules": 20, "ml": 10}


def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def level_for(score: float) -> str:
    for name, upper in LEVELS:
        if score <= upper:
            return name
    return "CRITICAL"


def score(ctx: TxnContext, triggered_weights: list[int], ml_probability: float | None) -> dict:
    large = ctx.rule_params.get("LARGE_TRANSACTION", {}).get("threshold", 1_000_000)
    freq = ctx.rule_params.get("HIGH_FREQUENCY", {"window_minutes": 10, "min_count": 6})
    amt = ctx.txn["amount"]

    amount = clamp(round(amt / large * 20), 0, 20)
    velocity = clamp(round(ctx.count_in_window(freq["window_minutes"]) / freq["min_count"] * 15), 0, 15)

    if ctx.location:
        geography = clamp(ctx.location["risk_score"], 0, 15)
    else:  # country not in the location table
        geography = 3 if ctx.txn["location_country"] in ctx.customer.get("known_countries", []) else 8

    customer = CUSTOMER_BASE.get(ctx.customer.get("risk_level", "LOW"), 0)
    customer += min(2, ctx.prior_confirmed_alerts())
    customer += 2 if ctx.customer.get("pep") else 0
    customer = clamp(customer, 0, 10)

    avg = ctx.avg_amount_90d()
    if avg and avg > 0:
        ratio = amt / avg
        behaviour = clamp(round(math.log2(ratio) * 3), 0, 10) if ratio > 1 else 0
    else:
        ratio = None
        behaviour = 3  # no usable history yet: small, explicit uncertainty premium

    rules = clamp(sum(triggered_weights), 0, 20)
    ml = clamp(round(ml_probability * 10), 0, 10) if ml_probability is not None else 0
    breakdown = {"amount": amount, "velocity": velocity, "geography": geography, "customer": customer,
                 "behaviour": behaviour, "rules": rules, "ml": ml}
    total = int(clamp(sum(breakdown.values()), 0, 100))
    return {"score": total, "level": level_for(total), "breakdown": breakdown, "component_max": COMPONENT_MAX,
            "inputs": {"avg_amount_90d": round(avg, 2) if avg else None, "amount_to_avg_ratio": round(ratio, 2) if ratio else None,
                       "ml_available": ml_probability is not None}}
