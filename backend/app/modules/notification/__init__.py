"""Notification module (DOM-04/DOM-22 notifications, FR-PLAN-06, WO-211; ADR-0052/0083/0086/0173).

Public functions for the modules built after this one (PD-33). Import only these names, never the router or the
internals. Every function works on the caller's ``Connection`` and never commits.

* ``create_notification(conn, ...)``      one PENDING push notification (hook for FR-RISK-04, W4); the body must not
                                          hold money terms; ``dedupe=True`` skips an existing WORK_PLAN_OVERDUE row
* ``scan_overdue_plans(conn, now)``       body of the ``overdue_plan_alert`` job (marks DELAYED, notifies the assignee)
* ``dispatch_pending(conn, sender, now)`` body of the ``notification_dispatch`` job (send, retry 1/5/15 min, FAILED)
* ``list_overdue_plans(conn, ...)``       the query behind ``GET /work-plans/overdue``
* ``retry_delay(attempts)``               the retry ladder
"""
from app.modules.notification.dispatch import DispatchResult, dispatch_pending
from app.modules.notification.overdue import ScanResult, list_overdue_plans, scan_overdue_plans
from app.modules.notification.repo import create_notification
from app.modules.notification.rules import retry_delay

__all__ = [
    "DispatchResult",
    "ScanResult",
    "create_notification",
    "dispatch_pending",
    "list_overdue_plans",
    "retry_delay",
    "scan_overdue_plans",
]
