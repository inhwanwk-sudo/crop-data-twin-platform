"""Permission gates for routes whose path names a child row (plot, lease contract, assignment) instead of the field.

Same decision as ``require_permission(code, field_param=...)``: the FIELD's farm fixes the account (a
``farm_business_id``
query for another farm is 403), roles and data scopes are evaluated for that farm, then the field is checked against the
ASSIGNED_FIELDS scope. An unknown row is 403 like an unknown field (existence is not disclosed).
"""
from __future__ import annotations

import uuid
from collections.abc import Callable

from fastapi import Depends, Request
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core.errors import PERMISSION_DENIED, VALIDATION_FAILED, AppError
from app.core.permissions import AuthzContext, authorize, ensure_field_access
from app.modules.auth.deps import AuthUser, auth_db, current_user

PLOT_FIELD = "SELECT field_id FROM field_plot WHERE plot_id = :id"
LEASE_FIELD = "SELECT field_id FROM field_lease_contract WHERE lease_contract_id = :id"
ASSIGNMENT_FIELD = (
    "SELECT cc.field_id FROM field_assignment fa JOIN crop_cycle cc ON cc.crop_cycle_id = fa.crop_cycle_id "
    "WHERE fa.field_assignment_id = :id"
)


def _uuid(request: Request, name: str) -> uuid.UUID:
    try:
        return uuid.UUID(str(request.path_params[name]))
    except ValueError:
        raise AppError(VALIDATION_FAILED, f"{name} must be a UUID") from None


def row_gate(permission_code: str, path_param: str, field_sql: str) -> Callable[..., AuthzContext]:
    def dependency(
        request: Request, user: AuthUser = Depends(current_user), conn: Connection = Depends(auth_db)
    ) -> AuthzContext:
        row_id = _uuid(request, path_param)
        raw = conn.execute(text(field_sql), {"id": row_id}).scalar()
        if raw is None:
            raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다")
        field_id = uuid.UUID(str(raw))
        farm_raw = conn.execute(
            text("SELECT farm_business_id FROM field WHERE field_id = :f"), {"f": field_id}
        ).scalar()
        farm = uuid.UUID(str(farm_raw))
        q = request.query_params.get("farm_business_id")
        if q:
            try:
                given = uuid.UUID(q)
            except ValueError:
                raise AppError(VALIDATION_FAILED, "farm_business_id must be a UUID") from None
            if given != farm:
                raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다")
        ctx = authorize(conn, user.app_user_id, permission_code, farm)
        ensure_field_access(conn, ctx, field_id)
        return ctx

    dependency.permission_code = permission_code  # type: ignore[attr-defined]  # read by the route linter
    return dependency
