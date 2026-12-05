"""Owner check of ``GET /files/{file_id}`` for work-log photos (FR-WORK-10; ADR-0084, ADR-0157 section 2).

``files.get_file`` finds the photo row by its primary key, answers 404 for a cancelled photo before anything
else and then calls this function: the caller must hold ``WORK_LOG_VIEW`` in the log's account and, under
ASSIGNED_FIELDS (FIELD_WORKER), be assigned to the log's crop cycle (``work_log.ensure_log_access``, ADR-0168).
Anything else is False, which the delivery route turns into 403. Registered when this package is imported
(application start).
"""
from __future__ import annotations

import uuid
from collections.abc import Mapping
from typing import Any

from sqlalchemy.engine import Connection

from app.core import files
from app.core.errors import PERMISSION_DENIED, AppError
from app.core.permissions import authorize
from app.modules.work_log import ensure_log_access, get_work_log_scope

TABLE = "work_log_photo"


def work_log_photo_owner_check(conn: Connection, user_id: uuid.UUID, photo_row: Mapping[str, Any]) -> bool:
    log_id = photo_row.get("work_log_id")
    if log_id is None:  # an orphan row has no owner to ask: not served
        return False
    try:
        scope = get_work_log_scope(conn, log_id)
        if scope.farm_business_id is None:
            return False
        ctx = authorize(conn, user_id, "WORK_LOG_VIEW", scope.farm_business_id)
        ensure_log_access(conn, ctx, scope.work_log_id)
    except AppError as exc:
        if exc.error_code in (PERMISSION_DENIED, "NOT_FOUND"):
            return False
        raise
    return True


def register_owner_check() -> None:
    """Idempotent: a second call (module reload, test restore) is a no-op when the check is already registered."""
    try:
        files.register_file_owner_check(TABLE, work_log_photo_owner_check)
    except ValueError:
        pass
