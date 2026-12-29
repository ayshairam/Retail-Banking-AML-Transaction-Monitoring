from datetime import datetime

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from pymongo import DESCENDING
from pymongo.database import Database

from app.core.deps import client_ip, db_dep, get_current_user, require_permission, require_roles
from app.core.exceptions import NotFoundError
from app.core.roles import STAFF_ROLES, Role
from app.database import collections as C
from app.schemas.banking import DepositRequest, HoldDecision, PaymentRequest, TransferRequest, WithdrawalRequest
from app.services import audit_service, transaction_service
from app.services.account_service import customer_for_user
from app.utils.helpers import oid, paginate, safe_regex, serialize, utcnow

router = APIRouter(prefix="/transactions", tags=["Transactions"])
customer_only = require_roles(Role.CUSTOMER)


def _run(kind: str, body, user: dict, db: Database, request: Request, **extra):
    customer = customer_for_user(db, user)
    txn = transaction_service.execute(
        db, customer=customer, actor=user, kind=kind, account_id=oid(body.account_id, "Account"), amount=body.amount,
        description=body.description, channel=body.channel, location_city=body.location_city, location_country=body.location_country,
        idempotency_key=body.idempotency_key, ip=client_ip(request), **extra)
    return serialize(transaction_service.for_customer(txn, customer["_id"]))


@router.post("/deposit", status_code=201)
def deposit(body: DepositRequest, request: Request, user: dict = Depends(customer_only), db: Database = Depends(db_dep)):
    return _run("DEPOSIT", body, user, db, request)


@router.post("/withdraw", status_code=201)
def withdraw(body: WithdrawalRequest, request: Request, user: dict = Depends(customer_only), db: Database = Depends(db_dep)):
    return _run("WITHDRAWAL", body, user, db, request)


@router.post("/transfer", status_code=201)
def transfer(body: TransferRequest, request: Request, user: dict = Depends(customer_only), db: Database = Depends(db_dep)):
    out = _run("TRANSFER", body, user, db, request, to_account_number=body.to_account_number)
    if body.save_beneficiary:
        customer = customer_for_user(db, user)
        db[C.BENEFICIARIES].update_one(
            {"customer_id": customer["_id"], "account_number": body.to_account_number},
            {"$setOnInsert": {"nickname": body.beneficiary_nickname or body.to_account_number[-4:], "created_at": utcnow()}}, upsert=True)
    return out


@router.post("/payment", status_code=201)
def payment(body: PaymentRequest, request: Request, user: dict = Depends(customer_only), db: Database = Depends(db_dep)):
    payee = {"name": body.payee_name, "category": body.payee_category, "reference": body.payee_reference}
    return _run("PAYMENT", body, user, db, request, payee=payee)


def _filters(q, txn_type, status, account_id, date_from, date_to, min_amount, max_amount, risk_level, flagged) -> dict:
    flt: dict = {}
    if q:
        flt["$or"] = [{"reference": safe_regex(q)}, {"description": safe_regex(q)}, {"account_number": safe_regex(q)},
                      {"counterparty_account_number": safe_regex(q)}, {"payee.name": safe_regex(q)}]
    if txn_type:
        flt["type"] = {"$in": txn_type.split(",")}
    if status:
        flt["status"] = {"$in": status.split(",")}
    if date_from or date_to:
        flt["created_at"] = {k: v for k, v in (("$gte", date_from), ("$lte", date_to)) if v}
    if min_amount is not None or max_amount is not None:
        flt["amount"] = {k: v for k, v in (("$gte", min_amount), ("$lte", max_amount)) if v is not None}
    if risk_level:
        flt["risk.level"] = {"$in": risk_level.split(",")}
    if flagged is not None:
        flt["is_flagged"] = flagged
    return flt


SORTS = {"newest": [("created_at", DESCENDING)], "oldest": [("created_at", 1)], "amount_desc": [("amount", DESCENDING)],
         "amount_asc": [("amount", 1)], "risk_desc": [("risk.score", DESCENDING), ("created_at", DESCENDING)]}


