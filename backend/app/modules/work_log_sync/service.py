"""Offline work-log sync (FR-WORK-03, FR-WORK-04; ADR-0018/0065/0085/0148; API spec Core v1.26 section 5).

One request carries up to 100 items; every item is its own transaction (this service COMMITS per item), so a failing
item never blocks the others and the per-key advisory lock is released as soon as the item is done (two batches with
the same items in opposite order cannot deadlock).

Per item (idempotency key = user + crop cycle + work date + work type + ``client_temp_id``, ADR-0018):

* key unknown            -> create the log like ``POST /work-logs`` (same checks, plan completion, cycle start, audit)
                            -> ``SYNCED``
* key known, same values -> ``DUPLICATE`` (the first result, nothing written; works for cancelled logs and in closed
                            months because nothing is written)
* key known, other values-> ``CONFLICT`` (ADR-0148): nothing is overwritten; the log gets ``sync_status='SYNC_FAILED'``
                            and ``sync_conflict_data = {field: {local, server}}`` for the fields that differ, audited.
                            Resolution is WO-209 (``resolve-conflict``). In a closed period this write is refused
                            (``CLOSED_PERIOD``).
* anything else          -> ``ERROR`` with ``error = {status_code, error_code, message, field_errors}`` (400 validation,
                            403 outside the caller's scope, 409 closed period / state). No row is changed.

Race safety: ``pg_advisory_xact_lock`` on the key serialises equal keys; DDL 25 ``uq_work_log_sync_key`` is the
database backstop (an ``IntegrityError`` on it is turned into ``DUPLICATE``). The code also works on a schema without
that index (the lock alone then protects).

Sub-records (materials, labor, equipment; ADR-0175) are processed in the same transaction by ``subrecords``; one
failing sub-record rolls the whole item back (item error, no log is created).

Other modules are reached only through their public functions (PD-33).
Creation is ``work_log.create_log`` (public since WO-204b), so the rules of ``POST /work-logs`` live in one place.
"""
from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, cast

from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import audit, close_guard
from app.core.errors import (
    CONFLICT,
    INVALID_STATE_TRANSITION,
    PERMISSION_DENIED,
    VALIDATION_FAILED,
    AppError,
    FieldError,
)
from app.core.permissions import AuthzContext, authorize
from app.modules.crop_cycle import ensure_cycle_access, get_cycle_scope
from app.modules.work_log import create_log, get_work_log
from app.modules.work_log_sync import schemas, subrecords

PERMISSION = "WORK_LOG_CREATE"
COMPARED_FIELDS = (
    "work_plan_id", "is_exception_work", "category", "details", "actual_qty", "actual_unit", "extra_data",
)
_ZERO_UUID = uuid.UUID(int=0)
_DENIED = "접근 권한이 없습니다"
_KEY_SQL = """SELECT * FROM work_log WHERE user_id = :u AND crop_cycle_id = :c AND log_date = :d
                 AND COALESCE(work_code_id, :z) = :w AND client_temp_id = :t FOR UPDATE"""


# ---- envelope --------------------------------------------------------------------------------------------------------

def _bad(field: str, code: str, message: str) -> AppError:
    return AppError(VALIDATION_FAILED, message, field_errors=[FieldError(field, code, message)])


def parse_envelope(body: Any) -> list[Any]:
    """The item list of ``{"items": [...]}`` (alias ``work_log``): 400 unless exactly one of the two names is present
    with 1..100 JSON objects and no other top-level key."""
    if not isinstance(body, dict):
        raise _bad("items", "required", "본문은 {\"items\": [...]} 형식이어야 합니다")
    names = [n for n in ("items", "work_log") if n in body]
    extra = sorted(set(body) - {"items", "work_log"})
    if extra:
        raise _bad(extra[0], "unknown_field", "알 수 없는 필드입니다")
    if len(names) != 1:
        raise _bad("items", "required" if not names else "ambiguous", "items(또는 work_log) 중 하나만 보내야 합니다")
    name = names[0]
    value = body[name]
    if not isinstance(value, list) or not value:
        raise _bad(name, "invalid_value", "비어 있지 않은 배열이어야 합니다")
    if len(value) > schemas.MAX_ITEMS:
        raise _bad(name, "too_many", f"한 번에 {schemas.MAX_ITEMS}건까지 보낼 수 있습니다")
    if not all(isinstance(v, dict) for v in value):
        raise _bad(name, "invalid_value", "각 항목은 객체여야 합니다")
    return value


