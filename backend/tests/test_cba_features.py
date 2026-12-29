"""Tests for the CBA platform extensions: insights, goals, network, monitoring, command centre, cases, admin overview."""
from tests.conftest import deposit, register_customer


def _alert_for(client, officer, c):
    deposit(client, c, 1_500_000)
    items = client.get("/api/aml/alerts", headers=officer, params={"q": c["account"]["account_number"]}).json()["items"]
    assert items, "expected the large deposit on a new account to raise an alert"
    return items[0]


def test_customer_insights_and_goals(client, customer):
    deposit(client, customer, 50_000)
    r = client.get("/api/me/insights", headers=customer["h"])
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["transactions_analysed"] >= 1 and "comparison" in body and "prediction" in body
    assert body["monthly"][-1]["inflow"] >= 50_000
    g = client.post("/api/me/goals", headers=customer["h"], json={"name": "Holiday", "target_amount": 100_000, "account_id": customer["account"]["id"]})
    assert g.status_code == 201, g.text
    assert 0 < g.json()["progress"] <= 1
    assert len(client.get("/api/me/goals", headers=customer["h"]).json()) == 1
    assert client.delete(f"/api/me/goals/{g.json()['id']}", headers=customer["h"]).status_code == 200


def test_customer_cannot_use_staff_intelligence(client, customer):
    for path in ("/api/network/candidates", "/api/monitoring/feed", "/api/analytics/command-centre", "/api/cases", "/api/admin/overview"):
        assert client.get(path, headers=customer["h"]).status_code == 403, path


def test_staff_cannot_read_customer_insights(client, officer):
    assert client.get("/api/me/insights", headers=officer).status_code == 403


def test_network_graph_contains_transfer_link(client, officer):
    a = register_customer(client, income=5_000_000)
    b = register_customer(client)
    deposit(client, a, 200_000)
    t = client.post("/api/transactions/transfer", headers=a["h"], json={"account_id": a["account"]["id"], "amount": 25_000,
                                                                          "to_account_number": b["account"]["account_number"]})
    assert t.status_code == 201, t.text
    cust_id = client.get("/api/customers", headers=officer, params={"q": a["email"]}).json()["items"][0]["id"]
    g = client.get(f"/api/network/customers/{cust_id}", headers=officer).json()
    types = {e["type"] for e in g["edges"]}
    assert {"owns", "transfer"} <= types
    assert g["summary"]["customers"] >= 2 and g["summary"]["transfer_volume"] >= 25_000


def test_monitoring_feed_and_command_centre(client, officer, customer):
    deposit(client, customer, 1_234)
    feed = client.get("/api/monitoring/feed", headers=officer, params={"limit": 5}).json()
    assert feed["items"] and feed["last_24h"]["total"] >= 1
    newer = client.get("/api/monitoring/feed", headers=officer, params={"since": feed["items"][0]["created_at"]}).json()
    assert all(i["created_at"] > feed["items"][0]["created_at"] for i in newer["items"])
    cc = client.get("/api/analytics/command-centre", headers=officer, params={"days": 7}).json()
    assert len(cc["risk_trend"]) == 7 and "rule_performance" in cc and cc["totals"]["transactions_monitored"] >= 1


def test_alert_detail_has_investigation_extras(client, officer):
    c = register_customer(client, income=600_000)
    a = _alert_for(client, officer, c)
    d = client.get(f"/api/aml/alerts/{a['id']}", headers=officer).json()
    assert d["suggested_steps"] and "audit" in d and "related_accounts" in d


def test_case_lifecycle(client, officer, employee):
    c = register_customer(client, income=600_000)
    a = _alert_for(client, officer, c)
    r = client.post("/api/cases", headers=employee, json={"alert_ids": [a["id"]], "priority": "HIGH"})
    assert r.status_code == 201, r.text
    case = r.json()["case"]
    assert case["case_number"].startswith("CASE-") and case["status"] == "OPEN"
    # an alert can only be in one open case
    assert client.post("/api/cases", headers=employee, json={"alert_ids": [a["id"]]}).status_code == 422
    cid = case["id"]
    assert client.post(f"/api/cases/{cid}/notes", headers=employee, json={"text": "Called branch for KYC file"}).status_code == 201
    ev = client.post(f"/api/cases/{cid}/evidence", headers=employee, json={"title": "Sale deed", "kind": "DOCUMENT",
                                                                         "description": "Copy received from customer"})
    assert ev.status_code == 201 and len(ev.json()["case"]["evidence"]) == 1
    assert client.put(f"/api/cases/{cid}/status", headers=employee, json={"status": "INVESTIGATING", "note": "Started review"}).status_code == 200
    # invalid transition
    assert client.put(f"/api/cases/{cid}/status", headers=employee, json={"status": "INVESTIGATING", "note": "again"}).status_code == 422
    # employees cannot record the decision
    assert client.post(f"/api/cases/{cid}/resolve", headers=employee, json={"outcome": "NO_FURTHER_ACTION",
                                                                          "rationale": "Funds verified with documents"}).status_code == 403
    done = client.post(f"/api/cases/{cid}/resolve", headers=officer, json={"outcome": "NO_FURTHER_ACTION", "rationale": "Funds verified with documents"})
    assert done.status_code == 200 and done.json()["case"]["status"] == "CLOSED"
    actions = [e["action"] for e in done.json()["case"]["timeline"]]
    assert actions[0] == "CASE_OPENED" and actions[-1] == "CASE_CLOSED"
    assert len(done.json()["audit"]) >= 5
    assert client.post(f"/api/cases/{cid}/notes", headers=officer, json={"text": "late"}).status_code == 422
    alert = client.get(f"/api/aml/alerts/{a['id']}", headers=officer).json()
    assert alert["case"]["case_number"] == case["case_number"]


def test_admin_overview_admin_only(client, admin, officer):
    assert client.get("/api/admin/overview", headers=officer).status_code == 403
    body = client.get("/api/admin/overview", headers=admin).json()
    assert "users_by_role" in body and "ml" in body and body["ai"]["reachable"] is False
