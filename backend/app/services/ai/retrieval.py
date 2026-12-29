"""Safe, predefined data-retrieval operations for the AI assistant.

The language model never queries the database directly. A deterministic intent router picks
from these whitelisted read-only operations; their results are formatted as tagged data
blocks ([D1], [D2] ...) that the model must cite.
"""
from __future__ import annotations

import re
from datetime import timedelta

from pymongo.database import Database

from app.core.roles import Role
from app.database import collections as C
from app.services.aml.rules import inr
from app.utils.helpers import utcnow

OPEN = ["OPEN", "UNDER_REVIEW", "ESCALATED"]


def _fmt_dt(d) -> str:
    return d.strftime("%d %b %Y %H:%M UTC") if d else "-"


# ------------------------------------------------------------------------ staff tools
def alert_overview(db: Database) -> tuple[str, str]:
    by = {r["_id"]: r["n"] for r in db[C.AML_ALERTS].aggregate([{"$match": {"status": {"$in": OPEN}}},
                                                                 {"$group": {"_id": "$severity", "n": {"$sum": 1}}}])}
    total = sum(by.values())
    overdue = db[C.AML_ALERTS].count_documents({"status": {"$in": OPEN}, "sla_due_at": {"$lt": utcnow()}})
    top = list(db[C.AML_ALERTS].find({"status": {"$in": OPEN}}).sort([("risk_score", -1)]).limit(5))
    lines = [f"Open alerts: {total} (CRITICAL {by.get('CRITICAL', 0)}, HIGH {by.get('HIGH', 0)}, MEDIUM {by.get('MEDIUM', 0)}, LOW {by.get('LOW', 0)}); "
             f"past SLA: {overdue}.", "Highest-risk open alerts:"]
    for a in top:
        lines.append(f"- {a['alert_number']} | {a['severity']} | score {a['risk_score']} | {a['customer_name']} ({a['customer_number']}) | "
                     f"{a['transaction_type']} {inr(a['amount'])} | rules: {', '.join(r['name'] for r in a['triggered_rules']) or 'none (ML/score)'}")
    return "Open alert queue", "\n".join(lines)


def alert_lookup(db: Database, number: str) -> tuple[str, str] | None:
    a = db[C.AML_ALERTS].find_one({"alert_number": number})
    if not a:
        return f"Alert {number}", f"No alert with number {number} exists."
    rules = "\n".join(f"  - {r['name']} ({r['severity']}): {r['reason']}" for r in a["triggered_rules"]) or "  - none"
    ml = a.get("ml", {})
    ml_line = f"{ml.get('algorithm')} v{ml.get('version')}: P(suspicious)={ml.get('probability_suspicious')}" if ml.get("available") else "not available"
    return f"Alert {number}", (
        f"{a['alert_number']} status {a['status']}, severity {a['severity']}, risk score {a['risk_score']}/100 ({a['risk_level']}), created {_fmt_dt(a['created_at'])}, "
        f"SLA due {_fmt_dt(a['sla_due_at'])}, assigned to {a.get('assigned_to_name') or 'nobody'}.\n"
        f"Customer {a['customer_name']} ({a['customer_number']}), account {a['account_number']}; transaction {a['transaction_reference']} "
        f"{a['transaction_type']} {inr(a['amount'])}.\nTriggered rules:\n{rules}\nRisk breakdown: {a['risk_breakdown']}\nML model: {ml_line}\n"
        f"Alert sources: {', '.join(a['alert_reasons'])}")


