"""Cost logic (FR-COST-01/05/06/08, FR-EQUIP-03; ADR-0012/0019/0053/0054/0057/0059/0097/0098/0110, BMD-0013).

The service never commits: the router commits once, so the business row and its ``audit_log`` row go together.
Other modules are reached only through their public functions (PD-33): crop cycles through ``app.modules.crop_cycle``,
labor cash through ``app.modules.labor.cost_summary``.

Assumptions (RESULT-WO-301 section 5, conservative defaults):
* A1 one registration is ONE ``cost_log`` row with one ``recognition_basis`` (default MANAGEMENT, ADR-0110 section 3);
  which total a row joins is decided by the ADR-0098 inclusion table in ``rules.is_included``.
* A2 labor cash is ``labor_usage.cash_cost_amount`` (live usages of live logs), never the labor cost rows twice.
* A3 manual = ``cost_origin = 'DIRECT'`` and no usage/stock source. A manual row that names a machine keeps the link in
  ``cost_log.equipment_code_id`` (DDL 29, ADR-0178 section 5; QA-D-091 / ADR-0182 decision 4). Rows written before the
  column existed carry ``source_table = 'equipment_code'`` / ``source_id`` instead and stay readable
  (``_equipment_of``);
  every other source value is an automatic row (409 with guidance).
* A4 ``LAND_RENT_COST`` only on a cycle whose field ``ownership_type`` is ``LEASED`` (FR-COST-06).
* A5 subsidy rows are in neither total; they are reported apart (``subsidy_breakdown``).
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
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
    UNPROCESSABLE,
    VALIDATION_FAILED,
    AppError,
    FieldError,
)
from app.core.permissions import AuthzContext
from app.modules.cost import rules, schemas
from app.modules.crop_cycle import get_cycle_scope, visible_cycle_ids
from app.modules.labor import cost_summary as labor_cost_summary
from app.modules.labor import labor_cash_of_cycles

_ZERO = Decimal(0)
_ROLE_ORDER = (
    "FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "ACCOUNT_MANAGER", "SALES_MANAGER", "CONSULTANT", "SYS_ADMIN",
)
DEFAULT_LIMIT = 100
MAX_LIMIT = 500


def _bad(field: str, code: str, message: str) -> AppError:
    return AppError(VALIDATION_FAILED, message, field_errors=[FieldError(field, code, message)])


def _unprocessable(field: str, message: str) -> AppError:
    return AppError(UNPROCESSABLE, message, field_errors=[FieldError(field, "invalid_value", message)])


def actor_role(ctx: AuthzContext) -> str | None:
    return next((r for r in _ROLE_ORDER if r in ctx.roles), None)


def _uuid(value: uuid.UUID | str) -> uuid.UUID:
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value))
    except ValueError:
        raise AppError(NOT_FOUND, "resource not found") from None


def _uuid_field(field: str, raw: str) -> uuid.UUID:
    try:
        return uuid.UUID(raw)
    except ValueError:
        raise _bad(field, "invalid_uuid", "UUID 형식이 아닙니다") from None


# ---- reads ----------------------------------------------------------------------------------------------------------

_ROW_SQL = """SELECT cl.*, cd.detail_code AS cost_detail_code, cd.detail_name AS cost_detail_name
                FROM cost_log cl LEFT JOIN code_detail cd ON cd.detail_id = cl.cost_detail_code_id"""


@dataclass(frozen=True)
class CostScope:
    """Where a cost row lives; what a gate needs to authorize a call about it."""

    cost_log_id: uuid.UUID
    crop_cycle_id: str
    farm_business_id: uuid.UUID | None
    incurred_date: date | None
    source_table: str | None
    cost_origin: str


def _equipment_of(row: Any) -> Any:
    """The machine a manual row names: the DDL 29 column, else the legacy ``source_table = 'equipment_code'`` link."""
    column = row["equipment_code_id"]
    if column is not None:
        return column
    return row["source_id"] if row["source_table"] == rules.EQUIPMENT_LINK_SOURCE else None


def _present(row: dict[str, Any]) -> dict[str, Any]:
    link = row["source_table"] == rules.EQUIPMENT_LINK_SOURCE
    manual = rules.is_manual(row["source_table"], row["cost_origin"])
    cancelled = row["cancelled_at"] is not None
    return audit.to_jsonable({
        "cost_log_id": row["cost_log_id"], "crop_cycle_id": row["crop_cycle_id"],
        "cost_category": row["cost_category"], "cost_detail_code_id": row["cost_detail_code_id"],
        "cost_detail_code": row["cost_detail_code"], "cost_detail_name": row["cost_detail_name"],
        "cost_origin": row["cost_origin"], "recognition_basis": row["recognition_basis"],
        "allocation_basis": row["allocation_basis"], "allocation_group_id": row["allocation_group_id"],
        "amount": row["amount"], "subsidy_type_code": row["subsidy_type_code"],
        "subsidy_name": row["subsidy_name"],
        "source_table": None if link else row["source_table"], "source_id": None if link else row["source_id"],
        "equipment_code_id": _equipment_of(row),
        "incurred_date": row["incurred_date"], "is_manual": manual, "editable": manual and not cancelled,
        "is_cancelled": cancelled, "cancelled_at": row["cancelled_at"], "cancelled_by": row["cancelled_by"],
        "cancel_reason": row["cancel_reason"], "created_at": row["created_at"], "updated_at": row["updated_at"],
    })


def _fetch(conn: Connection, cost_id: uuid.UUID, *, lock: bool = False) -> dict[str, Any]:
    if lock:
        conn.execute(text("SELECT 1 FROM cost_log WHERE cost_log_id = :i FOR UPDATE"), {"i": cost_id})
    r = conn.execute(text(_ROW_SQL + " WHERE cl.cost_log_id = :i"), {"i": cost_id}).mappings().first()
    if r is None:
        raise AppError(NOT_FOUND, "resource not found")
    return dict(r)


def get_cost_log(conn: Connection, cost_log_id: uuid.UUID | str) -> dict[str, Any]:
    """Public: one cost row as an API-shaped dict (JSON-safe, cancelled rows included). 404 when unknown."""
    return _present(_fetch(conn, _uuid(cost_log_id)))


def get_cost_log_scope(conn: Connection, cost_log_id: uuid.UUID | str) -> CostScope:
    """Public: the cycle, account and date of a cost row (what a gate needs). 404 when unknown."""
    row = conn.execute(
        text(
            """SELECT cl.cost_log_id, cl.crop_cycle_id, cc.farm_business_id, cl.incurred_date, cl.source_table,
                      cl.cost_origin
                 FROM cost_log cl JOIN crop_cycle cc ON cc.crop_cycle_id = cl.crop_cycle_id
                WHERE cl.cost_log_id = :i"""
        ),
        {"i": _uuid(cost_log_id)},
    ).first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    return CostScope(
        uuid.UUID(str(row.cost_log_id)), row.crop_cycle_id,
        None if row.farm_business_id is None else uuid.UUID(str(row.farm_business_id)), row.incurred_date,
        row.source_table, row.cost_origin,
    )


def _where(
    crop_cycle_id: str, date_from: date | None, date_to: date | None, cost_category: str | None,
    cost_origin: str | None, recognition_basis: str | None, include_cancelled: bool,
) -> tuple[str, dict[str, Any]]:
    clauses = ["cl.crop_cycle_id = :c"]
    params: dict[str, Any] = {"c": crop_cycle_id}
    if not include_cancelled:
        clauses.append("cl.cancelled_at IS NULL")
    for column, value, name in (("incurred_date >=", date_from, "df"), ("incurred_date <=", date_to, "dt"),
                                ("cost_category =", cost_category, "cat"), ("cost_origin =", cost_origin, "org"),
                                ("recognition_basis =", recognition_basis, "rb")):
        if value is not None:
            clauses.append(f"cl.{column} :{name}")
            params[name] = value
    return " AND ".join(clauses), params


def list_cost_logs(
    conn: Connection, crop_cycle_id: str, *, date_from: date | None = None, date_to: date | None = None,
    cost_category: str | None = None, cost_origin: str | None = None, recognition_basis: str | None = None,
    include_cancelled: bool = False, limit: int | None = None, offset: int = 0,
) -> list[dict[str, Any]]:
    """Public: the cost rows of one cycle, newest first (incurred date, then creation), cancelled rows left out unless
    asked. ``limit=None`` returns every row (for services); the API always passes a limit."""
    where, params = _where(crop_cycle_id, date_from, date_to, cost_category, cost_origin, recognition_basis,
                           include_cancelled)
    sql = (_ROW_SQL + f" WHERE {where} ORDER BY cl.incurred_date DESC NULLS LAST, cl.created_at DESC, cl.cost_log_id")
    if limit is not None:
        sql += " LIMIT :lim OFFSET :off"
        params.update(lim=limit, off=offset)
    return [_present(dict(r)) for r in conn.execute(text(sql), params).mappings()]


def count_cost_logs(
    conn: Connection, crop_cycle_id: str, *, date_from: date | None = None, date_to: date | None = None,
    cost_category: str | None = None, cost_origin: str | None = None, recognition_basis: str | None = None,
    include_cancelled: bool = False,
) -> int:
    where, params = _where(crop_cycle_id, date_from, date_to, cost_category, cost_origin, recognition_basis,
                           include_cancelled)
    return int(conn.execute(text(f"SELECT count(*) FROM cost_log cl WHERE {where}"), params).scalar_one())


# ---- totals by basis ------------------------------------------------------------------------------------------------

def _facts(conn: Connection, crop_cycle_id: str) -> list[rules.CostFact]:
    rows = conn.execute(
        text(
            """SELECT cl.amount, cl.cost_category, cd.detail_code, cl.recognition_basis, cl.source_table,
                      cl.cost_origin, cl.subsidy_type_code, cl.cancelled_at, cl.source_id, cl.incurred_date,
                      cl.equipment_code_id
                 FROM cost_log cl LEFT JOIN code_detail cd ON cd.detail_id = cl.cost_detail_code_id
                WHERE cl.crop_cycle_id = :c"""
        ),
        {"c": crop_cycle_id},
    )
    return [
        rules.CostFact(
            amount=r.amount, cost_category=r.cost_category, detail_code=r.detail_code,
            recognition_basis=r.recognition_basis, source_table=r.source_table, cost_origin=r.cost_origin,
            subsidy_type_code=r.subsidy_type_code, cancelled=r.cancelled_at is not None,
            equipment_code_id=None if _equipment_of(r._mapping) is None else str(_equipment_of(r._mapping)),
            incurred_date=r.incurred_date,
        )
        for r in rows
    ]


def _labor_cash(conn: Connection, crop_cycle_id: str) -> Decimal:
    """``labor_usage.cash_cost_amount`` of the cycle (live usages of live work logs), through the labor module."""
    return Decimal(str(labor_cost_summary(conn, crop_cycle_id)["cash_cost_amount"]))


def _check_basis(basis: str) -> str:
    if basis not in rules.BASES:
        raise _bad("basis", "invalid_value", "basis는 CASH 또는 MANAGEMENT 중 하나입니다")
    return basis


def cost_total_by_basis(conn: Connection, crop_cycle_id: str, basis: str) -> Decimal:
    """Public: the cost total of one cycle on the cash or the management basis (ADR-0098 inclusion table; labor cash
    from ``labor_usage``; cancelled rows and subsidies out). Exact decimal."""
    b = _check_basis(basis)
    facts = _facts(conn, crop_cycle_id)
    labor_cash = _labor_cash(conn, crop_cycle_id) if b == rules.CASH else _ZERO
    return rules.summarize(facts, b, extra_labor_cash=labor_cash).total


def cost_summary(conn: Connection, crop_cycle_id: str, basis: str = rules.DEFAULT_BASIS) -> dict[str, Any]:
    """Public: both totals of a cycle, the selected one broken down by cost category, and the subsidies apart."""
    b = _check_basis(basis)
    facts = _facts(conn, crop_cycle_id)
    labor_cash = _labor_cash(conn, crop_cycle_id)
    cash = rules.summarize(facts, rules.CASH, extra_labor_cash=labor_cash)
    mgmt = rules.summarize(facts, rules.MANAGEMENT)
    chosen = cash if b == rules.CASH else mgmt
    subsidy: dict[str, Decimal] = {}
    for f in facts:
        if not f.cancelled and f.subsidy_type_code is not None:
            subsidy[f.subsidy_type_code] = subsidy.get(f.subsidy_type_code, _ZERO) + f.amount
    order = {c: i for i, c in enumerate(rules.CATEGORIES)}
    return audit.to_jsonable({
        "crop_cycle_id": crop_cycle_id, "basis": b, "total_amount": chosen.total, "row_count": chosen.row_count,
        "by_category": [
            {"cost_category": k, "amount": v}
            for k, v in sorted(chosen.by_category.items(), key=lambda kv: order.get(kv[0], 99))
        ],
        "cash_total_amount": cash.total, "management_total_amount": mgmt.total,
        "difference_amount": mgmt.total - cash.total,
        "subsidy_breakdown": subsidy, "subsidy_total_amount": sum(subsidy.values(), _ZERO),
    })


# ---- codes ----------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class _Detail:
    detail_id: uuid.UUID
    code: str
    category: str  # class code of the cost item (MATERIAL, ..., ETC)


def _resolve_detail(conn: Connection, raw: str) -> _Detail:
    """A COST_CATEGORY detail (it has a parent class; the five equipment items sit two levels below their class).
    Not a UUID = 400, anything else that does not fit = 422."""
    key = _uuid_field("cost_detail_code_id", raw)
    row = conn.execute(
        text(
            """SELECT cd.detail_id, cd.detail_code, COALESCE(p2.detail_code, p1.detail_code) AS category
                 FROM code_detail cd JOIN code_category cc ON cc.category_id = cd.category_id
                 JOIN code_detail p1 ON p1.detail_id = cd.parent_detail_id
                 LEFT JOIN code_detail p2 ON p2.detail_id = p1.parent_detail_id
                WHERE cd.detail_id = :d AND cc.category_group = 'COST_CATEGORY' AND cd.is_active"""
        ),
        {"d": key},
    ).first()
    if row is None:
        raise _unprocessable("cost_detail_code_id", "비용 항목 코드(COST_CATEGORY 상세)가 아닙니다")
    return _Detail(uuid.UUID(str(row.detail_id)), row.detail_code, row.category)


def _resolve_equipment(conn: Connection, raw: str) -> uuid.UUID:
    key = _uuid_field("equipment_code_id", raw)
    row = conn.execute(
        text(
            """SELECT cd.detail_id FROM code_detail cd JOIN code_category cc ON cc.category_id = cd.category_id
                WHERE cd.detail_id = :d AND cc.category_group = 'EQUIPMENT_TYPE' AND cd.parent_detail_id IS NOT NULL
                  AND cd.is_active"""
        ),
        {"d": key},
    ).first()
    if row is None:
        raise _unprocessable("equipment_code_id", "장비 코드는 장비 유형(EQUIPMENT_TYPE)의 상세코드여야 합니다")
    return uuid.UUID(str(row.detail_id))


def check_equipment_code(conn: Connection, equipment_code_id: uuid.UUID | None) -> None:
    """Public: ``None`` passes; otherwise the id must be an EQUIPMENT_TYPE detail (422, the same rule as a cost row)."""
    if equipment_code_id is not None:
        _resolve_equipment(conn, str(equipment_code_id))


def _check_item_rules(
    conn: Connection, detail: _Detail, basis: str, equipment_linked: bool, crop_cycle_id: str
) -> None:
    if detail.code == rules.DEPRECIATION_CODE and basis == rules.CASH:  # ADR-0098: non-cash
        raise _unprocessable(
            "recognition_basis", "감가상각비는 현금 지출이 아니므로 현금 기준(CASH)으로 기록할 수 없습니다"
        )
    if equipment_linked and detail.code not in rules.EQUIPMENT_CODES:
        raise _unprocessable(
            "equipment_code_id", "장비는 장비비 항목(감가상각·연료·수리·보험·임차)에만 지정할 수 있습니다"
        )
    if detail.code == rules.LAND_RENT_CODE:
        owned = conn.execute(
            text(
                """SELECT f.ownership_type FROM crop_cycle cc JOIN field f ON f.field_id = cc.field_id
                    WHERE cc.crop_cycle_id = :c"""
            ),
            {"c": crop_cycle_id},
        ).scalar()
        if owned != "LEASED":
            raise _unprocessable(
                "cost_detail_code_id", "임차료(LAND_RENT_COST)는 임대 필지의 작형에만 기록할 수 있습니다"
            )


# ---- create (FR-COST-05, FR-COST-06, FR-EQUIP-03) ------------------------------------------------------------

def _snapshot(row: dict[str, Any]) -> dict[str, Any]:
    keys = ("cost_log_id", "crop_cycle_id", "cost_category", "cost_detail_code_id", "cost_origin", "recognition_basis",
            "amount", "incurred_date", "source_table", "source_id", "cancelled_at", "cancel_reason", "updated_at")
    return {k: row[k] for k in keys}


def create_cost_log(
    conn: Connection, ctx: AuthzContext, body: schemas.CostCreate
) -> dict[str, Any]:
    """Public: register one manual cost row (one row, one basis). ``ctx`` must hold COST_CREATE for the account of the
    cycle (the router did that). Closed month (by the incurred date) or season is 409 with the reopen guidance."""
    scope = get_cycle_scope(conn, body.crop_cycle_id)
    farm = scope.farm_business_id
    if farm is None:
        raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다")
    if body.cost_category not in rules.CATEGORIES:
        raise _bad("cost_category", "invalid_value", f"비용 분류는 {', '.join(rules.CATEGORIES)} 중 하나입니다")
    basis = body.recognition_basis if body.recognition_basis is not None else rules.DEFAULT_BASIS
    if basis not in rules.BASES:
        raise _bad("recognition_basis", "invalid_value", "recognition_basis는 CASH 또는 MANAGEMENT 중 하나입니다")
    detail = _resolve_detail(conn, body.cost_detail_code_id)
    if detail.category != body.cost_category:
        raise _unprocessable("cost_detail_code_id", "비용 항목이 비용 분류에 속하지 않습니다")
    equipment_id = _resolve_equipment(conn, body.equipment_code_id) if body.equipment_code_id is not None else None
    _check_item_rules(conn, detail, basis, equipment_id is not None, body.crop_cycle_id)
    close_guard.assert_open(conn, farm, year_month=body.incurred_date, crop_cycle_id=body.crop_cycle_id)
    with conn.begin_nested():
        # business duplicate guard (a retry with a NEW Idempotency-Key must not book the same cost twice): a live
        # manual row with the same cycle, item, amount, date, basis and machine is refused (RESULT-WO-301 assumption)
        conn.execute(text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": f"cost:{body.crop_cycle_id}"})
        dup = conn.execute(
            text(
                """SELECT 1 FROM cost_log WHERE crop_cycle_id = :c AND cost_detail_code_id = :d AND amount = :a
                      AND incurred_date = :i AND recognition_basis = :b AND cost_origin = 'DIRECT'
                      AND cancelled_at IS NULL AND subsidy_type_code IS NULL
                      AND (source_table IS NULL OR source_table = :legacy)
                      AND COALESCE(equipment_code_id, CASE WHEN source_table = :legacy THEN source_id END)
                          IS NOT DISTINCT FROM :eq LIMIT 1"""
            ),
            {"c": body.crop_cycle_id, "d": detail.detail_id, "a": body.amount, "i": body.incurred_date, "b": basis,
             "legacy": rules.EQUIPMENT_LINK_SOURCE, "eq": equipment_id},
        ).first()
        if dup is not None:
            raise AppError(
                CONFLICT, "같은 작형·항목·금액·발생일의 비용이 이미 등록되어 있습니다. 중복 등록을 확인하세요."
            )
        cid = uuid.UUID(str(conn.execute(
            text(
                """INSERT INTO cost_log (crop_cycle_id, cost_category, cost_detail_code_id, cost_origin, amount,
                                         equipment_code_id, incurred_date, recognition_basis)
                   VALUES (:c, :cat, :d, 'DIRECT', :a, :eq, :i, :b) RETURNING cost_log_id"""
            ),
            {"c": body.crop_cycle_id, "cat": body.cost_category, "d": detail.detail_id, "a": body.amount,
             "eq": equipment_id, "i": body.incurred_date, "b": basis},
        ).scalar_one()))
        after = _snapshot(_fetch(conn, cid))
        audit.record(conn, "cost_log", cid, "CREATE", None, after, None, ctx.user_id, actor_role(ctx))
    return get_cost_log(conn, cid)


# ---- correction and cancel (FR-COST-08) ----------------------------------------------------------------------

def _assert_editable(row: dict[str, Any]) -> None:
    if row["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "이미 취소된 비용은 정정할 수 없습니다. 취소는 되돌릴 수 없습니다.")
    block = rules.edit_block_reason(row["source_table"], row["cost_origin"])
    if block is not None:
        raise AppError(INVALID_STATE_TRANSITION, block)


def _assert_open_for(conn: Connection, farm: uuid.UUID | None, crop_cycle_id: str, *days: date | None) -> None:
    if farm is None:
        raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다")
    months = sorted({d.strftime("%Y-%m") for d in days if d is not None})
    for ym in months:
        close_guard.assert_open(conn, farm, year_month=ym, crop_cycle_id=crop_cycle_id)
    if not months:
        close_guard.assert_open(conn, farm, crop_cycle_id=crop_cycle_id)


def update_cost_log(
    conn: Connection, ctx: AuthzContext, cost_log_id: uuid.UUID | str, patch: schemas.CostPatch
) -> dict[str, Any]:
    """Public: correct the item, amount and/or date of a manual row before the close, with a reason and an audit row
    (before/after). Automatic and allocated rows are 409 with guidance. ``ctx`` holds COST_CREATE for the account."""
    given = patch.model_fields_set
    for name in ("cost_detail_code_id", "amount", "incurred_date"):
        if name in given and getattr(patch, name) is None:
            raise _bad(name, "null_not_allowed", f"{name} 은(는) null 로 지울 수 없습니다")
    if not given & {"cost_detail_code_id", "amount", "incurred_date"}:
        raise _bad("amount", "nothing_to_change", "수정할 값이 없습니다")
    cid = _uuid(cost_log_id)
    scope = get_cost_log_scope(conn, cid)
    row = _fetch(conn, cid, lock=True)
    _assert_editable(row)
    new_date = patch.incurred_date if "incurred_date" in given else row["incurred_date"]
    _assert_open_for(conn, scope.farm_business_id, scope.crop_cycle_id, row["incurred_date"], new_date)
    if patch.expected_updated_at is not None:
        concurrency.assert_unmodified(conn, "cost_log", "cost_log_id", cid, patch.expected_updated_at)
    detail_id, category = row["cost_detail_code_id"], row["cost_category"]
    if "cost_detail_code_id" in given and patch.cost_detail_code_id is not None:
        detail = _resolve_detail(conn, patch.cost_detail_code_id)
        _check_item_rules(
            conn, detail, row["recognition_basis"], _equipment_of(row) is not None,
            scope.crop_cycle_id,
        )
        detail_id, category = detail.detail_id, detail.category
    amount = patch.amount if "amount" in given and patch.amount is not None else row["amount"]
    if (detail_id, amount, new_date) == (row["cost_detail_code_id"], row["amount"], row["incurred_date"]):
        raise _bad("amount", "no_change", "현재 값과 같아 정정할 내용이 없습니다")
    before = _snapshot(row)
    with conn.begin_nested():
        conn.execute(
            text(
                """UPDATE cost_log SET cost_detail_code_id = :d, cost_category = :cat, amount = :a,
                          incurred_date = :i, updated_at = now() WHERE cost_log_id = :c"""
            ),
            {"d": detail_id, "cat": category, "a": amount, "i": new_date, "c": cid},
        )
        audit.record(conn, "cost_log", cid, "UPDATE", before, _snapshot(_fetch(conn, cid)), patch.reason, ctx.user_id,
                     actor_role(ctx))
    return get_cost_log(conn, cid)


def cancel_cost_log(
    conn: Connection, ctx: AuthzContext, cost_log_id: uuid.UUID | str, body: schemas.CostCancel
) -> dict[str, Any]:
    """Public: cancel a manual row (pattern A: ``cancelled_at/by/cancel_reason`` + audit; never deleted; out of every
    aggregate). Automatic and allocated rows are 409 with guidance; a second cancel is 409."""
    cid = _uuid(cost_log_id)
    scope = get_cost_log_scope(conn, cid)
    row = _fetch(conn, cid, lock=True)
    _assert_editable(row)
    _assert_open_for(conn, scope.farm_business_id, scope.crop_cycle_id, row["incurred_date"])
    if body.expected_updated_at is not None:
        concurrency.assert_unmodified(conn, "cost_log", "cost_log_id", cid, body.expected_updated_at)
    with conn.begin_nested():
        cancel.cancel_with_columns(
            conn, "cost_log", "cost_log_id", cid, reason=body.reason, actor_user=ctx.user_id, actor_role=actor_role(ctx)
        )
    return get_cost_log(conn, cid)


# ---- equipment views (FR-EQUIP-03) ---------------------------------------------------------------------------

def _equipment_filters(
    farm: uuid.UUID, ctx: AuthzContext, conn: Connection, equipment_code_id: uuid.UUID | None
) -> tuple[list[str], dict[str, Any]]:
    """The account, the machine and the cycles the caller may see (ASSIGNED_FIELDS narrows to assigned cycles)."""
    clauses = ["cc.farm_business_id = :farm"]
    params: dict[str, Any] = {"farm": farm}
    if equipment_code_id is not None:
        clauses.append("eu.equipment_code_id = :eq")
        params["eq"] = equipment_code_id
    visible = visible_cycle_ids(conn, ctx)
    if visible is not None:
        clauses.append("cc.crop_cycle_id = ANY(CAST(:vis AS text[]))")
        params["vis"] = sorted(visible)
    return clauses, params


def equipment_usage_history(
    conn: Connection, ctx: AuthzContext, farm_business_id: uuid.UUID, *, equipment_code_id: uuid.UUID | None = None,
    date_from: date | None = None, date_to: date | None = None, include_cancelled: bool = False,
    limit: int = DEFAULT_LIMIT, offset: int = 0,
) -> dict[str, Any]:
    """Public: the usage history of one account's machines (one machine when named) by work date, newest first. Zero
    rows and rows of cancelled work logs are left out unless ``include_cancelled``. Not an aggregate (DG-10)."""
    clauses, params = _equipment_filters(farm_business_id, ctx, conn, equipment_code_id)
    if date_from is not None:
        clauses.append("wl.log_date >= :df")
        params["df"] = date_from
    if date_to is not None:
        clauses.append("wl.log_date <= :dt")
        params["dt"] = date_to
    if not include_cancelled:
        clauses.append("wl.cancelled_at IS NULL")
        clauses.append("NOT ((eu.usage_hours IS NULL OR eu.usage_hours = 0) "
                       "AND (eu.usage_area_m2 IS NULL OR eu.usage_area_m2 = 0))")
    where = " AND ".join(clauses)
    base = """FROM equipment_usage eu JOIN work_log wl ON wl.work_log_id = eu.work_log_id
              JOIN crop_cycle cc ON cc.crop_cycle_id = wl.crop_cycle_id
              LEFT JOIN code_detail cd ON cd.detail_id = eu.equipment_code_id"""
    total = int(conn.execute(text(f"SELECT count(*) {base} WHERE {where}"), params).scalar_one())
    rows = conn.execute(
        text(
            f"""SELECT eu.*, wl.log_date, wl.crop_cycle_id, wl.cancelled_at AS log_cancelled_at,
                       cd.detail_code AS equipment_code {base} WHERE {where}
                 ORDER BY wl.log_date DESC, eu.created_at DESC, eu.equipment_usage_id LIMIT :lim OFFSET :off"""
        ),
        {**params, "lim": limit, "off": offset},
    ).mappings()
    items = [
        audit.to_jsonable({
            "equipment_usage_id": r["equipment_usage_id"], "work_log_id": r["work_log_id"],
            "crop_cycle_id": r["crop_cycle_id"], "log_date": r["log_date"],
            "equipment_code_id": r["equipment_code_id"], "equipment_code": r["equipment_code"],
            "equipment_name": r["equipment_name"], "ownership_type": r["ownership_type"],
            "usage_hours": r["usage_hours"], "usage_area_m2": r["usage_area_m2"], "rate_basis": r["rate_basis"],
            "unit_rate_amount": r["unit_rate_amount"], "total_cost_amount": r["total_cost_amount"],
            "is_cancelled": r["log_cancelled_at"] is not None or (
                (r["usage_hours"] in (None, 0)) and (r["usage_area_m2"] in (None, 0))),
        })
        for r in rows
    ]
    return {"items": items, "total": total, "limit": limit, "offset": offset}


def equipment_cost_summary(
    conn: Connection, ctx: AuthzContext, farm_business_id: uuid.UUID, *, equipment_code_id: uuid.UUID | None = None,
    date_from: date | None = None, date_to: date | None = None,
) -> dict[str, Any]:
    """Public: per machine (or all machines of the account) and period: the five ADR-0053 cost items from ``cost_log``
    (always five rows, rental apart from the owned-machine items) next to the variable cost of the uses."""
    link = (
        "COALESCE(cl.equipment_code_id, CASE cl.source_table WHEN 'equipment_code' THEN cl.source_id "
        "WHEN 'equipment_usage' THEN eu.equipment_code_id END)"
    )
    clauses, params = ["cc.farm_business_id = :farm", "cl.cancelled_at IS NULL", "cd.detail_code = ANY(:codes)"], {
        "farm": farm_business_id, "codes": list(rules.HOLDING_CODES)}
    if equipment_code_id is not None:
        clauses.append(f"({link}) = :eq")
        params["eq"] = equipment_code_id
    for sql, name, value in (("cl.incurred_date >= :df", "df", date_from), ("cl.incurred_date <= :dt", "dt", date_to)):
        if value is not None:
            clauses.append(sql)
            params[name] = value
    visible = visible_cycle_ids(conn, ctx)
    if visible is not None:
        clauses.append("cc.crop_cycle_id = ANY(CAST(:vis AS text[]))")
        params["vis"] = sorted(visible)
    facts = [
        rules.CostFact(
            amount=r.amount, cost_category=r.cost_category, detail_code=r.detail_code,
            recognition_basis=r.recognition_basis, source_table=r.source_table, cost_origin=r.cost_origin,
            subsidy_type_code=r.subsidy_type_code, cancelled=False, incurred_date=r.incurred_date,
        )
        for r in conn.execute(
            text(
                f"""SELECT cl.amount, cl.cost_category, cd.detail_code, cl.recognition_basis, cl.source_table,
                           cl.cost_origin, cl.subsidy_type_code, cl.incurred_date
                      FROM cost_log cl JOIN crop_cycle cc ON cc.crop_cycle_id = cl.crop_cycle_id
                      JOIN code_detail cd ON cd.detail_id = cl.cost_detail_code_id
                      LEFT JOIN equipment_usage eu ON cl.source_table = 'equipment_usage'
                                                   AND eu.equipment_usage_id = cl.source_id
                     WHERE {' AND '.join(clauses)}"""
            ),
            params,
        )
    ]
    holding = rules.summarize_holding(facts)
    names = {
        r.detail_code: r.detail_name
        for r in conn.execute(
            text(
                """SELECT cd.detail_code, cd.detail_name FROM code_detail cd
                     JOIN code_category cc ON cc.category_id = cd.category_id
                    WHERE cc.category_group = 'COST_CATEGORY' AND cd.detail_code = ANY(:codes)"""
            ),
            {"codes": list(rules.HOLDING_CODES)},
        )
    }
    usage = _usage_totals(conn, ctx, farm_business_id, equipment_code_id, date_from, date_to)
    return audit.to_jsonable({
        "farm_business_id": farm_business_id, "equipment_code_id": equipment_code_id, "period_from": date_from,
        "period_to": date_to,
        "holding_costs": [
            {"cost_detail_code": i.detail_code, "cost_detail_name": names.get(i.detail_code, i.detail_code),
             "kind": i.kind, "amount": i.amount, "row_count": i.row_count}
            for i in holding.items
        ],
        "owned_holding_total": holding.owned_total, "rental_total": holding.rental_total,
        "holding_total": holding.total, "usage": usage,
    })


def _usage_totals(
    conn: Connection, ctx: AuthzContext, farm: uuid.UUID, equipment_code_id: uuid.UUID | None, date_from: date | None,
    date_to: date | None,
) -> dict[str, Any]:
    clauses, params = _equipment_filters(farm, ctx, conn, equipment_code_id)
    clauses += ["wl.cancelled_at IS NULL", "NOT ((eu.usage_hours IS NULL OR eu.usage_hours = 0) "
                "AND (eu.usage_area_m2 IS NULL OR eu.usage_area_m2 = 0))"]
    for sql, name, value in (("wl.log_date >= :df", "df", date_from), ("wl.log_date <= :dt", "dt", date_to)):
        if value is not None:
            clauses.append(sql)
            params[name] = value
    rows = conn.execute(
        text(
            f"""SELECT eu.ownership_type, count(*) AS n, COALESCE(sum(eu.usage_hours), 0) AS hours,
                       COALESCE(sum(eu.usage_area_m2), 0) AS area, COALESCE(sum(eu.total_cost_amount), 0) AS cost
                  FROM equipment_usage eu JOIN work_log wl ON wl.work_log_id = eu.work_log_id
                  JOIN crop_cycle cc ON cc.crop_cycle_id = wl.crop_cycle_id
                 WHERE {' AND '.join(clauses)} GROUP BY eu.ownership_type ORDER BY eu.ownership_type DESC"""
        ),
        params,
    ).all()
    return {
        "usage_count": sum(r.n for r in rows), "usage_hours": sum((r.hours for r in rows), _ZERO),
        "usage_area_m2": sum((r.area for r in rows), _ZERO), "total_cost_amount": sum((r.cost for r in rows), _ZERO),
        "by_ownership": [
            {"ownership_type": r.ownership_type, "usage_count": r.n, "usage_hours": r.hours,
             "usage_area_m2": r.area, "total_cost_amount": r.cost}
            for r in rows
        ],
    }


def cost_totals_of_cycles(conn: Connection, crop_cycle_ids: list[str]) -> dict[str, dict[str, Decimal]]:
    """Public (ADR-0183, WO-438): ``cost_total_by_basis`` for BOTH bases of many cycles in a constant number of
    statements (no N+1): ``{cycle_id: {"CASH": total, "MANAGEMENT": total}}`` by the same inclusion table as
    ``rules.is_included`` (ADR-0098; cancelled and subsidy rows out, labor cash from ``labor_usage``). Cycles without
    any row are absent (their totals are 0)."""
    if not crop_cycle_ids:
        return {}
    rows = conn.execute(
        text(
            """SELECT cl.crop_cycle_id,
                      COALESCE(SUM(cl.amount) FILTER (WHERE COALESCE(CASE
                          WHEN cl.source_table = 'labor_usage' THEN false
                          WHEN cl.cost_category = 'MATERIAL' THEN cl.recognition_basis = 'CASH'
                          WHEN cd.detail_code = 'DEPRECIATION_COST' THEN false
                          ELSE true END, false)), 0) AS cash,
                      COALESCE(SUM(cl.amount) FILTER (WHERE COALESCE(CASE
                          WHEN cl.source_table = 'labor_usage' THEN true
                          WHEN cl.cost_category = 'MATERIAL' THEN cl.recognition_basis = 'MANAGEMENT'
                          ELSE true END, false)), 0) AS management
                 FROM cost_log cl LEFT JOIN code_detail cd ON cd.detail_id = cl.cost_detail_code_id
                WHERE cl.crop_cycle_id = ANY(CAST(:ids AS text[])) AND cl.cancelled_at IS NULL
                  AND cl.subsidy_type_code IS NULL
                GROUP BY cl.crop_cycle_id"""
        ),
        {"ids": list(crop_cycle_ids)},
    ).mappings()
    out = {
        r["crop_cycle_id"]: {rules.CASH: Decimal(r["cash"]), rules.MANAGEMENT: Decimal(r["management"])}
        for r in rows
    }
    for cid, cash in labor_cash_of_cycles(conn, crop_cycle_ids).items():
        out.setdefault(cid, {rules.CASH: _ZERO, rules.MANAGEMENT: _ZERO})[rules.CASH] += cash
    return out