# ---- helpers ---------------------------------------------------------------------------------------------------------

def _deny() -> AppError:
    return AppError(PERMISSION_DENIED, _DENIED)


def _role(ctx: AuthzContext) -> str | None:
    for r in ("FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "ACCOUNT_MANAGER", "SALES_MANAGER", "CONSULTANT",
              "SYS_ADMIN"):
        if r in ctx.roles:
            return r
    return None


def _json(row: dict[str, Any]) -> dict[str, Any]:
    return {k: audit.to_jsonable(v) for k, v in row.items()}


def _error_dict(exc: AppError) -> dict[str, Any]:
    return {
        "status_code": exc.status_code, "error_code": exc.error_code, "message": exc.message,
        "field_errors": [fe.as_dict() for fe in exc.field_errors],
    }


def _temp_id(raw: dict[str, Any]) -> str | None:
    v = raw.get("client_temp_id")
    return v if isinstance(v, str) else None


@dataclass
class Parsed:
    item: schemas.SyncItem
    subs: list[subrecords.SubRow] = field(default_factory=list)


def _parse_item(raw: dict[str, Any]) -> Parsed:
    errors: list[FieldError] = []
    rest = {k: v for k, v in raw.items() if k not in subrecords.SPEC}
    subs = subrecords.parse_subs(raw, errors)
    try:
        item = schemas.SyncItem.model_validate(rest)
    except ValidationError as exc:
        for e in exc.errors():
            loc = [str(p) for p in e["loc"]]
            errors.append(FieldError(loc[0] if loc else "item", str(e["type"]), str(e["msg"])))
    else:
        if not errors:
            return Parsed(item, subs)
    raise AppError(VALIDATION_FAILED, "요청 항목의 값이 올바르지 않습니다.", field_errors=errors)


def _authorize_item(conn: Connection, ctx: AuthzContext, item: schemas.SyncItem) -> AuthzContext:
    """The cycle fixes the account; roles and ASSIGNED_FIELDS are judged for that account. An unknown cycle is the same
    403 as another account's cycle (no existence hint, QA-D-036)."""
    try:
        farm = get_cycle_scope(conn, item.crop_cycle_id).farm_business_id
    except AppError as exc:
        raise _deny() from exc
    if farm is None or (ctx.farm_business_id is not None and ctx.farm_business_id != farm):
        raise _deny()
    ctx_farm = authorize(conn, ctx.user_id, PERMISSION, farm)
    try:
        ensure_cycle_access(conn, ctx_farm, item.crop_cycle_id)
    except AppError as exc:
        raise _deny() from exc
    return ctx_farm


def _lock_key(conn: Connection, user: uuid.UUID, item: schemas.SyncItem) -> None:
    key = f"work_log_sync|{user}|{item.crop_cycle_id}|{item.log_date}|{item.work_code_id}|{item.client_temp_id}"
    conn.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"), {"k": key})


def _existing(conn: Connection, user: uuid.UUID, item: schemas.SyncItem) -> dict[str, Any] | None:
    r = conn.execute(
        text(_KEY_SQL),
        {"u": user, "c": item.crop_cycle_id, "d": item.log_date, "w": item.work_code_id, "t": item.client_temp_id,
         "z": _ZERO_UUID},
    ).mappings().first()
    return None if r is None else dict(r)


# ---- comparison (ADR-0148) -------------------------------------------------------------------------------------------

