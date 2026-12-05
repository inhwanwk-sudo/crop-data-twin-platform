"""Disaster-log row factory of the WO-404 tests (DB fixtures only; used against a temporary ``test_<hex>`` schema)."""
from __future__ import annotations

from collections.abc import Callable
from datetime import date
from typing import Any


def insert_disaster_log(
    rf: Any, code: Callable[[str], str], cycle: dict, creator_app_user_id: Any, *, detail: str = "TYPHOON",
    amount: Any = None, start: date = date(2027, 5, 10), end: date | None = None, cancelled: bool = False,
    symptom: str | None = None, area: Any = 100,
) -> dict:
    """One ``disaster_log`` row for a cycle (no photo, no audit row): the aggregation and list tests read these."""
    extra: dict[str, Any] = {}
    if cancelled:
        extra.update(cancelled_at="2027-06-01T00:00:00+00:00", cancel_reason="t")
    if symptom:
        extra["symptom_detail_id"] = code(symptom)
    return rf.insert(
        "disaster_log", crop_cycle_id=cycle["crop_cycle_id"], field_id=cycle["field_id"],
        disaster_detail_id=code(detail), start_date=start, end_date=end, damaged_area_m2=area,
        estimated_loss_amount=amount, created_by=creator_app_user_id, **extra,
    )
