"""Transaction processing: validation -> AML evaluation -> atomic posting -> alerting -> audit.

Customer transaction -> processing -> AML rules -> risk score -> ML prediction
-> alert generation -> (optional hold) -> notifications -> audit trail.

Customers never see AML risk details on their own transactions (avoids "tipping off").
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta

from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.database import Database

from app.core.config import get_settings
from app.core.exceptions import BusinessRuleError, NotFoundError
from app.core.roles import COMPLIANCE_ROLES, Role
from app.database import collections as C
from app.database.mongo import transaction_session
from app.services import audit_service, notification_service
from app.services.aml import engine
from app.services.rules_text import alert_summary
from app.utils.helpers import money, next_sequence, utcnow

log = logging.getLogger(__name__)

CREDIT_TYPES = {"DEPOSIT"}


def _available(acc: dict) -> float:
    return money(acc["balance"] - acc.get("held_amount", 0.0))


def _day_total(db: Database, account_id: ObjectId, types: list[str], at: datetime) -> float:
    start = at.replace(hour=0, minute=0, second=0, microsecond=0)
    res = list(db[C.TRANSACTIONS].aggregate([
        {"$match": {"account_id": account_id, "type": {"$in": types}, "status": {"$in": ["COMPLETED", "ON_HOLD"]},
                    "created_at": {"$gte": start, "$lt": start + timedelta(days=1)}}},
        {"$group": {"_id": None, "t": {"$sum": "$amount"}}}]))
    return float(res[0]["t"]) if res else 0.0


def _reference(db: Database, at: datetime) -> str:
    return f"TXN{at:%Y%m%d}{next_sequence(db, 'txn_ref'):07d}"


def execute(
    db: Database,
    *,
    customer: dict,
    actor: dict,
    kind: str,
    account_id: ObjectId,
    amount: float,
    description: str | None = None,
    channel: str = "WEB",
    location_city: str | None = None,
    location_country: str = "IN",
    to_account_number: str | None = None,
    payee: dict | None = None,
    idempotency_key: str | None = None,
    occurred_at: datetime | None = None,
    ip: str | None = None,
    is_synthetic: bool = False,
) -> dict:
    s = get_settings()
    now = occurred_at or utcnow()
    amount = money(amount)

    if idempotency_key:
        existing = db[C.TRANSACTIONS].find_one({"idempotency_key": idempotency_key, "customer_id": customer["_id"]})
        if existing:
            return existing

    account = db[C.ACCOUNTS].find_one({"_id": account_id, "customer_id": customer["_id"]})
    if not account:
        raise NotFoundError("Account not found.")
    if account["status"] != "ACTIVE":
        raise BusinessRuleError(f"This account is {account['status'].lower()}. Contact the bank for assistance.", code="ACCOUNT_NOT_ACTIVE")

    counterparty = None
    if kind == "TRANSFER":
        counterparty = db[C.ACCOUNTS].find_one({"account_number": to_account_number})
        if not counterparty:
            raise BusinessRuleError("Beneficiary account number was not found at CBA.", code="BENEFICIARY_NOT_FOUND")
        if counterparty["_id"] == account["_id"]:
            raise BusinessRuleError("You cannot transfer to the same account.", code="SAME_ACCOUNT")
        if counterparty["status"] != "ACTIVE":
            raise BusinessRuleError("The beneficiary account cannot receive funds right now.", code="BENEFICIARY_NOT_ACTIVE")

    if kind != "DEPOSIT":
        if _available(account) < amount:
            raise BusinessRuleError(f"Insufficient available balance. Available: ₹{_available(account):,.2f}", code="INSUFFICIENT_FUNDS")
        if kind == "WITHDRAWAL" and _day_total(db, account["_id"], ["WITHDRAWAL"], now) + amount > s.daily_withdrawal_limit:
            raise BusinessRuleError(f"Daily withdrawal limit of ₹{s.daily_withdrawal_limit:,.0f} would be exceeded.", code="DAILY_LIMIT")
        if kind in ("TRANSFER", "PAYMENT") and _day_total(db, account["_id"], ["TRANSFER", "PAYMENT"], now) + amount > s.daily_transfer_limit:
            raise BusinessRuleError(f"Daily transfer/payment limit of ₹{s.daily_transfer_limit:,.0f} would be exceeded.", code="DAILY_LIMIT")

    txn = {
        "reference": _reference(db, now),
        "type": kind,
        "amount": amount,
        "currency": "INR",
        "customer_id": customer["_id"],
        "account_id": account["_id"],
        "account_number": account["account_number"],
        "counterparty_account_id": counterparty["_id"] if counterparty else None,
        "counterparty_account_number": counterparty["account_number"] if counterparty else None,
        "counterparty_customer_id": counterparty["customer_id"] if counterparty else None,
        "payee": payee,
        "description": description or kind.title(),
        "channel": channel,
        "location_city": location_city,
        "location_country": location_country,
        "initiated_by": actor["_id"],
        "ip": ip,
        "idempotency_key": idempotency_key,
        "created_at": now,
        "is_synthetic": is_synthetic,
    }

    # ---------------- AML evaluation (before funds move) ----------------
    ctx = engine.build_context(db, txn, customer, account)
    result = engine.evaluate(db, ctx)
    txn["risk"] = {
        "score": result["risk"]["score"], "level": result["risk"]["level"], "breakdown": result["risk"]["breakdown"],
        "inputs": result["risk"]["inputs"],
        "triggered_rules": [{k: v for k, v in r.items() if k != "rule_id"} | {"rule_id": r["rule_id"]} for r in result["triggered_rules"]],
        "ml": {k: v for k, v in result["ml"].items()},
        "alert_reasons": result["alert_reasons"],
        "evaluated_at": utcnow(),
    }
    txn["is_flagged"] = result["alert"]
    txn["status"] = "ON_HOLD" if result["hold"] else "COMPLETED"

    with transaction_session() as session:
        if txn["status"] == "COMPLETED":
            _post(db, txn, account, counterparty, session)
        else:
            if kind != "DEPOSIT":
                upd = db[C.ACCOUNTS].find_one_and_update(
                    {"_id": account["_id"], "$expr": {"$gte": [{"$subtract": ["$balance", {"$ifNull": ["$held_amount", 0]}]}, amount]}},
                    {"$inc": {"held_amount": amount}, "$set": {"updated_at": utcnow()}}, session=session, return_document=ReturnDocument.AFTER)
                if not upd:
                    raise BusinessRuleError("Insufficient available balance.", code="INSUFFICIENT_FUNDS")
            txn["hold"] = {"reason": f"Risk score {result['risk']['score']} reached the review threshold.", "since": now}
        txn["_id"] = db[C.TRANSACTIONS].insert_one(txn, session=session).inserted_id

        alert = None
        if result["alert"]:
            alert = _create_alert(db, txn, customer, account, result, session)
            txn["alert_id"] = alert["_id"]
            db[C.TRANSACTIONS].update_one({"_id": txn["_id"]}, {"$set": {"alert_id": alert["_id"]}}, session=session)

        audit_service.record(db, action=f"TRANSACTION_{txn['status']}", actor=actor, entity_type="transaction", entity_id=txn["_id"], ip=ip,
                             details={"reference": txn["reference"], "type": kind, "amount": amount, "risk_score": txn["risk"]["score"],
                                      "alert": alert["alert_number"] if alert else None}, session=session)

    _notify_after(db, txn, customer, counterparty, alert)
    return txn


def _post(db: Database, txn: dict, account: dict, counterparty: dict | None, session) -> None:
    """Move funds atomically. Guarded updates also protect standalone (non-replica-set) servers."""
    amt, now = txn["amount"], txn["created_at"]
    stamp = {"updated_at": utcnow(), "last_activity_at": now}
    if txn["type"] in CREDIT_TYPES:
        acc = db[C.ACCOUNTS].find_one_and_update({"_id": account["_id"]}, {"$inc": {"balance": amt}, "$set": stamp},
                                                 session=session, return_document=ReturnDocument.AFTER)
    else:
        acc = db[C.ACCOUNTS].find_one_and_update(
            {"_id": account["_id"], "status": "ACTIVE",
             "$expr": {"$gte": [{"$subtract": ["$balance", {"$ifNull": ["$held_amount", 0]}]}, amt]}},
            {"$inc": {"balance": -amt}, "$set": stamp}, session=session, return_document=ReturnDocument.AFTER)
        if not acc:
            raise BusinessRuleError("Insufficient available balance.", code="INSUFFICIENT_FUNDS")
    txn["balance_after"] = money(acc["balance"])
    if counterparty is not None:
        cp = db[C.ACCOUNTS].find_one_and_update({"_id": counterparty["_id"], "status": "ACTIVE"},
                                                {"$inc": {"balance": amt}, "$set": stamp}, session=session, return_document=ReturnDocument.AFTER)
        if not cp:
            if session is None:  # compensate on standalone servers
                db[C.ACCOUNTS].update_one({"_id": account["_id"]}, {"$inc": {"balance": amt}})
            raise BusinessRuleError("The beneficiary account cannot receive funds right now.", code="BENEFICIARY_NOT_ACTIVE")
        txn["counterparty_balance_after"] = money(cp["balance"])
    txn["posted_at"] = utcnow()


def _create_alert(db: Database, txn: dict, customer: dict, account: dict, result: dict, session) -> dict:
    sev = result["severity"]
    created = txn["created_at"]
    alert = {
        "alert_number": f"ALT-{next_sequence(db, 'alert_number', session=session):06d}",
        "transaction_id": txn["_id"],
        "transaction_reference": txn["reference"],
        "customer_id": customer["_id"],
        "customer_name": customer["full_name"],
        "customer_number": customer["customer_number"],
        "account_id": account["_id"],
        "account_number": account["account_number"],
        "amount": txn["amount"],
        "transaction_type": txn["type"],
        "status": "OPEN",
        "severity": sev,
        "risk_score": txn["risk"]["score"],
        "risk_level": txn["risk"]["level"],
        "risk_breakdown": txn["risk"]["breakdown"],
        "triggered_rules": txn["risk"]["triggered_rules"],
        "alert_reasons": result["alert_reasons"],
        "ml": {k: v for k, v in result["ml"].items() if k != "features"},
        "summary": alert_summary(txn, result),
        "transaction_on_hold": txn["status"] == "ON_HOLD",
        "assigned_to": None,
        "assigned_to_name": None,
        "comments": [],
        "history": [{"at": utcnow(), "by": "system", "action": "CREATED", "note": "Alert generated by the AML engine."}],
        "sla_due_at": created + (timedelta(hours=48) if sev in ("HIGH", "CRITICAL") else timedelta(days=7)),
        "created_at": created,
        "updated_at": utcnow(),
        "is_synthetic": txn.get("is_synthetic", False),
    }
    alert["_id"] = db[C.AML_ALERTS].insert_one(alert, session=session).inserted_id
    return alert


def _notify_after(db: Database, txn: dict, customer: dict, counterparty: dict | None, alert: dict | None) -> None:
    if txn.get("is_synthetic"):
        # Bulk demo seeding: only alert-level notifications for staff, not per-transaction spam.
        if alert and alert["severity"] in ("CRITICAL",):
            notification_service.notify_roles(db, [r.value for r in COMPLIANCE_ROLES], title=f"{alert['severity']} AML alert {alert['alert_number']}",
                                              body=alert["summary"][:180], category="AML_ALERT", link=f"/compliance/alerts/{alert['_id']}")
        return
    amt = f"₹{txn['amount']:,.2f}"
    if txn["status"] == "ON_HOLD":
        notification_service.notify(db, customer["user_id"], title="Transaction under review",
                                    body=f"Your {txn['type'].lower()} of {amt} ({txn['reference']}) is pending a routine review. We'll notify you once it's processed.",
                                    category="TRANSACTION", link=f"/app/transactions/{txn['_id']}")
    else:
        notification_service.notify(db, customer["user_id"], title=f"{txn['type'].title()} successful",
                                    body=f"{amt} {txn['type'].lower()} completed. Ref {txn['reference']}.", category="TRANSACTION",
                                    link=f"/app/transactions/{txn['_id']}")
        if counterparty is not None:
            cp_cust = db[C.CUSTOMERS].find_one({"_id": counterparty["customer_id"]}, {"user_id": 1})
            if cp_cust and cp_cust.get("user_id"):
                notification_service.notify(db, cp_cust["user_id"], title="Money received",
                                            body=f"{amt} credited to account ending {counterparty['account_number'][-4:]} from {customer['full_name']}.",
                                            category="TRANSACTION")
    if alert:
        notification_service.notify_roles(db, [Role.EMPLOYEE.value, *[r.value for r in COMPLIANCE_ROLES]],
                                          title=f"{alert['severity']} AML alert {alert['alert_number']}",
                                          body=alert["summary"][:180], category="AML_ALERT", link=f"/compliance/alerts/{alert['_id']}")


def decide_hold(db: Database, txn_id: ObjectId, decision: str, reason: str, actor: dict, ip: str | None = None) -> dict:
    txn = db[C.TRANSACTIONS].find_one({"_id": txn_id})
    if not txn:
        raise NotFoundError("Transaction not found.")
    if txn["status"] != "ON_HOLD":
        raise BusinessRuleError("Only transactions on hold can be released or rejected.", code="NOT_ON_HOLD")
    account = db[C.ACCOUNTS].find_one({"_id": txn["account_id"]})
    cp = db[C.ACCOUNTS].find_one({"_id": txn["counterparty_account_id"]}) if txn.get("counterparty_account_id") else None
    debit = txn["type"] != "DEPOSIT"
    with transaction_session() as session:
        if debit:  # release the reservation first
            db[C.ACCOUNTS].update_one({"_id": account["_id"]}, {"$inc": {"held_amount": -txn["amount"]}}, session=session)
            account = db[C.ACCOUNTS].find_one({"_id": account["_id"]}, session=session)
        update = {"hold.decided_at": utcnow(), "hold.decided_by": actor["email"], "hold.decision": decision, "hold.decision_reason": reason}
        if decision == "RELEASE":
            if account["status"] != "ACTIVE":
                raise BusinessRuleError("Account is not active; unfreeze it before releasing the transaction.", code="ACCOUNT_NOT_ACTIVE")
            _post(db, txn, account, cp, session)
            update |= {"status": "COMPLETED", "balance_after": txn["balance_after"], "posted_at": txn["posted_at"]}
            if cp is not None:
                update["counterparty_balance_after"] = txn["counterparty_balance_after"]
        else:
            update["status"] = "REJECTED"
        db[C.TRANSACTIONS].update_one({"_id": txn["_id"]}, {"$set": update}, session=session)
        if txn.get("alert_id"):
            db[C.AML_ALERTS].update_one({"_id": txn["alert_id"]}, {
                "$set": {"transaction_on_hold": False, "updated_at": utcnow()},
                "$push": {"history": {"at": utcnow(), "by": actor["email"], "action": "TRANSACTION_RELEASED" if decision == "RELEASE" else "TRANSACTION_REJECTED",
                                      "note": reason}}}, session=session)
        audit_service.record(db, action=f"HOLD_{decision}", actor=actor, entity_type="transaction", entity_id=txn["_id"], ip=ip,
                             details={"reference": txn["reference"], "reason": reason}, session=session)
    cust = db[C.CUSTOMERS].find_one({"_id": txn["customer_id"]})
    if cust and cust.get("user_id"):
        if decision == "RELEASE":
            notification_service.notify(db, cust["user_id"], title="Transaction processed",
                                        body=f"Your transaction {txn['reference']} has been processed.", category="TRANSACTION",
                                        link=f"/app/transactions/{txn['_id']}")
        else:
            notification_service.notify(db, cust["user_id"], title="Transaction not processed",
                                        body=f"Your transaction {txn['reference']} could not be processed. Please contact the bank.",
                                        category="TRANSACTION", link=f"/app/transactions/{txn['_id']}")
    return db[C.TRANSACTIONS].find_one({"_id": txn["_id"]})


CUSTOMER_HIDDEN_FIELDS = ("risk", "is_flagged", "alert_id", "ip", "initiated_by", "hold")


def for_customer(txn: dict, viewer_customer_id: ObjectId) -> dict:
    """Customer-facing view: strips AML internals and shows the right direction for transfers."""
    out = {k: v for k, v in txn.items() if k not in CUSTOMER_HIDDEN_FIELDS}
    incoming = txn.get("counterparty_customer_id") == viewer_customer_id and txn["customer_id"] != viewer_customer_id
    out["direction"] = "CREDIT" if txn["type"] == "DEPOSIT" or incoming else "DEBIT"
    if incoming:
        out["balance_after"] = txn.get("counterparty_balance_after")
    if txn["status"] == "ON_HOLD":
        out["status_message"] = "Pending review. Most reviews complete within 1 business day."
    return out
