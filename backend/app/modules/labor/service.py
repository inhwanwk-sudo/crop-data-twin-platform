"""Labor usage and standard daily rate logic (FR-LABOR-01..07; ADR-0005/0012/0054/0057/0067/0098/0110, BMD-0013).

One usage = one ``labor_usage`` row carrying BOTH figures (``cash_cost_amount`` and ``management_cost_amount``, stored,
never derived from each other at read time) + its direct ``cost_log`` rows, all written (and corrected) in the caller's
transaction. The service never commits: the router commits once. Work logs are reached only through the public functions
of ``app.modules.work_log`` and cycles through ``app.modules.crop_cycle`` (PD-33).

Assumptions (RESULT-WO-207 section 5, auto-approved conservative defaults):
* A1 Cost rows (WO-207b, ADR-0110 section 3 as written). One usage = ONE ``cost_log`` row, always
  ``recognition_basis='MANAGEMENT'`` with the management amount, for paid, unpaid and contract usages alike. Items that
  count on both bases are not stored per basis; the cash basis is judged by the inclusion table (ADR-0098) from the
  stored ``labor_usage.cash_cost_amount``. Summing ``cost_log`` therefore counts a usage once.
* A2 Rate. ``unit_rate_amount`` is the rate that was applied: the given one, else the standard rate of the usage's type
  in force on the work date (``labor_rate_standard``, the account's own rows only), frozen on the row (ADR-0067 sec. 5).
  No rate -> amounts 0 and the warning ``UNIT_RATE_MISSING``; the row and its cost rows still exist (like material A4).
* A3 Days win over hours (ADR-0067 sec. 4); hours alone are converted with ``farm_business.labor_hours_per_day``
  (default
  8 when NULL) and the converted days are stored unrounded; money is rounded half up to 2 places.
* A4 ``CONTRACTED`` is always ``JOB`` (the contract amount); ``SELF``/``FAMILY`` are always ``DAY``; ``HIRED`` may be
  either.
* A5 Zero days (or zero hours without days) is the cancel correction: hours and days stay 0, both figures 0, the live
  cost
  rows are zeroed and cancelled (ADR-0057). A zeroed row is final (409): add the right row instead.
* A6 A correction keeps the stored rate; it re-reads the standard rate only when the labor type or pay basis changes, or
  ``unit_rate_amount`` is sent as null. Hours alone in a correction are converted with the setting of that moment.
* A7 FIELD_WORKER may add labor to any log of a cycle assigned to him (ADR-0168) but corrects only labor of a log he
  wrote.
* A8 ``worker_id`` must be an active member of the log's account.
* A9 Standard rates are not close-period data (no work date), so no ``close_guard`` there.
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
    CONFLICT,
    INVALID_STATE_TRANSITION,
    NOT_FOUND,
    PERMISSION_DENIED,
    VALIDATION_FAILED,
    AppError,
    FieldError,
)
from app.core.permissions import AuthzContext
from app.core.sensitive import must_hide_sensitive
from app.modules.crop_cycle import get_cycle_scope
from app.modules.labor import rules, schemas
from app.modules.work_log import LogScope, ensure_log_access, get_work_log_scope, reject_money_input

_ZERO = Decimal(0)
_ROLE_ORDER = (
    "FARM_OWNER",
    "FARM_MANAGER",
    "FIELD_WORKER",
    "ACCOUNT_MANAGER",
    "SALES_MANAGER",
    "CONSULTANT",
    "SYS_ADMIN",
)
_BASES = ("CASH", "MANAGEMENT")


def _bad(field: str, code: str, message: str) -> AppError:
    return AppError(VALIDATION_FAILED, message, field_errors=[FieldError(field, code, message)])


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
        conn.execute(text("SELECT 1 FROM labor_usage WHERE labor_usage_id = :u FOR UPDATE"), {"u": usage_id})
    r = conn.execute(text("SELECT * FROM labor_usage WHERE labor_usage_id = :u"), {"u": usage_id}).mappings().first()
    if r is None:
        raise AppError(NOT_FOUND, "resource not found")
    return dict(r)


def _live_costs(conn: Connection, usage_ids: list[str]) -> dict[str, dict[str, tuple[uuid.UUID, Decimal]]]:
    """usage id -> basis -> (cost_log id, amount) of the live (not cancelled) cost rows."""
    out: dict[str, dict[str, tuple[uuid.UUID, Decimal]]] = {}
    for r in conn.execute(
        text(
            """SELECT cost_log_id, source_id, recognition_basis, amount FROM cost_log
                WHERE source_table = 'labor_usage' AND source_id = ANY(CAST(:i AS uuid[])) AND cancelled_at IS NULL"""
        ),
        {"i": usage_ids},
    ):
        out.setdefault(str(r.source_id), {})[r.recognition_basis] = (r.cost_log_id, r.amount)
    return out


def _present(conn: Connection, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not rows:
        return []
    costs = _live_costs(conn, [str(r["labor_usage_id"]) for r in rows])
    out = []
    for r in rows:
        c = costs.get(str(r["labor_usage_id"]), {})
        out.append(
            {
                k: audit.to_jsonable(v)
                for k, v in {
                    "labor_usage_id": r["labor_usage_id"],
                    "work_log_id": r["work_log_id"],
                    "worker_id": r["worker_id"],
                    "labor_type": r["labor_type"],
                    "pay_basis": r["pay_basis"] or "DAY",
                    "paid_yn": r["paid_yn"],
                    "work_hours": r["work_hours"],
                    "work_days": r["work_days"],
                    "unit_rate_amount": r["unit_rate_amount"],
                    "cash_cost_amount": r["cash_cost_amount"],
                    "management_cost_amount": r["management_cost_amount"],
                    "is_cancelled": rules.is_cancelled(r["work_days"]),
                    "cost_log_ids": [c[b][0] for b in _BASES if b in c],
                    "cost_cash_amount": c["CASH"][1] if "CASH" in c else None,
                    "cost_management_amount": c["MANAGEMENT"][1] if "MANAGEMENT" in c else None,
                    "created_at": r["created_at"],
                    "updated_at": r["updated_at"],
                    "warnings": [],
                }.items()
            }
        )
    return out


def get_labor_usage(conn: Connection, usage_id: uuid.UUID | str) -> dict[str, Any]:
    """Public: one usage as an API-shaped dict (JSON-safe, cancelled rows included). 404 when unknown."""
    return _present(conn, [_fetch(conn, _uuid(usage_id))])[0]


def list_labor_of_work_log(conn: Connection, work_log_id: uuid.UUID | str) -> list[dict[str, Any]]:
    """Public: every usage of a work log, oldest first, cancelled (zero) rows included with ``is_cancelled``."""
    rows = conn.execute(
        text("SELECT * FROM labor_usage WHERE work_log_id = :w ORDER BY created_at, labor_usage_id"),
        {"w": _uuid(work_log_id)},
    ).mappings()
    return _present(conn, [dict(r) for r in rows])


def get_labor_usage_scope(conn: Connection, usage_id: uuid.UUID | str) -> LogScope:
    """Public: the ``LogScope`` of the work log a usage belongs to (what a gate needs). 404 when unknown."""
    row = conn.execute(
        text("SELECT work_log_id FROM labor_usage WHERE labor_usage_id = :u"), {"u": _uuid(usage_id)}
    ).first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    return get_work_log_scope(conn, row.work_log_id)


def _snapshot(conn: Connection, usage_id: uuid.UUID) -> dict[str, Any]:
    """The audit image of a usage: its row, and the live cost figures it drives."""
    p = _present(conn, [_fetch(conn, usage_id)])[0]
    keys = (
        "labor_usage_id",
        "work_log_id",
        "worker_id",
        "labor_type",
        "pay_basis",
        "paid_yn",
        "work_hours",
        "work_days",
        "unit_rate_amount",
        "cash_cost_amount",
        "management_cost_amount",
        "cost_log_ids",
        "cost_cash_amount",
        "cost_management_amount",
        "updated_at",
    )
    return {k: p[k] for k in keys}


# ---- rates ----------------------------------------------------------------------------------------------------------


def _spans(conn: Connection, farm: uuid.UUID, labor_type: str) -> list[rules.RateSpan]:
    return [
        rules.RateSpan(r.labor_rate_id, r.effective_start_date, r.effective_end_date)
        for r in conn.execute(
            text(
                """SELECT labor_rate_id, effective_start_date, effective_end_date FROM labor_rate_standard
                    WHERE farm_business_id = :f AND labor_type = :t"""
            ),
            {"f": farm, "t": labor_type},
        )
    ]


def effective_standard_rate(
    conn: Connection, farm_business_id: uuid.UUID, labor_type: str, day: date
) -> Decimal | None:
    """Public: the standard daily rate of the account's own rows in force on ``day``; ``None`` for CONTRACTED (no
    standard rate, ADR-0067), another account's rows, or no version covering the day."""
    if labor_type not in rules.STANDARD_RATE_TYPES:
        return None
    span = rules.rate_on(_spans(conn, farm_business_id, labor_type), day)
    if span is None:
        return None
    value = conn.execute(
        text("SELECT standard_daily_rate FROM labor_rate_standard WHERE labor_rate_id = :r"), {"r": span.rate_id}
    ).scalar()
    return None if value is None else Decimal(value)


