"""Disaster module (DOM-12, FR-DISASTER-01, 02, 04, 05, WO-404).

Importing this package registers the ``GET /files/{file_id}`` owner check for ``evidence_photo`` (application start).

Public service functions (PD-33; import only these; each works on the caller's ``Connection`` and never commits):

* ``disaster_loss_of_cycle(conn, crop_cycle_id) -> dict``
      Sum of the estimated loss of the live logs of a cycle, the same per disaster type, ``is_estimate`` always true,
      amounts as ``Decimal``. SUMS ONLY: the loss is a loss FACTOR beside the net profit and is never subtracted
      from it (ADR-0055). WO-407 wires it into ``loss_factors`` (``disaster_estimated_loss_amount`` =
      ``total_estimated_loss_amount``, ``disaster_is_estimate`` = ``is_estimate``). Money visibility (a FIELD_WORKER
      sees none of ``MONEY_FIELDS``) is the caller's duty.
* ``list_disaster_logs(conn, crop_cycle_id, include_cancelled=False)``   the logs of a cycle, API-shaped
* ``get_disaster_log(conn, id)``                                         one log with its live evidence photos
* ``register_evidence_target_check("inventory_txn", fn)``
      The owner check of stock-event evidence photos (WO-408): the table ``evidence_photo`` is shared and
      ``core.files`` allows one check per table.
* ``MONEY_FIELDS``                                                       the money keys of this module's responses
"""
from app.modules.disaster.owner_check import register_evidence_target_check, register_owner_check
from app.modules.disaster.rules import MONEY_FIELDS
from app.modules.disaster.service import (
    disaster_loss_of_cycle,
    disaster_losses_of_cycles,
    get_disaster_log,
    list_disaster_logs,
)

register_owner_check()

__all__ = [
    "MONEY_FIELDS",
    "disaster_loss_of_cycle",
    "disaster_losses_of_cycles",
    "get_disaster_log",
    "list_disaster_logs",
    "register_evidence_target_check",
]
