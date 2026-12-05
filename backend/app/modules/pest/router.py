"""Pest-log endpoints (API spec Extended v1.10 section 2, DOM-11; WO-402).

* ``POST /pest-logs``                      PEST_DISEASE_CREATE (FR-PEST-01; JSON)
* ``PATCH /pest-logs/{id}``                PEST_DISEASE_CREATE (FR-PEST-01; reason, audit)
* ``POST /pest-logs/{id}/cancel``          PEST_DISEASE_CREATE (FR-PEST-01; reason, audit)
* ``POST /pest-logs/{id}/photos``          PEST_DISEASE_CREATE (FR-PEST-01; multipart file, description, channel)
* ``GET /pest-logs?crop_cycle_id=&pest_detail_id=``   PEST_DISEASE_VIEW
* ``GET /pest-logs/{id}``                  PEST_DISEASE_VIEW (with the photos and, once WO-403 is in, the AI advice)

The classification codes (FR-PEST-04) are managed with the Core ``/code-details`` endpoints (spec section 9): no route
here.
AI advice (``/pest-logs/{id}/ai-advice``, FR-PEST-02/03) is WO-403. Online only (ADR-0065: no ``sync``); not a
money/approval endpoint of 0.5.3 (no ``IdempotentRoute``), open to FARM_STARTUP_PREP accounts. The only Idempotency-Key
use is the photo upload (ADR-0177 #1 applied to the Extended photos). The file itself is served by
``GET /files/{file_id}`` (``core.files``) after ``owner_check``. A pest log holds no money field. This module has
no ``from __future__ import annotations``: FastAPI must see real annotations.
"""
import hashlib
import uuid
from typing import Any

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy.engine import Connection
from starlette.concurrency import run_in_threadpool

from app.core import files
from app.core.db import get_engine
from app.core.errors import IDEMPOTENCY_CONFLICT, PERMISSION_DENIED, VALIDATION_FAILED, AppError, FieldError
from app.core.idempotency import HEADER, IdempotencyStore, validate_key
from app.core.permissions import AuthzContext, authorize, require_permission
from app.modules.auth.deps import auth_db, get_clock
from app.modules.crop_cycle import ensure_cycle_access, get_cycle_scope
from app.modules.pest import gates, photo_service, rules, schemas, service
from app.modules.pest.owner_check import register_owner_check

router = APIRouter(tags=["pest"])
register_owner_check()  # also done on package import; idempotent

_db = Depends(auth_db)
# Farm-agnostic or farm-named: the cycle's account is resolved from the body or the query inside the handler.
_create = Depends(require_permission("PEST_DISEASE_CREATE"))
_list = Depends(require_permission("PEST_DISEASE_VIEW"))
_write_row = Depends(gates.log_gate("PEST_DISEASE_CREATE"))
_read_row = Depends(gates.log_gate("PEST_DISEASE_VIEW"))


def _deny() -> AppError:
    return AppError(PERMISSION_DENIED, "접근 권한이 없습니다")


# @trace FR-PEST-01
@router.post("/pest-logs", status_code=201)
def create_pest_log(
    body: schemas.PestCreate, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _create,
    conn: Connection = _db,
) -> Any:
    result, _ = service.create_pest_log(conn, ctx, body)
    conn.commit()
    return result


# @trace FR-PEST-01
@router.get("/pest-logs")
def list_pest_logs(
    crop_cycle_id: str | None = None, pest_detail_id: str | None = None, include_cancelled: bool = False,
    limit: int = Query(rules.DEFAULT_LIMIT, ge=1, le=rules.MAX_LIMIT), offset: int = Query(0, ge=0),
    farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _list, conn: Connection = _db,
) -> Any:
    cycle, detail = service.parse_list_query(crop_cycle_id=crop_cycle_id, pest_detail_id=pest_detail_id)
    farm = ctx.farm_business_id
    if cycle is not None:  # the cycle names the account
        try:
            cycle_farm = get_cycle_scope(conn, cycle).farm_business_id
        except AppError as exc:
            raise _deny() from exc
        if cycle_farm is None or (farm is not None and farm != cycle_farm):
            raise _deny()
        farm = cycle_farm
    if farm is None:
        raise AppError(
            VALIDATION_FAILED, "farm_business_id or crop_cycle_id is required",
            field_errors=[FieldError("farm_business_id", "required", "농가(영농경영계정) 또는 작형을 지정하세요")],
        )
    ctx_farm = authorize(conn, ctx.user_id, "PEST_DISEASE_VIEW", farm)
    if cycle is not None:
        ensure_cycle_access(conn, ctx_farm, cycle)
    return service.list_for_api(conn, ctx_farm, farm, cycle, detail, include_cancelled=include_cancelled, limit=limit,
                                offset=offset)


