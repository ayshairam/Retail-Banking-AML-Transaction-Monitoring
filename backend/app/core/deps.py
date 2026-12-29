"""FastAPI dependencies: database handle, current user, permission checks."""
from __future__ import annotations

from typing import Callable

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pymongo.database import Database

from app.core.exceptions import AuthError, ForbiddenError
from app.core.roles import PERMISSIONS, Role
from app.core.security import decode_access_token
from app.database import collections as C
from app.database.mongo import get_db
from app.utils.helpers import oid

bearer = HTTPBearer(auto_error=False)


def db_dep() -> Database:
    return get_db()


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Database = Depends(db_dep)
) -> dict:
    if creds is None or creds.scheme.lower() != "bearer":
        raise AuthError("Authentication required.")
    payload = decode_access_token(creds.credentials)
    if db[C.REVOKED_TOKENS].find_one({"jti": payload.get("jti")}):
        raise AuthError("Session has been signed out.", code="TOKEN_REVOKED")
    user = db[C.USERS].find_one({"_id": oid(payload["sub"], "User")})
    if not user or not user.get("is_active"):
        raise AuthError("Account is disabled or no longer exists.")
    # Every password change/reset, role change or deactivation bumps token_version,
    # which invalidates all sessions issued before it.
    if payload.get("tv", 0) != user.get("token_version", 0):
        raise AuthError("Your sign-in details changed. Please sign in again.", code="TOKEN_STALE")
    _touch_session(db, payload, user)
    user["_token"] = payload
    return user


def _touch_session(db: Database, payload: dict, user: dict) -> None:
    """Idle timeout: a session unused for SESSION_IDLE_MINUTES is signed out. last_seen is written at most once a minute."""
    from datetime import timedelta

    from app.core.config import get_settings
    from app.utils.helpers import utcnow
    sess = db[C.USER_SESSIONS].find_one({"jti": payload.get("jti")}, {"last_seen_at": 1, "revoked": 1})
    if not sess:  # tokens issued before session tracking existed
        return
    now = utcnow()
    if sess.get("revoked"):
        raise AuthError("This session was signed out.", code="TOKEN_REVOKED")
    last = sess["last_seen_at"]
    if last.tzinfo is None:
        from datetime import timezone
        last = last.replace(tzinfo=timezone.utc)
    idle = get_settings().session_idle_minutes
    if now - last > timedelta(minutes=idle):
        db[C.USER_SESSIONS].update_one({"_id": sess["_id"]}, {"$set": {"revoked": True, "revoked_at": now, "revoked_reason": "IDLE_TIMEOUT"}})
        raise AuthError(f"You were signed out after {idle} minutes without activity.", code="SESSION_IDLE")
    if now - last > timedelta(seconds=60):
        db[C.USER_SESSIONS].update_one({"_id": sess["_id"]}, {"$set": {"last_seen_at": now}})


def _denied(db: Database, user: dict, what: str) -> None:
    """Records refused privileged requests (at most one per user, permission and minute) for security review."""
    from app.core import rate_limit
    from app.services import audit_service
    try:
        rate_limit.check(f"denied:{user['_id']}:{what}", 1, 60)
    except Exception:
        return
    audit_service.record(db, action="ACCESS_DENIED", actor=user, entity_type="permission", entity_id=what, details={"required": what})


def require_roles(*roles: Role) -> Callable:
    def checker(user: dict = Depends(get_current_user), db: Database = Depends(db_dep)) -> dict:
        if user["role"] not in roles:
            _denied(db, user, "role:" + "|".join(roles))
            raise ForbiddenError("You do not have access to this resource.")
        return user

    return checker


def require_permission(permission: str) -> Callable:
    allowed = PERMISSIONS[permission]

    def checker(user: dict = Depends(get_current_user), db: Database = Depends(db_dep)) -> dict:
        if user["role"] not in allowed:
            _denied(db, user, permission)
            raise ForbiddenError(f"Your role is not permitted to perform '{permission}'.")
        return user

    return checker


def client_ip(request: Request) -> str | None:
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else None
