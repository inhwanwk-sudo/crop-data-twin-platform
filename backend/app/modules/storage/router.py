"""Storage endpoints (API spec Extended v1.10 section 5, DOM-15; WO-407).

* ``POST /storage-lots``                       STORAGE_CREATE (FR-STORE-01; lot + INBOUND event)
* ``PATCH /storage-lots/{id}``                 STORAGE_CREATE (FR-STORE-01; reason, audit; no quantity)
* ``POST /storage-lots/{id}/cancel``           STORAGE_CREATE (FR-STORE-01; reason, audit)
* ``GET /storage-lots``                        STORAGE_VIEW   (FR-STORE-02; balance, pending disposal quantity)
* ``GET /storage-lots/{id}/transactions``      STORAGE_VIEW   (FR-STORE-02; DISPOSAL rows with their photos)
* ``POST /storage-lots/{id}/transactions``     STORAGE_CREATE (FR-STORE-02; INBOUND / LOSS / ADJUSTMENT)
* ``POST /storage-lots/{id}/transfers``        STORAGE_CREATE (FR-STORE-02; two rows, one transaction)
* ``GET /crop-cycles/{id}/storage-loss``       STORAGE_VIEW   (FR-STORE-03)

Online only (ADR-0065: no ``sync`` for stock events); none of these is a money/approval endpoint of 0.5.3 (no
``IdempotentRoute``; disposal approval is WO-408). There is no UPDATE / DELETE route for an event (ADR-0054). The loss
amount and unit cost (``rules.MONEY_FIELDS``) are removed from a FIELD_WORKER's responses. This module has no
``from __future__ import annotations``: FastAPI must see real annotations.
"""
import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Body, Depends, Query
from sqlalchemy.engine import Connection

from app.core.errors import VALIDATION_FAILED, AppError, FieldError
from app.core.permissions import AuthzContext, authorize, require_permission
from app.core.sensitive import filter_sensitive
from app.modules.auth.deps import auth_db
from app.modules.crop_cycle import ensure_cycle_access, get_cycle_scope
from app.modules.storage import gates, rules, service

router = APIRouter(tags=["storage"])

_db = Depends(auth_db)
_create = Depends(require_permission("STORAGE_CREATE"))  # the cycle in the body names the account
_list = Depends(require_permission("STORAGE_VIEW"))
_write_row = Depends(gates.lot_gate("STORAGE_CREATE"))
_read_row = Depends(gates.lot_gate("STORAGE_VIEW"))
_read_cycle = Depends(gates.cycle_gate("STORAGE_VIEW"))


def _hide(ctx: AuthzContext, data: Any) -> Any:
    return filter_sensitive(ctx.sensitive_roles, data, rules.MONEY_FIELDS)


# @trace FR-STORE-01
@router.post("/storage-lots", status_code=201)
def create_storage_lot(
    body: Any = Body(...), farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _create,
    conn: Connection = _db,
) -> Any:
    today = datetime.now(rules.SEOUL).date()  # evaluated per call
    result, ctx_farm = service.create_lot(conn, ctx, body, today)
    conn.commit()
    return _hide(ctx_farm, result)


# @trace FR-STORE-02
@router.get("/storage-lots")
def list_storage_lots(
    crop_cycle_id: str | None = None, limit: int = Query(rules.DEFAULT_LIMIT, ge=1, le=rules.MAX_LIMIT),
    offset: int = Query(0, ge=0), farm_business_id: uuid.UUID | None = None, include_cancelled: bool = False,
    ctx: AuthzContext = _list, conn: Connection = _db,
) -> Any:
    cycle = service.parse_list_query(crop_cycle_id=crop_cycle_id)
    farm = ctx.farm_business_id
    if cycle is not None:  # the cycle names the account
        try:
            cycle_farm = get_cycle_scope(conn, cycle).farm_business_id
        except AppError as exc:
            raise service.deny() from exc
        if cycle_farm is None or (farm is not None and farm != cycle_farm):
            raise service.deny()
        farm = cycle_farm
    if farm is None:
        raise AppError(
            VALIDATION_FAILED, "farm_business_id or crop_cycle_id is required",
            field_errors=[FieldError("farm_business_id", "required", "농가(영농경영계정) 또는 작형을 지정하세요")],
        )
    ctx_farm = authorize(conn, ctx.user_id, "STORAGE_VIEW", farm)
    if cycle is not None:
        ensure_cycle_access(conn, ctx_farm, cycle)
    return _hide(ctx_farm, service.list_for_api(conn, ctx_farm, farm, cycle, limit=limit, offset=offset,
                                                 include_cancelled=include_cancelled))


# @trace FR-STORE-01
@router.patch("/storage-lots/{storage_lot_id}")
def patch_storage_lot(
    storage_lot_id: str, body: Any = Body(...), farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _write_row, conn: Connection = _db,
) -> Any:
    result = service.update_lot(conn, ctx, storage_lot_id, body)
    conn.commit()
    return _hide(ctx, result)


# @trace FR-STORE-01
@router.post("/storage-lots/{storage_lot_id}/cancel")
def cancel_storage_lot(
    storage_lot_id: str, body: Any = Body(default_factory=dict), farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _write_row, conn: Connection = _db,
) -> Any:
    result = service.cancel_lot(conn, ctx, storage_lot_id, body)
    conn.commit()
    return _hide(ctx, result)


# @trace FR-STORE-02
@router.get("/storage-lots/{storage_lot_id}/transactions")
def list_storage_transactions(
    storage_lot_id: str, limit: int = Query(rules.DEFAULT_LIMIT, ge=1, le=rules.MAX_LIMIT),
    offset: int = Query(0, ge=0), farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _read_row,
    conn: Connection = _db,
) -> Any:
    return _hide(ctx, service.list_transactions(conn, storage_lot_id, limit=limit, offset=offset))


# @trace FR-STORE-02
@router.post("/storage-lots/{storage_lot_id}/transactions", status_code=201)
def post_storage_transaction(
    storage_lot_id: str, body: Any = Body(...), farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _write_row, conn: Connection = _db,
) -> Any:
    result = service.record_transaction(conn, ctx, storage_lot_id, body)
    conn.commit()
    return _hide(ctx, result)


# @trace FR-STORE-02
@router.post("/storage-lots/{storage_lot_id}/transfers", status_code=201)
def post_storage_transfer(
    storage_lot_id: str, body: Any = Body(...), farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _write_row, conn: Connection = _db,
) -> Any:
    result = service.transfer(conn, ctx, storage_lot_id, body)
    conn.commit()
    return _hide(ctx, result)


# @trace FR-STORE-03
@router.get("/crop-cycles/{crop_cycle_id}/storage-loss")
def get_storage_loss(
    crop_cycle_id: str, basis: str | None = None, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _read_cycle, conn: Connection = _db,
) -> Any:
    chosen = service.parse_basis(basis)
    result = service.storage_loss_of_cycle(conn, crop_cycle_id, basis=chosen)
    conn.commit()  # the profit read stores its derived rows (read-through)
    return _hide(ctx, result)
