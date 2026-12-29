"""AML investigation case management.

A case groups one or more AML alerts for a customer, carries its own priority, assignee,
notes, evidence register and timeline, and ends with a recorded resolution. Every change is
written to the case timeline and to the audit trail.
"""
from __future__ import annotations

from datetime import timedelta

from bson import ObjectId
from pymongo import DESCENDING
from pymongo.database import Database

from app.core.exceptions import BusinessRuleError, ForbiddenError, NotFoundError
from app.core.roles import COMPLIANCE_ROLES, STAFF_ROLES
from app.database import collections as C
from app.services import audit_service, notification_service
from app.utils.helpers import next_sequence, oid, paginate, safe_regex, serialize, utcnow

STATUSES = ["OPEN", "INVESTIGATING", "ESCALATED", "PENDING_DECISION", "CLOSED"]
TRANSITIONS = {
    "OPEN": {"INVESTIGATING", "ESCALATED", "PENDING_DECISION"},
    "INVESTIGATING": {"ESCALATED", "PENDING_DECISION"},
    "ESCALATED": {"INVESTIGATING", "PENDING_DECISION"},
    "PENDING_DECISION": {"INVESTIGATING", "ESCALATED"},
    "CLOSED": set(),
}
OUTCOMES = ["NO_FURTHER_ACTION", "SUSPICIOUS_MATTER_REPORTED", "ACCOUNT_RESTRICTED", "CUSTOMER_EXITED", "REFERRED_EXTERNALLY"]
SLA_DAYS = {"CRITICAL": 2, "HIGH": 5, "MEDIUM": 10, "LOW": 20}


def _event(actor: dict | None, action: str, note: str = "") -> dict:
    return {"id": str(ObjectId()), "at": utcnow(), "by": actor["email"] if actor else "system",
            "by_name": actor["full_name"] if actor else "System", "action": action, "note": note}


def _get(db: Database, case_id: str) -> dict:
    case = db[C.AML_CASES].find_one({"_id": oid(case_id, "Case")})
    if not case:
        raise NotFoundError("Case not found.")
    return case


def create_case(db: Database, *, alert_ids: list[str], title: str | None, priority: str | None, description: str | None, actor: dict) -> dict:
    if not alert_ids:
        raise BusinessRuleError("Select at least one alert to open a case.")
    alerts = list(db[C.AML_ALERTS].find({"_id": {"$in": [oid(a, "Alert") for a in alert_ids]}}))
    if len(alerts) != len(set(alert_ids)):
        raise NotFoundError("One or more alerts were not found.")
    customers = {a["customer_id"] for a in alerts}
    if len(customers) > 1:
        raise BusinessRuleError("A case can only group alerts for one customer.", code="MULTIPLE_CUSTOMERS")
    already = db[C.AML_CASES].find_one({"alert_ids": {"$in": [a["_id"] for a in alerts]}, "status": {"$ne": "CLOSED"}})
    if already:
        raise BusinessRuleError(f"Alert is already part of open case {already['case_number']}.", code="ALERT_IN_CASE")
    sev_rank = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    top = min(alerts, key=lambda a: sev_rank[a["severity"]])
    prio = priority or top["severity"]
    now = utcnow()
    doc = {
        "case_number": f"CASE-{next_sequence(db, 'case_number'):05d}",
        "title": (title or f"{top['customer_name']} — {', '.join(sorted({r['name'] for a in alerts for r in a.get('triggered_rules', [])})) or 'AML review'}")[:160],
        "description": description or "",
        "status": "OPEN", "priority": prio,
        "customer_id": top["customer_id"], "customer_name": top["customer_name"], "customer_number": top["customer_number"],
        "alert_ids": [a["_id"] for a in alerts], "alert_numbers": [a["alert_number"] for a in alerts],
        "total_amount": round(sum(a.get("amount", 0) for a in alerts), 2), "max_risk_score": max(a["risk_score"] for a in alerts),
        "assigned_to": actor["_id"], "assigned_to_name": actor["full_name"],
        "notes": [], "evidence": [],
        "timeline": [_event(actor, "CASE_OPENED", f"Opened from {', '.join(a['alert_number'] for a in alerts)}")],
        "resolution": None, "due_at": now + timedelta(days=SLA_DAYS[prio]),
        "created_by": actor["email"], "created_at": now, "updated_at": now,
        "is_synthetic": any(a.get("is_synthetic") for a in alerts),
    }
    db[C.AML_CASES].insert_one(doc)
    db[C.AML_ALERTS].update_many({"_id": {"$in": doc["alert_ids"]}}, {
        "$set": {"case_id": doc["_id"], "case_number": doc["case_number"], "updated_at": now},
        "$push": {"history": {"at": now, "by": actor["email"], "action": "ADDED_TO_CASE", "note": doc["case_number"]}}})
    audit_service.record(db, action="CASE_OPENED", actor=actor, entity_type="case", entity_id=doc["_id"],
                         details={"case_number": doc["case_number"], "alerts": doc["alert_numbers"], "priority": prio})
    return case_detail(db, str(doc["_id"]))


