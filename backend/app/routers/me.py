"""Customer self-service: profile, dashboard, notifications, security."""
from fastapi import APIRouter, Depends, Query
from pymongo.database import Database

from app.core.deps import db_dep, get_current_user, require_roles
from app.core.roles import Role
from app.database import collections as C
from app.schemas.banking import ProfileUpdate
from app.services import analytics_service, audit_service
from app.services.account_service import customer_for_user
from app.utils.helpers import oid, paginate, serialize, utcnow

router = APIRouter(prefix="/me", tags=["Customer self-service"])
customer_only = require_roles(Role.CUSTOMER)


@router.get("/profile")
def profile(user: dict = Depends(customer_only), db: Database = Depends(db_dep)):
    c = customer_for_user(db, user)
    # Customers see their KYC status but not their internal AML risk rating.
    return serialize({k: v for k, v in c.items() if k not in ("risk_level", "risk_level_reason", "pep")})


@router.put("/profile")
def update_profile(body: ProfileUpdate, user: dict = Depends(customer_only), db: Database = Depends(db_dep)):
    c = customer_for_user(db, user)
    changes = body.model_dump(exclude_none=True)
    if not changes:
        return serialize(c)
    db[C.CUSTOMERS].update_one({"_id": c["_id"]}, {"$set": {**changes, "updated_at": utcnow()}})
    audit_service.record(db, action="PROFILE_UPDATED", actor=user, entity_type="customer", entity_id=c["_id"], details={"fields": list(changes)})
    c = customer_for_user(db, user)
    return serialize({k: v for k, v in c.items() if k not in ("risk_level", "risk_level_reason", "pep")})


@router.get("/dashboard")
def dashboard(user: dict = Depends(customer_only), db: Database = Depends(db_dep)):
    return analytics_service.customer_dashboard(db, customer_for_user(db, user))


@router.get("/notifications")
def notifications(unread_only: bool = False, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                  user: dict = Depends(get_current_user), db: Database = Depends(db_dep)):
    flt = {"user_id": user["_id"]} | ({"read": False} if unread_only else {})
    total = db[C.NOTIFICATIONS].count_documents(flt)
    items = list(db[C.NOTIFICATIONS].find(flt).sort("created_at", -1).skip((page - 1) * page_size).limit(page_size))
    unread = db[C.NOTIFICATIONS].count_documents({"user_id": user["_id"], "read": False})
    return {"items": serialize(items), "unread": unread, **paginate(page, page_size, total)}


@router.put("/notifications/{notification_id}/read")
def mark_read(notification_id: str, user: dict = Depends(get_current_user), db: Database = Depends(db_dep)):
    db[C.NOTIFICATIONS].update_one({"_id": oid(notification_id, "Notification"), "user_id": user["_id"]}, {"$set": {"read": True}})
    return {"message": "Marked as read."}


@router.put("/notifications/read-all")
def mark_all_read(user: dict = Depends(get_current_user), db: Database = Depends(db_dep)):
    res = db[C.NOTIFICATIONS].update_many({"user_id": user["_id"], "read": False}, {"$set": {"read": True}})
    return {"updated": res.modified_count}


@router.delete("/notifications/{notification_id}")
def delete_notification(notification_id: str, user: dict = Depends(get_current_user), db: Database = Depends(db_dep)):
    db[C.NOTIFICATIONS].delete_one({"_id": oid(notification_id, "Notification"), "user_id": user["_id"]})
    return {"message": "Deleted."}


@router.get("/security")
def security(user: dict = Depends(get_current_user), db: Database = Depends(db_dep)):
    events = list(db[C.LOGIN_EVENTS].find({"user_id": user["_id"]}, {"jti": 0}).sort("created_at", -1).limit(15))
    return serialize({"last_login_at": user.get("last_login_at"), "password_changed_at": user.get("password_changed_at"),
                      "login_events": events, "failed_logins_since_last_success": user.get("failed_logins", 0)})
