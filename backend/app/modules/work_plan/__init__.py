"""Work-plan module (DOM-04, FR-PLAN-01/02/05, WO-202).

Public service functions for the modules built after this one (PD-33; WO-203 work logs, WO-211 notifications). Import
only these names, never the router, the gates or the rules directly; every function works on the caller's
``Connection`` and never commits.

* ``get_work_plan(conn, id)``                 the plan as an API-shaped dict (404 when unknown)
* ``complete_plan(conn, ...)``                PLANNED/DELAYED -> COMPLETED for a work log (history + audit, ADR-0064)
* ``revert_plan_completion(conn, ...)``       COMPLETED -> PLANNED after the last work log was cancelled (ADR-0064)
* ``list_cycle_plans(conn, crop_cycle_id)``   the plans of a cycle (KPI use), cancelled ones only on request
* ``list_plans_of_cycles(conn, ids, assignee_id=None)``  the same for many cycles in one statement (ADR-0183)
* ``mark_delayed(conn, *, work_plan_id, actor_user=None, ...)``  PLANNED -> DELAYED (history + audit; WO-211 batch)
* ``is_assignee_candidate(conn, ...)``        ADR-0096/0108/0168 candidate rule
* ``STATUSES``                                the four status values
"""
from app.modules.work_plan.rules import STATUSES
from app.modules.work_plan.service import (
    complete_plan,
    get_work_plan,
    is_assignee_candidate,
    list_cycle_plans,
    list_plans_of_cycles,
    mark_delayed,
    revert_plan_completion,
)

__all__ = [
    "STATUSES",
    "complete_plan",
    "get_work_plan",
    "is_assignee_candidate",
    "list_cycle_plans",
    "list_plans_of_cycles",
    "mark_delayed",
    "revert_plan_completion",
]
