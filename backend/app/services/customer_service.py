"""Staff-facing customer search, 360-degree view and risk profile."""
from __future__ import annotations

from datetime import timedelta

import pandas as pd
from pymongo import DESCENDING
from pymongo.database import Database

from app.core.exceptions import BusinessRuleError, NotFoundError
from app.database import collections as C
from app.ml_models.customer_features import CLUSTER_FEATURES, REG_FEATURES, add_lags, cluster_features, monthly_aggregates
from app.ml_models.features import RISK_LEVEL_NUM
from app.services import audit_service, ml_service, notification_service
from app.core.exceptions import ServiceUnavailableError
from app.utils.helpers import oid, paginate, safe_regex, serialize, utcnow


def search(db: Database, q: str | None, risk_level: str | None, kyc_status: str | None, page: int, page_size: int) -> dict:
    flt: dict = {}
    if q:
        accs = [a["customer_id"] for a in db[C.ACCOUNTS].find({"account_number": safe_regex(q)}, {"customer_id": 1}).limit(50)]
        flt["$or"] = [{"full_name": safe_regex(q)}, {"email": safe_regex(q)}, {"phone": safe_regex(q)},
                      {"customer_number": safe_regex(q)}, {"_id": {"$in": accs}}]
    if risk_level:
        flt["risk_level"] = {"$in": risk_level.split(",")}
    if kyc_status:
        flt["kyc_status"] = kyc_status
    total = db[C.CUSTOMERS].count_documents(flt)
    items = list(db[C.CUSTOMERS].find(flt).sort("full_name", 1).skip((page - 1) * page_size).limit(page_size))
    ids = [c["_id"] for c in items]
    open_alerts = {r["_id"]: r["n"] for r in db[C.AML_ALERTS].aggregate([
        {"$match": {"customer_id": {"$in": ids}, "status": {"$in": ["OPEN", "UNDER_REVIEW", "ESCALATED"]}}},
        {"$group": {"_id": "$customer_id", "n": {"$sum": 1}}}])}
    for c in items:
        c["open_alerts"] = open_alerts.get(c["_id"], 0)
    return {"items": serialize(items), **paginate(page, page_size, total)}


def get(db: Database, customer_id: str) -> dict:
    c = db[C.CUSTOMERS].find_one({"_id": oid(customer_id, "Customer")})
    if not c:
        raise NotFoundError("Customer not found.")
    return c


def detail(db: Database, customer_id: str) -> dict:
    c = get(db, customer_id)
    accounts = list(db[C.ACCOUNTS].find({"customer_id": c["_id"]}))
    acc_ids = [a["_id"] for a in accounts]
    txns = list(db[C.TRANSACTIONS].find({"$or": [{"customer_id": c["_id"]}, {"counterparty_account_id": {"$in": acc_ids}}]},
                                        {"risk.ml.features": 0}).sort("created_at", DESCENDING).limit(20))
    alerts = list(db[C.AML_ALERTS].find({"customer_id": c["_id"]}, {"comments": 0, "history": 0}).sort("created_at", DESCENDING).limit(20))
    user = db[C.USERS].find_one({"_id": c.get("user_id")}, {"email": 1, "is_active": 1, "last_login_at": 1}) if c.get("user_id") else None
    return serialize({"customer": c, "accounts": accounts, "recent_transactions": txns, "alerts": alerts, "login": user})


def _customer_tx_frame(db: Database, c: dict, since=None) -> pd.DataFrame:
    acc_ids = [a["_id"] for a in db[C.ACCOUNTS].find({"customer_id": c["_id"]}, {"_id": 1})]
    flt = {"status": "COMPLETED", "$or": [{"customer_id": c["_id"]}, {"counterparty_account_id": {"$in": acc_ids}}]}
    if since:
        flt["created_at"] = {"$gte": since}
    rows = []
    for t in db[C.TRANSACTIONS].find(flt, {"amount": 1, "type": 1, "created_at": 1, "location_country": 1, "channel": 1,
                                            "customer_id": 1, "counterparty_account_id": 1}):
        incoming = t["type"] == "DEPOSIT" or (t.get("counterparty_account_id") in acc_ids and t["customer_id"] != c["_id"])
        rows.append({"customer_ref": str(c["_id"]), "timestamp": pd.Timestamp(t["created_at"]), "amount": t["amount"], "type": t["type"],
                     "direction": "CREDIT" if incoming else "DEBIT", "country": t.get("location_country", "IN"), "channel": t.get("channel")})
    return pd.DataFrame(rows)


