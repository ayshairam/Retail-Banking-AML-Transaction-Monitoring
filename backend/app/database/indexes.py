"""Indexes and server-side JSON-schema validators.

Run at startup (idempotent). Validators use ``validationLevel: moderate`` so that schema
evolution does not break existing documents.
"""
from __future__ import annotations

import logging

from pymongo import ASCENDING, DESCENDING, IndexModel
from pymongo.database import Database
from pymongo.errors import CollectionInvalid, OperationFailure

from app.database import collections as C

log = logging.getLogger(__name__)

VALIDATORS: dict[str, dict] = {
    C.USERS: {
        "bsonType": "object",
        "required": ["email", "password_hash", "role", "full_name", "is_active", "created_at"],
        "properties": {
            "email": {"bsonType": "string", "pattern": "^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$"},
            "role": {"enum": ["CUSTOMER", "EMPLOYEE", "COMPLIANCE_OFFICER", "ADMIN"]},
            "is_active": {"bsonType": "bool"},
        },
    },
    C.ACCOUNTS: {
        "bsonType": "object",
        "required": ["account_number", "customer_id", "account_type", "balance", "status", "currency"],
        "properties": {
            "account_number": {"bsonType": "string", "minLength": 10},
            "balance": {"bsonType": ["double", "int", "long", "decimal"], "minimum": 0},
            "status": {"enum": ["ACTIVE", "FROZEN", "CLOSED"]},
            "account_type": {"enum": ["SAVINGS", "CURRENT"]},
        },
    },
    C.TRANSACTIONS: {
        "bsonType": "object",
        "required": ["reference", "type", "amount", "status", "customer_id", "created_at"],
        "properties": {
            "type": {"enum": ["DEPOSIT", "WITHDRAWAL", "TRANSFER", "PAYMENT"]},
            "amount": {"bsonType": ["double", "int", "long", "decimal"], "minimum": 0.01},
            "status": {"enum": ["COMPLETED", "ON_HOLD", "REJECTED", "FAILED"]},
        },
    },
    C.AML_ALERTS: {
        "bsonType": "object",
        "required": ["alert_number", "transaction_id", "customer_id", "status", "severity", "risk_score", "created_at"],
        "properties": {
            "status": {"enum": ["OPEN", "UNDER_REVIEW", "ESCALATED", "CLEARED", "CONFIRMED_SUSPICIOUS"]},
            "severity": {"enum": ["LOW", "MEDIUM", "HIGH", "CRITICAL"]},
            "risk_score": {"bsonType": ["int", "double", "long"], "minimum": 0, "maximum": 100},
        },
    },
    C.AML_CASES: {
        "bsonType": "object",
        "required": ["case_number", "title", "status", "priority", "created_at"],
        "properties": {
            "status": {"enum": ["OPEN", "INVESTIGATING", "ESCALATED", "PENDING_DECISION", "CLOSED"]},
            "priority": {"enum": ["LOW", "MEDIUM", "HIGH", "CRITICAL"]},
        },
    },
    C.AML_RULES: {
        "bsonType": "object",
        "required": ["code", "name", "rule_type", "enabled", "severity", "parameters"],
        "properties": {
            "enabled": {"bsonType": "bool"},
            "severity": {"enum": ["LOW", "MEDIUM", "HIGH", "CRITICAL"]},
            "parameters": {"bsonType": "object"},
        },
    },
}

