"""Sale confirmation and channel comparison (DOM-16, FR-SALE-04, FR-SALE-05, WO-305).

Public service functions for the modules built after this one (PD-33: WO-306 settlement, WO-311, ``approvals``). Import
only these names; every function works on the caller's ``Connection`` and never commits.

* ``get_confirmation(conn, sale_id)``   ``Confirmation``: status, confirmer (``sales_log.approved_by``) and time; the
  settlement confirmer must be another identity (BMD-0017, ``core.permissions.require_distinct_actors``)
* ``pending_sales_confirmations(conn, farm_ids, crop_cycle_id=, field_ids=, include_amount=)``  PENDING sales as
  approval items (ADR-0063 shape: type, target_id, title, crop_cycle_id, amount, requested_at, requested_by)
* ``pending_for_caller(conn, ctx, crop_cycle_id=)``  the same, limited to what the caller may confirm
* ``channel_summary(conn, crop_cycle_id)``  per-channel quantity, amount, average price, deductions, net amount
"""
from app.modules.sales_confirm.service import (
    PENDING_TYPE,
    Confirmation,
    channel_summary,
    get_confirmation,
    pending_for_caller,
    pending_sales_confirmations,
)

__all__ = [
    "PENDING_TYPE",
    "Confirmation",
    "channel_summary",
    "get_confirmation",
    "pending_for_caller",
    "pending_sales_confirmations",
]
