"""Material usage logic (FR-MATERIAL-01, FR-MATERIAL-02, FR-MATERIAL-05, FR-MATERIAL-07; ADR-0005/0012/0046/0054/0057/
0077/0097/0110).

One usage = one ``input_usage`` row + one ``material_detail`` row (+ ``fertilizer_detail`` / ``pesticide_detail``) + one
direct ``cost_log`` row + one ``material_stock_txn`` USAGE_DEDUCTION row, all written (and corrected) in the caller's
transaction. The service never commits: the router commits once. Work logs are reached only through the public
functions of ``app.modules.work_log`` (PD-33).

Assumptions (RESULT-WO-205 section 5, auto-approved conservative defaults):
* A1 PATCH correction updates the linked USAGE_DEDUCTION row in place (API spec section 6: "USAGE_DEDUCTION 수량을
  갱신"); the change is audited with before/after. A zero correction keeps all rows: quantity 0, total 0, cost 0,
  stock 0;
  the cost row is also marked cancelled (``cancelled_at``, ADR-0057) so it drops out of every aggregate.
* A2 A row at quantity 0 is final (409): the correct item is added as a new row (ADR-0054).
* A3 Cost detail code by class: SEED_COST, FERTILIZER_COST, PESTICIDE_COST; OTHER has no code and carries the major
  class MATERIAL. ``recognition_basis`` is MANAGEMENT (usage cost, ADR-0110).
* A4 Money is exact decimal rounded half up to 2 places. No unit price: the cost row exists with amount 0 and the
  response warns ``UNIT_PRICE_MISSING``; a later PATCH with a price fills it.
* A5 Stock may go negative: allowed with a ``NEGATIVE_STOCK`` warning, only for items that have a stock record other
  than usage deductions (items never stocked are not tracked, so no noise).
* A6 ``material_name_key`` (ADR-0077) is stored in ``material_detail.extra_data`` (no column exists in DDL 1~25).
* A7 FIELD_WORKER may add usage to any log of a cycle assigned to him (ADR-0168) but corrects only usage of a log he
  wrote (API spec section 6).
"""
from __future__ import annotations

import json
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
from app.modules.material_usage import rules, schemas
from app.modules.work_log import LogScope, ensure_log_access, get_work_log_scope, reject_money_input

_ZERO = Decimal(0)
_ROLE_ORDER = (
    "FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "ACCOUNT_MANAGER", "SALES_MANAGER", "CONSULTANT", "SYS_ADMIN",
)

_USAGE_SQL = """SELECT iu.*, md.material_detail_id, md.material_name, md.extra_data AS detail_extra
                  FROM input_usage iu LEFT JOIN material_detail md ON md.input_usage_id = iu.input_usage_id"""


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


# ---- reads ----------------------------------------------------------------------------------------------------------

def _fetch(conn: Connection, usage_id: uuid.UUID, *, lock: bool = False) -> dict[str, Any]:
    if lock:
        conn.execute(text("SELECT 1 FROM input_usage WHERE input_usage_id = :u FOR UPDATE"), {"u": usage_id})
    r = conn.execute(text(_USAGE_SQL + " WHERE iu.input_usage_id = :u"), {"u": usage_id}).mappings().first()
    if r is None:
        raise AppError(NOT_FOUND, "resource not found")
    return dict(r)


