"""Settlement confirmation and cancellation (FR-SETTLE-01, FR-SETTLE-04, FR-SETTLE-05; BMD-0017, ADR-0014, ADR-0019,
ADR-0054, ADR-0057, ADR-0058, ADR-0059, ADR-0069/0070/0073, ADR-0099, ADR-0176; API Core v1.26 section 12).

The service never commits: the router commits once so the row and its ``audit_log`` row go together. Other modules are
reached only through their public functions (PD-33): ``sales``, ``sales_confirm`` and ``crop_cycle``.

Assumptions (RESULT-WO-306, conservative defaults):
* T-1 ``POST /sales-logs/{id}/settlement`` is the confirmation: the row is created ``CONFIRMED`` with ``approved_by`` =
  the caller (there is no other API that confirms a PENDING settlement). PENDING rows can only come from elsewhere
  (data migration); they can be cancelled with SETTLEMENT_CONFIRM.
* T-2 The sale must be ``CONFIRMED`` and its cycle IN_PROGRESS/HARVESTED/SETTLED, else 409 ``INVALID_STATE_TRANSITION``.
  A sale holds at most one live (PENDING or CONFIRMED) settlement: a second one is 409 ``INVALID_STATE_TRANSITION``
  (also the answer to a retry with a NEW Idempotency-Key). The sale row is locked ``FOR UPDATE`` after the cycle row
  (the order of the confirmation), so concurrent attempts serialize.
* T-3 Separated approval: the caller must not be ``sales_log.approved_by`` (``require_distinct_actors``, 403 whatever
  roles he holds, whatever the amount). A CONFIRMED sale without a recorded confirmer is refused (403).
* T-4 Deductions are >= 0 with at most 2 decimals; their sum may not exceed the sales amount (422 ``UNPROCESSABLE``).
* T-5 Cancel: a live payment (``payment_log`` not cancelled) blocks it with 409 ``CONFLICT`` for any state; a
  CONFIRMED settlement needs SETTLEMENT_CANCEL (FARM_OWNER), a PENDING one SETTLEMENT_CONFIRM. A cancelled settlement
  frees the sale for a new one (T-2).
* T-6 Closing lock by the linked sale's ``sold_at`` month and the cycle's season close (ADR-0073), before the state.
"""
from __future__ import annotations

import uuid
from collections.abc import Collection, Iterable, Sequence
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
    UNPROCESSABLE,
    AppError,
    FieldError,
)
from app.core.permissions import AuthzContext, accessible_field_ids, authorize, require_distinct_actors
from app.modules.crop_cycle import ensure_cycle_access
from app.modules.sales import ensure_sales_access, get_sales_scope
from app.modules.sales_confirm import get_confirmation
from app.modules.settlement import rules, schemas

_DENIED = "접근 권한이 없습니다"
PENDING_TYPE = "SETTLEMENT_CONFIRM"
_FORMULA = "sales_amount - commission_amount - transport_cost_amount - other_deduction_amount"


@dataclass(frozen=True)
class SettlementScope:
    """Where a settlement lives and who acted on it; what the gate and WO-307/308/310 need."""

    settlement_log_id: uuid.UUID
    sales_log_id: uuid.UUID
    crop_cycle_id: str
    farm_business_id: uuid.UUID | None
    approval_status: str
    approved_by: uuid.UUID | None
    sold_at: date
    settlement_amount: Decimal


def _deny() -> AppError:
    return AppError(PERMISSION_DENIED, _DENIED)


def _uuid(value: uuid.UUID | str) -> uuid.UUID:
    try:
        return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))
    except ValueError:
        raise AppError(NOT_FOUND, "resource not found") from None


def _json(row: Any) -> dict[str, Any]:
    return {k: audit.to_jsonable(v) for k, v in dict(row).items()}


def actor_role(ctx: AuthzContext) -> str | None:
    for r in ("FARM_OWNER", "SALES_MANAGER", "ACCOUNT_MANAGER"):
        if r in ctx.roles:
            return r
    return next(iter(sorted(ctx.roles)), None)


# ---- public reads (WO-307 payments, WO-308 profit, WO-310 closing) --------------------------------------------------

