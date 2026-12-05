"""Work-log endpoints (API spec Core v1.26 sections 4 and 5; WO-203).

* ``POST /work-logs``                WORK_LOG_CREATE (FR-WORK-01, FR-WORK-02, FR-PLAN-03)
* ``GET /work-logs?crop_cycle_id=&log_date=&sync_status=``   WORK_LOG_VIEW (FR-WORK-05)
* ``GET /work-logs/{work_log_id}``   WORK_LOG_VIEW (no FR cited in the spec; helper of FR-WORK-05)
* ``GET /work-plans/kpi?crop_cycle_id=``   WORK_PLAN_VIEW (FR-PLAN-04)

Not here: edit, cancel, history (WO-209), sync (WO-204), usage rows (WO-205/207/208), photos (WO-210). Work logs are not
a money/approval endpoint (no ``IdempotentRoute``) and are open to FARM_STARTUP_PREP accounts (no prep-account state
check). The router commits once. This module deliberately has no ``from __future__ import annotations``: FastAPI must
see real annotation objects.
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
from app.modules.work_log import gates, schemas, service
from app.modules.work_log.service import hide_conflict_money

router = APIRouter(tags=["work_log"])

# FR-AUTH-04 minimum plus the planned cost (work_plan assumption A-5). The log responses carry no money field today;
# the filter keeps that true if a later WO adds one to the shared shape.
HIDDEN_FOR_FIELD_WORKER = FIELD_WORKER_HIDDEN_FIELDS | frozenset({"expected_cost_amount"})

_db = Depends(auth_db)
# Farm-agnostic or farm-named: the log's / cycle's account is resolved from the body or the query inside the handler.
_create = Depends(require_permission("WORK_LOG_CREATE"))
_list = Depends(require_permission("WORK_LOG_VIEW"))
_kpi = Depends(require_permission("WORK_PLAN_VIEW"))
_view_row = Depends(gates.log_gate("WORK_LOG_VIEW"))


def _hide(ctx: AuthzContext, data: Any) -> Any:
    shown = filter_sensitive(ctx.sensitive_roles, data, HIDDEN_FOR_FIELD_WORKER)
    return hide_conflict_money(ctx.sensitive_roles, shown)


def _farm_by_cycle_or_query(conn: Connection, ctx: AuthzContext, crop_cycle_id: str | None) -> uuid.UUID:
    farm = ctx.farm_business_id
    if crop_cycle_id is not None:  # the cycle names the account
        try:
            cycle_farm = get_cycle_scope(conn, crop_cycle_id).farm_business_id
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
    return farm


# @trace FR-WORK-01, FR-WORK-02, FR-PLAN-03
@router.post("/work-logs", status_code=201)
def create_work_log(
    body: schemas.WorkLogCreate, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _create,
    conn: Connection = _db,
) -> Any:
    result = service.create_log(conn, ctx, body)
    conn.commit()
    return _hide(ctx, result)


# @trace FR-WORK-05, FR-WORK-02
@router.get("/work-logs")
def list_work_logs(
    crop_cycle_id: str | None = None, log_date: str | None = None, sync_status: str | None = None,
    include_cancelled: str | None = None, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _list,
    conn: Connection = _db,
) -> Any:
    q = service.parse_list_query(
        crop_cycle_id=crop_cycle_id, log_date=log_date, sync_status=sync_status, include_cancelled=include_cancelled
    )
    farm = _farm_by_cycle_or_query(conn, ctx, q.crop_cycle_id)
    ctx_farm = authorize(conn, ctx.user_id, "WORK_LOG_VIEW", farm)
    if q.include_cancelled:  # ADR-0177 #3 / #6: the administrators' stand-in is WORK_PLAN_UPDATE (FO, FM); others 403
        authorize(conn, ctx.user_id, "WORK_PLAN_UPDATE", farm)
    if q.crop_cycle_id is not None:
        ensure_cycle_access(conn, ctx_farm, q.crop_cycle_id)
    return {"items": _hide(ctx_farm, service.list_logs(conn, ctx_farm, farm, q))}


# @trace FR-WORK-05
@router.get("/work-logs/{work_log_id}")
def get_work_log(
    work_log_id: str, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _view_row,
    conn: Connection = _db,
) -> Any:
    return _hide(ctx, service.get_work_log(conn, work_log_id))


# @trace FR-PLAN-04
@router.get("/work-plans/kpi")
def get_work_plan_kpi(
    crop_cycle_id: str | None = None, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _kpi,
    conn: Connection = _db,
) -> Any:
    if crop_cycle_id is None:
        raise AppError(
            VALIDATION_FAILED, "crop_cycle_id is required",
            field_errors=[FieldError("crop_cycle_id", "required", "작형(crop_cycle_id)을 지정하세요")],
        )
    service.parse_list_query(crop_cycle_id=crop_cycle_id, log_date=None, sync_status=None)  # format check -> 400
    farm = _farm_by_cycle_or_query(conn, ctx, crop_cycle_id)
    ctx_farm = authorize(conn, ctx.user_id, "WORK_PLAN_VIEW", farm)
    ensure_cycle_access(conn, ctx_farm, crop_cycle_id)
    return _hide(ctx_farm, service.plan_kpi(conn, ctx_farm, farm, crop_cycle_id))
