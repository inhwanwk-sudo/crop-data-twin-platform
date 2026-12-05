"""Pure rules of the close-period module (WO-310; FR-AUTH-20, ADR-0043, ADR-0069).

* ``period_year_month`` is ``YYYY-MM`` with a year of 2000..2100 (a future month is allowed: a farm may close ahead).
* Order rule (API spec Core v1.26 section 0.0.x G, AF-20), assumption of WO-310: once a farm has closed a month, a later
  month can only be closed when the month right before it is closed (active) too. The first closing of a farm, and a
  back-fill before every closed month, are free.
"""
from __future__ import annotations

import re
from typing import Any

MIN_YEAR, MAX_YEAR = 2000, 2100
_YM = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")


def parse_year_month(value: Any) -> str:
    if not isinstance(value, str):
        raise ValueError("period_year_month must be text YYYY-MM")
    m = _YM.match(value)
    if not m or not MIN_YEAR <= int(m.group(1)) <= MAX_YEAR:
        raise ValueError(f"period_year_month must be YYYY-MM with a year of {MIN_YEAR}..{MAX_YEAR}")
    return value


def previous_month(ym: str) -> str:
    y, m = int(ym[:4]), int(ym[5:])
    return f"{y - 1:04d}-12" if m == 1 else f"{y:04d}-{m - 1:02d}"


def gap_blocks_close(*, earlier_close_exists: bool, previous_month_closed: bool) -> bool:
    return earlier_close_exists and not previous_month_closed
