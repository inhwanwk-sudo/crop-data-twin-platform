"""Permission gates of the labor routes whose path names a row (WO-207).

Like ``material_usage.gates.usage_gate``: the work log's cycle fixes the account (a ``farm_business_id`` query for
another account is 403), roles and scopes are evaluated for that account, and FIELD_WORKER (ASSIGNED_FIELDS) needs a
current assignment on the cycle (ADR-0168). ``path_param`` names the id in the path: a work log id for
``/work-logs/{work_log_id}/labor``, a usage id for ``/labor-usages/{labor_usage_id}`` or a rate id for
``/labor/standard-rates/{labor_rate_id}/end`` (``rate_gate``).

* A key that is not a UUID is a plain 404: nothing to disclose.
* An unknown id is the same 403 as another account's id (QA-D-036: no existence hint across accounts). A platform
  default
  rate row (no account) is 403 for everybody here: it is not an account's to change.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable

from fastapi import Depends, Request
from sqlalchemy.engine import Connection

from app.core.errors import NOT_FOUND, PERMISSION_DENIED, VALIDATION_FAILED, AppError, FieldError
from app.core.permissions import AuthzContext, authorize
from app.modules.auth.deps import AuthUser, auth_db, current_user
from app.modules.labor import service
from app.modules.work_log import LogScope, ensure_log_access, get_work_log_scope

_DENIED = "접근 권한이 없습니다"


def _path_uuid(request: Request, path_param: str) -> uuid.UUID:
    try:
        return uuid.UUID(str(request.path_params[path_param]))
    except ValueError:
        raise AppError(NOT_FOUND, "resource not found") from None


def _check_query_farm(request: Request, farm: uuid.UUID) -> None:
    q = request.query_params.get("farm_business_id")
    if not q:
        return
    try:
        given = uuid.UUID(q)
    except ValueError:
        raise AppError(
            VALIDATION_FAILED,
            "farm_business_id must be a UUID",
            field_errors=[FieldError("farm_business_id", "invalid_uuid", "UUID 형식이 아닙니다")],
        ) from None
    if given != farm:
        raise AppError(PERMISSION_DENIED, _DENIED)


def labor_gate(permission_code: str, path_param: str) -> Callable[..., AuthzContext]:
    def dependency(
        request: Request, user: AuthUser = Depends(current_user), conn: Connection = Depends(auth_db)
    ) -> AuthzContext:
        key = _path_uuid(request, path_param)
        try:
            scope: LogScope = (
                get_work_log_scope(conn, key)
                if path_param == "work_log_id"
                else service.get_labor_usage_scope(conn, key)
            )
        except AppError as exc:
            raise AppError(PERMISSION_DENIED, _DENIED) from exc
        farm = scope.farm_business_id
        if farm is None:
            raise AppError(PERMISSION_DENIED, _DENIED)
        _check_query_farm(request, farm)
        ctx = authorize(conn, user.app_user_id, permission_code, farm)
        ensure_log_access(conn, ctx, scope.work_log_id)
        return ctx

    dependency.permission_code = permission_code  # type: ignore[attr-defined]  # read by the route linter
    return dependency


def rate_gate(permission_code: str, path_param: str = "labor_rate_id") -> Callable[..., AuthzContext]:
    def dependency(
        request: Request, user: AuthUser = Depends(current_user), conn: Connection = Depends(auth_db)
    ) -> AuthzContext:
        key = _path_uuid(request, path_param)
        try:
            farm = service.get_rate_farm(conn, key)
        except AppError as exc:
            raise AppError(PERMISSION_DENIED, _DENIED) from exc
        if farm is None:
            raise AppError(PERMISSION_DENIED, _DENIED)
        _check_query_farm(request, farm)
        return authorize(conn, user.app_user_id, permission_code, farm)

    dependency.permission_code = permission_code  # type: ignore[attr-defined]
    return dependency
