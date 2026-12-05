"""Shared-cost allocation (FR-COST-03, FR-COST-09; ADR-0012, ADR-0054 pattern B', ADR-0059, ADR-0098, ADR-0110).

The service never commits: the router commits once, so the rows and the ``audit_log`` row go together and a failure in
the middle rolls the whole group back. Other modules are reached only through their public functions (PD-33): crop
cycles through ``app.modules.crop_cycle``, single cost rows through ``app.modules.cost``.

Assumptions (RESULT-WO-302, conservative defaults where no ADR decides):
* A1 an allocation group is the set of ``cost_log`` rows (``cost_origin = 'ALLOCATED'``) with one
  ``allocation_group_id``: one row per target cycle, one ``recognition_basis`` (default MANAGEMENT, ADR-0110 section 3),
  one date, one cost item. There is no group table (API spec DDL 2). The audit row of a group change is one row with
  ``entity_type = 'cost_log'`` and the group id as ``entity_id``; before/after hold the whole group.
* A2 bases ``AREA`` / ``PERIOD`` / ``USAGE``; ``USAGE`` has no figure to read, so the per-cycle amounts must be named.
  The remainder of the cents goes to the largest weight (see ``rules``).
* A3 the incurred date is optional in the body and defaults to today (Asia/Seoul): the close check and the monthly
  aggregation need a date, and the API spec body has none.
* A4 a re-allocation keeps the date, the cost item and the recognition basis of the group; it changes the total, the
  basis and the targets only.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import audit, close_guard
from app.core.errors import (
    CONCURRENT_UPDATE,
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
from app.modules.cost import get_cost_log
from app.modules.cost_allocation import rules, schemas
from app.modules.crop_cycle import ensure_cycle_access, get_cycle_scope

_ROLE_ORDER = (
    "FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "ACCOUNT_MANAGER", "SALES_MANAGER", "CONSULTANT", "SYS_ADMIN",
)
DEPRECIATION_CODE = "DEPRECIATION_COST"
LAND_RENT_CODE = "LAND_RENT_COST"
_ZERO = Decimal(0)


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


def _today() -> date:
    return datetime.now(ZoneInfo("Asia/Seoul")).date()


# --------------------------------------------------------------------------------------------------------------------

_ROWS_SQL = """SELECT cl.cost_log_id, cl.crop_cycle_id, cl.cost_category, cl.cost_detail_code_id, cl.allocation_basis,
                      cl.recognition_basis, cl.amount, cl.incurred_date, cl.updated_at, cl.cancelled_at,
                      cd.detail_code AS cost_detail_code
                 FROM cost_log cl LEFT JOIN code_detail cd ON cd.detail_id = cl.cost_detail_code_id
                WHERE cl.allocation_group_id = :g AND cl.cost_origin = 'ALLOCATED'
                ORDER BY cl.crop_cycle_id"""


def _group_rows(conn: Connection, group_id: uuid.UUID, *, lock: bool = False) -> list[dict[str, Any]]:
    if lock:
        conn.execute(
            text("SELECT 1 FROM cost_log WHERE allocation_group_id = :g AND cost_origin = 'ALLOCATED' FOR UPDATE"),
            {"g": group_id},
        ).all()
    rows = [dict(r) for r in conn.execute(text(_ROWS_SQL), {"g": group_id}).mappings()]
    if not rows:
        raise AppError(NOT_FOUND, "resource not found")
    return rows


def _snapshot(group_id: uuid.UUID, rows: list[dict[str, Any]]) -> dict[str, Any]:
    """What the audit row keeps of a group: the total, the basis, the state and every row's amount."""
    return audit.to_jsonable({
        "allocation_group_id": group_id,
        "amount": sum((r["amount"] for r in rows), _ZERO),
        "allocation_basis": rows[0]["allocation_basis"],
        "is_cancelled": all(r["cancelled_at"] is not None for r in rows),
        "items": [
            {"cost_log_id": r["cost_log_id"], "crop_cycle_id": r["crop_cycle_id"], "amount": r["amount"],
             "cancelled_at": r["cancelled_at"]}
            for r in rows
        ],
    })


