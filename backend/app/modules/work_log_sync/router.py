"""``POST /work-logs/sync`` (API spec Core v1.26 section 5; WO-204; FR-WORK-03, FR-WORK-04).

Permission ``WORK_LOG_CREATE`` (FARM_OWNER, FARM_MANAGER, FIELD_WORKER); the account is fixed per item by its crop
cycle (a ``?farm_business_id=`` for another account is 403). Work logs are not a money/approval endpoint, so no
``IdempotentRoute`` (the idempotency key is ``client_temp_id``, ADR-0018) and no prep-account state check. The response
is 200 with one result per item (``SYNCED``/``DUPLICATE``/``CONFLICT``/``ERROR``) and a summary. No
``from __future__ import annotations``: FastAPI must see real annotation objects.
"""
import uuid
from typing import Any

from fastapi import APIRouter, Body, Depends
from sqlalchemy.engine import Connection

from app.core.permissions import AuthzContext, require_permission
from app.core.sensitive import FIELD_WORKER_HIDDEN_FIELDS, filter_sensitive
from app.modules.auth.deps import auth_db
from app.modules.work_log import hide_conflict_money
from app.modules.work_log_sync import service

router = APIRouter(tags=["work_log_sync"])

HIDDEN_FOR_FIELD_WORKER = FIELD_WORKER_HIDDEN_FIELDS | frozenset({"expected_cost_amount"})
_db = Depends(auth_db)
_sync = Depends(require_permission("WORK_LOG_CREATE"))


# @trace FR-WORK-03, FR-WORK-04
@router.post("/work-logs/sync")
def sync_work_logs(
    body: Any = Body(default=None), farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _sync,
    conn: Connection = _db,
) -> Any:
    items = service.parse_envelope(body)
    results = service.sync_items(conn, ctx, items)
    count = {"SYNCED": 0, "DUPLICATE": 0, "CONFLICT": 0, "ERROR": 0}
    for r in results:
        count[r["status"]] += 1
    summary = {"total": len(results), "synced": count["SYNCED"], "duplicate": count["DUPLICATE"],
               "conflict": count["CONFLICT"], "error": count["ERROR"]}
    hidden = filter_sensitive(ctx.sensitive_roles, {"results": results, "summary": summary}, HIDDEN_FOR_FIELD_WORKER)
    return hide_conflict_money(ctx.sensitive_roles, hidden)  # ADR-0176 section 3 (QA-D-041)
