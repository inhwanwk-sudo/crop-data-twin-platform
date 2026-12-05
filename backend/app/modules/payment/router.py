"""Payment endpoints (API spec Core v1.26 section 12 DOM-17, 0.5.3; WO-307).

* ``POST /settlements/{settlement_log_id}/payments``  money endpoint of 0.5.3: ``IdempotentRoute`` (Idempotency-Key
  required), SETTLEMENT_CREATE (FARM_OWNER, ACCOUNT_MANAGER), prep accounts blocked (FR-AUTH-06), closing lock on
  ``paid_at`` (ADR-0070); a total above the settlement amount is stored with a warning and an audit row (ADR-0054).
* ``PATCH /payments/{payment_log_id}``  same route class, ``updated_at`` optimistic lock, reason + audit before/after.
* ``POST /payments/{payment_log_id}/cancel``  state transition (a second call is 409), reason required, not in 0.5.3.
* ``GET /farm-businesses/{farm_business_id}/settlements``  SETTLEMENT_VIEW list with paid total / receivable (ADR-0179).
* ``GET /settlements/{settlement_log_id}``  SETTLEMENT_VIEW: settlement, paid total, receivable (FR-SETTLE-03).

FIELD_WORKER holds no SETTLEMENT permission (403, also with money fields in the body); the sensitive-field filter stays
on for any later role. The router commits once. No ``from __future__ import annotations``: FastAPI needs real
annotations.
"""
import uuid
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.engine import Connection

from app.core.idempotency import IdempotentRoute
from app.core.permissions import AuthzContext, require_permission
from app.core.sensitive import FIELD_WORKER_HIDDEN_FIELDS, filter_sensitive
from app.core.state_check import require_operational_account
from app.modules.auth.deps import auth_db
from app.modules.crop_cycle import visible_cycle_ids
from app.modules.payment import gates, schemas, service
from app.modules.settlement import rules as settlement_rules

_HIDDEN = FIELD_WORKER_HIDDEN_FIELDS | {
    "paid_amount", "paid_total", "receivable_amount", "over_amount", "settlement_amount", "commission_amount",
    "transport_cost_amount", "other_deduction_amount", "sales_amount", "warnings",
}
_db = Depends(auth_db)
_create_gate = Depends(gates.settlement_gate("SETTLEMENT_CREATE"))
_view_gate = Depends(gates.settlement_gate("SETTLEMENT_VIEW"))
_list_gate = Depends(
    require_permission("SETTLEMENT_VIEW", farm_required=True, state_check=require_operational_account))
_patch_gate = Depends(gates.payment_gate("SETTLEMENT_CREATE"))

money = APIRouter(tags=["payment"], route_class=IdempotentRoute)
plain = APIRouter(tags=["payment"])


# @trace FR-SETTLE-02, FR-SETTLE-06
@money.post("/settlements/{settlement_log_id}/payments", status_code=201)
def create_payment(
    settlement_log_id: str, body: schemas.PaymentCreate, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _create_gate, conn: Connection = _db,
) -> Any:
    result = service.create_payment(conn, ctx, settlement_log_id, body)
    conn.commit()
    return filter_sensitive(ctx.sensitive_roles, result, _HIDDEN)


# @trace FR-SETTLE-06
@money.patch("/payments/{payment_log_id}")
def update_payment(
    payment_log_id: str, body: schemas.PaymentPatch, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _patch_gate, conn: Connection = _db,
) -> Any:
    result = service.update_payment(conn, ctx, payment_log_id, body)
    conn.commit()
    return filter_sensitive(ctx.sensitive_roles, result, _HIDDEN)


# @trace FR-SETTLE-06
@plain.post("/payments/{payment_log_id}/cancel")
def cancel_payment(
    payment_log_id: str, body: schemas.CancelBody, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _patch_gate, conn: Connection = _db,
) -> Any:
    result = service.cancel_payment(conn, ctx, payment_log_id, body.reason)
    conn.commit()
    return filter_sensitive(ctx.sensitive_roles, result, _HIDDEN)


# @trace FR-SETTLE-03
@plain.get("/settlements/{settlement_log_id}")
def get_settlement_view(
    settlement_log_id: str, farm_business_id: uuid.UUID | None = None, include_cancelled: bool = False,
    ctx: AuthzContext = _view_gate, conn: Connection = _db,
) -> Any:
    result = service.get_settlement_view(conn, ctx, settlement_log_id, include_cancelled=include_cancelled)
    return filter_sensitive(ctx.sensitive_roles, result, _HIDDEN)


# @trace FR-SETTLE-03
@plain.get("/farm-businesses/{farm_business_id}/settlements")
def list_settlements(
    farm_business_id: uuid.UUID, crop_cycle_id: str | None = None, status: str | None = None,
    include_cancelled: bool = False,
    limit: int = Query(settlement_rules.DEFAULT_LIMIT, ge=1, le=settlement_rules.MAX_LIMIT),
    offset: int = Query(0, ge=0), ctx: AuthzContext = _list_gate, conn: Connection = _db,
) -> Any:
    result = service.list_settlements(
        conn, farm_business_id, visible_cycle_ids=visible_cycle_ids(conn, ctx), crop_cycle_id=crop_cycle_id,
        status=status, include_cancelled=include_cancelled, limit=limit, offset=offset)
    return filter_sensitive(ctx.sensitive_roles, result, _HIDDEN)


router = APIRouter()
router.include_router(money)
router.include_router(plain)
