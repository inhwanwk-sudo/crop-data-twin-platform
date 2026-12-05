"""Work-log correction module (DOM-05, FR-WORK-06/07/08, FR-COST-02 cascade, WO-209).

Public service functions for the modules built after this one (PD-33). Import only these names, never the router, the
gates or the schemas directly; every function works on the caller's ``Connection`` and never commits.

* ``update_work_log(conn, ctx, id, patch)``      correct details / category / extra_data (reason, history, audit)
* ``cancel_work_log(conn, ctx, id, reason, expected_updated_at=None)``
                                                 cancel a log with its usage, cost, stock and plan cascade
* ``resolve_conflict(conn, ctx, id, resolution, reason, expected_updated_at=None)``
                                                 an administrator resolves a sync conflict (ADR-0148)
* ``list_history(conn, id)``                     the correction history of a log in change order
"""
from app.modules.work_log_edit.service import cancel_work_log, list_history, resolve_conflict, update_work_log

__all__ = ["cancel_work_log", "list_history", "resolve_conflict", "update_work_log"]
