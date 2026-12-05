"""Permission gates of the AI advice routes whose path names a row (WO-403; ADR-0168, QA-D-036).

The row's crop cycle fixes the account: roles and scopes are judged for that account, a
``farm_business_id`` query naming
another account is 403, a FIELD_WORKER needs a current assignment on the cycle, a key that is not a UUID is 404, and an
unknown id answers like another account's id (403, no existence hint). Each gate sets ``permission_code`` so the route
linter and the permission matrix can read it.
"""
from __future__ import annotations

import uuid
from collections.abc import Callable

from fastapi import Depends, Request
from sqlalchemy.engine import Connection

from app.core.errors import NOT_FOUND, PERMISSION_DENIED, VALIDATION_FAILED, AppError, FieldError
from app.core.permissions import AuthzContext, authorize
from app.modules.auth.deps import AuthUser, auth_db, current_user
from app.modules.crop_cycle import ensure_cycle_access
from app.modules.pest_ai import service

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


def _gate(permission_code: str, path_param: str, locate: Callable[[Connection, uuid.UUID], tuple[uuid.UUID, str]]
          ) -> Callable[..., AuthzContext]:
    def dependency(
        request: Request, user: AuthUser = Depends(current_user), conn: Connection = Depends(auth_db)
    ) -> AuthzContext:
        try:
            key = uuid.UUID(str(request.path_params[path_param]))
        except ValueError:
            raise AppError(NOT_FOUND, "resource not found") from None
        try:
            farm, cycle = locate(conn, key)
        except AppError as exc:
            raise AppError(PERMISSION_DENIED, _DENIED) from exc
        _named_farm_matches(request, farm)
        ctx = authorize(conn, user.app_user_id, permission_code, farm)
        try:
            ensure_cycle_access(conn, ctx, cycle)
        except AppError as exc:
            raise AppError(PERMISSION_DENIED, _DENIED) from exc
        return ctx

    dependency.permission_code = permission_code  # type: ignore[attr-defined]  # read by the route linter
    return dependency


def _locate_pest_log(conn: Connection, key: uuid.UUID) -> tuple[uuid.UUID, str]:
    scope = service.pest_log_scope(conn, key)
    return scope.farm_business_id, scope.crop_cycle_id


def _locate_response(conn: Connection, key: uuid.UUID) -> tuple[uuid.UUID, str]:
    scope = service.response_scope(conn, key)
    return scope.farm_business_id, scope.crop_cycle_id


def pest_log_gate(permission_code: str) -> Callable[..., AuthzContext]:
    """``/pest-logs/{pest_log_id}/...``"""
    return _gate(permission_code, "pest_log_id", _locate_pest_log)


def response_gate(permission_code: str) -> Callable[..., AuthzContext]:
    """``/ai-responses/{response_id}...``"""
    return _gate(permission_code, "response_id", _locate_response)