def _present(conn: Connection, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """API shape: usage + item name/key + type detail + the linked cost and stock rows."""
    if not rows:
        return []
    ids = [str(r["input_usage_id"]) for r in rows]
    mat_ids = [str(r["material_detail_id"]) for r in rows if r["material_detail_id"] is not None]
    fert = {
        str(r.material_detail_id): {
            "npk_ratio": r.npk_ratio, "application_method": r.application_method,
            "application_amount_per_area": audit.to_jsonable(r.application_amount_per_area),
        }
        for r in conn.execute(
            text("SELECT * FROM fertilizer_detail WHERE material_detail_id = ANY(CAST(:m AS uuid[]))"), {"m": mat_ids}
        )
    }
    pest = {
        str(r.material_detail_id): {
            "target_pest": r.target_pest, "active_ingredient": r.active_ingredient, "phi_days": r.phi_days,
            "dilution_ratio": r.dilution_ratio,
        }
        for r in conn.execute(
            text("SELECT * FROM pesticide_detail WHERE material_detail_id = ANY(CAST(:m AS uuid[]))"), {"m": mat_ids}
        )
    }
    cost = {
        str(r.source_id): (r.cost_log_id, r.amount)
        for r in conn.execute(
            text(
                """SELECT cost_log_id, source_id, amount FROM cost_log
                    WHERE source_table = 'input_usage' AND source_id = ANY(CAST(:i AS uuid[]))"""
            ),
            {"i": ids},
        )
    }
    stock = {
        str(r.related_input_usage_id): (r.stock_txn_id, r.txn_qty)
        for r in conn.execute(
            text(
                """SELECT stock_txn_id, related_input_usage_id, txn_qty FROM material_stock_txn
                    WHERE txn_type = 'USAGE_DEDUCTION' AND related_input_usage_id = ANY(CAST(:i AS uuid[]))"""
            ),
            {"i": ids},
        )
    }
    out = []
    for r in rows:
        uid = str(r["input_usage_id"])
        mid = None if r["material_detail_id"] is None else str(r["material_detail_id"])
        extra = r["detail_extra"] or {}
        c = cost.get(uid)
        s = stock.get(uid)
        out.append(_json({
            "input_usage_id": r["input_usage_id"], "work_log_id": r["work_log_id"], "material_type": r["material_type"],
            "material_name": r["material_name"], "material_name_key": extra.get("material_name_key"),
            "quantity": r["quantity"], "unit": r["unit"], "unit_price_type": r["unit_price_type"],
            "unit_price_amount": r["unit_price_amount"], "total_cost_amount": r["total_cost_amount"],
            "is_cancelled": r["quantity"] is not None and rules.is_cancelled(r["quantity"]),
            "fertilizer_detail": fert.get(mid) if mid else None, "pesticide_detail": pest.get(mid) if mid else None,
            "cost_log_id": None if c is None else c[0], "cost_amount": None if c is None else c[1],
            "stock_txn_id": None if s is None else s[0], "stock_qty": None if s is None else s[1],
            "created_at": r["created_at"], "updated_at": r["updated_at"], "warnings": [],
        }))
    return out


def get_usage(conn: Connection, usage_id: uuid.UUID | str) -> dict[str, Any]:
    """Public: one usage as an API-shaped dict (JSON-safe, cancelled rows included). 404 when unknown."""
    return _present(conn, [_fetch(conn, _uuid(usage_id))])[0]


def list_usages_of_work_log(conn: Connection, work_log_id: uuid.UUID | str) -> list[dict[str, Any]]:
    """Public: every usage of a work log, oldest first, cancelled (zero) rows included with ``is_cancelled``."""
    rows = conn.execute(
        text(_USAGE_SQL + " WHERE iu.work_log_id = :w ORDER BY iu.created_at, iu.input_usage_id"),
        {"w": _uuid(work_log_id)},
    ).mappings()
    return _present(conn, [dict(r) for r in rows])


def get_usage_scope(conn: Connection, usage_id: uuid.UUID | str) -> LogScope:
    """Public: the ``LogScope`` of the work log a usage belongs to (what a gate needs). 404 when unknown."""
    row = conn.execute(
        text("SELECT work_log_id FROM input_usage WHERE input_usage_id = :u"), {"u": _uuid(usage_id)}
    ).first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    return get_work_log_scope(conn, row.work_log_id)


# ---- stock balance warning (A5) -------------------------------------------------------------------------------------

def _stock_warnings(conn: Connection, farm: uuid.UUID, name: str, unit: str) -> list[dict[str, Any]]:
    key = rules.material_name_key(name)
    balance = _ZERO
    tracked = False
    for r in conn.execute(
        text(
            """SELECT material_name, txn_type, txn_qty FROM material_stock_txn
                WHERE farm_business_id = :f AND unit IS NOT DISTINCT FROM :u"""
        ),
        {"f": farm, "u": unit},
    ):
        if rules.material_name_key(r.material_name) != key:
            continue
        balance += r.txn_qty
        tracked = tracked or r.txn_type != "USAGE_DEDUCTION"
    if tracked and rules.is_negative_balance(balance):
        return [{
            "code": "NEGATIVE_STOCK", "message": "재고가 부족합니다(음수 재고). 입고·구매 기록을 확인하세요.",
            "balance_qty": float(balance), "unit": unit,
        }]
    return []


def _price_warning(price: Decimal | None) -> list[dict[str, Any]]:
    if price is None:
        return [{"code": "UNIT_PRICE_MISSING", "message": "단가가 없어 자재비가 0으로 기록되었습니다."}]
    return []


# ---- derived rows ---------------------------------------------------------------------------------------------------

def _cost_detail_id(conn: Connection, material_type: str) -> uuid.UUID:
    row = conn.execute(
        text(
            """SELECT cd.detail_id FROM code_detail cd JOIN code_category cc ON cc.category_id = cd.category_id
                WHERE cc.category_group = 'COST_CATEGORY' AND cc.category_code = 'COST_CATEGORY'
                  AND cd.detail_code = :c"""
        ),
        {"c": rules.cost_detail_code(material_type)},
    ).first()
    if row is None:  # a seed (DDL 18) problem, not a client error
        raise RuntimeError(f"cost detail code for {material_type} is missing in the COST_CATEGORY seed")
    return uuid.UUID(str(row.detail_id))


def _insert_cost_log(
    conn: Connection, *, crop_cycle_id: str, material_type: str, amount: Decimal, usage_id: uuid.UUID, incurred: date
) -> uuid.UUID:
    """The direct cost row of a usage (ADR-0012 DIRECT, ADR-0110 MANAGEMENT basis, source link for ADR-0054 cascade)."""
    cid = conn.execute(
        text(
            """INSERT INTO cost_log (crop_cycle_id, cost_category, cost_detail_code_id, cost_origin, amount,
                                     source_table, source_id, incurred_date, recognition_basis)
               VALUES (:c, 'MATERIAL', :d, 'DIRECT', :a, 'input_usage', :u, :i, 'MANAGEMENT') RETURNING cost_log_id"""
        ),
        {"c": crop_cycle_id, "d": _cost_detail_id(conn, material_type), "a": amount, "u": usage_id, "i": incurred},
    ).scalar_one()
    return uuid.UUID(str(cid))


def _insert_stock_txn(
    conn: Connection, *, farm: uuid.UUID, name: str, qty: Decimal, unit: str, price: Decimal | None, day: date,
    usage_id: uuid.UUID, actor: uuid.UUID,
) -> uuid.UUID:
    sid = conn.execute(
        text(
            """INSERT INTO material_stock_txn (farm_business_id, material_name, txn_type, txn_qty, unit,
                                               unit_price_amount, txn_date, related_input_usage_id, created_by)
               VALUES (:f, :n, 'USAGE_DEDUCTION', :q, :u, :p, :d, :i, :a) RETURNING stock_txn_id"""
        ),
        {"f": farm, "n": name, "q": qty, "u": unit, "p": price, "d": day, "i": usage_id, "a": actor},
    ).scalar_one()
    return uuid.UUID(str(sid))


def record_usage_deduction(
    conn: Connection, *, farm_business_id: uuid.UUID, material_name: str, quantity: Decimal, unit: str,
    unit_price: Decimal | None, txn_date: date, input_usage_id: uuid.UUID, actor_user: uuid.UUID,
) -> uuid.UUID:
    """Public stock hook (the WO-206 interface): write the USAGE_DEDUCTION row (negative quantity) of a usage."""
    return _insert_stock_txn(
        conn, farm=farm_business_id, name=material_name, qty=rules.stock_deduction_qty(quantity), unit=unit,
        price=unit_price, day=txn_date, usage_id=input_usage_id, actor=actor_user,
    )


def _snapshot(conn: Connection, usage_id: uuid.UUID) -> dict[str, Any]:
    """The audit image of a usage: its row, the item name and the cost / stock figures it drives."""
    p = _present(conn, [_fetch(conn, usage_id)])[0]
    keys = ("input_usage_id", "work_log_id", "material_type", "material_name", "material_name_key", "quantity", "unit",
            "unit_price_type", "unit_price_amount", "total_cost_amount", "cost_log_id", "cost_amount", "stock_txn_id",
            "stock_qty", "fertilizer_detail", "pesticide_detail", "updated_at")
    return {k: p[k] for k in keys}


# ---- create (FR-MATERIAL-01, FR-MATERIAL-02, FR-MATERIAL-05) --------------------------------------------------------

def _check_type_and_details(body: schemas.MaterialCreate) -> None:
    if body.material_type not in rules.MATERIAL_TYPES:  # ADR-0077 / API spec section 6: 422
        raise AppError(
            UNPROCESSABLE, "material_type must be one of " + ", ".join(rules.MATERIAL_TYPES),
            field_errors=[
                FieldError("material_type", "invalid_value", "SEED·FERTILIZER·PESTICIDE·OTHER 중 하나여야 합니다")
            ],
        )
    if body.fertilizer_detail is not None and body.material_type != "FERTILIZER":
        raise _bad("fertilizer_detail", "type_mismatch", "비료 상세정보는 FERTILIZER 자재에만 붙일 수 있습니다")
    if body.pesticide_detail is not None and body.material_type != "PESTICIDE":
        raise _bad("pesticide_detail", "type_mismatch", "농약 상세정보는 PESTICIDE 자재에만 붙일 수 있습니다")


def _lock_live_log(conn: Connection, scope: LogScope) -> None:
    row = conn.execute(
        text("SELECT cancelled_at FROM work_log WHERE work_log_id = :l FOR UPDATE"), {"l": scope.work_log_id}
    ).first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    if row.cancelled_at is not None:
        raise AppError(INVALID_STATE_TRANSITION, "취소된 작업일지에는 자재 투입을 기록하거나 정정할 수 없습니다.")


def _farm(scope: LogScope) -> uuid.UUID:
    if scope.farm_business_id is None:
        raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다")
    return scope.farm_business_id


def create_usage(
    conn: Connection, ctx: AuthzContext, work_log_id: uuid.UUID | str, body: schemas.MaterialCreate
) -> dict[str, Any]:
    """Public: add a usage to a work log with its detail, direct cost row and stock deduction (one unit of work).

    ``ctx`` must hold MATERIAL_CREATE for the log's account (the route gate does that); access to the log is checked
    here again (account + ASSIGNED_FIELDS, unknown id = 403). Closed month (by the work date) or season is 409.
    """
    reject_money_input(ctx, body.model_fields_set)  # ADR-0176 section 2
    scope = ensure_log_access(conn, ctx, work_log_id)
    farm = _farm(scope)
    _lock_live_log(conn, scope)
    _check_type_and_details(body)
    close_guard.assert_open(conn, farm, year_month=scope.log_date, crop_cycle_id=scope.crop_cycle_id)
    total = rules.compute_total(body.quantity, body.unit_price_amount)
    key = rules.material_name_key(body.material_name)
    with conn.begin_nested():
        uid = uuid.UUID(str(conn.execute(
            text(
                """INSERT INTO input_usage (work_log_id, material_type, quantity, unit, unit_price_type,
                                            unit_price_amount, total_cost_amount)
                   VALUES (:w, :t, :q, :u, :pt, :p, :tot) RETURNING input_usage_id"""
            ),
            {"w": scope.work_log_id, "t": body.material_type, "q": body.quantity, "u": body.unit,
             "pt": body.unit_price_type, "p": body.unit_price_amount, "tot": total},
        ).scalar_one()))
        mid = conn.execute(
            text(
                """INSERT INTO material_detail (input_usage_id, material_name, extra_data)
                   VALUES (:i, :n, CAST(:e AS jsonb)) RETURNING material_detail_id"""
            ),
            {"i": uid, "n": body.material_name, "e": json.dumps({"material_name_key": key}, ensure_ascii=False)},
        ).scalar_one()
        if body.fertilizer_detail is not None:
            d = body.fertilizer_detail
            conn.execute(
                text(
                    """INSERT INTO fertilizer_detail (material_detail_id, npk_ratio, application_method,
                                                      application_amount_per_area) VALUES (:m, :n, :a, :p)"""
                ),
                {"m": mid, "n": d.npk_ratio, "a": d.application_method, "p": d.application_amount_per_area},
            )
        if body.pesticide_detail is not None:
            d2 = body.pesticide_detail
            conn.execute(
                text(
                    """INSERT INTO pesticide_detail (material_detail_id, target_pest, active_ingredient, phi_days,
                                                     dilution_ratio) VALUES (:m, :t, :a, :p, :d)"""
                ),
                {"m": mid, "t": d2.target_pest, "a": d2.active_ingredient, "p": d2.phi_days, "d": d2.dilution_ratio},
            )
        _insert_cost_log(
            conn, crop_cycle_id=scope.crop_cycle_id, material_type=body.material_type,
            amount=rules.cost_amount(total), usage_id=uid, incurred=scope.log_date,
        )
        record_usage_deduction(
            conn, farm_business_id=farm, material_name=body.material_name, quantity=body.quantity, unit=body.unit,
            unit_price=body.unit_price_amount, txn_date=scope.log_date, input_usage_id=uid, actor_user=ctx.user_id,
        )
        after = _snapshot(conn, uid)
        audit.record(conn, "input_usage", uid, "CREATE", None, after, None, ctx.user_id, actor_role(ctx))
    out = get_usage(conn, uid)
    out["warnings"] = _price_warning(body.unit_price_amount) + _stock_warnings(
        conn, farm, body.material_name, body.unit
    )
    return out


# ---- correction (FR-MATERIAL-07) ------------------------------------------------------------------------------------

def _apply(
    conn: Connection, usage: dict[str, Any], *, quantity: Decimal, unit: str, price_type: str,
    price: Decimal | None, kind: str, reason: str, actor: uuid.UUID, role: str | None, audit_action: str,
) -> None:
    """Write the corrected values to the usage and cascade them to its cost and stock rows (no commit)."""
    uid = uuid.UUID(str(usage["input_usage_id"]))
    before = _snapshot(conn, uid)
    total = _ZERO if rules.is_cancelled(quantity) else rules.compute_total(quantity, price)
    conn.execute(
        text(
            """UPDATE input_usage SET quantity = :q, unit = :u, unit_price_type = :pt, unit_price_amount = :p,
                      total_cost_amount = :t, updated_at = now() WHERE input_usage_id = :i"""
        ),
        {"q": quantity, "u": unit, "pt": price_type, "p": price, "t": total, "i": uid},
    )
    amount = rules.cost_amount(total)
    conn.execute(
        text(
            """UPDATE cost_log SET amount = :a, updated_at = now()
                WHERE source_table = 'input_usage' AND source_id = :i"""
        ),
        {"a": amount, "i": uid},
    )
    conn.execute(
        text(
            """UPDATE material_stock_txn SET txn_qty = :q, unit = :u, unit_price_amount = :p
                WHERE txn_type = 'USAGE_DEDUCTION' AND related_input_usage_id = :i"""
        ),
        {"q": rules.stock_deduction_qty(quantity), "u": unit, "p": price, "i": uid},
    )
    if kind == "CANCEL":  # ADR-0057: the cost row leaves every aggregate (its amount is 0 as well)
        cost_id = conn.execute(
            text(
                """SELECT cost_log_id FROM cost_log WHERE source_table = 'input_usage' AND source_id = :i
                      AND cancelled_at IS NULL"""
            ),
            {"i": uid},
        ).scalar()
        if cost_id is not None:
            cancel.cancel_with_columns(
                conn, "cost_log", "cost_log_id", uuid.UUID(str(cost_id)), reason=reason, actor_user=actor,
                actor_role=role,
            )
    audit.record(conn, "input_usage", uid, audit_action, before, _snapshot(conn, uid), reason, actor, role)


def update_usage(
    conn: Connection, ctx: AuthzContext, usage_id: uuid.UUID | str, patch: schemas.MaterialPatch
) -> dict[str, Any]:
    """Public: correct quantity / unit / price of a usage before the close; cost and stock follow in the same unit of
    work. Quantity 0 is the cancel correction (the row stays). ``ctx`` must hold MATERIAL_CREATE for the account."""
    given = patch.model_fields_set
    reject_money_input(ctx, given)  # ADR-0176 section 2
    for name in ("quantity", "unit", "unit_price_type"):
        if name in given and getattr(patch, name) is None:
            raise _bad(name, "null_not_allowed", f"{name} 은(는) null 로 지울 수 없습니다")
    if not given & {"quantity", "unit", "unit_price_type", "unit_price_amount"}:
        raise _bad(
            "quantity", "nothing_to_change", "수정할 값(quantity, unit, unit_price_type, unit_price_amount)이 없습니다"
        )
    uid = _uuid(usage_id)
    scope = get_usage_scope(conn, uid)
    scope = ensure_log_access(conn, ctx, scope.work_log_id)
    farm = _farm(scope)
    if farm in ctx.restricted_farm_ids and (scope.user_id is None or scope.user_id != ctx.user_id):
        raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다")  # FIELD_WORKER: own work log only (A7)
    _lock_live_log(conn, scope)
    close_guard.assert_open(conn, farm, year_month=scope.log_date, crop_cycle_id=scope.crop_cycle_id)
    usage = _fetch(conn, uid, lock=True)
    if patch.expected_updated_at is not None:
        concurrency.assert_unmodified(conn, "input_usage", "input_usage_id", uid, patch.expected_updated_at)
    quantity = patch.quantity if "quantity" in given and patch.quantity is not None else usage["quantity"]
    try:
        kind = rules.correction_kind(usage["quantity"], quantity)
    except rules.AlreadyCancelled:
        raise AppError(
            INVALID_STATE_TRANSITION, "수량 0으로 정정된 행은 다시 고칠 수 없습니다. 올바른 행을 새로 추가하세요."
        ) from None
    unit = patch.unit if "unit" in given and patch.unit is not None else usage["unit"]
    price_type = (
        patch.unit_price_type if "unit_price_type" in given and patch.unit_price_type else usage["unit_price_type"]
    )
    price = patch.unit_price_amount if "unit_price_amount" in given else usage["unit_price_amount"]
    with conn.begin_nested():
        _apply(
            conn, usage, quantity=quantity, unit=unit, price_type=price_type, price=price, kind=kind,
            reason=patch.reason, actor=ctx.user_id, role=actor_role(ctx), audit_action="UPDATE",
        )
    out = get_usage(conn, uid)
    if not rules.is_cancelled(quantity):
        out["warnings"] = _price_warning(price) + _stock_warnings(conn, farm, usage["material_name"] or "", unit)
    return out


def cancel_usages_for_work_log(
    conn: Connection, work_log_id: uuid.UUID | str, reason: str, actor_user: uuid.UUID, *, actor_role: str | None = None
) -> list[dict[str, Any]]:
    """Public (WO-209 calls it when a work log is cancelled): correct every live usage of the log to quantity 0 with
    its cost row cancelled and its stock deduction zeroed, audited as ``CANCEL``. Rows already at 0 are left alone.
    No permission and no close check here: the caller has judged both for the work log. Returns the cancelled rows."""
    why = (reason or "").strip()
    if not why:
        raise _bad("reason", "required", "사유(reason)는 필수입니다")
    scope = get_work_log_scope(conn, work_log_id)
    done: list[dict[str, Any]] = []
    ids = [
        uuid.UUID(str(r.input_usage_id))
        for r in conn.execute(
            text(
                """SELECT input_usage_id FROM input_usage WHERE work_log_id = :w AND quantity <> 0
                    ORDER BY created_at, input_usage_id"""
            ),
            {"w": scope.work_log_id},
        )
    ]
    with conn.begin_nested():
        for uid in ids:
            usage = _fetch(conn, uid, lock=True)
            _apply(
                conn, usage, quantity=_ZERO, unit=usage["unit"], price_type=usage["unit_price_type"],
                price=usage["unit_price_amount"], kind="CANCEL", reason=why, actor=actor_user, role=actor_role,
                audit_action="CANCEL",
            )
            done.append(get_usage(conn, uid))
    return done
