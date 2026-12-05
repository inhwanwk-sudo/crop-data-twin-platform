"""Cost endpoints (API spec Core v1.26 sections 8 and 9; WO-301).

* ``GET /cost-logs?crop_cycle_id=``            COST_VIEW      (FR-COST-01) list, filters, pagination, cancelled out
* ``GET /cost-logs/summary?crop_cycle_id=&basis=``  COST_VIEW (FR-COST-01) cash / management totals (ADR-0098)
* ``POST /cost-logs``                          COST_CREATE    (FR-COST-05, FR-COST-06, FR-EQUIP-03) manual row
* ``PATCH /cost-logs/{id}``                    COST_CREATE    (FR-COST-08) correct a manual row, reason mandatory
* ``POST /cost-logs/{id}/cancel``              COST_CREATE    (FR-COST-08) status cancel (pattern A)
* ``GET /equipment-usages``                    EQUIPMENT_VIEW (FR-EQUIP-03) usage history of a machine and period
* ``GET /equipment/cost-summary``              EQUIPMENT_VIEW (FR-EQUIP-02 by cycle; FR-EQUIP-03 by machine/period)

Not here: cost allocation and subsidies (``/cost-logs/allocations``, ``/cost-logs/subsidies``: WO-302). None of these
endpoints is on the API spec 0.5.3 money/approval list, so none uses ``IdempotentRoute`` or the prep-account check;
PATCH and cancel take an optional ``expected_updated_at`` (RESULT-WO-301 section 5). The router commits once. This
module deliberately has no ``from __future__ import annotations``: FastAPI must see real annotation objects.

``/equipment/cost-summary`` is declared here for both modes because this module registers before ``equipment`` (package
name order) and one path can have one handler; the per-cycle mode delegates to the equipment module's public
function and keeps its answers and errors exactly (the older duplicate route in ``equipment`` was removed,
QA-D-076 / WO-331).
"""
import uuid
from datetime import date
from typing import Any, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.engine import Connection

from app.core.errors import PERMISSION_DENIED, VALIDATION_FAILED, AppError, FieldError
from app.core.idempotency import IdempotentRoute
from app.core.permissions import AuthzContext, authorize, require_permission
from app.core.sensitive import FIELD_WORKER_HIDDEN_FIELDS, filter_sensitive
from app.core.state_check import require_operational_account
from app.modules.auth.deps import auth_db
from app.modules.cost import gates, schemas, service
from app.modules.crop_cycle import get_cycle_scope
from app.modules.equipment import cost_summary_of_cycle

router = APIRouter(tags=["cost"])
# money endpoints: Idempotency-Key required (same key + same body replays, other body 409, none 400)
money = APIRouter(tags=["cost"], route_class=IdempotentRoute)

HIDDEN_FOR_FIELD_WORKER = FIELD_WORKER_HIDDEN_FIELDS | frozenset(
    {"amount", "total_amount", "cash_total_amount", "management_total_amount", "difference_amount",
     "subsidy_total_amount", "subsidy_breakdown", "total_cost_amount", "unit_rate_amount", "holding_total",
     "owned_holding_total", "rental_total", "holding_costs"}
)

_db = Depends(auth_db)
_view = Depends(require_permission("COST_VIEW"))
_create = Depends(require_permission("COST_CREATE", state_check=require_operational_account))
_edit_row = Depends(gates.cost_gate("COST_CREATE", state_check=require_operational_account))
_equipment_view = Depends(require_permission("EQUIPMENT_VIEW"))

Category = Literal["MATERIAL", "LABOR", "EQUIPMENT", "POST_HARVEST", "LOGISTICS", "ETC"]
Origin = Literal["DIRECT", "ALLOCATED"]
Basis = Literal["CASH", "MANAGEMENT"]


def _hide(ctx: AuthzContext, data: Any) -> Any:
    return filter_sensitive(ctx.sensitive_roles, data, HIDDEN_FOR_FIELD_WORKER)


def _need_cycle(crop_cycle_id: str | None) -> str:
    if crop_cycle_id is None or not crop_cycle_id.strip():
        raise AppError(
            VALIDATION_FAILED, "crop_cycle_id is required",
            field_errors=[FieldError("crop_cycle_id", "required", "작형(crop_cycle_id)을 지정하세요")],
        )
    return crop_cycle_id


def _need_order(field: str, start: date | None, end: date | None) -> None:
    if start is not None and end is not None and start > end:
        raise AppError(
            VALIDATION_FAILED, "the start date is after the end date",
            field_errors=[FieldError(field, "range", "시작일이 종료일보다 늦습니다")],
        )


def _account(ctx: AuthzContext) -> uuid.UUID:
    """The account of a list call that names no cycle: the named one, else the caller's only one."""
    if ctx.farm_business_id is not None:
        return ctx.farm_business_id
    if len(ctx.farm_business_ids) == 1:
        return next(iter(ctx.farm_business_ids))
    if not ctx.farm_business_ids:
        raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다")
    raise AppError(
        VALIDATION_FAILED, "farm_business_id is required",
        field_errors=[FieldError("farm_business_id", "required", "영농경영계정(farm_business_id)을 지정하세요")],
    )


# ---- cost logs -----------------------------------------------------------------------------------------------------


