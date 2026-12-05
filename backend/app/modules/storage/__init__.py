"""Storage module (DOM-15, FR-STORE-01, 02, 03, WO-407).

Importing this package registers the ``loss_factors`` provider with the profit module (ADR-0180 #1). The owner
  check of the
stock-event evidence photos (``GET /files/{file_id}``) is ``register_stock_evidence_check()``: NOT called at
  import, because
the WO-404 disaster test registers the same target itself and expects it free; WO-408 (which creates those photos) calls
it once at its load and updates that test.

Public service functions (PD-33; import only these; each works on the caller's ``Connection`` and never commits):

* ``lot_balance(conn, lot_id) -> Decimal``                     stock of a lot = sum of its events (0 when cancelled)
* ``list_lots_of_cycle(conn, crop_cycle_id, include_cancelled=False)``   lots with ``balance_qty`` and
                                                               ``pending_disposal_qty``
* ``has_live_lot(conn, crop_cycle_id) -> bool``                a live lot makes new sales lot allocations (ADR-0055)
* ``storage_loss_of_cycle(conn, crop_cycle_id, *, total_cost_amount=None, basis=None) -> dict``
      loss quantity / amount / unit cost; figures only, never subtracted from the net profit (ADR-0055). The profit
      view and the dashboard wire it into ``loss_factors`` (ADR-0180 #1).
* ``record_outbound(conn, ctx, lot_id, qty, txn_date, related_sales_log_id)``   OUTBOUND of a lot-allocated
  sale (WO-409);
      409 with the shortage when the balance would go negative
* ``record_restore(conn, ctx, lot_id, qty, txn_date, related_sales_log_id, reason)``   ADJUSTMENT + (sale edit/cancel)
* ``stock_in_limit(conn, crop_cycle_id)``                      what may still be stored (the cycle row locked
  by the caller)
* ``MONEY_FIELDS``                                             the money keys of this module's responses

For WO-408 (disposal; agreed signatures, implemented there): ``record_disposal_request(conn, ctx, lot_id, qty, txn_date,
reason)`` writes a DISPOSAL row (positive quantity, ``approval_status='PENDING'``, balance untouched until approved) and
``apply_disposal_decision(conn, ctx, inventory_txn_id, approve, reason)`` flips it to APPROVED / REJECTED (409 with the
shortage when approving would make the balance negative). Quantities are stored positive for INBOUND / OUTBOUND / LOSS /
DISPOSAL and signed for ADJUSTMENT / TRANSFER (``rules`` docstring). The evidence-photo owner check of ``inventory_txn``
rows is ``register_stock_evidence_check()`` (call it once; it is idempotent): WO-408 must not register a second one.
"""
from app.modules.profit import register_loss_factors_batch_provider, register_loss_factors_provider
from app.modules.storage.ledger import has_live_lot, lot_balance, record_outbound, record_restore
from app.modules.storage.owner_check import register_stock_evidence_check
from app.modules.storage.rules import MONEY_FIELDS
from app.modules.storage.service import (
    list_lots_of_cycle,
    loss_factors_for_profit,
    loss_factors_of_cycles,
    stock_in_limit,
    storage_loss_of_cycle,
)

register_loss_factors_provider(loss_factors_for_profit)
register_loss_factors_batch_provider(loss_factors_of_cycles)  # ADR-0183: the dashboard's batch form

__all__ = [
    "MONEY_FIELDS",
    "has_live_lot",
    "loss_factors_of_cycles",
    "list_lots_of_cycle",
    "lot_balance",
    "record_outbound",
    "record_restore",
    "register_stock_evidence_check",
    "stock_in_limit",
    "storage_loss_of_cycle",
]