def customer_lookup(db: Database, *, number: str | None = None, account: str | None = None) -> tuple[str, str] | None:
    if account:
        acc = db[C.ACCOUNTS].find_one({"account_number": account})
        c = db[C.CUSTOMERS].find_one({"_id": acc["customer_id"]}) if acc else None
    else:
        c = db[C.CUSTOMERS].find_one({"customer_number": number})
    if not c:
        return "Customer lookup", f"No customer found for {number or account}."
    accs = list(db[C.ACCOUNTS].find({"customer_id": c["_id"]}))
    since = utcnow() - timedelta(days=90)
    stats = list(db[C.TRANSACTIONS].aggregate([{"$match": {"customer_id": c["_id"], "created_at": {"$gte": since}}},
                                               {"$group": {"_id": "$type", "n": {"$sum": 1}, "v": {"$sum": "$amount"}}}]))
    alerts = {r["_id"]: r["n"] for r in db[C.AML_ALERTS].aggregate([{"$match": {"customer_id": c["_id"]}},
                                                                     {"$group": {"_id": "$status", "n": {"$sum": 1}}}])}
    acc_lines = "; ".join(f"{a['account_number']} {a['account_type']} {a['status']} balance {inr(a['balance'])}" for a in accs)
    stat_lines = "; ".join(f"{s['_id']} x{s['n']} = {inr(s['v'])}" for s in stats) or "no transactions"
    return f"Customer {c['customer_number']}", (
        f"{c['full_name']} ({c['customer_number']}), occupation {c['occupation']}, declared annual income {inr(c['annual_income'])}, "
        f"KYC {c['kyc_status']}, risk rating {c['risk_level']} ({c.get('risk_level_reason', '')}), PEP {c.get('pep', False)}, "
        f"customer since {_fmt_dt(c['created_at'])}.\nAccounts: {acc_lines}\nLast 90 days: {stat_lines}\nAlerts by status: {alerts or 'none'}")


def txn_lookup(db: Database, ref: str) -> tuple[str, str]:
    t = db[C.TRANSACTIONS].find_one({"reference": ref})
    if not t:
        return f"Transaction {ref}", f"No transaction with reference {ref}."
    rules = ", ".join(r["name"] for r in t["risk"]["triggered_rules"]) or "none"
    return f"Transaction {ref}", (
        f"{ref}: {t['type']} {inr(t['amount'])} status {t['status']} on {_fmt_dt(t['created_at'])} from account {t['account_number']}"
        f"{' to ' + t['counterparty_account_number'] if t.get('counterparty_account_number') else ''}, channel {t.get('channel')}, "
        f"country {t.get('location_country')}. Risk score {t['risk']['score']} ({t['risk']['level']}); rules triggered: {rules}.")


def top_risk_customers(db: Database) -> tuple[str, str]:
    rows = list(db[C.AML_ALERTS].aggregate([
        {"$match": {"status": {"$in": OPEN}}},
        {"$group": {"_id": "$customer_id", "name": {"$first": "$customer_name"}, "num": {"$first": "$customer_number"}, "n": {"$sum": 1},
                    "max": {"$max": "$risk_score"}, "exp": {"$sum": "$amount"}}}, {"$sort": {"max": -1, "n": -1}}, {"$limit": 8}]))
    lines = [f"- {r['name']} ({r['num']}): {r['n']} open alerts, max score {r['max']}, flagged value {inr(r['exp'])}" for r in rows]
    high = db[C.CUSTOMERS].count_documents({"risk_level": {"$in": ["HIGH", "CRITICAL"]}})
    return "Highest-risk customers", f"Customers rated HIGH or CRITICAL: {high}.\nBy open alerts:\n" + ("\n".join(lines) or "none")


def rule_performance(db: Database) -> tuple[str, str]:
    hits = {r["_id"]: r for r in db[C.AML_ALERTS].aggregate([
        {"$unwind": "$triggered_rules"},
        {"$group": {"_id": "$triggered_rules.code", "n": {"$sum": 1},
                    "confirmed": {"$sum": {"$cond": [{"$eq": ["$status", "CONFIRMED_SUSPICIOUS"]}, 1, 0]}},
                    "cleared": {"$sum": {"$cond": [{"$eq": ["$status", "CLEARED"]}, 1, 0]}}}}])}
    lines = []
    for r in db[C.AML_RULES].find({}).sort("code", 1):
        h = hits.get(r["code"], {"n": 0, "confirmed": 0, "cleared": 0})
        closed = h["confirmed"] + h["cleared"]
        prec = f"{h['confirmed'] / closed:.0%}" if closed else "n/a"
        lines.append(f"- {r['name']} [{r['code']}] {'enabled' if r['enabled'] else 'DISABLED'}, severity {r['severity']}, params {r['parameters']}: "
                     f"{h['n']} alerts, {h['confirmed']} confirmed / {h['cleared']} cleared (confirmation rate {prec})")
    return "AML rule configuration and performance", "\n".join(lines)


