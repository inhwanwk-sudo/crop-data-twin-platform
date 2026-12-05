"""Crop-cycle logic (FR-CYCLE-01~08; ADR-0006/0010/0019/0042/0043/0050/0054/0156/0159/0168).

The service never commits: the router commits once so business rows, history rows and ``audit_log`` rows go together.
Audit keys are strings (``crop_cycle_id``), so ``audit.record`` writes them to ``audit_log.entity_ref`` (DDL 21).

Assumptions (RESULT-WO-201 section 5, auto-approved conservative defaults):
* ``crop_cycle_id`` is a global primary key but the field code is unique per account only, so the sequence is taken over
  the whole id prefix across accounts (a second account's first cycle of the same combination is ``0002``, never a key
  collision).
* Overlap: see ``rules`` (half-open periods, area sum <= plot/field area, missing area = whole scope, CANCELLED and
  FAILED do not occupy, unknown dates are not judged). Violation 409 ``CONFLICT``, one cycle larger than its plot/field
  422 ``UNPROCESSABLE``.
* FIELD_WORKER sees only cycles with a current assignment on that very cycle (ADR-0168).
"""
from __future__ import annotations

import uuid
from collections.abc import Collection
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import IntegrityError

from app.core import audit, cancel, close_guard
from app.core.errors import (
    CONFLICT,
    INVALID_QUERY,
    INVALID_STATE_TRANSITION,
    NOT_FOUND,
    PERMISSION_DENIED,
    UNPROCESSABLE,
    VALIDATION_FAILED,
    AppError,
    FieldError,
)
from app.core.permissions import AuthzContext, ensure_field_access
from app.modules.crop_cycle import rules, schemas
from app.modules.crop_cycle.rules import STATUSES

_DENIED = "접근 권한이 없습니다"

_SELECT = """SELECT cc.*, cm.crop_code, cv.variety_code, cv.review_status AS variety_review_status,
       ct.review_status AS cultivation_type_review_status
  FROM crop_cycle cc
  JOIN crop_master cm ON cm.crop_id = cc.crop_id
  LEFT JOIN crop_variety cv ON cv.variety_id = cc.variety_id
  LEFT JOIN code_detail ct ON ct.detail_code = cc.cultivation_type AND ct.category_id =
       (SELECT category_id FROM code_category WHERE category_group = 'CULTIVATION_TYPE'
           AND category_code = 'CULTIVATION_TYPE')"""

_ASSIGNED = """EXISTS (SELECT 1 FROM field_assignment fa WHERE fa.crop_cycle_id = cc.crop_cycle_id
                       AND fa.user_id = :uid AND fa.revoked_at IS NULL)"""


@dataclass(frozen=True)
class CycleScope:
    """Where a cycle lives; what later modules need to authorize a call about it."""

    crop_cycle_id: str
    farm_business_id: uuid.UUID | None
    field_id: uuid.UUID
    field_plot_id: uuid.UUID | None
    status: str


def _bad(field: str, code: str, message: str) -> AppError:
    return AppError(VALIDATION_FAILED, message, field_errors=[FieldError(field, code, message)])


def _deny() -> AppError:
    return AppError(PERMISSION_DENIED, _DENIED)


def _json(row: dict[str, Any]) -> dict[str, Any]:
    return {k: audit.to_jsonable(v) for k, v in row.items()}


def actor_role(ctx: AuthzContext) -> str | None:
    for r in ("FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "ACCOUNT_MANAGER", "SALES_MANAGER", "CONSULTANT",
              "SYS_ADMIN"):
        if r in ctx.roles:
            return r
    return None


# ---- reads ----------------------------------------------------------------------------------------------------------

