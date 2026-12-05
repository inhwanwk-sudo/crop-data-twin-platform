"""Field endpoints (API spec Core v1.26 section 2 DOM-02 and section 0.0.15-C; WO-107).

* ``GET/POST /fields``, ``PATCH /fields/{id}``, ``POST /fields/{id}/cancel``      FIELD_VIEW / CREATE / UPDATE
* ``GET/POST /fields/{id}/plots``, ``PATCH /plots/{id}``, ``POST /plots/{id}/cancel``   FIELD_VIEW / CREATE / UPDATE
* ``GET/POST /fields/{id}/lease-contracts``, ``PATCH``/``cancel`` of ``/lease-contracts/{id}``   FIELD_LEASE_MANAGE
* ``GET/POST /fields/{id}/assignments``, ``POST /field-assignments/{id}/end``   FIELD_ASSIGN (PD-11 helper)

Every read of rows goes through the ASSIGNED_FIELDS rule (FIELD_WORKER: current assignments only).
The router commits once.
"""
from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.engine import Connection

from app.core import cancel
from app.core.permissions import AuthzContext, require_permission
from app.modules.auth.deps import auth_db
from app.modules.field import gates, schemas, service

router = APIRouter(tags=["field"])

_db = Depends(auth_db)
_list = Depends(require_permission("FIELD_VIEW", farm_required=True))
_create = Depends(require_permission("FIELD_CREATE", farm_required=True))
_update = Depends(require_permission("FIELD_UPDATE", field_param="field_id"))
_plots_view = Depends(require_permission("FIELD_VIEW", field_param="field_id"))
_plots_create = Depends(require_permission("FIELD_CREATE", field_param="field_id"))
_lease_field = Depends(require_permission("FIELD_LEASE_MANAGE", field_param="field_id"))
_assign_field = Depends(require_permission("FIELD_ASSIGN", field_param="field_id"))
_plot_update = Depends(gates.row_gate("FIELD_UPDATE", "plot_id", gates.PLOT_FIELD))
_lease_row = Depends(gates.row_gate("FIELD_LEASE_MANAGE", "lease_contract_id", gates.LEASE_FIELD))
_assign_row = Depends(gates.row_gate("FIELD_ASSIGN", "field_assignment_id", gates.ASSIGNMENT_FIELD))


# @trace FR-FIELD-01, FR-AUTH-02
@router.get("/fields")
def list_fields(
    farm_business_id: uuid.UUID, include_cancelled: bool = False, ctx: AuthzContext = _list, conn: Connection = _db
) -> dict[str, Any]:
    return {"items": service.list_fields(conn, ctx, farm_business_id, include_cancelled)}


# @trace FR-FIELD-01, FR-FIELD-03, FR-FIELD-05
@router.post("/fields", status_code=201)
def create_field(
    body: schemas.FieldCreate, farm_business_id: uuid.UUID, ctx: AuthzContext = _create, conn: Connection = _db
) -> dict[str, Any]:
    result = service.create_field(conn, ctx, farm_business_id, body)
    conn.commit()
    return result


# @trace FR-FIELD-02, FR-FIELD-03
@router.patch("/fields/{field_id}")
def update_field(
    field_id: uuid.UUID, body: schemas.FieldPatch, ctx: AuthzContext = _update, conn: Connection = _db
) -> dict[str, Any]:
    result = service.update_field(conn, ctx, field_id, body)
    conn.commit()
    return result


# @trace FR-FIELD-02
@router.post("/fields/{field_id}/cancel")
def cancel_field(
    field_id: uuid.UUID, body: schemas.CancelBody, ctx: AuthzContext = _update, conn: Connection = _db
) -> dict[str, Any]:
    reason = cancel.require_reason(body)
    result = service.cancel_field(conn, ctx, field_id, reason)
    conn.commit()
    return result


# ---- plots ----------------------------------------------------------------------------------------------------------

# @trace FR-FIELD-02, FR-AUTH-02
@router.get("/fields/{field_id}/plots")
def list_plots(
    field_id: uuid.UUID, include_cancelled: bool = False, ctx: AuthzContext = _plots_view, conn: Connection = _db
) -> dict[str, Any]:
    return {"items": service.list_plots(conn, field_id, include_cancelled)}


