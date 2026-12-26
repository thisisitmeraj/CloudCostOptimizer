from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from uuid import UUID

import bcrypt
import jwt
from jwt import InvalidTokenError

from app.core.config import get_settings

settings = get_settings()
MAX_BCRYPT_PASSWORD_BYTES = 72


def verify_password(plain_password: str, hashed_password: str) -> bool:
    password_bytes = plain_password.encode()
    return len(password_bytes) <= MAX_BCRYPT_PASSWORD_BYTES and bcrypt.checkpw(
        password_bytes, hashed_password.encode()
    )


def get_password_hash(password: str) -> str:
    if len(password.encode()) > MAX_BCRYPT_PASSWORD_BYTES:
        raise ValueError("Password must be at most 72 UTF-8 bytes")
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def create_access_token(data: dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    if expires_delta is None:
        expires_delta = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    expire = datetime.now(timezone.utc) + expires_delta
    to_encode.update({"exp": expire, "type": "access"})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def create_refresh_token(data: dict[str, Any], expires_at: datetime) -> str:
    to_encode = data.copy()
    to_encode.update({"exp": expires_at, "type": "refresh"})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_token(token: str) -> Optional[dict[str, Any]]:
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
            options={"require": ["exp", "sub"]},
        )
        UUID(payload["sub"])
        if int(payload["exp"]) <= datetime.now(timezone.utc).timestamp():
            return None
        return payload
    except (InvalidTokenError, ValueError, TypeError, OverflowError):
        return None


def session_claims(token: str, purpose: str) -> tuple[UUID, UUID, UUID | None] | None:
    payload = decode_token(token)
    if payload is None or payload.get("type") != purpose:
        return None
    try:
        refresh_id = UUID(payload["jti"]) if purpose == "refresh" else None
        return UUID(payload["sub"]), UUID(payload["sid"]), refresh_id
    except (KeyError, ValueError, TypeError, AttributeError):
        return None