def fetch_cycle(conn: Connection, crop_cycle_id: str, *, lock: bool = False) -> dict[str, Any]:
    """The cycle row with code names and review statuses; ``NOT_FOUND`` when unknown. ``lock`` locks the cycle row."""
    if lock:
        conn.execute(text("SELECT 1 FROM crop_cycle WHERE crop_cycle_id = :c FOR UPDATE"), {"c": crop_cycle_id})
    r = conn.execute(text(_SELECT + " WHERE cc.crop_cycle_id = :c"), {"c": crop_cycle_id}).mappings().first()
    if r is None:
        raise AppError(NOT_FOUND, "resource not found")
    return dict(r)


def get_crop_cycle(conn: Connection, crop_cycle_id: str) -> dict[str, Any]:
    """Public: the cycle as an API-shaped dict (JSON-safe values). 404 when unknown."""
    return _json(fetch_cycle(conn, crop_cycle_id))


def get_cycle_scope(conn: Connection, crop_cycle_id: str) -> CycleScope:
    """Public: farm / field / plot / status of a cycle. 404 when unknown."""
    r = conn.execute(
        text(
            """SELECT cc.crop_cycle_id, COALESCE(cc.farm_business_id, f.farm_business_id) AS farm_id, cc.field_id,
                      cc.field_plot_id, cc.status
                 FROM crop_cycle cc JOIN field f ON f.field_id = cc.field_id WHERE cc.crop_cycle_id = :c"""
        ),
        {"c": crop_cycle_id},
    ).first()
    if r is None:
        raise AppError(NOT_FOUND, "resource not found")
    return CycleScope(
        r.crop_cycle_id, None if r.farm_id is None else uuid.UUID(str(r.farm_id)), uuid.UUID(str(r.field_id)),
        None if r.field_plot_id is None else uuid.UUID(str(r.field_plot_id)), r.status,
    )


def assert_cycle_status(conn: Connection, crop_cycle_id: str, allowed: Collection[str]) -> str:
    """Public: the current status when it is one of ``allowed``, else 409 ``INVALID_STATE_TRANSITION``."""
    status = get_cycle_scope(conn, crop_cycle_id).status
    if status not in allowed:
        raise AppError(INVALID_STATE_TRANSITION, f"현재 작형 상태({status})에서는 처리할 수 없습니다.")
    return status


def ensure_cycle_access(conn: Connection, ctx: AuthzContext, crop_cycle_id: str) -> CycleScope:
    """Public: 403 unless the cycle belongs to a farm of the caller's granting roles and, under ASSIGNED_FIELDS
    (FIELD_WORKER), the caller has a current assignment on this very cycle (ADR-0168). Unknown cycle = the same 403."""
    try:
        scope = get_cycle_scope(conn, crop_cycle_id)
    except AppError as exc:
        raise _deny() from exc
    farm = scope.farm_business_id
    if farm is None or farm not in ctx.farm_business_ids:
        raise _deny()
    if farm in ctx.restricted_farm_ids and not conn.execute(
        text(
            """SELECT 1 FROM field_assignment WHERE crop_cycle_id = :c AND user_id = :u AND revoked_at IS NULL"""
        ),
        {"c": crop_cycle_id, "u": ctx.user_id},
    ).first():
        raise _deny()
    return scope


def visible_cycle_ids(conn: Connection, ctx: AuthzContext) -> set[str] | None:
    """Public: ids of the cycles the caller may see, or ``None`` when no row restriction applies (ALL_FARM, READ_ONLY).

    Under ASSIGNED_FIELDS the ids are the cycles with a current assignment (restricted farms) plus every cycle of the
    caller's other, unrestricted farms.
    """
    restricted = ctx.restricted_farm_ids
    if not restricted:
        return None
    rows = conn.execute(
        text(
            f"""SELECT cc.crop_cycle_id FROM crop_cycle cc
                 WHERE cc.farm_business_id = ANY(CAST(:open AS uuid[]))
                    OR (cc.farm_business_id = ANY(CAST(:restricted AS uuid[])) AND {_ASSIGNED})"""
        ),
        {
            "uid": ctx.user_id,
            "open": [str(x) for x in ctx.farm_business_ids - restricted],
            "restricted": [str(x) for x in restricted],
        },
    )
    return {r[0] for r in rows}


