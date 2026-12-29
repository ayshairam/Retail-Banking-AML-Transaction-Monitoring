from app.services.aml.risk_scoring import level_for
import pytest

from tests.conftest import deposit, register_customer


@pytest.fixture
def low_hold_threshold(client, admin):
    """Admin lowers the hold threshold so a predictable test transaction is held; restored afterwards."""
    before = client.get("/api/settings", headers=admin).json()
    assert client.put("/api/settings", headers=admin, json={"hold_risk_score_threshold": 50, "hold_enabled": True}).status_code == 200
    yield
    client.put("/api/settings", headers=admin, json={"hold_risk_score_threshold": before["hold_risk_score_threshold"]})


def alerts_for(client, officer, account_number):
    return client.get("/api/aml/alerts", headers=officer, params={"q": account_number}).json()["items"]


def test_risk_levels():
    assert [level_for(s) for s in (0, 30, 31, 55, 56, 75, 76, 100)] == ["LOW", "LOW", "MEDIUM", "MEDIUM", "HIGH", "HIGH", "CRITICAL", "CRITICAL"]


def test_large_deposit_alerts_without_hold_at_default_threshold(client, officer):
    c = register_customer(client, income=600_000)
    t = deposit(client, c, 1_500_000).json()
    a = alerts_for(client, officer, c["account"]["account_number"])
    assert len(a) == 1 and {"AML_LARGE_TXN", "AML_NEW_ACCOUNT"} <= {r["code"] for r in a[0]["triggered_rules"]}
    assert (t["status"] == "ON_HOLD") == (a[0]["risk_score"] >= 75)


def test_small_normal_transaction_creates_no_alert(client, officer, customer):
    deposit(client, customer, 2_000)
    assert alerts_for(client, officer, customer["account"]["account_number"]) == []


def test_large_deposit_on_new_account_is_alerted_and_held(client, officer, db, low_hold_threshold):
    c = register_customer(client, income=600_000)
    t = deposit(client, c, 1_500_000).json()
    assert t["status"] == "ON_HOLD" and "risk" not in t  # customer sees a neutral pending state only
    alerts = alerts_for(client, officer, c["account"]["account_number"])
    assert len(alerts) == 1
    a = alerts[0]
    codes = {r["code"] for r in a["triggered_rules"]}
    assert {"AML_LARGE_TXN", "AML_NEW_ACCOUNT"} <= codes
    assert a["risk_score"] >= 50 and sum(a["risk_breakdown"].values()) == a["risk_score"]
    # held deposit is not credited
    assert client.get(f"/api/accounts/{c['account']['id']}", headers=c["h"]).json()["balance"] == 0
    # the alert cannot be closed while the hold is pending
    r = client.put(f"/api/aml/alerts/{a['id']}/status", headers=officer, json={"status": "CLEARED", "note": "Looks fine to me"})
    assert r.status_code == 422
    # release posts the money
    rel = client.post(f"/api/transactions/{a['transaction_id']}/hold-decision", headers=officer, json={"decision": "RELEASE", "reason": "Source of funds verified"})
    assert rel.status_code == 200 and rel.json()["status"] == "COMPLETED"
    assert client.get(f"/api/accounts/{c['account']['id']}", headers=c["h"]).json()["balance"] == 1_500_000
    assert client.put(f"/api/aml/alerts/{a['id']}/status", headers=officer, json={"status": "CLEARED", "note": "Sale deed verified"}).status_code == 200
    assert db.audit_logs.count_documents({"action": "HOLD_RELEASE"}) >= 1