def held_transactions(db: Database) -> tuple[str, str]:
    rows = list(db[C.TRANSACTIONS].find({"status": "ON_HOLD"}).sort("created_at", 1).limit(10))
    lines = [f"- {t['reference']} {t['type']} {inr(t['amount'])} on {_fmt_dt(t['created_at'])}, account {t['account_number']}, score {t['risk']['score']}"
             for t in rows]
    total = db[C.TRANSACTIONS].count_documents({"status": "ON_HOLD"})
    return "Transactions on hold", f"Held transactions awaiting decision: {total}.\n" + ("\n".join(lines) or "none")


def kpi_overview(db: Database) -> tuple[str, str]:
    now = utcnow()
    out = []
    for label, days in (("Last 24 hours", 1), ("Last 7 days", 7), ("Last 30 days", 30)):
        since = now - timedelta(days=days)
        r = list(db[C.TRANSACTIONS].aggregate([{"$match": {"created_at": {"$gte": since}}},
                                               {"$group": {"_id": None, "n": {"$sum": 1}, "v": {"$sum": "$amount"},
                                                           "f": {"$sum": {"$cond": ["$is_flagged", 1, 0]}}}}]))
        r = r[0] if r else {"n": 0, "v": 0, "f": 0}
        a = db[C.AML_ALERTS].count_documents({"created_at": {"$gte": since}})
        out.append(f"{label}: {r['n']} transactions worth {inr(r['v'])}; {r['f']} flagged; {a} alerts created.")
    return "Monitoring KPIs", "\n".join(out)


# ------------------------------------------------------------------------ customer tools
def customer_accounts(db: Database, customer: dict) -> tuple[str, str]:
    accs = list(db[C.ACCOUNTS].find({"customer_id": customer["_id"]}))
    lines = [f"- {a['account_type'].title()} account ending {a['account_number'][-4:]}: balance {inr(a['balance'])}, available "
             f"{inr(a['balance'] - a.get('held_amount', 0))}, status {a['status']}" for a in accs]
    return "Your accounts", "\n".join(lines)


def customer_spending(db: Database, customer: dict) -> tuple[str, str]:
    acc_ids = [a["_id"] for a in db[C.ACCOUNTS].find({"customer_id": customer["_id"]}, {"_id": 1})]
    now = utcnow()
    this_m = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    last_m = (this_m - timedelta(days=1)).replace(day=1)

    def month(start, end):
        rows = db[C.TRANSACTIONS].aggregate([
            {"$match": {"account_id": {"$in": acc_ids}, "status": "COMPLETED", "type": {"$ne": "DEPOSIT"}, "created_at": {"$gte": start, "$lt": end}}},
            {"$group": {"_id": {"$ifNull": ["$payee.category", "$type"]}, "v": {"$sum": "$amount"}, "n": {"$sum": 1}}}, {"$sort": {"v": -1}}])
        return {r["_id"]: (r["v"], r["n"]) for r in rows}

    cur, prev = month(this_m, now + timedelta(seconds=1)), month(last_m, this_m)
    cats = sorted(set(cur) | set(prev))
    lines = [f"- {c}: this month {inr(cur.get(c, (0, 0))[0])} ({cur.get(c, (0, 0))[1]} txns), last month {inr(prev.get(c, (0, 0))[0])}" for c in cats]
    total_c = sum(v for v, _ in cur.values())
    total_p = sum(v for v, _ in prev.values())
    inc = list(db[C.TRANSACTIONS].aggregate([
        {"$match": {"status": "COMPLETED", "created_at": {"$gte": last_m}, "$or": [
            {"account_id": {"$in": acc_ids}, "type": "DEPOSIT"}, {"counterparty_account_id": {"$in": acc_ids}}]}},
        {"$group": {"_id": {"$gte": ["$created_at", this_m]}, "v": {"$sum": "$amount"}}}]))
    incm = {r["_id"]: r["v"] for r in inc}
    return "Your spending by category", (
        f"Month to date ({this_m:%B %Y}, day {now.day}): total spent {inr(total_c)}; money in {inr(incm.get(True, 0))}.\n"
        f"Last month ({last_m:%B %Y}): total spent {inr(total_p)}; money in {inr(incm.get(False, 0))}.\n" + ("\n".join(lines) or "No spending recorded."))