INDEXES: dict[str, list[IndexModel]] = {
    C.USERS: [IndexModel([("email", ASCENDING)], unique=True), IndexModel([("role", ASCENDING)])],
    C.CUSTOMERS: [
        IndexModel([("customer_number", ASCENDING)], unique=True),
        IndexModel([("user_id", ASCENDING)], unique=True, sparse=True),
        IndexModel([("email", ASCENDING)]),
        IndexModel([("phone", ASCENDING)]),
        IndexModel([("risk_level", ASCENDING)]),
        IndexModel([("full_name", "text"), ("email", "text"), ("customer_number", "text")]),
    ],
    C.ACCOUNTS: [
        IndexModel([("account_number", ASCENDING)], unique=True),
        IndexModel([("customer_id", ASCENDING)]),
        IndexModel([("status", ASCENDING)]),
    ],
    C.TRANSACTIONS: [
        IndexModel([("reference", ASCENDING)], unique=True),
        IndexModel([("customer_id", ASCENDING), ("created_at", DESCENDING)]),
        IndexModel([("account_id", ASCENDING), ("created_at", DESCENDING)]),
        IndexModel([("counterparty_account_id", ASCENDING), ("created_at", DESCENDING)]),
        IndexModel([("status", ASCENDING)]),
        IndexModel([("risk.level", ASCENDING)]),
        IndexModel([("created_at", DESCENDING)]),
        IndexModel([("idempotency_key", ASCENDING)], unique=True, partialFilterExpression={"idempotency_key": {"$type": "string"}}),
    ],
    C.BENEFICIARIES: [IndexModel([("customer_id", ASCENDING), ("account_number", ASCENDING)], unique=True)],
    C.AML_RULES: [IndexModel([("code", ASCENDING)], unique=True), IndexModel([("rule_type", ASCENDING)])],
    C.AML_ALERTS: [
        IndexModel([("alert_number", ASCENDING)], unique=True),
        IndexModel([("status", ASCENDING), ("severity", ASCENDING), ("created_at", DESCENDING)]),
        IndexModel([("customer_id", ASCENDING)]),
        IndexModel([("transaction_id", ASCENDING)]),
        IndexModel([("assigned_to", ASCENDING)]),
    ],
    C.LOCATION_RISK: [IndexModel([("country", ASCENDING)], unique=True)],
    C.AUDIT_LOGS: [
        IndexModel([("created_at", DESCENDING)]),
        IndexModel([("actor_id", ASCENDING)]),
        IndexModel([("entity_type", ASCENDING), ("entity_id", ASCENDING)]),
        IndexModel([("action", ASCENDING)]),
        # one record per chain position: a forked or replayed chain is rejected by the database
        IndexModel([("seq", ASCENDING)], unique=True, partialFilterExpression={"seq": {"$exists": True}}),
    ],
    C.NOTIFICATIONS: [IndexModel([("user_id", ASCENDING), ("read", ASCENDING), ("created_at", DESCENDING)])],
    C.REVOKED_TOKENS: [IndexModel([("jti", ASCENDING)], unique=True), IndexModel([("expires_at", ASCENDING)], expireAfterSeconds=0)],
    C.PASSWORD_RESETS: [IndexModel([("token_hash", ASCENDING)], unique=True), IndexModel([("expires_at", ASCENDING)], expireAfterSeconds=0)],
    C.LOGIN_EVENTS: [IndexModel([("user_id", ASCENDING), ("created_at", DESCENDING)])],
    C.AI_REPORTS: [IndexModel([("alert_id", ASCENDING)]), IndexModel([("created_at", DESCENDING)])],
    C.AI_CHATS: [IndexModel([("user_id", ASCENDING), ("created_at", DESCENDING)])],
    C.ETL_RUNS: [IndexModel([("started_at", DESCENDING)])],
    C.IMPORTED_TRANSACTIONS: [IndexModel([("source_txn_id", ASCENDING)], unique=True), IndexModel([("etl_run_id", ASCENDING)])],
    C.ANALYTICS_DAILY: [IndexModel([("date", ASCENDING), ("source", ASCENDING)], unique=True)],
    C.ANALYTICS_CUSTOMER_MONTHLY: [IndexModel([("customer_ref", ASCENDING), ("month", ASCENDING)], unique=True)],
    C.ML_PREDICTIONS: [IndexModel([("created_at", DESCENDING)]), IndexModel([("model", ASCENDING)])],
    C.SETTINGS: [IndexModel([("key", ASCENDING)], unique=True)],
    C.SAVINGS_GOALS: [IndexModel([("customer_id", ASCENDING)])],
    C.AML_CASES: [
        IndexModel([("case_number", ASCENDING)], unique=True),
        IndexModel([("status", ASCENDING), ("priority", ASCENDING), ("created_at", DESCENDING)]),
        IndexModel([("alert_ids", ASCENDING)]),
        IndexModel([("customer_id", ASCENDING)]),
        IndexModel([("assigned_to", ASCENDING)]),
    ],
    C.USER_SESSIONS: [
        IndexModel([("jti", ASCENDING)], unique=True),
        IndexModel([("user_id", ASCENDING), ("revoked", ASCENDING)]),
        IndexModel([("expires_at", ASCENDING)], expireAfterSeconds=7 * 24 * 3600),  # keep a week of history after expiry
    ],
    "stream_signals": [IndexModel([("key", ASCENDING)], unique=True), IndexModel([("detected_at", DESCENDING)]), IndexModel([("status", ASCENDING)])],
    C.STREAM_WINDOWS: [IndexModel([("window_start", DESCENDING)], unique=True), IndexModel([("created_at", ASCENDING)], expireAfterSeconds=7 * 24 * 3600)],
}


def ensure_schema(db: Database) -> None:
    existing = set(db.list_collection_names())
    for name, schema in VALIDATORS.items():
        try:
            if name not in existing:
                db.create_collection(name, validator={"$jsonSchema": schema}, validationLevel="moderate")
            else:
                db.command("collMod", name, validator={"$jsonSchema": schema}, validationLevel="moderate")
        except (CollectionInvalid, OperationFailure) as exc:  # pragma: no cover
            log.warning("Could not apply validator to %s: %s", name, exc)
    for name, indexes in INDEXES.items():
        db[name].create_indexes(indexes)
    log.info("MongoDB indexes and validators ensured")
