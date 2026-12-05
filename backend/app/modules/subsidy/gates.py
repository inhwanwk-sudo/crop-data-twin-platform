"""Permission gate of the subsidy route (WO-302): the cycle named in the body names the account, the caller's roles are
evaluated for that account, ASSIGNED_FIELDS narrows to assigned cycles. A farm in the query that is not
the cycle's account is 403. An unknown cycle is the same 403 as another account's cycle (nothing is disclosed)."""
from __future__ import annotations

from sqlalchemy.engine import Connection

from app.core.errors import PERMISSION_DENIED, AppError
from app.core.permissions import AuthzContext, StateCheck, authorize
from app.modules.crop_cycle import CycleScope, ensure_cycle_access, get_cycle_scope


def deny() -> AppError:
    return AppError(PERMISSION_DENIED, "접근 권한이 없습니다")


def cycle_context(
    conn: Connection, ctx: AuthzContext, crop_cycle_id: str, permission_code: str,
    state_check: StateCheck | None = None,
) -> tuple[AuthzContext, CycleScope]:
    try:
        scope = get_cycle_scope(conn, crop_cycle_id)
    except AppError as exc:
        raise deny() from exc
    farm = scope.farm_business_id
    if farm is None or (ctx.farm_business_id is not None and ctx.farm_business_id != farm):
        raise deny()
    ctx_farm = authorize(conn, ctx.user_id, permission_code, farm, state_check=state_check)
    ensure_cycle_access(conn, ctx_farm, crop_cycle_id)
    return ctx_farm, scope