def customer_recent(db: Database, customer: dict) -> tuple[str, str]:
    acc_ids = [a["_id"] for a in db[C.ACCOUNTS].find({"customer_id": customer["_id"]}, {"_id": 1})]
    rows = list(db[C.TRANSACTIONS].find({"$or": [{"account_id": {"$in": acc_ids}}, {"counterparty_account_id": {"$in": acc_ids}, "status": "COMPLETED"}]})
                .sort("created_at", -1).limit(8))
    lines = []
    for t in rows:
        incoming = t["type"] == "DEPOSIT" or (t.get("counterparty_account_id") in acc_ids and t["account_id"] not in acc_ids)
        status = "pending review" if t["status"] == "ON_HOLD" else t["status"].lower()
        lines.append(f"- {_fmt_dt(t['created_at'])} {t['reference']} {t['type'].lower()} {'+' if incoming else '-'}{inr(t['amount'])} "
                     f"{(t.get('payee') or {}).get('name', '')} ({status})")
    return "Your recent transactions", "\n".join(lines) or "No transactions yet."


# ------------------------------------------------------------------------ router
def route(db: Database, user: dict, question: str, customer: dict | None = None) -> list[tuple[str, str]]:
    q = question.lower()
    blocks: list[tuple[str, str]] = []
    if user["role"] == Role.CUSTOMER:
        if re.search(r"balance|how much (do|money)|account", q):
            blocks.append(customer_accounts(db, customer))
        if re.search(r"spen|categor|budget|expens|month|save|saving", q):
            blocks.append(customer_spending(db, customer))
        if re.search(r"recent|last (few )?transaction|history|pending|payment|transfer|deposit|withdraw", q):
            blocks.append(customer_recent(db, customer))
        if not blocks:
            blocks.append(customer_accounts(db, customer))
        return blocks
    for n in dict.fromkeys(re.findall(r"alt-\d{6}", q)):
        blocks.append(alert_lookup(db, n.upper()))
    for n in dict.fromkeys(re.findall(r"txn\d{15}", q)):
        blocks.append(txn_lookup(db, n.upper()))
    for n in dict.fromkeys(re.findall(r"sbc\d{6}", q)):
        blocks.append(customer_lookup(db, number=n.upper()))
    for n in dict.fromkeys(re.findall(r"\b7310\d{8}\b", q)):
        blocks.append(customer_lookup(db, account=n))
    if re.search(r"open alert|alert queue|how many alert|pending alert|critical|backlog|sla|overdue|priorit", q):
        blocks.append(alert_overview(db))
    if re.search(r"high[- ]risk customer|riskiest|top risk|most alerts|risky customer", q):
        blocks.append(top_risk_customers(db))
    if re.search(r"\brules?\b|threshold|false positive|tuning|precision", q):
        blocks.append(rule_performance(db))
    if re.search(r"hold|held", q):
        blocks.append(held_transactions(db))
    if re.search(r"today|this week|volume|kpi|overview|summary|how many transaction|statistics|trend", q):
        blocks.append(kpi_overview(db))
    if not blocks:
        blocks.append(kpi_overview(db))
    return blocks
