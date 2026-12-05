"""Month / season closing, reopen request and approval, close status (DOM-19; FR-AUTH-20, 21, 22, FR-WORK-09; WO-310).

The write guard itself is ``core.close_guard``; this module owns the ``close_period`` rows. Public service functions
(PD-33; each works on the caller's ``Connection`` and never commits):

* ``pending_reopen_for_caller(conn, ctx, crop_cycle_id=None)``  waiting reopen requests as approval items (ADR-0063
  shape) for ``approvals`` to add as the ``CLOSE_PERIOD_REOPEN`` source
* ``close_status(conn, farm_business_id, month, visible_cycles=None)``  the read model of ``GET .../close-status``
"""
from app.modules.close_period.service import close_status, pending_reopen_for_caller

__all__ = ["close_status", "pending_reopen_for_caller"]
