"""Administration: staff users, system settings, audit log."""
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError
from pydantic import EmailStr, Field, field_validator

from app.core.deps import db_dep, get_current_user, require_permission
from app.core.exceptions import BusinessRuleError, ConflictError, NotFoundError
from app.core.security import hash_password
from app.database import collections as C
from app.schemas.aml import SettingsUpdate
from app.schemas.auth import validate_password_strength
from app.schemas.common import StrictModel
from app.services import audit_service, settings_service
from app.utils.helpers import oid, paginate, safe_regex, serialize, utcnow

router = APIRouter(tags=["Administration"])


class StaffCreate(StrictModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    role: str = Field(pattern="^(EMPLOYEE|COMPLIANCE_OFFICER|ADMIN)$")
    password: str
    _pw = field_validator("password")(classmethod(lambda cls, v: validate_password_strength(v)))


class UserUpdate(StrictModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=100)
    role: str | None = Field(default=None, pattern="^(EMPLOYEE|COMPLIANCE_OFFICER|ADMIN)$")
    is_active: bool | None = None


@router.get("/users")
def list_users(q: str | None = None, role: str | None = None, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
               user: dict = Depends(require_permission("users:manage")), db: Database = Depends(db_dep)):
    flt: dict = {}
    if q:
        flt["$or"] = [{"email": safe_regex(q)}, {"full_name": safe_regex(q)}]
    if role:
        flt["role"] = {"$in": role.split(",")}
    total = db[C.USERS].count_documents(flt)
    items = list(db[C.USERS].find(flt, {"password_hash": 0}).sort("created_at", -1).skip((page - 1) * page_size).limit(page_size))
    return {"items": serialize(items), **paginate(page, page_size, total)}


@router.post("/users", status_code=201)
def create_staff(body: StaffCreate, user: dict = Depends(require_permission("users:manage")), db: Database = Depends(db_dep)):
    doc = {"email": body.email.lower(), "full_name": body.full_name, "role": body.role, "password_hash": hash_password(body.password),
           "is_active": True, "failed_logins": 0, "created_at": utcnow(), "password_changed_at": utcnow(), "created_by": user["email"]}
    try:
        doc["_id"] = db[C.USERS].insert_one(doc).inserted_id
    except DuplicateKeyError as exc:
        raise ConflictError("A user with this email already exists.") from exc
    audit_service.record(db, action="USER_CREATED", actor=user, entity_type="user", entity_id=doc["_id"], details={"email": doc["email"], "role": body.role})
    return serialize(doc)


@router.put("/users/{user_id}")
def update_user(user_id: str, body: UserUpdate, user: dict = Depends(require_permission("users:manage")), db: Database = Depends(db_dep)):
    target = db[C.USERS].find_one({"_id": oid(user_id, "User")})
    if not target:
        raise NotFoundError("User not found.")
    changes = body.model_dump(exclude_none=True)
    if target["role"] == "CUSTOMER" and "role" in changes:
        raise BusinessRuleError("Customer accounts cannot be converted to staff accounts.")
    if target["_id"] == user["_id"] and (changes.get("is_active") is False or changes.get("role", "ADMIN") != "ADMIN"):
        raise BusinessRuleError("You cannot deactivate or demote your own administrator account.")
    if not changes:
        raise BusinessRuleError("No changes to save.")
    bump = {"$inc": {"token_version": 1}} if ("role" in changes and changes["role"] != target["role"]) or changes.get("is_active") is False else {}
    db[C.USERS].update_one({"_id": target["_id"]}, {"$set": {**changes, "updated_at": utcnow()}, **bump})
    audit_service.record(db, action="USER_UPDATED", actor=user, entity_type="user", entity_id=target["_id"], details=changes)
    return serialize(db[C.USERS].find_one({"_id": target["_id"]}, {"password_hash": 0}))


@router.delete("/users/{user_id}")
def deactivate_user(user_id: str, user: dict = Depends(require_permission("users:manage")), db: Database = Depends(db_dep)):
    """Users are deactivated, never hard-deleted, to preserve the audit trail."""
    target = db[C.USERS].find_one({"_id": oid(user_id, "User")})
    if not target:
        raise NotFoundError("User not found.")
    if target["_id"] == user["_id"]:
        raise BusinessRuleError("You cannot deactivate your own account.")
    db[C.USERS].update_one({"_id": target["_id"]}, {"$set": {"is_active": False, "updated_at": utcnow()}, "$inc": {"token_version": 1}})
    audit_service.record(db, action="USER_DEACTIVATED", actor=user, entity_type="user", entity_id=target["_id"])
    return {"message": "User deactivated."}


@router.get("/settings")
def get_settings_(user: dict = Depends(require_permission("alerts:read")), db: Database = Depends(db_dep)):
    return settings_service.get_all(db)


@router.put("/settings")
def update_settings(body: SettingsUpdate, user: dict = Depends(require_permission("settings:manage")), db: Database = Depends(db_dep)):
    before = settings_service.get_all(db)
    after = settings_service.update(db, body.model_dump(exclude_none=True), user["email"])
    audit_service.record(db, action="SETTINGS_UPDATED", actor=user, entity_type="settings",
                         details={k: {"from": before[k], "to": after[k]} for k in after if before[k] != after[k]})
    return after


@router.get("/audit-logs")
def audit_logs(action: str | None = None, entity_type: str | None = None, actor: str | None = None, date_from: datetime | None = None,
               date_to: datetime | None = None, page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100),
               user: dict = Depends(require_permission("audit:read")), db: Database = Depends(db_dep)):
    flt: dict = {}
    if action:
        flt["action"] = safe_regex(action)
    if entity_type:
        flt["entity_type"] = entity_type
    if actor:
        flt["actor_email"] = safe_regex(actor)
    if date_from or date_to:
        flt["created_at"] = {k: v for k, v in (("$gte", date_from), ("$lte", date_to)) if v}
    total = db[C.AUDIT_LOGS].count_documents(flt)
    items = list(db[C.AUDIT_LOGS].find(flt).sort("created_at", -1).skip((page - 1) * page_size).limit(page_size))
    actions = sorted(db[C.AUDIT_LOGS].distinct("action"))
    return {"items": serialize(items), "actions": actions, **paginate(page, page_size, total)}