def test_rejected_hold_releases_reservation(client, officer, low_hold_threshold):
    c = register_customer(client, income=100_000_000)
    deposit(client, c, 900_000)  # may itself be held; release if so
    for a in alerts_for(client, officer, c["account"]["account_number"]):
        if a.get("transaction_on_hold"):
            client.post(f"/api/transactions/{a['transaction_id']}/hold-decision", headers=officer, json={"decision": "RELEASE", "reason": "Verified salary"})
    before = client.get(f"/api/accounts/{c['account']['id']}", headers=c["h"]).json()
    t = client.post("/api/transactions/transfer", headers=c["h"], json={"account_id": c["account"]["id"], "amount": 850_000,
                                                                          "to_account_number": "731000000001", "location_country": "IR"})
    if t.status_code == 404:  # demo account not present in test DB: create a recipient
        other = register_customer(client)
        t = client.post("/api/transactions/transfer", headers=c["h"], json={"account_id": c["account"]["id"], "amount": 850_000,
                                                                              "to_account_number": other["account"]["account_number"], "location_country": "IR"})
    body = t.json()
    assert body["status"] == "ON_HOLD", body
    acc = client.get(f"/api/accounts/{c['account']['id']}", headers=c["h"]).json()
    assert acc["held_amount"] == 850_000 and acc["available_balance"] == before["balance"] - 850_000
    rej = client.post(f"/api/transactions/{body['id']}/hold-decision", headers=officer, json={"decision": "REJECT", "reason": "No supporting documents"})
    assert rej.json()["status"] == "REJECTED"
    acc = client.get(f"/api/accounts/{c['account']['id']}", headers=c["h"]).json()
    assert acc["held_amount"] == 0 and acc["balance"] == before["balance"]


def test_structuring_rule(client, officer):
    c = register_customer(client, income=100_000_000)
    for amt in (950_000, 960_000, 970_000):
        deposit(client, c, amt)
    alerts = alerts_for(client, officer, c["account"]["account_number"])
    assert any("AML_STRUCTURING" in {r["code"] for r in a["triggered_rules"]} for a in alerts)


def test_alert_workflow_and_permissions(client, officer, employee):
    c = register_customer(client, income=300_000)
    deposit(client, c, 1_200_000)
    a = alerts_for(client, officer, c["account"]["account_number"])[0]
    if a["transaction_on_hold"]:
        client.post(f"/api/transactions/{a['transaction_id']}/hold-decision", headers=officer, json={"decision": "RELEASE", "reason": "Verified funds"})
    assert client.put(f"/api/aml/alerts/{a['id']}/assign", headers=employee, json={}).status_code == 200
    assert client.post(f"/api/aml/alerts/{a['id']}/comments", headers=employee, json={"text": "Checking KYC file"}).status_code == 201
    assert client.put(f"/api/aml/alerts/{a['id']}/status", headers=employee, json={"status": "UNDER_REVIEW", "note": "Started review"}).status_code == 200
    # employees can escalate but not close
    assert client.put(f"/api/aml/alerts/{a['id']}/status", headers=employee, json={"status": "CLEARED", "note": "Fine"}).status_code in (403, 422)
    assert client.put(f"/api/aml/alerts/{a['id']}/status", headers=employee, json={"status": "ESCALATED", "note": "Needs officer decision"}).status_code == 200
    r = client.put(f"/api/aml/alerts/{a['id']}/status", headers=officer, json={"status": "CONFIRMED_SUSPICIOUS", "note": "Unexplained funds"})
    assert r.status_code == 200
    detail = client.get(f"/api/aml/alerts/{a['id']}", headers=officer).json()
    assert detail["customer"]["risk_level"] == "HIGH"
    assert [h["action"] for h in detail["alert"]["history"]][0] == "CREATED"
    # closed alerts are final
    assert client.put(f"/api/aml/alerts/{a['id']}/status", headers=officer, json={"status": "UNDER_REVIEW", "note": "Reopen"}).status_code == 422


def test_rule_versioning_by_admin(client, admin):
    rule = next(r for r in client.get("/api/aml/rules", headers=admin).json() if r["code"] == "AML_LARGE_TXN")
    r = client.put(f"/api/aml/rules/{rule['id']}", headers=admin, json={"parameters": {"threshold": 1_100_000}, "change_reason": "Annual threshold review"})
    assert r.status_code == 200 and r.json()["version"] == rule["version"] + 1
    bad = client.put(f"/api/aml/rules/{rule['id']}", headers=admin, json={"parameters": {"threshold": -1}, "change_reason": "Invalid value test"})
    assert bad.status_code == 422
    client.put(f"/api/aml/rules/{rule['id']}", headers=admin, json={"parameters": {"threshold": 1_000_000}, "change_reason": "Restore default"})


def test_compliance_analytics_are_computed(client, officer):
    k = client.get("/api/analytics/compliance", headers=officer, params={"days": 30}).json()["kpis"]
    assert k["transactions"] > 0 and k["open_alerts"] >= 0
