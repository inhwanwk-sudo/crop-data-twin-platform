"""Central close_period lock guard (WO-005; ADR-0043, ADR-0069/0070/0073, FR-WORK-09 guidance).

The guard only answers "is this period locked?". Which date decides the month (work_date, sold_at, paid_at, ...)
is the caller's rule per ADR-0070/0073; the caller passes the resulting ``year_month`` here.
"""

# @trace FR-AUTH-25
from __future__ import annotations

import re
import uuid
from datetime import date, datetime

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core.errors import CLOSED_PERIOD, AppError

_YM_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")

REOPEN_GUIDANCE = "수정하려면 재오픈 요청 후 대표자 승인이 필요합니다(마감 재오픈 절차)."


def year_month_of(value: str | date | datetime) -> str:
    """'YYYY-MM' from a date/datetime or a validated 'YYYY-MM' string."""
    if isinstance(value, date | datetime):
        return f"{value.year:04d}-{value.month:02d}"
    if isinstance(value, str) and _YM_RE.match(value):
        return value
    raise ValueError("year_month must be 'YYYY-MM'")


def assert_open(
    conn: Connection,
    farm_business_id: uuid.UUID,
    *,
    year_month: str | date | datetime | None = None,
    crop_cycle_id: str | None = None,
) -> None:
    """Raise ``409 CLOSED_PERIOD`` (with reopen guidance) when the month or the crop cycle is locked.

    Only rows with ``is_active = TRUE`` lock; a reopened row (``is_active = FALSE``) passes.
    """
    if year_month is None and crop_cycle_id is None:
        raise ValueError("assert_open needs year_month and/or crop_cycle_id")
    if year_month is not None:
        ym = year_month_of(year_month)
        hit = conn.execute(
            text(
                """SELECT 1 FROM close_period WHERE farm_business_id = :f AND close_type = 'MONTHLY_CLOSE'
                   AND period_year_month = :ym AND is_active LIMIT 1"""
            ),
            {"f": farm_business_id, "ym": ym},
        ).first()
        if hit:
            raise AppError(CLOSED_PERIOD, f"{ym} 월은 마감되어 변경할 수 없습니다. {REOPEN_GUIDANCE}")
    if crop_cycle_id is not None:
        hit = conn.execute(
            text(
                """SELECT 1 FROM close_period WHERE farm_business_id = :f AND close_type = 'SEASON_CLOSE'
                   AND crop_cycle_id = :c AND is_active LIMIT 1"""
            ),
            {"f": farm_business_id, "c": crop_cycle_id},
        ).first()
        if hit:
            raise AppError(
                CLOSED_PERIOD, f"작형 {crop_cycle_id} 은(는) 시즌 마감되어 변경할 수 없습니다. {REOPEN_GUIDANCE}"
            )
