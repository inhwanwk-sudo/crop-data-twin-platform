"""Invitation endpoints (API spec Core v1.26 section 14; FR-AUTH-11, FR-AUTH-24).

* ``POST /farm-businesses/{id}/invitations``  ACCOUNT_INVITE
* ``GET  /farm-businesses/{id}/invitations``  ACCOUNT_INVITE (sent list; PENDING past expiry reads EXPIRED)
* ``POST /invitations/{id}/accept|decline``   no Permission code: the invited, logged-in person only
* ``POST /invitations/{id}/cancel``           ACCOUNT_INVITE of the invitation's account, sender only, reason required
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.engine import Connection

from app.core import cancel as cancel_helpers
from app.core.errors import NOT_FOUND, AppError
from app.core.permissions import AuthzContext, authorize, require_permission
from app.modules.auth.clock import Clock
from app.modules.auth.deps import AuthUser, auth_db, current_user, get_clock
from app.modules.invitation import service
from app.modules.invitation.schemas import CancelBody, DeclineBody, InvitationCreate

router = APIRouter(tags=["invitation"])

_db = Depends(auth_db)
_invite = Depends(require_permission("ACCOUNT_INVITE", farm_required=True))


def _now(clock: Clock) -> datetime:
    return clock.now()


def cancel_gate(
    invitation_id: uuid.UUID,
    farm_q: uuid.UUID | None = Query(default=None, alias="farm_business_id"),
    user: AuthUser = Depends(current_user),
    conn: Connection = _db,
) -> AuthzContext:
    """ACCOUNT_INVITE in the account of the invitation. Unknown id: the caller is first judged farm-agnostic (403 if
    he holds the permission nowhere), only then 404."""
    farm_id = service.invitation_farm(conn, invitation_id)
    ctx = authorize(conn, user.app_user_id, "ACCOUNT_INVITE", farm_id if farm_id is not None else farm_q)
    if farm_id is None:
        raise AppError(NOT_FOUND, "resource not found")
    return ctx


cancel_gate.permission_code = "ACCOUNT_INVITE"  # type: ignore[attr-defined]  # read by the route linter


# @trace FR-AUTH-11
@router.post("/farm-businesses/{farm_business_id}/invitations", status_code=201)
def send_invitation(
    farm_business_id: uuid.UUID, body: InvitationCreate, ctx: AuthzContext = _invite, conn: Connection = _db,
    clock: Clock = Depends(get_clock),
) -> dict[str, Any]:
    result = service.send(conn, ctx, farm_business_id, body, _now(clock))
    conn.commit()
    return result


# @trace FR-AUTH-11
@router.get("/farm-businesses/{farm_business_id}/invitations")
def list_invitations(
    farm_business_id: uuid.UUID, status: str | None = Query(default=None), ctx: AuthzContext = _invite,
    conn: Connection = _db, clock: Clock = Depends(get_clock),
) -> dict[str, Any]:
    return service.list_for_farm(conn, farm_business_id, status, _now(clock))


# @trace FR-AUTH-11
@router.post("/invitations/{invitation_id}/accept")
def accept_invitation(
    invitation_id: uuid.UUID, user: AuthUser = Depends(current_user), conn: Connection = _db,
    clock: Clock = Depends(get_clock),
) -> dict[str, Any]:
    try:
        result = service.accept(conn, user.app_user_id, invitation_id, _now(clock))
    except service.InvitationExpired:
        conn.commit()  # the EXPIRED write and its audit row stay (ADR-0072 #3)
        raise
    conn.commit()
    return result


# @trace FR-AUTH-11
@router.post("/invitations/{invitation_id}/decline")
def decline_invitation(
    invitation_id: uuid.UUID, body: DeclineBody | None = None, user: AuthUser = Depends(current_user),
    conn: Connection = _db, clock: Clock = Depends(get_clock),
) -> dict[str, Any]:
    reason = body.reason if body is not None else None
    try:
        result = service.decline(conn, user.app_user_id, invitation_id, reason, _now(clock))
    except service.InvitationExpired:
        conn.commit()
        raise
    conn.commit()
    return result


# @trace FR-AUTH-24
@router.post("/invitations/{invitation_id}/cancel")
def cancel_invitation(
    invitation_id: uuid.UUID, body: CancelBody | None = None, ctx: AuthzContext = Depends(cancel_gate),
    conn: Connection = _db, clock: Clock = Depends(get_clock),
) -> dict[str, Any]:
    reason = cancel_helpers.require_reason(body)
    result = service.cancel(conn, ctx, invitation_id, reason, _now(clock))
    conn.commit()
    return result
