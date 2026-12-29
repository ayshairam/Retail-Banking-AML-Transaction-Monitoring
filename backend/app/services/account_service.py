"""Account creation, lookup and ownership checks."""
from __future__ import annotations

from pymongo.database import Database

from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.roles import Role
from app.database import collections as C
from app.utils.helpers import next_sequence, oid, utcnow

BANK_PREFIX = "7310"


def create_account(db: Database, customer: dict, account_type: str, *, opening_balance: float = 0.0, created_at=None) -> dict:
    seq = next_sequence(db, "account_number")
    now = created_at or utcnow()
    acc = {
        "account_number": f"{BANK_PREFIX}{seq:08d}",
        "customer_id": customer["_id"],
        "account_type": account_type,
        "currency": "INR",
        "balance": float(opening_balance),
        "status": "ACTIVE",
        "ifsc": "SNTL0000101",
        "branch": "CBA Digital Branch",
        "interest_rate": 3.5 if account_type == "SAVINGS" else 0.0,
        "created_at": now,
        "updated_at": now,
        "last_activity_at": None,
        "is_synthetic": customer.get("is_synthetic", False),
    }
    acc["_id"] = db[C.ACCOUNTS].insert_one(acc).inserted_id
    return acc


def customer_for_user(db: Database, user: dict) -> dict:
    cust = db[C.CUSTOMERS].find_one({"user_id": user["_id"]})
    if not cust:
        raise NotFoundError("Customer profile not found.")
    return cust


def get_account_for_actor(db: Database, account_id: str, user: dict) -> dict:
    acc = db[C.ACCOUNTS].find_one({"_id": oid(account_id, "Account")})
    if not acc:
        raise NotFoundError("Account not found.")
    if user["role"] == Role.CUSTOMER:
        cust = customer_for_user(db, user)
        if acc["customer_id"] != cust["_id"]:
            # Do not reveal that the account exists.
            raise NotFoundError("Account not found.")
    return acc


def assert_owner(acc: dict, customer: dict) -> None:
    if acc["customer_id"] != customer["_id"]:
        raise ForbiddenError("You can only operate on your own accounts.")
