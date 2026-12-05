"""Material stock endpoints (API spec Core v1.26 section 6 DOM-06; WO-206).

* ``GET /materials/stock``                         MATERIAL_MANAGE (FR-MATERIAL-04)  balance view + history
* ``POST /materials/stock``                        MATERIAL_MANAGE (FR-MATERIAL-04)  purchase / inbound / adjustment
* ``GET /materials/safety-stocks``                 MATERIAL_MANAGE (FR-MATERIAL-08)
* ``POST /materials/safety-stocks``                MATERIAL_MANAGE (FR-MATERIAL-08)
* ``PATCH /materials/safety-stocks/{id}``          MATERIAL_MANAGE (FR-MATERIAL-08)  new row, old row closed
* ``GET /materials/cost-summary?crop_cycle_id=``   MATERIAL_VIEW   (FR-MATERIAL-03)

None of these is on the Idempotency-Key list of API spec 0.5.3 (sales, settlement, close, cost allocation, Extended
approvals), so the normal router is used: a repeated purchase is a real second purchase (RESULT-WO-206 section 5).
Money fields are removed for FIELD_WORKER (FR-AUTH-04); FIELD_WORKER holds neither permission in the seed anyway.
The router commits once. No ``from __future__ import annotations``: FastAPI must see real annotation objects.
"""
import uuid
from typing import Any

from fastapi import APIRouter, Depends, Request
from sqlalchemy.engine import Connection

from app.core.permissions import AuthzContext, require_permission
from app.core.sensitive import FIELD_WORKER_HIDDEN_FIELDS, filter_sensitive, sensitive_response
from app.modules.auth.deps import AuthUser, auth_db, current_user, get_clock
from app.modules.material_stock import gates, safety, schemas, service, summary

router = APIRouter(tags=["material_stock"])

HIDDEN_FOR_FIELD_WORKER = FIELD_WORKER_HIDDEN_FIELDS | frozenset(
    {"cost_amount", "amount", "total_amount", "cost_log_total", "input_usage_total"}
)

_db = Depends(auth_db)
_manage_farm = Depends(require_permission("MATERIAL_MANAGE", farm_required=True))
_manage_any = Depends(require_permission("MATERIAL_MANAGE"))  # the farm is in the body: re-checked in the handler
_manage_row = Depends(gates.safety_row_gate("MATERIAL_MANAGE"))
_view_cycle = Depends(gates.cycle_query_gate("MATERIAL_VIEW"))


def _today(request: Request) -> Any:
    return service.today_seoul(get_clock(request).now())


# @trace FR-MATERIAL-04, FR-MATERIAL-08
@router.get("/materials/stock")
@sensitive_response(HIDDEN_FOR_FIELD_WORKER)
def get_stock(
    request: Request, farm_business_id: uuid.UUID, material_type: str | None = None,
    material_name_key: str | None = None, ctx: AuthzContext = _manage_farm, conn: Connection = _db,
) -> Any:
    return service.list_stock(conn, farm_business_id, material_type, material_name_key, _today(request))


# @trace FR-MATERIAL-04, FR-MATERIAL-03
@router.post("/materials/stock", status_code=201)
def post_stock(
    request: Request, body: schemas.StockCreate, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _manage_any, user: AuthUser = Depends(current_user), conn: Connection = _db,
) -> Any:
    owner_ctx = gates.authorize_body_farm(conn, request, user, "MATERIAL_MANAGE", body.farm_business_id)
    result = service.create_stock_txn(conn, owner_ctx, body, _today(request))
    conn.commit()
    return filter_sensitive(owner_ctx.sensitive_roles, result, HIDDEN_FOR_FIELD_WORKER)


# @trace FR-MATERIAL-08
@router.get("/materials/safety-stocks")
@sensitive_response(HIDDEN_FOR_FIELD_WORKER)
def get_safety_stocks(
    request: Request, farm_business_id: uuid.UUID, material_type: str | None = None,
    ctx: AuthzContext = _manage_farm, conn: Connection = _db,
) -> Any:
    return safety.list_safety_stocks(conn, farm_business_id, material_type, _today(request))


# @trace FR-MATERIAL-08
@router.post("/materials/safety-stocks", status_code=201)
def post_safety_stock(
    request: Request, body: schemas.SafetyCreate, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _manage_any, user: AuthUser = Depends(current_user), conn: Connection = _db,
) -> Any:
    owner_ctx = gates.authorize_body_farm(conn, request, user, "MATERIAL_MANAGE", body.farm_business_id)
    result = safety.create_safety_stock(conn, owner_ctx, body, _today(request))
    conn.commit()
    return result


# @trace FR-MATERIAL-08
@router.patch("/materials/safety-stocks/{material_safety_stock_id}")
def patch_safety_stock(
    request: Request, material_safety_stock_id: str, body: schemas.SafetyPatch,
    farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _manage_row, conn: Connection = _db,
) -> Any:
    result = safety.patch_safety_stock(conn, ctx, uuid.UUID(material_safety_stock_id), body, _today(request))
    conn.commit()
    return result


# @trace FR-MATERIAL-03
@router.get("/materials/cost-summary")
@sensitive_response(HIDDEN_FOR_FIELD_WORKER)
def get_cost_summary(
    crop_cycle_id: str | None = None, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _view_cycle,
    conn: Connection = _db,
) -> Any:
    return summary.cost_summary(conn, str(crop_cycle_id))
