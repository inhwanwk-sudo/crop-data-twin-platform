"""Permission gate of the profit routes (WO-308).

``/crop-cycles/{crop_cycle_id}/profit-summary...`` takes its account from the crop cycle and never from the caller: the
caller's roles are evaluated for that account (PROFIT_VIEW: FARM_OWNER, FARM_MANAGER, SALES_MANAGER, ACCOUNT_MANAGER;
FIELD_WORKER has no code, so it is 403 whatever the request carries, ADR-0176 section 2). A ``farm_business_id`` query
that is not the cycle's account is 403, an unknown cycle is the same 403 as another account's cycle (no hint, QA-D-036).
Only public functions of other modules are used.
"""
from __future__ import annotations

import uuid
from collections.abc import Callable

from fastapi import Depends, Request
from sqlalchemy.engine import Connection

from app.core.errors import PERMISSION_DENIED, VALIDATION_FAILED, AppError, FieldError
from app.core.permissions import AuthzContext, authorize
from app.modules.auth.deps import AuthUser, auth_db, current_user
from app.modules.crop_cycle import ensure_cycle_access, get_cycle_scope

_DENIED = "접근 권한이 없습니다"


def _deny() -> AppError:
    return AppError(PERMISSION_DENIED, _DENIED)


def cycle_gate(permission_code: str, path_param: str = "crop_cycle_id") -> Callable[..., AuthzContext]:
    def dependency(
        request: Request, user: AuthUser = Depends(current_user), conn: Connection = Depends(auth_db)
    ) -> AuthzContext:
        cycle_id = str(request.path_params[path_param])
        try:
            scope = get_cycle_scope(conn, cycle_id)
        except AppError as exc:
            raise _deny() from exc
        farm = scope.farm_business_id
        if farm is None:
            raise _deny()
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
                raise _deny()
        ctx = authorize(conn, user.app_user_id, permission_code, farm)
        ensure_cycle_access(conn, ctx, cycle_id)
        return ctx

    dependency.permission_code = permission_code  # type: ignore[attr-defined]  # read by the route linter
    return dependency
