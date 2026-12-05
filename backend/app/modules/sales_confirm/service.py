"""Sale confirmation and channel comparison (FR-SALE-04, FR-SALE-05; BMD-0017, ADR-0014, ADR-0054, ADR-0058, ADR-0059,
ADR-0063, ADR-0069/0070, ADR-0099, ADR-0176; API Core v1.26).

The service never commits: the router commits once so the row and its ``audit_log`` row go together. Other modules are
reached only through their public functions (PD-33): ``sales`` (scope, access, the sale row) and ``crop_cycle``.

Assumptions (RESULT-WO-305, conservative defaults):
* C-1 Confirm start state: PENDING only. A CONFIRMED or CANCELLED sale is 409 ``INVALID_STATE_TRANSITION`` (also the
  answer to a retry with a NEW Idempotency-Key after a lost response). The state check comes before the closing check.
* C-2 The cycle must be IN_PROGRESS, HARVESTED or SETTLED (the states in which a sale may be corrected/cancelled);
  otherwise 409 ``INVALID_STATE_TRANSITION``.
* C-3 The confirmer is stored in ``sales_log.approved_by``; the confirmation time is ``updated_at`` of the row at that
  moment and the ``performed_at`` of the ``CONFIRM`` audit row (no ``approved_at`` column exists).
* C-4 Pending list: own sales are included (ADR-0099 allows self-confirmation, which supersedes the self-exclusion of
  ADR-0063 for this type). Channel net amount deducts non-cancelled settlement deductions.
"""
from __future__ import annotations

import re
import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import audit, close_guard
from app.core.errors import (
    INVALID_QUERY,
    INVALID_STATE_TRANSITION,
    NOT_FOUND,
    PERMISSION_DENIED,
    VALIDATION_FAILED,
    AppError,
    FieldError,
)
from app.core.permissions import AuthzContext, accessible_field_ids, authorize
from app.core.state_check import require_operational_account
from app.modules.crop_cycle import ensure_cycle_access, get_cycle_scope
from app.modules.sales import ensure_sales_access, get_sales_log, get_sales_scope
from app.modules.sales_confirm import rules

_DENIED = "접근 권한이 없습니다"
PENDING_TYPE = "SALES_CONFIRM"
CYCLE_ID_RE_PATTERN = r"^[0-9]{4}-[^-/\s]+-[^-/\s]+-[^-/\s]+-[^-/\s]+-[0-9]{4}$"


def _deny() -> AppError:
    return AppError(PERMISSION_DENIED, _DENIED)


def _actor_role(ctx: AuthzContext) -> str | None:
    for r in ("FARM_OWNER", "SALES_MANAGER"):
        if r in ctx.roles:
            return r
    return next(iter(sorted(ctx.roles)), None)


def _uuid(value: uuid.UUID | str) -> uuid.UUID:
    try:
        return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))
    except ValueError:
        raise AppError(NOT_FOUND, "resource not found") from None


# ---- confirm (FR-SALE-04) -------------------------------------------------------------------------------------------

def confirm_sale(
    conn: Connection, ctx: AuthzContext, sales_log_id: uuid.UUID | str, comment: str | None
) -> dict[str, Any]:
    scope = ensure_sales_access(conn, ctx, sales_log_id)
    farm = scope.farm_business_id
    if farm is None:
        raise _deny()
    cycle_status = conn.execute(
        text("SELECT status FROM crop_cycle WHERE crop_cycle_id = :c FOR UPDATE"), {"c": scope.crop_cycle_id}
    ).scalar_one()
    row = conn.execute(text("SELECT * FROM sales_log WHERE sales_log_id = :s FOR UPDATE"),
                       {"s": scope.sales_log_id}).mappings().one()
    close_guard.assert_open(conn, farm, year_month=row["sold_at"], crop_cycle_id=scope.crop_cycle_id)  # ADR-0178 #1
    if not rules.can_confirm(row["approval_status"]):
        raise AppError(INVALID_STATE_TRANSITION,
                       f"확정 대기(PENDING) 판매만 확정할 수 있습니다(현재 {row['approval_status']}).")
    if cycle_status not in rules.CYCLE_STATUSES_CONFIRM:
        raise AppError(INVALID_STATE_TRANSITION, f"작형 상태({cycle_status})에서는 판매를 확정할 수 없습니다.")
    before = {k: audit.to_jsonable(v) for k, v in dict(row).items()}
    conn.execute(
        text("""UPDATE sales_log SET approval_status = 'CONFIRMED', approved_by = :u, updated_at = now(),
                                     updated_by = :u WHERE sales_log_id = :s"""),
        {"u": ctx.user_id, "s": scope.sales_log_id})
    result = get_sales_log(conn, scope.sales_log_id)
    audit.record(conn, "sales_log", scope.sales_log_id, "CONFIRM", before, result, comment, ctx.user_id,
                 _actor_role(ctx))
    return result


