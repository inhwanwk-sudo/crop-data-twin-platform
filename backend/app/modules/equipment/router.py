"""Equipment endpoints (API spec Core v1.26 section 8 DOM-08; WO-208).

* ``POST /work-logs/{work_log_id}/equipment``      EQUIPMENT_CREATE (FR-EQUIP-01, FR-EQUIP-05, FR-EQUIP-06)
* ``GET /work-logs/{work_log_id}/equipment``       EQUIPMENT_VIEW   (no FR cited in the spec; helper of FR-EQUIP-01)
* ``PATCH /equipment-usages/{equipment_usage_id}`` EQUIPMENT_CREATE (FR-EQUIP-07; correction uses the registering code)

Not here: ``GET /equipment/cost-summary`` (per cycle FR-EQUIP-02 and per machine/period FR-EQUIP-03) and
``GET /equipment-usages``: both live in ``app.modules.cost.router`` (one path, one handler; QA-D-076, WO-331). Its
per-cycle mode calls this package's ``cost_summary_of_cycle`` unchanged. Cost allocation: WO-209. Not a
money/approval endpoint of API spec 0.5.3 (no ``IdempotentRoute``), open to FARM_STARTUP_PREP accounts.
The router commits once. FIELD_WORKER responses carry no money field (FR-AUTH-04). This module deliberately has no
``from __future__ import annotations``: FastAPI must see real annotation objects.
"""
import uuid
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.engine import Connection

from app.core.permissions import AuthzContext
from app.core.sensitive import FIELD_WORKER_HIDDEN_FIELDS, filter_sensitive
from app.modules.auth.deps import auth_db
from app.modules.equipment import gates, schemas, service

router = APIRouter(tags=["equipment"])

HIDDEN_FOR_FIELD_WORKER = FIELD_WORKER_HIDDEN_FIELDS | frozenset(
    {"unit_rate_amount", "total_cost_amount", "cost_amount"}
)

_db = Depends(auth_db)
_create_on_log = Depends(gates.usage_gate("EQUIPMENT_CREATE", "work_log_id"))
_view_on_log = Depends(gates.usage_gate("EQUIPMENT_VIEW", "work_log_id"))
_update_row = Depends(gates.usage_gate("EQUIPMENT_CREATE", "equipment_usage_id"))


def _hide(ctx: AuthzContext, data: Any) -> Any:
    return filter_sensitive(ctx.sensitive_roles, data, HIDDEN_FOR_FIELD_WORKER)


# @trace FR-EQUIP-01, FR-EQUIP-05, FR-EQUIP-06
@router.post("/work-logs/{work_log_id}/equipment", status_code=201)
def create_equipment_usage(
    work_log_id: str, body: schemas.EquipmentCreate, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _create_on_log, conn: Connection = _db,
) -> Any:
    result = service.create_equipment_usage(conn, ctx, work_log_id, body)
    conn.commit()
    return _hide(ctx, result)


# @trace FR-EQUIP-01
@router.get("/work-logs/{work_log_id}/equipment")
def list_equipment_usages(
    work_log_id: str, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _view_on_log,
    conn: Connection = _db,
) -> Any:
    return {"items": _hide(ctx, service.list_equipment_of_work_log(conn, work_log_id))}


# @trace FR-EQUIP-07
@router.patch("/equipment-usages/{equipment_usage_id}")
def correct_equipment_usage(
    equipment_usage_id: str, body: schemas.EquipmentPatch, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _update_row, conn: Connection = _db,
) -> Any:
    result = service.update_equipment_usage(conn, ctx, equipment_usage_id, body)
    conn.commit()
    return _hide(ctx, result)
