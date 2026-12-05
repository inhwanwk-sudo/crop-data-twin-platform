"""Growth endpoints (API spec Extended v1.10 section 1, DOM-10; WO-401).

* ``GET /growth-stages``                          GROWTH_VIEW   (FR-GROW-04; stage codes + required items, provisional)
* ``POST /growth-observations``                   GROWTH_CREATE (FR-GROW-01, 03, 04)
* ``PATCH /growth-observations/{id}``             GROWTH_CREATE (FR-GROW-01; reason, audit)
* ``POST /growth-observations/{id}/cancel``       GROWTH_CREATE (FR-GROW-01; reason, audit)
* ``POST /growth-observations/{id}/photos``       GROWTH_CREATE (FR-GROW-01; multipart file, channel, 5 / PC 3)
* ``GET /growth-observations``                    GROWTH_VIEW   (FR-GROW-02; ``crop_cycle_id``, ``from``, ``to``)
* ``GET /growth-observations/{id}``               GROWTH_VIEW   (FR-GROW-02; with the photos)
* ``GET /crop-cycles/{id}/growth-summary``        GROWTH_VIEW   (FR-GROW-02)

Online only (ADR-0065: no ``sync``); not a money/approval endpoint of 0.5.3 (no ``IdempotentRoute``). The only
Idempotency-Key use is the photo upload (ADR-0177 #1 applied to the Extended photos). The file itself is served by
``GET /files/{file_id}`` (``core.files``) after ``owner_check``. No money field exists here. This module has no
``from __future__ import annotations``: FastAPI must see real annotations.
"""
import hashlib
import uuid
from typing import Any

from fastapi import APIRouter, Body, Depends, File, Form, Query, Request, UploadFile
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
from app.modules.growth import gates, photo_service, rules, service
from app.modules.growth.owner_check import register_owner_check

router = APIRouter(tags=["growth"])
register_owner_check()  # also done on package import; idempotent

_db = Depends(auth_db)
_create = Depends(require_permission("GROWTH_CREATE"))
_list = Depends(require_permission("GROWTH_VIEW"))
_write_row = Depends(gates.obs_gate("GROWTH_CREATE"))
_read_row = Depends(gates.obs_gate("GROWTH_VIEW"))
_read_cycle = Depends(gates.cycle_gate("GROWTH_VIEW"))


def _deny() -> AppError:
    return AppError(PERMISSION_DENIED, "접근 권한이 없습니다")


# @trace FR-GROW-04
@router.get("/growth-stages")
def list_growth_stages(farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _list,
                       conn: Connection = _db) -> Any:
    return service.list_stages(conn)


# @trace FR-GROW-01, FR-GROW-03, FR-GROW-04
@router.post("/growth-observations", status_code=201)
def create_growth_observation(
    body: Any = Body(...), farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _create,
    conn: Connection = _db,
) -> Any:
    result, _ctx = service.create_growth_observation(conn, ctx, body)
    conn.commit()
    return result


# @trace FR-GROW-02
@router.get("/growth-observations")
def list_growth_observations(
    crop_cycle_id: str | None = None, from_: str | None = Query(None, alias="from"), to: str | None = None,
    limit: int = Query(rules.DEFAULT_LIMIT, ge=1, le=rules.MAX_LIMIT), offset: int = Query(0, ge=0),
    farm_business_id: uuid.UUID | None = None, include_cancelled: bool = False,
    ctx: AuthzContext = _list, conn: Connection = _db,
) -> Any:
    f = service.parse_list_query(crop_cycle_id=crop_cycle_id, date_from=from_, date_to=to)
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
    ctx_farm = authorize(conn, ctx.user_id, "GROWTH_VIEW", farm)
    if f.crop_cycle_id is not None:
        ensure_cycle_access(conn, ctx_farm, f.crop_cycle_id)
    return service.list_for_api(
        conn, ctx_farm, farm, f, limit=limit, offset=offset, include_cancelled=include_cancelled)


# @trace FR-GROW-02
@router.get("/growth-observations/{observation_id}")
def get_growth_observation(
    observation_id: str, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _read_row,
    conn: Connection = _db,
) -> Any:
    return service.get_growth_observation(conn, observation_id)


# @trace FR-GROW-01, FR-GROW-03, FR-GROW-04
@router.patch("/growth-observations/{observation_id}")
def patch_growth_observation(
    observation_id: str, body: Any = Body(...), farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _write_row, conn: Connection = _db,
) -> Any:
    result = service.update_growth_observation(conn, ctx, observation_id, body)
    conn.commit()
    return result


# @trace FR-GROW-01
@router.post("/growth-observations/{observation_id}/cancel")
def cancel_growth_observation(
    observation_id: str, body: Any = Body(default_factory=dict), farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _write_row, conn: Connection = _db,
) -> Any:
    result = service.cancel_growth_observation(conn, ctx, observation_id, body)
    conn.commit()
    return result


# @trace FR-GROW-01
@router.post("/growth-observations/{observation_id}/photos", status_code=201)
async def add_growth_photo(
    observation_id: str, request: Request, file: UploadFile | None = File(None), channel: str | None = Form(None),
    description: str | None = Form(None), farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _write_row,
    conn: Connection = _db,
) -> Any:
    data: bytes | None = None
    if file is not None:
        data = await file.read(files.MAX_UPLOAD_BYTES + 1)  # never buffer more than the limit plus one byte
    key = request.headers.get(HEADER)
    if key is None:  # no header: the plain behaviour (ADR-0177 #1)
        return await run_in_threadpool(_store, request, conn, ctx, observation_id, data, channel, description)
    return await run_in_threadpool(_store_once, request, conn, ctx, observation_id, data, channel, description, key)


def _content_hash(data: bytes | None, channel: str | None, description: str | None) -> str:
    """What makes two uploads 'the same request': the file bytes, the channel and the description (the multipart body
    itself differs on every send because its boundary is random)."""
    h = hashlib.sha256()
    for part in (b"" if data is None else data, (channel or "").encode(), (description or "").encode()):
        h.update(len(part).to_bytes(8, "big"))
        h.update(part)
    return h.hexdigest()


def _store(
    request: Request, conn: Connection, ctx: AuthzContext, obs_id: str, data: bytes | None, channel: str | None,
    description: str | None,
) -> Any:
    result = photo_service.add_photo(
        conn, ctx, obs_id, data=data, channel=channel, description=description, storage=files.get_storage(request)
    )
    conn.commit()
    return result


def _store_once(
    request: Request, conn: Connection, ctx: AuthzContext, obs_id: str, data: bytes | None, channel: str | None,
    description: str | None, raw_key: str,
) -> Any:
    """Idempotent upload (ADR-0177 #1, ADR-0157; the same rule as the work-log and disaster photos): same user, key,
    method and path with the same content -> the first response again, no new row or file; the same key with other
    content, or while the first call still runs -> 409 IDEMPOTENCY_CONFLICT. A failed call leaves no record, so the
    client may fix the request and resend with the same key. A replay does not re-run the checks (ADR-0163)."""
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
        result = _store(request, conn, ctx, obs_id, data, channel, description)
    except BaseException:
        conn.rollback()
        store.abandon(begun.record_id)
        raise
    store.complete(begun.record_id, 201, result)
    return result


# @trace FR-GROW-02
@router.get("/crop-cycles/{crop_cycle_id}/growth-summary")
def get_growth_summary(
    crop_cycle_id: str, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _read_cycle,
    conn: Connection = _db,
) -> Any:
    return service.growth_summary(conn, crop_cycle_id)
