"""Work-plan endpoints (API spec Core v1.26 section 4 DOM-04; WO-202).

* ``POST /work-plans``                          WORK_PLAN_CREATE   (FR-PLAN-01)
* ``GET /work-plans?crop_cycle_id=&assignee_id=&planned_date=&from=&to=&status=``  WORK_PLAN_VIEW (FR-PLAN-02, PD-09)
* ``PATCH /work-plans/{work_plan_id}``          WORK_PLAN_UPDATE   (FR-PLAN-02)
* ``POST /work-plans/{work_plan_id}/cancel``    WORK_PLAN_UPDATE   (FR-PLAN-02)
* ``POST /work-plans/{work_plan_id}/reassign``  WORK_PLAN_REASSIGN (FR-PLAN-05)
* ``GET /work-plans/{work_plan_id}/history``    WORK_PLAN_VIEW     (FR-PLAN-02, FR-PLAN-05)

Not here: ``GET /work-plans/kpi`` (FR-PLAN-04, WO-203) and ``GET /work-plans/overdue`` (FR-PLAN-06, WO-211).
No money/approval endpoint (no ``IdempotentRoute``), no prep-account state check (planning is open to FARM_STARTUP_PREP
accounts). The router commits once. This module deliberately has no ``from __future__ import annotations``: FastAPI
must see real annotation objects.
"""
import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.engine import Connection

from app.core.errors import PERMISSION_DENIED, VALIDATION_FAILED, AppError, FieldError
from app.core.permissions import AuthzContext, authorize, require_permission
from app.core.sensitive import FIELD_WORKER_HIDDEN_FIELDS, filter_sensitive
from app.modules.auth.deps import auth_db
from app.modules.crop_cycle import ensure_cycle_access, get_cycle_scope
from app.modules.work_plan import gates, schemas, service

router = APIRouter(tags=["work_plan"])

# FR-AUTH-04 minimum plus the planned cost: a cost estimate is not something a field worker needs (assumption A-5).
HIDDEN_FOR_FIELD_WORKER = FIELD_WORKER_HIDDEN_FIELDS | service.COST_FIELDS

_db = Depends(auth_db)
# Farm-agnostic or farm-named: the plan's / cycle's account is resolved from the body or the query inside the handler.
_create = Depends(require_permission("WORK_PLAN_CREATE"))
_list = Depends(require_permission("WORK_PLAN_VIEW"))
_view_row = Depends(gates.plan_gate("WORK_PLAN_VIEW"))
_update_row = Depends(gates.plan_gate("WORK_PLAN_UPDATE"))
_reassign_row = Depends(gates.plan_gate("WORK_PLAN_REASSIGN"))


def _hide(ctx: AuthzContext, data: Any) -> Any:
    return filter_sensitive(ctx.roles, data, HIDDEN_FOR_FIELD_WORKER)


# @trace FR-PLAN-01
@router.post("/work-plans", status_code=201)
def create_work_plan(
    body: schemas.PlanCreate, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _create,
    conn: Connection = _db,
) -> dict[str, Any]:
    result = service.create_plan(conn, ctx, body)
    conn.commit()
    return result  # FARM_OWNER / FARM_MANAGER only (seed): the cost figure is not hidden


# @trace FR-PLAN-02
@router.get("/work-plans")
def list_work_plans(
    crop_cycle_id: str | None = None, assignee_id: str | None = None, planned_date: str | None = None,
    date_from: Annotated[str | None, Query(alias="from")] = None,
    date_to: Annotated[str | None, Query(alias="to")] = None, status: str | None = None,
    farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _list, conn: Connection = _db,
) -> dict[str, Any]:
    q = service.parse_list_query(
        crop_cycle_id=crop_cycle_id, assignee_id=assignee_id, planned_date=planned_date, date_from=date_from,
        date_to=date_to, status=status,
    )
    farm = ctx.farm_business_id
    if q.crop_cycle_id is not None:  # the cycle names the account
        try:
            cycle_farm = get_cycle_scope(conn, q.crop_cycle_id).farm_business_id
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
    ctx_farm = authorize(conn, ctx.user_id, "WORK_PLAN_VIEW", farm)
    if q.crop_cycle_id is not None:
        ensure_cycle_access(conn, ctx_farm, q.crop_cycle_id)
    return {"items": _hide(ctx_farm, service.list_plans(conn, ctx_farm, farm, q))}


# @trace FR-PLAN-02
@router.patch("/work-plans/{work_plan_id}")
def update_work_plan(
    work_plan_id: str, body: schemas.PlanPatch, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _update_row, conn: Connection = _db,
) -> dict[str, Any]:
    result = service.update_plan(conn, ctx, work_plan_id, body)
    conn.commit()
    return result


# @trace FR-PLAN-02
@router.post("/work-plans/{work_plan_id}/cancel")
def cancel_work_plan(
    work_plan_id: str, body: schemas.CancelBody, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _update_row, conn: Connection = _db,
) -> dict[str, Any]:
    result = service.cancel_plan(conn, ctx, work_plan_id, body.reason)
    conn.commit()
    return result


# @trace FR-PLAN-05
@router.post("/work-plans/{work_plan_id}/reassign")
def reassign_work_plan(
    work_plan_id: str, body: schemas.ReassignBody, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _reassign_row, conn: Connection = _db,
) -> dict[str, Any]:
    result = service.reassign_plan(conn, ctx, work_plan_id, body)
    conn.commit()
    return result


# @trace FR-PLAN-02, FR-PLAN-05
@router.get("/work-plans/{work_plan_id}/history")
def get_work_plan_history(
    work_plan_id: str, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _view_row,
    conn: Connection = _db,
) -> dict[str, Any]:
    return service.list_history(conn, work_plan_id, hide_cost=service.must_hide_cost(ctx))
