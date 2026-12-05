"""Payment record, correction, cancellation and receivable (FR-SETTLE-02, FR-SETTLE-03, FR-SETTLE-06; ADR-0014,
ADR-0019, ADR-0054, ADR-0057, ADR-0058, ADR-0059, ADR-0069/0070, ADR-0176; API Core v1.26 section 12).

The service never commits: the router commits once so the row and its ``audit_log`` rows go together. Other modules are
reached only through their public functions (PD-33): ``settlement`` and ``crop_cycle``.

Assumptions (RESULT-WO-307, conservative defaults):
* P-1 Only a CONFIRMED settlement takes payments (else 409 ``INVALID_STATE_TRANSITION``). The writer locks the crop
  cycle row ``FOR UPDATE`` first, then the settlement row, then the payment row (the order of the settlement cancel), so
  a payment never races a cancel of its settlement.
* P-2 A new-key retry after a lost response: the same settlement, amount, ``paid_at`` and method within ten minutes is
  409 ``CONFLICT`` (``rules.is_duplicate``). The spec has no duplicate rule; a total above the settlement amount is
  allowed with a warning (spec v1.3), so the total cap cannot serve as the guard.
* P-3 The optimistic-lock value is the ``payment_log.updated_at`` column (DDL 29, ADR-0178 section 5 / ADR-0181 #2;
  QA-D-091 / ADR-0182 decision 4 replaced the earlier audit-trail derivation). A correction and a cancel stamp
  ``updated_at`` and ``updated_by`` in the same transaction as their ``audit_log`` row.
* P-4 The closing month is the month of ``paid_at`` (ADR-0070); a correction checks the old and the new date.
* P-5 ``receivable_amount`` is signed (settlement amount minus live payments); ``over_amount`` carries the excess.
"""
from __future__ import annotations

import re
import uuid
from collections.abc import Collection, Mapping
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import audit, cancel, close_guard
from app.core.errors import (
    CONCURRENT_UPDATE,
    CONFLICT,
    INVALID_QUERY,
    INVALID_STATE_TRANSITION,
    NOT_FOUND,
    PERMISSION_DENIED,
    VALIDATION_FAILED,
    AppError,
    FieldError,
)
from app.core.permissions import AuthzContext
from app.modules.payment import rules, schemas
from app.modules.settlement import (
    ensure_settlement_access,
    get_settlement,
    get_settlement_scope,
    list_settlements_of_farm,
)
from app.modules.settlement import rules as settlement_rules

_DENIED = "접근 권한이 없습니다"
_EDITABLE = ("paid_amount", "paid_at", "payment_method")  # fixed column tuple: never taken from input
_ACTOR_ORDER = ("FARM_OWNER", "ACCOUNT_MANAGER")

_SELECT = "SELECT p.* FROM payment_log p"  # ``updated_at`` / ``updated_by`` are DDL 29 columns (ADR-0178 section 5)


def _deny() -> AppError:
    return AppError(PERMISSION_DENIED, _DENIED)


def _uuid(value: uuid.UUID | str) -> uuid.UUID:
    try:
        return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))
    except ValueError:
        raise AppError(NOT_FOUND, "resource not found") from None


def _bad(field: str, code: str, message: str) -> AppError:
    return AppError(VALIDATION_FAILED, message, field_errors=[FieldError(field, code, message)])


def _json(row: Mapping[str, Any], *, drop: tuple[str, ...] = ()) -> dict[str, Any]:
    return {k: audit.to_jsonable(v) for k, v in dict(row).items() if k not in drop}


def actor_role(ctx: AuthzContext) -> str | None:
    for r in _ACTOR_ORDER:
        if r in ctx.roles:
            return r
    return next(iter(sorted(ctx.roles)), None)


# ---- reads (also public services) -----------------------------------------------------------------------------------

def settlement_id_of_payment(conn: Connection, payment_id: uuid.UUID | str) -> uuid.UUID:
    """The settlement a payment belongs to (404 when unknown or not an id)."""
    got = conn.execute(text("SELECT settlement_log_id FROM payment_log WHERE payment_log_id = :p"),
                       {"p": _uuid(payment_id)}).scalar_one_or_none()
    if got is None:
        raise AppError(NOT_FOUND, "resource not found")
    return uuid.UUID(str(got))


