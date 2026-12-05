"""Reusable business-state checks for ``require_permission(..., state_check=...)`` (WO-104b; FR-AUTH-06, ADR-0032).

The fourth step of the permission intersection is the business state. ``require_operational_account`` blocks the
FARM_STARTUP_PREP (prep) account type from real operations until it is converted
(``POST /farm-businesses/{id}/convert``); the 403 is the same everywhere. See ``core/README.md`` for who must use it.
"""
from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core.errors import PERMISSION_DENIED, AppError
from app.core.permissions import AuthzContext

PREP_TYPE = "FARM_STARTUP_PREP"
PREP_BLOCKED_MESSAGE = "준비 계정(FARM_STARTUP_PREP)은 정식 영농경영계정으로 전환한 뒤 이용할 수 있습니다"


def require_operational_account(conn: Connection, ctx: AuthzContext) -> None:
    """403 ``PERMISSION_DENIED`` when the account of the call is still a prep account. A farm-agnostic call is checked
    on every farm of the granting roles (most restrictive reading)."""
    farms = [ctx.farm_business_id] if ctx.farm_business_id is not None else list(ctx.farm_business_ids)
    if not farms:
        return
    blocked = conn.execute(
        text("SELECT 1 FROM farm_business WHERE farm_business_id = ANY(CAST(:f AS uuid[])) AND business_type = :t"),
        {"f": [str(f) for f in farms], "t": PREP_TYPE},
    ).first()
    if blocked is not None:
        raise AppError(PERMISSION_DENIED, PREP_BLOCKED_MESSAGE)