def list_cases(db: Database, *, status: str | None, priority: str | None, assigned: str | None, q: str | None,
               page: int, page_size: int, viewer: dict) -> dict:
    flt: dict = {}
    if status:
        flt["status"] = {"$in": status.split(",")}
    if priority:
        flt["priority"] = {"$in": priority.split(",")}
    if assigned == "me":
        flt["assigned_to"] = viewer["_id"]
    if q:
        flt["$or"] = [{"case_number": safe_regex(q)}, {"title": safe_regex(q)}, {"customer_name": safe_regex(q)},
                      {"alert_numbers": safe_regex(q)}]
    total = db[C.AML_CASES].count_documents(flt)
    items = list(db[C.AML_CASES].find(flt, {"notes": 0, "timeline": 0}).sort([("updated_at", DESCENDING)])
                 .skip((page - 1) * page_size).limit(page_size))
    now = utcnow()
    for c in items:
        c["evidence_count"] = len(c.pop("evidence", []))
        c["overdue"] = c["status"] != "CLOSED" and c.get("due_at") and c["due_at"] < now
    counts = {r["_id"]: r["n"] for r in db[C.AML_CASES].aggregate([{"$group": {"_id": "$status", "n": {"$sum": 1}}}])}
    return {"items": serialize(items), "counts": counts, **paginate(page, page_size, total)}


def case_detail(db: Database, case_id: str) -> dict:
    case = _get(db, case_id)
    alerts = list(db[C.AML_ALERTS].find({"_id": {"$in": case["alert_ids"]}}, {"comments": 0, "ml.features": 0}))
    customer = db[C.CUSTOMERS].find_one({"_id": case["customer_id"]}) if case.get("customer_id") else None
    audit = list(db[C.AUDIT_LOGS].find({"entity_type": "case", "entity_id": str(case["_id"])}).sort("created_at", DESCENDING).limit(50))
    return serialize({"case": case, "alerts": alerts, "customer": customer, "audit": audit})


def _touch(db: Database, case: dict, actor: dict, action: str, note: str, set_: dict | None = None, push: dict | None = None):
    update = {"$set": {"updated_at": utcnow(), **(set_ or {})}, "$push": {"timeline": _event(actor, action, note), **(push or {})}}
    db[C.AML_CASES].update_one({"_id": case["_id"]}, update)
    audit_service.record(db, action=action, actor=actor, entity_type="case", entity_id=case["_id"],
                         details={"case_number": case["case_number"], "note": note[:300]})


def _require_open(case: dict):
    if case["status"] == "CLOSED":
        raise BusinessRuleError("This case is closed.", code="CASE_CLOSED")


def assign(db: Database, case_id: str, assignee_id: str | None, actor: dict) -> dict:
    case = _get(db, case_id)
    _require_open(case)
    assignee = actor if not assignee_id else db[C.USERS].find_one({"_id": oid(assignee_id, "User")})
    if not assignee or assignee["role"] not in STAFF_ROLES or not assignee.get("is_active"):
        raise BusinessRuleError("Cases can only be assigned to active bank staff.")
    _touch(db, case, actor, "CASE_ASSIGNED", f"Assigned to {assignee['full_name']}",
           {"assigned_to": assignee["_id"], "assigned_to_name": assignee["full_name"]})
    if assignee["_id"] != actor["_id"]:
        notification_service.notify(db, assignee["_id"], title=f"Case {case['case_number']} assigned to you", body=case["title"][:160],
                                    category="AML_ALERT", link=f"/compliance/cases/{case['_id']}")
    return case_detail(db, case_id)


def set_priority(db: Database, case_id: str, priority: str, actor: dict) -> dict:
    case = _get(db, case_id)
    _require_open(case)
    if case["priority"] == priority:
        raise BusinessRuleError("The case already has this priority.")
    _touch(db, case, actor, "CASE_PRIORITY_CHANGED", f"{case['priority']} → {priority}",
           {"priority": priority, "due_at": case["created_at"] + timedelta(days=SLA_DAYS[priority])})
    return case_detail(db, case_id)


