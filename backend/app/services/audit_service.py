"""Tamper-evident audit trail of security- and compliance-relevant actions.

Every record carries a sequence number and a SHA-256 hash over its own content plus the hash
of the previous record (a hash chain). Changing, deleting or re-ordering any record breaks the
chain, which ``verify_chain`` detects and reports. The chain head (last sequence + hash) is kept
in ``audit_chain_state`` and advanced with an optimistic compare-and-set, so concurrent writers
cannot fork the chain. The application only ever inserts into ``audit_logs``.
"""
from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime
from typing import Any

from bson import ObjectId
from pymongo.database import Database

from app.database import collections as C
from app.utils.helpers import utcnow

log = logging.getLogger("audit")
GENESIS = "0" * 64
CHAIN_ID = "audit_logs"


def _canon(v: Any):
    if isinstance(v, datetime):
        return v.replace(tzinfo=None).isoformat(timespec="milliseconds")
    if isinstance(v, ObjectId):
        return str(v)
    if isinstance(v, dict):
        return {str(k): _canon(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_canon(x) for x in v]
    return v


HASHED_FIELDS = ("seq", "action", "actor_id", "actor_email", "actor_role", "entity_type", "entity_id", "details", "ip", "created_at", "prev_hash")


def compute_hash(doc: dict) -> str:
    body = {k: _canon(doc.get(k)) for k in HASHED_FIELDS}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()


def record(
    db: Database,
    *,
    action: str,
    actor: dict | None,
    entity_type: str,
    entity_id: Any = None,
    details: dict | None = None,
    ip: str | None = None,
    session=None,
) -> None:
    now = utcnow()
    doc = {
        "action": action,
        "actor_id": actor.get("_id") if actor else None,
        "actor_email": actor.get("email") if actor else "system",
        "actor_role": actor.get("role") if actor else "SYSTEM",
        "entity_type": entity_type,
        "entity_id": str(entity_id) if entity_id is not None else None,
        "details": details or {},
        "ip": ip,
        # Mongo stores milliseconds; truncate now so the hash matches what is read back
        "created_at": now.replace(microsecond=(now.microsecond // 1000) * 1000),
    }
    state = db["audit_chain_state"]
    for _ in range(25):  # optimistic compare-and-set on the chain head
        head = state.find_one({"_id": CHAIN_ID}, session=session) or {"seq": 0, "hash": GENESIS}
        doc["seq"] = head["seq"] + 1
        doc["prev_hash"] = head["hash"]
        doc["hash"] = compute_hash(doc)
        if head["seq"] == 0 and "_id" not in head:
            try:
                state.insert_one({"_id": CHAIN_ID, "seq": doc["seq"], "hash": doc["hash"], "started_at": now}, session=session)
                break
            except Exception:  # someone else started the chain first
                continue
        res = state.update_one({"_id": CHAIN_ID, "seq": head["seq"], "hash": head["hash"]},
                               {"$set": {"seq": doc["seq"], "hash": doc["hash"], "updated_at": now}}, session=session)
        if res.modified_count == 1:
            break
    else:  # extremely unlikely; never lose the audit record itself
        doc.pop("seq"), doc.pop("prev_hash"), doc.pop("hash")
        doc["chain_error"] = "chain head contention"
    db[C.AUDIT_LOGS].insert_one(doc, session=session)
    log.info("audit action=%s entity=%s:%s actor=%s seq=%s", action, entity_type, doc["entity_id"], doc["actor_email"], doc.get("seq"))


def verify_chain(db: Database, limit: int | None = None) -> dict:
    """Walks the chain in sequence order and reports the first break, if any."""
    total = db[C.AUDIT_LOGS].count_documents({})
    legacy = db[C.AUDIT_LOGS].count_documents({"seq": {"$exists": False}})
    head = db["audit_chain_state"].find_one({"_id": CHAIN_ID})
    cur = db[C.AUDIT_LOGS].find({"seq": {"$exists": True}}).sort("seq", 1)
    if limit:
        cur = cur.limit(limit)
    prev_hash, expected_seq, checked = GENESIS, 1, 0
    issue = None
    for d in cur:
        checked += 1
        if d["seq"] != expected_seq:
            issue = {"seq": expected_seq, "problem": f"Record {expected_seq} is missing (next found is {d['seq']})."}
            break
        if d.get("prev_hash") != prev_hash:
            issue = {"seq": d["seq"], "problem": "The link to the previous record does not match (records removed or re-ordered)."}
            break
        if compute_hash(d) != d.get("hash"):
            issue = {"seq": d["seq"], "problem": "The record's content no longer matches its hash (record modified).", "action": d.get("action")}
            break
        prev_hash, expected_seq = d["hash"], d["seq"] + 1
    if not issue and head and not limit and head["seq"] != expected_seq - 1:
        issue = {"seq": head["seq"], "problem": f"The chain head says {head['seq']} records but only {expected_seq - 1} were found (records deleted at the end)."}
    return {"valid": issue is None, "checked": checked, "total_records": total, "legacy_unchained": legacy,
            "head_seq": head["seq"] if head else 0, "first_problem": issue, "verified_at": utcnow()}
