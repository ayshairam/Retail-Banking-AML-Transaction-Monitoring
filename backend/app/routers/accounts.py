from datetime import date, datetime, time, timezone

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from pymongo.database import Database

from app.core.deps import client_ip, db_dep, get_current_user, require_permission, require_roles
from app.core.exceptions import BusinessRuleError
from app.core.roles import Role
from app.database import collections as C
from app.schemas.banking import AccountStatusUpdate, OpenAccountRequest
from app.services import audit_service, customer_service, statement_service
from app.services.account_service import create_account, customer_for_user, get_account_for_actor
from app.utils.helpers import serialize

router = APIRouter(prefix="/accounts", tags=["Accounts"])


@router.get("")
def my_accounts(user: dict = Depends(require_roles(Role.CUSTOMER)), db: Database = Depends(db_dep)):
    c = customer_for_user(db, user)
    return serialize(list(db[C.ACCOUNTS].find({"customer_id": c["_id"]}).sort("created_at", 1)))


@router.post("", status_code=201)
def open_account(body: OpenAccountRequest, request: Request, user: dict = Depends(require_roles(Role.CUSTOMER)), db: Database = Depends(db_dep)):
    c = customer_for_user(db, user)
    if db[C.ACCOUNTS].count_documents({"customer_id": c["_id"], "status": {"$ne": "CLOSED"}}) >= 4:
        raise BusinessRuleError("A customer can hold at most 4 accounts.")
    acc = create_account(db, c, body.account_type)
    audit_service.record(db, action="ACCOUNT_OPENED", actor=user, entity_type="account", entity_id=acc["_id"], ip=client_ip(request),
                         details={"account_number": acc["account_number"], "type": body.account_type})
    return serialize(acc)


@router.get("/{account_id}")
def account_detail(account_id: str, user: dict = Depends(get_current_user), db: Database = Depends(db_dep)):
    acc = get_account_for_actor(db, account_id, user)
    stats = list(db[C.TRANSACTIONS].aggregate([
        {"$match": {"status": "COMPLETED", "$or": [{"account_id": acc["_id"]}, {"counterparty_account_id": acc["_id"]}]}},
        {"$project": {"amount": 1, "credit": {"$or": [{"$eq": ["$type", "DEPOSIT"]}, {"$eq": ["$counterparty_account_id", acc["_id"]]}]}}},
        {"$group": {"_id": None, "credits": {"$sum": {"$cond": ["$credit", "$amount", 0]}}, "debits": {"$sum": {"$cond": ["$credit", 0, "$amount"]}},
                    "n": {"$sum": 1}}}]))
    s = stats[0] if stats else {"credits": 0, "debits": 0, "n": 0}
    out = serialize(acc)
    out["available_balance"] = round(acc["balance"] - acc.get("held_amount", 0), 2)
    holder = db[C.CUSTOMERS].find_one({"_id": acc["customer_id"]}, {"full_name": 1, "customer_number": 1})
    out["holder_name"] = holder.get("full_name") if holder else None
    out["customer_number"] = holder.get("customer_number") if holder else None
    out["summary"] = {"total_credits": round(s["credits"], 2), "total_debits": round(s["debits"], 2), "transaction_count": s["n"]}
    return out


@router.get("/{account_id}/statement")
def statement(account_id: str, start: date = Query(...), end: date = Query(...), fmt: str = Query("pdf", pattern="^(pdf|csv)$"),
              user: dict = Depends(get_current_user), db: Database = Depends(db_dep)):
    if end < start:
        raise BusinessRuleError("End date must be on or after the start date.")
    if (end - start).days > 366:
        raise BusinessRuleError("Statements can cover at most one year.")
    acc = get_account_for_actor(db, account_id, user)
    s = datetime.combine(start, time.min, tzinfo=timezone.utc)
    e = datetime.combine(end, time.max, tzinfo=timezone.utc)
    cust = db[C.CUSTOMERS].find_one({"_id": acc["customer_id"]})
    name = f"statement_{acc['account_number']}_{start:%Y%m%d}_{end:%Y%m%d}.{fmt}"
    audit_service.record(db, action="STATEMENT_DOWNLOADED", actor=user, entity_type="account", entity_id=acc["_id"], details={"format": fmt})
    if fmt == "csv":
        return Response(statement_service.csv_statement(db, acc, s, e), media_type="text/csv",
                        headers={"Content-Disposition": f'attachment; filename="{name}"'})
    return Response(statement_service.pdf_statement(db, acc, cust, s, e), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.put("/{account_id}/status")
def set_status(account_id: str, body: AccountStatusUpdate, user: dict = Depends(require_permission("accounts:freeze")), db: Database = Depends(db_dep)):
    return customer_service.set_account_status(db, account_id, body.status, body.reason, user)
