"""Permission gates of the grade-change routes whose path names a row (WO-406).

* ``quality_test_gate`` for ``/quality-tests/{quality_test_id}/...``: the test's cycle fixes the account.
* ``history_gate`` for ``/quality-grade-changes/{history_id}/...``: the request's test, then its cycle, fix the account;
  the prep-account state check (FR-AUTH-06) is applied for the approval endpoints (API spec 0.5.3).

A key that cannot be an id is a plain 404. An unknown id is the same 403 as another account's id (QA-D-036: no existence
hint across accounts). The quality module is reached only through its public function ``get_quality_test`` (PD-33).
"""
from __future__ import annotations

import uuid
from collections.abc import Callable

from fastapi import Depends, Request
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core.errors import NOT_FOUND, PERMISSION_DENIED, VALIDATION_FAILED, AppError, FieldError
from app.core.permissions import AuthzContext, authorize
from app.core.state_check import require_operational_account
from app.modules.auth.deps import AuthUser, auth_db, current_user
from app.modules.crop_cycle import ensure_cycle_access, get_cycle_scope
from app.modules.quality import get_quality_test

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


def _key(request: Request, path_param: str) -> uuid.UUID:
    try:
        return uuid.UUID(str(request.path_params[path_param]))
    except ValueError:
        raise AppError(NOT_FOUND, "resource not found") from None


def scope_of_test(conn: Connection, quality_test_id: uuid.UUID) -> tuple[str, uuid.UUID]:
    """(crop_cycle_id, farm) of a test; 403 for anything unknown (same answer as another account's id)."""
    try:
        cycle_id = str(get_quality_test(conn, quality_test_id)["crop_cycle_id"])
        farm = get_cycle_scope(conn, cycle_id).farm_business_id
    except AppError as exc:
        raise AppError(PERMISSION_DENIED, _DENIED) from exc
    if farm is None:
        raise AppError(PERMISSION_DENIED, _DENIED)
    return cycle_id, farm


def quality_test_gate(permission_code: str, path_param: str = "quality_test_id") -> Callable[..., AuthzContext]:
    def dependency(
        request: Request, user: AuthUser = Depends(current_user), conn: Connection = Depends(auth_db)
    ) -> AuthzContext:
        key = _key(request, path_param)
        cycle_id, farm = scope_of_test(conn, key)
        _named_farm_must_match(request, farm)
        ctx = authorize(conn, user.app_user_id, permission_code, farm)
        ensure_cycle_access(conn, ctx, cycle_id)
        return ctx

    dependency.permission_code = permission_code  # type: ignore[attr-defined]  # read by the route linter
    return dependency


def history_gate(permission_code: str, path_param: str = "history_id") -> Callable[..., AuthzContext]:
    def dependency(
        request: Request, user: AuthUser = Depends(current_user), conn: Connection = Depends(auth_db)
    ) -> AuthzContext:
        key = _key(request, path_param)
        row = conn.execute(text("SELECT quality_test_id FROM quality_test_history WHERE history_id = :h"),
                           {"h": key}).first()
        if row is None:
            raise AppError(PERMISSION_DENIED, _DENIED)
        cycle_id, farm = scope_of_test(conn, row[0])
        _named_farm_must_match(request, farm)
        ctx = authorize(conn, user.app_user_id, permission_code, farm, state_check=require_operational_account)
        ensure_cycle_access(conn, ctx, cycle_id)
        return ctx

    dependency.permission_code = permission_code  # type: ignore[attr-defined]  # read by the route linter
    return dependency