def risk_profile(db: Database, customer_id: str) -> dict:
    c = get(db, customer_id)
    now = utcnow()
    tx = _customer_tx_frame(db, c, since=now - timedelta(days=400))
    profile = pd.DataFrame([{"customer_ref": str(c["_id"]), "annual_income": c.get("annual_income", 0),
                             "risk_num": RISK_LEVEL_NUM.get(c.get("risk_level", "LOW"), 0)}])

    monthly = []
    regression = {"available": False}
    segment = {"available": False}
    if not tx.empty:
        m = monthly_aggregates(tx)
        lagged = add_lags(m, profile).sort_values("month")
        monthly = [{"month": r.month, "inflow": round(r.inflow, 2), "outflow": round(r.outflow, 2), "txn_count": int(r.txn_count)}
                   for r in lagged.itertuples()][-12:]
        # Predict the current month from the three previous months.
        cur_month = pd.Timestamp(now).tz_localize(None).to_period("M")
        hist = lagged.set_index("month")
        def val(period, col):
            key = str(period)
            return float(hist.loc[key, col]) if key in hist.index else 0.0
        feats = {
            "lag1_outflow": val(cur_month - 1, "outflow"), "lag2_outflow": val(cur_month - 2, "outflow"),
            "lag3_outflow": val(cur_month - 3, "outflow"), "lag1_inflow": val(cur_month - 1, "inflow"),
            "lag1_txn_count": val(cur_month - 1, "txn_count"), "annual_income": float(c.get("annual_income", 0)),
            "risk_num": RISK_LEVEL_NUM.get(c.get("risk_level", "LOW"), 0)}
        try:
            pred = ml_service.predict_monthly_outflow({k: feats[k] for k in REG_FEATURES})
            actual = val(cur_month, "outflow")
            day_frac = max(now.day / 30.0, 0.1)
            regression = {"available": True, **pred, "month": str(cur_month), "features": feats, "actual_month_to_date": round(actual, 2),
                          "projected_vs_expected_ratio": round((actual / day_frac) / pred["predicted_monthly_outflow"], 2)
                          if pred["predicted_monthly_outflow"] > 0 else None}
        except ServiceUnavailableError as exc:
            regression = {"available": False, "reason": exc.message}
        cf = cluster_features(tx, profile)
        if not cf.empty:
            row = cf.iloc[0][CLUSTER_FEATURES].to_dict()
            try:
                segment = {"available": True, **ml_service.assign_segment(row), "features": {k: round(float(v), 4) for k, v in row.items()}}
            except ServiceUnavailableError as exc:
                segment = {"available": False, "reason": exc.message}

    alert_stats = list(db[C.AML_ALERTS].aggregate([
        {"$match": {"customer_id": c["_id"]}},
        {"$group": {"_id": "$status", "n": {"$sum": 1}}}]))
    rule_hits = list(db[C.AML_ALERTS].aggregate([
        {"$match": {"customer_id": c["_id"]}}, {"$unwind": "$triggered_rules"},
        {"$group": {"_id": "$triggered_rules.name", "n": {"$sum": 1}}}, {"$sort": {"n": -1}}]))
    risk_dist = list(db[C.TRANSACTIONS].aggregate([
        {"$match": {"customer_id": c["_id"]}}, {"$group": {"_id": "$risk.level", "n": {"$sum": 1}, "avg": {"$avg": "$risk.score"}}}]))
    score_trend = [serialize({"at": t["created_at"], "score": t["risk"]["score"], "reference": t["reference"]})
                   for t in db[C.TRANSACTIONS].find({"customer_id": c["_id"]}, {"created_at": 1, "risk.score": 1, "reference": 1})
                   .sort("created_at", DESCENDING).limit(40)][::-1]
    countries = sorted(tx["country"].unique().tolist()) if not tx.empty else []
    loc = {l["country"]: l for l in db[C.LOCATION_RISK].find({"country": {"$in": countries}})}
    geo = []
    if not tx.empty:
        for country, g in tx.groupby("country"):
            l = loc.get(country, {})
            geo.append({"country": country, "country_name": l.get("country_name", country), "category": l.get("category", "UNRATED"),
                        "location_risk_score": l.get("risk_score"), "transactions": int(len(g)), "volume": round(float(g["amount"].sum()), 2)})
        geo.sort(key=lambda r: -(r["location_risk_score"] or 0))
    beneficiaries = list(db[C.BENEFICIARIES].find({"customer_id": c["_id"]}, {"account_number": 1, "nickname": 1, "created_at": 1}))
    ml_scores = list(db[C.TRANSACTIONS].aggregate([
        {"$match": {"customer_id": c["_id"], "risk.ml.available": True}},
        {"$group": {"_id": None, "avg": {"$avg": "$risk.ml.probability_suspicious"}, "max": {"$max": "$risk.ml.probability_suspicious"},
                    "n": {"$sum": 1}, "high": {"$sum": {"$cond": [{"$gte": ["$risk.ml.probability_suspicious", 0.5]}, 1, 0]}}}}]))
    ml_summary = ({"transactions_scored": ml_scores[0]["n"], "avg_probability": round(ml_scores[0]["avg"], 4),
                   "max_probability": round(ml_scores[0]["max"], 4), "predicted_suspicious": ml_scores[0]["high"]} if ml_scores else None)
    cases = list(db[C.AML_CASES].find({"customer_id": c["_id"]}, {"case_number": 1, "status": 1, "priority": 1, "title": 1, "created_at": 1,
                                                                  "resolution.outcome": 1}).sort("created_at", DESCENDING))
    return serialize({
        "customer": {k: c.get(k) for k in ("_id", "full_name", "customer_number", "risk_level", "risk_level_reason", "kyc_status",
                                           "occupation", "annual_income", "pep", "country", "created_at")},
        "monthly_flows": monthly,
        "expected_outflow": regression,
        "segment": segment,
        "alerts_by_status": {a["_id"]: a["n"] for a in alert_stats},
        "rule_hits": [{"rule": r["_id"], "count": r["n"]} for r in rule_hits],
        "transaction_risk_distribution": [{"level": r["_id"], "count": r["n"], "avg_score": round(r["avg"] or 0, 1)} for r in risk_dist],
        "risk_score_trend": score_trend,
        "countries_transacted": countries,
        "geographic_risk": geo,
        "beneficiaries": beneficiaries,
        "ml_summary": ml_summary,
        "cases": cases,
    })


