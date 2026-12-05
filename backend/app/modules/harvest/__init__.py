"""Harvest module (DOM-09, FR-HARV-01~05, WO-303).

Public service functions for the modules built after this one (PD-33: WO-304 direct sales deduction, WO-308 profit).
Import only these names, never the router, the gates or the rules directly; every function works on the caller's
``Connection`` and never commits.

* ``get_harvest(conn, id)``                    the harvest row as an API-shaped dict (404 when unknown; cancelled too)
* ``list_harvests_of_cycle(conn, cycle_id, include_cancelled=False)``   rows of a cycle, oldest harvest date first
* ``total_harvest_qty(conn, cycle_id)``        ``HarvestTotals``: count, period_start/end, raw/dried/processed/
                                               marketable/non_marketable totals of the live rows (cancelled excluded)
* ``marketable_qty_total(conn, cycle_id)``     Σ marketable_qty of the live rows (what FR-SALE-06 deducts sales from)
* ``marketable_qty_of_cycles(conn, cycle_ids)``  the same for many cycles in one statement (ADR-0183)
* ``HarvestTotals``                            the result type of ``total_harvest_qty``

Sales writers (WO-304) must lock the crop cycle row (``SELECT ... FOR UPDATE``) before reading the remaining quantity:
the harvest correction does the same, so a correction and a sale cannot both pass their check on stale totals.
"""
from app.modules.harvest.service import (
    HarvestTotals,
    get_harvest,
    list_harvests_of_cycle,
    marketable_qty_of_cycles,
    marketable_qty_total,
    total_harvest_qty,
)

__all__ = ["marketable_qty_of_cycles", 
    "HarvestTotals",
    "get_harvest",
    "list_harvests_of_cycle",
    "marketable_qty_total",
    "total_harvest_qty",
]
