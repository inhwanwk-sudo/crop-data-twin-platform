"""Settlement endpoints (API spec Core v1.26 section 12 DOM-17, 0.5.3; WO-306).

* ``POST /sales-logs/{sales_log_id}/settlement``  money/approval endpoint of 0.5.3: ``IdempotentRoute`` (Idempotency-Key
  required), SETTLEMENT_CONFIRM (FARM_OWNER, SALES_MANAGER, ACCOUNT_MANAGER), prep accounts blocked (FR-AUTH-06), second
  step of the separated approval (BMD-0017: not the sale's confirmer), closing lock on the sale's ``sold_at``
  (ADR-0073).
* ``POST /settlements/{settlement_log_id}/cancel``  same route class; PENDING needs SETTLEMENT_CONFIRM, a CONFIRMED
  settlement SETTLEMENT_CANCEL (FARM_OWNER only) and no live payment (ADR-0054).

FIELD_WORKER holds no SETTLEMENT permission (403, also with money fields in the body); the sensitive-field filter stays
on for any later role. The router commits once. No ``from __future__ import annotations``: FastAPI needs real
annotations.
"""
import uuid
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.engine import Connection

from app.core.idempotency import IdempotentRoute
from app.core.permissions import AuthzContext
from app.core.sensitive import FIELD_WORKER_HIDDEN_FIELDS, filter_sensitive
from app.modules.auth.deps import auth_db
from app.modules.settlement import gates, schemas, service

_HIDDEN = FIELD_WORKER_HIDDEN_FIELDS | {
    "settlement_amount", "commission_amount", "transport_cost_amount", "other_deduction_amount", "sales_amount",
    "deduction_total", "amount",
}
_db = Depends(auth_db)
_confirm_gate = Depends(gates.sale_gate("SETTLEMENT_CONFIRM"))
_cancel_gate = Depends(gates.settlement_gate("SETTLEMENT_CONFIRM"))

money = APIRouter(tags=["settlement"], route_class=IdempotentRoute)


# @trace FR-SETTLE-01, FR-SETTLE-04
@money.post("/sales-logs/{sales_log_id}/settlement", status_code=201)
def confirm_settlement(
    sales_log_id: str, body: schemas.SettlementCreate, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _confirm_gate, conn: Connection = _db,
) -> Any:
    result = service.confirm_settlement(conn, ctx, sales_log_id, body)
    conn.commit()
    return filter_sensitive(ctx.sensitive_roles, result, _HIDDEN)


# @trace FR-SETTLE-05
@money.post("/settlements/{settlement_log_id}/cancel")
def cancel_settlement(
    settlement_log_id: str, body: schemas.CancelBody, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _cancel_gate, conn: Connection = _db,
) -> Any:
    result = service.cancel_settlement(conn, ctx, settlement_log_id, body.reason)
    conn.commit()
    return filter_sensitive(ctx.sensitive_roles, result, _HIDDEN)


router = APIRouter()
router.include_router(money)