def _resolve_rate(
    conn: Connection, farm: uuid.UUID, labor_type: str, basis: str, explicit: Decimal | None, day: date
) -> Decimal | None:
    if explicit is not None:
        return explicit
    if rules.uses_standard_rate(labor_type, basis):
        return effective_standard_rate(conn, farm, labor_type, day)
    return None


def _hours_per_day(conn: Connection, farm: uuid.UUID) -> Decimal:
    value = conn.execute(
        text("SELECT labor_hours_per_day FROM farm_business WHERE farm_business_id = :f"), {"f": farm}
    ).scalar()
    return rules.DEFAULT_HOURS_PER_DAY if value is None else Decimal(value)


def _rate_warning(rate: Decimal | None, basis: str) -> list[dict[str, Any]]:
    if rate is not None:
        return []
    msg = (
        "도급 금액이 없어 인건비가 0으로 기록되었습니다."
        if basis == "JOB"
        else "적용할 단가가 없어 인건비가 0으로 기록되었습니다. 표준일당을 등록하거나 단가를 입력하세요."
    )
    return [{"code": "UNIT_RATE_MISSING", "message": msg}]


# ---- cost rows ------------------------------------------------------------------------------------------------------


def _cost_detail_id(conn: Connection) -> uuid.UUID:
    row = conn.execute(
        text(
            """SELECT cd.detail_id FROM code_detail cd JOIN code_category cc ON cc.category_id = cd.category_id
                WHERE cc.category_group = 'COST_CATEGORY' AND cc.category_code = 'COST_CATEGORY'
                  AND cd.detail_code = 'LABOR_COST'"""
        )
    ).first()
    if row is None:  # a seed (DDL 18) problem, not a client error
        raise RuntimeError("cost detail code LABOR_COST is missing in the COST_CATEGORY seed")
    return uuid.UUID(str(row.detail_id))


