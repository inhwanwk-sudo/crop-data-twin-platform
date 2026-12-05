"""Permission gate of the harvest routes whose path names a row (``/harvest-logs/{harvest_log_id}...``; WO-303).

Like ``labor.gates.labor_gate``: the row's cycle fixes the account (a ``farm_business_id`` query for another account is
403), roles and scopes are evaluated for that account, and FIELD_WORKER (ASSIGNED_FIELDS) needs a current assignment on
the cycle (ADR-0168).

* A key that is not a UUID is a plain 404: nothing to disclose.
* An unknown id is the same 403 as another account's id (QA-D-036: no existence hint across accounts).
"""
from __future__ import annotations

import uuid
from collections.abc import Callable

from fastapi import Depends, Request
from sqlalchemy.engine import Connection

from app.core.errors import NOT_FOUND, PERMISSION_DENIED, VALIDATION_FAILED, AppError, FieldError
from app.core.permissions import AuthzContext, authorize
from app.modules.auth.deps import AuthUser, auth_db, current_user
from app.modules.harvest import service

_DENIED = "접근 권한이 없습니다"


def harvest_gate(permission_code: str, path_param: str = "harvest_log_id") -> Callable[..., AuthzContext]:
    def dependency(
        request: Request, user: AuthUser = Depends(current_user), conn: Connection = Depends(auth_db)
    ) -> AuthzContext:
        try:
            key = uuid.UUID(str(request.path_params[path_param]))
        except ValueError:
            raise AppError(NOT_FOUND, "resource not found") from None
        try:
            scope = service.get_harvest_scope(conn, key)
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
        ctx = authorize(conn, user.app_user_id, permission_code, farm)
        service.ensure_harvest_access(conn, ctx, key)
        return ctx

    dependency.permission_code = permission_code  # type: ignore[attr-defined]  # read by the route linter
    return dependency