def _present(conn: Connection, group_id: uuid.UUID, rows: list[dict[str, Any]]) -> dict[str, Any]:
    first = rows[0]
    return audit.to_jsonable({
        "allocation_group_id": group_id,
        "cost_category": first["cost_category"], "cost_detail_code_id": first["cost_detail_code_id"],
        "cost_detail_code": first["cost_detail_code"], "allocation_basis": first["allocation_basis"],
        "recognition_basis": first["recognition_basis"], "incurred_date": first["incurred_date"],
        "amount": sum((r["amount"] for r in rows), _ZERO),
        "live_amount": rules.live_total((r["amount"], r["cancelled_at"] is not None) for r in rows),
        "is_cancelled": all(r["cancelled_at"] is not None for r in rows),
        "updated_at": max(r["updated_at"] for r in rows),
        "items": [get_cost_log(conn, r["cost_log_id"]) for r in rows],
    })


def get_allocation_group(conn: Connection, allocation_group_id: uuid.UUID | str) -> dict[str, Any]:
    """Public: one allocation group as an API-shaped dict (JSON-safe, the rows of every target cycle, cancelled
    included). 404 when unknown."""
    gid = _uuid(allocation_group_id)
    return _present(conn, gid, _group_rows(conn, gid))


def list_allocations_of_cycle(
    conn: Connection, crop_cycle_id: str, *, include_cancelled: bool = False
) -> list[dict[str, Any]]:
    """Public: the allocations that charge a cycle, newest first; ``amount`` is the share of THIS cycle,
    ``group_amount`` the total of the group. Cancelled groups are left out unless asked."""
    rows = conn.execute(
        text(
            """SELECT cl.allocation_group_id, cl.cost_log_id, cl.crop_cycle_id, cl.amount, cl.allocation_basis,
                      cl.cost_category, cl.recognition_basis, cl.incurred_date, cl.cancelled_at, cd.detail_code,
                      (SELECT sum(x.amount) FROM cost_log x WHERE x.allocation_group_id = cl.allocation_group_id
                          AND x.cost_origin = 'ALLOCATED') AS group_amount
                 FROM cost_log cl LEFT JOIN code_detail cd ON cd.detail_id = cl.cost_detail_code_id
                WHERE cl.crop_cycle_id = :c AND cl.cost_origin = 'ALLOCATED' AND cl.allocation_group_id IS NOT NULL
                  AND (:inc OR cl.cancelled_at IS NULL)
                ORDER BY cl.incurred_date DESC NULLS LAST, cl.created_at DESC, cl.cost_log_id"""
        ),
        {"c": crop_cycle_id, "inc": include_cancelled},
    ).mappings()
    return [
        audit.to_jsonable({
            "allocation_group_id": r["allocation_group_id"], "cost_log_id": r["cost_log_id"],
            "crop_cycle_id": r["crop_cycle_id"], "amount": r["amount"], "group_amount": r["group_amount"],
            "allocation_basis": r["allocation_basis"], "cost_category": r["cost_category"],
            "cost_detail_code": r["detail_code"], "recognition_basis": r["recognition_basis"],
            "incurred_date": r["incurred_date"], "is_cancelled": r["cancelled_at"] is not None,
        })
        for r in rows
    ]


# --------------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class _Detail:
    detail_id: uuid.UUID
    code: str
    category: str


def _resolve_detail(conn: Connection, raw: str) -> _Detail:
    """A COST_CATEGORY detail (it has a parent class; the equipment items sit two levels below). Not a UUID = 400,
    anything else that does not fit = 422."""
    try:
        key = uuid.UUID(raw)
    except ValueError:
        raise _bad("cost_detail_code_id", "invalid_uuid", "UUID 형식이 아닙니다") from None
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


def _check_item(conn: Connection, detail: _Detail, basis: str, targets: list[str]) -> None:
    if detail.code == DEPRECIATION_CODE and basis == "CASH":  # ADR-0098: non-cash
        raise _unprocessable(
            "recognition_basis", "감가상각비는 현금 지출이 아니므로 현금 기준(CASH)으로 기록할 수 없습니다"
        )
    if detail.code == LAND_RENT_CODE:
        owned = conn.execute(
            text(
                """SELECT count(*) FROM crop_cycle cc JOIN field f ON f.field_id = cc.field_id
                    WHERE cc.crop_cycle_id = ANY(CAST(:t AS text[])) AND f.ownership_type IS DISTINCT FROM 'LEASED'"""
            ),
            {"t": targets},
        ).scalar_one()
        if owned:
            raise _unprocessable(
                "cost_detail_code_id", "임차료(LAND_RENT_COST)는 임대 필지의 작형에만 배분할 수 있습니다"
            )