def list_cycles(
    conn: Connection, ctx: AuthzContext, farm_id: uuid.UUID, *, field_id: uuid.UUID | None, status: str | None,
    crop_id: uuid.UUID | None,
) -> list[dict[str, Any]]:
    if status is not None and status not in STATUSES:
        raise AppError(
            INVALID_QUERY, "status must be one of " + ", ".join(STATUSES),
            field_errors=[FieldError("status", "invalid_value", "허용되지 않은 상태 값입니다")],
        )
    restricted = farm_id in ctx.restricted_farm_ids
    rows = conn.execute(
        text(
            _SELECT
            + f""" WHERE cc.farm_business_id = :f AND (CAST(:fid AS uuid) IS NULL OR cc.field_id = :fid)
                    AND (CAST(:st AS text) IS NULL OR cc.status = :st)
                    AND (CAST(:crop AS uuid) IS NULL OR cc.crop_id = :crop)
                    AND (NOT :restricted OR {_ASSIGNED})
                  ORDER BY cc.crop_cycle_id"""
        ),
        {"f": farm_id, "fid": field_id, "st": status, "crop": crop_id, "restricted": restricted, "uid": ctx.user_id},
    ).mappings()
    return [_json(dict(r)) for r in rows]


def list_history(conn: Connection, crop_cycle_id: str) -> dict[str, Any]:
    rows = conn.execute(
        text(
            """SELECT history_id, crop_cycle_id, previous_status, new_status, reason, changed_by, changed_at
                 FROM crop_cycle_history WHERE crop_cycle_id = :c ORDER BY changed_at, history_id"""
        ),
        {"c": crop_cycle_id},
    ).mappings()
    return {"crop_cycle_id": crop_cycle_id, "items": [_json(dict(r)) for r in rows]}


# ---- create (FR-CYCLE-01, 02, 04, 05, 08) ---------------------------------------------------------------------------

def _check_references(conn: Connection, body: schemas.CycleCreate) -> tuple[str, str]:
    """Validate crop / variety / cultivation type; returns ``(crop_code, variety_code)``."""
    if rules.hyphen_components(cultivation_type=body.cultivation_type):
        raise _bad("cultivation_type", "hyphen_not_allowed", "재배방식 코드에는 하이픈(-)을 쓸 수 없습니다")
    crop = conn.execute(
        text("SELECT crop_code, cancelled_at FROM crop_master WHERE crop_id = :c"), {"c": body.crop_id}
    ).first()
    if crop is None or crop.cancelled_at is not None:
        raise _bad("crop_id", "invalid_reference", "존재하지 않거나 사용할 수 없는 작물입니다")
    var = conn.execute(
        text("SELECT variety_code, crop_id, review_status FROM crop_variety WHERE variety_id = :v"),
        {"v": body.variety_id},
    ).first()
    if var is None or var.review_status == "DEPRECATED":
        raise _bad("variety_id", "invalid_reference", "존재하지 않거나 사용할 수 없는 품종입니다")
    if uuid.UUID(str(var.crop_id)) != body.crop_id:
        raise _bad("variety_id", "variety_not_of_crop", "선택한 작물의 품종이 아닙니다")
    ct = conn.execute(
        text(
            """SELECT d.is_active FROM code_detail d JOIN code_category c ON c.category_id = d.category_id
                WHERE c.category_group = 'CULTIVATION_TYPE' AND c.category_code = 'CULTIVATION_TYPE'
                  AND d.detail_code = :t"""
        ),
        {"t": body.cultivation_type},
    ).first()
    if ct is None or not ct.is_active:
        raise _bad("cultivation_type", "invalid_reference", "등록된 재배방식 코드가 아닙니다")
    bad = rules.hyphen_components(crop_code=crop.crop_code, variety_code=var.variety_code)
    if bad:  # cannot happen with DDL 20 (CHECK on both codes); kept so a bypassed constraint is a 400, not a 500
        field = "crop_id" if bad[0] == "crop_code" else "variety_id"
        raise _bad(field, "hyphen_not_allowed", "코드에 하이픈이 있습니다")
    return crop.crop_code, var.variety_code


