"""Quality grade-change requests and approval (DOM-14, FR-QUAL-04, WO-406).

Public service functions for the modules built after this one (PD-33: ``approvals`` source, a later cleanup of the
quality cancel rule). Import only these names, never the router, gates, rules or schemas; every function works on the
caller's ``Connection`` and never commits.

* ``pending_grade_changes_for_caller(conn, ctx, crop_cycle_id=)``  PENDING requests the caller may approve, as approval
  items (ADR-0063 shape: type ``QUALITY_APPROVE``, target_id = history_id, title, crop_cycle_id, requested_at,
  requested_by); his own requests left out (ADR-0056); no money key
* ``has_pending_change(conn, quality_test_id)``  True while a PENDING request of the test exists (the same rule that
  makes ``quality`` refuse to cancel the test)

This module is the only writer of ``quality_test_history`` and of the grade columns of ``quality_test`` after the
registration (WO-405).
"""
from app.modules.quality_change.service import has_pending_change, pending_grade_changes_for_caller

__all__ = ["has_pending_change", "pending_grade_changes_for_caller"]