# @trace FR-PEST-01
@router.get("/pest-logs/{pest_log_id}")
def get_pest_log(
    pest_log_id: str, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _read_row,
    conn: Connection = _db,
) -> Any:
    return service.read_pest_log(conn, pest_log_id)


# @trace FR-PEST-01
@router.patch("/pest-logs/{pest_log_id}")
def patch_pest_log(
    pest_log_id: str, body: schemas.PestPatch, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _write_row, conn: Connection = _db,
) -> Any:
    result = service.update_pest_log(conn, ctx, pest_log_id, body)
    conn.commit()
    return result


# @trace FR-PEST-01
@router.post("/pest-logs/{pest_log_id}/cancel")
def cancel_pest_log(
    pest_log_id: str, body: schemas.CancelBody, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _write_row, conn: Connection = _db,
) -> Any:
    result = service.cancel_pest_log(conn, ctx, pest_log_id, body)
    conn.commit()
    return result


# @trace FR-PEST-01
@router.post("/pest-logs/{pest_log_id}/photos", status_code=201)
async def add_pest_photo(
    pest_log_id: str, request: Request, file: UploadFile | None = File(None), channel: str | None = Form(None),
    description: str | None = Form(None), farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _write_row,
    conn: Connection = _db,
) -> Any:
    data: bytes | None = None
    if file is not None:
        data = await file.read(files.MAX_UPLOAD_BYTES + 1)  # never buffer more than the limit plus one byte
    key = request.headers.get(HEADER)
    if key is None:  # no header: the plain behaviour (ADR-0177 #1)
        return await run_in_threadpool(_store, request, conn, ctx, pest_log_id, data, channel, description)
    return await run_in_threadpool(_store_once, request, conn, ctx, pest_log_id, data, channel, description, key)


def _content_hash(data: bytes | None, channel: str | None, description: str | None) -> str:
    """What makes two uploads 'the same request': the file bytes, the channel and the description (the multipart body
    itself differs on every send because its boundary is random)."""
    h = hashlib.sha256()
    for part in (b"" if data is None else data, (channel or "").encode(), (description or "").encode()):
        h.update(len(part).to_bytes(8, "big"))
        h.update(part)
    return h.hexdigest()


def _store(
    request: Request, conn: Connection, ctx: AuthzContext, log_id: str, data: bytes | None, channel: str | None,
    description: str | None,
) -> Any:
    result = photo_service.add_photo(
        conn, ctx, log_id, data=data, channel=channel, description=description, storage=files.get_storage(request)
    )
    conn.commit()
    return result


def _store_once(
    request: Request, conn: Connection, ctx: AuthzContext, log_id: str, data: bytes | None, channel: str | None,
    description: str | None, raw_key: str,
) -> Any:
    """Idempotent upload (ADR-0177 #1, ADR-0157; the same rule as the work-log photos): same user, key, method and path
    with the same content -> the first response again, no new row or file; the same key with other content, or while the
    first call still runs -> 409 IDEMPOTENCY_CONFLICT. A failed call leaves no record, so the client may fix the request
    and resend with the same key. A replay does not re-run the checks of the first call (ADR-0163)."""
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
        result = _store(request, conn, ctx, log_id, data, channel, description)
    except BaseException:
        conn.rollback()
        store.abandon(begun.record_id)
        raise
    store.complete(begun.record_id, 201, result)
    return result
