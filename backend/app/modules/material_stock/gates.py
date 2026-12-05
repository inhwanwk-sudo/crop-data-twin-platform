"""Permission gates of the stock routes (WO-206).

* ``safety_row_gate``  ``/materials/safety-stocks/{material_safety_stock_id}``: the ROW's account fixes the farm (a
  ``farm_business_id`` query for another account is 403), an unknown id is the same 403 as another account's id
  (QA-D-036), a key that is not a UUID is a plain 404.
* ``cycle_query_gate`` ``/materials/cost-summary?crop_cycle_id=``: the cycle's account fixes the farm; FIELD_WORKER
  (ASSIGNED_FIELDS) would need a current assignment on the cycle (the permission is not granted to him anyway).
* ``authorize_body_farm`` for the POSTs that carry ``farm_business_id`` in the body: the route declares a farm-agnostic
  permission dependency (route linter, first deny for roles that hold the code nowhere) and the handler re-authorizes
  for the body's farm; a ``farm_business_id`` query that differs from the body's farm is 403.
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
from app.modules.crop_cycle import ensure_cycle_access, get_cycle_scope
from app.modules.material_stock import safety

_DENIED = "접근 권한이 없습니다"
_CYCLE_RE = re.compile(r"^[0-9]{4}-[^-/\s]+-[^-/\s]+-[^-/\s]+-[^-/\s]+-[0-9]{4}$")


def _query_farm(request: Request) -> uuid.UUID | None:
    q = request.query_params.get("farm_business_id")
    if not q:
        return None
    try:
        return uuid.UUID(q)
    except ValueError:
        raise AppError(
            VALIDATION_FAILED, "farm_business_id must be a UUID",
            field_errors=[FieldError("farm_business_id", "invalid_uuid", "UUID 형식이 아닙니다")],
        ) from None


def authorize_body_farm(
    conn: Connection, request: Request, user: AuthUser, permission_code: str, farm: uuid.UUID
) -> AuthzContext:
    named = _query_farm(request)
    if named is not None and named != farm:
        raise AppError(PERMISSION_DENIED, _DENIED)
    return authorize(conn, user.app_user_id, permission_code, farm)


def safety_row_gate(permission_code: str) -> Callable[..., AuthzContext]:
    def dependency(
        request: Request, user: AuthUser = Depends(current_user), conn: Connection = Depends(auth_db)
    ) -> AuthzContext:
        try:
            key = uuid.UUID(str(request.path_params["material_safety_stock_id"]))
        except ValueError:
            raise AppError(NOT_FOUND, "resource not found") from None
        try:
            farm = safety.get_safety_stock_farm(conn, key)
        except AppError as exc:
            raise AppError(PERMISSION_DENIED, _DENIED) from exc
        named = _query_farm(request)
        if named is not None and named != farm:
            raise AppError(PERMISSION_DENIED, _DENIED)
        return authorize(conn, user.app_user_id, permission_code, farm)

    dependency.permission_code = permission_code  # type: ignore[attr-defined]  # read by the route linter
    return dependency


def cycle_query_gate(permission_code: str) -> Callable[..., AuthzContext]:
    def dependency(
        request: Request, user: AuthUser = Depends(current_user), conn: Connection = Depends(auth_db)
    ) -> AuthzContext:
        named = _query_farm(request)
        cycle_id = request.query_params.get("crop_cycle_id") or ""
        if not _CYCLE_RE.match(cycle_id):
            if named is not None:
                authorize(conn, user.app_user_id, permission_code, named)  # roles first: no hint to outsiders
            raise AppError(
                VALIDATION_FAILED, "crop_cycle_id is required",
                field_errors=[FieldError("crop_cycle_id", "invalid", "작형 ID(crop_cycle_id)가 필요합니다")],
            )
        try:
            farm = get_cycle_scope(conn, cycle_id).farm_business_id
        except AppError as exc:
            raise AppError(PERMISSION_DENIED, _DENIED) from exc
        if farm is None or (named is not None and named != farm):
            raise AppError(PERMISSION_DENIED, _DENIED)
        ctx = authorize(conn, user.app_user_id, permission_code, farm)
        ensure_cycle_access(conn, ctx, cycle_id)
        return ctx

    dependency.permission_code = permission_code  # type: ignore[attr-defined]  # read by the route linter
    return dependency
