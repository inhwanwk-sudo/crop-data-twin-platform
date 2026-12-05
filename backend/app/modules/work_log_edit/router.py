"""Work-log correction endpoints (API spec Core v1.26 section 5 DOM-05; WO-209).

* ``PATCH /work-logs/{work_log_id}``                    WORK_LOG_UPDATE (FR-WORK-06 administrators, FR-WORK-07 author)
* ``POST /work-logs/{work_log_id}/cancel``              WORK_LOG_UPDATE (FR-WORK-06, FR-WORK-07; cascade, ADR-0054)
* ``POST /work-logs/{work_log_id}/resolve-conflict``    WORK_LOG_UPDATE, administrators only (FR-WORK-06, ADR-0148)
* ``GET /work-logs/{work_log_id}/history``              WORK_LOG_VIEW (FR-WORK-08)

None of them is a money/approval endpoint of API spec 0.5.3 (no ``IdempotentRoute``); they are open to
FARM_STARTUP_PREP accounts. The router commits once. This module deliberately has no ``from __future__ import
annotations``: FastAPI must see real annotation objects.
"""
import uuid
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.engine import Connection

from app.core.permissions import AuthzContext
from app.core.sensitive import FIELD_WORKER_HIDDEN_FIELDS, filter_sensitive
from app.modules.auth.deps import auth_db
from app.modules.work_log import hide_conflict_money
from app.modules.work_log_edit import gates, schemas, service

router = APIRouter(tags=["work_log_edit"])

HIDDEN_FOR_FIELD_WORKER = FIELD_WORKER_HIDDEN_FIELDS | frozenset({"expected_cost_amount"})

_db = Depends(auth_db)
_update = Depends(gates.edit_gate("WORK_LOG_UPDATE"))
_view = Depends(gates.edit_gate("WORK_LOG_VIEW"))


def _hide(ctx: AuthzContext, data: Any) -> Any:
    shown = filter_sensitive(ctx.sensitive_roles, data, HIDDEN_FOR_FIELD_WORKER)
    return hide_conflict_money(ctx.sensitive_roles, shown)


# @trace FR-WORK-06, FR-WORK-07, FR-WORK-08
@router.patch("/work-logs/{work_log_id}")
def update_work_log(
    work_log_id: str, body: schemas.WorkLogPatch, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _update, conn: Connection = _db,
) -> Any:
    result = service.update_work_log(conn, ctx, work_log_id, body)
    conn.commit()
    return _hide(ctx, result)


# @trace FR-WORK-06, FR-WORK-07, FR-COST-02
@router.post("/work-logs/{work_log_id}/cancel")
def cancel_work_log(
    work_log_id: str, body: schemas.CancelBody, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _update, conn: Connection = _db,
) -> Any:
    result = service.cancel_work_log(conn, ctx, work_log_id, body.reason, body.expected_updated_at)
    conn.commit()
    return _hide(ctx, result)


# @trace FR-WORK-06
@router.post("/work-logs/{work_log_id}/resolve-conflict")
def resolve_work_log_conflict(
    work_log_id: str, body: schemas.ResolveBody, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _update, conn: Connection = _db,
) -> Any:
    result = service.resolve_conflict(conn, ctx, work_log_id, body.resolution, body.reason, body.expected_updated_at)
    conn.commit()
    return _hide(ctx, result)


# @trace FR-WORK-08
@router.get("/work-logs/{work_log_id}/history")
def get_work_log_history(
    work_log_id: str, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _view, conn: Connection = _db,
) -> Any:
    return {"items": service.list_history(conn, work_log_id)}