def _fetch(conn: Connection, payment_id: uuid.UUID, *, lock: bool = False) -> dict[str, Any]:
    row = conn.execute(text(_SELECT + " WHERE p.payment_log_id = :p" + (" FOR UPDATE OF p" if lock else "")),
                       {"p": payment_id}).mappings().first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    return dict(row)


def list_payments_of_settlement(
    conn: Connection, settlement_id: uuid.UUID | str, *, include_cancelled: bool = False
) -> list[dict[str, Any]]:
    """Public: the payments of a settlement, oldest first, as API-shaped dicts (live ones only by default).

    404 when the settlement is unknown."""
    sid = get_settlement_scope(conn, settlement_id).settlement_log_id
    rows = conn.execute(
        text(_SELECT + """ WHERE p.settlement_log_id = :s AND (CAST(:all AS boolean) OR p.cancelled_at IS NULL)
                           ORDER BY p.created_at, p.payment_log_id"""),
        {"s": sid, "all": include_cancelled}).mappings().all()
    return [_json(dict(r)) for r in rows]


def _live_total(conn: Connection, settlement_id: uuid.UUID) -> Decimal:
    return Decimal(conn.execute(
        text("SELECT COALESCE(SUM(paid_amount), 0) FROM payment_log WHERE settlement_log_id = :s "
             "AND cancelled_at IS NULL"), {"s": settlement_id}).scalar_one())


def receivable_amount(conn: Connection, settlement_id: uuid.UUID | str) -> Decimal:
    """Public: settlement amount minus the live (not cancelled) payments, 2 decimals half up (signed)."""
    scope = get_settlement_scope(conn, settlement_id)
    return rules.quantize(scope.settlement_amount - _live_total(conn, scope.settlement_log_id))


def received_amount(conn: Connection, crop_cycle_id: str) -> Decimal:
    """Public: sum of the live payments of the cycle's settlements that are not cancelled, of sales not cancelled."""
    return rules.quantize(Decimal(conn.execute(
        text("""SELECT COALESCE(SUM(p.paid_amount), 0) FROM payment_log p
                  JOIN settlement_log st ON st.settlement_log_id = p.settlement_log_id
                  JOIN sales_log s ON s.sales_log_id = st.sales_log_id
                 WHERE s.crop_cycle_id = :c AND s.approval_status <> 'CANCELLED'
                   AND st.approval_status <> 'CANCELLED' AND p.cancelled_at IS NULL"""),
        {"c": crop_cycle_id}).scalar_one()))


def _summary(conn: Connection, settlement_id: uuid.UUID, settlement_amount: Decimal) -> dict[str, Any]:
    paid = rules.quantize(_live_total(conn, settlement_id))
    return {
        "paid_total": audit.to_jsonable(paid),
        "receivable_amount": audit.to_jsonable(rules.receivable(settlement_amount, [(paid, False)])),
        "over_amount": audit.to_jsonable(rules.over_amount(settlement_amount, paid)),
    }


def _warnings(settlement_amount: Decimal, paid: Decimal) -> list[dict[str, Any]]:
    over = rules.over_amount(settlement_amount, paid)
    if over <= 0:
        return []
    return [{"code": rules.OVERPAYMENT_CODE, "detail": {"over_amount": audit.to_jsonable(over)}}]


