"""Sales endpoints (API spec Core v1.26 section 11 DOM-16, 0.5.3; WO-304).

* ``POST /sales-logs``, ``PATCH /sales-logs/{id}``, ``POST /sales-logs/{id}/cancel``  money endpoints of 0.5.3: the
  ``IdempotentRoute`` router (Idempotency-Key required), SALES_CREATE, prep accounts blocked (FR-AUTH-06), PATCH with
  the ``updated_at`` optimistic lock, closing lock on ``sold_at`` (ADR-0069).
* ``GET /sales-logs?crop_cycle_id=``   SALES_VIEW.
* ``POST /sales-orders``              SALES_CREATE (not on the 0.5.3 list: no idempotency key).

FIELD_WORKER holds no SALES permission (403, also with money fields in the body); the sensitive-field filter stays on
for any later role. The router commits once. No ``from __future__ import annotations``: FastAPI needs real annotations.
"""
import uuid
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.engine import Connection

from app.core.errors import PERMISSION_DENIED, AppError
from app.core.idempotency import IdempotentRoute
from app.core.permissions import AuthzContext, authorize, require_permission
from app.core.sensitive import FIELD_WORKER_HIDDEN_FIELDS, filter_sensitive
from app.core.state_check import require_operational_account
from app.modules.auth.deps import auth_db
from app.modules.crop_cycle import ensure_cycle_access, get_cycle_scope
from app.modules.sales import gates, schemas, service

_HIDDEN = FIELD_WORKER_HIDDEN_FIELDS | {"sales_amount", "order_price_amount"}
_db = Depends(auth_db)
_create = Depends(require_permission("SALES_CREATE"))
_view = Depends(require_permission("SALES_VIEW"))
_write_row = Depends(gates.sales_gate("SALES_CREATE"))

money = APIRouter(tags=["sales"], route_class=IdempotentRoute)
plain = APIRouter(tags=["sales"])


def _hide(ctx: AuthzContext, data: Any) -> Any:
    return filter_sensitive(ctx.sensitive_roles, data, _HIDDEN)


# @trace FR-SALE-01, FR-SALE-06
@money.post("/sales-logs", status_code=201)
def create_sales_log(
    body: schemas.SalesLogCreate, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _create,
    conn: Connection = _db,
) -> Any:
    result = service.create_sales_log(conn, ctx, body)
    conn.commit()
    return _hide(ctx, result)


# @trace FR-SALE-07, FR-SALE-06
@money.patch("/sales-logs/{sales_log_id}")
def correct_sales_log(
    sales_log_id: str, body: schemas.SalesLogPatch, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _write_row, conn: Connection = _db,
) -> Any:
    result = service.update_sales_log(conn, ctx, sales_log_id, body)
    conn.commit()
    return _hide(ctx, result)


# @trace FR-SALE-07
@money.post("/sales-logs/{sales_log_id}/cancel")
def cancel_sales_log(
    sales_log_id: str, body: schemas.CancelBody, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _write_row, conn: Connection = _db,
) -> Any:
    result = service.cancel_sales_log(conn, ctx, sales_log_id, body.reason)
    conn.commit()
    return _hide(ctx, result)


# @trace FR-SALE-01
@plain.get("/sales-logs")
def list_sales_logs(
    crop_cycle_id: str | None = None, include_cancelled: bool = False,
    limit: int = Query(service.DEFAULT_LIMIT, ge=1, le=service.MAX_LIMIT), offset: int = Query(0, ge=0),
    farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _view, conn: Connection = _db,
) -> Any:
    cycle = service.parse_list_query(crop_cycle_id=crop_cycle_id)
    try:
        farm = get_cycle_scope(conn, cycle).farm_business_id
    except AppError as exc:
        raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다") from exc
    if farm is None or (ctx.farm_business_id is not None and ctx.farm_business_id != farm):
        raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다")
    ctx_farm = authorize(conn, ctx.user_id, "SALES_VIEW", farm, state_check=require_operational_account)
    ensure_cycle_access(conn, ctx_farm, cycle)
    data = service.list_for_api(conn, cycle, include_cancelled=include_cancelled, limit=limit, offset=offset)
    return _hide(ctx_farm, data)


# @trace FR-SALE-02
@plain.post("/sales-orders", status_code=201)
def create_sales_order(
    body: schemas.SalesOrderCreate, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _create,
    conn: Connection = _db,
) -> Any:
    result = service.create_order(conn, ctx, body)
    conn.commit()
    return _hide(ctx, result)


router = APIRouter()
router.include_router(money)
router.include_router(plain)
