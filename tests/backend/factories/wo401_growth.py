"""Row factories of the WO-401 growth tests (DB fixtures only; used against a temporary ``test_<hex>`` schema)."""
from __future__ import annotations

from collections.abc import Callable
from datetime import date
from typing import Any


def insert_growth_observation(
    rf: Any, stage: Callable[[str], str], cycle: dict, creator_app_user_id: Any, *, stage_code: str = "ROOTING",
    observed: date = date(2027, 5, 10), cancelled: bool = False, **measures: Any,
) -> dict:
    """One ``growth_observation`` row of a cycle (no photo, no audit row): list / summary tests read these."""
    values: dict[str, Any] = dict(measures) or {"plant_height_cm": 20}
    if cancelled:
        values.update(cancelled_at="2027-06-01T00:00:00+00:00", cancel_reason="t")
    return rf.insert(
        "growth_observation", crop_cycle_id=cycle["crop_cycle_id"], growth_stage_detail_id=stage(stage_code),
        observed_date=observed, created_by=creator_app_user_id, **values,
    )
