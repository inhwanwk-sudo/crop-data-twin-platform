"""Profit summary endpoints (API spec Core v1.26 section 13 DOM-18; WO-308).

* ``GET /crop-cycles/{crop_cycle_id}/profit-summary?basis=CASH|MANAGEMENT``  PROFIT_VIEW. The figures are calculated
  from the sources at read time and stored in ``profit_summary`` (read-through, so every cost / sale / settlement /
  payment / subsidy write is reflected at once); ``profit_basis`` is accepted as the alias of ``basis``.
* ``POST /crop-cycles/{crop_cycle_id}/profit-summary/recalculate``  PROFIT_VIEW, the administrator's forced refresh.
  It writes only derived figures, changes no business state and is not in the money-endpoint list of spec 0.5.3, so it
  is an ordinary route (no Idempotency-Key; a repeat gives the same figures).

FIELD_WORKER holds no PROFIT_VIEW (403 before anything is read, also with money fields in the request); the
sensitive-field filter stays on for any later role. The router commits once. No ``from __future__ import annotations``:
FastAPI needs real annotations.
"""
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.engine import Connection

from app.core.permissions import AuthzContext
from app.core.sensitive import FIELD_WORKER_HIDDEN_FIELDS, filter_sensitive
from app.modules.auth.deps import auth_db
from app.modules.profit import gates, service

_HIDDEN = FIELD_WORKER_HIDDEN_FIELDS | {
    "total_cost_amount", "total_sales_amount", "other_income_amount", "asset_investment_amount", "subsidy_breakdown",
    "breakeven_qty_kg", "breakeven_price_per_kg", "realized_unit_price", "settled_amount", "received_amount",
    "outstanding_amount", "target_gap", "by_basis", "basis_comparison",
}
_db = Depends(auth_db)
_gate = Depends(gates.cycle_gate("PROFIT_VIEW"))

router = APIRouter(tags=["profit"])


# @trace FR-PROFIT-01, FR-PROFIT-02, FR-PROFIT-04, FR-PROFIT-06, FR-PROFIT-07, FR-PROFIT-08, FR-PROFIT-09
@router.get("/crop-cycles/{crop_cycle_id}/profit-summary")
def get_profit_summary(
    crop_cycle_id: str, basis: str | None = None, profit_basis: str | None = None,
    farm_business_id: str | None = None, ctx: AuthzContext = _gate, conn: Connection = _db,
) -> Any:
    chosen = service.parse_basis(basis, profit_basis)
    result = service.get_profit_summary(conn, crop_cycle_id, chosen)
    conn.commit()
    return filter_sensitive(ctx.sensitive_roles, result, _HIDDEN)


# @trace FR-PROFIT-01
@router.post("/crop-cycles/{crop_cycle_id}/profit-summary/recalculate")
def recalculate_profit_summary(
    crop_cycle_id: str, basis: str | None = None, profit_basis: str | None = None,
    farm_business_id: str | None = None, ctx: AuthzContext = _gate, conn: Connection = _db,
) -> Any:
    chosen = service.parse_basis(basis, profit_basis)
    result = service.recalculate_profit_summary(conn, crop_cycle_id, chosen)
    conn.commit()
    return filter_sensitive(ctx.sensitive_roles, result, _HIDDEN)
