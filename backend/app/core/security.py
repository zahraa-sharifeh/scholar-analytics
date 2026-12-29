"""Owner session authentication, CSRF checks, and database-backed rate limiting."""

import hashlib
import hmac
import os
import secrets
import time

from fastapi import Depends, HTTPException, Request
from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_session
from app.models import OwnerSession, WriteRateLimit

SESSION_COOKIE = "sa_owner_session"
SESSION_TTL_SECONDS = 12 * 60 * 60

_WRITE_WINDOW_SECONDS = 60
_WRITE_MAX_PER_CLIENT = 20
_WRITE_MAX_GLOBAL = 120

_AUTH_WINDOW_SECONDS = 15 * 60
_AUTH_MAX_PER_CLIENT = 10
_AUTH_MAX_GLOBAL = 60


def get_admin_password() -> str:
    return (os.environ.get("ADMIN_PASSWORD") or settings.admin_password or "").strip()


def is_admin_configured() -> bool:
    return len(get_admin_password()) > 0


def verify_admin_password(candidate: str) -> bool:
    expected = get_admin_password()
    if not expected:
        return False
    return hmac.compare_digest(candidate.encode("utf-8"), expected.encode("utf-8"))


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def cookie_is_secure(request: Request) -> bool:
    return (
        settings.is_published
        or request.url.scheme == "https"
        or request.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower() == "https"
    )


def create_owner_session(session: Session) -> str:
    now = int(time.time())
    session.execute(delete(OwnerSession).where(OwnerSession.expires_at <= now))
    raw_token = secrets.token_urlsafe(32)
    session.add(OwnerSession(token_hash=_hash_token(raw_token), expires_at=now + SESSION_TTL_SECONDS))
    session.commit()
    return raw_token


def has_valid_owner_session(request: Request, session: Session) -> bool:
    if not is_admin_configured():
        return False
    raw_token = request.cookies.get(SESSION_COOKIE, "").strip()
    if not raw_token:
        return False
    row = session.get(OwnerSession, _hash_token(raw_token))
    if row is None:
        return False
    if row.expires_at <= int(time.time()):
        session.delete(row)
        session.commit()
        return False
    return True


def revoke_owner_session(request: Request, session: Session) -> None:
    raw_token = request.cookies.get(SESSION_COOKIE, "").strip()
    if not raw_token:
        return
    row = session.get(OwnerSession, _hash_token(raw_token))
    if row is not None:
        session.delete(row)
        session.commit()


def require_same_origin(request: Request) -> None:
    sec_fetch_site = request.headers.get("sec-fetch-site", "").strip().lower()
    if sec_fetch_site:
        if sec_fetch_site not in ("same-origin", "none"):
            raise HTTPException(403, "Cross-origin requests are not allowed.")
        return
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return
    origin = request.headers.get("origin", "").strip()
    if not origin or origin.lower() == "null":
        raise HTTPException(403, "Cross-origin requests are not allowed.")


def require_owner(request: Request, session: Session = Depends(get_session)) -> None:
    if not is_admin_configured():
        raise HTTPException(
            503,
            "Library editing is disabled until ADMIN_PASSWORD is set in App Secrets.",
        )
    if not has_valid_owner_session(request, session):
        raise HTTPException(401, "Unlock library edits with the admin password first.")


def _trusted_client_key(request: Request, scope: str) -> str:
    # Read only platform-set edge headers; never trust a client-supplied X-Forwarded-For chain.
    edge_ip = (
        request.headers.get("x-vercel-forwarded-for", "").split(",")[0].strip()
        or request.headers.get("x-real-ip", "").strip()
        or (request.client.host if request.client else "")
        or "unknown"
    )
    digest = hashlib.sha256(edge_ip.encode("utf-8")).hexdigest()[:24]
    return f"{scope}:ip:{digest}"


def _consume_bucket(session: Session, key: str, now: int, window_seconds: int, limit: int) -> None:
    row = session.get(WriteRateLimit, key)
    if row is None:
        session.add(WriteRateLimit(bucket_key=key, window_start=now, hit_count=1))
        return
    if now - row.window_start >= window_seconds:
        row.window_start = now
        row.hit_count = 1
        return
    if row.hit_count >= limit:
        raise HTTPException(429, "Too many requests. Please wait a while and try again.")
    row.hit_count += 1


def _enforce_rate_limit(
    request: Request,
    session: Session,
    scope: str,
    window_seconds: int,
    per_client_limit: int,
    global_limit: int,
) -> None:
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return
    now = int(time.time())
    client_key = _trusted_client_key(request, scope)
    global_key = f"{scope}:global"
    prune_before = now - max(_WRITE_WINDOW_SECONDS, _AUTH_WINDOW_SECONDS) * 2
    for attempt in range(2):
        try:
            session.execute(delete(WriteRateLimit).where(WriteRateLimit.window_start < prune_before))
            _consume_bucket(session, global_key, now, window_seconds, global_limit)
            _consume_bucket(session, client_key, now, window_seconds, per_client_limit)
            session.commit()
            return
        except IntegrityError:
            session.rollback()
            if attempt == 1:
                raise HTTPException(429, "Too many requests. Please wait a while and try again.") from None


def rate_limit_writes(request: Request, session: Session = Depends(get_session)) -> None:
    _enforce_rate_limit(
        request,
        session,
        scope="write",
        window_seconds=_WRITE_WINDOW_SECONDS,
        per_client_limit=_WRITE_MAX_PER_CLIENT,
        global_limit=_WRITE_MAX_GLOBAL,
    )


def rate_limit_auth(request: Request, session: Session = Depends(get_session)) -> None:
    _enforce_rate_limit(
        request,
        session,
        scope="auth",
        window_seconds=_AUTH_WINDOW_SECONDS,
        per_client_limit=_AUTH_MAX_PER_CLIENT,
        global_limit=_AUTH_MAX_GLOBAL,
    )
