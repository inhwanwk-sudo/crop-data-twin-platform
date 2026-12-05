"""Cost module (DOM-09 and the equipment views of DOM-08: FR-COST-01/05/06/08, FR-EQUIP-03, WO-301).

Public service functions for the modules built after this one (PD-33: WO-302 allocation and subsidies, WO-308 profit,
WO-310 closing). Import only these names, never the router, the gates or the rules directly; every function works on the
caller's ``Connection`` and never commits.

* ``list_cost_logs(conn, crop_cycle_id, *, date_from, date_to, cost_category, cost_origin, recognition_basis,
  include_cancelled, limit, offset)``   API-shaped rows of one cycle, newest first, cancelled rows out unless asked
* ``count_cost_logs(conn, crop_cycle_id, ...)``   the same filters, the count
* ``get_cost_log(conn, cost_log_id)``    one row (404 when unknown); ``get_cost_log_scope(conn, id)`` its ``CostScope``
* ``cost_total_by_basis(conn, crop_cycle_id, basis)``   ``Decimal`` total on ``CASH`` or ``MANAGEMENT`` (ADR-0098: labor
  cash from ``labor_usage.cash_cost_amount``, cancelled rows and subsidies out, one row per source, no double counting)
* ``cost_summary(conn, crop_cycle_id, basis)``   both totals, the chosen one by category, subsidies apart
* ``create_cost_log`` / ``update_cost_log`` / ``cancel_cost_log``   the manual-row writes (permission is the caller's)
* ``equipment_usage_history`` / ``equipment_cost_summary``   FR-EQUIP-03 reads
* ``CostCreate`` / ``CostPatch`` / ``CostCancel``   request models; ``CASH`` / ``MANAGEMENT`` / ``BASES`` constants
"""
from app.modules.cost.rules import BASES, CASH, MANAGEMENT
from app.modules.cost.schemas import CostCancel, CostCreate, CostPatch
from app.modules.cost.service import (
    CostScope,
    cancel_cost_log,
    check_equipment_code,
    cost_summary,
    cost_total_by_basis,
    cost_totals_of_cycles,
    count_cost_logs,
    create_cost_log,
    equipment_cost_summary,
    equipment_usage_history,
    get_cost_log,
    get_cost_log_scope,
    list_cost_logs,
    update_cost_log,
)

__all__ = ["cost_totals_of_cycles", 
    "BASES",
    "CASH",
    "MANAGEMENT",
    "CostCancel",
    "CostCreate",
    "CostPatch",
    "CostScope",
    "cancel_cost_log",
    "check_equipment_code",
    "cost_summary",
    "cost_total_by_basis",
    "count_cost_logs",
    "create_cost_log",
    "equipment_cost_summary",
    "equipment_usage_history",
    "get_cost_log",
    "get_cost_log_scope",
    "list_cost_logs",
    "update_cost_log",
]
