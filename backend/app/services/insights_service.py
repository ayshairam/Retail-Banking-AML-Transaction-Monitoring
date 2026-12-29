"""Smart financial insights for customers (CBA customer portal).

Every figure is derived from the customer's own COMPLETED transactions in MongoDB. The
predicted monthly expense comes from the trained LinearRegression outflow model; if the model
is not available the response says so instead of inventing a number.
"""
from __future__ import annotations

import statistics
from datetime import datetime
from collections import defaultdict
from datetime import timedelta

from pymongo.database import Database

from app.core.exceptions import BusinessRuleError, NotFoundError, ServiceUnavailableError
from app.database import collections as C
from app.utils.helpers import oid, serialize, utcnow

CATEGORY_LABELS = {
    "UTILITIES": "Utilities", "TELECOM": "Phone & internet", "INSURANCE": "Insurance", "CREDIT_CARD": "Credit card",
    "EDUCATION": "Education", "MERCHANT": "Shopping & dining", "GOVERNMENT": "Government", "OTHER": "Other bills",
    "WITHDRAWAL": "Cash withdrawals", "TRANSFER": "Transfers out", "PAYMENT": "Payments",
}


def _category(t: dict) -> str:
    return (t.get("payee") or {}).get("category") or t["type"]


def _month(dt) -> str:
    return dt.strftime("%Y-%m")


def _prev_month(m: str) -> str:
    y, mo = map(int, m.split("-"))
    return f"{y - 1}-12" if mo == 1 else f"{y}-{mo - 1:02d}"


