"""Subsidy module (DOM-09: FR-COST-04, FR-COST-07, WO-302).

Public service functions for the modules built after this one (PD-33: WO-308 profit). Import only these names, never the
router, the gates or the rules directly; every function works on the caller's ``Connection`` and never commits.

* ``subsidy_breakdown_of_cycle(conn, crop_cycle_id)``   live subsidy amounts per type as exact decimals
  (``operating_offset_amount``, ``income_offset_amount``, ``asset_investment_amount``; cancelled rows out)
* ``profit_effect(cost_total, sales_total, breakdown)``   the ADR-0156 section 6 figures:
  ``total_cost_amount`` = costs - operating offset, ``other_income_amount`` = income offset, ``net_profit_amount`` =
  sales + other income - total cost, ``asset_investment_amount`` apart (``cost_total`` is the cost module's
  total, which has no subsidy in it)
* ``create_subsidy``   the write (FARM_OWNER only; permission of the account is the caller's)
* ``SubsidyCreate`` request model; ``TYPES`` the three type codes; ``Breakdown`` / ``ProfitEffect`` result types
"""
from app.modules.subsidy.rules import TYPES, Breakdown, ProfitEffect, profit_effect
from app.modules.subsidy.schemas import SubsidyCreate
from app.modules.subsidy.service import create_subsidy, subsidy_breakdown_of_cycle, subsidy_breakdowns_of_cycles

__all__ = ["subsidy_breakdowns_of_cycles", 
    "TYPES",
    "Breakdown",
    "ProfitEffect",
    "SubsidyCreate",
    "create_subsidy",
    "profit_effect",
    "subsidy_breakdown_of_cycle",
]
