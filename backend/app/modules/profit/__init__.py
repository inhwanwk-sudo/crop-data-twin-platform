"""Profit module (DOM-18: FR-PROFIT-01, 02, 04, 06, 07, 08, 09, WO-308).

Public service functions for the modules built after this one (PD-33: WO-309 dashboard, WO-310 closing, WO-311). Import
only these names, never the router, the gates or the rules directly; every function works on the caller's
``Connection`` and never commits.

* ``recalculate_profit_summary(conn, crop_cycle_id, basis=None)``   recalculate from the sources, upsert
  ``profit_summary`` (CASH and MANAGEMENT) and return the view of ``basis`` (default MANAGEMENT); ``recompute_profit``
  is the same function under the name of the work order
* ``get_profit_summary(conn, crop_cycle_id, basis=None)``           the same figures (read-through: always current)
* ``list_profit_summaries(conn, crop_cycle_ids, basis=None)``       one view per cycle, in the given order
* ``figures_from_totals(cost, sales, op_offset, income_offset, asset)``  the same arithmetic from summed totals, no
  read or write (ADR-0183, the dashboard's farm-level aggregate); ``confirmation_of_counts(live, settled)``
* ``CASH`` / ``MANAGEMENT`` / ``BASES``                              basis codes
* ``loss_factors_of_cycles(conn, {cycle: total_cost})`` / ``register_loss_factors_batch_provider(fn)``  the batch
  form of the loss_factors hook for the dashboard (ADR-0183)
* ``register_loss_factors_provider(fn)``                            hook of the storage module for ``loss_factors``
  (ADR-0180 #1, WO-407): this package imports no Extended module

Amounts of the views are JSON-safe numbers; a view holds the figures of its basis, the subsidy breakdown, the rate,
the breakeven quantity / price (or the reason they cannot be computed), the gap to the targets, the confirmation state
("예상손익(부분확정)") and both bases under ``by_basis``. The figures follow every write of the source modules at once
(read-through); no source module calls back into this one.
"""
from app.modules.profit.rules import BASES, CASH, MANAGEMENT
from app.modules.profit.service import (
    confirmation_of_counts,
    figures_from_totals,
    get_profit_summary,
    list_profit_summaries,
    loss_factors_of_cycles,
    recalculate_profit_summary,
    register_loss_factors_batch_provider,
    register_loss_factors_provider,
)

recompute_profit = recalculate_profit_summary

__all__ = [
    "BASES",
    "CASH",
    "MANAGEMENT",
    "confirmation_of_counts",
    "figures_from_totals",
    "get_profit_summary",
    "list_profit_summaries",
    "loss_factors_of_cycles",
    "recalculate_profit_summary",
    "recompute_profit",
    "register_loss_factors_batch_provider",
    "register_loss_factors_provider",
]
