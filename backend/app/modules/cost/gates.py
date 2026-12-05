"""Permission gates of the cost routes (WO-301).

Two shapes, both fixing the account from the data and never from the caller:

* ``cycle_context`` - a call that names a crop cycle (query ``crop_cycle_id`` or the body of POST): the cycle names the
  account, the caller's roles are evaluated for that account, and ASSIGNED_FIELDS narrows to assigned cycles. A farm in
  the query that is not the cycle's account is 403. An unknown cycle is the same 403 as another account's cycle.
* ``cost_gate`` - a call on one row (``/cost-logs/{cost_log_id}``): the row's cycle names the account. A key that is
  not a UUID is a plain 404 (nothing to disclose); an unknown id is the same 403 as another account's id (QA-D-036).
"""
from __future__ import annotations

import uuid
from collections.abc import Callable

from fastapi import Depends, Request
from sqlalchemy.engine import Connection

from app.core.errors import NOT_FOUND, PERMISSION_DENIED, VALIDATION_FAILED, AppError, FieldError
from app.core.permissions import AuthzContext, StateCheck, authorize
from app.modules.auth.deps import AuthUser, auth_db, current_user
from app.modules.cost import service
from app.modules.crop_cycle import CycleScope, ensure_cycle_access, get_cycle_scope

_DENIED = "접근 권한이 없습니다"


def deny() -> AppError:
    return AppError(PERMISSION_DENIED, _DENIED)


def cycle_context(
    conn: Connection, ctx: AuthzContext, crop_cycle_id: str, permission_code: str,
    state_check: StateCheck | None = None,
) -> tuple[AuthzContext, CycleScope]:
    """The caller's context for the account of ``crop_cycle_id`` (403 when the caller has no such role there)."""
    try:
        scope = get_cycle_scope(conn, crop_cycle_id)
    except AppError as exc:
        raise deny() from exc
    farm = scope.farm_business_id
    if farm is None or (ctx.farm_business_id is not None and ctx.farm_business_id != farm):
        raise deny()
    ctx_farm = authorize(conn, ctx.user_id, permission_code, farm, state_check=state_check)
    ensure_cycle_access(conn, ctx_farm, crop_cycle_id)
    return ctx_farm, scope


def cost_gate(
    permission_code: str, state_check: StateCheck | None = None
) -> Callable[..., AuthzContext]:
    def dependency(
        request: Request, user: AuthUser = Depends(current_user), conn: Connection = Depends(auth_db)
    ) -> AuthzContext:
        try:
            key = uuid.UUID(str(request.path_params["cost_log_id"]))
        except ValueError:
            raise AppError(NOT_FOUND, "resource not found") from None
        try:
            scope = service.get_cost_log_scope(conn, key)
        except AppError as exc:
            raise deny() from exc
        farm = scope.farm_business_id
        if farm is None:
            raise deny()
        q = request.query_params.get("farm_business_id")
        if q:
            try:
                given = uuid.UUID(q)
            except ValueError:
                raise AppError(
                    VALIDATION_FAILED, "farm_business_id must be a UUID",
                    field_errors=[FieldError("farm_business_id", "invalid_uuid", "UUID 형식이 아닙니다")],
                ) from None
            if given != farm:
                raise deny()
        ctx = authorize(conn, user.app_user_id, permission_code, farm, state_check=state_check)
        ensure_cycle_access(conn, ctx, scope.crop_cycle_id)
        return ctx

    dependency.permission_code = permission_code  # type: ignore[attr-defined]  # read by the route linter
    return dependency
