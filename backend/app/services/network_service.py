"""Transaction network intelligence: builds a relationship graph around a customer.

Nodes and edges come only from real database relationships: account ownership, posted
transfers between accounts, bill payments to payees, saved beneficiaries and AML alerts.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import timedelta

from pymongo.database import Database

from app.core.exceptions import NotFoundError
from app.database import collections as C
from app.utils.helpers import oid, serialize, utcnow

OPEN_STATES = ["OPEN", "UNDER_REVIEW", "ESCALATED"]
MAX_COUNTERPARTIES = 40


def _customer_node(c: dict, open_alerts: int, focus: bool = False, hop: int = 0) -> dict:
    return {"id": f"cust:{c['_id']}", "type": "customer", "label": c["full_name"], "customer_id": str(c["_id"]),
            "customer_number": c.get("customer_number"), "risk_level": c.get("risk_level", "LOW"), "open_alerts": open_alerts,
            "pep": bool(c.get("pep")), "focus": focus, "hop": hop}


def _account_node(a: dict, hop: int) -> dict:
    return {"id": f"acc:{a['_id']}", "type": "account", "label": f"•••• {a['account_number'][-4:]}", "account_id": str(a["_id"]),
            "account_number": a["account_number"], "account_type": a.get("account_type"), "status": a.get("status"),
            "balance": round(a.get("balance", 0), 2), "hop": hop}


def customer_graph(db: Database, customer_id: str, days: int = 180, depth: int = 1) -> dict:
    focus = db[C.CUSTOMERS].find_one({"_id": oid(customer_id, "Customer")})
    if not focus:
        raise NotFoundError("Customer not found.")
    since = utcnow() - timedelta(days=days)
    nodes: dict[str, dict] = {}
    edges: dict[tuple, dict] = {}

    def open_alert_counts(ids):
        return {r["_id"]: r["n"] for r in db[C.AML_ALERTS].aggregate([
            {"$match": {"customer_id": {"$in": list(ids)}, "status": {"$in": OPEN_STATES}}},
            {"$group": {"_id": "$customer_id", "n": {"$sum": 1}}}])}

    def add_edge(src, dst, kind, **attrs):
        key = (src, dst, kind)
        e = edges.setdefault(key, {"id": f"{kind}:{src}->{dst}", "source": src, "target": dst, "type": kind,
                                   "count": 0, "total": 0.0, "flagged": 0, "max_risk": 0, "references": []})
        for k, v in attrs.items():
            if k == "amount":
                e["count"] += 1
                e["total"] += v
            elif k == "flagged":
                e["flagged"] += int(v)
            elif k == "risk":
                e["max_risk"] = max(e["max_risk"], v or 0)
            elif k == "reference" and len(e["references"]) < 5:
                e["references"].append(v)
            else:
                e[k] = v

    def expand(cust: dict, hop: int):
        accounts = list(db[C.ACCOUNTS].find({"customer_id": cust["_id"]}))
        acc_ids = [a["_id"] for a in accounts]
        for a in accounts:
            nodes.setdefault(f"acc:{a['_id']}", _account_node(a, hop))
            add_edge(f"cust:{cust['_id']}", f"acc:{a['_id']}", "owns")
        txns = list(db[C.TRANSACTIONS].find(
            {"created_at": {"$gte": since}, "status": {"$in": ["COMPLETED", "ON_HOLD"]},
             "$or": [{"account_id": {"$in": acc_ids}}, {"counterparty_account_id": {"$in": acc_ids}}],
             "type": {"$in": ["TRANSFER", "PAYMENT"]}},
            {"account_id": 1, "counterparty_account_id": 1, "amount": 1, "type": 1, "payee": 1, "is_flagged": 1, "risk.score": 1,
             "reference": 1, "customer_id": 1, "counterparty_customer_id": 1}).sort("created_at", -1).limit(1500))
        other_accounts: dict = defaultdict(float)
        for t in txns:
            if t["type"] == "TRANSFER" and t.get("counterparty_account_id"):
                other = t["counterparty_account_id"] if t["account_id"] in acc_ids else t["account_id"]
                if other not in acc_ids:
                    other_accounts[other] += t["amount"]
        keep = {k for k, _ in sorted(other_accounts.items(), key=lambda kv: -kv[1])[:MAX_COUNTERPARTIES]}
        cp_accounts = {a["_id"]: a for a in db[C.ACCOUNTS].find({"_id": {"$in": list(keep)}})}
        for t in txns:
            risk = (t.get("risk") or {}).get("score", 0)
            if t["type"] == "TRANSFER" and t.get("counterparty_account_id"):
                src, dst = t["account_id"], t["counterparty_account_id"]
                if (src not in acc_ids and src not in keep) or (dst not in acc_ids and dst not in keep):
                    continue
                for a_id in (src, dst):
                    if a_id in cp_accounts:
                        nodes.setdefault(f"acc:{a_id}", _account_node(cp_accounts[a_id], hop + 1))
                add_edge(f"acc:{src}", f"acc:{dst}", "transfer", amount=t["amount"], flagged=t.get("is_flagged", False),
                         risk=risk, reference=t["reference"])
            elif t["type"] == "PAYMENT" and t.get("payee") and t["account_id"] in acc_ids:
                pid = f"payee:{t['payee']['name'].lower()}"
                nodes.setdefault(pid, {"id": pid, "type": "payee", "label": t["payee"]["name"], "category": t["payee"].get("category"),
                                       "hop": hop + 1})
                add_edge(f"acc:{t['account_id']}", pid, "payment", amount=t["amount"], flagged=t.get("is_flagged", False), risk=risk,
                         reference=t["reference"])
        for b in db[C.BENEFICIARIES].find({"customer_id": cust["_id"]}):
            target = db[C.ACCOUNTS].find_one({"account_number": b["account_number"]})
            if target:
                nodes.setdefault(f"acc:{target['_id']}", _account_node(target, hop + 1))
                add_edge(f"cust:{cust['_id']}", f"acc:{target['_id']}", "beneficiary", nickname=b.get("nickname"))
        return [a["customer_id"] for a in cp_accounts.values()]

    alerts_open = open_alert_counts([focus["_id"]])
    nodes[f"cust:{focus['_id']}"] = _customer_node(focus, alerts_open.get(focus["_id"], 0), focus=True)
    frontier = expand(focus, 0)
    seen = {focus["_id"]}
    owners = [c for c in set(frontier) if c not in seen]
    hop = 1
    while owners:
        counts = open_alert_counts(owners)
        owner_docs = list(db[C.CUSTOMERS].find({"_id": {"$in": owners}}))
        next_owners = []
        for c in owner_docs:
            seen.add(c["_id"])
            nodes.setdefault(f"cust:{c['_id']}", _customer_node(c, counts.get(c["_id"], 0), hop=hop))
            for a in db[C.ACCOUNTS].find({"customer_id": c["_id"]}, {"_id": 1}):
                if f"acc:{a['_id']}" in nodes:
                    add_edge(f"cust:{c['_id']}", f"acc:{a['_id']}", "owns")
            if hop < depth:
                next_owners += expand(c, hop)
        owners = [c for c in set(next_owners) if c not in seen]
        hop += 1
        if hop > depth:
            # make sure owners discovered on the last hop are still labelled, without expanding further
            if owners:
                counts = open_alert_counts(owners)
                for c in db[C.CUSTOMERS].find({"_id": {"$in": owners}}):
                    nodes.setdefault(f"cust:{c['_id']}", _customer_node(c, counts.get(c["_id"], 0), hop=hop))
                    for a in db[C.ACCOUNTS].find({"customer_id": c["_id"]}, {"_id": 1}):
                        if f"acc:{a['_id']}" in nodes:
                            add_edge(f"cust:{c['_id']}", f"acc:{a['_id']}", "owns")
            break

    # alerts attached to customers in the graph
    cust_ids = [oid(n["customer_id"]) for n in nodes.values() if n["type"] == "customer"]
    alerts = list(db[C.AML_ALERTS].find({"customer_id": {"$in": cust_ids}, "created_at": {"$gte": since}},
                                        {"alert_number": 1, "status": 1, "severity": 1, "risk_score": 1, "customer_id": 1, "account_id": 1,
                                         "created_at": 1, "triggered_rules.name": 1, "amount": 1}).sort("risk_score", -1).limit(60))
    for a in alerts:
        nid = f"alert:{a['_id']}"
        nodes[nid] = {"id": nid, "type": "alert", "label": a["alert_number"], "alert_id": str(a["_id"]), "status": a["status"],
                      "severity": a["severity"], "risk_score": a["risk_score"], "amount": a.get("amount"),
                      "rules": [r["name"] for r in a.get("triggered_rules", [])], "created_at": a["created_at"]}
        target = f"acc:{a['account_id']}" if f"acc:{a['account_id']}" in nodes else f"cust:{a['customer_id']}"
        add_edge(nid, target, "alert")

    edge_list = []
    for e in edges.values():
        e["total"] = round(e["total"], 2)
        e["suspicious"] = e["flagged"] > 0 or e["max_risk"] >= 60
        edge_list.append(e)

    # simple cluster detection: connected components over account/customer nodes via transfers
    parent = {n: n for n in nodes}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for e in edge_list:
        if e["type"] in ("transfer", "owns") and e["source"] in parent and e["target"] in parent:
            parent[find(e["source"])] = find(e["target"])
    for n in nodes.values():
        n["cluster"] = find(n["id"])

    summary = {
        "customers": sum(1 for n in nodes.values() if n["type"] == "customer"),
        "accounts": sum(1 for n in nodes.values() if n["type"] == "account"),
        "payees": sum(1 for n in nodes.values() if n["type"] == "payee"),
        "alerts": sum(1 for n in nodes.values() if n["type"] == "alert"),
        "transfer_links": sum(1 for e in edge_list if e["type"] == "transfer"),
        "suspicious_links": sum(1 for e in edge_list if e.get("suspicious") and e["type"] in ("transfer", "payment")),
        "high_risk_customers": sum(1 for n in nodes.values() if n["type"] == "customer" and n["risk_level"] in ("HIGH", "CRITICAL")),
        "transfer_volume": round(sum(e["total"] for e in edge_list if e["type"] == "transfer"), 2),
        "clusters": len({n["cluster"] for n in nodes.values() if n["type"] in ("customer", "account")}),
    }
    return serialize({"focus": f"cust:{focus['_id']}", "window_days": days, "depth": depth, "nodes": list(nodes.values()),
                      "edges": edge_list, "summary": summary, "is_synthetic": bool(focus.get("is_synthetic"))})


def network_candidates(db: Database, limit: int = 12) -> list[dict]:
    """Customers worth starting an investigation from: most open alerts, then highest risk."""
    rows = list(db[C.AML_ALERTS].aggregate([
        {"$match": {"status": {"$in": OPEN_STATES}}},
        {"$group": {"_id": "$customer_id", "name": {"$first": "$customer_name"}, "number": {"$first": "$customer_number"},
                    "alerts": {"$sum": 1}, "max_score": {"$max": "$risk_score"}}},
        {"$sort": {"max_score": -1, "alerts": -1}}, {"$limit": limit}]))
    return serialize([{"customer_id": r["_id"], "name": r["name"], "customer_number": r["number"], "open_alerts": r["alerts"],
                       "max_score": r["max_score"]} for r in rows])
