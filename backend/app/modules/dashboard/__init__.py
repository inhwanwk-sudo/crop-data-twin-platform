"""Dashboard module (DOM-18: FR-PROFIT-03, FR-PROFIT-05, WO-309).

Roll-up of crop-cycle profit to field / crop / account and the role-specific dashboard.
Public service functions (PD-33):

* ``build_metrics(conn, ctx, farm, scope, year, basis, today=None)``  the dashboard of a PROFIT_VIEW holder
* ``worker_dashboard(conn, ctx, farm, year, today=None)``             the money-free worker view (/dashboard/worker)

Both work on the caller's ``Connection`` and never commit.
"""
from app.modules.dashboard.service import build_metrics, worker_dashboard

__all__ = ["build_metrics", "worker_dashboard"]