# ---- public reads for WO-306 / WO-311 / approvals -------------------------------------------------------------------

@dataclass(frozen=True)
class Confirmation:
    """Who confirmed a sale and when; ``confirmed_*`` are None until a confirmation exists."""

    sales_log_id: uuid.UUID
    approval_status: str
    confirmed_by: uuid.UUID | None
    confirmed_at: datetime | None


def get_confirmation(conn: Connection, sales_log_id: uuid.UUID | str) -> Confirmation:
    """Public: the confirmer of a sale (404 when the sale is unknown). The settlement step compares identities."""
    scope = get_sales_scope(conn, sales_log_id)
    at: datetime | None = None
    if scope.approved_by is not None:
        at = conn.execute(
            text("""SELECT COALESCE((SELECT max(performed_at) FROM audit_log
                                      WHERE entity_type = 'sales_log' AND entity_id = :s AND action_type = 'CONFIRM'),
                                    (SELECT updated_at FROM sales_log WHERE sales_log_id = :s))"""),
            {"s": scope.sales_log_id}).scalar_one()
    return Confirmation(scope.sales_log_id, scope.approval_status, scope.approved_by, at)


def pending_sales_confirmations(
    conn: Connection, farm_business_ids: Iterable[uuid.UUID], *, crop_cycle_id: str | None = None,
    field_ids: Iterable[uuid.UUID] | None = None, include_amount: bool = True,
) -> list[dict[str, Any]]:
    """Public: PENDING sales of the given accounts as approval items (ADR-0063 item shape), oldest first.

    ``field_ids`` limits to cycles on those fields (ASSIGNED_FIELDS); ``include_amount=False`` omits ``amount``.
    The caller has already decided which accounts the user may approve in (permission intersection)."""
    farms = [str(f) for f in farm_business_ids]
    if not farms:
        return []
    fields = None if field_ids is None else [str(f) for f in field_ids]
    rows = conn.execute(
        text("""SELECT s.sales_log_id, s.crop_cycle_id, s.buyer_name, s.sold_qty, s.sales_amount, s.created_at,
                       s.created_by, COALESCE(cc.farm_business_id, f.farm_business_id) AS farm_id
                  FROM sales_log s JOIN crop_cycle cc ON cc.crop_cycle_id = s.crop_cycle_id
                  JOIN field f ON f.field_id = cc.field_id
                 WHERE s.approval_status = 'PENDING'
                   AND COALESCE(cc.farm_business_id, f.farm_business_id) = ANY(CAST(:farms AS uuid[]))
                   AND (CAST(:cycle AS text) IS NULL OR s.crop_cycle_id = :cycle)
                   AND (CAST(:fields AS uuid[]) IS NULL OR cc.field_id = ANY(CAST(:fields AS uuid[])))
                 ORDER BY s.created_at, s.sales_log_id"""),
        {"farms": farms, "cycle": crop_cycle_id, "fields": fields}).mappings().all()
    out = []
    for r in rows:
        item: dict[str, Any] = {
            "type": PENDING_TYPE, "target_id": str(r["sales_log_id"]),
            "title": f"판매 확정 대기 - {r['buyer_name'] or '구매처 미상'} {audit.to_jsonable(r['sold_qty'])}",
            "crop_cycle_id": r["crop_cycle_id"], "requested_at": audit.to_jsonable(r["created_at"]),
            "requested_by": audit.to_jsonable(r["created_by"]), "farm_business_id": str(r["farm_id"]),
        }
        if include_amount:
            item["amount"] = audit.to_jsonable(r["sales_amount"])
        out.append(item)
    return out


