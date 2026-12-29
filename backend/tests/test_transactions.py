import uuid

from tests.conftest import deposit, register_customer


def balance(client, c):
    return client.get(f"/api/accounts/{c['account']['id']}", headers=c["h"]).json()["balance"]


def test_deposit_withdraw_and_customer_view_hides_risk(client, customer):
    t = deposit(client, customer, 10_000).json()
    assert t["status"] == "COMPLETED" and t["direction"] == "CREDIT"
    assert "risk" not in t and "is_flagged" not in t
    w = client.post("/api/transactions/withdraw", headers=customer["h"], json={"account_id": customer["account"]["id"], "amount": 2_500.5})
    assert w.status_code == 201
    assert balance(client, customer) == 7_499.5


def test_insufficient_funds_rejected_without_side_effects(client, customer):
    deposit(client, customer, 1_000)
    r = client.post("/api/transactions/withdraw", headers=customer["h"], json={"account_id": customer["account"]["id"], "amount": 5_000})
    assert r.status_code == 422 and r.json()["error"]["code"] == "INSUFFICIENT_FUNDS"
    assert balance(client, customer) == 1_000


def test_amount_validation(client, customer):
    for bad in (0, -5, 10.001):
        assert deposit(client, customer, bad).status_code == 422


def test_transfer_moves_money_between_customers(client):
    a, b = register_customer(client), register_customer(client)
    deposit(client, a, 20_000)
    r = client.post("/api/transactions/transfer", headers=a["h"], json={"account_id": a["account"]["id"], "amount": 7_000,
                                                                          "to_account_number": b["account"]["account_number"]})
    assert r.status_code == 201, r.text
    assert balance(client, a) == 13_000 and balance(client, b) == 7_000
    incoming = client.get("/api/transactions", headers=b["h"]).json()["items"][0]
    assert incoming["direction"] == "CREDIT"


def test_transfer_to_unknown_or_same_account(client, customer):
    deposit(client, customer, 5_000)
    unknown = client.post("/api/transactions/transfer", headers=customer["h"], json={"account_id": customer["account"]["id"], "amount": 10, "to_account_number": "999999999999"})
    assert unknown.status_code in (404, 422)
    same = client.post("/api/transactions/transfer", headers=customer["h"], json={"account_id": customer["account"]["id"], "amount": 10,
                                                                                    "to_account_number": customer["account"]["account_number"]})
    assert same.status_code == 422


def test_idempotency_key_prevents_double_posting(client, customer):
    key = uuid.uuid4().hex
    r1 = deposit(client, customer, 300, idempotency_key=key)
    r2 = deposit(client, customer, 300, idempotency_key=key)
    assert r1.json()["id"] == r2.json()["id"]
    assert balance(client, customer) == 300


def test_daily_withdrawal_limit(client):
    c = register_customer(client, income=50_000_000)
    deposit(client, c, 900_000)
    statuses = []
    for _ in range(2):
        r = client.post("/api/transactions/withdraw", headers=c["h"], json={"account_id": c["account"]["id"], "amount": 260_000})
        statuses.append(r.status_code)
        if r.status_code == 422:
            assert r.json()["error"]["code"] == "DAILY_LIMIT"
    assert statuses[-1] == 422


def test_payment_and_statement(client, customer):
    deposit(client, customer, 4_000)
    p = client.post("/api/transactions/payment", headers=customer["h"], json={"account_id": customer["account"]["id"], "amount": 999,
                                                                                "payee_name": "City Power", "payee_category": "UTILITIES", "payee_reference": "CP-12345"})
    assert p.status_code == 201 and p.json()["payee"]["category"] == "UTILITIES"
    today = p.json()["created_at"][:10]
    csv = client.get(f"/api/accounts/{customer['account']['id']}/statement", headers=customer["h"], params={"start": today, "end": today, "fmt": "csv"})
    assert csv.status_code == 200 and "City Power" in csv.text
    pdf = client.get(f"/api/accounts/{customer['account']['id']}/statement", headers=customer["h"], params={"start": today, "end": today, "fmt": "pdf"})
    assert pdf.content[:4] == b"%PDF"


def test_beneficiary_crud(client):
    a, b = register_customer(client), register_customer(client)
    r = client.post("/api/beneficiaries", headers=a["h"], json={"account_number": b["account"]["account_number"], "nickname": "Friend"})
    assert r.status_code == 201
    bid = r.json()["id"]
    assert client.put(f"/api/beneficiaries/{bid}", headers=a["h"], json={"nickname": "Best friend"}).json()["nickname"] == "Best friend"
    assert client.delete(f"/api/beneficiaries/{bid}", headers=a["h"]).status_code == 200
    assert client.get("/api/beneficiaries", headers=a["h"]).json() == []
