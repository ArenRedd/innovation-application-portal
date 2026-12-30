"""Password hashing, session cookies, CSRF protection, and rate limiting."""
from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from typing import Deque, Dict, Optional, Tuple

import bcrypt
from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import ManagerSession, ManagerUser


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(f"{settings.secret_key}:{raw_token}".encode("utf-8")).hexdigest()


def generate_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def create_manager_session(db: Session, manager: ManagerUser, response: Response) -> Tuple[str, str]:
    raw_session_token = generate_token(32)
    csrf_token = generate_token(24)
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=settings.session_max_age_seconds)

    db_session = ManagerSession(
        token_hash=hash_token(raw_session_token),
        csrf_token=csrf_token,
        manager_id=manager.id,
        expires_at=expires_at,
    )
    db.add(db_session)
    db.commit()

    response.set_cookie(
        key=settings.session_cookie_name,
        value=raw_session_token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.session_max_age_seconds,
        path="/",
    )
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=csrf_token,
        httponly=False,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.session_max_age_seconds,
        path="/",
    )
    return raw_session_token, csrf_token


def delete_manager_session(db: Session, request: Request, response: Response) -> None:
    raw_token = request.cookies.get(settings.session_cookie_name)
    if raw_token:
        token_h = hash_token(raw_token)
        db.query(ManagerSession).filter(ManagerSession.token_hash == token_h).delete()
        db.commit()

    response.delete_cookie(key=settings.session_cookie_name, path="/")
    response.delete_cookie(key=settings.csrf_cookie_name, path="/")


def get_active_session(request: Request, db: Session) -> Optional[ManagerSession]:
    raw_token = request.cookies.get(settings.session_cookie_name)
    if not raw_token:
        return None
    token_h = hash_token(raw_token)
    sess = db.query(ManagerSession).filter(ManagerSession.token_hash == token_h).first()
    if not sess:
        return None
    if _as_utc(sess.expires_at) <= datetime.now(timezone.utc):
        db.delete(sess)
        db.commit()
        return None
    if not sess.manager or not sess.manager.is_active:
        return None
    return sess


def require_manager_session(
    request: Request,
    db: Session = Depends(get_db),
) -> ManagerSession:
    sess = get_active_session(request, db)
    if not sess:
        raise HTTPException(status_code=401, detail="Manager authentication required.")
    return sess


def verify_csrf(request: Request, sess: ManagerSession = Depends(require_manager_session)) -> ManagerSession:
    header_token = request.headers.get("X-CSRF-Token", "")
    if not header_token or not hmac.compare_digest(header_token, sess.csrf_token):
        raise HTTPException(status_code=403, detail="Invalid or missing CSRF token.")
    return sess


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter keyed by endpoint + client IP."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)

    def check(self, key: str, limit: int, window_seconds: int) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            q = self._hits[key]
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= limit:
                raise HTTPException(
                    status_code=429,
                    detail="Too many requests. Please wait before trying again.",
                )
            q.append(now)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


rate_limiter = SlidingWindowRateLimiter()


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"
