"""Material-usage endpoints (API spec Core v1.26 section 6 DOM-06; WO-205).

* ``POST /work-logs/{work_log_id}/materials``    MATERIAL_CREATE (FR-MATERIAL-01, FR-MATERIAL-02, FR-MATERIAL-05)
* ``GET /work-logs/{work_log_id}/materials``     MATERIAL_VIEW   (no FR cited in the spec; helper of FR-MATERIAL-01)
* ``PATCH /material-usages/{material_usage_id}`` MATERIAL_CREATE (FR-MATERIAL-07; the spec gives correction to the
  registering permission)

Not here: stock lists, safety stock and the cost summary (WO-206), cost allocation (WO-209). Usage is not a
money/approval endpoint of API spec 0.5.3 (no ``IdempotentRoute``) and is open to FARM_STARTUP_PREP accounts (no
prep-account state check). The router commits once. FIELD_WORKER responses carry no money field (FR-AUTH-04). This
module deliberately has no ``from __future__ import annotations``: FastAPI must see real annotation objects.
"""
import uuid
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.engine import Connection

from app.core.permissions import AuthzContext
from app.core.sensitive import FIELD_WORKER_HIDDEN_FIELDS, filter_sensitive
from app.modules.auth.deps import auth_db
from app.modules.material_stock import notify_after_decrease  # WO-206b: ADR-0066 shortage alert
from app.modules.material_usage import gates, schemas, service

router = APIRouter(tags=["material_usage"])

# FR-AUTH-04 minimum (unit_price_amount is in it) plus the cost figures of a usage.
HIDDEN_FOR_FIELD_WORKER = FIELD_WORKER_HIDDEN_FIELDS | frozenset({"total_cost_amount", "cost_amount"})

_db = Depends(auth_db)
_create_on_log = Depends(gates.usage_gate("MATERIAL_CREATE", "work_log_id"))
_view_on_log = Depends(gates.usage_gate("MATERIAL_VIEW", "work_log_id"))
_update_row = Depends(gates.usage_gate("MATERIAL_CREATE", "material_usage_id"))


def _hide(ctx: AuthzContext, data: Any) -> Any:
    return filter_sensitive(ctx.sensitive_roles, data, HIDDEN_FOR_FIELD_WORKER)


# @trace FR-MATERIAL-01, FR-MATERIAL-02, FR-MATERIAL-05
@router.post("/work-logs/{work_log_id}/materials", status_code=201)
def create_material_usage(
    work_log_id: str, body: schemas.MaterialCreate, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _create_on_log, conn: Connection = _db,
) -> Any:
    result = service.create_usage(conn, ctx, work_log_id, body)
    if ctx.farm_business_id is not None:
        notify_after_decrease(
            conn, farm_business_id=ctx.farm_business_id, material_type=body.material_type,
            material_name=body.material_name, unit=body.unit, delta=-body.quantity,
        )
    conn.commit()
    return _hide(ctx, result)


# @trace FR-MATERIAL-01
@router.get("/work-logs/{work_log_id}/materials")
def list_material_usages(
    work_log_id: str, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _view_on_log,
    conn: Connection = _db,
) -> Any:
    return {"items": _hide(ctx, service.list_usages_of_work_log(conn, work_log_id))}


# @trace FR-MATERIAL-07
@router.patch("/material-usages/{material_usage_id}")
def correct_material_usage(
    material_usage_id: str, body: schemas.MaterialPatch, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _update_row, conn: Connection = _db,
) -> Any:
    before = service.get_usage(conn, material_usage_id)
    result = service.update_usage(conn, ctx, material_usage_id, body)
    delta = Decimal(str(result["stock_qty"] or 0)) - Decimal(str(before["stock_qty"] or 0))
    if ctx.farm_business_id is not None and delta < 0 and result["unit"] == before["unit"]:
        notify_after_decrease(
            conn, farm_business_id=ctx.farm_business_id, material_type=result["material_type"],
            material_name=result["material_name"], unit=result["unit"], delta=delta,
        )
    conn.commit()
    return _hide(ctx, result)
