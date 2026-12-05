"""Harvest logic (FR-HARV-01~05; ADR-0003/0019/0043/0054/0057/0060/0168; API spec Core v1.26 section 11, FR-SALE-06).

The service never commits: the router commits once so the row and its ``audit_log`` row go together. The crop cycle is
reached only through the public functions of ``app.modules.crop_cycle`` (PD-33).

Assumptions (RESULT-WO-303 section 5, auto-approved conservative defaults):
* A-1 A harvest is taken, corrected and cancelled only while the cycle is PLANNED, IN_PROGRESS or HARVESTED; SETTLED,
  CLOSED, CANCELLED and FAILED are 409 ``INVALID_STATE_TRANSITION``. Registering a harvest never changes the cycle
  status (the spec names no trigger for HARVESTED; the cycle moves through ``POST /crop-cycles/{id}/status``).
* A-2 The stage chain of ``rules.stage_issues`` (raw >= dried >= processed >= marketable + non-marketable, skipped
  stages skipped); a correction is judged on the stored values merged with the sent ones.
* A-3 Quantity or format problems are 400 ``VALIDATION_FAILED`` with ``field_errors`` (the case texts and the work order
  say 400; the API table says 422 for ``raw_harvest_qty<=0``: reported as a text mismatch).
* A-4 The floor of a correction / cancellation: the live sellable total (Σ ``marketable_qty``) may not be below the
  quantity already committed (``rules.committed_quantity``: non-cancelled ``sales_log.sold_qty`` not taken from a lot,
  plus the non-cancelled ``storage_lot`` stock = ``initial_qty`` + INBOUND ``inventory_txn``). Violation: 409
  ``CONFLICT`` with ``field_errors[marketable_qty]``. It is checked only when the sellable quantity changes (or the row
  is cancelled), so an unrelated correction is never blocked by an older shortfall.
* A-5 PATCH needs no ``updated_at`` optimistic lock (API spec 0.5.3 lists money/approval endpoints only); the
  harvest row and its cycle are locked ``FOR UPDATE`` for the check. A PATCH that changes nothing is 400 (as the
  work-log correction).
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import audit, cancel, close_guard
from app.core.errors import (
    CONFLICT,
    INVALID_QUERY,
    INVALID_STATE_TRANSITION,
    NOT_FOUND,
    PERMISSION_DENIED,
    VALIDATION_FAILED,
    AppError,
    FieldError,
)
from app.core.permissions import AuthzContext, authorize
from app.core.sensitive import must_hide_sensitive
from app.modules.crop_cycle import ensure_cycle_access, get_cycle_scope
from app.modules.harvest import rules, schemas

_DENIED = "접근 권한이 없습니다"
HarvestTotals = rules.Summary  # public name of the period / totals of a cycle

_COLS = ("harvest_date", "raw_harvest_qty", "moisture_percent", "dried_qty", "processed_qty", "marketable_qty",
         "non_marketable_qty", "weighing_slip_photo_url")
_REQUIRED = ("harvest_date", "raw_harvest_qty", "moisture_percent")  # an explicit null is a 400
_ASSIGNED = """EXISTS (SELECT 1 FROM field_assignment fa WHERE fa.crop_cycle_id = h.crop_cycle_id
                       AND fa.user_id = :uid AND fa.revoked_at IS NULL)"""


@dataclass(frozen=True)
class HarvestScope:
    """Where a harvest row lives; what the gate needs to authorize a call about it."""

    harvest_log_id: uuid.UUID
    crop_cycle_id: str
    farm_business_id: uuid.UUID | None
    harvest_date: date
    is_cancelled: bool


def _deny() -> AppError:
    return AppError(PERMISSION_DENIED, _DENIED)


def _bad(field: str, code: str, message: str) -> AppError:
    return AppError(VALIDATION_FAILED, message, field_errors=[FieldError(field, code, message)])


def _json(row: Any) -> dict[str, Any]:
    return {k: audit.to_jsonable(v) for k, v in dict(row).items()}


def actor_role(ctx: AuthzContext) -> str | None:
    for r in ("FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER"):  # the roles that hold HARVEST_CREATE
        if r in ctx.roles:
            return r
    return next(iter(sorted(ctx.roles)), None)


def _uuid(value: uuid.UUID | str) -> uuid.UUID:
    try:
        return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))
    except ValueError:
        raise AppError(NOT_FOUND, "resource not found") from None


# ---- reads (public) -------------------------------------------------------------------------------------------------

def _fetch(conn: Connection, harvest_log_id: uuid.UUID | str, *, lock: bool = False) -> dict[str, Any]:
    row = conn.execute(
        text("SELECT * FROM harvest_log WHERE harvest_log_id = :h" + (" FOR UPDATE" if lock else "")),
        {"h": _uuid(harvest_log_id)},
    ).mappings().first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    return dict(row)


def get_harvest(conn: Connection, harvest_log_id: uuid.UUID | str) -> dict[str, Any]:
    """Public: the harvest row as an API-shaped dict (JSON-safe values). 404 when unknown or not an id. A cancelled
    row is returned too (``cancelled_at`` set)."""
    return _json(_fetch(conn, harvest_log_id))


def get_harvest_scope(conn: Connection, harvest_log_id: uuid.UUID | str) -> HarvestScope:
    hid = _uuid(harvest_log_id)
    r = conn.execute(
        text(
            """SELECT h.harvest_log_id, h.crop_cycle_id, h.harvest_date, h.cancelled_at,
                      COALESCE(cc.farm_business_id, f.farm_business_id) AS farm_id
                 FROM harvest_log h JOIN crop_cycle cc ON cc.crop_cycle_id = h.crop_cycle_id
                 JOIN field f ON f.field_id = cc.field_id WHERE h.harvest_log_id = :h"""
        ),
        {"h": hid},
    ).first()
    if r is None:
        raise AppError(NOT_FOUND, "resource not found")
    return HarvestScope(hid, r.crop_cycle_id, None if r.farm_id is None else uuid.UUID(str(r.farm_id)),
                        r.harvest_date, r.cancelled_at is not None)


def ensure_harvest_access(conn: Connection, ctx: AuthzContext, harvest_log_id: uuid.UUID | str) -> HarvestScope:
    """403 unless the caller may see the harvest's cycle (account + ASSIGNED_FIELDS, ADR-0168). Unknown id: same 403."""
    try:
        scope = get_harvest_scope(conn, harvest_log_id)
        ensure_cycle_access(conn, ctx, scope.crop_cycle_id)
    except AppError as exc:
        raise _deny() from exc
    return scope