def _conflict_error(c: rules.Conflict) -> AppError:
    msg = "같은 필지(구획)의 다른 작형과 재배 기간이 겹치고 "
    msg += ("면적을 확인할 수 없어 등록할 수 없습니다." if c.capacity is None else
            f"면적 합({c.total_area:g}㎡)이 가능 면적({c.capacity:g}㎡)을 넘습니다.")
    return AppError(CONFLICT, msg, field_errors=[
        FieldError("planned_start_date", "period_overlap", "다른 작형과 기간이 겹칩니다"),
        FieldError("cultivation_area_m2", "area_exceeds_capacity", "겹치는 작형의 면적 합이 필지·구획 면적을 넘습니다"),
    ])


def _check_overlap(
    conn: Connection, field_id: uuid.UUID, plot_id: uuid.UUID | None, capacity: Decimal | None,
    body: schemas.CycleCreate,
) -> None:
    if body.cultivation_area_m2 is not None and rules.exceeds_capacity(body.cultivation_area_m2, capacity):
        raise AppError(
            UNPROCESSABLE, "재배면적이 필지(구획) 면적을 넘을 수 없습니다.",
            field_errors=[FieldError("cultivation_area_m2", "exceeds_capacity", "필지(구획) 면적을 넘습니다")],
        )
    others = conn.execute(
        text(
            """SELECT COALESCE(actual_start_date, planned_start_date) AS s, end_date AS e, cultivation_area_m2 AS a
                 FROM crop_cycle
                WHERE field_id = :f AND status <> ALL(CAST(:free AS text[]))
                  AND (CAST(:p AS uuid) IS NULL OR field_plot_id = :p)"""
        ),
        {"f": field_id, "p": plot_id, "free": list(rules.NON_OCCUPYING_STATUSES)},
    ).all()
    new = rules.Occupancy(body.planned_start_date, body.end_date, body.cultivation_area_m2)
    conflict = rules.find_conflict(
        new, [rules.Occupancy(o.s, o.e, None if o.a is None else Decimal(o.a)) for o in others], capacity
    )
    if conflict is not None:
        raise _conflict_error(conflict)


def _next_id(
    conn: Connection, year: int, field_code: str, crop_code: str, variety_code: str, cultivation_type: str
) -> tuple[str, int]:
    prefix = f"{year:04d}-{field_code}-{crop_code}-{variety_code}-{cultivation_type}"
    # One lock per id prefix (account-independent, the id is a global key); released with the transaction.
    conn.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"), {"k": "crop_cycle_id:" + prefix})
    used = [
        rules.seq_of(r[0]) for r in conn.execute(
            text("SELECT crop_cycle_id FROM crop_cycle WHERE starts_with(crop_cycle_id, :p)"), {"p": prefix + "-"}
        )
    ]
    try:
        seq = rules.next_cycle_seq(s for s in used if s is not None)
    except rules.SequenceExhausted as exc:
        raise AppError(UNPROCESSABLE, "이 조합의 작형 순번(0001~9999)을 모두 사용했습니다.") from exc
    return rules.compose_crop_cycle_id(year, field_code, crop_code, variety_code, cultivation_type, seq), seq


