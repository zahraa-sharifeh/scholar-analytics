from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.security import (
    SESSION_COOKIE,
    SESSION_TTL_SECONDS,
    cookie_is_secure,
    create_owner_session,
    has_valid_owner_session,
    is_admin_configured,
    rate_limit_auth,
    require_same_origin,
    revoke_owner_session,
    verify_admin_password,
)
from app.db.session import get_session

router = APIRouter(prefix="/api/auth", tags=["auth"])


class AuthStatus(BaseModel):
    configured: bool
    unlocked: bool


class UnlockRequest(BaseModel):
    password: str = Field(min_length=1, max_length=256)


@router.get("/status", response_model=AuthStatus)
def auth_status(request: Request, response: Response, session: Session = Depends(get_session)) -> AuthStatus:
    response.headers["Cache-Control"] = "private, no-store"
    return AuthStatus(
        configured=is_admin_configured(),
        unlocked=has_valid_owner_session(request, session),
    )


@router.post(
    "/unlock",
    response_model=AuthStatus,
    dependencies=[Depends(require_same_origin), Depends(rate_limit_auth)],
)
def unlock_library(
    body: UnlockRequest,
    request: Request,
    response: Response,
    session: Session = Depends(get_session),
) -> AuthStatus:
    response.headers["Cache-Control"] = "private, no-store"
    if not is_admin_configured():
        raise HTTPException(
            503,
            "Library editing is disabled until ADMIN_PASSWORD is set in App Secrets.",
        )
    if not verify_admin_password(body.password):
        raise HTTPException(401, "Incorrect admin password.")
    raw_token = create_owner_session(session)
    response.set_cookie(
        key=SESSION_COOKIE,
        value=raw_token,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        secure=cookie_is_secure(request),
        path="/",
    )
    return AuthStatus(configured=True, unlocked=True)


@router.post(
    "/lock",
    response_model=AuthStatus,
    dependencies=[Depends(require_same_origin)],
)
def lock_library(
    request: Request,
    response: Response,
    session: Session = Depends(get_session),
) -> AuthStatus:
    response.headers["Cache-Control"] = "private, no-store"
    revoke_owner_session(request, session)
    response.delete_cookie(key=SESSION_COOKIE, path="/")
    return AuthStatus(configured=is_admin_configured(), unlocked=False)
