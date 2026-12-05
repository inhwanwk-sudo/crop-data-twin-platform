"""Close endpoints (API spec Core v1.26 section 14, 0.5.3; ADR-0177 decision 2; WO-310).

* ``POST /farm-businesses/{id}/close-monthly``       CLOSE_PERIOD_CLOSE (FARM_OWNER)             FR-AUTH-20
* ``POST /crop-cycles/{id}/close-season``            CLOSE_PERIOD_CLOSE, FARM_OWNER only (ADR-0102)  FR-AUTH-21
* ``POST /close-periods/{id}/reopen-requests``       CLOSE_PERIOD_REOPEN_REQUEST (FARM_MANAGER, FARM_OWNER)  FR-AUTH-22
* ``POST /close-periods/{id}/reopen``                CLOSE_PERIOD_REOPEN (FARM_OWNER, SYS_ADMIN)  FR-AUTH-22
* ``GET /close-periods/reopen-requests?status=REQUESTED``  CLOSE_PERIOD_REOPEN_REQUEST  FR-AUTH-22
* ``GET /farm-businesses/{id}/close-status?month=YYYY-MM`` CROP_CYCLE_VIEW (read only)  FR-WORK-09

The four POSTs are money/approval endpoints of 0.5.3: ``IdempotentRoute`` plus the prep-account block. Responses carry
no money field. The router commits once per request. No ``from __future__ import annotations`` (FastAPI).
"""
import uuid
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.engine import Connection

from app.core.errors import INVALID_QUERY, AppError, FieldError
from app.core.idempotency import IdempotentRoute
from app.core.permissions import AuthzContext, require_permission
from app.modules.auth.deps import auth_db
from app.modules.close_period import rules, schemas, service
from app.modules.close_period.gates import cycle_gate, farm_gate, period_gate
from app.modules.crop_cycle import visible_cycle_ids

_db = Depends(auth_db)
_month_gate = Depends(farm_gate("CLOSE_PERIOD_CLOSE"))
_season_gate = Depends(cycle_gate("CLOSE_PERIOD_CLOSE"))
_request_gate = Depends(period_gate("CLOSE_PERIOD_REOPEN_REQUEST"))
_approve_gate = Depends(period_gate("CLOSE_PERIOD_REOPEN", sys_admin_platform=True))
_list_gate = Depends(require_permission("CLOSE_PERIOD_REOPEN_REQUEST", farm_required=True))
_status_gate = Depends(require_permission("CROP_CYCLE_VIEW", farm_required=True))

money = APIRouter(tags=["close_period"], route_class=IdempotentRoute)
plain = APIRouter(tags=["close_period"])


def _bad_query(field: str, message: str) -> AppError:
    return AppError(INVALID_QUERY, message, field_errors=[FieldError(field, "invalid_value", message)])


# @trace FR-AUTH-20
@money.post("/farm-businesses/{farm_business_id}/close-monthly", status_code=201)
def close_monthly(
    farm_business_id: uuid.UUID, body: schemas.CloseMonthly, ctx: AuthzContext = _month_gate, conn: Connection = _db
) -> Any:
    result = service.close_month(conn, ctx, farm_business_id, body.period_year_month)
    conn.commit()
    return result


# @trace FR-AUTH-21
@money.post("/crop-cycles/{crop_cycle_id}/close-season", status_code=201)
def close_season(crop_cycle_id: str, ctx: AuthzContext = _season_gate, conn: Connection = _db) -> Any:
    assert ctx.farm_business_id is not None
    result = service.close_season(conn, ctx, ctx.farm_business_id, crop_cycle_id)
    conn.commit()
    return result


# @trace FR-AUTH-22
@money.post("/close-periods/{close_period_id}/reopen-requests", status_code=201)
def request_reopen(
    close_period_id: str, body: schemas.ReasonBody, ctx: AuthzContext = _request_gate, conn: Connection = _db
) -> Any:
    result = service.request_reopen(conn, ctx, close_period_id, body.reason)
    conn.commit()
    return result


# @trace FR-AUTH-22, FR-WORK-09
@money.post("/close-periods/{close_period_id}/reopen")
def approve_reopen(
    close_period_id: str, body: schemas.ReasonBody, ctx: AuthzContext = _approve_gate, conn: Connection = _db
) -> Any:
    result = service.approve_reopen(conn, ctx, close_period_id, body.reason)
    conn.commit()
    return result


# @trace FR-AUTH-22
@plain.get("/close-periods/reopen-requests")
def list_reopen_requests(
    farm_business_id: uuid.UUID, status: str = "REQUESTED",
    limit: int = Query(service.DEFAULT_LIMIT, ge=1, le=service.MAX_LIMIT), offset: int = Query(0, ge=0),
    ctx: AuthzContext = _list_gate, conn: Connection = _db,
) -> Any:
    if status != "REQUESTED":
        raise _bad_query("status", "status must be REQUESTED")
    return service.list_reopen_requests(conn, farm_business_id, limit=limit, offset=offset)


# @trace FR-WORK-09
@plain.get("/farm-businesses/{farm_business_id}/close-status")
def close_status(
    farm_business_id: uuid.UUID, month: str | None = None, ctx: AuthzContext = _status_gate, conn: Connection = _db
) -> Any:
    try:
        ym = rules.parse_year_month(month)
    except ValueError as exc:
        raise _bad_query("month", str(exc)) from None
    return service.close_status(conn, farm_business_id, ym, visible_cycle_ids(conn, ctx))


router = APIRouter()
router.include_router(money)
router.include_router(plain)
