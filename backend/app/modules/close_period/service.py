"""Close-period services (WO-310; FR-AUTH-20, 21, 22, FR-WORK-09; ADR-0043, 0069, 0070, 0073, 0080, 0102, 0109, 0177).

* month close: one active ``MONTHLY_CLOSE`` row per farm and month (farm row locked, so concurrent new-key retries
  close once); an already closed month is 409 ``CLOSED_PERIOD`` (case TC-FR-AUTH-20-03); order rule in ``rules``.
* season close: only a SETTLED cycle (ADR-0010 state table, assumption), moved to CLOSED through ``crop_cycle``'s public
  ``transition_status``; an already closed season is 409 ``CLOSED_PERIOD``.
* reopen request: only a locked row without a waiting request (409 ``INVALID_STATE_TRANSITION`` otherwise); no reject,
  no cancel (2026-09-30). Approval: a waiting request, approver != requester (403, ADR-0102), reason required; a
  reopened season gives its cycle the SETTLED status back (assumption). A SYS_ADMIN approval writes an extra audit
  event (ADR-0109).
Nothing here commits and nothing is deleted.
"""
from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import audit, close_guard
from app.core.errors import (
    CLOSED_PERIOD,
    INVALID_STATE_TRANSITION,
    NOT_FOUND,
    AppError,
)
from app.core.permissions import AuthzContext, authorize, require_distinct_actors
from app.modules.close_period import rules
from app.modules.crop_cycle import transition_status

_ROLE_ORDER = (
    "FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "ACCOUNT_MANAGER", "SALES_MANAGER", "CONSULTANT", "SYS_ADMIN",
)
_COLS = (
    "close_period_id, farm_business_id, crop_cycle_id, close_type, period_year_month, is_active, closed_at, closed_by, "
    "reopened_at, reopened_by, reopen_reason, reopen_requested_at, reopen_requested_by, reopen_request_reason"
)
DEFAULT_LIMIT, MAX_LIMIT = 100, 500


def actor_role(ctx: AuthzContext) -> str | None:
    return next((r for r in _ROLE_ORDER if r in ctx.roles), None)


def _uuid(value: uuid.UUID | str) -> uuid.UUID:
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value))
    except ValueError:
        raise AppError(NOT_FOUND, "resource not found") from None


def _json(row: Any) -> dict[str, Any]:
    out: dict[str, Any] = audit.to_jsonable(dict(row._mapping))
    return out


def fetch_period(conn: Connection, cpid: uuid.UUID | str, *, lock: bool = False) -> dict[str, Any]:
    r = conn.execute(
        text(f"SELECT {_COLS} FROM close_period WHERE close_period_id = :i" + (" FOR UPDATE" if lock else "")),
        {"i": _uuid(cpid)},
    ).first()
    if r is None:
        raise AppError(NOT_FOUND, "resource not found")
    return _json(r)


def farm_of_period(conn: Connection, cpid: uuid.UUID | str) -> uuid.UUID | None:
    f = conn.execute(text("SELECT farm_business_id FROM close_period WHERE close_period_id = :i"),
                     {"i": _uuid(cpid)}).scalar()
    return None if f is None else uuid.UUID(str(f))


# ---- month close ------------------------------------------------------------------------------------------------

def close_month(conn: Connection, ctx: AuthzContext, farm_id: uuid.UUID, ym: str) -> dict[str, Any]:
    conn.execute(text("SELECT 1 FROM farm_business WHERE farm_business_id = :f FOR UPDATE"), {"f": farm_id})
    active = """SELECT 1 FROM close_period WHERE farm_business_id = :f AND close_type = 'MONTHLY_CLOSE'
                AND period_year_month = :m AND is_active"""
    if conn.execute(text(active), {"f": farm_id, "m": ym}).first():
        raise AppError(CLOSED_PERIOD, f"{ym} 월은 이미 마감되었습니다. {close_guard.REOPEN_GUIDANCE}")
    earlier = conn.execute(
        text("""SELECT 1 FROM close_period WHERE farm_business_id = :f AND close_type = 'MONTHLY_CLOSE'
                AND period_year_month < :m LIMIT 1"""), {"f": farm_id, "m": ym}).first() is not None
    prev = rules.previous_month(ym)
    prev_closed = conn.execute(text(active), {"f": farm_id, "m": prev}).first() is not None
    if rules.gap_blocks_close(earlier_close_exists=earlier, previous_month_closed=prev_closed):
        raise AppError(INVALID_STATE_TRANSITION, f"이전 월({prev})이 마감되지 않아 {ym} 월을 마감할 수 없습니다.")
    cpid = conn.execute(
        text("""INSERT INTO close_period (farm_business_id, close_type, period_year_month, is_active, closed_by)
                VALUES (:f, 'MONTHLY_CLOSE', :m, TRUE, :u) RETURNING close_period_id"""),
        {"f": farm_id, "m": ym, "u": ctx.user_id}).scalar_one()
    after = fetch_period(conn, cpid)
    audit.record(conn, "close_period", cpid, "CLOSE", None, after, None, ctx.user_id, actor_role(ctx))
    return after


