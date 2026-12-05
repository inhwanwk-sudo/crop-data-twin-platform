"""Permission gate of ``GET /sales-logs/{sales_log_id}/allocations`` (WO-409; the same rules as the sales row gate).

The sale's cycle fixes the account (a ``farm_business_id`` query for another account is 403); roles and scopes are
evaluated for that account with the prep-account state check (FR-AUTH-06). A key that is not a UUID is a plain 404; an
unknown id is the same 403 as another account's id (QA-D-036). Only the public functions of ``sales`` are used (PD-33).
"""
from __future__ import annotations

import uuid
from collections.abc import Callable

from fastapi import Depends, Request
from sqlalchemy.engine import Connection

from app.core.errors import NOT_FOUND, PERMISSION_DENIED, VALIDATION_FAILED, AppError, FieldError
from app.core.permissions import AuthzContext, authorize
from app.core.state_check import require_operational_account
from app.modules.auth.deps import AuthUser, auth_db, current_user
from app.modules.sales import ensure_sales_access, get_sales_scope

_DENIED = "접근 권한이 없습니다"


def sale_gate(permission_code: str, path_param: str = "sales_log_id") -> Callable[..., AuthzContext]:
    def dependency(
        request: Request, user: AuthUser = Depends(current_user), conn: Connection = Depends(auth_db)
    ) -> AuthzContext:
        try:
            key = uuid.UUID(str(request.path_params[path_param]))
        except ValueError:
            raise AppError(NOT_FOUND, "resource not found") from None
        try:
            scope = get_sales_scope(conn, key)
        except AppError as exc:
            raise AppError(PERMISSION_DENIED, _DENIED) from exc
        farm = scope.farm_business_id
        if farm is None:
            raise AppError(PERMISSION_DENIED, _DENIED)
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
                raise AppError(PERMISSION_DENIED, _DENIED)
        ctx = authorize(conn, user.app_user_id, permission_code, farm, state_check=require_operational_account)
        ensure_sales_access(conn, ctx, key)
        return ctx

    dependency.permission_code = permission_code  # type: ignore[attr-defined]  # read by the route linter
    return dependency
