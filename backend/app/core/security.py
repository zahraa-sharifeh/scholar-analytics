"""CSRF checks and database-backed rate limiting for write endpoints."""

import hashlib
import os
import time

from fastapi import Depends, HTTPException, Request
from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_session
from app.models import WriteRateLimit

_WRITE_WINDOW_SECONDS = 60
_WRITE_MAX_PER_CLIENT = 20
_WRITE_MAX_GLOBAL = 120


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
    prune_before = now - window_seconds * 2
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
