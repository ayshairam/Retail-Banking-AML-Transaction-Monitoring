"""AML command centre, transaction monitoring feed, investigation playbook and admin overview.

All figures are live MongoDB aggregations. The monitoring feed reflects whatever has been
posted to the demo database (app activity, seed script or ETL import); it is not a live
banking network.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from pymongo import DESCENDING
from pymongo.database import Database

from app.core.config import get_settings
from app.core.roles import PERMISSIONS
from app.database import collections as C
from app.services import ml_service
from app.services.ai import ollama_client
from app.utils.helpers import safe_regex, serialize, utcnow

OPEN_STATES = ["OPEN", "UNDER_REVIEW", "ESCALATED"]

# Investigation playbook per rule type — fixed guidance written for this project, not AI output.
PLAYBOOK = {
    "LARGE_TRANSACTION": ["Confirm the source of funds with documentary evidence (payslip, sale deed, invoice).",
                          "Compare the amount with the customer's declared income and occupation."],
    "HIGH_FREQUENCY": ["Review all transactions in the velocity window for a common counterparty or purpose.",
                       "Check whether the activity matches the customer's normal channel and time-of-day pattern."],
    "STRUCTURING": ["List cash deposits/withdrawals just below the reporting threshold over the last 30 days.",
                    "Consider whether the pattern indicates deliberate splitting to avoid reporting; escalate if so."],
    "HIGH_RISK_GEOGRAPHY": ["Verify the business purpose of activity linked to the high-risk jurisdiction.",
                            "Check the counterparty and jurisdiction against sanctions and adverse-media lists."],
    "RAPID_MOVEMENT": ["Trace where incoming funds went next (use the Network view).",
                       "Assess whether the account is acting as a pass-through or mule account."],
    "DORMANT_REACTIVATION": ["Confirm the customer's identity and that they initiated the reactivation.",
                             "Review recent profile/contact changes and login history for account takeover signs."],
    "INCOME_PROFILE_MISMATCH": ["Request updated income/KYC information from the customer.",
                                "Check whether the KYC profile (occupation, income) needs refreshing."],
    "NEW_ACCOUNT_HIGH_VALUE": ["Review onboarding KYC documents and the source of the opening funds.",
                               "Check for links to other recently opened accounts."],
}
GENERIC_STEPS = ["Record your findings as investigation notes before changing the alert status.",
                 "If suspicion remains after review, open a case and record a decision with rationale."]


def suggested_steps(alert: dict) -> list[dict]:
    steps = []
    for r in alert.get("triggered_rules", []):
        for s in PLAYBOOK.get(r.get("rule_type"), []):
            steps.append({"rule": r["name"], "step": s})
    ml = alert.get("ml") or {}
    if ml.get("available") and ml.get("probability_suspicious", 0) >= 0.5 and not alert.get("triggered_rules"):
        steps.append({"rule": "ML model", "step": "The ML model flagged this without a rule hit: review the top risk components "
                                                  "and recent behaviour to decide whether the model or the rules are right."})
    if alert.get("transaction_on_hold"):
        steps.insert(0, {"rule": "Hold", "step": "The transaction is held: release or reject it before closing the alert."})
    steps += [{"rule": "Process", "step": s} for s in GENERIC_STEPS]
    return steps


# ---------------------------------------------------------------- command centre
def command_centre(db: Database, days: int = 30) -> dict:
    now = utcnow()
    since = now - timedelta(days=days)
    alerts = db[C.AML_ALERTS]
    rule_perf = list(alerts.aggregate([
        {"$match": {"created_at": {"$gte": since}}}, {"$unwind": "$triggered_rules"},
        {"$group": {"_id": {"code": "$triggered_rules.code", "name": "$triggered_rules.name"}, "alerts": {"$sum": 1},
                    "confirmed": {"$sum": {"$cond": [{"$eq": ["$status", "CONFIRMED_SUSPICIOUS"]}, 1, 0]}},
                    "cleared": {"$sum": {"$cond": [{"$eq": ["$status", "CLEARED"]}, 1, 0]}},
                    "open": {"$sum": {"$cond": [{"$in": ["$status", OPEN_STATES]}, 1, 0]}},
                    "avg_score": {"$avg": "$risk_score"}}},
        {"$sort": {"alerts": -1}}]))
    rules_cfg = {r["code"]: r for r in db[C.AML_RULES].find({}, {"code": 1, "enabled": 1, "severity": 1})}
    for r in rules_cfg:
        if not any(p["_id"]["code"] == r for p in rule_perf):
            rule_perf.append({"_id": {"code": r, "name": db[C.AML_RULES].find_one({"code": r})["name"]}, "alerts": 0, "confirmed": 0,
                              "cleared": 0, "open": 0, "avg_score": None})
    sla = {
        "open_within_sla": alerts.count_documents({"status": {"$in": OPEN_STATES}, "sla_due_at": {"$gte": now}}),
        "overdue": alerts.count_documents({"status": {"$in": OPEN_STATES}, "sla_due_at": {"$lt": now}}),
        "due_24h": alerts.count_documents({"status": {"$in": OPEN_STATES}, "sla_due_at": {"$gte": now, "$lt": now + timedelta(hours=24)}}),
    }
    closed = list(alerts.aggregate([
        {"$match": {"closed_at": {"$exists": True}}},
        {"$project": {"in_sla": {"$lte": ["$closed_at", "$sla_due_at"]}, "status": 1,
                      "h": {"$divide": [{"$subtract": ["$closed_at", "$created_at"]}, 3_600_000]}}},
        {"$group": {"_id": None, "n": {"$sum": 1}, "in_sla": {"$sum": {"$cond": ["$in_sla", 1, 0]}}, "avg_h": {"$avg": "$h"},
                    "confirmed": {"$sum": {"$cond": [{"$eq": ["$status", "CONFIRMED_SUSPICIOUS"]}, 1, 0]}}}}]))
    c = closed[0] if closed else {"n": 0, "in_sla": 0, "avg_h": None, "confirmed": 0}
    sla |= {"closed": c["n"], "closed_within_sla": c["in_sla"], "closed_within_sla_rate": round(c["in_sla"] / c["n"], 3) if c["n"] else None,
            "avg_resolution_hours": round(c["avg_h"], 1) if c["avg_h"] is not None else None}
    start = (now - timedelta(days=days - 1)).replace(hour=0, minute=0, second=0, microsecond=0)
    trend_rows = {r["_id"]: r for r in db[C.TRANSACTIONS].aggregate([
        {"$match": {"created_at": {"$gte": start}}},
        {"$group": {"_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$created_at"}}, "n": {"$sum": 1},
                    "avg": {"$avg": "$risk.score"}, "flagged": {"$sum": {"$cond": ["$is_flagged", 1, 0]}},
                    "high": {"$sum": {"$cond": [{"$in": ["$risk.level", ["HIGH", "CRITICAL"]]}, 1, 0]}}}}])}
    trend = []
    for i in range(days):
        d = (start + timedelta(days=i)).strftime("%Y-%m-%d")
        r = trend_rows.get(d, {})
        trend.append({"date": d, "transactions": r.get("n", 0), "avg_risk": round(r.get("avg") or 0, 1), "flagged": r.get("flagged", 0),
                      "high_risk": r.get("high", 0)})
    total_monitored = db[C.TRANSACTIONS].count_documents({})
    suspicious = db[C.TRANSACTIONS].count_documents({"is_flagged": True})
    high_risk_customers = db[C.CUSTOMERS].count_documents({"risk_level": {"$in": ["HIGH", "CRITICAL"]}})
    from app.services.case_service import case_stats
    return serialize({
        "window_days": days,
        "totals": {"transactions_monitored": total_monitored, "suspicious_transactions": suspicious,
                   "active_alerts": alerts.count_documents({"status": {"$in": OPEN_STATES}}),
                   "high_risk_customers": high_risk_customers,
                   "held_transactions": db[C.TRANSACTIONS].count_documents({"status": "ON_HOLD"}),
                   "confirmed_suspicious": alerts.count_documents({"status": "CONFIRMED_SUSPICIOUS"}),
                   "cleared": alerts.count_documents({"status": "CLEARED"})},
        "rule_performance": [{"code": r["_id"]["code"], "name": r["_id"]["name"], "alerts": r["alerts"], "confirmed": r["confirmed"],
                              "cleared": r["cleared"], "open": r["open"], "avg_score": round(r["avg_score"], 1) if r["avg_score"] is not None else None,
                              "precision": round(r["confirmed"] / (r["confirmed"] + r["cleared"]), 3) if (r["confirmed"] + r["cleared"]) else None,
                              "enabled": rules_cfg.get(r["_id"]["code"], {}).get("enabled")} for r in rule_perf],
        "sla": sla, "risk_trend": trend, "cases": case_stats(db),
    })


# ---------------------------------------------------------------- monitoring feed
def monitoring_feed(db: Database, *, since: datetime | None, level: str | None, txn_type: str | None, flagged_only: bool,
                    q: str | None, limit: int) -> dict:
    now = utcnow()
    flt: dict = {}
    if since:
        flt["created_at"] = {"$gt": since}
    if level:
        flt["risk.level"] = {"$in": level.split(",")}
    if txn_type:
        flt["type"] = {"$in": txn_type.split(",")}
    if flagged_only:
        flt["is_flagged"] = True
    if q:
        flt["$or"] = [{"reference": safe_regex(q)}, {"account_number": safe_regex(q)}, {"counterparty_account_number": safe_regex(q)},
                      {"description": safe_regex(q)}]
    items = list(db[C.TRANSACTIONS].find(flt, {"risk.ml.features": 0, "risk.inputs": 0, "ip": 0, "idempotency_key": 0})
                 .sort("created_at", DESCENDING).limit(limit))
    cust_ids = list({t["customer_id"] for t in items})
    names = {c["_id"]: c["full_name"] for c in db[C.CUSTOMERS].find({"_id": {"$in": cust_ids}}, {"full_name": 1})}
    for t in items:
        t["customer_name"] = names.get(t["customer_id"])
    last = db[C.TRANSACTIONS].find_one({}, {"created_at": 1}, sort=[("created_at", DESCENDING)])

    def window(hours):
        rows = list(db[C.TRANSACTIONS].aggregate([
            {"$match": {"created_at": {"$gte": now - timedelta(hours=hours)}}},
            {"$group": {"_id": "$risk.level", "n": {"$sum": 1}, "flagged": {"$sum": {"$cond": ["$is_flagged", 1, 0]}},
                        "held": {"$sum": {"$cond": [{"$eq": ["$status", "ON_HOLD"]}, 1, 0]}}}}]))
        return {"total": sum(r["n"] for r in rows), "flagged": sum(r["flagged"] for r in rows), "held": sum(r["held"] for r in rows),
                "by_level": {r["_id"]: r["n"] for r in rows}}
    recent_alerts = list(db[C.AML_ALERTS].find({}, {"alert_number": 1, "severity": 1, "status": 1, "risk_score": 1, "customer_name": 1,
                                                    "created_at": 1, "amount": 1, "transaction_type": 1})
                         .sort("created_at", DESCENDING).limit(8))
    return serialize({"server_time": now, "latest_transaction_at": last["created_at"] if last else None, "items": items,
                      "last_hour": window(1), "last_24h": window(24), "last_7d": window(24 * 7), "recent_alerts": recent_alerts})


# ---------------------------------------------------------------- admin overview
def admin_overview(db: Database) -> dict:
    now = utcnow()
    users_by_role = {r["_id"]: r["n"] for r in db[C.USERS].aggregate([{"$group": {"_id": "$role", "n": {"$sum": 1}}}])}
    inactive = db[C.USERS].count_documents({"is_active": False})
    locked = db[C.USERS].count_documents({"locked_until": {"$gt": now}})
    failed_24h = db[C.LOGIN_EVENTS].count_documents({"success": False, "created_at": {"$gte": now - timedelta(hours=24)}})
    logins_24h = db[C.LOGIN_EVENTS].count_documents({"success": True, "created_at": {"$gte": now - timedelta(hours=24)}})
    security_actions = list(db[C.AUDIT_LOGS].find(
        {"action": {"$regex": "^(USER_|PASSWORD|ACCOUNT_LOCKED|ACCOUNT_FROZEN|ACCOUNT_UNFROZEN|SETTINGS|RULE_|LOCATION_|ML_|ACCESS_DENIED|SESSION|AUDIT_CHAIN)"}},
        {"action": 1, "actor_email": 1, "created_at": 1, "entity_type": 1, "details": 1}).sort("created_at", DESCENDING).limit(12))
    day = now - timedelta(hours=24)
    controls = {
        "active_sessions": db[C.USER_SESSIONS].count_documents({"revoked": False, "expires_at": {"$gt": now}, "last_seen_at": {"$gte": now - timedelta(minutes=get_settings().session_idle_minutes)}}),
        "idle_timeouts_24h": db[C.USER_SESSIONS].count_documents({"revoked_reason": "IDLE_TIMEOUT", "revoked_at": {"$gte": day}}),
        "access_denied_24h": db[C.AUDIT_LOGS].count_documents({"action": "ACCESS_DENIED", "created_at": {"$gte": day}}),
        "record_views_24h": db[C.AUDIT_LOGS].count_documents({"action": "CUSTOMER_RECORD_VIEWED", "created_at": {"$gte": day}}),
        "evidence_downloads_24h": db[C.AUDIT_LOGS].count_documents({"action": "CASE_EVIDENCE_DOWNLOADED", "created_at": {"$gte": day}}),
        "session_idle_minutes": get_settings().session_idle_minutes,
        "audit_chain_head": (db[C.AUDIT_CHAIN_STATE].find_one({"_id": "audit_logs"}) or {}).get("seq", 0),
        "reports_pending_approval": db[C.AI_REPORTS].count_documents({"review_status": "PENDING_REVIEW"}),
    }
    etl = list(db[C.ETL_RUNS].find({}, {"errors": 0}).sort("started_at", DESCENDING).limit(5))
    etl_stats = {r["_id"]: r["n"] for r in db[C.ETL_RUNS].aggregate([{"$group": {"_id": "$status", "n": {"$sum": 1}}}])}
    rules = {"enabled": db[C.AML_RULES].count_documents({"enabled": True}), "total": db[C.AML_RULES].count_documents({})}
    collections = {name: db[name].estimated_document_count() for name in (
        C.USERS, C.CUSTOMERS, C.ACCOUNTS, C.TRANSACTIONS, C.AML_ALERTS, C.AML_CASES, C.AUDIT_LOGS, C.AI_REPORTS, C.ETL_RUNS, C.ML_PREDICTIONS)}
    return serialize({
        "users_by_role": users_by_role, "inactive_users": inactive, "locked_users": locked,
        "logins_24h": logins_24h, "failed_logins_24h": failed_24h, "security_events": security_actions,
        "etl_runs": etl, "etl_status": etl_stats, "rules": rules, "collections": collections,
        "ml": ml_service.status(), "ai": ollama_client.status(quick=True),
        "permissions": {k: [r.value for r in v] for k, v in PERMISSIONS.items()},
        "security_controls": controls,
    })
