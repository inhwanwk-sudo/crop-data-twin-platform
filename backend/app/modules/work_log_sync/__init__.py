"""Offline sync of work logs (DOM-05, FR-WORK-03/04, WO-204).

* ``sync_items(conn, ctx, raw_items)``   process a batch item by item (idempotent, conflicts kept); returns one result
  dict per item. Unlike the other services it COMMITS after every item (each item is its own transaction, so a failed
  item never rolls back the others and the advisory key lock is released at once).
* ``parse_envelope(body)``                 400 ``VALIDATION_FAILED`` unless the body is ``{"items": [...]}`` /
  ``{"work_log": [...]}`` with 1..100 objects; returns the list.
"""
from app.modules.work_log_sync.service import parse_envelope, sync_items

__all__ = ["parse_envelope", "sync_items"]
