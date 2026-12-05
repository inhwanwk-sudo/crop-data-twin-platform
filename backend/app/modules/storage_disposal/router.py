"""Stock disposal endpoints (API spec Extended v1.10 section 5 and 0.5, DOM-15; WO-408).

* ``POST /storage-lots/{id}/disposals``              STORAGE_CREATE (FR-STORE-04; multipart, 1..5 photos, PENDING)
* ``POST /inventory-txns/{id}/evidence-photos``      STORAGE_CREATE (FR-STORE-04; multipart file, channel; PENDING only)
* ``POST /inventory-txns/{id}/approve``              STORAGE_APPROVE, money/approval endpoint of 0.5.3:
  ``IdempotentRoute`` (Idempotency-Key required), prep accounts blocked (FR-AUTH-06), closing lock on ``txn_date``
  (ADR-0178 section 1), requester != approver (ADR-0056, BMD-0017)
* ``POST /inventory-txns/{id}/reject``               STORAGE_APPROVE, same guards, ``reason`` required

The list of pending disposals is a source of ``GET /approvals/pending`` (type ``STORAGE_APPROVE``), see
``pending_disposals_for_caller``. Online only (ADR-0065: no ``sync`` for stock events). The photo upload takes an
optional ``Idempotency-Key`` (ADR-0177 #1 applied to the Extended photo API); creation is not a 0.5.3 endpoint. The rows
hold no money field. The router commits once. No ``from __future__ import annotations``: FastAPI needs real annotations.
"""
import hashlib
import uuid
from typing import Any

from fastapi import APIRouter, Body, Depends, File, Form, Request, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy.engine import Connection
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile as FormUploadFile

from app.core import files
from app.core.db import get_engine
from app.core.errors import IDEMPOTENCY_CONFLICT, AppError
from app.core.idempotency import HEADER, IdempotencyStore, IdempotentRoute, validate_key
from app.core.permissions import AuthzContext
from app.modules.auth.deps import auth_db, get_clock
from app.modules.storage_disposal import gates, rules, service

_db = Depends(auth_db)
_create_lot = Depends(gates.lot_gate("STORAGE_CREATE"))
_create_txn = Depends(gates.txn_gate("STORAGE_CREATE"))
_decide = Depends(gates.txn_gate("STORAGE_APPROVE", approval=True))

_PHOTO_KEYS = ("evidence_photos", "evidence_photos[]")

money = APIRouter(tags=["storage"], route_class=IdempotentRoute)
plain = APIRouter(tags=["storage"])


# @trace FR-STORE-04
@plain.post("/storage-lots/{storage_lot_id}/disposals", status_code=201)
async def request_disposal(
    storage_lot_id: str, request: Request, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _create_lot,
    conn: Connection = _db,
) -> Any:
    form = await request.form()
    fields: dict[str, Any] = {}
    uploads: list[bytes] = []
    for key, value in form.multi_items():
        is_file = isinstance(value, FormUploadFile)
        if key in _PHOTO_KEYS:
            if not is_file:
                raise rules.bad("evidence_photos", "not_a_file", "증빙사진은 파일로 보내야 합니다")
            uploads.append(await value.read(files.MAX_UPLOAD_BYTES + 1))  # type: ignore[union-attr]
        elif is_file:
            raise rules.bad(key, "unexpected_file", f"{key} 은(는) 파일이 아니라 값이어야 합니다")
        else:
            fields[key] = value
    storage = files.get_storage(request)

    def work() -> Any:
        result = service.create_disposal(conn, ctx, storage_lot_id, fields, uploads, storage)
        conn.commit()
        return result

    return await run_in_threadpool(work)


# @trace FR-STORE-04
@plain.post("/inventory-txns/{inventory_txn_id}/evidence-photos", status_code=201)
async def add_evidence_photo(
    inventory_txn_id: str, request: Request, file: UploadFile | None = File(None), channel: str | None = Form(None),
    description: str | None = Form(None), farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _create_txn,
    conn: Connection = _db,
) -> Any:
    data: bytes | None = None
    if file is not None:
        data = await file.read(files.MAX_UPLOAD_BYTES + 1)  # never buffer more than the limit plus one byte
    key = request.headers.get(HEADER)
    if key is None:  # no header: the plain behaviour (ADR-0177 #1)
        return await run_in_threadpool(_store, request, conn, ctx, inventory_txn_id, data, channel, description)
    return await run_in_threadpool(_store_once, request, conn, ctx, inventory_txn_id, data, channel, description, key)


def _content_hash(data: bytes | None, channel: str | None, description: str | None) -> str:
    """What makes two uploads 'the same request': the file bytes, the channel and the description (the multipart body
    itself differs on every send because its boundary is random)."""
    h = hashlib.sha256()
    for part in (b"" if data is None else data, (channel or "").encode(), (description or "").encode()):
        h.update(len(part).to_bytes(8, "big"))
        h.update(part)
    return h.hexdigest()


def _store(
    request: Request, conn: Connection, ctx: AuthzContext, txn_id: str, data: bytes | None, channel: str | None,
    description: str | None,
) -> Any:
    result = service.add_evidence_photo(
        conn, ctx, txn_id, data=data, channel=channel, description=description, storage=files.get_storage(request)
    )
    conn.commit()
    return result


def _store_once(
    request: Request, conn: Connection, ctx: AuthzContext, txn_id: str, data: bytes | None, channel: str | None,
    description: str | None, raw_key: str,
) -> Any:
    """Idempotent upload (ADR-0177 #1, ADR-0157; the same rule as the work-log and disaster photos): same user, key,
    method and path with the same content -> the first response again, no new row or file; the same key with other
    content, or while the first call still runs -> 409 IDEMPOTENCY_CONFLICT. A failed call leaves no record, so the
    client may fix the request and resend with the same key. A replay does not re-run the checks of the first call
    (ADR-0163)."""
    key = validate_key(raw_key)
    store = IdempotencyStore(get_engine(request))
    begun = store.begin(
        ctx.user_id, key, request.method, request.url.path, _content_hash(data, channel, description),
        get_clock(request).now(),
    )
    if begun.kind == "conflict":
        raise AppError(
            IDEMPOTENCY_CONFLICT, "same Idempotency-Key was used with a different file or is still being processed"
        )
    if begun.kind == "replay":
        return JSONResponse(status_code=int(begun.status or 201), content=begun.body)
    assert begun.record_id is not None
    try:
        result = _store(request, conn, ctx, txn_id, data, channel, description)
    except BaseException:
        conn.rollback()
        store.abandon(begun.record_id)
        raise
    store.complete(begun.record_id, 201, result)
    return result


# @trace FR-STORE-04
@money.post("/inventory-txns/{inventory_txn_id}/approve")
def approve_disposal(
    inventory_txn_id: str, body: Any = Body(default=None), farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _decide, conn: Connection = _db,
) -> Any:
    comment, expected = service.parse_approve_body(body)
    result = service.apply_disposal_decision(conn, ctx, inventory_txn_id, True, comment, expected)
    conn.commit()
    return result


# @trace FR-STORE-04
@money.post("/inventory-txns/{inventory_txn_id}/reject")
def reject_disposal(
    inventory_txn_id: str, body: Any = Body(default=None), farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _decide, conn: Connection = _db,
) -> Any:
    reason = service.parse_reject_body(body)
    result = service.apply_disposal_decision(conn, ctx, inventory_txn_id, False, reason)
    conn.commit()
    return result


router = APIRouter()
router.include_router(money)
router.include_router(plain)
