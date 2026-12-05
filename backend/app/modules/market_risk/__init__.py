"""Market-risk module (DOM-22: FR-RISK-01, FR-RISK-02, FR-RISK-04, WO-411; ADR-0016, 0052, 0056, 0107).

Public service functions for the modules built after this one (PD-33). Import only these names, never the router, the
gate or the rules directly; every function works on the caller's ``Connection`` and never commits. ``ctx`` is the
caller's ``AuthzContext`` (``require_permission`` or ``authorize``); the account and the cycle access are judged again
inside.

* ``get_market_risk(conn, ctx, id)``             one record with ``source`` and ``reference_gap`` (MARKET_RISK_VIEW)
* ``list_market_risks(conn, ctx, ...)``          live records of the account, filters ``crop_cycle_id`` / ``crop_id`` /
                                                 ``risk_level``, ``limit`` / ``offset``, with ``total``
* ``unit_cost_of_cycle(conn, ctx, cycle_id)``    profit total cost / marketable quantity of one cycle
* ``unit_cost_of_crop(conn, ctx, crop_id)``      production-weighted average over the crop's cycles (ADR-0107)

Market prices are entered by hand (FR-RISK-03); nothing here reads an external source.
"""
from app.modules.market_risk.service import get_market_risk, list_market_risks, unit_cost_of_crop, unit_cost_of_cycle

__all__ = ["get_market_risk", "list_market_risks", "unit_cost_of_crop", "unit_cost_of_cycle"]
