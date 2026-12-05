"""Farm business endpoints (API spec Core v1.26 section 14; FR-AUTH-06/07/09/15/23).

* ``POST /farm-businesses``            ACCOUNT_CREATE (no role restriction, a first-time user holds no role yet)
* ``GET  /farm-businesses``            ACCOUNT_MANAGE; a platform SYS_ADMIN (``primary_role_code``) sees all (PD-31)
* ``GET/PATCH /farm-businesses/{id}``  ACCOUNT_MANAGE (farm-scoped, SYS_ADMIN needs membership: PD-27 #3); PATCH also
  lets a LABOR_MANAGE holder change ``labor_hours_per_day`` alone (ADR-0177 #5, QA-D-059)
* ``POST /farm-businesses/{id}/convert`` ACCOUNT_CONVERT
* ``GET  /farm-businesses/{id}/members`` AUTH_ROLE_GRANT of that account (the data of the role-grant screen; seed:
  FARM_OWNER, SYS_ADMIN); a platform SYS_ADMIN reads any account without membership (ADR-0170 #1, read only)

Writes follow ADR-0019/0054/0057: reason + ``audit_log`` before/after, no physical delete, no role/``primary_role_code``
in any body. The router commits once; the service never commits.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.engine import Connection

from app.core import cancel
from app.core.errors import PERMISSION_DENIED, VALIDATION_FAILED, AppError, FieldError
from app.core.permissions import (
    AuthzContext,
    authorize,
    evaluate,
    load_grants,
    permission_action,
    require_permission,
)
from app.modules.auth.deps import AuthUser, auth_db, current_user
from app.modules.farm_business import service
from app.modules.farm_business.schemas import (
    FarmBusinessConvert,
    FarmBusinessCreate,
    FarmBusinessPatch,
)

router = APIRouter(tags=["farm-business"])

_db = Depends(auth_db)
_manage = Depends(require_permission("ACCOUNT_MANAGE"))
_labor = Depends(require_permission("LABOR_MANAGE"))
_account_manage = require_permission("ACCOUNT_MANAGE")
_labor_manage = require_permission("LABOR_MANAGE")
# ADR-0177 decision 5 (QA-D-059): a LABOR_MANAGE holder (FARM_MANAGER) may change ONLY the day-conversion hours
LABOR_ONLY_KEYS = frozenset({"labor_hours_per_day", "reason", "expected_updated_at"})
_convert = Depends(require_permission("ACCOUNT_CONVERT"))
_members = Depends(require_permission("AUTH_ROLE_GRANT", farm_required=True, platform_admin_read=True))

_BUSINESS_TYPES = ("INDIVIDUAL_FARMER", "INDIVIDUAL_BUSINESS_FARMER", "CORPORATE_FARM", "JOINT_FARMING_ORG",
                   "FARM_STARTUP_PREP")
_VERIFICATION_STATUSES = ("PENDING", "APPROVED", "REJECTED")


def _role(ctx: AuthzContext) -> str:
    return sorted(ctx.roles)[0] if ctx.roles else "UNKNOWN"


# ---- gates that cannot be the plain ``require_permission`` ----------------------------------------------------------

def create_gate(user: AuthUser = Depends(current_user), conn: Connection = _db) -> AuthUser:
    """ACCOUNT_CREATE has no role restriction and the very first account is made by a user who has no membership yet
    (SCR-ACCOUNT-01, FR-AUTH-23), so a membership-based check cannot apply to him. A user who does hold roles is judged
    with the same intersection as everywhere (``evaluate``): the seed must grant the code and a READ_ONLY role
    (CONSULTANT) may not do a write (PD-26: the server is stricter than the seed for CONSULTANT x ACCOUNT_CREATE)."""
    grants = load_grants(conn, user.app_user_id, "ACCOUNT_CREATE")
    if grants:
        evaluate(grants, user_id=user.app_user_id, permission_code="ACCOUNT_CREATE",
                 action_code=permission_action(conn, "ACCOUNT_CREATE"), farm_business_id=None)
    return user


create_gate.permission_code = "ACCOUNT_CREATE"  # type: ignore[attr-defined]  # read by the route linter (R2/R3)


@dataclass(frozen=True)
class PatchAccess:
    ctx: AuthzContext
    labor_only: bool  # True: allowed by LABOR_MANAGE for the hours field only (ACCOUNT_MANAGE not held)


async def _body_keys(request: Request) -> frozenset[str] | None:
    """Top-level keys of a JSON object body (None when the body is not one). Starlette caches the body."""
    try:
        data = await request.json()
    except ValueError:
        return None
    return frozenset(str(k) for k in data) if isinstance(data, dict) else None


def patch_gate(
    request: Request, user: AuthUser = Depends(current_user), conn: Connection = _db,
    keys: frozenset[str] | None = Depends(_body_keys),
) -> PatchAccess:
    """ACCOUNT_MANAGE as before. A caller who lacks it but holds LABOR_MANAGE of that account passes only when the body
    names ``labor_hours_per_day`` and nothing beyond reason / expected_updated_at (ADR-0177 #5; the other fields keep
    the ACCOUNT_MANAGE rule, so an FM sending ``business_name`` is still 403)."""
    try:
        return PatchAccess(_account_manage(request, user, conn), False)
    except AppError as exc:
        labor_only = keys is not None and "labor_hours_per_day" in keys and keys <= LABOR_ONLY_KEYS
        if exc.error_code != PERMISSION_DENIED or not labor_only:
            raise
    return PatchAccess(_labor_manage(request, user, conn), True)


patch_gate.permission_code = "ACCOUNT_MANAGE"  # type: ignore[attr-defined]  # route linter (R2/R3)


@dataclass(frozen=True)
class ListScope:
    user_id: uuid.UUID
    everything: bool  # platform SYS_ADMIN, no account named: all active accounts
    only_farm: uuid.UUID | None = None  # an account named in ``farm_business_id``: the list is that one account


def list_gate(
    user: AuthUser = Depends(current_user),
    conn: Connection = _db,
    farm_business_id: uuid.UUID | None = Query(default=None),
) -> ListScope:
    """ACCOUNT_MANAGE in at least one account of the caller; naming ``farm_business_id`` makes the call account-scoped
    like every other route (membership and role in THAT account, no SYS_ADMIN shortcut, ADR-0163 section 1). Without
    it, a platform SYS_ADMIN (``primary_role_code``) sees all accounts (PD-31, no new Permission code)."""
    if farm_business_id is not None:
        authorize(conn, user.app_user_id, "ACCOUNT_MANAGE", farm_business_id)
        return ListScope(user.app_user_id, False, farm_business_id)
    if service.is_platform_admin(conn, user.app_user_id):
        return ListScope(user.app_user_id, True)
    authorize(conn, user.app_user_id, "ACCOUNT_MANAGE", None)  # 403 when no membership holds the code
    return ListScope(user.app_user_id, False)


list_gate.permission_code = "ACCOUNT_MANAGE"  # type: ignore[attr-defined]


# ---- endpoints ------------------------------------------------------------------------------------------------------

# @trace FR-AUTH-23, FR-AUTH-07
@router.post("/farm-businesses", status_code=201)
def create_farm_business(body: FarmBusinessCreate, user: AuthUser = Depends(create_gate), conn: Connection = _db
                         ) -> dict[str, Any]:
    result = service.create_account(conn, user.app_user_id, body)
    conn.commit()
    return result


# @trace FR-AUTH-07, FR-AUTH-09
@router.get("/farm-businesses")
def list_farm_businesses(
    q: str | None = Query(default=None, max_length=200),
    business_type: str | None = Query(default=None),
    verification_status: str | None = Query(default=None),
    scope: ListScope = Depends(list_gate),
    conn: Connection = _db,
) -> dict[str, Any]:
    if business_type is not None and business_type not in _BUSINESS_TYPES:
        raise AppError(VALIDATION_FAILED, "invalid business_type",
                       field_errors=[FieldError("business_type", "invalid", "허용되지 않는 유형입니다")])
    if verification_status is not None and verification_status not in _VERIFICATION_STATUSES:
        raise AppError(VALIDATION_FAILED, "invalid verification_status",
                       field_errors=[FieldError("verification_status", "invalid", "허용되지 않는 상태입니다")])
    items = service.list_accounts(
        conn, scope.user_id, everything=scope.everything, only_farm=scope.only_farm, q=q.strip() if q else None,
        business_type=business_type, verification_status=verification_status,
    )
    return {"items": items}


# @trace FR-AUTH-06, FR-AUTH-07, FR-AUTH-09
@router.get("/farm-businesses/{farm_business_id}")
def get_farm_business(farm_business_id: uuid.UUID, ctx: AuthzContext = _manage, conn: Connection = _db
                      ) -> dict[str, Any]:
    return service.to_body(service.fetch(conn, farm_business_id))


# @trace FR-LABOR-02, FR-LABOR-03
@router.get("/farm-businesses/{farm_business_id}/labor-settings")
def get_labor_settings(
    farm_business_id: uuid.UUID, ctx: AuthzContext = _labor, conn: Connection = _db
) -> dict[str, Any]:
    """Day-conversion hours for a LABOR_MANAGE holder (ADR-0177 #5, QA-D-059): the hours field only."""
    return service.labor_view(service.to_body(service.fetch(conn, farm_business_id)))


# @trace FR-AUTH-06, FR-AUTH-07, FR-AUTH-09
@router.patch("/farm-businesses/{farm_business_id}")
def patch_farm_business(
    farm_business_id: uuid.UUID, body: FarmBusinessPatch, access: PatchAccess = Depends(patch_gate),
    conn: Connection = _db,
) -> dict[str, Any]:
    ctx = access.ctx
    reason = cancel.require_reason(body)
    result = service.update_account(conn, farm_business_id, ctx.user_id, _role(ctx), body, reason)
    conn.commit()
    if access.labor_only:  # the LABOR_MANAGE caller sees the hours field only, not the account's other data
        return service.labor_view(result)
    return result


# @trace FR-AUTH-15, FR-AUTH-06
@router.post("/farm-businesses/{farm_business_id}/convert")
def convert_farm_business(
    farm_business_id: uuid.UUID, body: FarmBusinessConvert, ctx: AuthzContext = _convert, conn: Connection = _db
) -> dict[str, Any]:
    result = service.convert_account(conn, farm_business_id, ctx.user_id, _role(ctx), body)
    conn.commit()
    return result


# @trace FR-AUTH-01, FR-AUTH-09
@router.get("/farm-businesses/{farm_business_id}/members")
def list_farm_business_members(
    farm_business_id: uuid.UUID, ctx: AuthzContext = _members, conn: Connection = _db
) -> dict[str, Any]:
    service.fetch(conn, farm_business_id)  # 404 only reaches a platform SYS_ADMIN; everyone else was refused (403)
    return {"items": service.list_members(conn, farm_business_id)}