def update_risk_level(db: Database, customer_id: str, level: str, reason: str, actor: dict) -> dict:
    c = get(db, customer_id)
    if c["risk_level"] == level:
        raise BusinessRuleError("Customer already has this risk level.")
    db[C.CUSTOMERS].update_one({"_id": c["_id"]}, {"$set": {"risk_level": level, "risk_level_reason": reason, "updated_at": utcnow()}})
    audit_service.record(db, action="CUSTOMER_RISK_UPDATED", actor=actor, entity_type="customer", entity_id=c["_id"],
                         details={"from": c["risk_level"], "to": level, "reason": reason})
    return serialize(get(db, customer_id))


def set_account_status(db: Database, account_id: str, status: str, reason: str, actor: dict) -> dict:
    acc = db[C.ACCOUNTS].find_one({"_id": oid(account_id, "Account")})
    if not acc:
        raise NotFoundError("Account not found.")
    if acc["status"] == status:
        raise BusinessRuleError(f"Account is already {status.lower()}.")
    if acc["status"] == "CLOSED":
        raise BusinessRuleError("Closed accounts cannot be changed.")
    db[C.ACCOUNTS].update_one({"_id": acc["_id"]}, {"$set": {"status": status, "status_reason": reason, "status_changed_by": actor["email"],
                                                            "status_changed_at": utcnow(), "updated_at": utcnow()}})
    audit_service.record(db, action="ACCOUNT_FROZEN" if status == "FROZEN" else "ACCOUNT_UNFROZEN", actor=actor, entity_type="account",
                         entity_id=acc["_id"], details={"account_number": acc["account_number"], "reason": reason})
    cust = db[C.CUSTOMERS].find_one({"_id": acc["customer_id"]})
    if cust and cust.get("user_id"):
        notification_service.notify(db, cust["user_id"], title="Account status changed",
                                    body=(f"Your account ending {acc['account_number'][-4:]} has been temporarily restricted. Please contact the bank."
                                          if status == "FROZEN" else f"Your account ending {acc['account_number'][-4:]} is active again."),
                                    category="ACCOUNT")
    return serialize(db[C.ACCOUNTS].find_one({"_id": acc["_id"]}))