def change_status(db: Database, case_id: str, status: str, note: str, actor: dict) -> dict:
    case = _get(db, case_id)
    _require_open(case)
    if status not in TRANSITIONS[case["status"]]:
        raise BusinessRuleError(f"Cannot move a case from {case['status']} to {status}.", code="INVALID_TRANSITION")
    _touch(db, case, actor, f"CASE_{status}", note, {"status": status})
    if status == "ESCALATED":
        notification_service.notify_roles(db, [r.value for r in COMPLIANCE_ROLES], title=f"Case {case['case_number']} escalated",
                                          body=note[:160], category="AML_ALERT", link=f"/compliance/cases/{case['_id']}")
    return case_detail(db, case_id)


def add_note(db: Database, case_id: str, text: str, actor: dict) -> dict:
    case = _get(db, case_id)
    _require_open(case)
    note = {"id": str(ObjectId()), "at": utcnow(), "by": actor["email"], "by_name": actor["full_name"], "text": text}
    _touch(db, case, actor, "CASE_NOTE_ADDED", text[:120], push={"notes": note})
    return case_detail(db, case_id)


def add_evidence(db: Database, case_id: str, *, title: str, kind: str, description: str, reference: str | None, actor: dict) -> dict:
    case = _get(db, case_id)
    _require_open(case)
    ev = {"id": str(ObjectId()), "at": utcnow(), "by": actor["email"], "by_name": actor["full_name"], "title": title, "kind": kind,
          "description": description, "reference": reference}
    _touch(db, case, actor, "CASE_EVIDENCE_ADDED", f"{kind}: {title}", push={"evidence": ev})
    return case_detail(db, case_id)


# ------------------------------------------------------------------ evidence files
MAX_EVIDENCE_BYTES = 10 * 1024 * 1024
MAX_FILES_PER_CASE = 50
# extension -> (content type, accepted leading bytes). Text formats have no magic number; they must decode as UTF-8.
EVIDENCE_TYPES = {
    ".pdf": ("application/pdf", (b"%PDF-",)),
    ".png": ("image/png", (b"\x89PNG\r\n\x1a\n",)),
    ".jpg": ("image/jpeg", (b"\xff\xd8\xff",)),
    ".jpeg": ("image/jpeg", (b"\xff\xd8\xff",)),
    ".docx": ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", (b"PK\x03\x04",)),
    ".xlsx": ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", (b"PK\x03\x04",)),
    ".csv": ("text/csv", None),
    ".txt": ("text/plain", None),
    ".eml": ("message/rfc822", None),
}


def _safe_name(name: str) -> str:
    import re
    from pathlib import PurePath
    base = PurePath(name.replace("\\", "/")).name
    base = re.sub(r"[^A-Za-z0-9._ -]+", "_", base).strip(" .") or "file"
    return base[:120]


def validate_evidence_file(filename: str, data: bytes) -> tuple[str, str]:
    """Returns (safe filename, content type) or raises. Checks size, extension and file signature."""
    from pathlib import PurePath
    name = _safe_name(filename or "")
    ext = PurePath(name).suffix.lower()
    if ext not in EVIDENCE_TYPES:
        raise BusinessRuleError(f"File type {ext or '(none)'} is not allowed. Allowed: {', '.join(sorted(EVIDENCE_TYPES))}.", code="UNSUPPORTED_FILE")
    if not data:
        raise BusinessRuleError("The file is empty.")
    if len(data) > MAX_EVIDENCE_BYTES:
        raise BusinessRuleError("Evidence files are limited to 10 MB.", code="FILE_TOO_LARGE")
    ctype, magic = EVIDENCE_TYPES[ext]
    if magic and not any(data.startswith(m) for m in magic):
        raise BusinessRuleError("The file's contents don't match its extension.", code="FILE_SIGNATURE_MISMATCH")
    if magic is None:
        try:
            data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise BusinessRuleError("Text evidence must be UTF-8 encoded.", code="FILE_SIGNATURE_MISMATCH") from exc
    return name, ctype


def upload_evidence(db: Database, case_id: str, *, filename: str, data: bytes, title: str, kind: str, description: str, actor: dict) -> dict:
    import hashlib
    from pathlib import PurePath
    from app.services import storage_service
    case = _get(db, case_id)
    _require_open(case)
    if sum(1 for e in case.get("evidence", []) if e.get("file")) >= MAX_FILES_PER_CASE:
        raise BusinessRuleError(f"A case can hold at most {MAX_FILES_PER_CASE} files.")
    name, ctype = validate_evidence_file(filename, data)
    digest = hashlib.sha256(data).hexdigest()
    if any((e.get("file") or {}).get("sha256") == digest for e in case.get("evidence", [])):
        raise BusinessRuleError("This exact file is already attached to the case.", code="DUPLICATE_FILE")
    ev_id = str(ObjectId())
    # stored under a server-generated key: the user's filename is never used as a path
    stored = storage_service.save_bytes(f"evidence/{case['_id']}/{ev_id}{PurePath(name).suffix.lower()}", data, ctype)
    ev = {"id": ev_id, "at": utcnow(), "by": actor["email"], "by_name": actor["full_name"], "title": title, "kind": kind,
          "description": description, "reference": None,
          "file": {"filename": name, "content_type": ctype, "size": len(data), "sha256": digest, "stored": stored}}
    _touch(db, case, actor, "CASE_EVIDENCE_UPLOADED", f"{kind}: {title} ({name}, {len(data):,} bytes, sha256 {digest[:12]}…)", push={"evidence": ev})
    return case_detail(db, case_id)


