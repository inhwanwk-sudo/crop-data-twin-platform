"""Permission gate for the routes whose path names a crop cycle (``/crop-cycles/{crop_cycle_id}...``; WO-201).

Same decision as ``require_permission(code, field_param=...)`` of the field module, one level down: the CYCLE's account
fixes the farm (a ``farm_business_id`` query for another account is 403), roles and scopes are evaluated for that farm,
and FIELD_WORKER (ASSIGNED_FIELDS) needs a current assignment on this very cycle (ADR-0168).

* A key that cannot be a ``crop_cycle_id`` (wrong shape) is a plain 404: nothing to disclose.
* An unknown id is the same 403 as another account's id (QA-D-036: no existence hint across accounts).
"""
from __future__ import annotations

import re
import uuid
from collections.abc import Callable

from fastapi import Depends, Request
from sqlalchemy.engine import Connection

from app.core.errors import NOT_FOUND, PERMISSION_DENIED, VALIDATION_FAILED, AppError, FieldError
from app.core.permissions import AuthzContext, authorize
from app.modules.auth.deps import AuthUser, auth_db, current_user
from app.modules.crop_cycle import service

CYCLE_ID_RE = re.compile(r"^[0-9]{4}-[^-/\s]+-[^-/\s]+-[^-/\s]+-[^-/\s]+-[0-9]{4}$")  # DDL 20 shape, path-safe


def cycle_gate(permission_code: str) -> Callable[..., AuthzContext]:
    def dependency(
        request: Request, user: AuthUser = Depends(current_user), conn: Connection = Depends(auth_db)
    ) -> AuthzContext:
        cycle_id = str(request.path_params["crop_cycle_id"])
        if not CYCLE_ID_RE.match(cycle_id):
            raise AppError(NOT_FOUND, "resource not found")
        try:
            scope = service.get_cycle_scope(conn, cycle_id)
        except AppError as exc:
            raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다") from exc
        farm = scope.farm_business_id
        if farm is None:
            raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다")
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
                raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다")
        ctx = authorize(conn, user.app_user_id, permission_code, farm)
        service.ensure_cycle_access(conn, ctx, cycle_id)
        return ctx

    dependency.permission_code = permission_code  # type: ignore[attr-defined]  # read by the route linter
    return dependency
