"""Permission gate for the routes whose path names a work plan (``/work-plans/{work_plan_id}...``; WO-202).

Like ``crop_cycle.gates.cycle_gate`` one level down: the plan's cycle fixes the account (a ``farm_business_id`` query
for another account is 403), roles and scopes are evaluated for that account, and FIELD_WORKER (ASSIGNED_FIELDS) needs
a current assignment on the plan's cycle (ADR-0168) AND must be the assignee of the plan (WORK_PLAN_VIEW is 'own plans'
for a field worker).

* A key that is not a UUID is a plain 404: nothing to disclose.
* An unknown id is the same 403 as another account's id (QA-D-036: no existence hint across accounts).
"""
from __future__ import annotations

import uuid
from collections.abc import Callable

from fastapi import Depends, Request
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core.errors import NOT_FOUND, PERMISSION_DENIED, VALIDATION_FAILED, AppError, FieldError
from app.core.permissions import AuthzContext, authorize
from app.modules.auth.deps import AuthUser, auth_db, current_user
from app.modules.crop_cycle import ensure_cycle_access, get_cycle_scope


def plan_gate(permission_code: str) -> Callable[..., AuthzContext]:
    def dependency(
        request: Request, user: AuthUser = Depends(current_user), conn: Connection = Depends(auth_db)
    ) -> AuthzContext:
        try:
            plan_id = uuid.UUID(str(request.path_params["work_plan_id"]))
        except ValueError:
            raise AppError(NOT_FOUND, "resource not found") from None
        row = conn.execute(
            text("SELECT crop_cycle_id, assignee_id FROM work_plan WHERE work_plan_id = :p"), {"p": plan_id}
        ).first()
        if row is None:
            raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다")
        try:
            scope = get_cycle_scope(conn, row.crop_cycle_id)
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
        ensure_cycle_access(conn, ctx, row.crop_cycle_id)
        if farm in ctx.restricted_farm_ids and (
            row.assignee_id is None or uuid.UUID(str(row.assignee_id)) != ctx.user_id
        ):
            raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다")
        return ctx

    dependency.permission_code = permission_code  # type: ignore[attr-defined]  # read by the route linter
    return dependency
