"""Pure rules of the notification module (FR-PLAN-06; ADR-0052, ADR-0083, ADR-0086, ADR-0173). No database access.

* Retry ladder (architecture section 6, ADR-0083 "3회 재시도 후 FAILED"): the first attempt happens at once; each failed
  attempt schedules the next one 1, 5 and 15 minutes later; the failure of the retry after 15 minutes is final
  (``FAILED``). That is 4 attempts in total (assumption A-1 of RESULT-WO-211).
* Body policy (ADR-0086 #5, FR-AUTH-04): business summary only, no amount, cost or price.
"""
from __future__ import annotations

import re
from datetime import date, timedelta

RETRY_DELAYS = (timedelta(minutes=1), timedelta(minutes=5), timedelta(minutes=15))
MAX_ATTEMPTS = len(RETRY_DELAYS) + 1

OVERDUE_TYPE = "WORK_PLAN_OVERDUE"
OVERDUE_DOMAIN = "DOM-04"

# Words that must not appear in a notification or push body (FR-AUTH-04: 금액·원가·가격; also profit and sales terms).
_FINANCIAL = re.compile(r"원가|금액|단가|가격|비용|손익|이익|손실|수익|매출|판매액|입금|정산액|\d[\d,\.]*\s*원")

GENERIC_OVERDUE_MESSAGE = "예정일이 지났으나 작업일지가 등록되지 않은 작업이 있습니다."


def retry_delay(attempts_made: int) -> timedelta | None:
    """Wait before the next attempt after *attempts_made* failed attempts; ``None`` when the notification is FAILED."""
    if attempts_made < 1:
        raise ValueError("attempts_made must be at least 1")
    if attempts_made > len(RETRY_DELAYS):
        return None
    return RETRY_DELAYS[attempts_made - 1]


def contains_financial_term(text: str | None) -> bool:
    return bool(text) and _FINANCIAL.search(text or "") is not None


def overdue_message(work_name: str | None, planned_date: date, overdue_days: int) -> str:
    """Business summary of a late plan. A work name that would trip the money guard falls back to a generic text."""
    name = (work_name or "").strip()
    msg = (
        f"'{name}' 작업이 예정일({planned_date.isoformat()})이 {overdue_days}일 지났으나 작업일지가 없습니다."
        if name
        else GENERIC_OVERDUE_MESSAGE
    )
    return GENERIC_OVERDUE_MESSAGE if contains_financial_term(msg) else msg
