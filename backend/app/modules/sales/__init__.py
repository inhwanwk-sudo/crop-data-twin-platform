"""Sales module (DOM-16, FR-SALE-01, 02, 06, 07, WO-304).

Public service functions for the modules built after this one (PD-33: WO-305 confirm, WO-306 settlement, WO-308
profit). Import only these names; every function works on the caller's ``Connection`` and never commits.

* ``get_sales_log(conn, id)``                    the sale as an API-shaped dict (404 when unknown; cancelled too)
* ``list_sales_of_cycle(conn, cycle_id, include_cancelled=False)``   sales of a cycle, oldest sale date first
* ``net_sales_amount(conn, cycle_id)``           sum of ``sales_amount`` of the non-cancelled sales
* ``get_sales_scope(conn, id)``                  ``SalesScope`` (account, cycle, status, sold_at, creator, approver)
* ``remaining_sellable_qty(conn, cycle_id)``     live harvest marketable quantity minus live sales
* ``ensure_sales_access(conn, ctx, id)``         403 unless the caller may see the sale's cycle

* ``register_lot_mode(handler)`` / ``get_lot_mode()``   the extension point of lot-allocated sales (``lot_hook``): the
                                                 Extended ``sales_lot`` registers it when it loads (ADR-0180 #1)

A writer of sales (confirm, cancel, correction) locks the crop cycle row ``FOR UPDATE`` first, as the harvest does.
"""
from app.modules.sales.lot_hook import LotAllocationRequest, LotModeHandler, get_lot_mode, register_lot_mode
from app.modules.sales.service import (
    SalesScope,
    ensure_sales_access,
    get_sales_log,
    get_sales_scope,
    list_sales_of_cycle,
    net_sales_amount,
    remaining_sellable_qty,
    sales_totals_of_cycles,
)

__all__ = ["sales_totals_of_cycles", 
    "LotAllocationRequest",
    "LotModeHandler",
    "SalesScope",
    "ensure_sales_access",
    "get_lot_mode",
    "get_sales_log",
    "get_sales_scope",
    "list_sales_of_cycle",
    "net_sales_amount",
    "register_lot_mode",
    "remaining_sellable_qty",
]