# ---- season close -----------------------------------------------------------------------------------------------

def close_season(conn: Connection, ctx: AuthzContext, farm_id: uuid.UUID, crop_cycle_id: str) -> dict[str, Any]:
    conn.execute(text("SELECT 1 FROM crop_cycle WHERE crop_cycle_id = :c FOR UPDATE"), {"c": crop_cycle_id})
    if conn.execute(
        text("""SELECT 1 FROM close_period WHERE farm_business_id = :f AND close_type = 'SEASON_CLOSE'
                AND crop_cycle_id = :c AND is_active"""), {"f": farm_id, "c": crop_cycle_id}).first():
        raise AppError(
            CLOSED_PERIOD, f"작형 {crop_cycle_id} 은(는) 이미 시즌 마감되었습니다. {close_guard.REOPEN_GUIDANCE}")
    # SETTLED -> CLOSED only (ADR-0010); anything else is 409 INVALID_STATE_TRANSITION from the state table
    transition_status(conn, crop_cycle_id=crop_cycle_id, new_status="CLOSED", reason="시즌 마감",
                      actor_user=ctx.user_id, actor_role=actor_role(ctx))
    cpid = conn.execute(
        text("""INSERT INTO close_period (farm_business_id, crop_cycle_id, close_type, is_active, closed_by)
                VALUES (:f, :c, 'SEASON_CLOSE', TRUE, :u) RETURNING close_period_id"""),
        {"f": farm_id, "c": crop_cycle_id, "u": ctx.user_id}).scalar_one()
    after = fetch_period(conn, cpid)
    audit.record(conn, "close_period", cpid, "CLOSE", None, after, None, ctx.user_id, actor_role(ctx))
    return after


# ---- reopen -----------------------------------------------------------------------------------------------------

