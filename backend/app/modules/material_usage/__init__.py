"""Material-usage module (DOM-06, FR-MATERIAL-01/02/05/07, WO-205).

Public service functions for the modules built after this one (PD-33: WO-206 stock, WO-209 corrections and cancel
cascade, WO-204 sync). Import only these names, never the router, the gates or the rules directly; every function works
on the caller's ``Connection`` and never commits.

* ``create_usage(conn, ctx, work_log_id, body)``    add a usage + detail + direct cost row + stock deduction
* ``update_usage(conn, ctx, usage_id, patch)``      correct quantity / unit / price; 0 = cancel correction (row stays)
* ``cancel_usages_for_work_log(conn, work_log_id, reason, actor_user, actor_role=None)``
                                                    WO-209: zero every live usage of a cancelled work log
* ``get_usage(conn, usage_id)`` / ``list_usages_of_work_log(conn, work_log_id)``   API-shaped reads
* ``get_usage_scope(conn, usage_id)``               the ``LogScope`` of the usage's work log
* ``record_usage_deduction(conn, ...)``             the stock hook: write a USAGE_DEDUCTION row (WO-206 interface)
* ``material_name_key(name)``                       ADR-0077 item key (what stock and safety stock compare on)
* ``MaterialCreate`` / ``MaterialPatch``            request models
"""
from app.modules.material_usage.rules import MATERIAL_TYPES, material_name_key
from app.modules.material_usage.schemas import MaterialCreate, MaterialPatch
from app.modules.material_usage.service import (
    cancel_usages_for_work_log,
    create_usage,
    get_usage,
    get_usage_scope,
    list_usages_of_work_log,
    record_usage_deduction,
    update_usage,
)

__all__ = [
    "MATERIAL_TYPES",
    "MaterialCreate",
    "MaterialPatch",
    "cancel_usages_for_work_log",
    "create_usage",
    "get_usage",
    "get_usage_scope",
    "list_usages_of_work_log",
    "material_name_key",
    "record_usage_deduction",
    "update_usage",
]
