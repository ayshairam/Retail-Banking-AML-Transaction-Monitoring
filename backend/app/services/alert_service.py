"""AML alert queue, investigation workflow and dispositions."""
from __future__ import annotations

from datetime import datetime

from bson import ObjectId
from pymongo import DESCENDING
from pymongo.database import Database

from app.core.exceptions import BusinessRuleError, ForbiddenError, NotFoundError
from app.core.roles import COMPLIANCE_ROLES, STAFF_ROLES
from app.database import collections as C
from app.services import audit_service, notification_service
from app.utils.helpers import oid, paginate, safe_regex, serialize, utcnow

TRANSITIONS = {
    "OPEN": {"UNDER_REVIEW", "ESCALATED", "CLEARED", "CONFIRMED_SUSPICIOUS"},
    "UNDER_REVIEW": {"ESCALATED", "CLEARED", "CONFIRMED_SUSPICIOUS"},
    "ESCALATED": {"UNDER_REVIEW", "CLEARED", "CONFIRMED_SUSPICIOUS"},
    "CLEARED": set(),
    "CONFIRMED_SUSPICIOUS": set(),
}
FINAL = {"CLEARED", "CONFIRMED_SUSPICIOUS"}
SEVERITY_ORDER = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}


def list_alerts(db: Database, *, status: str | None, severity: str | None, rule_code: str | None, assigned: str | None,
                q: str | None, date_from: datetime | None, date_to: datetime | None, customer_id: str | None,
                sort: str, page: int, page_size: int, viewer: dict) -> dict:
    flt: dict = {}
    if status:
        flt["status"] = {"$in": status.split(",")}
    if severity:
        flt["severity"] = {"$in": severity.split(",")}
    if rule_code:
        flt["triggered_rules.code"] = rule_code
    if assigned == "me":
        flt["assigned_to"] = viewer["_id"]
    elif assigned == "unassigned":
        flt["assigned_to"] = None
    if customer_id:
        flt["customer_id"] = oid(customer_id, "Customer")
    if q:
        flt["$or"] = [{"alert_number": safe_regex(q)}, {"customer_name": safe_regex(q)}, {"customer_number": safe_regex(q)},
                      {"transaction_reference": safe_regex(q)}, {"account_number": safe_regex(q)}]
    if date_from or date_to:
        flt["created_at"] = {k: v for k, v in (("$gte", date_from), ("$lte", date_to)) if v}
    sort_map = {"newest": [("created_at", DESCENDING)], "oldest": [("created_at", 1)], "risk": [("risk_score", DESCENDING), ("created_at", DESCENDING)],
                "sla": [("sla_due_at", 1)], "amount": [("amount", DESCENDING)]}
    total = db[C.AML_ALERTS].count_documents(flt)
    cur = (db[C.AML_ALERTS].find(flt, {"comments": 0, "history": 0, "ml.features": 0}).sort(sort_map.get(sort, sort_map["newest"]))
           .skip((page - 1) * page_size).limit(page_size))
    return {"items": serialize(list(cur)), **paginate(page, page_size, total)}


def get_alert(db: Database, alert_id: str) -> dict:
    alert = db[C.AML_ALERTS].find_one({"_id": oid(alert_id, "Alert")})
    if not alert:
        raise NotFoundError("Alert not found.")
    return alert


def alert_detail(db: Database, alert_id: str) -> dict:
    alert = get_alert(db, alert_id)
    txn = db[C.TRANSACTIONS].find_one({"_id": alert["transaction_id"]})
    customer = db[C.CUSTOMERS].find_one({"_id": alert["customer_id"]})
    account = db[C.ACCOUNTS].find_one({"_id": alert["account_id"]})
    recent = list(db[C.TRANSACTIONS].find(
        {"$or": [{"account_id": alert["account_id"]}, {"counterparty_account_id": alert["account_id"]}],
         "created_at": {"$lte": alert["created_at"]}}, {"risk.ml.features": 0}).sort("created_at", DESCENDING).limit(15))
    related = list(db[C.AML_ALERTS].find({"customer_id": alert["customer_id"], "_id": {"$ne": alert["_id"]}},
                                         {"alert_number": 1, "status": 1, "severity": 1, "risk_score": 1, "created_at": 1, "triggered_rules.code": 1})
                   .sort("created_at", DESCENDING).limit(10))
    reports = list(db[C.AI_REPORTS].find({"alert_id": alert["_id"]}, {"content": 0, "prompt": 0}).sort("created_at", DESCENDING))
    # CBA investigation workspace extras: linked case, audit history, fixed rule playbook, counterparties.
    from app.services.intelligence_service import suggested_steps
    case = db[C.AML_CASES].find_one({"alert_ids": alert["_id"]}, {"case_number": 1, "status": 1, "priority": 1, "title": 1})
    audit = list(db[C.AUDIT_LOGS].find({"entity_type": "alert", "entity_id": str(alert["_id"])}).sort("created_at", DESCENDING).limit(30))
    cps = list(db[C.TRANSACTIONS].aggregate([
        {"$match": {"$or": [{"account_id": alert["account_id"]}, {"counterparty_account_id": alert["account_id"]}], "type": "TRANSFER"}},
        {"$project": {"other": {"$cond": [{"$eq": ["$account_id", alert["account_id"]]}, "$counterparty_account_number", "$account_number"]},
                      "other_cust": {"$cond": [{"$eq": ["$account_id", alert["account_id"]]}, "$counterparty_customer_id", "$customer_id"]},
                      "amount": 1, "is_flagged": 1}},
        {"$group": {"_id": {"acc": "$other", "cust": "$other_cust"}, "n": {"$sum": 1}, "total": {"$sum": "$amount"},
                    "flagged": {"$sum": {"$cond": ["$is_flagged", 1, 0]}}}},
        {"$sort": {"total": -1}}, {"$limit": 8}]))
    names = {c["_id"]: c for c in db[C.CUSTOMERS].find({"_id": {"$in": [r["_id"]["cust"] for r in cps if r["_id"].get("cust")]}},
                                                         {"full_name": 1, "risk_level": 1})}
    related_accounts = [{"account_number": r["_id"]["acc"], "customer_id": r["_id"].get("cust"),
                         "customer_name": names.get(r["_id"].get("cust"), {}).get("full_name"),
                         "risk_level": names.get(r["_id"].get("cust"), {}).get("risk_level"),
                         "transfers": r["n"], "total": round(r["total"], 2), "flagged": r["flagged"]} for r in cps if r["_id"].get("acc")]
    return serialize({"alert": alert, "transaction": txn, "customer": customer, "account": account,
                      "recent_transactions": recent, "related_alerts": related, "ai_reports": reports,
                      "case": case, "audit": audit, "suggested_steps": suggested_steps(alert), "related_accounts": related_accounts})