def request_reopen(conn: Connection, ctx: AuthzContext, cpid: uuid.UUID | str, reason: str) -> dict[str, Any]:
    before = fetch_period(conn, cpid, lock=True)
    if not before["is_active"]:
        raise AppError(INVALID_STATE_TRANSITION, "이미 재오픈되어 열려 있는 기간입니다.")
    if before["reopen_requested_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "이 기간에는 이미 승인 대기 중인 재오픈 요청이 있습니다.")
    conn.execute(
        text("""UPDATE close_period SET reopen_requested_at = now(), reopen_requested_by = :u,
                reopen_request_reason = :r WHERE close_period_id = :i"""),
        {"u": ctx.user_id, "r": reason, "i": _uuid(cpid)})
    after = fetch_period(conn, cpid)
    audit.record(conn, "close_period", _uuid(cpid), "REOPEN_REQUEST", before, after, reason, ctx.user_id,
                 actor_role(ctx))
    return after


def approve_reopen(conn: Connection, ctx: AuthzContext, cpid: uuid.UUID | str, reason: str) -> dict[str, Any]:
    before = fetch_period(conn, cpid, lock=True)
    if not before["is_active"] or before["reopen_requested_at"] is None:
        raise AppError(INVALID_STATE_TRANSITION, "승인할 재오픈 요청이 없습니다(요청이 없거나 이미 승인되었습니다).")
    require_distinct_actors(uuid.UUID(before["reopen_requested_by"]), ctx.user_id)  # ADR-0102: 403
    conn.execute(
        text("""UPDATE close_period SET is_active = FALSE, reopened_at = now(), reopened_by = :u, reopen_reason = :r
                WHERE close_period_id = :i"""), {"u": ctx.user_id, "r": reason, "i": _uuid(cpid)})
    after = fetch_period(conn, cpid)
    role = actor_role(ctx)
    audit.record(conn, "close_period", _uuid(cpid), "REOPEN", before, after, reason, ctx.user_id, role)
    if "SYS_ADMIN" in ctx.roles:  # ADR-0109 item 3 (access_log has no action code for it: DDL-owned CHECK)
        audit.record_event(
            conn, "CLOSE_PERIOD_REOPEN_BY_SYS_ADMIN", _uuid(cpid), "APPROVE",
            {"close_period_id": str(cpid), "reason": reason, "requested_by": before["reopen_requested_by"]},
            ctx.user_id, role)
    if before["close_type"] == "SEASON_CLOSE" and before["crop_cycle_id"]:
        _restore_cycle(conn, ctx, before["crop_cycle_id"], reason)
    return after


def _restore_cycle(conn: Connection, ctx: AuthzContext, crop_cycle_id: str, reason: str) -> None:
    """A reopened season gives the cycle its SETTLED status back; CLOSED is final otherwise (assumption, RESULT 5)."""
    cur = conn.execute(text("SELECT status FROM crop_cycle WHERE crop_cycle_id = :c FOR UPDATE"),
                       {"c": crop_cycle_id}).scalar()
    if cur != "CLOSED":
        return
    conn.execute(text("UPDATE crop_cycle SET status = 'SETTLED', updated_at = now(), updated_by = :u "
                      "WHERE crop_cycle_id = :c"), {"u": ctx.user_id, "c": crop_cycle_id})
    conn.execute(
        text("""INSERT INTO crop_cycle_history (crop_cycle_id, previous_status, new_status, reason, changed_by)
                VALUES (:c, 'CLOSED', 'SETTLED', :r, :u)"""), {"c": crop_cycle_id, "r": reason, "u": ctx.user_id})
    audit.record(conn, "crop_cycle", crop_cycle_id, "UPDATE", {"status": "CLOSED"}, {"status": "SETTLED"}, reason,
                 ctx.user_id, actor_role(ctx))


def list_reopen_requests(
    conn: Connection, farm_id: uuid.UUID, *, limit: int = DEFAULT_LIMIT, offset: int = 0
) -> dict[str, Any]:
    where = "farm_business_id = :f AND is_active AND reopen_requested_at IS NOT NULL"
    total = conn.execute(text(f"SELECT count(*) FROM close_period WHERE {where}"), {"f": farm_id}).scalar_one()
    rows = conn.execute(
        text(f"""SELECT {_COLS} FROM close_period WHERE {where}
                 ORDER BY reopen_requested_at, close_period_id LIMIT :l OFFSET :o"""),
        {"f": farm_id, "l": limit, "o": offset}).all()
    items = []
    for r in rows:
        d = _json(r)
        items.append({
            "close_period_id": d["close_period_id"], "close_type": d["close_type"],
            "period_year_month": d["period_year_month"], "crop_cycle_id": d["crop_cycle_id"],
            "requested_by": d["reopen_requested_by"], "request_reason": d["reopen_request_reason"],
            "requested_at": d["reopen_requested_at"], "closed_at": d["closed_at"],
        })
    return {"items": items, "total": int(total), "limit": limit, "offset": offset}


def pending_reopen_for_caller(
    conn: Connection, ctx: AuthzContext, crop_cycle_id: str | None = None
) -> list[dict[str, Any]]:
    """Waiting requests the caller may approve (CLOSE_PERIOD_REOPEN in that farm, not his own) as approval items."""
    out: list[dict[str, Any]] = []
    for farm in sorted(ctx.farm_business_ids, key=str):
        try:
            authorize(conn, ctx.user_id, "CLOSE_PERIOD_REOPEN", farm)
        except AppError:
            continue
        for r in conn.execute(
            text("""SELECT close_period_id, crop_cycle_id, period_year_month, reopen_requested_at, reopen_requested_by
                      FROM close_period
                     WHERE farm_business_id = :f AND is_active AND reopen_requested_at IS NOT NULL
                       AND reopen_requested_by <> :u AND (CAST(:c AS text) IS NULL OR crop_cycle_id = :c)"""),
            {"f": farm, "u": ctx.user_id, "c": crop_cycle_id}):
            what = r.period_year_month or r.crop_cycle_id
            out.append({
                "type": "CLOSE_PERIOD_REOPEN", "target_id": str(r.close_period_id),
                "title": f"재오픈 승인 대기 - {what}", "crop_cycle_id": r.crop_cycle_id,
                "requested_at": audit.to_jsonable(r.reopen_requested_at),
                "requested_by": audit.to_jsonable(r.reopen_requested_by), "farm_business_id": str(farm),
            })
    return out


# ---- status read (ADR-0177 decision 2) -----------------------------------------------------------------------------

def close_status(
    conn: Connection, farm_id: uuid.UUID, month: str, visible_cycles: set[str] | None = None
) -> dict[str, Any]:
    """Same rule as the write guard: the month is closed exactly when ``close_guard.assert_open`` would refuse it."""
    try:
        close_guard.assert_open(conn, farm_id, year_month=month)
        closed = False
    except AppError as exc:
        if exc.error_code != CLOSED_PERIOD:
            raise
        closed = True
    cp = conn.execute(
        text("""SELECT close_period_id, closed_at FROM close_period WHERE farm_business_id = :f
                AND close_type = 'MONTHLY_CLOSE' AND period_year_month = :m AND is_active LIMIT 1"""),
        {"f": farm_id, "m": month}).first() if closed else None
    seasons = conn.execute(
        text("""SELECT close_period_id, crop_cycle_id, closed_at FROM close_period WHERE farm_business_id = :f
                AND close_type = 'SEASON_CLOSE' AND is_active ORDER BY closed_at, close_period_id"""),
        {"f": farm_id}).all()
    return {
        "farm_business_id": str(farm_id), "month": month, "monthly_closed": closed,
        "monthly_close_period_id": str(cp.close_period_id) if cp else None,
        "closed_at": audit.to_jsonable(cp.closed_at) if cp else None,
        "season_closed_cycles": [
            {"crop_cycle_id": s.crop_cycle_id, "close_period_id": str(s.close_period_id),
             "closed_at": audit.to_jsonable(s.closed_at)}
            for s in seasons if visible_cycles is None or s.crop_cycle_id in visible_cycles
        ],
    }
