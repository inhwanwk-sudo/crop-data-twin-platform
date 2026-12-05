"""Labor module (DOM-07, FR-LABOR-01..07, WO-207).

Public service functions for the modules built after this one (PD-33: WO-209 corrections and the cancel cascade, WO-204
sync, W3 cost and profit). Import only these names, never the router, the gates or the rules directly; every function
works on the caller's ``Connection`` and never commits.

* ``create_labor_usage(conn, ctx, work_log_id, body)``   add a usage + both cost figures + direct cost rows
* ``update_labor_usage(conn, ctx, usage_id, patch)``     correct type / paid / hours / days / rate; 0 days = cancel
* ``cancel_labor_for_work_log(conn, work_log_id, reason, actor_user, actor_role=None)``
                                                         WO-209: zero every live usage of a cancelled work log
* ``get_labor_usage(conn, usage_id)`` / ``list_labor_of_work_log(conn, work_log_id)``   API-shaped reads
* ``get_labor_usage_scope(conn, usage_id)``              the ``LogScope`` of the usage's work log
* ``effective_standard_rate(conn, farm_business_id, labor_type, day)``   the standard daily rate in force on a day
* ``cost_summary(conn, crop_cycle_id)``                  labor cost of a cycle by type and by basis (cash / management)
* ``LaborCreate`` / ``LaborPatch``                       request models

Cost rows (WO-207b, ADR-0110 section 3): one MANAGEMENT ``cost_log`` row per usage; the cash basis is judged by the
inclusion table (ADR-0098) from ``labor_usage.cash_cost_amount``, so summing ``cost_log`` never counts a usage twice.
"""

from app.modules.labor.rules import LABOR_TYPES, STANDARD_RATE_TYPES
from app.modules.labor.schemas import LaborCreate, LaborPatch
from app.modules.labor.service import (
    cancel_labor_for_work_log,
    cost_summary,
    create_labor_usage,
    effective_standard_rate,
    get_labor_usage,
    get_labor_usage_scope,
    labor_cash_of_cycles,
    list_labor_of_work_log,
    update_labor_usage,
)

__all__ = ["labor_cash_of_cycles", 
    "LABOR_TYPES",
    "STANDARD_RATE_TYPES",
    "LaborCreate",
    "LaborPatch",
    "cancel_labor_for_work_log",
    "cost_summary",
    "create_labor_usage",
    "effective_standard_rate",
    "get_labor_usage",
    "get_labor_usage_scope",
    "list_labor_of_work_log",
    "update_labor_usage",
]