def pending_for_caller(
    conn: Connection, ctx: AuthzContext, *, crop_cycle_id: str | None
) -> list[dict[str, Any]]:
    """Public: the pending sales the caller may confirm: the accounts where he holds SALES_CONFIRM (role and data
    scope intersection), narrowed by ASSIGNED_FIELDS. The farm named in ``ctx`` (if any) is kept."""
    try:
        grant = authorize(conn, ctx.user_id, "SALES_CONFIRM", ctx.farm_business_id)
    except AppError as exc:
        if exc.error_code != PERMISSION_DENIED:
            raise
        return []
    farms = set(grant.farm_business_ids)
    if not farms:
        return []
    allowed = accessible_field_ids(conn, grant)
    return pending_sales_confirmations(conn, farms, crop_cycle_id=crop_cycle_id, field_ids=allowed)


# ---- channel comparison (FR-SALE-05) --------------------------------------------------------------------------------

def parse_cycle_query(crop_cycle_id: str | None) -> str:
    if crop_cycle_id is None:
        raise AppError(VALIDATION_FAILED, "crop_cycle_id is required",
                       field_errors=[FieldError("crop_cycle_id", "required", "작형(crop_cycle_id)을 지정하세요")])
    if not re.match(CYCLE_ID_RE_PATTERN, crop_cycle_id):
        msg = "crop_cycle_id has an invalid format"
        raise AppError(INVALID_QUERY, msg, field_errors=[FieldError("crop_cycle_id", "invalid_value", msg)])
    return crop_cycle_id


def channel_summary_for_api(conn: Connection, ctx: AuthzContext, crop_cycle_id: str) -> dict[str, Any]:
    """Authorize against the cycle's account (403 for anything out of scope) and return the comparison."""
    try:
        farm = get_cycle_scope(conn, crop_cycle_id).farm_business_id
    except AppError as exc:
        raise _deny() from exc
    if farm is None or (ctx.farm_business_id is not None and ctx.farm_business_id != farm):
        raise _deny()
    ctx_farm = authorize(conn, ctx.user_id, "SALES_VIEW", farm, state_check=require_operational_account)
    ensure_cycle_access(conn, ctx_farm, crop_cycle_id)
    return channel_summary(conn, crop_cycle_id)


def channel_summary(conn: Connection, crop_cycle_id: str) -> dict[str, Any]:
    """Public: per channel quantity, amount, average unit price, settlement deductions and net amount of a cycle."""
    got = conn.execute(
        text("""SELECT COALESCE(s.sales_channel, :unspecified) AS channel, COUNT(*) AS n, SUM(s.sold_qty) AS qty,
                       SUM(s.sales_amount) AS amount, COALESCE(SUM(d.ded), 0) AS ded
                  FROM sales_log s
                  LEFT JOIN (SELECT sales_log_id, SUM(commission_amount + transport_cost_amount
                                                      + other_deduction_amount) AS ded
                               FROM settlement_log WHERE approval_status <> 'CANCELLED'
                              GROUP BY sales_log_id) d ON d.sales_log_id = s.sales_log_id
                 WHERE s.crop_cycle_id = :c AND s.approval_status <> 'CANCELLED'
                 GROUP BY COALESCE(s.sales_channel, :unspecified)"""),
        {"c": crop_cycle_id, "unspecified": rules.UNSPECIFIED_CHANNEL}).mappings().all()
    summary = rules.summarize_channels(
        rules.ChannelRow(channel=r["channel"], sold_qty=Decimal(r["qty"]), sales_amount=Decimal(r["amount"]),
                         deduction_amount=Decimal(r["ded"]), sales_count=int(r["n"]))
        for r in got
    )
    return {
        "crop_cycle_id": crop_cycle_id,
        "items": [
            {"sales_channel": s.channel, "sales_count": s.sales_count, "sold_qty": audit.to_jsonable(s.sold_qty),
             "sales_amount": audit.to_jsonable(s.sales_amount), "avg_unit_price": audit.to_jsonable(s.avg_unit_price),
             "deduction_amount": audit.to_jsonable(s.deduction_amount), "net_amount": audit.to_jsonable(s.net_amount)}
            for s in summary
        ],
    }