def _present(conn: Connection, payment_id: uuid.UUID, settlement_amount: Decimal,
             warnings: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """The payment row (with its ``updated_at`` column) plus the settlement summary; read after every audit write."""
    out = _json(_fetch(conn, payment_id))
    summary = _summary(conn, uuid.UUID(out["settlement_log_id"]), settlement_amount)
    out["receivable_amount"] = summary["receivable_amount"]
    out["paid_total"] = summary["paid_total"]
    out["warnings"] = warnings if warnings is not None else []
    return out


def get_settlement_view(
    conn: Connection, ctx: AuthzContext, settlement_id: uuid.UUID | str, *, include_cancelled: bool = False
) -> dict[str, Any]:
    """GET /settlements/{id}: the settlement, the live paid total, the receivable and the payments (FR-SETTLE-03)."""
    scope = ensure_settlement_access(conn, ctx, settlement_id)
    out = get_settlement(conn, scope.settlement_log_id)
    out.update(_summary(conn, scope.settlement_log_id, scope.settlement_amount))
    out["payments"] = list_payments_of_settlement(conn, scope.settlement_log_id, include_cancelled=include_cancelled)
    return out


def list_settlements(
    conn: Connection, farm_business_id: uuid.UUID, *, visible_cycle_ids: Collection[str] | None,
    crop_cycle_id: str | None, status: str | None, include_cancelled: bool, limit: int, offset: int,
) -> dict[str, Any]:
    """GET /farm-businesses/{id}/settlements (ADR-0179 #1): settlements with paid total, receivable and excess.

    Amounts come from the server only: ``paid_total`` is the sum of the live (not cancelled) payments, ``receivable_
    amount`` = settlement amount - paid total (signed, 2 decimals half up), ``over_amount`` the excess (>= 0). Cancelled
    settlements are out unless asked for (``include_cancelled`` or ``status=CANCELLED``)."""
    if crop_cycle_id is not None and not re.match(settlement_rules.CYCLE_ID_PATTERN, crop_cycle_id):
        raise AppError(INVALID_QUERY, "crop_cycle_id has an invalid format",
                       field_errors=[FieldError("crop_cycle_id", "invalid_value", "작형 ID 형식이 아닙니다")])
    items, total = list_settlements_of_farm(
        conn, farm_business_id, visible_cycle_ids=visible_cycle_ids, crop_cycle_id=crop_cycle_id, status=status,
        include_cancelled=include_cancelled, limit=limit, offset=offset)
    paid: dict[str, Decimal] = {}
    if items:
        for r in conn.execute(
            text("""SELECT settlement_log_id, SUM(paid_amount) AS total FROM payment_log
                     WHERE settlement_log_id = ANY(CAST(:ids AS uuid[])) AND cancelled_at IS NULL
                     GROUP BY settlement_log_id"""),
            {"ids": [i["settlement_log_id"] for i in items]},
        ):
            paid[str(r.settlement_log_id)] = Decimal(r.total)
    for i in items:
        amount = Decimal(str(i["settlement_amount"]))
        total_paid = rules.quantize(paid.get(i["settlement_log_id"], Decimal(0)))
        i["paid_total"] = audit.to_jsonable(total_paid)
        i["receivable_amount"] = audit.to_jsonable(rules.receivable(amount, [(total_paid, False)]))
        i["over_amount"] = audit.to_jsonable(rules.over_amount(amount, total_paid))
    return {"items": items, "total": total, "limit": limit, "offset": offset}


# ---- locks ----------------------------------------------------------------------------------------------------------

def _lock(conn: Connection, crop_cycle_id: str, settlement_id: uuid.UUID) -> tuple[str, Decimal]:
    """Cycle row, then settlement row (``FOR UPDATE``); returns the settlement status and amount."""
    conn.execute(text("SELECT 1 FROM crop_cycle WHERE crop_cycle_id = :c FOR UPDATE"), {"c": crop_cycle_id})
    row = conn.execute(
        text("SELECT approval_status, settlement_amount FROM settlement_log WHERE settlement_log_id = :s FOR UPDATE"),
        {"s": settlement_id}).first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    return str(row.approval_status), Decimal(row.settlement_amount)


# ---- record (FR-SETTLE-02) ------------------------------------------------------------------------------------------

def create_payment(
    conn: Connection, ctx: AuthzContext, settlement_id: uuid.UUID | str, body: schemas.PaymentCreate
) -> dict[str, Any]:
    scope = ensure_settlement_access(conn, ctx, settlement_id)
    farm = scope.farm_business_id
    if farm is None:
        raise _deny()
    status, amount = _lock(conn, scope.crop_cycle_id, scope.settlement_log_id)
    close_guard.assert_open(conn, farm, year_month=body.paid_at, crop_cycle_id=scope.crop_cycle_id)
    if status != "CONFIRMED":
        raise AppError(INVALID_STATE_TRANSITION,
                       f"확정(CONFIRMED)된 정산에만 입금을 기록할 수 있습니다(현재 {status}).")
    recent = conn.execute(
        text("""SELECT paid_amount, paid_at, payment_method, created_at, now() AS db_now FROM payment_log
                 WHERE settlement_log_id = :s AND cancelled_at IS NULL
                   AND created_at > now() - CAST(:w AS interval)"""),
        {"s": scope.settlement_log_id, "w": f"{int(rules.DUPLICATE_WINDOW.total_seconds())} seconds"}).mappings().all()
    new = {"paid_amount": body.paid_amount, "paid_at": body.paid_at, "payment_method": body.payment_method}
    for r in recent:
        if rules.is_duplicate(new, dict(r), r["created_at"], r["db_now"]):
            raise AppError(CONFLICT,
                           "같은 금액·입금일·방법의 입금이 방금 기록되었습니다. 중복 입력이면 다시 보내지 마세요.")
    before_total = _live_total(conn, scope.settlement_log_id)
    new_id = uuid.UUID(str(conn.execute(
        text("""INSERT INTO payment_log (settlement_log_id, paid_amount, paid_at, payment_method, created_by)
                VALUES (:s, :a, :d, :m, :u) RETURNING payment_log_id"""),
        {"s": scope.settlement_log_id, "a": body.paid_amount, "d": body.paid_at, "m": body.payment_method,
         "u": ctx.user_id}).scalar_one()))
    role = actor_role(ctx)
    audit.record(conn, "payment_log", new_id, "CREATE", None, _json(_fetch(conn, new_id), drop=("updated_at",)),
                 body.reason, ctx.user_id, role)
    warnings = _warnings(amount, rules.quantize(before_total + body.paid_amount))
    _audit_overpayment(conn, new_id, ctx, role, amount, before_total, before_total + body.paid_amount, body.reason)
    return _present(conn, new_id, amount, warnings)


def _audit_overpayment(
    conn: Connection, payment_id: uuid.UUID, ctx: AuthzContext, role: str | None, settlement_amount: Decimal,
    total_before: Decimal, total_after: Decimal, reason: str | None
) -> None:
    over = rules.over_amount(settlement_amount, total_after)
    if over <= 0:
        return
    audit.record(
        conn, "payment_log", payment_id, "OVERPAYMENT_WARNING",
        {"paid_total": audit.to_jsonable(rules.quantize(total_before)),
         "over_amount": audit.to_jsonable(rules.over_amount(settlement_amount, total_before))},
        {"paid_total": audit.to_jsonable(rules.quantize(total_after)), "over_amount": audit.to_jsonable(over),
         "settlement_amount": audit.to_jsonable(settlement_amount)},
        reason, ctx.user_id, role)


# ---- correction (FR-SETTLE-06; ADR-0054 pattern B) ------------------------------------------------------------------

def update_payment(
    conn: Connection, ctx: AuthzContext, payment_id: uuid.UUID | str, patch: schemas.PaymentPatch
) -> dict[str, Any]:
    given = patch.model_fields_set
    for name in _EDITABLE:
        if name in given and getattr(patch, name) is None:
            raise _bad(name, "null_not_allowed", f"{name} 은(는) null 로 지울 수 없습니다")
    wanted: dict[str, Any] = {name: getattr(patch, name) for name in _EDITABLE if name in given}
    expected = patch.lock_value
    if expected is None:
        raise _bad("expected_updated_at", "required", "수정 기준 시각(updated_at)이 필요합니다")
    if not wanted:
        raise _bad("paid_amount", "nothing_to_change", "수정할 값이 없습니다")
    pid = _uuid(payment_id)
    scope = ensure_settlement_access(conn, ctx, settlement_id_of_payment(conn, pid))
    farm = scope.farm_business_id
    if farm is None:
        raise _deny()
    _, amount = _lock(conn, scope.crop_cycle_id, scope.settlement_log_id)
    row = _fetch(conn, pid, lock=True)
    close_guard.assert_open(conn, farm, year_month=row["paid_at"], crop_cycle_id=scope.crop_cycle_id)
    new_day = wanted.get("paid_at")
    if isinstance(new_day, date) and new_day != row["paid_at"]:
        close_guard.assert_open(conn, farm, year_month=new_day, crop_cycle_id=scope.crop_cycle_id)
    if row["updated_at"] != expected:
        raise AppError(CONCURRENT_UPDATE, "다른 사용자가 먼저 수정했습니다. 최신 내용을 다시 조회한 뒤 수정하세요.")
    if row["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "취소된 입금은 정정할 수 없습니다.")
    changes = {k: v for k, v in wanted.items() if row[k] != v}
    if not changes:
        raise _bad("paid_amount", "no_change", "현재 값과 같아 수정할 내용이 없습니다")
    before = _json(row, drop=("updated_at",))
    total_before = _live_total(conn, scope.settlement_log_id)
    sets = ", ".join(f"{k} = :{k}" for k in changes)  # keys come from the fixed column tuple, never from input
    conn.execute(
        text(f"UPDATE payment_log SET {sets}, updated_at = now(), updated_by = :actor WHERE payment_log_id = :p"),
        {**changes, "p": pid, "actor": ctx.user_id})
    total_after = _live_total(conn, scope.settlement_log_id)
    role = actor_role(ctx)
    audit.record(conn, "payment_log", pid, "UPDATE", before, _json(_fetch(conn, pid), drop=("updated_at",)),
                 patch.reason, ctx.user_id, role)
    _audit_overpayment(conn, pid, ctx, role, amount, total_before, total_after, patch.reason)
    return _present(conn, pid, amount, _warnings(amount, rules.quantize(total_after)))


# ---- cancel (FR-SETTLE-06; ADR-0054 pattern A/B) --------------------------------------------------------------------

def cancel_payment(
    conn: Connection, ctx: AuthzContext, payment_id: uuid.UUID | str, reason: str
) -> dict[str, Any]:
    why = cancel.require_reason({"reason": reason})
    pid = _uuid(payment_id)
    scope = ensure_settlement_access(conn, ctx, settlement_id_of_payment(conn, pid))
    farm = scope.farm_business_id
    if farm is None:
        raise _deny()
    _, amount = _lock(conn, scope.crop_cycle_id, scope.settlement_log_id)
    row = _fetch(conn, pid, lock=True)
    close_guard.assert_open(conn, farm, year_month=row["paid_at"], crop_cycle_id=scope.crop_cycle_id)
    cancel.cancel_with_columns(conn, "payment_log", "payment_log_id", pid, reason=why, actor_user=ctx.user_id,
                               actor_role=actor_role(ctx), touch_updated_by=True)
    return _present(conn, pid, amount)


def received_amounts_of_cycles(conn: Connection, crop_cycle_ids: list[str]) -> dict[str, Decimal]:
    """Public (ADR-0183, WO-438): ``received_amount`` of many cycles in ONE statement (no N+1). Cycles without a live
    payment are absent (received 0)."""
    if not crop_cycle_ids:
        return {}
    rows = conn.execute(
        text("""SELECT s.crop_cycle_id, COALESCE(SUM(p.paid_amount), 0) FROM payment_log p
                  JOIN settlement_log st ON st.settlement_log_id = p.settlement_log_id
                  JOIN sales_log s ON s.sales_log_id = st.sales_log_id
                 WHERE s.crop_cycle_id = ANY(CAST(:ids AS text[])) AND s.approval_status <> 'CANCELLED'
                   AND st.approval_status <> 'CANCELLED' AND p.cancelled_at IS NULL
                 GROUP BY s.crop_cycle_id"""),
        {"ids": list(crop_cycle_ids)},
    )
    return {r[0]: rules.quantize(Decimal(r[1])) for r in rows}