def assign(db: Database, alert_id: str, assignee_id: str | None, actor: dict) -> dict:
    alert = get_alert(db, alert_id)
    if alert["status"] in FINAL:
        raise BusinessRuleError("Closed alerts cannot be reassigned.")
    assignee = actor if not assignee_id else db[C.USERS].find_one({"_id": oid(assignee_id, "User")})
    if not assignee or assignee["role"] not in STAFF_ROLES:
        raise BusinessRuleError("Alerts can only be assigned to bank staff.")
    db[C.AML_ALERTS].update_one({"_id": alert["_id"]}, {
        "$set": {"assigned_to": assignee["_id"], "assigned_to_name": assignee["full_name"], "updated_at": utcnow()},
        "$push": {"history": {"at": utcnow(), "by": actor["email"], "action": "ASSIGNED", "note": f"Assigned to {assignee['full_name']}"}}})
    audit_service.record(db, action="ALERT_ASSIGNED", actor=actor, entity_type="alert", entity_id=alert["_id"],
                         details={"assignee": assignee["email"]})
    if assignee["_id"] != actor["_id"]:
        notification_service.notify(db, assignee["_id"], title=f"Alert {alert['alert_number']} assigned to you",
                                    body=alert["summary"][:160], category="AML_ALERT", link=f"/compliance/alerts/{alert['_id']}")
    return serialize(get_alert(db, alert_id))


def change_status(db: Database, alert_id: str, new_status: str, note: str, actor: dict) -> dict:
    alert = get_alert(db, alert_id)
    if new_status not in TRANSITIONS[alert["status"]]:
        raise BusinessRuleError(f"Cannot move an alert from {alert['status']} to {new_status}.", code="INVALID_TRANSITION")
    if new_status in FINAL and actor["role"] not in COMPLIANCE_ROLES:
        raise ForbiddenError("Only compliance officers can close an alert.")
    if new_status in FINAL and alert.get("transaction_on_hold"):
        raise BusinessRuleError("Release or reject the held transaction before closing this alert.", code="HOLD_PENDING")
    now = utcnow()
    update = {"status": new_status, "updated_at": now}
    if new_status in FINAL:
        update |= {"closed_at": now, "closed_by": actor["email"], "disposition_note": note}
    if not alert.get("assigned_to"):
        update |= {"assigned_to": actor["_id"], "assigned_to_name": actor["full_name"]}
    db[C.AML_ALERTS].update_one({"_id": alert["_id"]}, {"$set": update, "$push": {"history": {
        "at": now, "by": actor["email"], "action": f"STATUS_{new_status}", "note": note}}})
    if new_status == "CONFIRMED_SUSPICIOUS":
        cust = db[C.CUSTOMERS].find_one({"_id": alert["customer_id"]})
        if cust and cust.get("risk_level") in ("LOW", "MEDIUM"):
            db[C.CUSTOMERS].update_one({"_id": cust["_id"]}, {"$set": {
                "risk_level": "HIGH", "risk_level_reason": f"Raised after alert {alert['alert_number']} was confirmed suspicious",
                "updated_at": now}})
            audit_service.record(db, action="CUSTOMER_RISK_RAISED", actor=actor, entity_type="customer", entity_id=cust["_id"],
                                 details={"from": cust["risk_level"], "to": "HIGH", "alert": alert["alert_number"]})
    if new_status == "ESCALATED":
        notification_service.notify_roles(db, [r.value for r in COMPLIANCE_ROLES], title=f"Alert {alert['alert_number']} escalated",
                                          body=note[:160], category="AML_ALERT", link=f"/compliance/alerts/{alert['_id']}")
    audit_service.record(db, action=f"ALERT_{new_status}", actor=actor, entity_type="alert", entity_id=alert["_id"],
                         details={"from": alert["status"], "note": note})
    return serialize(get_alert(db, alert_id))


def comment(db: Database, alert_id: str, text: str, actor: dict) -> dict:
    alert = get_alert(db, alert_id)
    c = {"id": str(ObjectId()), "at": utcnow(), "by": actor["email"], "by_name": actor["full_name"], "text": text}
    db[C.AML_ALERTS].update_one({"_id": alert["_id"]}, {"$push": {"comments": c}, "$set": {"updated_at": utcnow()}})
    audit_service.record(db, action="ALERT_COMMENT", actor=actor, entity_type="alert", entity_id=alert["_id"])
    return serialize(c)
