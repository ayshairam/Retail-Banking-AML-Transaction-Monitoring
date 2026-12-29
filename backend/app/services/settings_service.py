"""Runtime system settings stored in MongoDB (admin-configurable, no redeploy)."""
from __future__ import annotations

from pymongo.database import Database

from app.database import collections as C
from app.utils.helpers import utcnow

DEFAULTS = {
    # ML probability at/above which an ML-only alert is raised (no rule triggered).
    "alert_ml_probability_threshold": 0.85,
    # Composite risk score at/above which a transaction is held for compliance review.
    "hold_risk_score_threshold": 75,
    "hold_enabled": True,
    # Composite score at/above which an alert is raised even if no rule triggered.
    "alert_min_risk_score_without_rule": 65,
}


def get_all(db: Database) -> dict:
    stored = {d["key"]: d["value"] for d in db[C.SETTINGS].find({})}
    return {**DEFAULTS, **{k: v for k, v in stored.items() if k in DEFAULTS}}


def update(db: Database, changes: dict, actor_email: str) -> dict:
    for k, v in changes.items():
        if k in DEFAULTS and v is not None:
            db[C.SETTINGS].update_one({"key": k}, {"$set": {"value": v, "updated_at": utcnow(), "updated_by": actor_email}}, upsert=True)
    return get_all(db)
