"""Role and external-identifier endpoints (API spec Core v1.26 section 14).

* ``POST /users/{id}/roles``                              AUTH_ROLE_GRANT  (FR-AUTH-01)
* ``POST /users/{id}/roles/{user_farm_role_id}/revoke``   AUTH_ROLE_GRANT  (FR-AUTH-01, FR-AUTH-25)
* ``GET  /users/{id}/external-id``                        ACCOUNT_VERIFY   (FR-AUTH-14)

``{id}`` is the target's ``app_user_id``. The account of a grant comes from the body and the account of a revoke
from the role row, so the permission check is a small dependency of this module (it still goes through
``core.permissions.authorize``: account scope, role, data scope). The router commits once.
"""
from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.engine import Connection

from app.core import cancel
from app.core.errors import NOT_FOUND, PERMISSION_DENIED, AppError
from app.core.permissions import AuthzContext, authorize, require_permission
from app.modules.auth.deps import AuthUser, auth_db, current_user
from app.modules.user_role import service
from app.modules.user_role.schemas import RoleGrantBody, RoleRevokeBody

router = APIRouter(tags=["user-role"])

_db = Depends(auth_db)
_verify = Depends(require_permission("ACCOUNT_VERIFY"))


async def _raw_json(request: Request) -> Any:
    """The body as the client sent it, so the permission check can run before the body is validated (403 before 400)."""
    try:
        return await request.json()
    except ValueError:
        return None


def _uuid_or_none(value: Any) -> uuid.UUID | None:
    try:
        return uuid.UUID(str(value)) if value is not None else None
    except ValueError:
        return None


def grant_gate(
    raw: Any = Depends(_raw_json),
    farm_q: str | None = Query(default=None, alias="farm_business_id"),
    user: AuthUser = Depends(current_user),
    conn: Connection = _db,
) -> AuthzContext:
    """AUTH_ROLE_GRANT in the account named by the body (a ``farm_business_id`` query value is only the fallback when
    the body names none, like everywhere else). 403 before any body validation; no such role in the account -> 403."""
    farm = _uuid_or_none(raw.get("farm_business_id") if isinstance(raw, dict) else None) or _uuid_or_none(farm_q)
    return authorize(conn, user.app_user_id, "AUTH_ROLE_GRANT", farm)


grant_gate.permission_code = "AUTH_ROLE_GRANT"  # type: ignore[attr-defined]  # read by the route linter


def revoke_gate(
    app_user_id: uuid.UUID,
    user_farm_role_id: uuid.UUID,
    farm_q: uuid.UUID | None = Query(default=None, alias="farm_business_id"),
    user: AuthUser = Depends(current_user),
    conn: Connection = _db,
) -> AuthzContext:
    """AUTH_ROLE_GRANT in the account of the role row. A row that is not this user's gives the caller no hint: the check
    runs first (against the named account, else farm-agnostic), only an authorised caller then gets the 404."""
    farm_id = service.role_row_farm(conn, app_user_id, user_farm_role_id)
    ctx = authorize(conn, user.app_user_id, "AUTH_ROLE_GRANT", farm_id if farm_id is not None else farm_q)
    if farm_id is None:
        raise AppError(NOT_FOUND, "resource not found")
    return ctx


revoke_gate.permission_code = "AUTH_ROLE_GRANT"  # type: ignore[attr-defined]


# @trace FR-AUTH-01
@router.post("/users/{app_user_id}/roles", status_code=201)
def grant_role(app_user_id: uuid.UUID, body: RoleGrantBody, ctx: AuthzContext = Depends(grant_gate),
               conn: Connection = _db) -> dict[str, Any]:
    if ctx.farm_business_id != body.farm_business_id:  # the gate judged another (or no) account
        raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다")
    result = service.grant_role(conn, ctx, app_user_id, body)
    conn.commit()
    return result


# @trace FR-AUTH-01
@router.post("/users/{app_user_id}/roles/{user_farm_role_id}/revoke")
def revoke_role(
    app_user_id: uuid.UUID, user_farm_role_id: uuid.UUID, body: RoleRevokeBody,
    ctx: AuthzContext = Depends(revoke_gate), conn: Connection = _db,
) -> dict[str, Any]:
    reason = cancel.require_reason(body)
    result = service.revoke_role(conn, ctx, app_user_id, user_farm_role_id, reason)
    conn.commit()
    return result


# @trace FR-AUTH-14
@router.get("/users/{app_user_id}/external-id")
def get_external_id(app_user_id: uuid.UUID, ctx: AuthzContext = _verify, conn: Connection = _db) -> dict[str, Any]:
    result = service.lookup_external_ids(conn, ctx, app_user_id)
    conn.commit()
    return result
