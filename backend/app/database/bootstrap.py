"""Idempotent reference data: default AML rules, location risk table, settings."""
from __future__ import annotations

from pymongo.database import Database

from app.database import collections as C
from app.services.aml.rules import DEFAULT_LOCATIONS, DEFAULT_RULES
from app.utils.helpers import utcnow


def ensure_reference_data(db: Database) -> None:
    for r in DEFAULT_RULES:
        db[C.AML_RULES].update_one({"code": r["code"]}, {"$setOnInsert": {
            **r, "enabled": True, "version": 1, "created_at": utcnow(), "updated_at": utcnow(), "created_by": "system", "updated_by": "system",
            "change_log": [{"version": 1, "at": utcnow(), "by": "system", "reason": "Default rule set", "changes": {}}]}}, upsert=True)
    for loc in DEFAULT_LOCATIONS:
        db[C.LOCATION_RISK].update_one({"country": loc["country"]}, {"$setOnInsert": {**loc, "updated_at": utcnow(), "updated_by": "system"}},
                                       upsert=True)
