"""Password hashing (Argon2 via pwdlib) and JWT creation/verification."""
from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

from app.core.config import get_settings
from app.core.exceptions import AuthError

_hasher = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password, password_hash)
    except Exception:  # malformed hash
        return False


def create_access_token(user_id: str, role: str, token_version: int = 0) -> tuple[str, str, datetime]:
    s = get_settings()
    jti = uuid.uuid4().hex
    expires = datetime.now(timezone.utc) + timedelta(minutes=s.access_token_minutes)
    payload = {"sub": user_id, "role": role, "tv": token_version, "jti": jti, "exp": expires, "iat": datetime.now(timezone.utc), "iss": "sentinelbank-ai"}
    return jwt.encode(payload, s.jwt_secret, algorithm=s.jwt_algorithm), jti, expires


def decode_access_token(token: str) -> dict:
    s = get_settings()
    try:
        return jwt.decode(token, s.jwt_secret, algorithms=[s.jwt_algorithm], issuer="sentinelbank-ai")
    except jwt.ExpiredSignatureError as exc:
        raise AuthError("Session expired. Please sign in again.", code="TOKEN_EXPIRED") from exc
    except jwt.InvalidTokenError as exc:
        raise AuthError("Invalid authentication token.", code="TOKEN_INVALID") from exc


def new_reset_token() -> tuple[str, str]:
    """Returns (raw_token, sha256_hash). Only the hash is stored."""
    raw = secrets.token_urlsafe(32)
    return raw, hashlib.sha256(raw.encode()).hexdigest()


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()