# @trace FR-COST-01
@router.get("/cost-logs")
def list_cost_logs(
    crop_cycle_id: str | None = None, date_from: date | None = None, date_to: date | None = None,
    cost_category: Category | None = None, cost_origin: Origin | None = None,
    recognition_basis: Basis | None = None, include_cancelled: bool = False,
    limit: int = Query(service.DEFAULT_LIMIT, ge=1, le=service.MAX_LIMIT), offset: int = Query(0, ge=0),
    farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _view, conn: Connection = _db,
) -> Any:
    cid = _need_cycle(crop_cycle_id)
    ctx_farm, _scope = gates.cycle_context(conn, ctx, cid, "COST_VIEW")
    _need_order("date_from", date_from, date_to)
    filters: dict[str, Any] = {
        "date_from": date_from, "date_to": date_to, "cost_category": cost_category, "cost_origin": cost_origin,
        "recognition_basis": recognition_basis, "include_cancelled": include_cancelled,
    }
    items = service.list_cost_logs(conn, cid, limit=limit, offset=offset, **filters)
    total = service.count_cost_logs(conn, cid, **filters)
    return _hide(ctx_farm, {"items": items, "total": total, "limit": limit, "offset": offset})


# @trace FR-COST-01
@router.get("/cost-logs/summary")
def cost_summary(
    crop_cycle_id: str | None = None, basis: Basis = "MANAGEMENT", farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _view, conn: Connection = _db,
) -> Any:
    cid = _need_cycle(crop_cycle_id)
    ctx_farm, _scope = gates.cycle_context(conn, ctx, cid, "COST_VIEW")
    return _hide(ctx_farm, service.cost_summary(conn, cid, basis))


# @trace FR-COST-05, FR-COST-06, FR-EQUIP-03
@money.post("/cost-logs", status_code=201)
def create_cost_log(
    body: schemas.CostCreate, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _create,
    conn: Connection = _db,
) -> Any:
    ctx_farm, _scope = gates.cycle_context(
        conn, ctx, body.crop_cycle_id, "COST_CREATE", state_check=require_operational_account
    )
    result = service.create_cost_log(conn, ctx_farm, body)
    conn.commit()
    return _hide(ctx_farm, result)


# @trace FR-COST-08
@money.patch("/cost-logs/{cost_log_id}")
def correct_cost_log(
    cost_log_id: str, body: schemas.CostPatch, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _edit_row, conn: Connection = _db,
) -> Any:
    result = service.update_cost_log(conn, ctx, cost_log_id, body)
    conn.commit()
    return _hide(ctx, result)


# @trace FR-COST-08
@money.post("/cost-logs/{cost_log_id}/cancel")
def cancel_cost_log(
    cost_log_id: str, body: schemas.CostCancel, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _edit_row, conn: Connection = _db,
) -> Any:
    result = service.cancel_cost_log(conn, ctx, cost_log_id, body)
    conn.commit()
    return _hide(ctx, result)


# ---- equipment views -------------------------------------------------------------------------------------------------


# @trace FR-EQUIP-03
@router.get("/equipment-usages")
def list_equipment_usages(
    equipment_code_id: uuid.UUID | None = None, period_from: date | None = None, period_to: date | None = None,
    include_cancelled: bool = False, limit: int = Query(service.DEFAULT_LIMIT, ge=1, le=service.MAX_LIMIT),
    offset: int = Query(0, ge=0), farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _equipment_view,
    conn: Connection = _db,
) -> Any:
    _need_order("period_from", period_from, period_to)
    farm = _account(ctx)
    ctx_farm = authorize(conn, ctx.user_id, "EQUIPMENT_VIEW", farm)
    service.check_equipment_code(conn, equipment_code_id)
    return _hide(ctx_farm, service.equipment_usage_history(
        conn, ctx_farm, farm, equipment_code_id=equipment_code_id, date_from=period_from, date_to=period_to,
        include_cancelled=include_cancelled, limit=limit, offset=offset,
    ))


# @trace FR-EQUIP-02, FR-EQUIP-03
@router.get("/equipment/cost-summary")
def equipment_cost_summary(
    crop_cycle_id: str | None = None, equipment_code_id: uuid.UUID | None = None, period_from: date | None = None,
    period_to: date | None = None, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _equipment_view,
    conn: Connection = _db,
) -> Any:
    if crop_cycle_id is not None:  # FR-EQUIP-02: totals of one cycle (the WO-208 answer, unchanged)
        cid = _need_cycle(crop_cycle_id)
        try:  # the cycle names the account
            cycle_farm = get_cycle_scope(conn, cid).farm_business_id
        except AppError as exc:
            raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다") from exc
        if cycle_farm is None or (ctx.farm_business_id is not None and ctx.farm_business_id != cycle_farm):
            raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다")
        ctx_cycle = authorize(conn, ctx.user_id, "EQUIPMENT_VIEW", cycle_farm)
        return _hide(ctx_cycle, cost_summary_of_cycle(conn, ctx_cycle, cid))
    if equipment_code_id is None and period_from is None and period_to is None:
        _need_cycle(None)  # neither a cycle nor a machine/period: the cycle is what is missing
    _need_order("period_from", period_from, period_to)  # FR-EQUIP-03: one machine (or all) over a period
    farm = _account(ctx)
    ctx_farm = authorize(conn, ctx.user_id, "EQUIPMENT_VIEW", farm)
    service.check_equipment_code(conn, equipment_code_id)
    return _hide(ctx_farm, service.equipment_cost_summary(
        conn, ctx_farm, farm, equipment_code_id=equipment_code_id, date_from=period_from, date_to=period_to,
    ))

router.include_router(money)
