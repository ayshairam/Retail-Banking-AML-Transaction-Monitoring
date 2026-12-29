"""Test fixtures.

Tests run against a real MongoDB (single-node replica set, needed for multi-document
transactions) using a dedicated database that is dropped before the session.
Set MONGODB_URI if Mongo is not on localhost.
"""
import os
import secrets
import uuid

os.environ["MONGODB_DB"] = os.environ.get("TEST_MONGODB_DB", "sentinelbank_test")
os.environ.setdefault("MONGODB_URI", "mongodb://127.0.0.1:27017/?directConnection=true")
os.environ["JWT_SECRET"] = secrets.token_urlsafe(48)
os.environ["ENVIRONMENT"] = "test"
os.environ["OLLAMA_BASE_URL"] = "http://127.0.0.1:9"  # nothing listens here: AI must report unavailable
os.environ["S3_BUCKET"] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core import rate_limit  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.database import collections as C  # noqa: E402
from app.database.mongo import get_client, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.utils.helpers import utcnow  # noqa: E402

PASSWORD = "Test@Password123"


@pytest.fixture(scope="session")
def client():
    get_client().drop_database(os.environ["MONGODB_DB"])
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def _reset_rate_limit():
    rate_limit.reset()


@pytest.fixture(scope="session")
def db(client):
    return get_db()


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def login(client, email: str, password: str = PASSWORD) -> str:
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def register_customer(client, income: float = 1_200_000, **over) -> dict:
    email = over.pop("email", f"cust-{uuid.uuid4().hex[:10]}@test.sentinelbank")
    body = {"full_name": "Test Customer", "email": email, "phone": "9876543210", "date_of_birth": "1990-05-01",
            "address": "12 Test Street", "city": "Pune", "occupation": "Engineer", "annual_income": income,
            "account_type": "SAVINGS", "password": PASSWORD, **over}
    r = client.post("/api/auth/register", json=body)
    assert r.status_code == 201, r.text
    token = login(client, email)
    acc = client.get("/api/accounts", headers=auth(token)).json()[0]
    return {"email": email, "token": token, "account": acc, "h": auth(token)}


def make_staff(db, role: str) -> str:
    email = f"{role.lower()}-{uuid.uuid4().hex[:8]}@test.sentinelbank"
    db[C.USERS].insert_one({"email": email, "full_name": f"Test {role.title()}", "role": role, "password_hash": hash_password(PASSWORD),
                            "is_active": True, "failed_logins": 0, "created_at": utcnow(), "password_changed_at": utcnow()})
    return email


@pytest.fixture
def customer(client):
    return register_customer(client)


@pytest.fixture
def officer(client, db):
    return auth(login(client, make_staff(db, "COMPLIANCE_OFFICER")))


@pytest.fixture
def employee(client, db):
    return auth(login(client, make_staff(db, "EMPLOYEE")))


@pytest.fixture
def admin(client, db):
    return auth(login(client, make_staff(db, "ADMIN")))


def deposit(client, c, amount, **extra):
    return client.post("/api/transactions/deposit", headers=c["h"], json={"account_id": c["account"]["id"], "amount": amount, **extra})
