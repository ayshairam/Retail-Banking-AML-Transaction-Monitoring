"""Dashboard and analytics aggregations. Every figure is computed live from MongoDB."""
from __future__ import annotations

from datetime import timedelta

from bson import ObjectId
from pymongo.database import Database

from app.database import collections as C
from app.utils.helpers import serialize, utcnow

OPEN_STATES = ["OPEN", "UNDER_REVIEW", "ESCALATED"]


def _day_series(db: Database, coll: str, match: dict, days: int, value: str | None = None) -> list[dict]:
    since = (utcnow() - timedelta(days=days - 1)).replace(hour=0, minute=0, second=0, microsecond=0)
    group = {"_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$created_at"}}, "count": {"$sum": 1}}
    if value:
        group["value"] = {"$sum": f"${value}"}
    rows = {r["_id"]: r for r in db[coll].aggregate([{"$match": {**match, "created_at": {"$gte": since}}}, {"$group": group}])}
    out = []
    for i in range(days):
        d = (since + timedelta(days=i)).strftime("%Y-%m-%d")
        r = rows.get(d, {})
        item = {"date": d, "count": r.get("count", 0)}
        if value:
            item["value"] = round(r.get("value", 0.0), 2)
        out.append(item)
    return out


def compliance_overview(db: Database, days: int = 30) -> dict:
    now = utcnow()
    since = now - timedelta(days=days)
    alerts = db[C.AML_ALERTS]
    by_status = {r["_id"]: r["n"] for r in alerts.aggregate([{"$group": {"_id": "$status", "n": {"$sum": 1}}}])}
    open_by_sev = {r["_id"]: r["n"] for r in alerts.aggregate([
        {"$match": {"status": {"$in": OPEN_STATES}}}, {"$group": {"_id": "$severity", "n": {"$sum": 1}}}])}
    by_rule = list(alerts.aggregate([
        {"$match": {"created_at": {"$gte": since}}}, {"$unwind": "$triggered_rules"},
        {"$group": {"_id": "$triggered_rules.name", "n": {"$sum": 1}}}, {"$sort": {"n": -1}}]))
    by_reason = list(alerts.aggregate([
        {"$match": {"created_at": {"$gte": since}}}, {"$unwind": "$alert_reasons"},
        {"$group": {"_id": "$alert_reasons", "n": {"$sum": 1}}}]))
    closed = list(alerts.aggregate([
        {"$match": {"closed_at": {"$exists": True}}},
        {"$project": {"h": {"$divide": [{"$subtract": ["$closed_at", "$created_at"]}, 3_600_000]}, "status": 1}},
        {"$group": {"_id": None, "avg_h": {"$avg": "$h"}, "n": {"$sum": 1},
                    "confirmed": {"$sum": {"$cond": [{"$eq": ["$status", "CONFIRMED_SUSPICIOUS"]}, 1, 0]}}}}]))
    overdue = alerts.count_documents({"status": {"$in": OPEN_STATES}, "sla_due_at": {"$lt": now}})
    txn_window = list(db[C.TRANSACTIONS].aggregate([
        {"$match": {"created_at": {"$gte": since}}},
        {"$group": {"_id": None, "n": {"$sum": 1}, "vol": {"$sum": "$amount"}, "flagged": {"$sum": {"$cond": ["$is_flagged", 1, 0]}},
                    "avg_risk": {"$avg": "$risk.score"}}}]))
    tw = txn_window[0] if txn_window else {"n": 0, "vol": 0, "flagged": 0, "avg_risk": 0}
    risk_levels = {r["_id"]: r["n"] for r in db[C.TRANSACTIONS].aggregate([
        {"$match": {"created_at": {"$gte": since}}}, {"$group": {"_id": "$risk.level", "n": {"$sum": 1}}}])}
    cust_risk = {r["_id"]: r["n"] for r in db[C.CUSTOMERS].aggregate([{"$group": {"_id": "$risk_level", "n": {"$sum": 1}}}])}
    top_customers = list(alerts.aggregate([
        {"$match": {"status": {"$in": OPEN_STATES}}},
        {"$group": {"_id": "$customer_id", "name": {"$first": "$customer_name"}, "number": {"$first": "$customer_number"},
                    "alerts": {"$sum": 1}, "max_score": {"$max": "$risk_score"}, "exposure": {"$sum": "$amount"}}},
        {"$sort": {"max_score": -1, "alerts": -1}}, {"$limit": 8}]))
    recent = list(alerts.find({"status": {"$in": OPEN_STATES}}, {"comments": 0, "history": 0, "ml.features": 0})
                  .sort([("risk_score", -1), ("created_at", -1)]).limit(8))
    c = closed[0] if closed else {"avg_h": None, "n": 0, "confirmed": 0}
    return serialize({
        "window_days": days,
        "kpis": {
            "customers": db[C.CUSTOMERS].count_documents({}),
            "accounts": db[C.ACCOUNTS].count_documents({}),
            "frozen_accounts": db[C.ACCOUNTS].count_documents({"status": "FROZEN"}),
            "transactions": tw["n"], "volume": round(tw["vol"], 2), "flagged_transactions": tw["flagged"],
            "flag_rate": round(tw["flagged"] / tw["n"], 4) if tw["n"] else 0, "avg_risk_score": round(tw["avg_risk"] or 0, 1),
            "open_alerts": sum(by_status.get(s, 0) for s in OPEN_STATES), "overdue_alerts": overdue,
            "held_transactions": db[C.TRANSACTIONS].count_documents({"status": "ON_HOLD"}),
            "avg_resolution_hours": round(c["avg_h"], 1) if c["avg_h"] is not None else None,
            "confirmation_rate": round(c["confirmed"] / c["n"], 3) if c["n"] else None,
        },
        "alerts_by_status": by_status,
        "open_alerts_by_severity": open_by_sev,
        "alerts_by_rule": [{"rule": r["_id"], "count": r["n"]} for r in by_rule],
        "alerts_by_source": [{"source": r["_id"], "count": r["n"]} for r in by_reason],
        "alerts_trend": _day_series(db, C.AML_ALERTS, {}, days),
        "transactions_trend": _day_series(db, C.TRANSACTIONS, {}, days, value="amount"),
        "transaction_risk_levels": risk_levels,
        "customer_risk_levels": cust_risk,
        "top_risk_customers": [{"customer_id": r["_id"], "name": r["name"], "customer_number": r["number"], "open_alerts": r["alerts"],
                                "max_score": r["max_score"], "exposure": round(r["exposure"], 2)} for r in top_customers],
        "priority_alerts": recent,
    })


