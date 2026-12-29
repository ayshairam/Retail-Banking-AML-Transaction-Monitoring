"""Registration, login (with lockout), logout, password reset and password change."""
from __future__ import annotations

import logging
import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.core.config import get_settings
from app.core.exceptions import AuthError, BusinessRuleError, ConflictError
from app.core.roles import Role
from app.core.security import create_access_token, hash_password, hash_token, new_reset_token, verify_password
from app.database import collections as C
from app.schemas.auth import RegisterRequest
from app.services import audit_service, notification_service
from app.services.account_service import create_account
from app.utils.helpers import next_sequence, serialize, utcnow

log = logging.getLogger(__name__)


def public_user(user: dict, db: Database | None = None) -> dict:
    out = {
        "id": str(user["_id"]),
        "email": user["email"],
        "full_name": user["full_name"],
        "role": user["role"],
        "is_active": user["is_active"],
        "created_at": serialize(user.get("created_at")),
        "last_login_at": serialize(user.get("last_login_at")),
    }
    if db is not None and user["role"] == Role.CUSTOMER:
        cust = db[C.CUSTOMERS].find_one({"user_id": user["_id"]}, {"_id": 1, "customer_number": 1})
        if cust:
            out["customer_id"] = str(cust["_id"])
            out["customer_number"] = cust["customer_number"]
    return out


def register_customer(db: Database, data: RegisterRequest, ip: str | None = None, *, is_synthetic: bool = False) -> dict:
    email = data.email.lower()
    if db[C.USERS].find_one({"email": email}):
        raise ConflictError("An account with this email already exists.")
    now = utcnow()
    user = {
        "email": email,
        "password_hash": hash_password(data.password),
        "role": Role.CUSTOMER.value,
        "full_name": data.full_name,
        "is_active": True,
        "failed_logins": 0,
        "locked_until": None,
        "created_at": now,
        "password_changed_at": now,
        "is_synthetic": is_synthetic,
    }
    try:
        user["_id"] = db[C.USERS].insert_one(user).inserted_id
    except DuplicateKeyError as exc:
        raise ConflictError("An account with this email already exists.") from exc

    seq = next_sequence(db, "customer_number")
    customer = {
        "customer_number": f"SBC{seq:06d}",
        "user_id": user["_id"],
        "full_name": data.full_name,
        "email": email,
        "phone": data.phone,
        "date_of_birth": datetime(data.date_of_birth.year, data.date_of_birth.month, data.date_of_birth.day, tzinfo=timezone.utc),
        "address": data.address,
        "city": data.city,
        "country": data.country,
        "occupation": data.occupation,
        "annual_income": data.annual_income,
        "kyc_status": "VERIFIED" if is_synthetic else "PENDING",
        "risk_level": "LOW",
        "risk_level_reason": "Default at onboarding",
        "pep": False,
        "known_countries": [data.country],
        "notification_preferences": {"transactions": True, "security": True, "marketing": False},
        "created_at": now,
        "updated_at": now,
        "is_synthetic": is_synthetic,
    }
    customer["_id"] = db[C.CUSTOMERS].insert_one(customer).inserted_id
    account = create_account(db, customer, data.account_type)
    audit_service.record(db, action="CUSTOMER_REGISTERED", actor=user, entity_type="customer", entity_id=customer["_id"], ip=ip,
                         details={"account_number": account["account_number"]})
    notification_service.notify(db, user["_id"], title="Welcome to CBA",
                                body=f"Your {data.account_type.lower()} account {account['account_number']} is ready.", category="ACCOUNT")
    return public_user(user, db)


