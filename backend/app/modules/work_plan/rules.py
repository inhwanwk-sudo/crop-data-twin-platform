"""Pure rules of the work-plan module (FR-PLAN-01/02/05; ADR-0004, ADR-0051, ADR-0064, API spec Core v1.26 section 4).

No database access here. The state table is the one of ADR-0064 plus the cancel rule of the API spec:

* ``PLANNED``, ``DELAYED``: may be edited, reassigned, cancelled or completed (by a work log, ``complete_plan``).
* ``COMPLETED``: may only go back to ``PLANNED`` (the last work log was cancelled, ADR-0064 section 5).
* ``CANCELLED``: terminal; the row is kept (ADR-0019), never deleted.
* ``DELAYED`` is attached by the overdue batch (ADR-0052/0064 section 6), never set by a user.
"""
from __future__ import annotations

STATUSES = ("PLANNED", "COMPLETED", "DELAYED", "CANCELLED")

OPEN_STATUSES = ("PLANNED", "DELAYED")  # not executed yet: editable, reassignable, cancellable, completable
EDITABLE_FROM = OPEN_STATUSES
REASSIGNABLE_FROM = OPEN_STATUSES
CANCELLABLE_FROM = OPEN_STATUSES
COMPLETABLE_FROM = OPEN_STATUSES  # ADR-0064 section 2
REVERTABLE_FROM = ("COMPLETED",)  # ADR-0064 section 5

# CG-08 / ADR-0142: no plan on a closed, cancelled or failed crop cycle (a season-closed one is the close guard's 409).
CYCLE_STATUSES_WITHOUT_NEW_PLANS = ("CLOSED", "CANCELLED", "FAILED")

# Candidate roles (ADR-0096): a plan's assignee must hold one of these in the cycle's account.
CANDIDATE_ROLES = ("FIELD_WORKER", "FARM_MANAGER")

# PATCH fields that write a history row each, in the order the rows are written.
PATCH_FIELDS = ("planned_date", "target_quantity", "target_unit", "expected_cost_amount")

MIN_YEAR, MAX_YEAR = 2000, 2100