def _sync_cost_rows(
    conn: Connection,
    *,
    usage_id: uuid.UUID,
    crop_cycle_id: str,
    incurred: date,
    want: dict[str, Decimal | None],
    reason: str | None,
    actor: uuid.UUID,
    role: str | None,
) -> None:
    """Bring the live cost rows of a usage to ``want`` (basis -> amount, ``None`` = no row on that basis). A row that
    must go is zeroed and cancelled (ADR-0057, never deleted); a missing one is inserted. Same unit of work."""
    live = {
        r.recognition_basis: r.cost_log_id
        for r in conn.execute(
            text(
                """SELECT cost_log_id, recognition_basis FROM cost_log
                    WHERE source_table = 'labor_usage' AND source_id = :i AND cancelled_at IS NULL FOR UPDATE"""
            ),
            {"i": usage_id},
        )
    }
    for basis in _BASES:
        amount = want.get(basis)
        existing = live.get(basis)
        if amount is None:
            if existing is not None:
                conn.execute(
                    text("UPDATE cost_log SET amount = 0, updated_at = now() WHERE cost_log_id = :c"), {"c": existing}
                )
                cancel.cancel_with_columns(
                    conn,
                    "cost_log",
                    "cost_log_id",
                    uuid.UUID(str(existing)),
                    reason=reason,
                    actor_user=actor,
                    actor_role=role,
                )
        elif existing is not None:
            conn.execute(
                text("UPDATE cost_log SET amount = :a, incurred_date = :d, updated_at = now() WHERE cost_log_id = :c"),
                {"a": amount, "d": incurred, "c": existing},
            )
        else:
            conn.execute(
                text(
                    """INSERT INTO cost_log (crop_cycle_id, cost_category, cost_detail_code_id, cost_origin, amount,
                                             source_table, source_id, incurred_date, recognition_basis)
                       VALUES (:c, 'LABOR', :d, 'DIRECT', :a, 'labor_usage', :u, :i, :b)"""
                ),
                {"c": crop_cycle_id, "d": _cost_detail_id(conn), "a": amount, "u": usage_id, "i": incurred, "b": basis},
            )


def _cost_targets(amounts: rules.Amounts) -> dict[str, Decimal | None]:
    """ADR-0110 section 3: a single MANAGEMENT row per usage; no CASH row (a leftover one is cancelled by the sync)."""
    return {"CASH": None, "MANAGEMENT": amounts.management}


