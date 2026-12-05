"""Cost and rate limits of the AI advice call (ADR-0158 #6 and the 2026-11-30 auto-approved defaults).

One place for every number. The monthly budget has no default: without ``AI_ADVICE_MONTHLY_BUDGET_USD`` the budget
check is off (the OpenRouter key's own credit limit is the outer guard).
"""
from __future__ import annotations

import os
from collections.abc import Mapping

FARM_DAILY_LIMIT = 30  # requests per farm and rolling day; more is 429
USER_MINUTE_LIMIT = 5  # requests per user and rolling minute; more is 429
DUPLICATE_WINDOW_SECONDS = 60  # asking again about the same record inside this window reuses the advice
IN_FLIGHT_SECONDS = 60  # a request without an outcome younger than this blocks a second one (409)
MAX_TOKENS = 600  # answer token cap sent with the request
ENV_MONTHLY_BUDGET = "AI_ADVICE_MONTHLY_BUDGET_USD"


def monthly_budget_usd(env: Mapping[str, str] | None = None) -> float | None:
    """The monthly spending cap in USD, or None when it is not set (or not a positive number): the check is then off."""
    raw = (env if env is not None else os.environ).get(ENV_MONTHLY_BUDGET, "").strip()
    if not raw:
        return None
    try:
        value = float(raw)
    except ValueError:
        return None
    return value if value > 0 else None
