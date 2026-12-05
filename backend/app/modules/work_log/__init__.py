"""Work-log module (DOM-05, FR-WORK-01/02/05, FR-PLAN-03/04, WO-203).

Public service functions for the modules built after this one (PD-33: WO-204 sync, WO-205/207/208 usage, WO-209
corrections, WO-210 photos). Import only these names, never the router, the gates or the rules directly; every function
works on the caller's ``Connection`` and never commits.

* ``get_work_log(conn, id)``            the log as an API-shaped dict incl. plan comparison (404 when unknown)
* ``get_work_log_scope(conn, id)``      ``LogScope``: cycle, account, field, work date, plan, author, cancel flag
* ``get_log_date(conn, id)``            the work date that picks the closing month (ADR-0070)
* ``ensure_log_access(conn, ctx, id)``  403 unless the caller may see this log (account + ASSIGNED_FIELDS)
* ``count_live_logs_of_plan(conn, plan_id, exclude_work_log_id=None)``   live logs of a plan (ADR-0064 section 5)
* ``create_log(conn, ctx, body)``       register one work log with all rules (exposed for WO-204 sync, 2026-11-20)
* ``reject_money_input(ctx, names)``    FIELD_WORKER may not send money fields: 403, field names (ADR-0176 sec. 2)
* ``hide_conflict_money(roles, data)``  FIELD_WORKER sees no money key in ``sync_conflict_data`` (ADR-0176 section 3)
"""
from app.modules.work_log.service import (
    LogScope,
    count_live_logs_of_plan,
    create_log,
    ensure_log_access,
    get_log_date,
    get_work_log,
    get_work_log_scope,
    hide_conflict_money,
    reject_money_input,
)

__all__ = [
    "LogScope",
    "count_live_logs_of_plan",
    "create_log",
    "ensure_log_access",
    "get_log_date",
    "get_work_log",
    "get_work_log_scope",
    "hide_conflict_money",
    "reject_money_input",
]
