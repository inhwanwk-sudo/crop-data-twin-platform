"""Shared-cost allocation module (DOM-09: FR-COST-03, FR-COST-09, WO-302).

Public service functions for the modules built after this one (PD-33: WO-308 profit, WO-310 closing). Import only these
names, never the router, the gates or the rules directly; every function works on the caller's ``Connection`` and never
commits.

* ``get_allocation_group(conn, allocation_group_id)``   one group, API-shaped: total, basis, state, the row of
  every target cycle (404 when unknown)
* ``list_allocations_of_cycle(conn, crop_cycle_id, include_cancelled=False)``   the allocations that charge one
  cycle (the share of that cycle and the total of the group)
* ``create_allocation`` / ``reallocate`` / ``cancel_allocation``   the writes (permission is the caller's)
* ``AllocationCreate`` / ``AllocationUpdate`` / ``AllocationCancel``   request models; ``BASES`` the three basis codes

The allocated rows are ordinary ``cost_log`` rows (``cost_origin = 'ALLOCATED'``), so ``app.modules.cost``
totals already include them in both bases (ADR-0098 section 4).
"""
from app.modules.cost_allocation.rules import BASES
from app.modules.cost_allocation.schemas import AllocationCancel, AllocationCreate, AllocationUpdate
from app.modules.cost_allocation.service import (
    cancel_allocation,
    create_allocation,
    get_allocation_group,
    list_allocations_of_cycle,
    reallocate,
)

__all__ = [
    "BASES",
    "AllocationCancel",
    "AllocationCreate",
    "AllocationUpdate",
    "cancel_allocation",
    "create_allocation",
    "get_allocation_group",
    "list_allocations_of_cycle",
    "reallocate",
]
