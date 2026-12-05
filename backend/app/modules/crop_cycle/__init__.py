"""Crop-cycle module (DOM-03, FR-CYCLE-01~08, WO-201).

Public service functions for the modules built after this one (PD-33). Import only these names, never the router, the
gates or the rules directly; every function works on the caller's ``Connection`` and never commits.

* ``get_crop_cycle(conn, id)``         the cycle as an API-shaped dict (404 when unknown)
* ``get_cycle_scope(conn, id)``        ``CycleScope``: account, field, plot and status of a cycle
* ``assert_cycle_status(conn, id, allowed)``   the status, or 409 ``INVALID_STATE_TRANSITION``
* ``ensure_cycle_access(conn, ctx, id)``       403 unless the caller may see this cycle (account + ASSIGNED_FIELDS)
* ``visible_cycle_ids(conn, ctx)``     ids the caller may see, ``None`` when the role is not row-restricted
* ``transition_status(conn, ...)``     move a cycle along the state table with history + audit (reason mandatory)
* ``STATUSES``                         the seven status values
"""
from app.modules.crop_cycle.rules import STATUSES
from app.modules.crop_cycle.service import (
    CycleScope,
    assert_cycle_status,
    ensure_cycle_access,
    get_crop_cycle,
    get_cycle_scope,
    transition_status,
    visible_cycle_ids,
)

__all__ = [
    "STATUSES",
    "CycleScope",
    "assert_cycle_status",
    "ensure_cycle_access",
    "get_crop_cycle",
    "get_cycle_scope",
    "transition_status",
    "visible_cycle_ids",
]