# ---- create (FR-LABOR-01, FR-LABOR-03, FR-LABOR-07) -----------------------------------------------------------------


def _lock_live_log(conn: Connection, scope: LogScope) -> None:
    row = conn.execute(
        text("SELECT cancelled_at FROM work_log WHERE work_log_id = :l FOR UPDATE"), {"l": scope.work_log_id}
    ).first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    if row.cancelled_at is not None:
        raise AppError(INVALID_STATE_TRANSITION, "취소된 작업일지에는 인력 투입을 기록하거나 정정할 수 없습니다.")


def _check_worker(conn: Connection, farm: uuid.UUID, worker_id: uuid.UUID | None) -> None:
    if worker_id is None:
        return
    ok = conn.execute(
        text("""SELECT 1 FROM user_farm_business WHERE user_id = :w AND farm_business_id = :f AND status = 'ACTIVE'"""),
        {"w": worker_id, "f": farm},
    ).first()
    if ok is None:
        raise _bad("worker_id", "invalid_reference", "같은 영농경영계정에 소속된 작업자가 아닙니다")


def create_labor_usage(
    conn: Connection, ctx: AuthzContext, work_log_id: uuid.UUID | str, body: schemas.LaborCreate
) -> dict[str, Any]:
    """Public: add a labor usage to a work log with both cost figures and the direct cost rows (one unit of work).

    ``ctx`` must hold LABOR_CREATE for the log's account (the route gate does that); access to the log is checked here
    again (account + ASSIGNED_FIELDS, unknown id = 403). Closed month (by the work date) or season is 409.
    """
    reject_money_input(ctx, body.model_fields_set)  # ADR-0176 section 2
    if body.worker_id is not None and must_hide_sensitive(ctx.sensitive_roles) and body.worker_id != ctx.user_id:
        raise AppError(
            PERMISSION_DENIED, "현장 작업자는 본인만 작업자로 지정할 수 있습니다.",
            field_errors=[FieldError("worker_id", "not_yourself", "본인만 지정할 수 있습니다")],
        )
    scope = ensure_log_access(conn, ctx, work_log_id)
    farm = _farm(scope)
    _lock_live_log(conn, scope)
    if body.work_hours is None and body.work_days is None:
        raise _bad("work_days", "required", "작업시간(work_hours) 또는 작업일수(work_days) 중 하나는 필요합니다")
    try:
        basis = rules.normalize_pay_basis(body.labor_type, body.pay_basis)
    except rules.LaborRuleError as exc:
        raise _bad(exc.field, "invalid_combination", exc.message) from None
    _check_worker(conn, farm, body.worker_id)
    close_guard.assert_open(conn, farm, year_month=scope.log_date, crop_cycle_id=scope.crop_cycle_id)
    days = rules.resolve_days(body.work_hours, body.work_days, _hours_per_day(conn, farm))
    rate = _resolve_rate(conn, farm, body.labor_type, basis, body.unit_rate_amount, scope.log_date)
    amounts = rules.compute_amounts(basis, body.paid_yn, days, rate)
    role = actor_role(ctx)
    with conn.begin_nested():
        uid = uuid.UUID(
            str(
                conn.execute(
                    text(
                        """INSERT INTO labor_usage (work_log_id, worker_id, labor_type, pay_basis, paid_yn, work_hours,
                                                    work_days,
                                            unit_rate_amount, cash_cost_amount, management_cost_amount)
                   VALUES (:w, :wk, :t, :b, :p, :h, :d, :r, :c, :m) RETURNING labor_usage_id"""
                    ),
                    {
                        "w": scope.work_log_id,
                        "wk": body.worker_id,
                        "t": body.labor_type,
                        "b": basis,
                        "p": body.paid_yn,
                        "h": body.work_hours,
                        "d": days,
                        "r": rate,
                        "c": amounts.cash,
                        "m": amounts.management,
                    },
                ).scalar_one()
            )
        )
        _sync_cost_rows(
            conn,
            usage_id=uid,
            crop_cycle_id=scope.crop_cycle_id,
            incurred=scope.log_date,
            want=_cost_targets(amounts),
            reason=None,
            actor=ctx.user_id,
            role=role,
        )
        audit.record(conn, "labor_usage", uid, "CREATE", None, _snapshot(conn, uid), None, ctx.user_id, role)
    out = get_labor_usage(conn, uid)
    out["warnings"] = _rate_warning(rate, basis)
    return out


