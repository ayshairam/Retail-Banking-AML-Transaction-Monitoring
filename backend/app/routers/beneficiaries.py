from fastapi import APIRouter, Depends
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.core.deps import db_dep, require_roles
from app.core.exceptions import BusinessRuleError, ConflictError, NotFoundError
from app.core.roles import Role
from app.database import collections as C
from app.schemas.banking import BeneficiaryCreate
from app.schemas.common import StrictModel
from app.services.account_service import customer_for_user
from app.utils.helpers import oid, serialize, utcnow

router = APIRouter(prefix="/beneficiaries", tags=["Beneficiaries"])
customer_only = require_roles(Role.CUSTOMER)


class NicknameUpdate(StrictModel):
    nickname: str


@router.get("")
def list_beneficiaries(user: dict = Depends(customer_only), db: Database = Depends(db_dep)):
    c = customer_for_user(db, user)
    items = list(db[C.BENEFICIARIES].find({"customer_id": c["_id"]}).sort("nickname", 1))
    for b in items:
        acc = db[C.ACCOUNTS].find_one({"account_number": b["account_number"]}, {"customer_id": 1})
        owner = db[C.CUSTOMERS].find_one({"_id": acc["customer_id"]}, {"full_name": 1}) if acc else None
        b["holder_name"] = owner["full_name"] if owner else None
    return serialize(items)


@router.post("", status_code=201)
def add_beneficiary(body: BeneficiaryCreate, user: dict = Depends(customer_only), db: Database = Depends(db_dep)):
    c = customer_for_user(db, user)
    acc = db[C.ACCOUNTS].find_one({"account_number": body.account_number})
    if not acc:
        raise BusinessRuleError("No CBA account exists with this number.", code="BENEFICIARY_NOT_FOUND")
    if acc["customer_id"] == c["_id"]:
        raise BusinessRuleError("Your own accounts don't need to be added as beneficiaries.")
    try:
        doc = {"customer_id": c["_id"], "account_number": body.account_number, "nickname": body.nickname, "created_at": utcnow()}
        doc["_id"] = db[C.BENEFICIARIES].insert_one(doc).inserted_id
    except DuplicateKeyError as exc:
        raise ConflictError("This beneficiary already exists.") from exc
    return serialize(doc)


@router.put("/{beneficiary_id}")
def rename_beneficiary(beneficiary_id: str, body: NicknameUpdate, user: dict = Depends(customer_only), db: Database = Depends(db_dep)):
    c = customer_for_user(db, user)
    if not 1 <= len(body.nickname) <= 50:
        raise BusinessRuleError("Nickname must be 1-50 characters.")
    res = db[C.BENEFICIARIES].find_one_and_update({"_id": oid(beneficiary_id, "Beneficiary"), "customer_id": c["_id"]},
                                                  {"$set": {"nickname": body.nickname}}, return_document=True)
    if not res:
        raise NotFoundError("Beneficiary not found.")
    return serialize(res)


@router.delete("/{beneficiary_id}")
def delete_beneficiary(beneficiary_id: str, user: dict = Depends(customer_only), db: Database = Depends(db_dep)):
    c = customer_for_user(db, user)
    res = db[C.BENEFICIARIES].delete_one({"_id": oid(beneficiary_id, "Beneficiary"), "customer_id": c["_id"]})
    if not res.deleted_count:
        raise NotFoundError("Beneficiary not found.")
    return {"message": "Beneficiary removed."}
