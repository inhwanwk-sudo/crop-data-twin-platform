"""Owner check of ``GET /files/{file_id}`` for ``observation_photo`` rows (FR-PEST-01; ADR-0084, ADR-0157 #2).

``files.get_file`` finds the photo by its primary key, answers 404 for a cancelled photo before anything else and then
calls the function registered for the TABLE. ``observation_photo`` serves two parents: a pest log (this module) and a
growth observation (WO-401). ``core.files`` allows one check per table, so this one dispatches on the row:

* ``pest_log_id`` set: the caller must hold ``PEST_DISEASE_VIEW`` in the log's account and, under ASSIGNED_FIELDS
  (FIELD_WORKER), be assigned to the log's crop cycle (ADR-0168). A cancelled log keeps its photos viewable (ADR-0019).
* ``growth_observation_id`` set: the check registered with ``register_observation_target_check("growth_observation",
  fn)`` decides; with none registered the photo is NOT served (fail closed).
"""
from __future__ import annotations

import uuid
from collections.abc import Callable, Mapping
from typing import Any

from sqlalchemy.engine import Connection

from app.core import files
from app.core.errors import NOT_FOUND, PERMISSION_DENIED, AppError
from app.core.permissions import authorize
from app.modules.crop_cycle import ensure_cycle_access
from app.modules.pest import service

TABLE = "observation_photo"
TARGETS = ("growth_observation",)  # the other parents of an observation photo

TargetCheck = Callable[[Connection, uuid.UUID, Mapping[str, Any]], bool]
_target_checks: dict[str, TargetCheck] = {}


def register_observation_target_check(target: str, check: TargetCheck) -> None:
    """Public: register the owner check of the photos of another parent (``"growth_observation"``, WO-401).
    ``check(conn, user_id, photo_row) -> bool`` (True serves the file, False is a 403). One check per target; a second
    call is a ``ValueError``."""
    if target not in TARGETS:
        raise ValueError(f"not an observation photo target: {target}")
    if target in _target_checks:
        raise ValueError(f"an observation check is already registered for {target}")
    _target_checks[target] = check


def observation_photo_owner_check(conn: Connection, user_id: uuid.UUID, photo_row: Mapping[str, Any]) -> bool:
    log_id = photo_row.get("pest_log_id")
    if log_id is None:
        check = _target_checks.get("growth_observation") if photo_row.get("growth_observation_id") is not None else None
        return bool(check is not None and check(conn, user_id, photo_row))
    try:
        scope = service.get_log_scope(conn, log_id)
        if scope.farm_business_id is None:
            return False
        ctx = authorize(conn, user_id, "PEST_DISEASE_VIEW", scope.farm_business_id)
        ensure_cycle_access(conn, ctx, scope.crop_cycle_id)
    except AppError as exc:
        if exc.error_code in (PERMISSION_DENIED, NOT_FOUND):
            return False
        raise
    return True


def register_owner_check() -> None:
    """Idempotent: a second call (module reload, test restore) is a no-op when a check is already registered."""
    try:
        files.register_file_owner_check(TABLE, observation_photo_owner_check)
    except ValueError:
        pass
