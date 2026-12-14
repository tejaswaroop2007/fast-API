import os
import sqlite3
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from . import repository
from .db import get_conn

ALGORITHM = "HS256"
EXPIRES_MINUTES = 60
MIN_SECRET_LENGTH = 32

bearer = HTTPBearer(auto_error=False)

# A real hash of a throwaway value. Login checks it when the email is unknown,
# so the answer time is the same for a known and an unknown email.
_DUMMY_HASH = bcrypt.hashpw(b"dummy password value", bcrypt.gensalt()).decode()


def secret() -> str:
    value = os.environ.get("JWT_SECRET", "").strip()
    if not value:
        raise RuntimeError(
            "JWT_SECRET is not set. Set a long random value before you start the API."
        )
    if len(value) < MIN_SECRET_LENGTH:
        raise RuntimeError(
            f"JWT_SECRET is too short. Use at least {MIN_SECRET_LENGTH} characters."
        )
    return value


def _prepare(password: str) -> bytes:
    # bcrypt reads at most 72 bytes; trim so long or non-ASCII input cannot fail.
    return password.encode("utf-8")[:72]


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_prepare(password), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str | None) -> bool:
    if not password_hash:
        bcrypt.checkpw(_prepare(password), _DUMMY_HASH.encode())
        return False
    try:
        return bcrypt.checkpw(_prepare(password), password_hash.encode())
    except ValueError:
        return False


def create_access_token(user_id: int, expires_minutes: int | None = None) -> str:
    minutes = EXPIRES_MINUTES if expires_minutes is None else expires_minutes
    now = datetime.now(timezone.utc)
    payload = {"sub": str(user_id), "iat": now, "exp": now + timedelta(minutes=minutes)}
    return jwt.encode(payload, secret(), algorithm=ALGORITHM)


def unauthorized(message: str) -> HTTPException:
    return HTTPException(
        status.HTTP_401_UNAUTHORIZED,
        message,
        headers={"WWW-Authenticate": "Bearer"},
    )


def require_owner(user_id: int, current_user: dict) -> None:
    if current_user["id"] != user_id:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "you can change or delete only your own user",
        )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    conn: sqlite3.Connection = Depends(get_conn),
):
    if credentials is None:
        raise unauthorized("missing token")
    try:
        payload = jwt.decode(credentials.credentials, secret(), algorithms=[ALGORITHM])
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise unauthorized("invalid or expired token")
    user = repository.get_user(conn, user_id)
    if user is None:
        raise unauthorized("invalid or expired token")
    return user
