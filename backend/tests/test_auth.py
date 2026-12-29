from datetime import date

from tests.conftest import PASSWORD, auth, login, register_customer


def test_health_reports_real_dependencies(client):
    body = client.get("/api/health").json()
    assert body["database"]["connected"] is True
    assert body["database"]["transactions_supported"] is True


def test_register_rejects_weak_password_and_minor(client):
    base = {"full_name": "A B", "email": "weak@test.sentinelbank", "phone": "9876543210", "date_of_birth": "1990-01-01",
            "address": "12 Test Street", "city": "Pune", "occupation": "Engineer", "annual_income": 1, "password": "password"}
    r = client.post("/api/auth/register", json=base)
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"
    minor = {**base, "password": PASSWORD, "date_of_birth": date(date.today().year - 10, 1, 1).isoformat()}
    assert client.post("/api/auth/register", json=minor).status_code == 422


def test_register_login_me_and_duplicate(client):
    c = register_customer(client)
    me = client.get("/api/auth/me", headers=c["h"]).json()
    assert me["email"] == c["email"] and me["role"] == "CUSTOMER" and "password_hash" not in me
    assert c["account"]["balance"] == 0 and len(c["account"]["account_number"]) == 12
    dup = client.post("/api/auth/register", json={"full_name": "X Y", "email": c["email"], "phone": "9876543210", "date_of_birth": "1990-01-01",
                                                   "address": "12 Test Street", "city": "Pune", "occupation": "Engineer", "annual_income": 1, "password": PASSWORD})
    assert dup.status_code == 409


def test_wrong_password_and_lockout(client):
    c = register_customer(client)
    for _ in range(5):
        r = client.post("/api/auth/login", json={"email": c["email"], "password": "Wrong@Password1"})
        assert r.status_code == 401
    r = client.post("/api/auth/login", json={"email": c["email"], "password": PASSWORD})
    assert r.status_code in (401, 423) and "lock" in r.json()["error"]["message"].lower()


def test_logout_revokes_token(client):
    c = register_customer(client)
    assert client.post("/api/auth/logout", headers=c["h"]).status_code == 200
    assert client.get("/api/auth/me", headers=c["h"]).status_code == 401


def test_requests_without_or_with_bad_token(client):
    assert client.get("/api/accounts").status_code == 401
    assert client.get("/api/accounts", headers=auth("not.a.jwt")).status_code == 401


def test_password_reset_flow(client):
    c = register_customer(client)
    r = client.post("/api/auth/forgot-password", json={"email": c["email"]}).json()
    unknown = client.post("/api/auth/forgot-password", json={"email": "nobody@test.sentinelbank"}).json()
    assert r["message"] == unknown["message"]  # no account enumeration
    token = r["dev_reset_url"].split("token=")[1]
    new = "Changed@Password456"
    assert client.post("/api/auth/reset-password", json={"token": token, "new_password": new}).status_code == 200
    assert client.post("/api/auth/reset-password", json={"token": token, "new_password": new}).status_code in (400, 401, 422)  # single use
    assert client.get("/api/auth/me", headers=c["h"]).status_code == 401  # old sessions invalidated
    login(client, c["email"], new)


def test_change_password_requires_current(client):
    c = register_customer(client)
    bad = client.post("/api/auth/change-password", headers=c["h"], json={"current_password": "nope", "new_password": "Another@Pass789"})
    assert bad.status_code == 422
    ok = client.post("/api/auth/change-password", headers=c["h"], json={"current_password": PASSWORD, "new_password": "Another@Pass789"})
    assert ok.status_code == 200
    login(client, c["email"], "Another@Pass789")
