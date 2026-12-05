"""POST /auth/login, /auth/refresh, /auth/logout (API spec Core v1.26 section 14)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.engine import Connection

from app.core.errors import AUTH_REQUIRED, RATE_LIMITED, AppError
from app.modules.auth import service
from app.modules.auth.clock import Clock
from app.modules.auth.deps import (
    AuthUser,
    auth_db,
    current_user_password_exempt,
    get_clock,
    get_limiter,
    signing_key,
)
from app.modules.auth.me import load_me
from app.modules.auth.ratelimit import SlidingWindowLimiter
from app.modules.auth.schemas import (
    LoginRequest,
    LogoutRequest,
    MeResponse,
    PasswordChangeRequest,
    RefreshRequest,
    TokenResponse,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _ip(request: Request) -> str | None:
    return service.normalize_ip(request.client.host if request.client else None)


def _no_store(response: Response) -> None:
    """QA-D-098 (RFC 6749 section 5.1): a token response is never cached by the browser or a shared proxy."""
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"


def _response(pair: service.TokenPair) -> TokenResponse:
    return TokenResponse(
        access_token=pair.access_token,
        refresh_token=pair.refresh_token,
        expires_in=pair.expires_in,
        must_change_password=pair.must_change_password,
    )


# @trace FR-AUTH-13
@router.post("/login", response_model=TokenResponse)
def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    conn: Connection = Depends(auth_db),
    clock: Clock = Depends(get_clock),
    limiter: SlidingWindowLimiter = Depends(get_limiter),
) -> TokenResponse:
    now = clock.now()
    ip = _ip(request)
    if not limiter.allow(ip or "unknown", now):
        raise AppError(RATE_LIMITED, "요청이 너무 많습니다. 잠시 후 다시 시도하세요")
    pair = service.login(
        conn, secret=signing_key(request), now=now, user_id=body.user_id, password=body.password, client_ip=ip
    )
    _no_store(response)
    return _response(pair)


# @trace FR-AUTH-13
@router.post("/refresh", response_model=TokenResponse)
def refresh(
    body: RefreshRequest,
    request: Request,
    response: Response,
    conn: Connection = Depends(auth_db),
    clock: Clock = Depends(get_clock),
) -> TokenResponse:
    pair = service.refresh(
        conn, secret=signing_key(request), now=clock.now(), refresh_token=body.refresh_token, client_ip=_ip(request)
    )
    _no_store(response)
    return _response(pair)


# @trace FR-AUTH-13
@router.get("/me", response_model=MeResponse)
def me(
    user: AuthUser = Depends(current_user_password_exempt), conn: Connection = Depends(auth_db)
) -> dict[str, object]:
    """ADR-0162: own profile + per-farm roles and permission codes (no permission code; Bearer only)."""
    body = load_me(conn, user.app_user_id)
    if body is None:  # deactivated between the token check and this query
        raise AppError(AUTH_REQUIRED, "인증이 필요합니다")
    return body


# @trace FR-AUTH-13
@router.post("/logout", status_code=204)
def logout(
    body: LogoutRequest,
    request: Request,
    conn: Connection = Depends(auth_db),
    clock: Clock = Depends(get_clock),
) -> Response:
    service.logout(conn, now=clock.now(), refresh_token=body.refresh_token, client_ip=_ip(request))
    return Response(status_code=204)


# @trace FR-AUTH-28
@router.post("/password/change", status_code=204)
def change_password(
    body: PasswordChangeRequest,
    user: AuthUser = Depends(current_user_password_exempt),
    conn: Connection = Depends(auth_db),
    clock: Clock = Depends(get_clock),
) -> Response:
    """ADR-0165 #2: own password change (Bearer only, no permission code). Revokes every refresh token."""
    service.change_password(
        conn,
        now=clock.now(),
        app_user_id=user.app_user_id,
        current_password=body.current_password,
        new_password=body.new_password,
    )
    return Response(status_code=204)
