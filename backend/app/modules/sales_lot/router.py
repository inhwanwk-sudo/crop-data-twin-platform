"""Lot-allocation sales endpoints (API spec Extended v1.10 section 6, DOM-16; WO-409).

* ``GET /sales-logs/{id}/allocations``              SALES_VIEW (FR-SALE-03; allocation rows + lot data, paged)
* ``GET /sales-logs/allocation-suggestion``         SALES_VIEW (FR-SALE-03, FR-SALE-08; FIFO suggestion, read only)

The write side (``POST``, ``PATCH``, ``POST .../cancel`` with ``allocations``) stays on the Core ``sales`` routes, which
call this module's handler through ``sales.lot_hook``; importing this router imports the package, which registers that
handler (so the app, which loads every ``router.py``, always has it). Neither route here is a money/approval endpoint of
0.5.3 (reads: no ``IdempotentRoute``). No ``from __future__ import annotations``: FastAPI needs real annotations.
"""
import uuid
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.engine import Connection

from app.core.errors import PERMISSION_DENIED, AppError
from app.core.permissions import AuthzContext, authorize, require_permission
from app.core.state_check import require_operational_account
from app.modules.auth.deps import auth_db
from app.modules.crop_cycle import ensure_cycle_access, get_cycle_scope
from app.modules.sales_lot import gates, rules, service

router = APIRouter(tags=["sales-lot"])

_db = Depends(auth_db)
_view = Depends(require_permission("SALES_VIEW"))
_view_sale = Depends(gates.sale_gate("SALES_VIEW"))
_DENIED = "접근 권한이 없습니다"


# @trace FR-SALE-03, FR-SALE-08
@router.get("/sales-logs/allocation-suggestion")
def allocation_suggestion(
    crop_cycle_id: str | None = None, sold_qty: str | None = None, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _view, conn: Connection = _db,
) -> Any:
    cycle, qty = service.parse_suggestion_query(crop_cycle_id, sold_qty)
    try:
        farm = get_cycle_scope(conn, cycle).farm_business_id
    except AppError as exc:
        raise AppError(PERMISSION_DENIED, _DENIED) from exc
    if farm is None or (ctx.farm_business_id is not None and ctx.farm_business_id != farm):
        raise AppError(PERMISSION_DENIED, _DENIED)
    ctx_farm = authorize(conn, ctx.user_id, "SALES_VIEW", farm, state_check=require_operational_account)
    ensure_cycle_access(conn, ctx_farm, cycle)
    return service.suggest_allocation(conn, cycle, qty)


# @trace FR-SALE-03
@router.get("/sales-logs/{sales_log_id}/allocations")
def sale_allocations(
    sales_log_id: str, limit: int = Query(rules.DEFAULT_LIMIT, ge=1, le=rules.MAX_LIMIT), offset: int = Query(0, ge=0),
    farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _view_sale, conn: Connection = _db,
) -> Any:
    items = service.allocations_of_sale(conn, sales_log_id)
    return {
        "sales_log_id": str(uuid.UUID(sales_log_id)), "items": items[offset:offset + limit], "total": len(items),
        "limit": limit, "offset": offset, "total_allocated_qty": float(sum(i["allocated_qty"] for i in items)),
    }
