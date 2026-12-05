"""Disaster endpoints (API spec Extended v1.10 section 3, DOM-12; WO-404).

* ``POST /disaster-logs``                          DISASTER_CREATE (FR-DISASTER-01; multipart, 1..5 photos)
* ``PATCH /disaster-logs/{id}``                    DISASTER_CREATE (FR-DISASTER-01; reason, audit)
* ``POST /disaster-logs/{id}/cancel``              DISASTER_CREATE (FR-DISASTER-01; reason, audit)
* ``POST /disaster-logs/{id}/evidence-photos``     DISASTER_CREATE (FR-DISASTER-01; multipart file, channel)
* ``GET /disaster-logs``                           DISASTER_VIEW   (filters: ongoing, loss_missing, type, period)
* ``GET /disaster-logs/{id}``                      DISASTER_VIEW   (with the evidence photos)
* ``GET /crop-cycles/{id}/disaster-loss``          DISASTER_VIEW   (FR-DISASTER-02)

Online only (ADR-0065: no ``sync`` for disasters); not a money/approval endpoint of 0.5.3 (no ``IdempotentRoute``),
open to FARM_STARTUP_PREP accounts. The only Idempotency-Key use is the photo upload (ADR-0177 #1 applied to the
Extended photos). The file itself is served by ``GET /files/{file_id}`` (``core.files``) after ``owner_check``. The
estimate (``MONEY_FIELDS``) is removed from a FIELD_WORKER's responses and is a 403 when a FIELD_WORKER sends it
(ADR-0176 #2). This module has no ``from __future__ import annotations``: FastAPI must see real annotations.
"""
import hashlib
import uuid
from typing import Any

from fastapi import APIRouter, Body, Depends, File, Form, Query, Request, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy.engine import Connection
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile as FormUploadFile

from app.core import files
from app.core.db import get_engine
from app.core.errors import IDEMPOTENCY_CONFLICT, PERMISSION_DENIED, VALIDATION_FAILED, AppError, FieldError
from app.core.idempotency import HEADER, IdempotencyStore, validate_key
from app.core.permissions import AuthzContext, authorize, require_permission
from app.core.sensitive import filter_sensitive
from app.modules.auth.deps import auth_db, get_clock
from app.modules.crop_cycle import ensure_cycle_access, get_cycle_scope
from app.modules.disaster import evidence, gates, rules, service
from app.modules.disaster.owner_check import register_owner_check

router = APIRouter(tags=["disaster"])
register_owner_check()  # also done on package import; idempotent

_db = Depends(auth_db)
# Farm-agnostic or farm-named: the cycle's account is resolved from the form or the query inside the handler.
_create = Depends(require_permission("DISASTER_CREATE"))
_list = Depends(require_permission("DISASTER_VIEW"))
_write_row = Depends(gates.log_gate("DISASTER_CREATE"))
_read_row = Depends(gates.log_gate("DISASTER_VIEW"))
_read_cycle = Depends(gates.cycle_gate("DISASTER_VIEW"))

_PHOTO_KEYS = ("evidence_photos", "evidence_photos[]")


def _hide(ctx: AuthzContext, data: Any) -> Any:
    return filter_sensitive(ctx.sensitive_roles, data, rules.MONEY_FIELDS)


def _deny() -> AppError:
    return AppError(PERMISSION_DENIED, "접근 권한이 없습니다")


