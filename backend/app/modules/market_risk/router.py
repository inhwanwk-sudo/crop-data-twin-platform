"""Market-risk endpoints (API spec Extended v1.10 section 8 DOM-22; WO-411).

* ``GET  /crop-cycles/{crop_cycle_id}/unit-cost``  MARKET_RISK_VIEW    (FR-RISK-01)
* ``GET  /crops/{crop_id}/unit-cost``              MARKET_RISK_VIEW    (FR-RISK-01, ADR-0107 weighted average)
* ``POST /market-risks``                           MARKET_RISK_CREATE  (FR-RISK-01, FR-RISK-02, FR-RISK-04)
* ``GET  /market-risks``                           MARKET_RISK_VIEW    (FR-RISK-01, FR-RISK-02)
* ``GET  /market-risks/{risk_id}``                 MARKET_RISK_VIEW    (FR-RISK-04)
* ``PATCH /market-risks/{risk_id}``                MARKET_RISK_CREATE  (FR-RISK-02, FR-RISK-04; reason mandatory, audit)
* ``POST /market-risks/{risk_id}/cancel``          MARKET_RISK_CREATE  (FR-RISK-01; reason mandatory, audit)

Market prices are entered by hand only (FR-RISK-03): nothing here fetches external data. Not a money/approval
endpoint of
API spec 0.5.3 (no ``IdempotentRoute``), online only (ADR-0065: not accepted by ``/work-logs/sync``). The router commits
once per write. This module deliberately has no ``from __future__ import annotations``: FastAPI must see real
annotation objects.
"""
import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.engine import Connection

from app.core.permissions import AuthzContext, require_permission
from app.modules.auth.deps import auth_db
from app.modules.market_risk import gates, rules, schemas, service

router = APIRouter(tags=["market-risk"])

_db = Depends(auth_db)
_view = Depends(require_permission(service.VIEW))
_create = Depends(require_permission(service.CREATE))
_write_row = Depends(gates.risk_gate(service.CREATE))


# @trace FR-RISK-01
@router.get("/crop-cycles/{crop_cycle_id}/unit-cost")
def get_cycle_unit_cost(
    crop_cycle_id: str, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _view, conn: Connection = _db,
) -> Any:
    return service.unit_cost_of_cycle(conn, ctx, crop_cycle_id)  # read-through figures: nothing to commit


# @trace FR-RISK-01
@router.get("/crops/{crop_id}/unit-cost")
def get_crop_unit_cost(
    crop_id: str, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _view, conn: Connection = _db,
) -> Any:
    return service.unit_cost_of_crop(conn, ctx, crop_id)


# @trace FR-RISK-01, FR-RISK-02, FR-RISK-04
@router.post("/market-risks", status_code=201)
def create_market_risk(
    body: schemas.RiskCreate, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _create,
    conn: Connection = _db,
) -> Any:
    result = service.create_risk(conn, ctx, body)
    conn.commit()
    return result


# @trace FR-RISK-01, FR-RISK-02
@router.get("/market-risks")
def list_market_risks(
    crop_cycle_id: str | None = None, crop_id: str | None = None, risk_level: str | None = None,
    limit: Annotated[int, Query()] = rules.DEFAULT_PAGE, offset: Annotated[int, Query()] = 0,
    farm_business_id: uuid.UUID | None = None, include_cancelled: bool = False, ctx: AuthzContext = _view,
    conn: Connection = _db,
) -> Any:
    return service.list_market_risks(
        conn, ctx, crop_cycle_id=crop_cycle_id, crop_id=crop_id, risk_level=risk_level, limit=limit, offset=offset,
        include_cancelled=include_cancelled)


# @trace FR-RISK-04
@router.get("/market-risks/{risk_id}")
def get_market_risk(
    risk_id: str, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = Depends(gates.risk_gate(service.VIEW)),
    conn: Connection = _db,
) -> Any:
    return service.get_market_risk(conn, ctx, risk_id)


# @trace FR-RISK-02, FR-RISK-04
@router.patch("/market-risks/{risk_id}")
def correct_market_risk(
    risk_id: str, body: schemas.RiskPatch, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _write_row,
    conn: Connection = _db,
) -> Any:
    result = service.update_risk(conn, ctx, risk_id, body)
    conn.commit()
    return result


# @trace FR-RISK-01
@router.post("/market-risks/{risk_id}/cancel")
def cancel_market_risk(
    risk_id: str, body: schemas.CancelBody, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _write_row,
    conn: Connection = _db,
) -> Any:
    result = service.cancel_risk(conn, ctx, risk_id, body.reason)
    conn.commit()
    return result
