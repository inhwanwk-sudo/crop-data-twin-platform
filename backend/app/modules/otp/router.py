"""POST /auth/otp/send, /auth/otp/verify, GET /auth/otp-provider-notice, /admin/otp-providers (FR-AUTH-27).

The three /auth endpoints are public (no login). The sender admin needs ``OTP_PROVIDER_MANAGE`` (SYS_ADMIN, a
farm-independent code: no farm is named). The sender comes from ``app.state.sms_sender`` or, if unset, from the
environment (``APP_ENV``); the development stub is refused in production.
"""
from __future__ import annotations

import os
import uuid
from typing import Any

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.engine import Connection

from app.core.errors import NOT_FOUND, RATE_LIMITED, AppError
from app.core.permissions import AuthzContext, require_permission
from app.integrations.sms import SmsSender, build_sms_sender
from app.modules.auth.clock import Clock
from app.modules.auth.deps import auth_db, get_clock, get_limiter, signing_key
from app.modules.auth.ratelimit import SlidingWindowLimiter
from app.modules.auth.service import normalize_ip
from app.modules.otp import providers, service
from app.modules.otp.schemas import ProviderCreate, ProviderPatch, SendOtpRequest, VerifyOtpRequest

router = APIRouter(tags=["otp"])

_manage = Depends(require_permission("OTP_PROVIDER_MANAGE"))
_db = Depends(auth_db)


def get_sms_sender(request: Request) -> SmsSender:
    sender: SmsSender | None = getattr(request.app.state, "sms_sender", None)
    if sender is None:
        sender = request.app.state.sms_sender = build_sms_sender(os.environ)
    return sender


def _ip(request: Request) -> str | None:
    return normalize_ip(request.client.host if request.client else None)


# @trace FR-AUTH-27
@router.post("/auth/otp/send")
def send_otp(
    body: SendOtpRequest,
    request: Request,
    conn: Connection = _db,
    clock: Clock = Depends(get_clock),
    sender: SmsSender = Depends(get_sms_sender),
    limiter: SlidingWindowLimiter = Depends(get_limiter),
) -> dict[str, int]:
    # ADR-0169 #4 (QA-D-025): per calling IP, 20 per minute, same store and rule as login (own key prefix)
    if not limiter.allow("otp-send:" + (_ip(request) or "unknown"), clock.now()):
        raise AppError(RATE_LIMITED, "요청이 너무 많습니다. 잠시 후 다시 시도하세요")
    service.send_code(
        conn, secret=signing_key(request), now=clock.now(), sender=sender, phone=body.phone_number,
        client_ip=_ip(request),
    )
    return {
        "expires_in_seconds": int(service.CODE_TTL.total_seconds()),
        "resend_interval_seconds": int(service.RESEND_INTERVAL.total_seconds()),
    }


# @trace FR-AUTH-27
@router.post("/auth/otp/verify")
def verify_otp(
    body: VerifyOtpRequest, request: Request, conn: Connection = _db, clock: Clock = Depends(get_clock)
) -> dict[str, Any]:
    token = service.verify_code(
        conn, secret=signing_key(request), now=clock.now(), phone=body.phone_number, code=body.code,
        client_ip=_ip(request),
    )
    window = int(service.CONFIRMATION_WINDOW.total_seconds())
    return {"verified": True, "signup_token": token, "signup_window_seconds": window}


# @trace FR-AUTH-27
@router.get("/auth/otp-provider-notice")
def provider_notice(response: Response, conn: Connection = _db, clock: Clock = Depends(get_clock)) -> dict[str, Any]:
    notice = providers.active_notice(conn, providers.today_kst(clock.now()))
    if notice is None:
        raise AppError(NOT_FOUND, "현재 적용 중인 OTP 발송 사업자가 없습니다")
    response.headers["Cache-Control"] = "public, max-age=60"
    return notice


# @trace FR-AUTH-27
@router.get("/admin/otp-providers")
def list_providers(ctx: AuthzContext = _manage, conn: Connection = _db) -> dict[str, Any]:
    return {"items": providers.list_all(conn)}


# @trace FR-AUTH-27
@router.post("/admin/otp-providers", status_code=201)
def create_provider(body: ProviderCreate, ctx: AuthzContext = _manage, conn: Connection = _db) -> dict[str, Any]:
    return providers.create(
        conn, actor=ctx.user_id, actor_role="SYS_ADMIN", provider_name=body.provider_name,
        entrusted_task=body.entrusted_task, entrustment_notice=body.entrustment_notice,
        notice_version=body.notice_version, effective_start_date=body.effective_start_date,
    )


# @trace FR-AUTH-27
@router.patch("/admin/otp-providers/{provider_id}")
def patch_provider(
    provider_id: uuid.UUID, body: ProviderPatch, ctx: AuthzContext = _manage, conn: Connection = _db
) -> dict[str, Any]:
    return providers.update(
        conn, provider_id=provider_id, actor=ctx.user_id, actor_role="SYS_ADMIN", reason=body.reason,
        entrustment_notice=body.entrustment_notice, notice_version=body.notice_version,
        effective_end_date=body.effective_end_date,
    )
