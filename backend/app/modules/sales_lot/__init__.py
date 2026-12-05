"""Lot-allocated sales module (DOM-16 Extended, FR-SALE-03, FR-SALE-08, WO-409).

Importing this package registers the lot-mode handler with the Core ``sales`` module (``sales.register_lot_mode``,
ADR-0180 #1): from then on a ``POST /sales-logs`` with ``allocations`` books the sale, its ``sales_lot_allocation`` rows
and one OUTBOUND event per lot in one transaction; ``PATCH`` moves only the per-lot difference; ``cancel`` puts
the stock back. Without this package (no Extended module) a sale of a cycle that has a lot is 422 and Core sales
are untouched.

Public service functions (PD-33; import only these; each works on the caller's ``Connection`` and never commits):

* ``allocations_of_sale(conn, sales_log_id) -> list[dict]``    the allocation rows of a sale with the lot data
* ``suggest_allocation(conn, crop_cycle_id, sold_qty) -> dict`` the FIFO suggestion (reads only, ADR-0068)
"""
from app.modules.sales import register_lot_mode
from app.modules.sales_lot.service import LotModeHandler, allocations_of_sale, suggest_allocation

register_lot_mode(LotModeHandler())

__all__ = ["allocations_of_sale", "suggest_allocation"]