# ---- correction (FR-LABOR-05) ---------------------------------------------------------------------------------------


def _pay_basis_for(labor_type: str, given: str | None, stored: str) -> str:
    """The basis after a correction: an explicit one must fit the type; a stored one is kept while it fits, else the
    default of the new type."""
    try:
        return rules.normalize_pay_basis(labor_type, given if given is not None else stored)
    except rules.LaborRuleError as exc:
        if given is not None:
            raise _bad(exc.field, "invalid_combination", exc.message) from None
        return rules.normalize_pay_basis(labor_type, None)


def _apply(
    conn: Connection,
    usage: dict[str, Any],
    scope: LogScope,
    *,
    values: dict[str, Any],
    kind: str,
    reason: str,
    actor: uuid.UUID,
    role: str | None,
    audit_action: str,
) -> None:
    """Write corrected values to the usage and cascade them to its cost rows (no commit)."""
    uid = uuid.UUID(str(usage["labor_usage_id"]))
    before = _snapshot(conn, uid)
    conn.execute(
        text(
            """UPDATE labor_usage SET labor_type = :labor_type, pay_basis = :pay_basis, paid_yn = :paid_yn,
                      work_hours = :work_hours, work_days = :work_days, unit_rate_amount = :unit_rate_amount,
                      cash_cost_amount = :cash, management_cost_amount = :mgmt, updated_at = now()
                WHERE labor_usage_id = :i"""
        ),
        {
            **{
                k: values[k]
                for k in ("labor_type", "pay_basis", "paid_yn", "work_hours", "work_days", "unit_rate_amount")
            },
            "cash": values["cash"],
            "mgmt": values["mgmt"],
            "i": uid,
        },
    )
    if kind == "CANCEL":
        want: dict[str, Decimal | None] = {"CASH": None, "MANAGEMENT": None}
    else:
        want = _cost_targets(rules.Amounts(values["cash"], values["mgmt"]))
    _sync_cost_rows(
        conn,
        usage_id=uid,
        crop_cycle_id=scope.crop_cycle_id,
        incurred=scope.log_date,
        want=want,
        reason=reason,
        actor=actor,
        role=role,
    )
    audit.record(conn, "labor_usage", uid, audit_action, before, _snapshot(conn, uid), reason, actor, role)


def _cancel_values(usage: dict[str, Any]) -> dict[str, Any]:
    return {
        "labor_type": usage["labor_type"],
        "pay_basis": usage["pay_basis"] or "DAY",
        "paid_yn": usage["paid_yn"],
        "work_hours": _ZERO,
        "work_days": _ZERO,
        "unit_rate_amount": usage["unit_rate_amount"],
        "cash": _ZERO,
        "mgmt": _ZERO,
    }