def _facts(rows: list[dict[str, Any]]) -> list[rules.HarvestFact]:
    return [
        rules.HarvestFact(r["harvest_date"], r["raw_harvest_qty"], r["dried_qty"], r["processed_qty"],
                          r["marketable_qty"], r["non_marketable_qty"], r["cancelled_at"] is not None)
        for r in rows
    ]


def _cycle_rows(conn: Connection, crop_cycle_id: str) -> list[dict[str, Any]]:
    return [dict(r) for r in conn.execute(
        text("""SELECT * FROM harvest_log WHERE crop_cycle_id = :c
                ORDER BY harvest_date, created_at, harvest_log_id"""), {"c": crop_cycle_id}).mappings()]


def list_harvests_of_cycle(
    conn: Connection, crop_cycle_id: str, *, include_cancelled: bool = False
) -> list[dict[str, Any]]:
    """Public: the harvests of a cycle, oldest harvest date first; cancelled rows only on request."""
    return [_json(r) for r in _cycle_rows(conn, crop_cycle_id) if include_cancelled or r["cancelled_at"] is None]


def total_harvest_qty(conn: Connection, crop_cycle_id: str) -> HarvestTotals:
    """Public: period MIN..MAX(harvest_date) and the stage totals of the live harvests of a cycle (no cancelled)."""
    return rules.summarize(_facts(_cycle_rows(conn, crop_cycle_id)))


def marketable_qty_total(conn: Connection, crop_cycle_id: str) -> Decimal:
    """Public: Σ ``marketable_qty`` of the live harvests (the stock the Core sales rule FR-SALE-06 deducts from)."""
    return total_harvest_qty(conn, crop_cycle_id).marketable_total


# ---- list for the API (FR-HARV-02) ---------------------------------------------------------------------------------