def customer_insights(db: Database, customer: dict) -> dict:
    now = utcnow()
    accounts = list(db[C.ACCOUNTS].find({"customer_id": customer["_id"]}, {"_id": 1, "account_type": 1, "balance": 1}))
    acc_ids = [a["_id"] for a in accounts]
    since = (now - timedelta(days=185)).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    txns = list(db[C.TRANSACTIONS].find(
        {"status": "COMPLETED", "created_at": {"$gte": since},
         "$or": [{"account_id": {"$in": acc_ids}}, {"counterparty_account_id": {"$in": acc_ids}}]},
        {"amount": 1, "type": 1, "payee": 1, "created_at": 1, "description": 1, "reference": 1, "account_id": 1,
         "counterparty_account_id": 1}))

    debits, credits = [], []
    for t in txns:
        incoming = t["type"] == "DEPOSIT" or (t.get("counterparty_account_id") in acc_ids and t["account_id"] not in acc_ids)
        internal = t["type"] == "TRANSFER" and t["account_id"] in acc_ids and t.get("counterparty_account_id") in acc_ids
        if internal:
            continue  # moving money between own accounts is neither income nor spending
        (credits if incoming else debits).append(t)

    cur_month = _month(now)
    last_month = _prev_month(cur_month)
    months: dict[str, dict] = defaultdict(lambda: {"inflow": 0.0, "outflow": 0.0, "count": 0})
    by_cat_month: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for t in credits:
        months[_month(t["created_at"])]["inflow"] += t["amount"]
        months[_month(t["created_at"])]["count"] += 1
    for t in debits:
        m = _month(t["created_at"])
        months[m]["outflow"] += t["amount"]
        months[m]["count"] += 1
        by_cat_month[_category(t)][m] += t["amount"]

    monthly = [{"month": m, "inflow": round(v["inflow"], 2), "outflow": round(v["outflow"], 2), "net": round(v["inflow"] - v["outflow"], 2),
                "transactions": v["count"]} for m, v in sorted(months.items())]
    full_months = [r for r in monthly if r["month"] != cur_month]

    # ---- month-over-month comparison (current month is month-to-date) ----
    cur = months.get(cur_month, {"inflow": 0.0, "outflow": 0.0})
    prev = months.get(last_month, {"inflow": 0.0, "outflow": 0.0})
    comparison = {
        "current_month": cur_month, "previous_month": last_month, "current_is_partial": True, "day_of_month": now.day,
        "current_outflow": round(cur["outflow"], 2), "previous_outflow": round(prev["outflow"], 2),
        "current_inflow": round(cur["inflow"], 2), "previous_inflow": round(prev["inflow"], 2),
        "change_pct": round((cur["outflow"] - prev["outflow"]) / prev["outflow"], 4) if prev["outflow"] else None,
    }

    # ---- categories over the last 90 days ----
    since90 = now - timedelta(days=90)
    cat90: dict[str, float] = defaultdict(float)
    for t in debits:
        if t["created_at"].replace(tzinfo=now.tzinfo) >= since90:
            cat90[_category(t)] += t["amount"]
    total90 = sum(cat90.values()) or 1
    categories = [{"category": k, "label": CATEGORY_LABELS.get(k, k.title()), "amount": round(v, 2), "share": round(v / total90, 4)}
                  for k, v in sorted(cat90.items(), key=lambda kv: -kv[1])]

    # ---- unusual expenses: robust z-score on the customer's own debit amounts ----
    unusual = []
    amounts = [t["amount"] for t in debits]
    if len(amounts) >= 8:
        med = statistics.median(amounts)
        mad = statistics.median([abs(a - med) for a in amounts]) or 1.0
        cat_avg = {k: statistics.mean([t["amount"] for t in debits if _category(t) == k]) for k in {_category(t) for t in debits}}
        for t in debits:
            z = 0.6745 * (t["amount"] - med) / mad
            ratio = t["amount"] / cat_avg[_category(t)] if cat_avg[_category(t)] else 1
            if z > 3.5 and ratio > 2:
                unusual.append({"id": str(t["_id"]), "reference": t["reference"], "date": t["created_at"], "amount": round(t["amount"], 2),
                                "description": t.get("description"), "category": CATEGORY_LABELS.get(_category(t), _category(t)),
                                "times_typical": round(t["amount"] / med, 1),
                                "explanation": f"{t['amount'] / med:.1f}x your typical payment and {ratio:.1f}x your average for this category."})
        unusual.sort(key=lambda u: -u["amount"])
        unusual = unusual[:6]

    # ---- cash flow ----
    last3 = full_months[-3:]
    in3 = sum(r["inflow"] for r in last3)
    out3 = sum(r["outflow"] for r in last3)
    cash_flow = {
        "months_considered": [r["month"] for r in last3],
        "avg_monthly_inflow": round(in3 / len(last3), 2) if last3 else None,
        "avg_monthly_outflow": round(out3 / len(last3), 2) if last3 else None,
        "savings_rate": round((in3 - out3) / in3, 4) if in3 else None,
        "trend": None,
    }
    if len(full_months) >= 2:
        a, b = full_months[-2]["net"], full_months[-1]["net"]
        cash_flow["trend"] = "improving" if b > a else "declining" if b < a else "flat"

    # ---- savings opportunities: categories above their own recent average ----
    opportunities = []
    if len(full_months) >= 3:
        ref_months = [r["month"] for r in full_months[-4:-1]]
        latest = full_months[-1]["month"]
        latest_label = datetime.strptime(latest, "%Y-%m").strftime("%B %Y")
        for cat, per_month in by_cat_month.items():
            if cat in ("TRANSFER",):
                continue
            base = [per_month.get(m, 0.0) for m in ref_months]
            avg = sum(base) / len(base)
            latest_v = per_month.get(latest, 0.0)
            if avg > 0 and latest_v > avg * 1.2 and latest_v - avg >= 500:
                opportunities.append({"category": CATEGORY_LABELS.get(cat, cat), "month": latest, "spent": round(latest_v, 2),
                                      "three_month_average": round(avg, 2), "potential_saving": round(latest_v - avg, 2),
                                      "explanation": f"You spent {latest_v / avg - 1:.0%} more on {CATEGORY_LABELS.get(cat, cat).lower()} in {latest_label} "
                                                     f"than your average for the three months before."})
        opportunities.sort(key=lambda o: -o["potential_saving"])

    # ---- recurring payments (expected, inferred from history — not scheduled payments) ----
    by_payee: dict[str, list[dict]] = defaultdict(list)
    for t in debits:
        if t["type"] == "PAYMENT" and t.get("payee"):
            by_payee[t["payee"]["name"]].append(t)
    recurring = []
    for name, ts in by_payee.items():
        ms = {_month(t["created_at"]) for t in ts}
        if len(ms) >= 3:
            days = [t["created_at"].day for t in ts]
            typical_day = int(statistics.median(days))
            amts = [t["amount"] for t in ts]
            last = max(ts, key=lambda t: t["created_at"])
            paid_this_month = _month(last["created_at"]) == cur_month
            recurring.append({"payee": name, "category": CATEGORY_LABELS.get(last["payee"].get("category"), "Bill"),
                              "months_seen": len(ms), "typical_day": typical_day, "typical_amount": round(statistics.median(amts), 2),
                              "last_paid_at": last["created_at"], "paid_this_month": paid_this_month})
    recurring.sort(key=lambda r: (r["paid_this_month"], r["typical_day"]))

    # ---- predicted monthly expenses (trained regression model) ----
    prediction: dict = {"available": False}
    try:
        from app.services import customer_service
        rp = customer_service.risk_profile(db, str(customer["_id"]))
        reg = rp.get("expected_outflow") or {}
        if reg.get("available"):
            prediction = {"available": True, "month": reg["month"], "predicted_outflow": reg["predicted_monthly_outflow"],
                          "actual_month_to_date": reg.get("actual_month_to_date"), "model": "LinearRegression (monthly outflow)",
                          "note": "Predicted from your previous three months of activity and declared income."}
        else:
            prediction = {"available": False, "reason": reg.get("reason") or "Not enough history to forecast yet."}
    except ServiceUnavailableError as exc:  # pragma: no cover - model missing
        prediction = {"available": False, "reason": exc.message}

    highlights = []
    if categories:
        highlights.append(f"Your largest spending category over the last 90 days was {categories[0]['label'].lower()} "
                          f"({categories[0]['share']:.0%} of spending).")
    if comparison["change_pct"] is not None:
        highlights.append(f"Month-to-date spending is {abs(comparison['change_pct']):.0%} {'above' if comparison['change_pct'] > 0 else 'below'} "
                          f"all of last month (day {now.day} of the month).")
    if cash_flow["savings_rate"] is not None:
        highlights.append(f"Over the last {len(last3)} full months you kept {cash_flow['savings_rate']:.0%} of what came in.")

    goals = list_goals(db, customer)
    return serialize({
        "generated_at": now, "window_start": since, "transactions_analysed": len(debits) + len(credits),
        "monthly": monthly, "comparison": comparison, "categories": categories, "unusual": unusual, "cash_flow": cash_flow,
        "opportunities": opportunities[:4], "recurring": recurring[:8], "prediction": prediction, "highlights": highlights,
        "goals": goals,
    })


