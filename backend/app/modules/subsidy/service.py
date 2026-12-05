"""Subsidies (FR-COST-04, FR-COST-07; ADR-0037, ADR-0156 section 6, ADR-0098 section 3, ADR-0054).

A subsidy is a ``cost_log`` row of ONE crop cycle with ``subsidy_type_code`` and a free-text ``subsidy_name``; it is a
manual row (``cost_origin = 'DIRECT'``, no source), so the cost module corrects and cancels it
(``PATCH /cost-logs/{id}``, ``POST /cost-logs/{id}/cancel``). It is in neither cost total of the cost module and is
reported apart; this module reads the three type sums for the profit WO (``subsidy_breakdown_of_cycle``). The
service never commits.

Assumptions (RESULT-WO-302, conservative defaults):
* S1 only FARM_OWNER registers (FR-COST-07, Permission map v1.12 FR-COST-07 = FARM_OWNER); FARM_MANAGER holds
  ``COST_CREATE`` for the other cost writes but is refused here.
* S2 the body of the API spec has no cycle, date or cost item: the cycle is required (the column is NOT NULL), the date
  defaults to today (Asia/Seoul), the cost item an operating offset reduces is optional (default ``ETC`` class,
  no code).
* S3 recognition basis MANAGEMENT; the profit policy treats both bases alike (ADR-0156 section 6).
"""
from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import audit, close_guard
from app.core.errors import (
    CONFLICT,
    PERMISSION_DENIED,
    UNPROCESSABLE,
    VALIDATION_FAILED,
    AppError,
    FieldError,
)
from app.core.permissions import AuthzContext
from app.modules.cost import get_cost_log
from app.modules.crop_cycle import get_cycle_scope
from app.modules.subsidy import rules, schemas

_ROLE_ORDER = (
    "FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "ACCOUNT_MANAGER", "SALES_MANAGER", "CONSULTANT", "SYS_ADMIN",
)
REGISTRAR_ROLE = "FARM_OWNER"
_SNAPSHOT_KEYS = ("cost_log_id", "crop_cycle_id", "cost_category", "cost_detail_code_id", "cost_origin",
                  "recognition_basis", "amount", "incurred_date", "subsidy_type_code", "subsidy_name", "cancelled_at",
                  "updated_at")


def _bad(field: str, code: str, message: str) -> AppError:
    return AppError(VALIDATION_FAILED, message, field_errors=[FieldError(field, code, message)])


def _unprocessable(field: str, message: str) -> AppError:
    return AppError(UNPROCESSABLE, message, field_errors=[FieldError(field, "invalid_value", message)])


def actor_role(ctx: AuthzContext) -> str | None:
    return next((r for r in _ROLE_ORDER if r in ctx.roles), None)


def _today() -> date:
    return datetime.now(ZoneInfo("Asia/Seoul")).date()


def subsidy_breakdown_of_cycle(conn: Connection, crop_cycle_id: str) -> dict[str, Decimal]:
    """Public: the live subsidy amounts of one cycle per type, exact decimals, cancelled rows out:
    ``{operating_offset_amount, income_offset_amount, asset_investment_amount}`` (the ``subsidy_breakdown`` of
    ``GET /crop-cycles/{id}/profit-summary``, ADR-0156 section 6)."""
    rows = conn.execute(
        text(
            """SELECT subsidy_type_code, amount, cancelled_at IS NOT NULL AS cancelled FROM cost_log
                WHERE crop_cycle_id = :c AND subsidy_type_code IS NOT NULL"""
        ),
        {"c": crop_cycle_id},
    )
    bd = rules.breakdown((r.subsidy_type_code, r.amount, r.cancelled) for r in rows)
    return {
        "operating_offset_amount": bd.operating_offset_amount,
        "income_offset_amount": bd.income_offset_amount,
        "asset_investment_amount": bd.asset_investment_amount,
    }


def _detail(conn: Connection, raw: str) -> tuple[uuid.UUID, str]:
    """(detail id, class code) of a COST_CATEGORY detail: not a UUID = 400, anything else that does not fit = 422."""
    try:
        key = uuid.UUID(raw)
    except ValueError:
        raise _bad("cost_detail_code_id", "invalid_uuid", "UUID 형식이 아닙니다") from None
    row = conn.execute(
        text(
            """SELECT cd.detail_id, COALESCE(p2.detail_code, p1.detail_code) AS category
                 FROM code_detail cd JOIN code_category cc ON cc.category_id = cd.category_id
                 JOIN code_detail p1 ON p1.detail_id = cd.parent_detail_id
                 LEFT JOIN code_detail p2 ON p2.detail_id = p1.parent_detail_id
                WHERE cd.detail_id = :d AND cc.category_group = 'COST_CATEGORY' AND cd.is_active"""
        ),
        {"d": key},
    ).first()
    if row is None:
        raise _unprocessable("cost_detail_code_id", "비용 항목 코드(COST_CATEGORY 상세)가 아닙니다")
    return uuid.UUID(str(row.detail_id)), row.category