def create_cycle(conn: Connection, ctx: AuthzContext, farm_id: uuid.UUID, body: schemas.CycleCreate) -> dict[str, Any]:
    # The field decides the account: a field of another account (or an unknown one) is the same 403.
    conn.execute(text("SELECT 1 FROM field WHERE field_id = :f FOR UPDATE"), {"f": body.field_id})  # serialises a field
    field = conn.execute(
        text("SELECT farm_business_id, field_code, area_m2, cancelled_at FROM field WHERE field_id = :f"),
        {"f": body.field_id},
    ).first()
    if field is None or field.farm_business_id is None or uuid.UUID(str(field.farm_business_id)) != farm_id:
        raise _deny()
    ensure_field_access(conn, ctx, body.field_id)
    if field.cancelled_at is not None:
        raise AppError(INVALID_STATE_TRANSITION, "취소된 필지에는 작형을 등록할 수 없습니다.")
    crop_code, variety_code = _check_references(conn, body)
    if rules.hyphen_components(field_code=field.field_code):  # legacy code; DDL 20 forbids it, the code is server-owned
        raise AppError(UNPROCESSABLE, "필지코드에 하이픈이 있어 작형 식별자를 만들 수 없습니다.")
    capacity = None if field.area_m2 is None else Decimal(field.area_m2)
    plot_code: str | None = None
    if body.field_plot_id is not None:
        plot = conn.execute(
            text("SELECT field_id, plot_code, area_m2, cancelled_at FROM field_plot WHERE plot_id = :p"),
            {"p": body.field_plot_id},
        ).first()
        if plot is None or uuid.UUID(str(plot.field_id)) != body.field_id:
            raise AppError(UNPROCESSABLE, "이 필지의 구획이 아닙니다.",
                           field_errors=[FieldError("field_plot_id", "not_in_field", "이 필지의 구획이 아닙니다")])
        if plot.cancelled_at is not None:
            raise AppError(INVALID_STATE_TRANSITION, "취소된 구획에는 작형을 등록할 수 없습니다.")
        plot_code, capacity = plot.plot_code, Decimal(plot.area_m2)
    _check_overlap(conn, body.field_id, body.field_plot_id, capacity, body)
    cycle_id, seq = _next_id(conn, body.season_year, field.field_code, crop_code, variety_code, body.cultivation_type)
    try:
        conn.execute(
            text(
                """INSERT INTO crop_cycle (crop_cycle_id, farm_business_id, field_id, field_plot_id, plot_code,
                          season_year, crop_id, variety_id, cultivation_type, cycle_seq, cultivation_area_m2,
                          planned_start_date, end_date, target_harvest_qty, target_revenue_amount,
                          created_by, updated_by)
                   VALUES (:id, :farm, :field, :plot, :pcode, :year, :crop, :variety, :ct, :seq, :area, :start, :end,
                           :tq, :tr, :u, :u)"""
            ),
            {"id": cycle_id, "farm": farm_id, "field": body.field_id, "plot": body.field_plot_id, "pcode": plot_code,
             "year": body.season_year, "crop": body.crop_id, "variety": body.variety_id, "ct": body.cultivation_type,
             "seq": seq, "area": body.cultivation_area_m2, "start": body.planned_start_date, "end": body.end_date,
             "tq": body.target_harvest_qty, "tr": body.target_revenue_amount, "u": ctx.user_id},
        )
    except IntegrityError as exc:  # the lock above makes this unreachable; a race that gets here is a plain conflict
        raise AppError(CONFLICT, "같은 작형 식별자가 이미 있습니다. 다시 시도하세요.") from exc
    after = _json(fetch_cycle(conn, cycle_id))
    audit.record(conn, "crop_cycle", cycle_id, "CREATE", None, after, None, ctx.user_id, actor_role(ctx))
    return after


# ---- update targets (FR-CYCLE-07) -----------------------------------------------------------------------------------

