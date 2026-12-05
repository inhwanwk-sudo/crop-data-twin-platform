"""Labor endpoints (API spec Core v1.26 section 7 DOM-07; WO-207).

* ``POST /work-logs/{work_log_id}/labor``       LABOR_CREATE (FR-LABOR-01, FR-LABOR-03, FR-LABOR-07)
* ``GET /work-logs/{work_log_id}/labor``        LABOR_VIEW   (no FR cited in the spec; helper of FR-LABOR-01)
* ``PATCH /labor-usages/{labor_usage_id}``      LABOR_CREATE (FR-LABOR-05, FR-LABOR-07)
* ``GET /labor/cost-summary?crop_cycle_id=``    LABOR_VIEW   (FR-LABOR-02, FR-LABOR-03)
* ``GET /labor/standard-rates?farm_business_id=&labor_type=``   LABOR_MANAGE (FR-LABOR-04)
* ``POST /labor/standard-rates``                LABOR_MANAGE (FR-LABOR-04, FR-LABOR-06)
* ``POST /labor/standard-rates/{labor_rate_id}/end``   LABOR_MANAGE (FR-LABOR-06)

Not here: cost allocation and cost lists (WO-209 / W3). Labor is not a money/approval endpoint of API spec 0.5.3 (no
``IdempotentRoute``) and is open to FARM_STARTUP_PREP accounts (no prep-account state check). The router commits once.
FIELD_WORKER responses carry no money field (FR-AUTH-04). This module deliberately has no
``from __future__ import annotations``: FastAPI must see real annotation objects.
"""

import uuid
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.engine import Connection

from app.core.errors import PERMISSION_DENIED, VALIDATION_FAILED, AppError, FieldError
from app.core.permissions import AuthzContext, authorize, require_permission
from app.core.sensitive import FIELD_WORKER_HIDDEN_FIELDS, filter_sensitive
from app.modules.auth.deps import auth_db
from app.modules.crop_cycle import ensure_cycle_access
from app.modules.labor import gates, schemas, service

router = APIRouter(tags=["labor"])

# FR-AUTH-04 minimum plus the applied rate, the two cost figures and the standard rate.
HIDDEN_FOR_FIELD_WORKER = FIELD_WORKER_HIDDEN_FIELDS | frozenset(
    {
        "unit_rate_amount",
        "cash_cost_amount",
        "management_cost_amount",
        "cost_cash_amount",
        "cost_management_amount",
        "difference_amount",
        "standard_daily_rate",
    }
)

_db = Depends(auth_db)
_create_on_log = Depends(gates.labor_gate("LABOR_CREATE", "work_log_id"))
_view_on_log = Depends(gates.labor_gate("LABOR_VIEW", "work_log_id"))
_update_row = Depends(gates.labor_gate("LABOR_CREATE", "labor_usage_id"))
_end_rate = Depends(gates.rate_gate("LABOR_MANAGE"))
_summary = Depends(require_permission("LABOR_VIEW"))
_rates_list = Depends(require_permission("LABOR_MANAGE", farm_required=True))
_rates_post = Depends(require_permission("LABOR_MANAGE"))


def _hide(ctx: AuthzContext, data: Any) -> Any:
    return filter_sensitive(ctx.sensitive_roles, data, HIDDEN_FOR_FIELD_WORKER)


# @trace FR-LABOR-01, FR-LABOR-03, FR-LABOR-07
@router.post("/work-logs/{work_log_id}/labor", status_code=201)
def create_labor_usage(
    work_log_id: str,
    body: schemas.LaborCreate,
    farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _create_on_log,
    conn: Connection = _db,
) -> Any:
    result = service.create_labor_usage(conn, ctx, work_log_id, body)
    conn.commit()
    return _hide(ctx, result)


# @trace FR-LABOR-01
@router.get("/work-logs/{work_log_id}/labor")
def list_labor_usages(
    work_log_id: str,
    farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _view_on_log,
    conn: Connection = _db,
) -> Any:
    return {"items": _hide(ctx, service.list_labor_of_work_log(conn, work_log_id))}


# @trace FR-LABOR-05, FR-LABOR-07
@router.patch("/labor-usages/{labor_usage_id}")
def correct_labor_usage(
    labor_usage_id: str,
    body: schemas.LaborPatch,
    farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _update_row,
    conn: Connection = _db,
) -> Any:
    result = service.update_labor_usage(conn, ctx, labor_usage_id, body)
    conn.commit()
    return _hide(ctx, result)


# @trace FR-LABOR-02, FR-LABOR-03
@router.get("/labor/cost-summary")
def get_labor_cost_summary(
    crop_cycle_id: str | None = None,
    farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _summary,
    conn: Connection = _db,
) -> Any:
    if not crop_cycle_id:
        raise AppError(
            VALIDATION_FAILED,
            "crop_cycle_id is required",
            field_errors=[FieldError("crop_cycle_id", "required", "작형(crop_cycle_id)을 지정하세요")],
        )
    try:
        farm = service.cycle_farm(conn, crop_cycle_id)
    except AppError as exc:  # unknown cycle looks like another account's cycle
        raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다") from exc
    if farm is None or (ctx.farm_business_id is not None and ctx.farm_business_id != farm):
        raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다")
    ctx_farm = authorize(conn, ctx.user_id, "LABOR_VIEW", farm)
    ensure_cycle_access(conn, ctx_farm, crop_cycle_id)
    return _hide(ctx_farm, service.cost_summary(conn, crop_cycle_id))


# @trace FR-LABOR-04
@router.get("/labor/standard-rates")
def list_standard_rates(
    farm_business_id: uuid.UUID | None = None,
    labor_type: str | None = None,
    ctx: AuthzContext = _rates_list,
    conn: Connection = _db,
) -> Any:
    assert ctx.farm_business_id is not None  # farm_required=True
    return {"items": service.list_rates(conn, ctx.farm_business_id, service.check_rate_filter(labor_type))}


# @trace FR-LABOR-04, FR-LABOR-06
@router.post("/labor/standard-rates", status_code=201)
def create_standard_rate(
    body: schemas.RateCreate,
    farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _rates_post,
    conn: Connection = _db,
) -> Any:
    if body.farm_business_id is not None and ctx.farm_business_id not in (None, body.farm_business_id):
        raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다")
    farm = body.farm_business_id or ctx.farm_business_id
    if farm is None:
        raise AppError(
            VALIDATION_FAILED,
            "farm_business_id is required",
            field_errors=[FieldError("farm_business_id", "required", "영농경영계정(farm_business_id)을 지정하세요")],
        )
    ctx_farm = authorize(conn, ctx.user_id, "LABOR_MANAGE", farm)
    result = service.create_rate(conn, ctx_farm, farm, body)
    conn.commit()
    return result


# @trace FR-LABOR-06
@router.post("/labor/standard-rates/{labor_rate_id}/end")
def end_standard_rate(
    labor_rate_id: str,
    body: schemas.RateEnd,
    farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _end_rate,
    conn: Connection = _db,
) -> Any:
    result = service.end_rate(conn, ctx, labor_rate_id, body)
    conn.commit()
    return result