def list_for_api(
    conn: Connection, ctx: AuthzContext, farm: uuid.UUID, crop_cycle_id: str | None, include_cancelled: bool = False
) -> dict[str, Any]:
    """Live harvests of a cycle (or of the account, within the caller's scope) with period and totals of the rows. With
    ``include_cancelled`` (QA-D-092 / ADR-0182 decision 3) the items also hold the cancelled rows; the period and totals
    still count live rows only (a cancelled row drops out of every aggregate, ADR-0057).
    FIELD_WORKER (ASSIGNED_FIELDS): only cycles with a current assignment."""
    restricted = farm in ctx.restricted_farm_ids
    rows = [dict(r) for r in conn.execute(
        text(
            f"""SELECT h.* FROM harvest_log h JOIN crop_cycle cc ON cc.crop_cycle_id = h.crop_cycle_id
                  JOIN field f ON f.field_id = cc.field_id
                 WHERE COALESCE(cc.farm_business_id, f.farm_business_id) = :farm AND (:inc OR h.cancelled_at IS NULL)
                   AND (CAST(:cycle AS text) IS NULL OR h.crop_cycle_id = :cycle)
                   AND (NOT :restricted OR {_ASSIGNED})
                 ORDER BY h.harvest_date, h.created_at, h.harvest_log_id"""
        ),
        {"farm": farm, "cycle": crop_cycle_id, "restricted": restricted, "uid": ctx.user_id, "inc": include_cancelled},
    ).mappings()]
    s = rules.summarize(_facts(rows))
    return {
        "items": [_json(r) for r in rows],
        "harvest_period": None if s.period_start is None else {
            "start": s.period_start.isoformat(), "end": (s.period_end or s.period_start).isoformat()},
        "totals": {"count": s.count, "raw_harvest_qty": float(s.raw_total), "dried_qty": float(s.dried_total),
                   "processed_qty": float(s.processed_total), "marketable_qty": float(s.marketable_total),
                   "non_marketable_qty": float(s.non_marketable_total)},
    }


def parse_list_query(*, crop_cycle_id: str | None) -> str | None:
    """API spec: a wrong parameter is 400 ``INVALID_QUERY``."""
    if crop_cycle_id is not None and not schemas.CYCLE_ID_RE.match(crop_cycle_id):
        msg = "crop_cycle_id has an invalid format"
        raise AppError(INVALID_QUERY, msg, field_errors=[FieldError("crop_cycle_id", "invalid_value", msg)])
    return crop_cycle_id


# ---- shared checks -------------------------------------------------------------------------------------------------

def _stage_error(issues: list[rules.StageIssue]) -> AppError:
    return AppError(VALIDATION_FAILED, "단계별 수량이 맞지 않습니다",
                    field_errors=[FieldError(i.field, i.code, i.message) for i in issues])


def _check_stages(raw: Decimal, values: dict[str, Any]) -> None:
    issues = rules.stage_issues(raw=raw, dried=values["dried_qty"], processed=values["processed_qty"],
                                marketable=values["marketable_qty"], non_marketable=values["non_marketable_qty"])
    if issues:
        raise _stage_error(issues)


def _lock_cycle_and_check_status(conn: Connection, crop_cycle_id: str) -> str:
    conn.execute(text("SELECT 1 FROM crop_cycle WHERE crop_cycle_id = :c FOR UPDATE"), {"c": crop_cycle_id})
    return get_cycle_scope(conn, crop_cycle_id).status


def _assert_cycle_takes_harvest(status: str) -> None:
    if status not in rules.OPEN_CYCLE_STATUSES:
        raise AppError(INVALID_STATE_TRANSITION, f"작형 상태({status})에서는 수확 기록을 등록·정정·취소할 수 없습니다.")


def committed_quantity(conn: Connection, crop_cycle_id: str) -> Decimal:
    """The quantity already taken out of the sellable stock of a cycle (rule: ``rules.committed_quantity``)."""
    p = {"c": crop_cycle_id}
    sales = conn.execute(
        text("""SELECT COALESCE(SUM(sold_qty), 0) FROM sales_log
                 WHERE crop_cycle_id = :c AND approval_status <> 'CANCELLED'"""), p).scalar_one()
    from_lots = conn.execute(
        text("""SELECT COALESCE(SUM(a.allocated_qty), 0) FROM sales_lot_allocation a
                  JOIN sales_log s ON s.sales_log_id = a.sales_log_id
                 WHERE s.crop_cycle_id = :c AND s.approval_status <> 'CANCELLED'"""), p).scalar_one()
    # What was stored = the INBOUND events of the live lots (the lot registration writes one with ``initial_qty``). A
    # lot row without any INBOUND event (a legacy row) counts its ``initial_qty``; never both (WO-409: the earlier sum
    # ``initial_qty + INBOUND`` counted every registered lot twice).
    stored = conn.execute(
        text("""SELECT COALESCE(SUM(GREATEST(l.initial_qty, COALESCE(i.inbound_qty, 0))), 0)
                  FROM storage_lot l
                  LEFT JOIN (SELECT storage_lot_id, SUM(txn_qty) AS inbound_qty FROM inventory_txn
                              WHERE txn_type = 'INBOUND' GROUP BY storage_lot_id) i
                         ON i.storage_lot_id = l.storage_lot_id
                 WHERE l.crop_cycle_id = :c AND l.cancelled_at IS NULL"""), p).scalar_one()
    return rules.committed_quantity(sales_total=Decimal(sales), sold_from_lots=Decimal(from_lots),
                                    lots_total=Decimal(stored))


