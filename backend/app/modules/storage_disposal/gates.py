"""Permission gates of the disposal routes whose path names a row (WO-408; ADR-0168, QA-D-036).

* ``lot_gate`` (``/storage-lots/{storage_lot_id}/disposals``): the lot's crop cycle fixes the account (a
  ``farm_business_id`` query naming another account is 403), roles and scopes are evaluated for that account, and
  FIELD_WORKER (ASSIGNED_FIELDS) needs a current assignment on the cycle.
* ``txn_gate`` (``/inventory-txns/{inventory_txn_id}/...``): the stock event's lot, then its
  cycle, fix the account. With ``approval=True`` the prep-account state check (FR-AUTH-06) is applied
  (API spec 0.5.3: money/approval endpoints).

A key that cannot be an id is a plain 404. An unknown id is the same 403 as another account's id (no existence hint
across accounts). Both set ``permission_code`` on the dependency so the route linter and the permission
matrix can read it.
"""
from __future__ import annotations

import uuid
from collections.abc import Callable

from fastapi import Depends, Request
from sqlalchemy.engine import Connection

from app.core.errors import NOT_FOUND, PERMISSION_DENIED, VALIDATION_FAILED, AppError, FieldError
from app.core.permissions import AuthzContext, authorize
from app.core.state_check import require_operational_account
from app.modules.auth.deps import AuthUser, auth_db, current_user
from app.modules.crop_cycle import ensure_cycle_access
from app.modules.storage_disposal import service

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


def _key(request: Request, path_param: str) -> uuid.UUID:
    try:
        return uuid.UUID(str(request.path_params[path_param]))
    except ValueError:
        raise AppError(NOT_FOUND, "resource not found") from None


def lot_gate(permission_code: str, path_param: str = "storage_lot_id") -> Callable[..., AuthzContext]:
    def dependency(
        request: Request, user: AuthUser = Depends(current_user), conn: Connection = Depends(auth_db)
    ) -> AuthzContext:
        key = _key(request, path_param)
        try:
            scope = service.lot_scope(conn, key)
        except AppError as exc:
            raise AppError(PERMISSION_DENIED, _DENIED) from exc
        farm = scope.farm_business_id
        if farm is None:
            raise AppError(PERMISSION_DENIED, _DENIED)
        _named_farm_matches(request, farm)
        ctx = authorize(conn, user.app_user_id, permission_code, farm)
        try:
            ensure_cycle_access(conn, ctx, scope.crop_cycle_id)
        except AppError as exc:
            raise AppError(PERMISSION_DENIED, _DENIED) from exc
        return ctx

    dependency.permission_code = permission_code  # type: ignore[attr-defined]  # read by the route linter
    return dependency


def txn_gate(
    permission_code: str, path_param: str = "inventory_txn_id", *, approval: bool = False
) -> Callable[..., AuthzContext]:
    def dependency(
        request: Request, user: AuthUser = Depends(current_user), conn: Connection = Depends(auth_db)
    ) -> AuthzContext:
        key = _key(request, path_param)
        try:
            scope = service.txn_scope(conn, key).lot
        except AppError as exc:
            raise AppError(PERMISSION_DENIED, _DENIED) from exc
        farm = scope.farm_business_id
        if farm is None:
            raise AppError(PERMISSION_DENIED, _DENIED)
        _named_farm_matches(request, farm)
        ctx = authorize(conn, user.app_user_id, permission_code, farm,
                        state_check=require_operational_account if approval else None)
        try:
            ensure_cycle_access(conn, ctx, scope.crop_cycle_id)
        except AppError as exc:
            raise AppError(PERMISSION_DENIED, _DENIED) from exc
        return ctx

    dependency.permission_code = permission_code  # type: ignore[attr-defined]  # read by the route linter
    return dependency
