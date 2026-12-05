"""Equipment usage logic (FR-EQUIP-01/02/05/06/07; ADR-0005/0012/0053/0054/0057/0076/0110).

One usage = one ``equipment_usage`` row + one direct ``cost_log`` row, written (and corrected) in the caller's
transaction. The service never commits: the router commits once. Work logs are reached only through the public
functions of ``app.modules.work_log`` and cycles through ``app.modules.crop_cycle`` (PD-33).

Assumptions (RESULT-WO-208 section 5, auto-approved conservative defaults):
* A1 Zero correction: hours and area both 0 = cancelled row (``equipment_usage`` has no cancel columns). The row stays
  with total 0; its cost row is amount 0 and marked cancelled (ADR-0057). A zero row is final (409).
* A2 Cost detail code: rented -> EQUIPMENT_RENTAL_COST, owned -> parent EQUIPMENT_COST; basis MANAGEMENT.
* A3 No rate: total NULL, cost row 0, warning ``UNIT_RATE_MISSING``.
* A4 The equipment code must be a detail (has a parent class) of EQUIPMENT_TYPE; missing/foreign code is 422.
* A5 ``extra_data.unit_label`` has no column: kept in the CREATE audit image only.
"""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import audit, cancel, close_guard, concurrency
from app.core.errors import (
    INVALID_STATE_TRANSITION,
    NOT_FOUND,
    PERMISSION_DENIED,
    UNPROCESSABLE,
    VALIDATION_FAILED,
    AppError,
    FieldError,
)
from app.core.permissions import AuthzContext
from app.modules.crop_cycle import ensure_cycle_access
from app.modules.equipment import rules, schemas
from app.modules.work_log import LogScope, ensure_log_access, get_work_log_scope, reject_money_input

_ZERO = Decimal(0)
_ROLE_ORDER = (
    "FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "ACCOUNT_MANAGER", "SALES_MANAGER", "CONSULTANT", "SYS_ADMIN",
)

_USAGE_SQL = """SELECT eu.*, cd.detail_code AS equipment_code, p.detail_code AS equipment_class
                  FROM equipment_usage eu
                  LEFT JOIN code_detail cd ON cd.detail_id = eu.equipment_code_id
                  LEFT JOIN code_detail p ON p.detail_id = cd.parent_detail_id"""


def _bad(field: str, code: str, message: str) -> AppError:
    return AppError(VALIDATION_FAILED, message, field_errors=[FieldError(field, code, message)])


def _json(row: dict[str, Any]) -> dict[str, Any]:
    return {k: audit.to_jsonable(v) for k, v in row.items()}


def actor_role(ctx: AuthzContext) -> str | None:
    return next((r for r in _ROLE_ORDER if r in ctx.roles), None)


def _uuid(value: uuid.UUID | str) -> uuid.UUID:
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value))
    except ValueError:
        raise AppError(NOT_FOUND, "resource not found") from None


def _farm(scope: LogScope) -> uuid.UUID:
    if scope.farm_business_id is None:
        raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다")
    return scope.farm_business_id


# ---- reads ----------------------------------------------------------------------------------------------------------

def _fetch(conn: Connection, usage_id: uuid.UUID, *, lock: bool = False) -> dict[str, Any]:
    if lock:
        conn.execute(text("SELECT 1 FROM equipment_usage WHERE equipment_usage_id = :u FOR UPDATE"), {"u": usage_id})
    r = conn.execute(text(_USAGE_SQL + " WHERE eu.equipment_usage_id = :u"), {"u": usage_id}).mappings().first()
    if r is None:
        raise AppError(NOT_FOUND, "resource not found")
    return dict(r)