def _fetch(conn: Connection, settlement_id: uuid.UUID | str, *, lock: bool = False) -> dict[str, Any]:
    row = conn.execute(
        text("SELECT * FROM settlement_log WHERE settlement_log_id = :s" + (" FOR UPDATE" if lock else "")),
        {"s": _uuid(settlement_id)}).mappings().first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    return dict(row)


def get_settlement(conn: Connection, settlement_id: uuid.UUID | str) -> dict[str, Any]:
    """Public: the settlement as an API-shaped dict (404 when unknown or not an id; cancelled rows too)."""
    return _json(_fetch(conn, settlement_id))


def get_settlement_scope(conn: Connection, settlement_id: uuid.UUID | str) -> SettlementScope:
    """Public: account, sale, cycle, status, approver and the sale date of a settlement (404 when unknown)."""
    sid = _uuid(settlement_id)
    r = conn.execute(
        text("""SELECT st.settlement_log_id, st.sales_log_id, st.approval_status, st.approved_by, st.settlement_amount,
                       s.crop_cycle_id, s.sold_at, COALESCE(cc.farm_business_id, f.farm_business_id) AS farm_id
                  FROM settlement_log st JOIN sales_log s ON s.sales_log_id = st.sales_log_id
                  JOIN crop_cycle cc ON cc.crop_cycle_id = s.crop_cycle_id
                  JOIN field f ON f.field_id = cc.field_id WHERE st.settlement_log_id = :s"""), {"s": sid}).first()
    if r is None:
        raise AppError(NOT_FOUND, "resource not found")

    def u(v: Any) -> uuid.UUID | None:
        return None if v is None else uuid.UUID(str(v))

    return SettlementScope(sid, uuid.UUID(str(r.sales_log_id)), r.crop_cycle_id, u(r.farm_id), r.approval_status,
                           u(r.approved_by), r.sold_at, Decimal(r.settlement_amount))


def ensure_settlement_access(conn: Connection, ctx: AuthzContext, settlement_id: uuid.UUID | str) -> SettlementScope:
    """Public: the scope of the settlement, or 403 when the caller may not see its cycle."""
    try:
        scope = get_settlement_scope(conn, settlement_id)
        ensure_cycle_access(conn, ctx, scope.crop_cycle_id)
    except AppError as exc:
        raise _deny() from exc
    return scope


def settlement_status_of_sale(conn: Connection, sales_log_id: uuid.UUID | str) -> str | None:
    """Public: the status of the live (PENDING or CONFIRMED) settlement of a sale, None when there is none.

    404 when the sale is unknown. A cancelled settlement is not live."""
    sid = get_sales_scope(conn, sales_log_id).sales_log_id
    got = conn.execute(
        text("""SELECT approval_status FROM settlement_log
                 WHERE sales_log_id = :s AND approval_status <> 'CANCELLED'
                 ORDER BY (approval_status = 'CONFIRMED') DESC, created_at DESC LIMIT 1"""),
        {"s": sid}).scalar_one_or_none()
    return None if got is None else str(got)


def settlement_statuses_of_sales(conn: Connection, sales_log_ids: Sequence[uuid.UUID | str]) -> dict[str, str | None]:
    """Public: ``settlement_status_of_sale`` for many sales in one statement (QA-D-067, no N+1).

    Keys are ``str(sales_log_id)``; a sale without a live settlement maps to None. Callers pass ids of sales they
    already read, so unknown ids are not reported as 404 here (the single-sale form does that)."""
    ids = [str(_uuid(i)) for i in sales_log_ids]
    out: dict[str, str | None] = dict.fromkeys(ids)
    if not ids:
        return out
    rows = conn.execute(
        text("""SELECT DISTINCT ON (sales_log_id) sales_log_id, approval_status FROM settlement_log
                 WHERE sales_log_id = ANY(CAST(:ids AS uuid[])) AND approval_status <> 'CANCELLED'
                 ORDER BY sales_log_id, (approval_status = 'CONFIRMED') DESC, created_at DESC"""),
        {"ids": ids}).all()
    for r in rows:
        out[str(r.sales_log_id)] = str(r.approval_status)
    return out