def risk_analytics(db: Database, days: int = 90) -> dict:
    since = utcnow() - timedelta(days=days)
    tx = db[C.TRANSACTIONS]
    score_hist = list(tx.aggregate([
        {"$match": {"created_at": {"$gte": since}}},
        {"$bucket": {"groupBy": "$risk.score", "boundaries": [0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 101], "default": "other",
                     "output": {"n": {"$sum": 1}}}}]))
    by_type = list(tx.aggregate([
        {"$match": {"created_at": {"$gte": since}}},
        {"$group": {"_id": "$type", "n": {"$sum": 1}, "vol": {"$sum": "$amount"}, "avg_risk": {"$avg": "$risk.score"},
                    "flagged": {"$sum": {"$cond": ["$is_flagged", 1, 0]}}}}, {"$sort": {"_id": 1}}]))
    by_channel = list(tx.aggregate([
        {"$match": {"created_at": {"$gte": since}}},
        {"$group": {"_id": "$channel", "n": {"$sum": 1}, "avg_risk": {"$avg": "$risk.score"}}}]))
    by_country = list(tx.aggregate([
        {"$match": {"created_at": {"$gte": since}}},
        {"$group": {"_id": "$location_country", "n": {"$sum": 1}, "vol": {"$sum": "$amount"}, "avg_risk": {"$avg": "$risk.score"}}},
        {"$sort": {"avg_risk": -1}}, {"$limit": 12}]))
    component_avg = list(tx.aggregate([
        {"$match": {"created_at": {"$gte": since}, "is_flagged": True}},
        {"$group": {"_id": None, **{k: {"$avg": f"$risk.breakdown.{k}"} for k in
                                     ("amount", "velocity", "geography", "customer", "behaviour", "rules", "ml")}}}]))
    hourly = list(tx.aggregate([
        {"$match": {"created_at": {"$gte": since}}},
        {"$group": {"_id": {"$hour": "$created_at"}, "n": {"$sum": 1}, "flagged": {"$sum": {"$cond": ["$is_flagged", 1, 0]}}}},
        {"$sort": {"_id": 1}}]))
    ml_vs_rules = list(tx.aggregate([
        {"$match": {"created_at": {"$gte": since}, "risk.ml.available": True}},
        {"$project": {"ml_high": {"$gte": ["$risk.ml.probability_suspicious", 0.5]},
                      "rule_hit": {"$gt": [{"$size": {"$ifNull": ["$risk.triggered_rules", []]}}, 0]}}},
        {"$group": {"_id": {"ml": "$ml_high", "rules": "$rule_hit"}, "n": {"$sum": 1}}}]))
    comp = component_avg[0] if component_avg else {}
    return serialize({
        "window_days": days,
        "score_histogram": [{"bucket": f"{b['_id']}-{b['_id'] + 9}" if isinstance(b["_id"], int) else str(b["_id"]), "count": b["n"]} for b in score_hist],
        "by_type": [{"type": r["_id"], "count": r["n"], "volume": round(r["vol"], 2), "avg_risk": round(r["avg_risk"] or 0, 1), "flagged": r["flagged"]} for r in by_type],
        "by_channel": [{"channel": r["_id"], "count": r["n"], "avg_risk": round(r["avg_risk"] or 0, 1)} for r in by_channel],
        "by_country": [{"country": r["_id"], "count": r["n"], "volume": round(r["vol"], 2), "avg_risk": round(r["avg_risk"] or 0, 1)} for r in by_country],
        "flagged_component_avg": {k: round(v or 0, 2) for k, v in comp.items() if k != "_id"},
        "hourly": [{"hour": r["_id"], "count": r["n"], "flagged": r["flagged"]} for r in hourly],
        "ml_vs_rules": [{"ml_suspicious": r["_id"].get("ml"), "rule_triggered": r["_id"].get("rules"), "count": r["n"]} for r in ml_vs_rules],
    })