def _local_values(item: schemas.SyncItem, existing: dict[str, Any]) -> dict[str, Any]:
    unit = item.actual_unit
    if item.actual_qty is not None and unit is None:  # the first send took the plan's unit: compare with the stored one
        unit = existing["actual_unit"]
    return {
        "work_plan_id": None if item.work_plan_id is None else str(item.work_plan_id),
        "is_exception_work": item.is_exception_work, "category": item.category, "details": item.details,
        "actual_qty": item.actual_qty, "actual_unit": unit, "extra_data": item.extra_data,
    }


def _server_values(existing: dict[str, Any]) -> dict[str, Any]:
    out = {f: existing[f] for f in COMPARED_FIELDS}
    out["work_plan_id"] = None if existing["work_plan_id"] is None else str(existing["work_plan_id"])
    return out


def _same(a: Any, b: Any) -> bool:
    if isinstance(a, Decimal) or isinstance(b, Decimal):
        return a is not None and b is not None and Decimal(str(a)) == Decimal(str(b))
    return bool(a == b)


def conflict_data(item: schemas.SyncItem, existing: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """``{field: {local, server}}`` for the compared fields whose local value differs from the server's current one."""
    local, server = _local_values(item, existing), _server_values(existing)
    return {
        f: {"local": audit.to_jsonable(local[f]), "server": audit.to_jsonable(server[f])}
        for f in COMPARED_FIELDS if not _same(local[f], server[f])
    }


# ---- one item --------------------------------------------------------------------------------------------------------

def _present(conn: Connection, index: int, item: schemas.SyncItem, status: str, log_id: uuid.UUID,
             **extra: Any) -> dict[str, Any]:
    wl = get_work_log(conn, log_id)
    return {"index": index, "client_temp_id": item.client_temp_id, "status": status, "work_log_id": str(log_id),
            "sync_status": wl["sync_status"], "work_log": wl, **extra}


def _mark_conflict(conn: Connection, ctx: AuthzContext, ctx_farm: AuthzContext, item: schemas.SyncItem,
                   existing: dict[str, Any], data: dict[str, dict[str, Any]]) -> None:
    log_id = uuid.UUID(str(existing["work_log_id"]))
    farm = get_cycle_scope(conn, item.crop_cycle_id).farm_business_id
    if farm is None:
        raise _deny()
    # marking a conflict is a write on the log: closed months and closed seasons refuse it (ADR-0043)
    close_guard.assert_open(conn, farm, year_month=existing["log_date"], crop_cycle_id=item.crop_cycle_id)
    if existing["sync_status"] == "SYNC_FAILED" and existing["sync_conflict_data"] == data:
        return
    before = {"sync_status": existing["sync_status"], "sync_conflict_data": existing["sync_conflict_data"]}
    conn.execute(
        text(
            """UPDATE work_log SET sync_status = 'SYNC_FAILED', sync_conflict_data = CAST(:d AS jsonb)
                WHERE work_log_id = :id"""
        ),
        {"d": json.dumps(data, ensure_ascii=False), "id": log_id},
    )
    audit.record(
        conn, "work_log", log_id, "UPDATE", before, {"sync_status": "SYNC_FAILED", "sync_conflict_data": data},
        "오프라인 동기화 충돌: 로컬 값과 서버 값이 달라 관리자 검토로 이관", ctx.user_id, _role(ctx_farm),
    )


def _create(conn: Connection, ctx: AuthzContext, item: schemas.SyncItem) -> dict[str, Any] | None:
    """Create the log through the public ``work_log.create_log`` (all rules of ``POST /work-logs``); ``None`` when the
    unique key was taken meanwhile (the caller re-reads it). ``create_log`` reads only attributes of its body, and
    ``SyncItem`` carries the same ones (its schema class is not public, PD-33), hence the duck-typed call."""
    try:
        return create_log(conn, ctx, cast(Any, item))
    except AppError as exc:
        if exc.error_code == CONFLICT and any(fe.field == "client_temp_id" for fe in exc.field_errors):
            return None  # DDL 25 / pre-check hit: someone else holds the key
        raise


def _process(conn: Connection, ctx: AuthzContext, ctx_farm: AuthzContext, index: int, p: Parsed) -> dict[str, Any]:
    """The log and all its sub-records of one item in ONE transaction (the caller commits or rolls back the item)."""
    item = p.item
    _lock_key(conn, ctx.user_id, item)
    existing = _existing(conn, ctx.user_id, item)
    created = False
    if existing is None:
        made = _create(conn, ctx, item)
        if made is not None:
            created = True
            log_id = uuid.UUID(str(made["work_log_id"]))
        else:
            existing = _existing(conn, ctx.user_id, item)  # taken by someone else after our check (DDL 25 backstop)
            if existing is None:  # pragma: no cover - the index fired, so the row must be visible
                raise AppError(INVALID_STATE_TRANSITION, "동기화 키 충돌을 해결하지 못했습니다.")
    data: dict[str, dict[str, Any]] = {}
    if existing is not None:
        log_id = uuid.UUID(str(existing["work_log_id"]))
        data = conflict_data(item, existing)
    farm = get_cycle_scope(conn, item.crop_cycle_id).farm_business_id
    if farm is None:
        raise _deny()
    subs: dict[str, list[dict[str, Any]]] = {}
    new_sub = False
    for row in p.subs:
        res, diff = subrecords.process_sub(conn, ctx, farm, log_id, row)
        subs.setdefault(row[0], []).append(res)
        new_sub = new_sub or res["status"] == "SYNCED"
        data.update(diff)
    extra: dict[str, Any] = {"sub_records": subs} if subs else {}
    if data:
        if existing is None:  # pragma: no cover - a new log has no earlier server values to differ from
            raise AppError(INVALID_STATE_TRANSITION, "새 작업일지에서 충돌이 발생할 수 없습니다.")
        _mark_conflict(conn, ctx, ctx_farm, item, existing, data)
        return _present(conn, index, item, "CONFLICT", log_id, conflict_fields=sorted(data),
                        sync_conflict_data=data, **extra)
    return _present(conn, index, item, "SYNCED" if created or new_sub else "DUPLICATE", log_id, **extra)


# ---- batch -----------------------------------------------------------------------------------------------------------

def sync_items(conn: Connection, ctx: AuthzContext, raw_items: list[Any]) -> list[dict[str, Any]]:
    """Process the items in order; one result dict per item (see the module docstring). Commits after every item.

    If at least one item reached the scope check and none of them is within the caller's scope, the whole call is 403
    (nothing is written); otherwise out-of-scope items are item errors (403) and the rest is processed.
    """
    n = len(raw_items)
    results: list[dict[str, Any] | None] = [None] * n
    parsed: dict[int, Parsed] = {}
    scopes: dict[int, AuthzContext] = {}
    attempted = allowed = 0
    for i, raw in enumerate(raw_items):
        try:
            pi = _parse_item(raw)
        except AppError as exc:
            results[i] = {"index": i, "client_temp_id": _temp_id(raw), "status": "ERROR", "error": _error_dict(exc)}
            continue
        item = pi.item
        parsed[i] = pi
        attempted += 1
        try:
            scopes[i] = _authorize_item(conn, ctx, item)
            allowed += 1
        except AppError as exc:
            results[i] = {"index": i, "client_temp_id": item.client_temp_id, "status": "ERROR",
                          "error": _error_dict(exc)}
    conn.rollback()  # end the read transaction of the scope checks; nothing was written
    if attempted and not allowed:
        raise _deny()
    for i, pi in parsed.items():
        if i not in scopes:
            continue
        item = pi.item
        try:
            results[i] = _process(conn, ctx, scopes[i], i, pi)
            conn.commit()
        except AppError as exc:
            conn.rollback()
            results[i] = {"index": i, "client_temp_id": item.client_temp_id, "status": "ERROR",
                          "error": _error_dict(exc)}
        except BaseException:
            conn.rollback()
            raise
    return [r for r in results if r is not None]
