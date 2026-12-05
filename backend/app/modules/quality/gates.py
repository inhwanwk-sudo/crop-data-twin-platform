"""Permission gates of the quality routes whose path names a row (WO-405).

* ``quality_gate`` for ``/quality-tests/{quality_test_id}...``: the test's cycle fixes the account (a
  ``farm_business_id`` query for another account is 403), roles and scopes are evaluated for that account.
* ``cycle_gate`` for ``/crop-cycles/{crop_cycle_id}/quality-rates``: the same for the cycle in the path.

A key that cannot be an id is a plain 404 (nothing to disclose). An unknown id is the same 403 as another account's id
(QA-D-036: no existence hint across accounts).
"""
from __future__ import annotations

import uuid
from collections.abc import Callable

from fastapi import Depends, Request
from sqlalchemy.engine import Connection

from app.core.errors import NOT_FOUND, PERMISSION_DENIED, VALIDATION_FAILED, AppError, FieldError
from app.core.permissions import AuthzContext, authorize
from app.modules.auth.deps import AuthUser, auth_db, current_user
from app.modules.crop_cycle import ensure_cycle_access, get_cycle_scope
from app.modules.quality import schemas, service

_DENIED = "접근 권한이 없습니다"


def _named_farm_must_match(request: Request, farm: uuid.UUID) -> None:
    q = request.query_params.get("farm_business_id")
    if not q:
        return
    try:
        given = uuid.UUID(q)
    except ValueError:
        raise AppError(
            VALIDATION_FAILED, "farm_business_id must be a UUID",
            field_errors=[FieldError("farm_business_id", "invalid_uuid", "UUID 형식이 아닙니다")],
        ) from None
    if given != farm:
        raise AppError(PERMISSION_DENIED, _DENIED)


def quality_gate(permission_code: str, path_param: str = "quality_test_id") -> Callable[..., AuthzContext]:
    def dependency(
        request: Request, user: AuthUser = Depends(current_user), conn: Connection = Depends(auth_db)
    ) -> AuthzContext:
        try:
            key = uuid.UUID(str(request.path_params[path_param]))
        except ValueError:
            raise AppError(NOT_FOUND, "resource not found") from None
        try:
            _, _, farm = service.get_quality_scope(conn, key)
        except AppError as exc:
            raise AppError(PERMISSION_DENIED, _DENIED) from exc
        if farm is None:
            raise AppError(PERMISSION_DENIED, _DENIED)
        _named_farm_must_match(request, farm)
        ctx = authorize(conn, user.app_user_id, permission_code, farm)
        service.ensure_quality_access(conn, ctx, key)
        return ctx

    dependency.permission_code = permission_code  # type: ignore[attr-defined]  # read by the route linter
    return dependency


def cycle_gate(permission_code: str, path_param: str = "crop_cycle_id") -> Callable[..., AuthzContext]:
    def dependency(
        request: Request, user: AuthUser = Depends(current_user), conn: Connection = Depends(auth_db)
    ) -> AuthzContext:
        cycle_id = str(request.path_params[path_param])
        if not schemas.CYCLE_ID_RE.match(cycle_id):
            raise AppError(NOT_FOUND, "resource not found")
        try:
            farm = get_cycle_scope(conn, cycle_id).farm_business_id
        except AppError as exc:
            raise AppError(PERMISSION_DENIED, _DENIED) from exc
        if farm is None:
            raise AppError(PERMISSION_DENIED, _DENIED)
        _named_farm_must_match(request, farm)
        ctx = authorize(conn, user.app_user_id, permission_code, farm)
        ensure_cycle_access(conn, ctx, cycle_id)
        return ctx

    dependency.permission_code = permission_code  # type: ignore[attr-defined]  # read by the route linter
    return dependency