def create_subsidy(conn: Connection, ctx: AuthzContext, body: schemas.SubsidyCreate) -> dict[str, Any]:
    """Public: register one subsidy row (type, free-text name, amount) on a cycle. ``ctx`` must hold COST_CREATE for the
    account of the cycle (the router did that); only FARM_OWNER may register (403). A closed month (by the date) or
    season is 409 with the reopen guidance; the same live subsidy twice is 409 (a retry with a new Idempotency-Key)."""
    if REGISTRAR_ROLE not in ctx.roles:
        raise AppError(PERMISSION_DENIED, "보조금은 농장 대표(FARM_OWNER)만 등록할 수 있습니다")
    scope = get_cycle_scope(conn, body.crop_cycle_id)
    farm = scope.farm_business_id
    if farm is None:
        raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다")
    detail_id: uuid.UUID | None = None
    category = body.cost_category
    if body.cost_detail_code_id is not None:
        detail_id, det_category = _detail(conn, body.cost_detail_code_id)
        if category is not None and category != det_category:
            raise _unprocessable("cost_detail_code_id", "비용 항목이 비용 분류에 속하지 않습니다")
        category = det_category
    category = category or "ETC"
    day = body.incurred_date or _today()
    close_guard.assert_open(conn, farm, year_month=day, crop_cycle_id=body.crop_cycle_id)
    conn.execute(text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": f"subsidy:{body.crop_cycle_id}"})
    dup = conn.execute(
        text(
            """SELECT 1 FROM cost_log WHERE crop_cycle_id = :c AND subsidy_type_code = :t AND subsidy_name = :n
                  AND amount = :a AND incurred_date = :i AND cancelled_at IS NULL LIMIT 1"""
        ),
        {"c": body.crop_cycle_id, "t": body.subsidy_type_code, "n": body.subsidy_name, "a": body.amount, "i": day},
    ).first()
    if dup is not None:
        raise AppError(
            CONFLICT, "같은 작형·유형·명칭·금액·발생일의 보조금이 이미 등록되어 있습니다. 중복 등록을 확인하세요."
        )
    cid = uuid.UUID(str(conn.execute(
        text(
            """INSERT INTO cost_log (crop_cycle_id, cost_category, cost_detail_code_id, cost_origin, amount,
                                     subsidy_type_code, subsidy_name, incurred_date, recognition_basis)
               VALUES (:c, :cat, :d, 'DIRECT', :a, :t, :n, :i, 'MANAGEMENT') RETURNING cost_log_id"""
        ),
        {"c": body.crop_cycle_id, "cat": category, "d": detail_id, "a": body.amount, "t": body.subsidy_type_code,
         "n": body.subsidy_name, "i": day},
    ).scalar_one()))
    row = conn.execute(text("SELECT * FROM cost_log WHERE cost_log_id = :i"), {"i": cid}).mappings().one()
    audit.record(conn, "cost_log", cid, "CREATE", None, {k: row[k] for k in _SNAPSHOT_KEYS}, None, ctx.user_id,
                 actor_role(ctx))
    return get_cost_log(conn, cid)


def subsidy_breakdowns_of_cycles(conn: Connection, crop_cycle_ids: list[str]) -> dict[str, dict[str, Decimal]]:
    """Public (ADR-0183, WO-438): ``subsidy_breakdown_of_cycle`` for many cycles in ONE statement (no N+1; live rows
    only). Cycles without a subsidy are absent (all three amounts 0)."""
    if not crop_cycle_ids:
        return {}
    rows = conn.execute(
        text(
            """SELECT crop_cycle_id,
                      COALESCE(SUM(amount) FILTER (WHERE subsidy_type_code = 'OPERATING_OFFSET'), 0) AS op,
                      COALESCE(SUM(amount) FILTER (WHERE subsidy_type_code = 'INCOME_OFFSET'), 0) AS inc,
                      COALESCE(SUM(amount) FILTER (WHERE subsidy_type_code = 'ASSET_INVESTMENT'), 0) AS asset
                 FROM cost_log
                WHERE crop_cycle_id = ANY(CAST(:ids AS text[])) AND subsidy_type_code IS NOT NULL
                  AND cancelled_at IS NULL
                GROUP BY crop_cycle_id"""
        ),
        {"ids": list(crop_cycle_ids)},
    ).mappings()
    return {
        r["crop_cycle_id"]: {
            "operating_offset_amount": Decimal(r["op"]), "income_offset_amount": Decimal(r["inc"]),
            "asset_investment_amount": Decimal(r["asset"]),
        }
        for r in rows
    }