def login(db: Database, email: str, password: str, ip: str | None, user_agent: str | None) -> dict:
    s = get_settings()
    email = email.lower()
    user = db[C.USERS].find_one({"email": email})
    now = utcnow()
    generic = AuthError("Invalid email or password.", code="INVALID_CREDENTIALS")
    if not user:
        verify_password(password, "$argon2id$v=19$m=65536,t=3,p=4$c29tZXNhbHQ$invalidinvalidinvalidinvalid")  # timing equaliser
        raise generic
    locked_until = user.get("locked_until")
    if locked_until and locked_until > now:
        mins = max(1, int((locked_until - now).total_seconds() // 60) + 1)
        raise AuthError(f"Account temporarily locked after repeated failed sign-ins. Try again in {mins} minute(s).", code="ACCOUNT_LOCKED")
    if not verify_password(password, user["password_hash"]):
        failed = int(user.get("failed_logins", 0)) + 1
        update = {"failed_logins": failed}
        if failed >= s.max_failed_logins:
            update.update({"locked_until": now + timedelta(minutes=s.lockout_minutes), "failed_logins": 0})
            audit_service.record(db, action="ACCOUNT_LOCKED", actor=user, entity_type="user", entity_id=user["_id"], ip=ip)
            notification_service.notify(db, user["_id"], title="Account temporarily locked",
                                        body="Multiple failed sign-in attempts were detected on your account.", category="SECURITY")
        db[C.USERS].update_one({"_id": user["_id"]}, {"$set": update})
        db[C.LOGIN_EVENTS].insert_one({"user_id": user["_id"], "success": False, "ip": ip, "user_agent": user_agent, "created_at": now})
        log.warning("LOGIN_FAILED user_id=%s ip=%s", user["_id"], ip)  # CloudWatch metric filter counts these
        raise generic
    if not user.get("is_active"):
        raise AuthError("This account has been disabled. Contact support.", code="ACCOUNT_DISABLED")

    token, jti, expires = create_access_token(str(user["_id"]), user["role"], user.get("token_version", 0))
    db[C.USERS].update_one({"_id": user["_id"]}, {"$set": {"failed_logins": 0, "locked_until": None, "last_login_at": now}})
    db[C.LOGIN_EVENTS].insert_one({"user_id": user["_id"], "success": True, "ip": ip, "user_agent": user_agent, "jti": jti, "created_at": now})
    db[C.USER_SESSIONS].insert_one({"jti": jti, "user_id": user["_id"], "email": user["email"], "role": user["role"], "ip": ip,
                                    "user_agent": (user_agent or "")[:300], "created_at": now, "last_seen_at": now, "expires_at": expires,
                                    "revoked": False})
    audit_service.record(db, action="LOGIN", actor=user, entity_type="user", entity_id=user["_id"], ip=ip)
    user["last_login_at"] = now
    return {"access_token": token, "token_type": "bearer", "expires_at": expires.isoformat(), "user": public_user(user, db)}


def logout(db: Database, user: dict) -> None:
    tok = user["_token"]
    db[C.REVOKED_TOKENS].update_one(
        {"jti": tok["jti"]},
        {"$set": {"jti": tok["jti"], "expires_at": datetime.fromtimestamp(tok["exp"], tz=timezone.utc)}},
        upsert=True,
    )
    db[C.USER_SESSIONS].update_one({"jti": tok["jti"]}, {"$set": {"revoked": True, "revoked_at": utcnow(), "revoked_reason": "LOGOUT"}})
    audit_service.record(db, action="LOGOUT", actor=user, entity_type="user", entity_id=user["_id"])


def _send_reset_email(to: str, url: str) -> bool:
    s = get_settings()
    if not s.smtp_host:
        return False
    msg = EmailMessage()
    msg["Subject"] = "Reset your CBA password"
    msg["From"] = s.smtp_from
    msg["To"] = to
    msg.set_content(f"Use this link within {s.password_reset_minutes} minutes to reset your password:\n\n{url}\n\nIf you did not request this, ignore this email.")
    with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=15) as smtp:
        smtp.starttls()
        if s.smtp_user:
            smtp.login(s.smtp_user, s.smtp_password)
        smtp.send_message(msg)
    return True


def forgot_password(db: Database, email: str, ip: str | None) -> dict:
    """Always returns the same message so the endpoint cannot be used to discover accounts."""
    s = get_settings()
    response = {"message": "If an account exists for this email, a password reset link has been sent."}
    user = db[C.USERS].find_one({"email": email.lower(), "is_active": True})
    if not user:
        return response
    raw, token_hash = new_reset_token()
    db[C.PASSWORD_RESETS].insert_one({
        "user_id": user["_id"], "token_hash": token_hash, "used": False,
        "expires_at": utcnow() + timedelta(minutes=s.password_reset_minutes), "created_at": utcnow(),
    })
    url = f"{s.frontend_base_url.rstrip('/')}/reset-password?token={raw}"
    sent = False
    try:
        sent = _send_reset_email(user["email"], url)
    except Exception as exc:  # pragma: no cover - depends on SMTP availability
        log.error("Password reset email failed: %s", exc)
    audit_service.record(db, action="PASSWORD_RESET_REQUESTED", actor=user, entity_type="user", entity_id=user["_id"], ip=ip,
                         details={"delivered_by_email": sent})
    if not sent and s.expose_reset_token_in_dev and not s.is_production:
        # Clearly labelled development convenience: no email service is configured.
        response["dev_reset_url"] = url
        response["dev_notice"] = "Development mode: SMTP is not configured, so the reset link is returned here instead of being emailed."
    return response


def reset_password(db: Database, token: str, new_password: str) -> None:
    rec = db[C.PASSWORD_RESETS].find_one({"token_hash": hash_token(token), "used": False})
    if not rec or rec["expires_at"] < utcnow():
        raise BusinessRuleError("This reset link is invalid or has expired.", code="RESET_TOKEN_INVALID")
    now = utcnow()
    db[C.USERS].update_one({"_id": rec["user_id"]}, {"$set": {
        "password_hash": hash_password(new_password), "password_changed_at": now, "failed_logins": 0, "locked_until": None},
        "$inc": {"token_version": 1}})
    db[C.PASSWORD_RESETS].update_one({"_id": rec["_id"]}, {"$set": {"used": True}})
    user = db[C.USERS].find_one({"_id": rec["user_id"]})
    audit_service.record(db, action="PASSWORD_RESET", actor=user, entity_type="user", entity_id=rec["user_id"])
    notification_service.notify(db, rec["user_id"], title="Password changed", body="Your password was reset successfully.", category="SECURITY")


def change_password(db: Database, user: dict, current: str, new: str) -> None:
    if not verify_password(current, user["password_hash"]):
        raise BusinessRuleError("Current password is incorrect.", code="WRONG_PASSWORD")
    if verify_password(new, user["password_hash"]):
        raise BusinessRuleError("New password must be different from the current password.")
    db[C.USERS].update_one({"_id": user["_id"]}, {"$set": {"password_hash": hash_password(new), "password_changed_at": utcnow()},
                                                   "$inc": {"token_version": 1}})
    audit_service.record(db, action="PASSWORD_CHANGED", actor=user, entity_type="user", entity_id=user["_id"])
    notification_service.notify(db, user["_id"], title="Password changed", body="Your password was changed. If this wasn't you, contact support immediately.", category="SECURITY")


# ------------------------------------------------------------------ session management
def revoke_session(db: Database, jti: str, actor: dict, reason: str) -> None:
    sess = db[C.USER_SESSIONS].find_one({"jti": jti})
    if not sess:
        from app.core.exceptions import NotFoundError
        raise NotFoundError("Session not found.")
    db[C.REVOKED_TOKENS].update_one({"jti": jti}, {"$set": {"jti": jti, "expires_at": sess["expires_at"]}}, upsert=True)
    db[C.USER_SESSIONS].update_one({"jti": jti}, {"$set": {"revoked": True, "revoked_at": utcnow(), "revoked_reason": reason, "revoked_by": actor["email"]}})
    audit_service.record(db, action="SESSION_REVOKED", actor=actor, entity_type="user", entity_id=sess["user_id"],
                         details={"session": jti[:8], "reason": reason, "user": sess["email"]})


def sign_out_everywhere(db: Database, user_id, actor: dict, reason: str) -> int:
    """Invalidates every token for the user by bumping token_version."""
    db[C.USERS].update_one({"_id": user_id}, {"$inc": {"token_version": 1}})
    n = db[C.USER_SESSIONS].update_many({"user_id": user_id, "revoked": False},
                                        {"$set": {"revoked": True, "revoked_at": utcnow(), "revoked_reason": reason, "revoked_by": actor["email"]}}).modified_count
    audit_service.record(db, action="SESSIONS_REVOKED_ALL", actor=actor, entity_type="user", entity_id=user_id, details={"sessions": n, "reason": reason})
    return n