def settled_amount(conn: Connection, crop_cycle_id: str, *, include_pending: bool = False) -> Decimal:
    """Public: sum of ``settlement_amount`` of a cycle's CONFIRMED settlements of sales that are not cancelled.

    ``include_pending`` adds PENDING ones (a partially settled cycle is "expected", FR-PROFIT-07, not confirmed)."""
    statuses = ["CONFIRMED", "PENDING"] if include_pending else ["CONFIRMED"]
    return Decimal(conn.execute(
        text("""SELECT COALESCE(SUM(st.settlement_amount), 0) FROM settlement_log st
                  JOIN sales_log s ON s.sales_log_id = st.sales_log_id
                 WHERE s.crop_cycle_id = :c AND s.approval_status <> 'CANCELLED'
                   AND st.approval_status = ANY(CAST(:st AS text[]))"""),
        {"c": crop_cycle_id, "st": statuses}).scalar_one())


def list_settlements_of_farm(
    conn: Connection, farm_business_id: uuid.UUID, *, visible_cycle_ids: Collection[str] | None = None,
    crop_cycle_id: str | None = None, status: str | None = None, include_cancelled: bool = False,
    limit: int = rules.DEFAULT_LIMIT, offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    """Public (ADR-0179 #1): the settlements of one account, newest first, plus the count before paging.

    Rows carry the settlement columns, the sale's ``sold_at``/``buyer_name``/``sales_amount`` and ``crop_cycle_id``.
    A cancelled settlement is left out unless ``include_cancelled`` or ``status='CANCELLED'`` asks for it.
    ``visible_cycle_ids`` (None = no restriction) is the caller's data-scope narrowing. The caller has already
    authorized the account; payments are not read here (the ``payment`` module adds them)."""
    if status is not None and status not in rules.ALL_STATUSES:
        raise AppError(INVALID_QUERY, "status must be one of " + ", ".join(rules.ALL_STATUSES),
                       field_errors=[FieldError("status", "invalid_value", "PENDING·CANCELLED·CONFIRMED 중 선택")])
    params: dict[str, Any] = {
        "farm": farm_business_id, "cycle": crop_cycle_id, "status": status, "all": include_cancelled,
        "vis": None if visible_cycle_ids is None else sorted(visible_cycle_ids), "limit": limit, "offset": offset,
    }
    where = """COALESCE(cc.farm_business_id, f.farm_business_id) = :farm
               AND (CAST(:cycle AS text) IS NULL OR s.crop_cycle_id = :cycle)
               AND (CAST(:vis AS text[]) IS NULL OR s.crop_cycle_id = ANY(CAST(:vis AS text[])))
               AND CASE WHEN CAST(:status AS text) IS NOT NULL THEN st.approval_status = :status
                        ELSE (CAST(:all AS boolean) OR st.approval_status <> 'CANCELLED') END"""
    base = """FROM settlement_log st JOIN sales_log s ON s.sales_log_id = st.sales_log_id
              JOIN crop_cycle cc ON cc.crop_cycle_id = s.crop_cycle_id JOIN field f ON f.field_id = cc.field_id"""
    total = int(conn.execute(text(f"SELECT count(*) {base} WHERE {where}"), params).scalar_one())
    rows = conn.execute(
        text(f"""SELECT st.settlement_log_id, st.sales_log_id, s.crop_cycle_id, st.approval_status, st.approved_by,
                        st.commission_amount, st.transport_cost_amount, st.other_deduction_amount,
                        st.settlement_amount, st.created_at, st.updated_at, s.sold_at, s.buyer_name, s.sales_amount
                 {base} WHERE {where}
                 ORDER BY st.created_at DESC, st.settlement_log_id LIMIT :limit OFFSET :offset"""), params
    ).mappings().all()
    return [_json(dict(r)) for r in rows], total


# ---- presentation ---------------------------------------------------------------------------------------------------

def _present(conn: Connection, row: dict[str, Any]) -> dict[str, Any]:
    sales_amount = Decimal(conn.execute(text("SELECT sales_amount FROM sales_log WHERE sales_log_id = :s"),
                                        {"s": row["sales_log_id"]}).scalar_one())
    out = _json(row)
    total = rules.deduction_total(Decimal(row["commission_amount"]), Decimal(row["transport_cost_amount"]),
                                  Decimal(row["other_deduction_amount"]))
    out["calculation"] = {
        "sales_amount": audit.to_jsonable(sales_amount),
        "commission_amount": audit.to_jsonable(row["commission_amount"]),
        "transport_cost_amount": audit.to_jsonable(row["transport_cost_amount"]),
        "other_deduction_amount": audit.to_jsonable(row["other_deduction_amount"]),
        "deduction_total": audit.to_jsonable(total), "settlement_amount": audit.to_jsonable(row["settlement_amount"]),
        "formula": _FORMULA,
    }
    return out


# ---- confirm (FR-SETTLE-01, FR-SETTLE-04) ---------------------------------------------------------------------------

def confirm_settlement(
    conn: Connection, ctx: AuthzContext, sales_log_id: uuid.UUID | str, body: schemas.SettlementCreate
) -> dict[str, Any]:
    scope = ensure_sales_access(conn, ctx, sales_log_id)
    farm = scope.farm_business_id
    if farm is None:
        raise _deny()
    cycle_status = conn.execute(
        text("SELECT status FROM crop_cycle WHERE crop_cycle_id = :c FOR UPDATE"), {"c": scope.crop_cycle_id}
    ).scalar_one()
    sale = conn.execute(text("SELECT * FROM sales_log WHERE sales_log_id = :s FOR UPDATE"),
                        {"s": scope.sales_log_id}).mappings().one()
    close_guard.assert_open(conn, farm, year_month=sale["sold_at"], crop_cycle_id=scope.crop_cycle_id)  # ADR-0178 #1
    if not rules.can_settle_sale(sale["approval_status"]):
        raise AppError(INVALID_STATE_TRANSITION,
                       f"판매 확정(CONFIRMED)된 판매만 정산할 수 있습니다(현재 {sale['approval_status']}).")
    if cycle_status not in rules.CYCLE_STATUSES:
        raise AppError(INVALID_STATE_TRANSITION, f"작형 상태({cycle_status})에서는 정산을 확정할 수 없습니다.")
    confirmer = get_confirmation(conn, scope.sales_log_id).confirmed_by
    if confirmer is None:
        raise AppError(PERMISSION_DENIED, "판매 확정자 기록이 없어 정산을 확정할 수 없습니다")
    # @trace FR-AUTH-03, FR-AUTH-19
    require_distinct_actors(confirmer, ctx.user_id)  # BMD-0017: no amount, no role pair is an exception
    live = conn.execute(
        text("SELECT 1 FROM settlement_log WHERE sales_log_id = :s AND approval_status <> 'CANCELLED' LIMIT 1"),
        {"s": scope.sales_log_id}).first()
    if live is not None:
        raise AppError(INVALID_STATE_TRANSITION, "이 판매에는 이미 정산이 있습니다. 취소해야 다시 확정할 수 있습니다.")
    sales_amount = Decimal(sale["sales_amount"])
    commission, transport, other = body.commission_amount, body.transport_cost_amount, body.other_deduction_amount
    if rules.deductions_exceed(sales_amount, commission, transport, other):
        raise AppError(
            UNPROCESSABLE, f"공제 합계가 판매금액({sales_amount})을 넘을 수 없습니다.",
            field_errors=[FieldError("other_deduction_amount", "deductions_exceed_sales_amount",
                                     "수수료·운송비·기타공제의 합이 판매금액을 넘습니다")])
    new_id = conn.execute(
        text("""INSERT INTO settlement_log (sales_log_id, commission_amount, transport_cost_amount,
                                            other_deduction_amount, settlement_amount, approval_status, approved_by,
                                            created_by, updated_by)
                VALUES (:s, :c, :t, :o, :a, 'CONFIRMED', :u, :u, :u) RETURNING settlement_log_id"""),
        {"s": scope.sales_log_id, "c": commission, "t": transport, "o": other, "u": ctx.user_id,
         "a": rules.settlement_amount(sales_amount, commission, transport, other)}).scalar_one()
    row = _fetch(conn, new_id)
    result = _present(conn, row)
    audit.record(conn, "settlement_log", uuid.UUID(str(new_id)), "CONFIRM", None, _json(row), None, ctx.user_id,
                 actor_role(ctx))
    return result


# ---- cancel (FR-SETTLE-05; ADR-0054 pattern A) ----------------------------------------------------------------------

def cancel_settlement(
    conn: Connection, ctx: AuthzContext, settlement_id: uuid.UUID | str, reason: str
) -> dict[str, Any]:
    why = cancel.require_reason({"reason": reason})
    scope = ensure_settlement_access(conn, ctx, settlement_id)
    farm = scope.farm_business_id
    if farm is None:
        raise _deny()
    cycle_status = conn.execute(
        text("SELECT status FROM crop_cycle WHERE crop_cycle_id = :c FOR UPDATE"), {"c": scope.crop_cycle_id}
    ).scalar_one()
    row = _fetch(conn, scope.settlement_log_id, lock=True)
    needed = rules.cancel_permission(row["approval_status"])
    role = actor_role(ctx)
    if needed == "SETTLEMENT_CANCEL":  # a confirmed settlement: FARM_OWNER only (ADR-0054)
        role = actor_role(authorize(conn, ctx.user_id, needed, farm))
    close_guard.assert_open(conn, farm, year_month=scope.sold_at, crop_cycle_id=scope.crop_cycle_id)
    if needed is None:
        raise AppError(INVALID_STATE_TRANSITION, "이미 취소된 정산입니다. 취소는 되돌릴 수 없습니다.")
    if cycle_status not in rules.CYCLE_STATUSES:
        raise AppError(INVALID_STATE_TRANSITION, f"작형 상태({cycle_status})에서는 정산을 취소할 수 없습니다.")
    paid = conn.execute(
        text("SELECT 1 FROM payment_log WHERE settlement_log_id = :s AND cancelled_at IS NULL LIMIT 1"),
        {"s": scope.settlement_log_id}).first()
    if paid is not None:
        raise AppError(CONFLICT, "입금 기록이 있는 정산은 취소할 수 없습니다. 입금을 먼저 취소하세요.")
    cancel.cancel_with_status(conn, "settlement_log", "settlement_log_id", scope.settlement_log_id,
                              status_column="approval_status", to_status="CANCELLED",
                              allowed_from=("PENDING", "CONFIRMED"), reason=why, actor_user=ctx.user_id,
                              actor_role=role)
    return _present(conn, _fetch(conn, scope.settlement_log_id))


# ---- approval queue (FR-SETTLE-01; ADR-0063) ------------------------------------------------------------------------

def pending_settlement_confirmations(
    conn: Connection, farm_business_ids: Iterable[uuid.UUID], *, crop_cycle_id: str | None = None,
    field_ids: Iterable[uuid.UUID] | None = None, excluding_user: uuid.UUID | None = None,
    include_amount: bool = True,
) -> list[dict[str, Any]]:
    """Public: CONFIRMED sales still waiting for the settlement step, as approval items (ADR-0063 item shape).

    ``target_id`` is the sale (``POST /sales-logs/{target_id}/settlement``), ``requested_by`` its confirmer.
    ``excluding_user`` leaves out the sales he confirmed himself (he may not settle them, BMD-0017);
    ``field_ids`` limits to cycles on those fields (ASSIGNED_FIELDS). The caller has already decided which accounts the
    user may approve in (permission intersection)."""
    farms = [str(f) for f in farm_business_ids]
    if not farms:
        return []
    fields = None if field_ids is None else [str(f) for f in field_ids]
    rows = conn.execute(
        text("""SELECT s.sales_log_id, s.crop_cycle_id, s.buyer_name, s.sold_qty, s.sales_amount, s.approved_by,
                       COALESCE((SELECT max(a.performed_at) FROM audit_log a WHERE a.entity_type = 'sales_log'
                                  AND a.entity_id = s.sales_log_id AND a.action_type = 'CONFIRM'),
                                s.updated_at) AS requested_at,
                       COALESCE(cc.farm_business_id, f.farm_business_id) AS farm_id
                  FROM sales_log s JOIN crop_cycle cc ON cc.crop_cycle_id = s.crop_cycle_id
                  JOIN field f ON f.field_id = cc.field_id
                 WHERE s.approval_status = 'CONFIRMED' AND s.approved_by IS NOT NULL
                   AND cc.status = ANY(CAST(:cycle_states AS text[]))
                   AND NOT EXISTS (SELECT 1 FROM settlement_log st WHERE st.sales_log_id = s.sales_log_id
                                    AND st.approval_status <> 'CANCELLED')
                   AND COALESCE(cc.farm_business_id, f.farm_business_id) = ANY(CAST(:farms AS uuid[]))
                   AND (CAST(:cycle AS text) IS NULL OR s.crop_cycle_id = :cycle)
                   AND (CAST(:fields AS uuid[]) IS NULL OR cc.field_id = ANY(CAST(:fields AS uuid[])))
                   AND (CAST(:me AS uuid) IS NULL OR s.approved_by <> :me)
                 ORDER BY requested_at, s.sales_log_id"""),
        {"farms": farms, "cycle": crop_cycle_id, "fields": fields, "me": excluding_user,
         "cycle_states": list(rules.CYCLE_STATUSES)}).mappings().all()
    out = []
    for r in rows:
        item: dict[str, Any] = {
            "type": PENDING_TYPE, "target_id": str(r["sales_log_id"]),
            "title": f"정산 확정 대기 - {r['buyer_name'] or '구매처 미상'} {audit.to_jsonable(r['sold_qty'])}",
            "crop_cycle_id": r["crop_cycle_id"], "requested_at": audit.to_jsonable(r["requested_at"]),
            "requested_by": audit.to_jsonable(r["approved_by"]), "farm_business_id": str(r["farm_id"]),
        }
        if include_amount:
            item["amount"] = audit.to_jsonable(r["sales_amount"])
        out.append(item)
    return out


def pending_for_caller(
    conn: Connection, ctx: AuthzContext, *, crop_cycle_id: str | None
) -> list[dict[str, Any]]:
    """Public: the sales the caller may settle now: the accounts where he holds SETTLEMENT_CONFIRM (role and data
    scope intersection), narrowed by ASSIGNED_FIELDS, without the sales he confirmed himself. This is the function
    ``approvals`` registers as its ``SETTLEMENT_CONFIRM`` source."""
    try:
        grant = authorize(conn, ctx.user_id, "SETTLEMENT_CONFIRM", ctx.farm_business_id)
    except AppError as exc:
        if exc.error_code != PERMISSION_DENIED:
            raise
        return []
    farms = set(grant.farm_business_ids)
    if not farms:
        return []
    allowed = accessible_field_ids(conn, grant)
    return pending_settlement_confirmations(conn, farms, crop_cycle_id=crop_cycle_id, field_ids=allowed,
                                            excluding_user=ctx.user_id)


def settlement_totals_of_cycles(conn: Connection, crop_cycle_ids: list[str]) -> dict[str, dict[str, Any]]:
    """Public (ADR-0183, WO-438): per cycle the number of live sales that have a CONFIRMED settlement
    (``settled_sale_count``, what ``settlement_statuses_of_sales`` reports) and ``settled_amount`` (CONFIRMED
    settlements of sales not cancelled), for many cycles in ONE statement (no N+1). Cycles without a confirmed
    settlement are absent."""
    if not crop_cycle_ids:
        return {}
    rows = conn.execute(
        text(
            """SELECT s.crop_cycle_id, count(DISTINCT s.sales_log_id) AS sales,
                      COALESCE(SUM(st.settlement_amount), 0) AS amount
                 FROM settlement_log st JOIN sales_log s ON s.sales_log_id = st.sales_log_id
                WHERE s.crop_cycle_id = ANY(CAST(:ids AS text[])) AND s.approval_status <> 'CANCELLED'
                  AND st.approval_status = 'CONFIRMED'
                GROUP BY s.crop_cycle_id"""
        ),
        {"ids": list(crop_cycle_ids)},
    ).mappings()
    return {r["crop_cycle_id"]: {"settled_sale_count": int(r["sales"]), "settled_amount": Decimal(r["amount"])}
            for r in rows}
