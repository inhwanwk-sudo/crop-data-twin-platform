"""Settlement module (DOM-17, FR-SETTLE-01, 04, 05, WO-306).

Public service functions for the modules built after this one (PD-33: WO-307 payments, WO-308 profit, WO-310 closing,
WO-311, ``approvals``). Import only these names; every function works on the caller's ``Connection`` and never commits.

* ``get_settlement(conn, id)``                 the settlement as an API-shaped dict (404 when unknown; cancelled too)
* ``get_settlement_scope(conn, id)``           ``SettlementScope`` (account, sale, cycle, status, approver, sale date)
* ``ensure_settlement_access(conn, ctx, id)``  403 unless the caller may see the settlement's cycle
* ``settlement_status_of_sale(conn, sale_id)`` status of the live settlement of a sale, None when there is none
* ``settlement_statuses_of_sales(conn, ids)``  the same for many sales in one statement (``{sale_id: status|None}``)
* ``list_settlements_of_farm(conn, farm_id, ...)``  settlements of one account with filters and paging (ADR-0179 #1)
* ``settled_amount(conn, cycle_id, include_pending=False)``  sum of the CONFIRMED settlement amounts of a cycle
* ``pending_for_caller(conn, ctx, crop_cycle_id=)``  confirmed sales waiting for the settlement step (the source that
  ``approvals`` registers as ``SETTLEMENT_CONFIRM``); ``pending_settlement_confirmations`` is the account-level form

A writer of settlements or payments locks the crop cycle row ``FOR UPDATE`` first and the settlement row after it (as
the sale confirmation does); a payment writer must lock the settlement row so a cancel cannot race it.
"""
from app.modules.settlement.service import (
    PENDING_TYPE,
    SettlementScope,
    ensure_settlement_access,
    get_settlement,
    get_settlement_scope,
    list_settlements_of_farm,
    pending_for_caller,
    pending_settlement_confirmations,
    settled_amount,
    settlement_status_of_sale,
    settlement_statuses_of_sales,
    settlement_totals_of_cycles,
)

__all__ = ["settlement_totals_of_cycles", 
    "PENDING_TYPE",
    "SettlementScope",
    "ensure_settlement_access",
    "get_settlement",
    "get_settlement_scope",
    "list_settlements_of_farm",
    "pending_for_caller",
    "pending_settlement_confirmations",
    "settled_amount",
    "settlement_status_of_sale",
    "settlement_statuses_of_sales",
]
