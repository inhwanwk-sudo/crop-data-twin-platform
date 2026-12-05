"""Harvest endpoints (API spec Core v1.26 section 11 DOM-09; WO-303).

* ``POST /harvest-logs``                          HARVEST_CREATE (FR-HARV-01, FR-HARV-03, FR-HARV-04)
* ``GET /harvest-logs?crop_cycle_id=``            HARVEST_VIEW   (FR-HARV-02)
* ``PATCH /harvest-logs/{harvest_log_id}``        HARVEST_CREATE (FR-HARV-05, FR-HARV-04; reason mandatory, audit)
* ``POST /harvest-logs/{harvest_log_id}/cancel``  HARVEST_CREATE (FR-HARV-05; reason mandatory, audit)

Harvest is online only (API spec 0.5.5), not a money/approval endpoint of 0.5.3 (no ``IdempotentRoute``) and is open to
FARM_STARTUP_PREP accounts. The rows hold no money field (FR-AUTH-04 has nothing to hide; the shared filter stays on for
a later column). The router commits once. This module deliberately has no ``from __future__ import annotations``:
FastAPI must see real annotation objects.
"""
import uuid
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.engine import Connection

from app.core.errors import PERMISSION_DENIED, VALIDATION_FAILED, AppError, FieldError
from app.core.permissions import AuthzContext, authorize, require_permission
from app.core.sensitive import FIELD_WORKER_HIDDEN_FIELDS, filter_sensitive
from app.modules.auth.deps import auth_db
from app.modules.crop_cycle import ensure_cycle_access, get_cycle_scope
from app.modules.harvest import gates, schemas, service

router = APIRouter(tags=["harvest"])

_db = Depends(auth_db)
# Farm-agnostic or farm-named: the cycle's account is resolved from the body or the query inside the handler.
_create = Depends(require_permission("HARVEST_CREATE"))
_list = Depends(require_permission("HARVEST_VIEW"))
_write_row = Depends(gates.harvest_gate("HARVEST_CREATE"))


def _hide(ctx: AuthzContext, data: Any) -> Any:
    return filter_sensitive(ctx.sensitive_roles, data, FIELD_WORKER_HIDDEN_FIELDS)


# @trace FR-HARV-01, FR-HARV-03, FR-HARV-04
@router.post("/harvest-logs", status_code=201)
def create_harvest_log(
    body: schemas.HarvestCreate, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _create,
    conn: Connection = _db,
) -> Any:
    result = service.create_harvest(conn, ctx, body)
    conn.commit()
    return _hide(ctx, result)


# @trace FR-HARV-02
@router.get("/harvest-logs")
def list_harvest_logs(
    crop_cycle_id: str | None = None, farm_business_id: uuid.UUID | None = None, include_cancelled: bool = False,
    ctx: AuthzContext = _list, conn: Connection = _db,
) -> Any:
    cycle = service.parse_list_query(crop_cycle_id=crop_cycle_id)
    farm = ctx.farm_business_id
    if cycle is not None:  # the cycle names the account
        try:
            cycle_farm = get_cycle_scope(conn, cycle).farm_business_id
        except AppError as exc:
            raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다") from exc
        if cycle_farm is None or (farm is not None and farm != cycle_farm):
            raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다")
        farm = cycle_farm
    if farm is None:
        raise AppError(
            VALIDATION_FAILED, "farm_business_id or crop_cycle_id is required",
            field_errors=[FieldError("farm_business_id", "required", "농가(영농경영계정) 또는 작형을 지정하세요")],
        )
    ctx_farm = authorize(conn, ctx.user_id, "HARVEST_VIEW", farm)
    if cycle is not None:
        ensure_cycle_access(conn, ctx_farm, cycle)
    return _hide(ctx_farm, service.list_for_api(conn, ctx_farm, farm, cycle, include_cancelled))


# @trace FR-HARV-05, FR-HARV-04
@router.patch("/harvest-logs/{harvest_log_id}")
def correct_harvest_log(
    harvest_log_id: str, body: schemas.HarvestPatch, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _write_row, conn: Connection = _db,
) -> Any:
    result = service.update_harvest(conn, ctx, harvest_log_id, body)
    conn.commit()
    return _hide(ctx, result)


# @trace FR-HARV-05
@router.post("/harvest-logs/{harvest_log_id}/cancel")
def cancel_harvest_log(
    harvest_log_id: str, body: schemas.CancelBody, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _write_row, conn: Connection = _db,
) -> Any:
    result = service.cancel_harvest(conn, ctx, harvest_log_id, body.reason)
    conn.commit()
    return _hide(ctx, result)