# @trace FR-FIELD-02
@router.post("/fields/{field_id}/plots", status_code=201)
def create_plot(
    field_id: uuid.UUID, body: schemas.PlotCreate, ctx: AuthzContext = _plots_create, conn: Connection = _db
) -> dict[str, Any]:
    result = service.create_plot(conn, ctx, field_id, body)
    conn.commit()
    return result


# @trace FR-FIELD-02
@router.patch("/plots/{plot_id}")
def update_plot(
    plot_id: uuid.UUID, body: schemas.PlotPatch, ctx: AuthzContext = _plot_update, conn: Connection = _db
) -> dict[str, Any]:
    result = service.update_plot(conn, ctx, plot_id, body)
    conn.commit()
    return result


# @trace FR-FIELD-02
@router.post("/plots/{plot_id}/cancel")
def cancel_plot(
    plot_id: uuid.UUID, body: schemas.CancelBody, ctx: AuthzContext = _plot_update, conn: Connection = _db
) -> dict[str, Any]:
    reason = cancel.require_reason(body)
    result = service.cancel_plot(conn, ctx, plot_id, reason)
    conn.commit()
    return result


# ---- lease contracts ------------------------------------------------------------------------------------------------

# @trace FR-FIELD-04
@router.get("/fields/{field_id}/lease-contracts")
def list_leases(
    field_id: uuid.UUID, include_cancelled: bool = False, ctx: AuthzContext = _lease_field, conn: Connection = _db
) -> dict[str, Any]:
    return {"items": service.list_leases(conn, field_id, include_cancelled)}


# @trace FR-FIELD-04
@router.post("/fields/{field_id}/lease-contracts", status_code=201)
def create_lease(
    field_id: uuid.UUID, body: schemas.LeaseCreate, ctx: AuthzContext = _lease_field, conn: Connection = _db
) -> dict[str, Any]:
    result = service.create_lease(conn, ctx, field_id, body)
    conn.commit()
    return result


# @trace FR-FIELD-04
@router.patch("/lease-contracts/{lease_contract_id}")
def update_lease(
    lease_contract_id: uuid.UUID, body: schemas.LeasePatch, ctx: AuthzContext = _lease_row, conn: Connection = _db
) -> dict[str, Any]:
    result = service.update_lease(conn, ctx, lease_contract_id, body)
    conn.commit()
    return result


# @trace FR-FIELD-04
@router.post("/lease-contracts/{lease_contract_id}/cancel")
def cancel_lease(
    lease_contract_id: uuid.UUID, body: schemas.CancelBody, ctx: AuthzContext = _lease_row, conn: Connection = _db
) -> dict[str, Any]:
    reason = cancel.require_reason(body)
    result = service.cancel_lease(conn, ctx, lease_contract_id, reason)
    conn.commit()
    return result


# ---- assignments (PD-11 helper; endpoints exist only in the API change log) ------------------------------------------

# @trace FR-FIELD-01, FR-AUTH-02
@router.get("/fields/{field_id}/assignments")
def list_assignments(field_id: uuid.UUID, ctx: AuthzContext = _assign_field, conn: Connection = _db) -> dict[str, Any]:
    return {"items": service.list_assignments(conn, field_id)}


# @trace FR-FIELD-01, FR-AUTH-02
@router.post("/fields/{field_id}/assignments", status_code=201)
def create_assignment(
    field_id: uuid.UUID, body: schemas.AssignmentCreate, ctx: AuthzContext = _assign_field, conn: Connection = _db
) -> dict[str, Any]:
    result = service.create_assignment(conn, ctx, field_id, body)
    conn.commit()
    return result


# @trace FR-FIELD-01, FR-AUTH-02
@router.post("/field-assignments/{field_assignment_id}/end")
def end_assignment(
    field_assignment_id: uuid.UUID, body: schemas.CancelBody, ctx: AuthzContext = _assign_row, conn: Connection = _db
) -> dict[str, Any]:
    reason = cancel.require_reason(body)
    result = service.end_assignment(conn, ctx, field_assignment_id, reason)
    conn.commit()
    return result
