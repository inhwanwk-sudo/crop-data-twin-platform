"""Verification endpoints (API spec Core v1.26 section 14; FR-AUTH-08/10/17).

* ``POST /farm-businesses/{id}/verifications``  ACCOUNT_VERIFY (FARM_OWNER, ACCOUNT_MANAGER of that account)
* ``GET  /farm-businesses/{id}/verifications``  ACCOUNT_VERIFY of that account (ADR-0170 #2)
* ``GET  /verifications?status=``  platform SYS_ADMIN (``primary_role_code``): pending self declarations of all
  accounts;
  with ``farm_business_id`` named the call is account-scoped like every other route (ACCOUNT_VERIFY in THAT account)
* ``POST /verifications/{id}/approve|reject``   ACCOUNT_VERIFY in the account of the verification, not the requester;
  a self declaration (non-legal joint organisation) only by the platform SYS_ADMIN (BMD-0016, no new Permission code)
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.engine import Connection

from app.core import cancel
from app.core.errors import PERMISSION_DENIED, VALIDATION_FAILED, AppError, FieldError
from app.core.permissions import AuthzContext, authorize, require_permission
from app.modules.auth.deps import AuthUser, auth_db, current_user
from app.modules.verification import service
from app.modules.verification.schemas import VerificationCreate, VerificationReject

router = APIRouter(tags=["verification"])

_db = Depends(auth_db)
_verify = Depends(require_permission("ACCOUNT_VERIFY"))


def decide_gate(
    verification_id: uuid.UUID,
    farm_q: uuid.UUID | None = Query(default=None, alias="farm_business_id"),
    user: AuthUser = Depends(current_user),
    conn: Connection = _db,
) -> AuthzContext:
    """ACCOUNT_VERIFY in the account of the verification. A platform SYS_ADMIN may decide a self declaration without
    membership. An unknown id gives every caller 403 (never a 404 hint, ADR-0172 #2)."""
    found = service.row_farm(conn, verification_id)
    if found is not None and found[1] == service.SELF and service.is_platform_admin(conn, user.app_user_id):
        return AuthzContext(
            user_id=user.app_user_id, permission_code="ACCOUNT_VERIFY", farm_business_id=found[0],
            roles=frozenset({"SYS_ADMIN"}), data_scopes=frozenset(), farm_business_ids=frozenset(),
        )
    if found is None:
        # ADR-0172 #2 (QA-D-036): an unknown id answers exactly like another account's id (403, same body) for every
        # caller, so the id's existence is not revealed. Only the timing differs (no permission lookup here).
        raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다")
    return authorize(conn, user.app_user_id, "ACCOUNT_VERIFY", found[0])


decide_gate.permission_code = "ACCOUNT_VERIFY"  # type: ignore[attr-defined]  # read by the route linter


_STATUSES = ("PENDING", "APPROVED", "REJECTED")


@dataclass(frozen=True)
class QueueScope:
    only_farm: uuid.UUID | None  # an account named: that account's rows (ACCOUNT_VERIFY there)
    platform: bool  # platform SYS_ADMIN, no account named: self declarations of all accounts


def queue_gate(
    farm_q: uuid.UUID | None = Query(default=None, alias="farm_business_id"),
    user: AuthUser = Depends(current_user),
    conn: Connection = _db,
) -> QueueScope:
    """Naming ``farm_business_id`` makes the call account-scoped (ACCOUNT_VERIFY in THAT account, no SYS_ADMIN
    shortcut, as for GET /farm-businesses). Without it only the platform SYS_ADMIN (``primary_role_code``) passes: a
    FARM_OWNER holding ACCOUNT_VERIFY in some account does not get a cross-account queue (no new Permission code)."""
    if farm_q is not None:
        authorize(conn, user.app_user_id, "ACCOUNT_VERIFY", farm_q)
        return QueueScope(farm_q, False)
    if service.is_platform_admin(conn, user.app_user_id):
        return QueueScope(None, True)
    raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다")


queue_gate.permission_code = "ACCOUNT_VERIFY"  # type: ignore[attr-defined]  # read by the route linter


def _status(value: str | None) -> str | None:
    if value is not None and value not in _STATUSES:
        raise AppError(VALIDATION_FAILED, "invalid status",
                       field_errors=[FieldError("status", "invalid", "허용되지 않는 상태입니다")])
    return value


def _role(ctx: AuthzContext) -> str:
    return sorted(ctx.roles)[0] if ctx.roles else "UNKNOWN"


# @trace FR-AUTH-08, FR-AUTH-10, FR-AUTH-17
@router.post("/farm-businesses/{farm_business_id}/verifications", status_code=201)
def request_verification(
    farm_business_id: uuid.UUID, body: VerificationCreate, ctx: AuthzContext = _verify, conn: Connection = _db
) -> dict[str, Any]:
    result = service.create(conn, farm_business_id, ctx.user_id, _role(ctx), body)
    conn.commit()
    return result


# @trace FR-AUTH-08, FR-AUTH-10, FR-AUTH-17
@router.post("/verifications/{verification_id}/approve")
def approve_verification(
    verification_id: uuid.UUID, ctx: AuthzContext = Depends(decide_gate), conn: Connection = _db
) -> dict[str, Any]:
    result = service.decide(conn, verification_id, ctx.user_id, _role(ctx), approve=True, reason=None)
    conn.commit()
    return result


# @trace FR-AUTH-08, FR-AUTH-10, FR-AUTH-17
@router.post("/verifications/{verification_id}/reject")
def reject_verification(
    verification_id: uuid.UUID, body: VerificationReject, ctx: AuthzContext = Depends(decide_gate),
    conn: Connection = _db,
) -> dict[str, Any]:
    reason = cancel.require_reason(body)
    result = service.decide(conn, verification_id, ctx.user_id, _role(ctx), approve=False, reason=reason)
    conn.commit()
    return result


# @trace FR-AUTH-08, FR-AUTH-10, FR-AUTH-17
@router.get("/farm-businesses/{farm_business_id}/verifications")
def list_account_verifications(
    farm_business_id: uuid.UUID, status: str | None = Query(default=None), ctx: AuthzContext = _verify,
    conn: Connection = _db,
) -> dict[str, Any]:
    items = service.list_verifications(conn, farm_id=farm_business_id, status=_status(status), self_only=False)
    return {"items": items}


# @trace FR-AUTH-17, FR-AUTH-08, FR-AUTH-10
@router.get("/verifications")
def list_verification_queue(
    status: str | None = Query(default=None), scope: QueueScope = Depends(queue_gate), conn: Connection = _db
) -> dict[str, Any]:
    st = _status(status)
    if scope.platform:
        st = st or "PENDING"  # the queue is the default view
    return {"items": service.list_verifications(conn, farm_id=scope.only_farm, status=st, self_only=scope.platform)}