# @trace FR-DISASTER-01
@router.post("/disaster-logs", status_code=201)
async def create_disaster_log(
    request: Request, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _create, conn: Connection = _db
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
        result, ctx_farm = service.create_disaster_log(conn, ctx, fields, uploads, storage)
        conn.commit()
        return _hide(ctx_farm, result)

    return await run_in_threadpool(work)


# @trace FR-DISASTER-01
@router.get("/disaster-logs")
def list_disaster_logs(
    crop_cycle_id: str | None = None, ongoing: str | None = None, loss_missing: str | None = None,
    disaster_detail_id: str | None = None, date_from: str | None = None, date_to: str | None = None,
    limit: int = Query(rules.DEFAULT_LIMIT, ge=1, le=rules.MAX_LIMIT), offset: int = Query(0, ge=0),
    farm_business_id: uuid.UUID | None = None, include_cancelled: bool = False,
    ctx: AuthzContext = _list, conn: Connection = _db,
) -> Any:
    f = service.parse_list_query(
        crop_cycle_id=crop_cycle_id, ongoing=ongoing, loss_missing=loss_missing,
        disaster_detail_id=disaster_detail_id, date_from=date_from, date_to=date_to,
    )
    farm = ctx.farm_business_id
    if f.crop_cycle_id is not None:  # the cycle names the account
        try:
            cycle_farm = get_cycle_scope(conn, f.crop_cycle_id).farm_business_id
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
    ctx_farm = authorize(conn, ctx.user_id, "DISASTER_VIEW", farm)
    if f.crop_cycle_id is not None:
        ensure_cycle_access(conn, ctx_farm, f.crop_cycle_id)
    service.reject_money_from_field_worker(ctx_farm, f.loss_missing is not None)  # filtering by the money field
    return _hide(ctx_farm, service.list_for_api(conn, ctx_farm, farm, f, limit=limit, offset=offset,
                                              include_cancelled=include_cancelled))


# @trace FR-DISASTER-01
@router.get("/disaster-logs/{disaster_log_id}")
def get_disaster_log(
    disaster_log_id: str, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _read_row,
    conn: Connection = _db,
) -> Any:
    return _hide(ctx, service.get_disaster_log(conn, disaster_log_id))


# @trace FR-DISASTER-01, FR-DISASTER-04, FR-DISASTER-05
@router.patch("/disaster-logs/{disaster_log_id}")
def patch_disaster_log(
    disaster_log_id: str, body: dict[str, Any] = Body(...), farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _write_row, conn: Connection = _db,
) -> Any:
    result = service.update_disaster_log(conn, ctx, disaster_log_id, body)
    conn.commit()
    return _hide(ctx, result)


# @trace FR-DISASTER-01
@router.post("/disaster-logs/{disaster_log_id}/cancel")
def cancel_disaster_log(
disaster_log_id: str, body: dict[str, Any] = Body(default_factory=dict), farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _write_row, conn: Connection = _db,
) -> Any:
    result = service.cancel_disaster_log(conn, ctx, disaster_log_id, body)
    conn.commit()
    return _hide(ctx, result)


# @trace FR-DISASTER-01
@router.post("/disaster-logs/{disaster_log_id}/evidence-photos", status_code=201)
async def add_evidence_photo(
    disaster_log_id: str, request: Request, file: UploadFile | None = File(None), channel: str | None = Form(None),
    description: str | None = Form(None), farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _write_row,
    conn: Connection = _db,
) -> Any:
    data: bytes | None = None
    if file is not None:
        data = await file.read(files.MAX_UPLOAD_BYTES + 1)  # never buffer more than the limit plus one byte
    key = request.headers.get(HEADER)
    if key is None:  # no header: the plain behaviour (ADR-0177 #1)
        return await run_in_threadpool(_store, request, conn, ctx, disaster_log_id, data, channel, description)
    return await run_in_threadpool(_store_once, request, conn, ctx, disaster_log_id, data, channel, description, key)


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
    result = evidence.add_evidence_photo(
        conn, ctx, log_id, data=data, channel=channel, description=description, storage=files.get_storage(request)
    )
    conn.commit()
    return result


def _store_once(
    request: Request, conn: Connection, ctx: AuthzContext, log_id: str, data: bytes | None, channel: str | None,
    description: str | None, raw_key: str,
) -> Any:
    """Idempotent upload (ADR-0177 #1, ADR-0157; the same rule as the work-log photos): same user, key, method and
    path with the same content -> the first response again, no new row or file; the same key with other content, or
    while the first call still runs -> 409 IDEMPOTENCY_CONFLICT. A failed call leaves no record, so the client may fix
    the request and resend with the same key. A replay does not re-run the checks of the first call (ADR-0163)."""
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


# @trace FR-DISASTER-02
@router.get("/crop-cycles/{crop_cycle_id}/disaster-loss")
def get_disaster_loss(
    crop_cycle_id: str, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _read_cycle,
    conn: Connection = _db,
) -> Any:
    return _hide(ctx, service.disaster_loss_of_cycle(conn, crop_cycle_id))
