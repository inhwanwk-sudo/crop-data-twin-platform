"""Stock disposal (DOM-15, FR-STORE-04, WO-408): request with 1..5 evidence photos, approval / rejection.

Importing this package registers, once and idempotently, the owner check of the stock-event evidence photos
(``GET /files/{file_id}`` for ``evidence_photo`` rows of an ``inventory_txn``;
``storage.register_stock_evidence_check``, WO-407) because this module is the one that creates those photos.

Public service functions for the modules built after this one (PD-33: the ``approvals`` source, WO-403/409): import only
these names, never the router, gates, rules or service. Every function works on the caller's ``Connection`` and never
commits; the caller has authorized the user.

* ``record_disposal_request(conn, ctx, lot_id, qty, txn_date, reason)``   a DISPOSAL event with a positive quantity and
  ``approval_status='PENDING'``; the balance of the lot is untouched until it is approved (agreed signature, WO-407)
* ``apply_disposal_decision(conn, ctx, inventory_txn_id, approve, reason, expected_updated_at=None)``   approve (the
  quantity then counts against the stock; 409 with the shortage when the balance would go negative) or reject; the
  requester can never decide his own request (403); the closing lock comes first (409); the disposal as the API shows it
* ``pending_disposals_for_caller(conn, ctx, crop_cycle_id=)``   PENDING disposals the caller may approve, as approval
  items (ADR-0063 shape: type ``STORAGE_APPROVE``, target_id = inventory_txn_id, title, crop_cycle_id, requested_at,
  requested_by); his own requests left out (ADR-0056); no money key

This module is the only writer of the approval columns of ``inventory_txn`` and of the ``inventory_txn_id`` rows of
``evidence_photo``.
"""
from app.modules.storage import register_stock_evidence_check
from app.modules.storage_disposal.service import (
    apply_disposal_decision,
    pending_disposals_for_caller,
    record_disposal_request,
)

register_stock_evidence_check()

__all__ = ["apply_disposal_decision", "pending_disposals_for_caller", "record_disposal_request"]
