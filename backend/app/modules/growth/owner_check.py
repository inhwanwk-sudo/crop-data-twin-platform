"""Owner check of ``GET /files/{file_id}`` for the growth photos in ``observation_photo`` (FR-GROW-01; ADR-0084).

``observation_photo`` is shared with the pest logs and ``core.files`` allows ONE owner check per table. The pest module
registers that check and dispatches on the row; the growth part is handed over through the pest module's public hook
``register_observation_target_check("growth_observation", fn)`` (coordinator permission, WO-402 RESULT). This module
never calls ``files.register_file_owner_check("observation_photo", ...)`` itself: a direct registration would clash and
turn the pest photos into 403.

The caller must hold ``GROWTH_VIEW`` in the observation's account and, under ASSIGNED_FIELDS (FIELD_WORKER), be assigned
to its crop cycle (ADR-0168). A cancelled observation keeps its photos viewable (ADR-0019).
"""
from __future__ import annotations

import uuid
from collections.abc import Mapping
from typing import Any

from sqlalchemy.engine import Connection

from app.core.errors import NOT_FOUND, PERMISSION_DENIED, AppError
from app.core.permissions import authorize
from app.modules import pest
from app.modules.crop_cycle import ensure_cycle_access
from app.modules.growth import service

TARGET = "growth_observation"


def growth_photo_owner_check(conn: Connection, user_id: uuid.UUID, photo_row: Mapping[str, Any]) -> bool:
    try:
        scope = service.get_obs_scope(conn, photo_row["growth_observation_id"])
        if scope.farm_business_id is None:
            return False
        ctx = authorize(conn, user_id, "GROWTH_VIEW", scope.farm_business_id)
        ensure_cycle_access(conn, ctx, scope.crop_cycle_id)
    except AppError as exc:
        if exc.error_code in (PERMISSION_DENIED, NOT_FOUND):
            return False
        raise
    return True


def register_owner_check() -> None:
    """Idempotent: a second call (module reload, test restore) is a no-op when the growth check is registered."""
    try:
        pest.register_observation_target_check(TARGET, growth_photo_owner_check)
    except ValueError:
        pass
