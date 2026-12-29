"""Small shared helpers: ids, time, serialization, pagination."""
from __future__ import annotations

import math
import re
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

from bson import ObjectId
from bson.errors import InvalidId
from pymongo.database import Database
from pymongo import ReturnDocument

from app.core.exceptions import NotFoundError


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def oid(value: str | ObjectId, what: str = "Resource") -> ObjectId:
    if isinstance(value, ObjectId):
        return value
    try:
        return ObjectId(value)
    except (InvalidId, TypeError) as exc:
        raise NotFoundError(f"{what} not found.") from exc


def serialize(doc: Any) -> Any:
    """Recursively convert Mongo types to JSON-friendly values; ``_id`` becomes ``id``."""
    if isinstance(doc, list):
        return [serialize(d) for d in doc]
    if isinstance(doc, dict):
        out = {}
        for k, v in doc.items():
            if k == "_id":
                out["id"] = str(v)
            elif k in ("password_hash",):
                continue
            else:
                out[k] = serialize(v)
        return out
    if isinstance(doc, ObjectId):
        return str(doc)
    if isinstance(doc, datetime):
        if doc.tzinfo is None:
            doc = doc.replace(tzinfo=timezone.utc)
        return doc.isoformat()
    if isinstance(doc, date):
        return doc.isoformat()
    if isinstance(doc, Decimal):
        return float(doc)
    if isinstance(doc, float) and (math.isnan(doc) or math.isinf(doc)):
        return None  # JSON has no NaN/Infinity
    return doc


def next_sequence(db: Database, name: str, session=None) -> int:
    res = db.counters.find_one_and_update(
        {"_id": name}, {"$inc": {"seq": 1}}, upsert=True, return_document=ReturnDocument.AFTER, session=session
    )
    return int(res["seq"])


def paginate(page: int, page_size: int, total: int) -> dict:
    return {"page": page, "page_size": page_size, "total": total, "pages": max(1, math.ceil(total / page_size)) if page_size else 1}


def safe_regex(term: str) -> dict:
    """Case-insensitive literal match (user input is escaped to prevent regex injection)."""
    return {"$regex": re.escape(term.strip()), "$options": "i"}


def money(x: float) -> float:
    return round(float(x) + 0.0, 2)
