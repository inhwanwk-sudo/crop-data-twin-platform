"""Permission gates of the close routes that name a crop cycle or a close period (WO-310).

``/crop-cycles/{id}/close-season`` takes its account from the cycle, ``/close-periods/{id}/...`` from the period row. A
``farm_business_id`` query for another account is 403; an unknown id is the same 403 as another account's id (QA-D-036);
a key that is not a UUID is a plain 404. Roles and scopes are evaluated for the row's account with the prep-account
state check (FR-AUTH-06). Reopen approval: a platform SYS_ADMIN without a membership may approve too (ADR-0109 item 2,
approval only; the seed must grant the code to SYS_ADMIN; reason, requester != approver and a waiting request stay
required in the service).
"""
from __future__ import annotations

import uuid
from collections.abc import Callable

from fastapi import Depends, Request
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core.errors import NOT_FOUND, PERMISSION_DENIED, VALIDATION_FAILED, AppError, FieldError
from app.core.permissions import AuthzContext, authorize, require_permission
from app.core.state_check import require_operational_account
from app.modules.auth.deps import AuthUser, auth_db, current_user
from app.modules.close_period import service
from app.modules.crop_cycle import ensure_cycle_access, get_cycle_scope

_DENIED = "접근 권한이 없습니다"
_APPROVE = "CLOSE_PERIOD_REOPEN"


def _deny() -> AppError:
    return AppError(PERMISSION_DENIED, _DENIED)


def _check_farm_query(request: Request, farm: uuid.UUID) -> None:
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
        raise _deny()


def _platform_sys_admin(conn: Connection, user_id: uuid.UUID, code: str) -> bool:
    return bool(conn.execute(
        text("""SELECT EXISTS (SELECT 1 FROM app_user WHERE app_user_id = :u AND is_active
                                  AND primary_role_code = 'SYS_ADMIN')
                    AND EXISTS (SELECT 1 FROM role_permission rp JOIN permission p ON p.permission_id = rp.permission_id
                                 WHERE rp.role_code = 'SYS_ADMIN' AND p.permission_code = :c)"""),
        {"u": user_id, "c": code}).scalar())


def farm_gate(permission_code: str) -> Callable[..., AuthzContext]:
    """Gate of a route whose path names the account (``{farm_business_id}``): a ``farm_business_id`` query that names
    another account is 403 (not silently ignored)."""
    inner = require_permission(permission_code, farm_required=True, state_check=require_operational_account)

    def dependency(request: Request, ctx: AuthzContext = Depends(inner)) -> AuthzContext:
        if ctx.farm_business_id is not None:
            _check_farm_query(request, ctx.farm_business_id)
        return ctx

    dependency.permission_code = permission_code  # type: ignore[attr-defined]
    return dependency


def cycle_gate(permission_code: str, path_param: str = "crop_cycle_id") -> Callable[..., AuthzContext]:
    def dependency(
        request: Request, user: AuthUser = Depends(current_user), conn: Connection = Depends(auth_db)
    ) -> AuthzContext:
        cid = str(request.path_params[path_param])
        try:
            farm = get_cycle_scope(conn, cid).farm_business_id
        except AppError as exc:
            raise _deny() from exc
        if farm is None:
            raise _deny()
        _check_farm_query(request, farm)
        ctx = authorize(conn, user.app_user_id, permission_code, farm, state_check=require_operational_account)
        ensure_cycle_access(conn, ctx, cid)
        return ctx

    dependency.permission_code = permission_code  # type: ignore[attr-defined]  # read by the route linter
    return dependency


def period_gate(
    permission_code: str, path_param: str = "close_period_id", *, sys_admin_platform: bool = False
) -> Callable[..., AuthzContext]:
    def dependency(
        request: Request, user: AuthUser = Depends(current_user), conn: Connection = Depends(auth_db)
    ) -> AuthzContext:
        try:
            key = uuid.UUID(str(request.path_params[path_param]))
        except ValueError:
            raise AppError(NOT_FOUND, "resource not found") from None
        try:
            farm = service.farm_of_period(conn, key)
        except AppError as exc:
            raise _deny() from exc
        if farm is None:
            raise _deny()
        _check_farm_query(request, farm)
        try:
            return authorize(conn, user.app_user_id, permission_code, farm, state_check=require_operational_account)
        except AppError as exc:
            if exc.error_code != PERMISSION_DENIED or not sys_admin_platform \
                    or not _platform_sys_admin(conn, user.app_user_id, permission_code):
                raise
        ctx = AuthzContext(
            user_id=user.app_user_id, permission_code=permission_code, farm_business_id=farm,
            roles=frozenset({"SYS_ADMIN"}), data_scopes=frozenset({"ALL_FARM"}), farm_business_ids=frozenset({farm}),
        )
        require_operational_account(conn, ctx)
        return ctx

    dependency.permission_code = permission_code  # type: ignore[attr-defined]
    return dependency
