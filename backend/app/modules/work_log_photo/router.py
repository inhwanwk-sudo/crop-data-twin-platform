"""Work-log photo endpoints (API spec Core v1.26 section 5; WO-210; FR-WORK-10).

* ``POST /work-logs/{id}/photos``                        WORK_LOG_CREATE (multipart: file, channel, description)
* ``GET /work-logs/{id}/photos``                         WORK_LOG_VIEW
* ``POST /work-logs/{id}/photos/{photo_id}/cancel``      WORK_LOG_CREATE (author / adder, before close, reason)

Not money or approval endpoints (no ``IdempotentRoute``); open to FARM_STARTUP_PREP accounts. The file itself is served
by ``GET /files/{file_id}`` (``core.files``) after ``owner_check``. This module has no ``from __future__ import
annotations``: FastAPI must see real annotation objects.
"""
import hashlib
import uuid
from typing import Any

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy.engine import Connection
from starlette.concurrency import run_in_threadpool

from app.core import files
from app.core.db import get_engine
from app.core.errors import IDEMPOTENCY_CONFLICT, NOT_FOUND, AppError
from app.core.idempotency import HEADER, IdempotencyStore, validate_key
from app.core.permissions import AuthzContext
from app.modules.auth.deps import auth_db, get_clock
from app.modules.work_log import get_work_log_scope
from app.modules.work_log_photo import gates, schemas, service
from app.modules.work_log_photo.owner_check import register_owner_check

router = APIRouter(tags=["work_log_photo"])
register_owner_check()  # also done on package import; idempotent

_db = Depends(auth_db)
_create = Depends(gates.photo_gate("WORK_LOG_CREATE"))
_view = Depends(gates.photo_gate("WORK_LOG_VIEW"))


def _uuid(value: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError:
        raise AppError(NOT_FOUND, "resource not found") from None


# @trace FR-WORK-10
@router.post("/work-logs/{work_log_id}/photos", status_code=201)
async def upload_photo(
    work_log_id: str, request: Request, file: UploadFile | None = File(None), channel: str | None = Form(None),
    description: str | None = Form(None), farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _create,
    conn: Connection = _db,
) -> Any:
    # FastAPI turns an empty form value into "not sent"; the cached form tells "sent but blank" (a 400 for description).
    sent = (await request.form()).get("description")
    raw_description = sent if isinstance(sent, str) else description
    data = b""
    if file is not None:
        data = await file.read(files.MAX_UPLOAD_BYTES + 1)  # never buffer more than the limit plus one byte
    key = request.headers.get(HEADER)
    if key is None:  # no header: the behaviour of WO-210 (ADR-0177 decision 1)
        return await run_in_threadpool(
            _store, request, conn, ctx, work_log_id, None if file is None else data, channel, raw_description
        )
    return await run_in_threadpool(
        _store_once, request, conn, ctx, work_log_id, None if file is None else data, channel, raw_description, key
    )


def _content_hash(data: bytes | None, channel: str | None, description: str | None) -> str:
    """What makes two uploads 'the same request': the file bytes, the channel and the description. (The multipart body
    itself differs on every send because its boundary is random, so the raw body cannot be compared.)"""
    h = hashlib.sha256()
    for part in (b"" if data is None else data, (channel or "").encode(), (description or "").encode()):
        h.update(len(part).to_bytes(8, "big"))
        h.update(part)
    return h.hexdigest()


def _store_once(
    request: Request, conn: Connection, ctx: AuthzContext, work_log_id: str, data: bytes | None, channel: str | None,
    description: str | None, raw_key: str,
) -> Any:
    """Idempotent upload (ADR-0177 #1, ADR-0157): the record of ``core.idempotency`` is reused as it is (scope = user +
    key + method + path). Same key and same content -> the first response again, no new row or file. Same key and other
    content, or the first call still running -> 409 IDEMPOTENCY_CONFLICT. A failed call leaves no record, so the client
    may fix the request and resend with the same key. (A replay does not re-run the checks: they ran for the first
    call, the same accepted risk as ADR-0163 section 2.)"""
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
        result = _store(request, conn, ctx, work_log_id, data, channel, description)
    except BaseException:
        conn.rollback()
        store.abandon(begun.record_id)
        raise
    store.complete(begun.record_id, 201, result)
    return result


def _store(
    request: Request, conn: Connection, ctx: AuthzContext, work_log_id: str, data: bytes | None, channel: str | None,
    description: str | None,
) -> Any:
    scope = get_work_log_scope(conn, _uuid(work_log_id))
    service.check_may_add(conn, ctx, scope)
    chan = service.parse_channel(channel)
    desc = service.parse_description(description)
    if data is None:
        raise service.bad_field("file", "required", "파일(file)은 필수입니다")
    if not data:
        raise service.bad_field("file", "required", "빈 파일은 등록할 수 없습니다")
    result = service.add_photo(
        conn, ctx, scope, data=data, channel=chan, description=desc, storage=files.get_storage(request)
    )
    conn.commit()
    return result


# @trace FR-WORK-10
@router.get("/work-logs/{work_log_id}/photos")
def list_photos(
    work_log_id: str, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _view, conn: Connection = _db
) -> Any:
    return {"items": service.list_photos(conn, _uuid(work_log_id))}


# @trace FR-WORK-10
@router.post("/work-logs/{work_log_id}/photos/{photo_id}/cancel")
def cancel_photo(
    work_log_id: str, photo_id: str, body: schemas.PhotoCancel, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _create, conn: Connection = _db,
) -> Any:
    scope = get_work_log_scope(conn, _uuid(work_log_id))
    result = service.cancel_photo(conn, ctx, scope, _uuid(photo_id), body)
    conn.commit()
    return result