def _weights(conn: Connection, basis: str, targets: list[str]) -> list[tuple[str, Decimal]]:
    """Weights of the targets for AREA / PERIOD, in target order. Missing data is a 422 with the way out."""
    rows = {
        r.crop_cycle_id: r
        for r in conn.execute(
            text(
                """SELECT crop_cycle_id, cultivation_area_m2,
                          COALESCE(actual_start_date, planned_start_date) AS start_d, end_date
                     FROM crop_cycle WHERE crop_cycle_id = ANY(CAST(:t AS text[]))"""
            ),
            {"t": targets},
        )
    }
    out: list[tuple[str, Decimal]] = []
    for cid in targets:
        r = rows[cid]
        if basis == rules.AREA:
            if r.cultivation_area_m2 is None or Decimal(str(r.cultivation_area_m2)) <= 0:
                raise _unprocessable(
                    "target_crop_cycle_ids",
                    "재배면적이 없는 작형이 있어 면적 기준으로 나눌 수 없습니다. "
                    "작형별 배분 금액(allocated_amounts)을 직접 지정하세요",
                )
            out.append((cid, Decimal(str(r.cultivation_area_m2))))
        else:
            if r.start_d is None or r.end_date is None or r.end_date < r.start_d:
                raise _unprocessable(
                    "target_crop_cycle_ids",
                    "재배 시작일·종료일이 없는 작형이 있어 기간 기준으로 나눌 수 없습니다. "
                    "작형별 배분 금액(allocated_amounts)을 직접 지정하세요",
                )
            out.append((cid, Decimal(rules.period_days(r.start_d, r.end_date))))
    return out


def _shares(
    conn: Connection, total: Decimal, basis: str, targets: list[str],
    explicit: list[schemas.AllocatedAmount] | None,
) -> dict[str, Decimal]:
    if explicit is not None:
        named = {a.crop_cycle_id: a.amount for a in explicit}
        if len(named) != len(explicit):
            raise _bad("allocated_amounts", "duplicate", "같은 작형이 두 번 지정되었습니다")
        try:
            return rules.check_explicit_amounts(total, targets, named)
        except ValueError as exc:
            raise _unprocessable("allocated_amounts", f"작형별 배분 금액이 맞지 않습니다: {exc}") from None
    if basis == rules.USAGE:
        raise _unprocessable(
            "allocated_amounts",
            "사용량 기준은 읽어 올 수치가 없어 작형별 배분 금액(allocated_amounts)을 지정해야 합니다",
        )
    return rules.split_by_weights(total, _weights(conn, basis, targets))


def _assert_open(conn: Connection, farm: uuid.UUID, day: date | None, targets: list[str]) -> None:
    """Closed month (by the incurred date) or closed season of ANY target rejects the whole call (409 + guidance)."""
    for cid in targets:
        if day is not None:
            close_guard.assert_open(conn, farm, year_month=day, crop_cycle_id=cid)
        else:
            close_guard.assert_open(conn, farm, crop_cycle_id=cid)


def _farm_of_targets(conn: Connection, ctx: AuthzContext, targets: list[str]) -> uuid.UUID:
    farms = set()
    for cid in targets:
        try:
            farms.add(get_cycle_scope(conn, cid).farm_business_id)
        except AppError:
            raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다") from None
    farm = next(iter(farms)) if len(farms) == 1 else None
    if farm is None or farm not in ctx.farm_business_ids:
        raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다")
    for cid in targets:
        ensure_cycle_access(conn, ctx, cid)
    return farm


# --------------------------------------------------------------------------------------------------------------------

