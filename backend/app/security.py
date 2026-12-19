from datetime import datetime, timedelta, timezone
from collections import defaultdict, deque
from threading import Lock
import time
import bcrypt
import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import JWT_ALGORITHM, JWT_SECRET, TOKEN_MINUTES
from .db import get_db
from .models import User
from .config import settings

bearer_scheme = HTTPBearer(auto_error=False)
_LOGIN_WINDOW_SECONDS = 60.0
_LOGIN_MAX_FAILURES = 5
_login_failures: dict[str, deque[float]] = defaultdict(deque)
_login_failures_lock = Lock()


class ApiError(Exception):
    def __init__(self, status_code: int, code: str, message: str, fields: dict[str, str] | None = None):
        self.status_code = status_code
        self.code = code
        self.message = message
        self.fields = fields


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def check_login_rate_limit(client_key: str) -> None:
    if settings.app_env == "test":
        return
    now = time.monotonic()
    with _login_failures_lock:
        failures = _login_failures[client_key]
        while failures and now - failures[0] >= _LOGIN_WINDOW_SECONDS:
            failures.popleft()
        if len(failures) >= _LOGIN_MAX_FAILURES:
            raise ApiError(429, "RATE_LIMITED", "Too many failed login attempts. Try again shortly.")


def record_login_failure(client_key: str) -> None:
    if settings.app_env == "test":
        return
    with _login_failures_lock:
        _login_failures[client_key].append(time.monotonic())


def clear_login_failures(client_key: str) -> None:
    with _login_failures_lock:
        _login_failures.pop(client_key, None)


def create_token(user_id: int) -> str:
    payload = {
        "sub": str(user_id),
        "exp": datetime.now(timezone.utc) + timedelta(minutes=TOKEN_MINUTES),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise ApiError(401, "UNAUTHENTICATED", "Missing bearer token.")
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user_id = int(payload.get("sub"))
    except (jwt.PyJWTError, TypeError, ValueError):
        raise ApiError(401, "UNAUTHENTICATED", "Invalid or expired token.")
    user = db.get(User, user_id)
    if user is None:
        raise ApiError(401, "UNAUTHENTICATED", "User not found.")
    return user
