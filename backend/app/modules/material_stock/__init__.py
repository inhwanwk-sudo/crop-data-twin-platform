"""Material stock module (DOM-06, FR-MATERIAL-03/04/08, WO-206).

Public functions for the modules built after this one (PD-33). Import only these names, never the router, the gates or
the rules directly; every function works on the caller's ``Connection`` and never commits.

* ``get_stock_balance(conn, farm_business_id, material_type, material_name, unit)``   balance of one item and unit
* ``notify_after_decrease(conn, *, farm_business_id, material_type, material_name, unit, delta, today=None)``
      the ADR-0066 shortage alert; call it after any ledger move that lowers stock (usage deduction, adjustment down)
* ``list_stock(conn, farm, material_type, name_key, today)``   balance view + history, as the API returns it
* ``cost_summary(conn, crop_cycle_id)``                        cash / management material cost of one cycle
"""
from app.modules.material_stock.service import get_stock_balance, list_stock, notify_after_decrease
from app.modules.material_stock.summary import cost_summary

__all__ = ["cost_summary", "get_stock_balance", "list_stock", "notify_after_decrease"]