def create_allocation(conn: Connection, ctx: AuthzContext, body: schemas.AllocationCreate) -> dict[str, Any]:
    """Public: split a shared cost over the target cycles, one ``ALLOCATED`` row per cycle with a common group id.
    ``ctx`` must hold COST_CREATE for the account of the targets (the router did that). A closed month or season of any
    target is 409 with the reopen guidance, nothing is written."""
    targets = list(body.target_crop_cycle_ids)
    farm = _farm_of_targets(conn, ctx, targets)
    basis = body.recognition_basis if body.recognition_basis is not None else "MANAGEMENT"
    detail = _resolve_detail(conn, body.cost_detail_code_id)
    if detail.category != body.cost_category:
        raise _unprocessable("cost_detail_code_id", "비용 항목이 비용 분류에 속하지 않습니다")
    _check_item(conn, detail, basis, targets)
    day = body.incurred_date or _today()
    shares = _shares(conn, body.amount, body.allocation_basis, targets, body.allocated_amounts)
    _assert_open(conn, farm, day, targets)
    conn.execute(text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": f"cost-allocation:{farm}"})
    _refuse_duplicate(conn, detail.detail_id, day, body.allocation_basis, basis, targets, body.amount)
    gid = uuid.uuid4()
    for cid in targets:
        conn.execute(
            text(
                """INSERT INTO cost_log (crop_cycle_id, cost_category, cost_detail_code_id, cost_origin,
                                         allocation_basis, allocation_group_id, amount, incurred_date,
                                         recognition_basis)
                   VALUES (:c, :cat, :d, 'ALLOCATED', :b, :g, :a, :i, :rb)"""
            ),
            {"c": cid, "cat": body.cost_category, "d": detail.detail_id, "b": body.allocation_basis, "g": gid,
             "a": shares[cid], "i": day, "rb": basis},
        )
    rows = _group_rows(conn, gid)
    audit.record(conn, "cost_log", gid, "CREATE", None, _snapshot(gid, rows), None, ctx.user_id, actor_role(ctx))
    return _present(conn, gid, rows)


def _refuse_duplicate(
    conn: Connection, detail_id: uuid.UUID, day: date, alloc_basis: str, rec_basis: str, targets: list[str],
    total: Decimal,
) -> None:
    """A retry with a NEW Idempotency-Key must not book the same shared cost twice: a live group over the same targets
    with the same item, date, basis and total is refused (RESULT-WO-302 assumption, same idea as the cost module)."""
    candidates = conn.execute(
        text(
            """SELECT DISTINCT allocation_group_id FROM cost_log
                WHERE cost_origin = 'ALLOCATED' AND cancelled_at IS NULL AND cost_detail_code_id = :d
                  AND incurred_date = :i AND allocation_basis = :b AND recognition_basis = :rb
                  AND crop_cycle_id = :first AND allocation_group_id IS NOT NULL"""
        ),
        {"d": detail_id, "i": day, "b": alloc_basis, "rb": rec_basis, "first": targets[0]},
    ).all()
    for (gid,) in candidates:
        rows = _group_rows(conn, gid)
        if {r["crop_cycle_id"] for r in rows} == set(targets) and sum((r["amount"] for r in rows), _ZERO) == total:
            raise AppError(
                CONFLICT, "같은 작형·항목·금액·발생일의 공동비용 배분이 이미 등록되어 있습니다. 중복 등록을 확인하세요."
            )


# --------------------------------------------------------------------------------------------------------------------

def _assert_live(rows: list[dict[str, Any]]) -> None:
    if any(r["cancelled_at"] is not None for r in rows):
        raise AppError(
            INVALID_STATE_TRANSITION, "이미 취소된 배분입니다. 취소는 되돌릴 수 없으며 새로 등록해야 합니다."
        )


def _assert_version(rows: list[dict[str, Any]], expected: datetime | None) -> None:
    if expected is not None and max(r["updated_at"] for r in rows) != expected:
        raise AppError(
            CONCURRENT_UPDATE, "다른 사용자가 먼저 수정했습니다. 최신 내용을 다시 조회한 뒤 수정하세요."
        )


def reallocate(
    conn: Connection, ctx: AuthzContext, allocation_group_id: uuid.UUID | str, body: schemas.AllocationUpdate
) -> dict[str, Any]:
    """Public: recompute EVERY row of one group in one transaction (new total, basis and/or targets). A cycle that drops
    out keeps its row at amount 0, a new cycle gets a row, a returning cycle reuses its row. A closed month or season of
    any cycle involved (old or new) rejects the whole call (409); a stale ``expected_updated_at`` is 409; one audit
    row keeps the group before and after, with the reason."""
    if "target_crop_cycle_ids" in body.model_fields_set and body.target_crop_cycle_ids is None:
        raise _bad("target_crop_cycle_ids", "null_not_allowed", "target_crop_cycle_ids 은(는) null 로 지울 수 없습니다")
    gid = _uuid(allocation_group_id)
    rows = _group_rows(conn, gid, lock=True)
    existing = [r["crop_cycle_id"] for r in rows]
    farm = _farm_of_targets(conn, ctx, existing)
    _assert_live(rows)
    if body.target_crop_cycle_ids is not None:
        targets = list(body.target_crop_cycle_ids)
    else:  # the current targets: the cycles that still carry an amount (a dropped cycle stays dropped)
        targets = [r["crop_cycle_id"] for r in rows if r["amount"] > 0] or existing
    new_only = [c for c in targets if c not in existing]
    if new_only:
        _farm_of_targets(conn, ctx, targets)  # a new target of another account is 403
    day: date | None = rows[0]["incurred_date"]
    _assert_open(conn, farm, day, list(dict.fromkeys(existing + targets)))
    _assert_version(rows, body.expected_updated_at)
    detail_code = rows[0]["cost_detail_code"]
    if detail_code == LAND_RENT_CODE and new_only:
        _check_item(conn, _Detail(rows[0]["cost_detail_code_id"], detail_code, rows[0]["cost_category"]),
                    rows[0]["recognition_basis"], new_only)
    shares = _shares(conn, body.amount, body.allocation_basis, targets, body.allocated_amounts)
    plan = rules.plan_reallocation(existing, shares)
    before = _snapshot(gid, rows)
    first = rows[0]
    for cid in plan.update:
        conn.execute(
            text(
                """UPDATE cost_log SET amount = :a, allocation_basis = :b, updated_at = now()
                    WHERE allocation_group_id = :g AND cost_origin = 'ALLOCATED' AND crop_cycle_id = :c"""
            ),
            {"a": plan.amounts[cid], "b": body.allocation_basis, "g": gid, "c": cid},
        )
    for cid in plan.insert:
        conn.execute(
            text(
                """INSERT INTO cost_log (crop_cycle_id, cost_category, cost_detail_code_id, cost_origin,
                                         allocation_basis, allocation_group_id, amount, incurred_date,
                                         recognition_basis)
                   VALUES (:c, :cat, :d, 'ALLOCATED', :b, :g, :a, :i, :rb)"""
            ),
            {"c": cid, "cat": first["cost_category"], "d": first["cost_detail_code_id"], "b": body.allocation_basis,
             "g": gid, "a": plan.amounts[cid], "i": day, "rb": first["recognition_basis"]},
        )
    after_rows = _group_rows(conn, gid)
    # the other rows of the group keep one common version: the new row timestamps equal the rewritten ones (one now())
    audit.record(conn, "cost_log", gid, "UPDATE", before, _snapshot(gid, after_rows), body.reason, ctx.user_id,
                 actor_role(ctx))
    return _present(conn, gid, after_rows)


# --------------------------------------------------------------------------------------------------------------------

def cancel_allocation(
    conn: Connection, ctx: AuthzContext, allocation_group_id: uuid.UUID | str, body: schemas.AllocationCancel
) -> dict[str, Any]:
    """Public: cancel EVERY row of a group (pattern A: ``cancelled_at/by/cancel_reason``, never deleted, out of every
    aggregate) with one audit row. A closed month or season of any row is 409; a second cancel is 409."""
    gid = _uuid(allocation_group_id)
    rows = _group_rows(conn, gid, lock=True)
    existing = [r["crop_cycle_id"] for r in rows]
    farm = _farm_of_targets(conn, ctx, existing)
    _assert_live(rows)
    _assert_open(conn, farm, rows[0]["incurred_date"], existing)
    _assert_version(rows, body.expected_updated_at)
    before = _snapshot(gid, rows)
    conn.execute(
        text(
            """UPDATE cost_log SET cancelled_at = now(), cancelled_by = :u, cancel_reason = :why, updated_at = now()
                WHERE allocation_group_id = :g AND cost_origin = 'ALLOCATED' AND cancelled_at IS NULL"""
        ),
        {"u": ctx.user_id, "why": body.reason, "g": gid},
    )
    after_rows = _group_rows(conn, gid)
    audit.record(conn, "cost_log", gid, "CANCEL", before, _snapshot(gid, after_rows), body.reason, ctx.user_id,
                 actor_role(ctx))
    return _present(conn, gid, after_rows)