def _assert_floor(conn: Connection, crop_cycle_id: str, marketable_total_after: Decimal) -> None:
    committed = committed_quantity(conn, crop_cycle_id)
    if rules.below_committed(marketable_total_after, committed):
        raise AppError(
            CONFLICT,
            f"판매가능수량 합계({marketable_total_after})가 이미 판매·저장된 수량({committed})보다 작아집니다.",
            field_errors=[FieldError("marketable_qty", "below_committed_quantity",
                                     "이미 판매·저장된 수량보다 작게 정정하거나 취소할 수 없습니다")],
        )


def _live_marketable_total(conn: Connection, crop_cycle_id: str, *, excluding: uuid.UUID | None = None) -> Decimal:
    return Decimal(conn.execute(
        text("""SELECT COALESCE(SUM(marketable_qty), 0) FROM harvest_log
                 WHERE crop_cycle_id = :c AND cancelled_at IS NULL
                   AND (CAST(:x AS uuid) IS NULL OR harvest_log_id <> :x)"""),
        {"c": crop_cycle_id, "x": excluding}).scalar_one())


# ---- create (FR-HARV-01, FR-HARV-03, FR-HARV-04) -------------------------------------------------------------------

def create_harvest(conn: Connection, ctx: AuthzContext, body: schemas.HarvestCreate) -> dict[str, Any]:
    """The cycle decides the account. ``ctx`` came from a farm-agnostic or farm-named permission check; it is judged
    again for the cycle's account (a named account must be the cycle's, an unknown cycle is the same 403)."""
    cycle_id = body.crop_cycle_id
    try:
        farm = get_cycle_scope(conn, cycle_id).farm_business_id
    except AppError as exc:
        raise _deny() from exc
    if farm is None or (ctx.farm_business_id is not None and ctx.farm_business_id != farm):
        raise _deny()
    ctx_farm = authorize(conn, ctx.user_id, "HARVEST_CREATE", farm)
    ensure_cycle_access(conn, ctx_farm, cycle_id)
    status = _lock_cycle_and_check_status(conn, cycle_id)
    close_guard.assert_open(conn, farm, year_month=body.harvest_date, crop_cycle_id=cycle_id)
    _assert_cycle_takes_harvest(status)
    _check_stages(body.raw_harvest_qty, {k: getattr(body, k) for k in rules.STAGE_FIELDS})
    hid = conn.execute(
        text(
            """INSERT INTO harvest_log (crop_cycle_id, user_id, harvest_date, raw_harvest_qty, dried_qty, processed_qty,
                                        marketable_qty, non_marketable_qty, moisture_percent, weighing_slip_photo_url,
                                        sync_status, created_by, updated_by)
               VALUES (:c, :u, :d, :raw, :dr, :pr, :mk, :nm, :mo, :slip, 'SYNCED', :u, :u)
               RETURNING harvest_log_id"""
        ),
        {"c": cycle_id, "u": ctx.user_id, "d": body.harvest_date, "raw": body.raw_harvest_qty,
         "dr": body.dried_qty, "pr": body.processed_qty, "mk": body.marketable_qty, "nm": body.non_marketable_qty,
         "mo": body.moisture_percent, "slip": body.weighing_slip_photo_url},
    ).scalar_one()
    row = get_harvest(conn, hid)
    audit.record(conn, "harvest_log", uuid.UUID(str(hid)), "CREATE", None, row, None, ctx.user_id, actor_role(ctx_farm))
    return row


def _assert_may_write_record(ctx: AuthzContext, created_by: Any) -> None:
    """QA-D-093 / ADR-0182 decision 2 (ADR-0057, API spec Core section 0): a caller who is only FIELD_WORKER corrects or
    cancels only the harvests they wrote; another person's record is 403. FARM_OWNER / FARM_MANAGER are not limited."""
    if must_hide_sensitive(ctx.roles) and (created_by is None or str(created_by) != str(ctx.user_id)):
        raise _deny()


# ---- correction (FR-HARV-05, FR-HARV-04) ---------------------------------------------------------------------------