def update_labor_usage(
    conn: Connection, ctx: AuthzContext, usage_id: uuid.UUID | str, patch: schemas.LaborPatch
) -> dict[str, Any]:
    """Public: correct type / paid flag / hours / days / rate of a usage before the close; both figures and the cost
    rows
    follow in the same unit of work. Days (or hours) 0 is the cancel correction (the row stays). ``ctx`` must hold
    LABOR_CREATE for the account."""
    given = patch.model_fields_set
    reject_money_input(ctx, given)  # ADR-0176 section 2
    for name in ("labor_type", "paid_yn", "pay_basis", "work_hours", "work_days"):
        if name in given and getattr(patch, name) is None:
            raise _bad(name, "null_not_allowed", f"{name} 은(는) null 로 지울 수 없습니다")
    fields = {"labor_type", "paid_yn", "work_hours", "work_days", "unit_rate_amount", "pay_basis"}
    if not given & fields:
        raise _bad(
            "work_days",
            "nothing_to_change",
            "수정할 값(labor_type, paid_yn, work_hours, work_days, unit_rate_amount, pay_basis)이 없습니다",
        )
    if (
        "work_hours" in given
        and "work_days" in given
        and patch.work_hours == 0
        and patch.work_days
        and patch.work_days > 0
    ):
        raise _bad("work_hours", "contradiction", "작업시간 0과 작업일수 양수는 함께 보낼 수 없습니다")
    uid = _uuid(usage_id)
    scope = get_labor_usage_scope(conn, uid)
    scope = ensure_log_access(conn, ctx, scope.work_log_id)
    farm = _farm(scope)
    if farm in ctx.restricted_farm_ids and (scope.user_id is None or scope.user_id != ctx.user_id):
        raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다")  # FIELD_WORKER: own work log only (A7)
    _lock_live_log(conn, scope)
    close_guard.assert_open(conn, farm, year_month=scope.log_date, crop_cycle_id=scope.crop_cycle_id)
    usage = _fetch(conn, uid, lock=True)
    if patch.expected_updated_at is not None:
        concurrency.assert_unmodified(conn, "labor_usage", "labor_usage_id", uid, patch.expected_updated_at)
    if rules.is_cancelled(usage["work_days"]):
        raise AppError(
            INVALID_STATE_TRANSITION, "작업일수 0으로 정정된 행은 다시 고칠 수 없습니다. 올바른 행을 새로 추가하세요."
        )
    role = actor_role(ctx)
    hours_in = patch.work_hours if "work_hours" in given else None
    days_in = patch.work_days if "work_days" in given else None
    if rules.is_cancel_request(hours_in, days_in):
        with conn.begin_nested():
            _apply(
                conn,
                usage,
                scope,
                values=_cancel_values(usage),
                kind="CANCEL",
                reason=patch.reason,
                actor=ctx.user_id,
                role=role,
                audit_action="CANCEL",
            )
        return get_labor_usage(conn, uid)
    if (
        hours_in is not None and hours_in == 0
    ):  # hours 0 with days above 0 was rejected above; hours 0 alone is a cancel
        raise _bad("work_hours", "invalid_value", "작업시간은 0보다 커야 합니다")
    labor_type = patch.labor_type if "labor_type" in given and patch.labor_type else usage["labor_type"]
    paid = patch.paid_yn if "paid_yn" in given and patch.paid_yn is not None else usage["paid_yn"]
    stored_basis = usage["pay_basis"] or "DAY"
    basis = _pay_basis_for(labor_type, patch.pay_basis if "pay_basis" in given else None, stored_basis)
    if "work_days" in given:
        days = patch.work_days
        hours = patch.work_hours if "work_hours" in given else usage["work_hours"]
    elif "work_hours" in given:
        hours = patch.work_hours
        days = rules.resolve_days(hours, None, _hours_per_day(conn, farm))
    else:
        hours, days = usage["work_hours"], usage["work_days"]
    changed_kind = labor_type != usage["labor_type"] or basis != stored_basis
    if "unit_rate_amount" in given or changed_kind or usage["unit_rate_amount"] is None:
        explicit = patch.unit_rate_amount if "unit_rate_amount" in given else None
        rate = _resolve_rate(conn, farm, labor_type, basis, explicit, scope.log_date)
    else:
        rate = usage["unit_rate_amount"]
    amounts = rules.compute_amounts(basis, paid, days, rate)
    values = {
        "labor_type": labor_type,
        "pay_basis": basis,
        "paid_yn": paid,
        "work_hours": hours,
        "work_days": days,
        "unit_rate_amount": rate,
        "cash": amounts.cash,
        "mgmt": amounts.management,
    }
    with conn.begin_nested():
        _apply(
            conn,
            usage,
            scope,
            values=values,
            kind="UPDATE",
            reason=patch.reason,
            actor=ctx.user_id,
            role=role,
            audit_action="UPDATE",
        )
    out = get_labor_usage(conn, uid)
    out["warnings"] = _rate_warning(rate, basis)
    return out


def cancel_labor_for_work_log(
    conn: Connection, work_log_id: uuid.UUID | str, reason: str, actor_user: uuid.UUID, *, actor_role: str | None = None
) -> list[dict[str, Any]]:
    """Public (WO-209 calls it when a work log is cancelled): correct every live usage of the log to 0 days with both
    figures 0 and its cost rows zeroed and cancelled, audited as ``CANCEL``. Rows already at 0 are left alone.
    No permission and no close check here: the caller has judged both for the work log. Returns the cancelled rows."""
    why = (reason or "").strip()
    if not why:
        raise _bad("reason", "required", "사유(reason)는 필수입니다")
    scope = get_work_log_scope(conn, work_log_id)
    ids = [
        uuid.UUID(str(r.labor_usage_id))
        for r in conn.execute(
            text(
                """SELECT labor_usage_id FROM labor_usage WHERE work_log_id = :w AND work_days IS DISTINCT FROM 0
                    ORDER BY created_at, labor_usage_id"""
            ),
            {"w": scope.work_log_id},
        )
    ]
    done: list[dict[str, Any]] = []
    with conn.begin_nested():
        for uid in ids:
            usage = _fetch(conn, uid, lock=True)
            _apply(
                conn,
                usage,
                scope,
                values=_cancel_values(usage),
                kind="CANCEL",
                reason=why,
                actor=actor_user,
                role=actor_role,
                audit_action="CANCEL",
            )
            done.append(get_labor_usage(conn, uid))
    return done


