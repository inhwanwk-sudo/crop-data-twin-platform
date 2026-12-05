"""Equipment module (DOM-08, FR-EQUIP-01/02/05/06/07, WO-208).

Public service functions for the modules built after this one (PD-33: WO-209 cancel cascade, WO-301 cost views). Import
only these names, never the router, the gates or the rules directly; every function works on the caller's
``Connection`` and never commits.

* ``create_equipment_usage(conn, ctx, work_log_id, body)``  add a usage + direct cost row
* ``update_equipment_usage(conn, ctx, usage_id, patch)``    correct; hours and area both 0 = cancel correction
* ``cancel_equipment_for_work_log(conn, work_log_id, reason, actor_user, *, actor_role=None)``
                                                            WO-209: zero every live usage of a cancelled work log
* ``get_equipment_usage(conn, id)`` / ``list_equipment_of_work_log(conn, work_log_id)``   API-shaped reads
* ``get_equipment_usage_scope(conn, usage_id)``             the ``LogScope`` of the usage's work log
* ``cost_summary_of_cycle(conn, ctx, crop_cycle_id)``       totals of one cycle
* ``EquipmentCreate`` / ``EquipmentPatch``                  request models
"""
from app.modules.equipment.rules import OWNERSHIP_TYPES, RATE_BASES
from app.modules.equipment.schemas import EquipmentCreate, EquipmentPatch
from app.modules.equipment.service import (
    cancel_equipment_for_work_log,
    cost_summary_of_cycle,
    create_equipment_usage,
    get_equipment_usage,
    get_equipment_usage_scope,
    list_equipment_of_work_log,
    update_equipment_usage,
)

__all__ = [
    "OWNERSHIP_TYPES",
    "RATE_BASES",
    "EquipmentCreate",
    "EquipmentPatch",
    "cancel_equipment_for_work_log",
    "cost_summary_of_cycle",
    "create_equipment_usage",
    "get_equipment_usage",
    "get_equipment_usage_scope",
    "list_equipment_of_work_log",
    "update_equipment_usage",
]