def customer_dashboard(db: Database, customer: dict) -> dict:
    accounts = list(db[C.ACCOUNTS].find({"customer_id": customer["_id"]}))
    acc_ids = [a["_id"] for a in accounts]
    since = (utcnow() - timedelta(days=180)).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    base = {"status": "COMPLETED", "created_at": {"$gte": since}}
    pipeline = [
        {"$match": {**base, "$or": [{"account_id": {"$in": acc_ids}}, {"counterparty_account_id": {"$in": acc_ids}}]}},
        {"$project": {"amount": 1, "type": 1, "m": {"$dateToString": {"format": "%Y-%m", "date": "$created_at"}},
                      "credit": {"$or": [{"$eq": ["$type", "DEPOSIT"]}, {"$in": ["$counterparty_account_id", acc_ids]}]},
                      "cat": {"$ifNull": ["$payee.category", "$type"]}}},
    ]
    monthly = list(db[C.TRANSACTIONS].aggregate(pipeline + [
        {"$group": {"_id": "$m", "in": {"$sum": {"$cond": ["$credit", "$amount", 0]}}, "out": {"$sum": {"$cond": ["$credit", 0, "$amount"]}}}},
        {"$sort": {"_id": 1}}]))
    spend = list(db[C.TRANSACTIONS].aggregate(pipeline + [
        {"$match": {"credit": False}}, {"$group": {"_id": "$cat", "v": {"$sum": "$amount"}}}, {"$sort": {"v": -1}}]))
    recent = list(db[C.TRANSACTIONS].find({"$or": [{"account_id": {"$in": acc_ids}}, {"counterparty_account_id": {"$in": acc_ids}}]})
                  .sort("created_at", -1).limit(6))
    from app.services.transaction_service import for_customer
    unread = db[C.NOTIFICATIONS].count_documents({"user_id": customer["user_id"], "read": False})
    return serialize({
        "total_balance": round(sum(a["balance"] for a in accounts), 2),
        "available_balance": round(sum(a["balance"] - a.get("held_amount", 0) for a in accounts), 2),
        "accounts": accounts,
        "monthly": [{"month": m["_id"], "inflow": round(m["in"], 2), "outflow": round(m["out"], 2)} for m in monthly],
        "spending_by_category": [{"category": s["_id"], "amount": round(s["v"], 2)} for s in spend],
        "recent_transactions": [for_customer(t, customer["_id"]) for t in recent],
        "unread_notifications": unread,
    })