# ---------------------------------------------------------------- savings goals
def list_goals(db: Database, customer: dict) -> list[dict]:
    goals = list(db[C.SAVINGS_GOALS].find({"customer_id": customer["_id"]}).sort("created_at", 1))
    accs = {a["_id"]: a for a in db[C.ACCOUNTS].find({"customer_id": customer["_id"]}, {"balance": 1, "account_number": 1, "account_type": 1})}
    out = []
    for g in goals:
        acc = accs.get(g["account_id"])
        saved = acc["balance"] if acc else 0.0
        out.append({**g, "saved": round(saved, 2), "progress": round(min(saved / g["target_amount"], 1.0), 4) if g["target_amount"] else 0,
                    "account_number": acc["account_number"] if acc else None})
    return serialize(out)


def create_goal(db: Database, customer: dict, name: str, target_amount: float, account_id: str, target_date) -> dict:
    acc = db[C.ACCOUNTS].find_one({"_id": oid(account_id, "Account"), "customer_id": customer["_id"]})
    if not acc:
        raise NotFoundError("Account not found.")
    if db[C.SAVINGS_GOALS].count_documents({"customer_id": customer["_id"]}) >= 6:
        raise BusinessRuleError("You can track up to six savings goals.")
    doc = {"customer_id": customer["_id"], "name": name.strip(), "target_amount": float(target_amount), "account_id": acc["_id"],
           "target_date": target_date.isoformat() if target_date else None, "created_at": utcnow()}
    db[C.SAVINGS_GOALS].insert_one(doc)
    return next(g for g in list_goals(db, customer) if g["id"] == str(doc["_id"]))


def delete_goal(db: Database, customer: dict, goal_id: str) -> None:
    res = db[C.SAVINGS_GOALS].delete_one({"_id": oid(goal_id, "Goal"), "customer_id": customer["_id"]})
    if not res.deleted_count:
        raise NotFoundError("Goal not found.")