def _present(conn: Connection, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """API shape: usage + code/class names + the linked cost row."""
    if not rows:
        return []
    ids = [str(r["equipment_usage_id"]) for r in rows]
    cost = {
        str(r.source_id): (r.cost_log_id, r.amount)
        for r in conn.execute(
            text(
                """SELECT cost_log_id, source_id, amount FROM cost_log
                    WHERE source_table = 'equipment_usage' AND source_id = ANY(CAST(:i AS uuid[]))"""
            ),
            {"i": ids},
        )
    }
    out = []
    for r in rows:
        c = cost.get(str(r["equipment_usage_id"]))
        out.append(_json({
            "equipment_usage_id": r["equipment_usage_id"], "work_log_id": r["work_log_id"],
            "equipment_code_id": r["equipment_code_id"], "equipment_code": r["equipment_code"],
            "equipment_class": r["equipment_class"], "equipment_name": r["equipment_name"],
            "ownership_type": r["ownership_type"], "usage_hours": r["usage_hours"],
            "usage_area_m2": r["usage_area_m2"], "rate_basis": r["rate_basis"],
            "unit_rate_amount": r["unit_rate_amount"], "total_cost_amount": r["total_cost_amount"],
            "is_cancelled": rules.is_cancelled(r["usage_hours"], r["usage_area_m2"]),
            "cost_log_id": None if c is None else c[0], "cost_amount": None if c is None else c[1],
            "created_at": r["created_at"], "updated_at": r["updated_at"], "warnings": [],
        }))
    return out


def get_equipment_usage(conn: Connection, usage_id: uuid.UUID | str) -> dict[str, Any]:
    """Public: one usage as an API-shaped dict (JSON-safe, cancelled rows included). 404 when unknown."""
    return _present(conn, [_fetch(conn, _uuid(usage_id))])[0]


def list_equipment_of_work_log(conn: Connection, work_log_id: uuid.UUID | str) -> list[dict[str, Any]]:
    """Public: every usage of a work log, oldest first, cancelled (zero) rows included with ``is_cancelled``."""
    rows = conn.execute(
        text(_USAGE_SQL + " WHERE eu.work_log_id = :w ORDER BY eu.created_at, eu.equipment_usage_id"),
        {"w": _uuid(work_log_id)},
    ).mappings()
    return _present(conn, [dict(r) for r in rows])


def get_equipment_usage_scope(conn: Connection, usage_id: uuid.UUID | str) -> LogScope:
    """Public: the ``LogScope`` of the work log a usage belongs to (what a gate needs). 404 when unknown."""
    row = conn.execute(
        text("SELECT work_log_id FROM equipment_usage WHERE equipment_usage_id = :u"), {"u": _uuid(usage_id)}
    ).first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    return get_work_log_scope(conn, row.work_log_id)


def _rate_warning(rate: Decimal | None) -> list[dict[str, Any]]:
    if rate is None:
        return [{"code": "UNIT_RATE_MISSING", "message": "단가가 없어 장비비가 0으로 기록되었습니다."}]
    return []


def _snapshot(conn: Connection, usage_id: uuid.UUID) -> dict[str, Any]:
    p = _present(conn, [_fetch(conn, usage_id)])[0]
    keys = ("equipment_usage_id", "work_log_id", "equipment_code_id", "equipment_name", "ownership_type",
            "usage_hours", "usage_area_m2", "rate_basis", "unit_rate_amount", "total_cost_amount", "cost_log_id",
            "cost_amount", "updated_at")
    return {k: p[k] for k in keys}


# ---- derived cost row -----------------------------------------------------------------------------------------------

def _cost_detail_id(conn: Connection, ownership_type: str) -> uuid.UUID:
    row = conn.execute(
        text(
            """SELECT cd.detail_id FROM code_detail cd JOIN code_category cc ON cc.category_id = cd.category_id
                WHERE cc.category_group = 'COST_CATEGORY' AND cc.category_code = 'COST_CATEGORY'
                  AND cd.detail_code = :c"""
        ),
        {"c": rules.cost_detail_code(ownership_type)},
    ).first()
    if row is None:  # a seed (DDL 18) problem, not a client error
        raise RuntimeError(f"cost detail code for {ownership_type} is missing in the COST_CATEGORY seed")
    return uuid.UUID(str(row.detail_id))


def _insert_cost_log(
    conn: Connection, *, crop_cycle_id: str, ownership_type: str, amount: Decimal, usage_id: uuid.UUID, incurred: date
) -> uuid.UUID:
    """Direct cost row of a usage (ADR-0012 DIRECT, ADR-0110 MANAGEMENT basis, source link for ADR-0054 cascade)."""
    cid = conn.execute(
        text(
            """INSERT INTO cost_log (crop_cycle_id, cost_category, cost_detail_code_id, cost_origin, amount,
                                     source_table, source_id, incurred_date, recognition_basis)
               VALUES (:c, 'EQUIPMENT', :d, 'DIRECT', :a, 'equipment_usage', :u, :i, 'MANAGEMENT')
               RETURNING cost_log_id"""
        ),
        {"c": crop_cycle_id, "d": _cost_detail_id(conn, ownership_type), "a": amount, "u": usage_id, "i": incurred},
    ).scalar_one()
    return uuid.UUID(str(cid))


def _sync_cost_log(conn: Connection, usage_id: uuid.UUID, ownership_type: str, amount: Decimal) -> None:
    conn.execute(
        text(
            """UPDATE cost_log SET amount = :a, cost_detail_code_id = :d, updated_at = now()
                WHERE source_table = 'equipment_usage' AND source_id = :i AND cancelled_at IS NULL"""
        ),
        {"a": amount, "d": _cost_detail_id(conn, ownership_type), "i": usage_id},
    )


def _lock_live_log(conn: Connection, scope: LogScope) -> None:
    row = conn.execute(
        text("SELECT cancelled_at FROM work_log WHERE work_log_id = :l FOR UPDATE"), {"l": scope.work_log_id}
    ).first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    if row.cancelled_at is not None:
        raise AppError(INVALID_STATE_TRANSITION, "취소된 작업일지에는 장비 사용을 기록하거나 정정할 수 없습니다.")


# ---- create (FR-EQUIP-01, FR-EQUIP-05, FR-EQUIP-06) -----------------------------------------------------------------

def _raise_state(errors: list[tuple[str, str, str]]) -> None:
    if errors:
        raise AppError(
            VALIDATION_FAILED, errors[0][2], field_errors=[FieldError(f, c, m) for f, c, m in errors]
        )


def _resolve_code(conn: Connection, raw: str | None) -> tuple[uuid.UUID, str]:
    """The EQUIPMENT_TYPE detail (a code with a parent class) and its name: missing/foreign = 422, not a UUID = 400."""

    def unprocessable(msg: str) -> AppError:
        return AppError(
            UNPROCESSABLE, msg, field_errors=[FieldError("equipment_code_id", "invalid_code", msg)]
        )

    if raw is None:
        raise unprocessable("장비 코드(equipment_code_id)는 필수입니다")
    try:
        key = uuid.UUID(raw)
    except ValueError:
        raise _bad("equipment_code_id", "invalid_uuid", "UUID 형식이 아닙니다") from None
    row = conn.execute(
        text(
            """SELECT cd.detail_id, cd.detail_name FROM code_detail cd
                 JOIN code_category cc ON cc.category_id = cd.category_id
                WHERE cd.detail_id = :d AND cc.category_group = 'EQUIPMENT_TYPE' AND cd.parent_detail_id IS NOT NULL
                  AND cd.is_active"""
        ),
        {"d": key},
    ).first()
    if row is None:
        raise unprocessable("장비 코드는 장비 유형(EQUIPMENT_TYPE)의 상세코드여야 합니다")
    return uuid.UUID(str(row.detail_id)), row.detail_name


def create_equipment_usage(
    conn: Connection, ctx: AuthzContext, work_log_id: uuid.UUID | str, body: schemas.EquipmentCreate
) -> dict[str, Any]:
    """Public: add a usage to a work log with its direct cost row (one unit of work). ``ctx`` must hold
    EQUIPMENT_CREATE for the log's account (the gate does that); log access is checked again. Closed month (by the
    work date) or season is 409."""
    reject_money_input(ctx, body.model_fields_set)  # ADR-0176 section 2
    scope = ensure_log_access(conn, ctx, work_log_id)
    farm = _farm(scope)
    _lock_live_log(conn, scope)
    _raise_state(rules.check_state(body.usage_hours, body.usage_area_m2, body.rate_basis, body.unit_rate_amount))
    code_id, name = _resolve_code(conn, body.equipment_code_id)
    close_guard.assert_open(conn, farm, year_month=scope.log_date, crop_cycle_id=scope.crop_cycle_id)
    total = rules.compute_total(body.rate_basis, body.usage_hours, body.usage_area_m2, body.unit_rate_amount)
    with conn.begin_nested():
        uid = uuid.UUID(str(conn.execute(
            text(
                """INSERT INTO equipment_usage (work_log_id, equipment_name, equipment_code_id, ownership_type,
                                                usage_hours, usage_area_m2, rate_basis, unit_rate_amount,
                                                total_cost_amount)
                   VALUES (:w, :n, :c, :o, :h, :a, :b, :r, :t) RETURNING equipment_usage_id"""
            ),
            {"w": scope.work_log_id, "n": name, "c": code_id, "o": body.ownership_type, "h": body.usage_hours,
             "a": body.usage_area_m2, "b": body.rate_basis, "r": body.unit_rate_amount, "t": total},
        ).scalar_one()))
        _insert_cost_log(
            conn, crop_cycle_id=scope.crop_cycle_id, ownership_type=body.ownership_type,
            amount=rules.cost_amount(total), usage_id=uid, incurred=scope.log_date,
        )
        after = _snapshot(conn, uid)
        if body.extra_data is not None and body.extra_data.unit_label:
            after["extra_data"] = {"unit_label": body.extra_data.unit_label}
        audit.record(conn, "equipment_usage", uid, "CREATE", None, after, None, ctx.user_id, actor_role(ctx))
    out = get_equipment_usage(conn, uid)
    out["warnings"] = _rate_warning(body.unit_rate_amount)
    return out


# ---- correction (FR-EQUIP-07) ---------------------------------------------------------------------------------------

def _apply(
    conn: Connection, usage: dict[str, Any], *, ownership: str, hours: Decimal | None, area: Decimal | None,
    basis: str | None, rate: Decimal | None, kind: str, reason: str, actor: uuid.UUID, role: str | None,
    audit_action: str,
) -> None:
    """Write the corrected values and cascade them to the cost row (no commit)."""
    uid = uuid.UUID(str(usage["equipment_usage_id"]))
    before = _snapshot(conn, uid)
    total: Decimal | None = _ZERO
    if kind == "CANCEL":
        hours, area = _ZERO, _ZERO
    else:
        total = rules.compute_total(basis, hours, area, rate)
    conn.execute(
        text(
            """UPDATE equipment_usage SET ownership_type = :o, usage_hours = :h, usage_area_m2 = :a, rate_basis = :b,
                      unit_rate_amount = :r, total_cost_amount = :t, updated_at = now()
                WHERE equipment_usage_id = :i"""
        ),
        {"o": ownership, "h": hours, "a": area, "b": basis, "r": rate, "t": total, "i": uid},
    )
    _sync_cost_log(conn, uid, ownership, rules.cost_amount(total))
    if kind == "CANCEL":  # ADR-0057: the cost row leaves every aggregate (its amount is 0 as well)
        cost_id = conn.execute(
            text(
                """SELECT cost_log_id FROM cost_log WHERE source_table = 'equipment_usage' AND source_id = :i
                      AND cancelled_at IS NULL"""
            ),
            {"i": uid},
        ).scalar()
        if cost_id is not None:
            cancel.cancel_with_columns(
                conn, "cost_log", "cost_log_id", uuid.UUID(str(cost_id)), reason=reason, actor_user=actor,
                actor_role=role,
            )
    audit.record(conn, "equipment_usage", uid, audit_action, before, _snapshot(conn, uid), reason, actor, role)


def update_equipment_usage(
    conn: Connection, ctx: AuthzContext, usage_id: uuid.UUID | str, patch: schemas.EquipmentPatch
) -> dict[str, Any]:
    """Public: correct a usage before the close; the cost row follows in the same unit of work. Hours and area both 0
    is the cancel correction (the row stays). ``ctx`` must hold EQUIPMENT_CREATE for the account."""
    given = patch.model_fields_set
    reject_money_input(ctx, given)  # ADR-0176 section 2
    if "ownership_type" in given and patch.ownership_type is None:
        raise _bad("ownership_type", "null_not_allowed", "ownership_type 은(는) null 로 지울 수 없습니다")
    fields = {"ownership_type", "usage_hours", "usage_area_m2", "rate_basis", "unit_rate_amount"}
    if not given & fields:
        raise _bad("usage_hours", "nothing_to_change", "수정할 값이 없습니다")
    uid = _uuid(usage_id)
    scope = get_equipment_usage_scope(conn, uid)
    scope = ensure_log_access(conn, ctx, scope.work_log_id)
    farm = _farm(scope)
    if farm in ctx.restricted_farm_ids and (scope.user_id is None or scope.user_id != ctx.user_id):
        raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다")  # FIELD_WORKER: own work log only
    _lock_live_log(conn, scope)
    close_guard.assert_open(conn, farm, year_month=scope.log_date, crop_cycle_id=scope.crop_cycle_id)
    usage = _fetch(conn, uid, lock=True)
    if patch.expected_updated_at is not None:
        concurrency.assert_unmodified(conn, "equipment_usage", "equipment_usage_id", uid, patch.expected_updated_at)
    cur = (usage["usage_hours"], usage["usage_area_m2"])
    ownership = patch.ownership_type if "ownership_type" in given and patch.ownership_type else usage["ownership_type"]
    hours = patch.usage_hours if "usage_hours" in given else usage["usage_hours"]
    area = patch.usage_area_m2 if "usage_area_m2" in given else usage["usage_area_m2"]
    basis = patch.rate_basis if "rate_basis" in given else usage["rate_basis"]
    rate = patch.unit_rate_amount if "unit_rate_amount" in given else usage["unit_rate_amount"]
    try:
        kind = rules.correction_kind(cur, (hours, area))
    except rules.AlreadyCancelled:
        raise AppError(
            INVALID_STATE_TRANSITION, "사용량 0으로 정정된 행은 다시 고칠 수 없습니다. 올바른 행을 새로 추가하세요."
        ) from None
    if kind == "CANCEL":
        explicit_zero = (patch.usage_hours == 0 and "usage_hours" in given) or (
            patch.usage_area_m2 == 0 and "usage_area_m2" in given
        )
        if not explicit_zero:
            raise _bad("usage_hours", "use_zero", "기록을 취소하려면 사용시간·작업면적을 0으로 정정하세요")
    else:
        _raise_state(rules.check_state(hours, area, basis, rate))
    with conn.begin_nested():
        _apply(
            conn, usage, ownership=ownership, hours=hours, area=area, basis=basis, rate=rate, kind=kind,
            reason=patch.reason, actor=ctx.user_id, role=actor_role(ctx), audit_action="UPDATE",
        )
    out = get_equipment_usage(conn, uid)
    if kind != "CANCEL":
        out["warnings"] = _rate_warning(rate)
    return out


def cancel_equipment_for_work_log(
    conn: Connection, work_log_id: uuid.UUID | str, reason: str, actor_user: uuid.UUID, *, actor_role: str | None = None
) -> list[dict[str, Any]]:
    """Public (WO-209 calls it when a work log is cancelled): correct every live usage of the log to zero hours and
    area with its cost row cancelled, audited as ``CANCEL``. Rows already at 0 are left alone. No permission and no
    close check here: the caller has judged both for the work log. Returns the cancelled rows."""
    why = (reason or "").strip()
    if not why:
        raise _bad("reason", "required", "사유(reason)는 필수입니다")
    scope = get_work_log_scope(conn, work_log_id)
    ids = [
        uuid.UUID(str(r.equipment_usage_id))
        for r in conn.execute(
            text(
                """SELECT equipment_usage_id FROM equipment_usage WHERE work_log_id = :w
                      AND NOT ((usage_hours IS NULL OR usage_hours = 0)
                               AND (usage_area_m2 IS NULL OR usage_area_m2 = 0))
                    ORDER BY created_at, equipment_usage_id"""
            ),
            {"w": scope.work_log_id},
        )
    ]
    done: list[dict[str, Any]] = []
    with conn.begin_nested():
        for uid in ids:
            usage = _fetch(conn, uid, lock=True)
            _apply(
                conn, usage, ownership=usage["ownership_type"], hours=_ZERO, area=_ZERO, basis=usage["rate_basis"],
                rate=usage["unit_rate_amount"], kind="CANCEL", reason=why, actor=actor_user, role=actor_role,
                audit_action="CANCEL",
            )
            done.append(get_equipment_usage(conn, uid))
    return done


# ---- summary (FR-EQUIP-02) ------------------------------------------------------------------------------------------

_OWNERSHIP_ORDER = {"OWNED": 0, "RENTED": 1}
_BASIS_ORDER = {"HOUR": 0, "AREA": 1, "FLAT": 2, None: 3}


def _group(facts: list[rules.UsageFact]) -> dict[str, Any]:
    t = rules.summarize(facts)
    return {
        "usage_count": t.live_count, "usage_hours": float(t.usage_hours), "usage_area_m2": float(t.usage_area_m2),
        "total_cost_amount": float(t.cost),
    }


def cost_summary_of_cycle(
    conn: Connection, ctx: AuthzContext, crop_cycle_id: str
) -> dict[str, Any]:
    """Public: equipment totals of one cycle (live usages of live work logs), by ownership, basis and equipment."""
    ensure_cycle_access(conn, ctx, crop_cycle_id)
    rows = conn.execute(
        text(
            """SELECT eu.ownership_type, eu.rate_basis, eu.usage_hours, eu.usage_area_m2, eu.total_cost_amount,
                      eu.equipment_code_id, eu.equipment_name, cd.detail_code
                 FROM equipment_usage eu JOIN work_log wl ON wl.work_log_id = eu.work_log_id
                 LEFT JOIN code_detail cd ON cd.detail_id = eu.equipment_code_id
                WHERE wl.crop_cycle_id = :c AND wl.cancelled_at IS NULL"""
        ),
        {"c": crop_cycle_id},
    ).all()
    facts = [
        rules.UsageFact(r.ownership_type, r.rate_basis, r.usage_hours, r.usage_area_m2, r.total_cost_amount,
                        r.detail_code, r.equipment_name)
        for r in rows
    ]
    ids = {r.detail_code: r.equipment_code_id for r in rows}
    live = [f for f in facts if not rules.is_cancelled(f.usage_hours, f.usage_area_m2)]
    by_own = [
        {"ownership_type": k, **_group([f for f in live if f.ownership_type == k])}
        for k in sorted({f.ownership_type for f in live}, key=lambda k: _OWNERSHIP_ORDER.get(k, 9))
    ]
    by_basis = [
        {"rate_basis": k, **_group([f for f in live if f.rate_basis == k])}
        for k in sorted({f.rate_basis for f in live}, key=lambda k: _BASIS_ORDER[k])
    ]
    codes = sorted({f.equipment_code for f in live}, key=lambda k: (k is None, k or ""))
    by_eq = []
    for k in codes:
        sub = [f for f in live if f.equipment_code == k]
        by_eq.append({
            "equipment_code_id": None if ids.get(k) is None else str(ids[k]), "equipment_code": k,
            "equipment_name": sub[0].equipment_name, **_group(sub),
        })
    return {"crop_cycle_id": crop_cycle_id, "totals": _group(live), "by_ownership": by_own,
            "by_rate_basis": by_basis, "by_equipment": by_eq}
