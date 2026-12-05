"""Permission gates of the cost-allocation routes (WO-302).

Both shapes fix the account from the data, never from the caller (like the cost module):

* ``targets_context`` - ``POST /cost-logs/allocations``: the target cycles name the account. Every target must be a
  cycle of ONE account the caller holds the permission in; an unknown cycle answers like another account's cycle
  (403, nothing is disclosed). A farm in the query that is not that account is 403.
* ``group_gate`` - a call on one allocation group (``{allocation_group_id}``): the group's cycles name the account.
  A key that is not a UUID is a plain 404; an unknown id is the same 403 as another account's id (QA-D-036).
"""
from __future__ import annotations

import uuid
from collections.abc import Callable, Sequence

from fastapi import Depends, Request
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core.errors import NOT_FOUND, PERMISSION_DENIED, VALIDATION_FAILED, AppError, FieldError
from app.core.permissions import AuthzContext, StateCheck, authorize
from app.modules.auth.deps import AuthUser, auth_db, current_user
from app.modules.crop_cycle import ensure_cycle_access, get_cycle_scope

_DENIED = "접근 권한이 없습니다"


def deny() -> AppError:
    return AppError(PERMISSION_DENIED, _DENIED)


def _same_farm(conn: Connection, crop_cycle_ids: Sequence[str]) -> uuid.UUID:
    farms: set[uuid.UUID | None] = set()
    for cid in crop_cycle_ids:
        try:
            farms.add(get_cycle_scope(conn, cid).farm_business_id)
        except AppError as exc:
            raise deny() from exc
    only = next(iter(farms)) if len(farms) == 1 else None
    if only is None:  # a cycle without an account, or cycles of several accounts
        raise deny()
    return only


def targets_context(
    conn: Connection, ctx: AuthzContext, crop_cycle_ids: Sequence[str], permission_code: str,
    state_check: StateCheck | None = None,
) -> tuple[AuthzContext, uuid.UUID]:
    """The caller's context for the account that owns every target cycle (403: no such role in that account)."""
    farm = _same_farm(conn, crop_cycle_ids)
    if ctx.farm_business_id is not None and ctx.farm_business_id != farm:
        raise deny()
    ctx_farm = authorize(conn, ctx.user_id, permission_code, farm, state_check=state_check)
    for cid in crop_cycle_ids:
        ensure_cycle_access(conn, ctx_farm, cid)
    return ctx_farm, farm


def group_cycle_ids(conn: Connection, group_id: uuid.UUID) -> list[str]:
    rows = conn.execute(
        text(
            """SELECT DISTINCT crop_cycle_id FROM cost_log
                WHERE allocation_group_id = :g AND cost_origin = 'ALLOCATED' ORDER BY crop_cycle_id"""
        ),
        {"g": group_id},
    )
    return [r[0] for r in rows]


def group_gate(
    permission_code: str, state_check: StateCheck | None = None
) -> Callable[..., AuthzContext]:
    def dependency(
        request: Request, user: AuthUser = Depends(current_user), conn: Connection = Depends(auth_db)
    ) -> AuthzContext:
        try:
            key = uuid.UUID(str(request.path_params["allocation_group_id"]))
        except ValueError:
            raise AppError(NOT_FOUND, "resource not found") from None
        cycles = group_cycle_ids(conn, key)
        if not cycles:
            raise deny()
        farm = _same_farm(conn, cycles)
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
                raise deny()
        ctx = authorize(conn, user.app_user_id, permission_code, farm, state_check=state_check)
        for cid in cycles:
            ensure_cycle_access(conn, ctx, cid)
        return ctx

    dependency.permission_code = permission_code  # type: ignore[attr-defined]  # read by the route linter
    return dependency
