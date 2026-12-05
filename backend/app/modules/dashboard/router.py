"""Dashboard endpoint (API spec Core v1.26 section 13; WO-309).

``GET /dashboard/worker?farm_business_id=&period=`` (WORK_LOG_VIEW) is the money-free worker view.

``GET /dashboard/metrics?farm_business_id=&scope=field|crop|farm_business&period=<season year>&basis=CASH|MANAGEMENT``
needs PROFIT_VIEW in the named account (FARM_OWNER, FARM_MANAGER, SALES_MANAGER, ACCOUNT_MANAGER); FIELD_WORKER,
CONSULTANT and SYS_ADMIN hold no code, so they get 403 before anything is read. The body differs by role (the keys of a
view that the role does not hold are absent, not blank) and the FIELD_WORKER filter stays on for any later role.
No ``from __future__ import annotations``: FastAPI needs real annotations.
"""
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.engine import Connection

from app.core.errors import INVALID_QUERY, AppError, FieldError
from app.core.permissions import AuthzContext, require_permission
from app.core.sensitive import FIELD_WORKER_HIDDEN_FIELDS, filter_sensitive
from app.modules.auth.deps import auth_db
from app.modules.dashboard import rules, service
from app.modules.dashboard.rules import MONEY_KEYS

_HIDDEN = FIELD_WORKER_HIDDEN_FIELDS | MONEY_KEYS | {"totals", "groups", "approvals", "extended"}
_gate = Depends(require_permission("PROFIT_VIEW", farm_required=True))
_db = Depends(auth_db)

router = APIRouter(tags=["dashboard"])


# @trace FR-PROFIT-03, FR-PROFIT-05
@router.get("/dashboard/metrics")
def get_metrics(
    scope: str | None = None, period: str | None = None, basis: str | None = None, profit_basis: str | None = None,
    farm_business_id: str | None = None, ctx: AuthzContext = _gate, conn: Connection = _db,
) -> Any:
    chosen_scope = rules.parse_scope(scope)
    year = rules.parse_period(period, service.today_seoul())
    given = {rules.parse_basis(v) for v in (basis, profit_basis) if v is not None}
    if len(given) > 1:
        msg = "basis와 profit_basis가 서로 다릅니다"
        raise AppError(INVALID_QUERY, msg, field_errors=[FieldError("profit_basis", "conflict", msg)])
    chosen_basis = given.pop() if given else rules.DEFAULT_BASIS
    if ctx.farm_business_id is None:  # farm_required=True makes this unreachable
        raise AppError(INVALID_QUERY, "farm_business_id is required")
    result = service.build_metrics(conn, ctx, ctx.farm_business_id, chosen_scope, year, chosen_basis)
    conn.commit()
    return filter_sensitive(ctx.sensitive_roles, result, _HIDDEN)


_worker_gate = Depends(require_permission("WORK_LOG_VIEW", farm_required=True))


# @trace FR-PROFIT-05
@router.get("/dashboard/worker")
def get_worker_dashboard(
    period: str | None = None, farm_business_id: str | None = None, ctx: AuthzContext = _worker_gate,
    conn: Connection = _db,
) -> Any:
    """Field-worker dashboard (WORK_LOG_VIEW): the caller's own plans and log count on the cycles his data scope
    allows (FIELD_WORKER: assigned cycles only). The body never holds a money key; the filter stays on regardless."""
    year = rules.parse_period(period, service.today_seoul())
    if ctx.farm_business_id is None:  # farm_required=True makes this unreachable
        raise AppError(INVALID_QUERY, "farm_business_id is required")
    result = service.worker_dashboard(conn, ctx, ctx.farm_business_id, year)
    return filter_sensitive(["FIELD_WORKER"], result, _HIDDEN)
