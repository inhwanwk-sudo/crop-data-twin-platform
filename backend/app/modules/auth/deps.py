"""FastAPI dependencies of the auth module, reused by every protected router.

``current_user`` verifies the access token only; roles, scopes and farm membership are looked up per request by the
permission layer (ADR-0041, WO-004) and are never read from the token.
"""
from __future__ import annotations

import uuid
from collections.abc import Iterator
from dataclasses import dataclass

from fastapi import Depends, Request
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core.db import get_engine
from app.core.errors import AUTH_REQUIRED, PASSWORD_CHANGE_REQUIRED, AppError
from app.modules.auth import security
from app.modules.auth.clock import Clock, SystemClock
from app.modules.auth.ratelimit import SlidingWindowLimiter


@dataclass(frozen=True)
class AuthUser:
    app_user_id: uuid.UUID
    jti: str


def auth_db(request: Request) -> Iterator[Connection]:
    """A connection whose transactions the caller commits explicitly (see ``service``)."""
    with get_engine(request).connect() as conn:
        yield conn


def get_clock(request: Request) -> Clock:
    clock: Clock | None = getattr(request.app.state, "auth_clock", None)
    return clock if clock is not None else SystemClock()


def get_limiter(request: Request) -> SlidingWindowLimiter:
    state = request.app.state
    limiter: SlidingWindowLimiter | None = getattr(state, "auth_rate_limiter", None)
    if limiter is None:
        limiter = state.auth_rate_limiter = SlidingWindowLimiter()
    return limiter


def signing_key(request: Request) -> str:
    """JWT_SECRET_KEY from settings. Missing key fails closed (500), never a default or unsigned token."""
    key: str | None = request.app.state.settings.jwt_secret_key
    if not key:
        raise RuntimeError("JWT_SECRET_KEY is not configured")
    return key


def _authenticate(request: Request, conn: Connection, clock: Clock, *, enforce_password_change: bool) -> AuthUser:
    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise AppError(AUTH_REQUIRED, "인증이 필요합니다")
    claims = security.decode_access_token(signing_key(request), token.strip(), clock.now())
    uid = uuid.UUID(claims["sub"])
    row = conn.execute(
        text("SELECT is_active, must_change_password FROM app_user WHERE app_user_id = :id"), {"id": str(uid)}
    ).first()
    if row is None or not row.is_active:
        raise AppError(AUTH_REQUIRED, "인증이 필요합니다")
    if enforce_password_change and row.must_change_password:  # ADR-0165 #3: only the exempt routes get through
        raise AppError(PASSWORD_CHANGE_REQUIRED, "임시 비밀번호입니다. 비밀번호를 변경한 뒤 이용하세요")
    return AuthUser(app_user_id=uid, jti=str(claims["jti"]))


# @trace FR-AUTH-13
def current_user(
    request: Request,
    conn: Connection = Depends(auth_db),
    clock: Clock = Depends(get_clock),
) -> AuthUser:
    """Every protected API. A user who must change a temporary password gets 403 PASSWORD_CHANGE_REQUIRED."""
    return _authenticate(request, conn, clock, enforce_password_change=True)


# @trace FR-AUTH-28
def current_user_password_exempt(
    request: Request,
    conn: Connection = Depends(auth_db),
    clock: Clock = Depends(get_clock),
) -> AuthUser:
    """Only GET /auth/me and POST /auth/password/change (logout and refresh take no access token)."""
    return _authenticate(request, conn, clock, enforce_password_change=False)
