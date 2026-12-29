from tests.conftest import deposit, register_customer


def test_customer_cannot_use_staff_endpoints(client, customer):
    for path in ("/api/aml/alerts", "/api/customers", "/api/analytics/compliance", "/api/aml/rules", "/api/users", "/api/audit-logs", "/api/data/runs"):
        assert client.get(path, headers=customer["h"]).status_code == 403, path


def test_staff_cannot_move_customer_money(client, officer, customer):
    r = client.post("/api/transactions/deposit", headers=officer, json={"account_id": customer["account"]["id"], "amount": 100})
    assert r.status_code == 403


def test_employee_permissions(client, employee):
    assert client.get("/api/aml/alerts", headers=employee).status_code == 200
    assert client.get("/api/aml/rules", headers=employee).status_code == 200
    assert client.put("/api/settings", headers=employee, json={"hold_enabled": True}).status_code == 403
    assert client.get("/api/audit-logs", headers=employee).status_code == 403
    assert client.post("/api/data/upload", headers=employee, files={"file": ("a.csv", b"x")}).status_code == 403


def test_compliance_cannot_manage_rules_or_users(client, officer):
    assert client.get("/api/users", headers=officer).status_code == 403
    rule = client.get("/api/aml/rules", headers=officer).json()[0]
    assert client.put(f"/api/aml/rules/{rule['id']}", headers=officer, json={"enabled": False, "change_reason": "testing"}).status_code == 403


def test_customer_cannot_see_other_customers_data(client):
    a, b = register_customer(client), register_customer(client)
    t = deposit(client, a, 500).json()
    assert client.get(f"/api/transactions/{t['id']}", headers=b["h"]).status_code in (403, 404)
    assert client.get(f"/api/accounts/{a['account']['id']}", headers=b["h"]).status_code in (403, 404)


def test_deactivation_and_role_change_end_sessions(client, db, admin):
    from tests.conftest import auth, login, make_staff
    email = make_staff(db, "EMPLOYEE")
    tok = auth(login(client, email))
    uid = db.users.find_one({"email": email})["_id"]
    assert client.put(f"/api/users/{uid}", headers=admin, json={"role": "COMPLIANCE_OFFICER"}).status_code == 200
    assert client.get("/api/auth/me", headers=tok).status_code == 401
    tok = auth(login(client, email))
    assert client.delete(f"/api/users/{uid}", headers=admin).status_code == 200
    assert client.get("/api/auth/me", headers=tok).status_code == 401
    assert client.post("/api/auth/login", json={"email": email, "password": "Test@Password123"}).status_code in (401, 403)