# ---- cost summary (FR-LABOR-02, FR-LABOR-03) ------------------------------------------------------------------------


def cost_summary(conn: Connection, crop_cycle_id: str) -> dict[str, Any]:
    """Labor cost of one crop cycle by labor type and by basis, from the stored figures of the live usages (cancelled
    rows and rows of cancelled work logs are left out)."""
    facts = [
        rules.UsageFact(
            r.labor_type,
            r.work_days,
            r.cash_cost_amount or _ZERO,
            r.management_cost_amount or _ZERO,
            cancelled=rules.is_cancelled(r.work_days),
        )
        for r in conn.execute(
            text(
                """SELECT lu.labor_type, lu.work_days, lu.cash_cost_amount, lu.management_cost_amount
                     FROM labor_usage lu JOIN work_log wl ON wl.work_log_id = lu.work_log_id
                    WHERE wl.crop_cycle_id = :c AND wl.cancelled_at IS NULL"""
            ),
            {"c": crop_cycle_id},
        )
    ]
    s = rules.summarize(facts)
    return audit.to_jsonable(
        {
            "crop_cycle_id": crop_cycle_id,
            "usage_count": s.usage_count,
            "cash_cost_amount": s.cash,
            "management_cost_amount": s.management,
            "difference_amount": s.difference,
            "by_labor_type": [
                {
                    "labor_type": t.labor_type,
                    "usage_count": t.usage_count,
                    "work_days": t.work_days,
                    "cash_cost_amount": t.cash,
                    "management_cost_amount": t.management,
                }
                for t in s.by_type
            ],
        }
    )


def cycle_farm(conn: Connection, crop_cycle_id: str) -> uuid.UUID | None:
    """The account of a crop cycle (404 when unknown), through the crop-cycle module."""
    return get_cycle_scope(conn, crop_cycle_id).farm_business_id


# ---- standard rates (FR-LABOR-04, FR-LABOR-06) ----------------------------------------------------------------------


def _rate_json(r: Any) -> dict[str, Any]:
    return {
        k: audit.to_jsonable(getattr(r, k))
        for k in (
            "labor_rate_id",
            "farm_business_id",
            "labor_type",
            "standard_daily_rate",
            "effective_start_date",
            "effective_end_date",
            "created_at",
            "created_by",
        )
    }


def get_rate_farm(conn: Connection, rate_id: uuid.UUID | str) -> uuid.UUID | None:
    """The account owning a rate row (``None`` for a platform default row); 404 when unknown."""
    row = conn.execute(
        text("SELECT farm_business_id FROM labor_rate_standard WHERE labor_rate_id = :r"), {"r": _uuid(rate_id)}
    ).first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    return None if row.farm_business_id is None else uuid.UUID(str(row.farm_business_id))


def check_rate_filter(labor_type: str | None) -> str | None:
    if labor_type is None or labor_type == "":
        return None
    if labor_type not in rules.STANDARD_RATE_TYPES:
        raise _bad("labor_type", "invalid_value", "labor_type 은 SELF·FAMILY·HIRED 중 하나여야 합니다")
    return labor_type


def list_rates(conn: Connection, farm: uuid.UUID, labor_type: str | None) -> list[dict[str, Any]]:
    sql = "SELECT * FROM labor_rate_standard WHERE farm_business_id = :f"
    args: dict[str, Any] = {"f": farm}
    if labor_type:
        sql += " AND labor_type = :t"
        args["t"] = labor_type
    sql += " ORDER BY labor_type, effective_start_date"
    return [_rate_json(r) for r in conn.execute(text(sql), args)]


