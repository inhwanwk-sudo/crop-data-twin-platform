"""Permission gate of the routes whose path names a work log (``/work-logs/{work_log_id}``; WO-209).

Same contract as the gates of the usage modules: the log's cycle fixes the account (a ``farm_business_id`` query for
another account is 403), roles and scopes are evaluated for that account, FIELD_WORKER (ASSIGNED_FIELDS) needs a current
assignment on the log's cycle (ADR-0168). A key that is not a UUID is a plain 404; an unknown id is the same 403 as
another account's id (QA-D-036). Writing rules that depend on the author (FIELD_WORKER: own log only) and the
administrator-only conflict resolution are judged in the service, which every caller shares.
"""
from __future__ import annotations

import uuid
from collections.abc import Callable

from fastapi import Depends, Request
from sqlalchemy.engine import Connection

from app.core.errors import NOT_FOUND, PERMISSION_DENIED, VALIDATION_FAILED, AppError, FieldError
from app.core.permissions import AuthzContext, authorize
from app.modules.auth.deps import AuthUser, auth_db, current_user
from app.modules.work_log import ensure_log_access, get_work_log_scope

_DENIED = "접근 권한이 없습니다"


def edit_gate(permission_code: str) -> Callable[..., AuthzContext]:
    def dependency(
        request: Request, user: AuthUser = Depends(current_user), conn: Connection = Depends(auth_db)
    ) -> AuthzContext:
        try:
            log_id = uuid.UUID(str(request.path_params["work_log_id"]))
        except ValueError:
            raise AppError(NOT_FOUND, "resource not found") from None
        try:
            scope = get_work_log_scope(conn, log_id)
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
        ensure_log_access(conn, ctx, log_id)
        return ctx

    dependency.permission_code = permission_code  # type: ignore[attr-defined]  # read by the route linter
    return dependency
