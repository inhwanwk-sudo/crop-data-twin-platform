"""Sale confirmation and channel comparison endpoints (API spec Core v1.26 section 11 DOM-16, 0.5.3; WO-305).

* ``POST /sales-logs/{sales_log_id}/confirm``  money/approval endpoint of 0.5.3: ``IdempotentRoute`` (Idempotency-Key
  required), SALES_CONFIRM (FARM_OWNER, SALES_MANAGER), prep accounts blocked (FR-AUTH-06), closing lock on ``sold_at``
  (ADR-0069). First step of the separated approval (BMD-0017); the settlement step is WO-306.
* ``GET /sales-logs/channel-summary?crop_cycle_id=``  SALES_VIEW (FIELD_WORKER holds none: 403, no amount in the body).

The router commits once. No ``from __future__ import annotations``: FastAPI needs real annotations.
"""
import uuid
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.engine import Connection

from app.core.idempotency import IdempotentRoute
from app.core.permissions import AuthzContext, require_permission
from app.core.sensitive import FIELD_WORKER_HIDDEN_FIELDS, filter_sensitive
from app.modules.auth.deps import auth_db
from app.modules.sales_confirm import gates, schemas, service

_HIDDEN = FIELD_WORKER_HIDDEN_FIELDS | {"sales_amount", "deduction_amount", "net_amount", "avg_unit_price", "amount"}
_db = Depends(auth_db)
_view = Depends(require_permission("SALES_VIEW"))
_confirm_gate = Depends(gates.sales_row_gate("SALES_CONFIRM"))

money = APIRouter(tags=["sales"], route_class=IdempotentRoute)
plain = APIRouter(tags=["sales"])


# @trace FR-SALE-04
@money.post("/sales-logs/{sales_log_id}/confirm")
def confirm_sales_log(
    sales_log_id: str, body: schemas.ConfirmBody | None = None, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _confirm_gate, conn: Connection = _db,
) -> Any:
    result = service.confirm_sale(conn, ctx, sales_log_id, None if body is None else body.comment)
    conn.commit()
    return filter_sensitive(ctx.sensitive_roles, result, _HIDDEN)


# @trace FR-SALE-05
@plain.get("/sales-logs/channel-summary")
def channel_summary(
    crop_cycle_id: str | None = None, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _view,
    conn: Connection = _db,
) -> Any:
    cycle = service.parse_cycle_query(crop_cycle_id)
    data = service.channel_summary_for_api(conn, ctx, cycle)
    return filter_sensitive(ctx.sensitive_roles, data, _HIDDEN)


router = APIRouter()
router.include_router(money)
router.include_router(plain)