def create_rate(conn: Connection, ctx: AuthzContext, farm: uuid.UUID, body: schemas.RateCreate) -> dict[str, Any]:
    """Register a new effective-date version (ADR-0054 pattern C): existing rows keep their value; the previous version
    is ended the day before the new start (and a later version bounds the new one). ``ctx`` must hold LABOR_MANAGE."""
    if body.labor_type not in rules.STANDARD_RATE_TYPES:
        raise _bad("labor_type", "not_allowed", "표준일당은 SELF·FAMILY·HIRED만 등록할 수 있습니다(도급은 대상 아님)")
    role = actor_role(ctx)
    conn.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"), {"k": f"labor_rate:{farm}:{body.labor_type}"}
    )
    try:
        plan = rules.plan_rate_insert(_spans(conn, farm, body.labor_type), body.effective_start_date)
    except rules.DuplicateStart:
        raise AppError(
            CONFLICT, "같은 적용시작일의 표준일당이 이미 있습니다. 다른 적용시작일로 새 단가를 등록하세요."
        ) from None
    with conn.begin_nested():
        if plan.close_id is not None and plan.close_to is not None:
            prev = conn.execute(
                text("SELECT * FROM labor_rate_standard WHERE labor_rate_id = :r FOR UPDATE"), {"r": plan.close_id}
            ).one()
            conn.execute(
                text("UPDATE labor_rate_standard SET effective_end_date = :e WHERE labor_rate_id = :r"),
                {"e": plan.close_to, "r": plan.close_id},
            )
            after = conn.execute(
                text("SELECT * FROM labor_rate_standard WHERE labor_rate_id = :r"), {"r": plan.close_id}
            ).one()
            audit.record(
                conn,
                "labor_rate_standard",
                uuid.UUID(str(plan.close_id)),
                "UPDATE",
                _rate_json(prev),
                _rate_json(after),
                body.reason or f"새 적용시작일 {body.effective_start_date.isoformat()} 단가 등록으로 직전 단가 종료",
                ctx.user_id,
                role,
            )
        new = conn.execute(
            text(
                """INSERT INTO labor_rate_standard (farm_business_id, labor_type, standard_daily_rate,
                                                    effective_start_date, effective_end_date, created_by)
                   VALUES (:f, :t, :r, :s, :e, :u) RETURNING *"""
            ),
            {
                "f": farm,
                "t": body.labor_type,
                "r": body.standard_daily_rate,
                "s": body.effective_start_date,
                "e": plan.new_end,
                "u": ctx.user_id,
            },
        ).one()
        audit.record(
            conn,
            "labor_rate_standard",
            uuid.UUID(str(new.labor_rate_id)),
            "CREATE",
            None,
            _rate_json(new),
            body.reason,
            ctx.user_id,
            role,
        )
    return _rate_json(new)


def end_rate(conn: Connection, ctx: AuthzContext, rate_id: uuid.UUID | str, body: schemas.RateEnd) -> dict[str, Any]:
    """End a version (its D = end of application): sets ``effective_end_date``; an already ended row is 409. Labor cost
    already computed is unchanged (the rate is frozen on each usage). ``ctx`` must hold LABOR_MANAGE for the account."""
    rid = _uuid(rate_id)
    row = conn.execute(
        text("SELECT * FROM labor_rate_standard WHERE labor_rate_id = :r FOR UPDATE"), {"r": rid}
    ).first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    if row.effective_end_date is not None:
        raise AppError(INVALID_STATE_TRANSITION, "이미 종료된 표준일당입니다.")
    end = body.end_date or date.today()
    if not rules.check_end_date(row.effective_start_date, end):
        raise _bad("end_date", "before_start", "종료일은 적용시작일보다 빠를 수 없습니다")
    with conn.begin_nested():
        conn.execute(
            text("UPDATE labor_rate_standard SET effective_end_date = :e WHERE labor_rate_id = :r"),
            {"e": end, "r": rid},
        )
        after = conn.execute(text("SELECT * FROM labor_rate_standard WHERE labor_rate_id = :r"), {"r": rid}).one()
        audit.record(
            conn,
            "labor_rate_standard",
            rid,
            "UPDATE",
            _rate_json(row),
            _rate_json(after),
            body.reason,
            ctx.user_id,
            actor_role(ctx),
        )
    return _rate_json(after)


def labor_cash_of_cycles(conn: Connection, crop_cycle_ids: list[str]) -> dict[str, Decimal]:
    """Public (ADR-0183, WO-438): ``cost_summary(...)["cash_cost_amount"]`` of many cycles in ONE statement (no N+1;
    live usages of live work logs, a zero-day usage is a cancelled one). Cycles without a usage are absent."""
    if not crop_cycle_ids:
        return {}
    rows = conn.execute(
        text(
            """SELECT wl.crop_cycle_id, COALESCE(SUM(lu.cash_cost_amount), 0)
                 FROM labor_usage lu JOIN work_log wl ON wl.work_log_id = lu.work_log_id
                WHERE wl.crop_cycle_id = ANY(CAST(:ids AS text[])) AND wl.cancelled_at IS NULL
                  AND lu.work_days IS DISTINCT FROM 0
                GROUP BY wl.crop_cycle_id"""
        ),
        {"ids": list(crop_cycle_ids)},
    )
    return {r[0]: Decimal(r[1]) for r in rows}