# ------------------------------------------------------------------ security controls
@router.get("/admin/security/audit-verify")
def audit_verify(user: dict = Depends(require_permission("audit:read")), db: Database = Depends(db_dep)):
    """Recomputes the audit hash chain and reports the first broken link, if any."""
    res = audit_service.verify_chain(db)
    audit_service.record(db, action="AUDIT_CHAIN_VERIFIED", actor=user, entity_type="audit_log",
                         details={"valid": res["valid"], "checked": res["checked"]})
    return serialize(res)


@router.get("/admin/security/sessions")
def sessions(active_only: bool = True, user: dict = Depends(require_permission("users:manage")), db: Database = Depends(db_dep)):
    flt = {"revoked": False, "expires_at": {"$gt": utcnow()}} if active_only else {}
    items = list(db[C.USER_SESSIONS].find(flt).sort("last_seen_at", -1).limit(200))
    for it in items:
        it["jti"] = it["jti"]  # needed to revoke; tokens themselves are never stored
    return serialize(items)


@router.post("/admin/security/sessions/{jti}/revoke")
def revoke(jti: str, user: dict = Depends(require_permission("users:manage")), db: Database = Depends(db_dep)):
    from app.services import auth_service
    auth_service.revoke_session(db, jti, user, "ADMIN_REVOKED")
    return {"revoked": True}


@router.post("/admin/users/{user_id}/sign-out-everywhere")
def sign_out_everywhere(user_id: str, user: dict = Depends(require_permission("users:manage")), db: Database = Depends(db_dep)):
    from app.services import auth_service
    target = db[C.USERS].find_one({"_id": oid(user_id, "User")})
    if not target:
        raise NotFoundError("User not found.")
    return {"sessions_revoked": auth_service.sign_out_everywhere(db, target["_id"], user, "ADMIN_SIGN_OUT_EVERYWHERE")}


@router.get("/me/sessions")
def my_sessions(user: dict = Depends(get_current_user), db: Database = Depends(db_dep)):
    items = list(db[C.USER_SESSIONS].find({"user_id": user["_id"], "revoked": False, "expires_at": {"$gt": utcnow()}},
                                         {"jti": 1, "ip": 1, "user_agent": 1, "created_at": 1, "last_seen_at": 1}).sort("last_seen_at", -1))
    cur = user["_token"]["jti"]
    return serialize([{**{k: v for k, v in it.items() if k != "jti"}, "id": it["jti"][:12], "current": it["jti"] == cur} for it in items])


@router.post("/me/sessions/sign-out-others")
def sign_out_others(user: dict = Depends(get_current_user), db: Database = Depends(db_dep)):
    from app.services import auth_service
    cur = user["_token"]["jti"]
    n = 0
    for it in db[C.USER_SESSIONS].find({"user_id": user["_id"], "revoked": False, "jti": {"$ne": cur}}, {"jti": 1}):
        auth_service.revoke_session(db, it["jti"], user, "USER_SIGNED_OUT_OTHERS")
        n += 1
    return {"sessions_revoked": n}