def evidence_file(db: Database, case_id: str, evidence_id: str, actor: dict) -> tuple[dict, bytes, bool]:
    """Returns (file metadata, bytes, integrity_ok). Every download is audited."""
    import hashlib
    from app.services import storage_service
    case = _get(db, case_id)
    ev = next((e for e in case.get("evidence", []) if e.get("id") == evidence_id and e.get("file")), None)
    if not ev:
        raise NotFoundError("Evidence file not found.")
    data = storage_service.read_bytes(ev["file"]["stored"])
    ok = hashlib.sha256(data).hexdigest() == ev["file"]["sha256"]
    audit_service.record(db, action="CASE_EVIDENCE_DOWNLOADED" if ok else "CASE_EVIDENCE_INTEGRITY_FAILED", actor=actor, entity_type="case",
                         entity_id=case["_id"], details={"case_number": case["case_number"], "evidence_id": evidence_id, "filename": ev["file"]["filename"]})
    return ev["file"], data, ok


def link_alerts(db: Database, case_id: str, alert_ids: list[str], actor: dict) -> dict:
    case = _get(db, case_id)
    _require_open(case)
    alerts = list(db[C.AML_ALERTS].find({"_id": {"$in": [oid(a, "Alert") for a in alert_ids]}}))
    if not alerts:
        raise NotFoundError("Alert not found.")
    if any(a["customer_id"] != case["customer_id"] for a in alerts):
        raise BusinessRuleError("Only alerts for the same customer can be linked.", code="MULTIPLE_CUSTOMERS")
    new = [a for a in alerts if a["_id"] not in case["alert_ids"]]
    if not new:
        raise BusinessRuleError("These alerts are already linked.")
    now = utcnow()
    _touch(db, case, actor, "CASE_ALERTS_LINKED", ", ".join(a["alert_number"] for a in new),
           {"total_amount": round(case.get("total_amount", 0) + sum(a.get("amount", 0) for a in new), 2),
            "max_risk_score": max([case.get("max_risk_score", 0)] + [a["risk_score"] for a in new])},
           push={"alert_ids": {"$each": [a["_id"] for a in new]}, "alert_numbers": {"$each": [a["alert_number"] for a in new]}})
    db[C.AML_ALERTS].update_many({"_id": {"$in": [a["_id"] for a in new]}}, {
        "$set": {"case_id": case["_id"], "case_number": case["case_number"], "updated_at": now}})
    return case_detail(db, case_id)


def resolve(db: Database, case_id: str, outcome: str, rationale: str, actor: dict) -> dict:
    case = _get(db, case_id)
    _require_open(case)
    if actor["role"] not in COMPLIANCE_ROLES:
        raise ForbiddenError("Only compliance officers can record a case decision.")
    now = utcnow()
    resolution = {"outcome": outcome, "rationale": rationale, "decided_by": actor["email"], "decided_by_name": actor["full_name"], "decided_at": now}
    _touch(db, case, actor, "CASE_CLOSED", f"{outcome}: {rationale}", {"status": "CLOSED", "resolution": resolution, "closed_at": now})
    return case_detail(db, case_id)


def case_stats(db: Database) -> dict:
    now = utcnow()
    by_status = {r["_id"]: r["n"] for r in db[C.AML_CASES].aggregate([{"$group": {"_id": "$status", "n": {"$sum": 1}}}])}
    by_priority = {r["_id"]: r["n"] for r in db[C.AML_CASES].aggregate([
        {"$match": {"status": {"$ne": "CLOSED"}}}, {"$group": {"_id": "$priority", "n": {"$sum": 1}}}])}
    overdue = db[C.AML_CASES].count_documents({"status": {"$ne": "CLOSED"}, "due_at": {"$lt": now}})
    outcomes = {r["_id"]: r["n"] for r in db[C.AML_CASES].aggregate([
        {"$match": {"status": "CLOSED"}}, {"$group": {"_id": "$resolution.outcome", "n": {"$sum": 1}}}])}
    return {"by_status": by_status, "open_by_priority": by_priority, "overdue": overdue, "outcomes": outcomes}
