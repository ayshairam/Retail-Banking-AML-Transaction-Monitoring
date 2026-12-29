"""Feature definitions shared by training (offline) and inference (online).

Keeping one definition avoids training/serving skew. ``FEATURES`` is the exact column
order the saved pipeline expects.
"""
from __future__ import annotations

import math

TXN_TYPES = ["DEPOSIT", "WITHDRAWAL", "TRANSFER", "PAYMENT"]
CHANNELS = ["WEB", "MOBILE", "BRANCH", "ATM"]
RISK_LEVEL_NUM = {"LOW": 0, "MEDIUM": 1, "HIGH": 2, "CRITICAL": 3}

NUMERIC_FEATURES = [
    "log_amount", "hour", "is_weekend", "is_international", "location_risk", "txn_count_1h", "txn_count_24h",
    "amount_to_avg_ratio", "account_age_days", "customer_risk_num", "near_threshold", "amount_to_income_ratio",
    "days_since_last_activity", "inflow_48h_log",
]
CATEGORICAL_FEATURES = ["txn_type", "channel"]
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES

FEATURE_DESCRIPTIONS = {
    "log_amount": "Natural log of (amount + 1)",
    "hour": "Hour of day the transaction was initiated (0-23, UTC)",
    "is_weekend": "1 if Saturday/Sunday",
    "is_international": "1 if initiated outside India",
    "location_risk": "Location risk score from the location risk table (0-15)",
    "txn_count_1h": "Customer transactions in the last hour (including this one)",
    "txn_count_24h": "Customer transactions in the last 24 hours (including this one)",
    "amount_to_avg_ratio": "Amount divided by the customer's 90-day average amount (1.0 if no history)",
    "account_age_days": "Days since the account was opened",
    "customer_risk_num": "Customer KYC risk level (0=LOW .. 3=CRITICAL)",
    "near_threshold": "1 if amount is within 10% below the INR 10 lakh reporting threshold",
    "amount_to_income_ratio": "Amount divided by declared monthly income",
    "days_since_last_activity": "Days since the account last transacted",
    "inflow_48h_log": "log(1 + credits into the account in the last 48 hours)",
    "txn_type": "DEPOSIT / WITHDRAWAL / TRANSFER / PAYMENT",
    "channel": "WEB / MOBILE / BRANCH / ATM",
}


def from_context(ctx) -> dict:
    """Compute the feature row for a live transaction from a TxnContext."""
    t = ctx.txn
    amt = float(t["amount"])
    avg = ctx.avg_amount_90d()
    monthly_income = ctx.monthly_income()
    credits, _ = ctx.flows_in_window(48)
    return {
        "log_amount": math.log1p(amt),
        "hour": t["created_at"].hour,
        "is_weekend": int(t["created_at"].weekday() >= 5),
        "is_international": int(t.get("location_country", "IN") != "IN"),
        "location_risk": float(ctx.location["risk_score"]) if ctx.location else 0.0,
        "txn_count_1h": ctx.count_in_window(60),
        "txn_count_24h": ctx.count_in_window(1440),
        "amount_to_avg_ratio": round(amt / avg, 4) if avg else 1.0,
        "account_age_days": round(ctx.account_age_days(), 2),
        "customer_risk_num": RISK_LEVEL_NUM.get(ctx.customer.get("risk_level", "LOW"), 0),
        "near_threshold": int(900_000 <= amt < 1_000_000),
        "amount_to_income_ratio": round(amt / monthly_income, 4) if monthly_income > 0 else 0.0,
        "days_since_last_activity": round(ctx.days_since_last_activity(), 2),
        "inflow_48h_log": math.log1p(credits),
        "txn_type": t["type"],
        "channel": t.get("channel", "WEB"),
    }