def update_cycle(
    conn: Connection, ctx: AuthzContext, crop_cycle_id: str, body: schemas.CyclePatch
) -> dict[str, Any]:
    reason = cancel.require_reason(body)  # QA-D-090 / ADR-0182 decision 1
    before = fetch_cycle(conn, crop_cycle_id, lock=True)
    close_guard.assert_open(conn, _farm_of(conn, crop_cycle_id), crop_cycle_id=crop_cycle_id)
    if before["status"] not in rules.TARGET_EDITABLE_STATUSES:
        raise AppError(
            INVALID_STATE_TRANSITION, "계획 확정(진행) 이후에는 목표수확량·목표수익을 수정할 수 없습니다.",
        )
    changes: dict[str, Decimal | None] = {
        k: getattr(body, k) for k in ("target_harvest_qty", "target_revenue_amount") if k in body.model_fields_set
    }
    params: dict[str, Any] = {k: v for k, v in changes.items() if _differs(before.get(k), v)}
    sets = [f"{k} = :{k}" for k in params]
    if not sets:
        return _json(before)
    conn.execute(
        text(f"UPDATE crop_cycle SET {', '.join(sets)}, updated_at = now(), updated_by = :u WHERE crop_cycle_id = :c"),
        {**params, "u": ctx.user_id, "c": crop_cycle_id},
    )
    after = _json(fetch_cycle(conn, crop_cycle_id))
    audit.record(conn, "crop_cycle", crop_cycle_id, "UPDATE", _json(before), after, reason, ctx.user_id,
                 actor_role(ctx))
    return after


def _differs(old: Any, new: Any) -> bool:
    if old is None or new is None:
        return old is not new
    return Decimal(str(old)) != Decimal(str(new))


def _farm_of(conn: Connection, crop_cycle_id: str) -> uuid.UUID:
    farm = get_cycle_scope(conn, crop_cycle_id).farm_business_id
    if farm is None:  # a cycle without an account cannot be authorized for anyone
        raise _deny()
    return farm


# ---- transitions (FR-CYCLE-03, FR-CYCLE-06) -------------------------------------------------------------------------

def transition_status(
    conn: Connection, *, crop_cycle_id: str, new_status: str, reason: str | None, actor_user: uuid.UUID,
    actor_role: str | None = None,
) -> dict[str, Any]:
    """Public: move a cycle along the state table; history row + audit row in the caller's transaction (no commit).

    A reason is mandatory. A disallowed move is 409 ``INVALID_STATE_TRANSITION``; a season-closed cycle is 409
    ``CLOSED_PERIOD`` with the reopen guidance. Used by the endpoint and by later WOs (first work log -> IN_PROGRESS).
    """
    why = cancel.require_reason({"reason": reason})
    before = fetch_cycle(conn, crop_cycle_id, lock=True)
    close_guard.assert_open(conn, _farm_of(conn, crop_cycle_id), crop_cycle_id=crop_cycle_id)
    current = before["status"]
    if new_status not in STATUSES:
        raise _bad("new_status", "invalid_value", "허용되지 않은 상태 값입니다")
    if not rules.is_allowed(current, new_status):
        raise AppError(INVALID_STATE_TRANSITION, f"작형 상태를 {current}에서 {new_status}(으)로 바꿀 수 없습니다.")
    if new_status == "CANCELLED":  # cancel pattern A: action CANCEL, string key -> entity_ref
        cancel.cancel_with_status(
            conn, "crop_cycle", "crop_cycle_id", crop_cycle_id, status_column="status", to_status="CANCELLED",
            allowed_from=rules.CANCELLABLE_FROM, reason=why, actor_user=actor_user, actor_role=actor_role,
        )
        conn.execute(text("UPDATE crop_cycle SET updated_by = :u WHERE crop_cycle_id = :c"),
                     {"u": actor_user, "c": crop_cycle_id})
        after = _json(fetch_cycle(conn, crop_cycle_id))
    else:
        conn.execute(
            text("UPDATE crop_cycle SET status = :s, updated_at = now(), updated_by = :u WHERE crop_cycle_id = :c"),
            {"s": new_status, "u": actor_user, "c": crop_cycle_id},
        )
        after = _json(fetch_cycle(conn, crop_cycle_id))
        audit.record(conn, "crop_cycle", crop_cycle_id, "UPDATE", _json(before), after, why, actor_user, actor_role)
    conn.execute(
        text(
            """INSERT INTO crop_cycle_history (crop_cycle_id, previous_status, new_status, reason, changed_by)
               VALUES (:c, :p, :n, :r, :u)"""
        ),
        {"c": crop_cycle_id, "p": current, "n": new_status, "r": why, "u": actor_user},
    )
    return after