def update_harvest(
    conn: Connection, ctx: AuthzContext, harvest_log_id: uuid.UUID | str, patch: schemas.HarvestPatch
) -> dict[str, Any]:
    """Public: correct a harvest before the close, with reason and audit (ADR-0054 pattern B)."""
    given = patch.model_fields_set
    for name in _REQUIRED:
        if name in given and getattr(patch, name) is None:
            raise _bad(name, "null_not_allowed", f"{name} 은(는) null 로 지울 수 없습니다")
    wanted = {name: getattr(patch, name) for name in _COLS if name in given}
    if not wanted:
        raise _bad("raw_harvest_qty", "nothing_to_change", "수정할 값이 없습니다")
    scope = ensure_harvest_access(conn, ctx, harvest_log_id)
    farm = scope.farm_business_id
    assert farm is not None
    status = _lock_cycle_and_check_status(conn, scope.crop_cycle_id)
    row = _fetch(conn, scope.harvest_log_id, lock=True)
    _assert_may_write_record(ctx, row["created_by"])
    if row["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "취소된 수확 기록은 수정할 수 없습니다.")
    close_guard.assert_open(conn, farm, year_month=row["harvest_date"], crop_cycle_id=scope.crop_cycle_id)
    new_date = wanted.get("harvest_date")
    if new_date is not None and new_date != row["harvest_date"]:
        close_guard.assert_open(conn, farm, year_month=new_date, crop_cycle_id=scope.crop_cycle_id)
    _assert_cycle_takes_harvest(status)
    changes = {k: v for k, v in wanted.items() if row[k] != v}
    if not changes:
        raise _bad("raw_harvest_qty", "no_change", "현재 값과 같아 수정할 내용이 없습니다")
    merged = {**{k: row[k] for k in _COLS}, **changes}
    _check_stages(merged["raw_harvest_qty"], {k: merged[k] for k in rules.STAGE_FIELDS})
    if "marketable_qty" in changes:
        after = _live_marketable_total(conn, scope.crop_cycle_id, excluding=scope.harvest_log_id) + (
            merged["marketable_qty"] or rules.ZERO)
        _assert_floor(conn, scope.crop_cycle_id, after)
    before = _json(row)
    sets = ", ".join(f"{k} = :{k}" for k in changes)  # keys come from the fixed column tuple, never from input
    conn.execute(
        text(f"UPDATE harvest_log SET {sets}, updated_at = now(), updated_by = :actor WHERE harvest_log_id = :h"),
        {**changes, "actor": ctx.user_id, "h": scope.harvest_log_id},
    )
    result = get_harvest(conn, scope.harvest_log_id)
    audit.record(conn, "harvest_log", scope.harvest_log_id, "UPDATE", before, result, patch.reason, ctx.user_id,
                 actor_role(ctx))
    return result


# ---- cancel (FR-HARV-05; ADR-0054 pattern A as cancelled_at columns, DDL 3) ----------------------------------------

def cancel_harvest(conn: Connection, ctx: AuthzContext, harvest_log_id: uuid.UUID | str, reason: str) -> dict[str, Any]:
    """Public: cancel a harvest (kept for good, out of every period and total)."""
    why = cancel.require_reason({"reason": reason})
    scope = ensure_harvest_access(conn, ctx, harvest_log_id)
    farm = scope.farm_business_id
    assert farm is not None
    status = _lock_cycle_and_check_status(conn, scope.crop_cycle_id)
    row = _fetch(conn, scope.harvest_log_id, lock=True)
    _assert_may_write_record(ctx, row["created_by"])
    if row["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "이미 취소된 수확 기록입니다. 취소는 되돌릴 수 없습니다.")
    close_guard.assert_open(conn, farm, year_month=row["harvest_date"], crop_cycle_id=scope.crop_cycle_id)
    _assert_cycle_takes_harvest(status)
    _assert_floor(conn, scope.crop_cycle_id, _live_marketable_total(conn, scope.crop_cycle_id,
                                                                    excluding=scope.harvest_log_id))
    cancel.cancel_with_columns(conn, "harvest_log", "harvest_log_id", scope.harvest_log_id, reason=why,
                               actor_user=ctx.user_id, actor_role=actor_role(ctx))
    return get_harvest(conn, scope.harvest_log_id)


def marketable_qty_of_cycles(conn: Connection, crop_cycle_ids: list[str]) -> dict[str, Decimal]:
    """Public (ADR-0183, WO-438): ``marketable_qty_total`` of many cycles in ONE statement (no N+1; live harvests).
    Cycles without a live harvest are absent (0)."""
    if not crop_cycle_ids:
        return {}
    rows = conn.execute(
        text("""SELECT crop_cycle_id, COALESCE(SUM(marketable_qty), 0) FROM harvest_log
                 WHERE crop_cycle_id = ANY(CAST(:ids AS text[])) AND cancelled_at IS NULL
                 GROUP BY crop_cycle_id"""),
        {"ids": list(crop_cycle_ids)},
    )
    return {r[0]: Decimal(r[1]) for r in rows}
