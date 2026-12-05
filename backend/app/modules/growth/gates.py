"""Permission gates of the growth routes whose path names a row (WO-401; ADR-0168, QA-D-036).

* ``obs_gate`` (``/growth-observations/{observation_id}...``): the observation's crop cycle fixes the account (a
  ``farm_business_id`` query naming another account is 403), roles and scopes are evaluated for that account, and
  FIELD_WORKER (ASSIGNED_FIELDS) needs a current assignment on the cycle. A key that is not a UUID is a plain 404; an
  unknown id is the same 403 as another account's id (no existence hint across accounts).
* ``cycle_gate`` (``/crop-cycles/{crop_cycle_id}/...``): the same for a cycle id (malformed id 404, unknown id 403).

Both set ``permission_code`` on the dependency so the route linter and the permission matrix can read it.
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
from app.modules.growth import rules, service

_DENIED = "접근 권한이 없습니다"


def _named_farm_matches(request: Request, farm: uuid.UUID) -> None:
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


def obs_gate(permission_code: str, path_param: str = "observation_id") -> Callable[..., AuthzContext]:
    def dependency(
        request: Request, user: AuthUser = Depends(current_user), conn: Connection = Depends(auth_db)
    ) -> AuthzContext:
        try:
            key = uuid.UUID(str(request.path_params[path_param]))
        except ValueError:
            raise AppError(NOT_FOUND, "resource not found") from None
        try:
            scope = service.get_obs_scope(conn, key)
        except AppError as exc:
            raise AppError(PERMISSION_DENIED, _DENIED) from exc
        farm = scope.farm_business_id
        if farm is None:
            raise AppError(PERMISSION_DENIED, _DENIED)
        _named_farm_matches(request, farm)
        ctx = authorize(conn, user.app_user_id, permission_code, farm)
        service.ensure_obs_access(conn, ctx, key)
        return ctx

    dependency.permission_code = permission_code  # type: ignore[attr-defined]  # read by the route linter
    return dependency


def cycle_gate(permission_code: str, path_param: str = "crop_cycle_id") -> Callable[..., AuthzContext]:
    def dependency(
        request: Request, user: AuthUser = Depends(current_user), conn: Connection = Depends(auth_db)
    ) -> AuthzContext:
        cycle_id = str(request.path_params[path_param])
        if not rules.CYCLE_ID_RE.match(cycle_id):
            raise AppError(NOT_FOUND, "resource not found")
        try:
            farm = get_cycle_scope(conn, cycle_id).farm_business_id
        except AppError as exc:
            raise AppError(PERMISSION_DENIED, _DENIED) from exc
        if farm is None:
            raise AppError(PERMISSION_DENIED, _DENIED)
        _named_farm_matches(request, farm)
        ctx = authorize(conn, user.app_user_id, permission_code, farm)
        ensure_cycle_access(conn, ctx, cycle_id)
        return ctx

    dependency.permission_code = permission_code  # type: ignore[attr-defined]  # read by the route linter
    return dependency