@router.get("")
def list_transactions(
    q: str | None = None, txn_type: str | None = Query(None, alias="type"), status: str | None = None, account_id: str | None = None,
    customer_id: str | None = None, date_from: datetime | None = None, date_to: datetime | None = None,
    min_amount: float | None = Query(None, ge=0), max_amount: float | None = Query(None, ge=0), risk_level: str | None = None,
    flagged: bool | None = None, sort: str = "newest", page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
    user: dict = Depends(get_current_user), db: Database = Depends(db_dep),
):
    staff = user["role"] in STAFF_ROLES
    flt = _filters(q, txn_type, status, None, date_from, date_to, min_amount, max_amount, risk_level if staff else None, flagged if staff else None)
    if staff:
        if account_id:
            a = oid(account_id, "Account")
            flt = {"$and": [flt, {"$or": [{"account_id": a}, {"counterparty_account_id": a}]}]}
        if customer_id:
            flt = {"$and": [flt, {"customer_id": oid(customer_id, "Customer")}]}
        proj = {"risk.ml.features": 0}
    else:
        customer = customer_for_user(db, user)
        acc_ids = [a["_id"] for a in db[C.ACCOUNTS].find({"customer_id": customer["_id"]}, {"_id": 1})]
        if account_id:
            a = oid(account_id, "Account")
            if a not in acc_ids:
                raise NotFoundError("Account not found.")
            acc_ids = [a]
        own = {"$or": [{"account_id": {"$in": acc_ids}}, {"counterparty_account_id": {"$in": acc_ids}, "status": "COMPLETED"}]}
        flt = {"$and": [flt, own]}
        proj = None
    total = db[C.TRANSACTIONS].count_documents(flt)
    items = list(db[C.TRANSACTIONS].find(flt, proj).sort(SORTS.get(sort, SORTS["newest"])).skip((page - 1) * page_size).limit(page_size))
    if not staff:
        items = [transaction_service.for_customer(t, customer["_id"]) for t in items]
    return {"items": serialize(items), **paginate(page, page_size, total)}


@router.get("/export")
def export_csv(q: str | None = None, txn_type: str | None = Query(None, alias="type"), status: str | None = None,
               date_from: datetime | None = None, date_to: datetime | None = None, risk_level: str | None = None, flagged: bool | None = None,
               user: dict = Depends(require_permission("transactions:read_all")), db: Database = Depends(db_dep)):
    import csv
    import io
    flt = _filters(q, txn_type, status, None, date_from, date_to, None, None, risk_level, flagged)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["reference", "created_at", "type", "status", "amount", "account", "counterparty", "country", "channel", "risk_score", "risk_level", "flagged"])
    for t in db[C.TRANSACTIONS].find(flt).sort("created_at", -1).limit(10000):
        w.writerow([t["reference"], t["created_at"].isoformat(), t["type"], t["status"], t["amount"], t["account_number"],
                    t.get("counterparty_account_number") or (t.get("payee") or {}).get("name", ""), t.get("location_country"), t.get("channel"),
                    t["risk"]["score"], t["risk"]["level"], t.get("is_flagged", False)])
    audit_service.record(db, action="TRANSACTIONS_EXPORTED", actor=user, entity_type="transaction", details={"filters": {"q": q, "type": txn_type}})
    return Response(buf.getvalue(), media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="transactions.csv"'})


@router.get("/{txn_id}")
def get_transaction(txn_id: str, user: dict = Depends(get_current_user), db: Database = Depends(db_dep)):
    t = db[C.TRANSACTIONS].find_one({"_id": oid(txn_id, "Transaction")})
    if not t:
        raise NotFoundError("Transaction not found.")
    if user["role"] in STAFF_ROLES:
        alert = db[C.AML_ALERTS].find_one({"transaction_id": t["_id"]}, {"alert_number": 1, "status": 1, "severity": 1})
        out = serialize(t)
        out["alert"] = serialize(alert)
        return out
    customer = customer_for_user(db, user)
    acc_ids = [a["_id"] for a in db[C.ACCOUNTS].find({"customer_id": customer["_id"]}, {"_id": 1})]
    if t["account_id"] not in acc_ids and not (t.get("counterparty_account_id") in acc_ids and t["status"] == "COMPLETED"):
        raise NotFoundError("Transaction not found.")
    return serialize(transaction_service.for_customer(t, customer["_id"]))


@router.post("/{txn_id}/hold-decision")
def hold_decision(txn_id: str, body: HoldDecision, request: Request, user: dict = Depends(require_permission("transactions:release_hold")),
                  db: Database = Depends(db_dep)):
    return serialize(transaction_service.decide_hold(db, oid(txn_id, "Transaction"), body.decision, body.reason, user, client_ip(request)))
