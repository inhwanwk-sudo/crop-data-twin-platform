"""Pure rules of the dashboard roll-up (no database; FR-PROFIT-03, FR-PROFIT-05; ADR-0015, ADR-0041, ADR-0176; WO-309).

* the figures of one crop cycle (``CycleFacts``) are added up per field, per crop or for the whole account; the profit
  rate of a group is derived from the group's sums (net profit / sales x 100, one decimal, half up), never averaged;
* a group is ``CONFIRMED`` only when every cycle in it is; a mix is ``PARTIALLY_CONFIRMED`` ("예상손익(부분확정)",
  FR-PROFIT-07) and an empty or unsettled group is ``PROVISIONAL``;
* what a caller sees follows the roles that granted the permission (``views_for``); every other key is removed, not
  blanked (ADR-0176 section 2).
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from app.core.errors import INVALID_QUERY, AppError, FieldError

SCOPES = ("field", "crop", "farm_business")
DEFAULT_SCOPE = "farm_business"
BASES = ("CASH", "MANAGEMENT")
DEFAULT_BASIS = "MANAGEMENT"

PROVISIONAL = "PROVISIONAL"
PARTIALLY_CONFIRMED = "PARTIALLY_CONFIRMED"
CONFIRMED = "CONFIRMED"
LABELS = {PROVISIONAL: "예상손익", PARTIALLY_CONFIRMED: "예상손익(부분확정)", CONFIRMED: "확정"}

FINANCE, COST, OPERATIONS, APPROVALS = "FINANCE", "COST", "OPERATIONS", "APPROVALS"

_ZERO = Decimal(0)
_CENT = Decimal("0.01")
_TENTH = Decimal("0.1")
_HUNDRED = Decimal(100)
_OPEN = ("PLANNED", "DELAYED", "IN_PROGRESS")

# permission seed (PROFIT_VIEW: FARM_OWNER, FARM_MANAGER, SALES_MANAGER, ACCOUNT_MANAGER; Permission map v1.12)
_ROLE_VIEWS: dict[str, frozenset[str]] = {
    "FARM_OWNER": frozenset({FINANCE, COST, OPERATIONS, APPROVALS}),
    "FARM_MANAGER": frozenset({COST, OPERATIONS}),
    "SALES_MANAGER": frozenset({FINANCE, COST}),
    "ACCOUNT_MANAGER": frozenset({FINANCE, COST}),
}
_ROLE_VIEW_NAMES = {"FARM_OWNER": "OWNER", "FARM_MANAGER": "MANAGER", "SALES_MANAGER": "SALES",
                    "ACCOUNT_MANAGER": "ACCOUNTING"}
_ROLE_ORDER = ("FARM_OWNER", "FARM_MANAGER", "SALES_MANAGER", "ACCOUNT_MANAGER")

GROUP_BASE_KEYS = ("group_key", "group_type", "name", "cycle_count")
_VIEW_KEYS: dict[str, tuple[str, ...]] = {
    COST: ("total_cost_amount",),
    FINANCE: ("total_cost_amount", "total_sales_amount", "other_income_amount", "asset_investment_amount",
              "net_profit_amount", "profit_rate_pct", "confirmation_status", "confirmation_label", "settled_amount",
              "received_amount", "outstanding_amount"),
    OPERATIONS: ("plan_total_count", "plan_completed_count", "plan_delayed_count", "work_log_count"),
}

# every key that carries money, sales or profit: the worker view must hold none of them (ADR-0176 section 2)
MONEY_KEYS = frozenset({
    "total_cost_amount", "total_sales_amount", "other_income_amount", "asset_investment_amount", "net_profit_amount",
    "profit_rate_pct", "settled_amount", "received_amount", "outstanding_amount", "expected_cost_amount",
    "unit_price_amount", "paid_amount", "sales_amount", "cost_amount",
})
_WORKER_PLAN_KEYS = ("work_plan_id", "crop_cycle_id", "planned_date", "status", "work_code", "work_name",
                     "target_quantity", "target_unit")


def q2(value: Decimal) -> Decimal:
    return value.quantize(_CENT, rounding=ROUND_HALF_UP)


def q1(value: Decimal) -> Decimal:
    return value.quantize(_TENTH, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class CycleFacts:
    """What the dashboard needs of one crop cycle (money from the profit module, counts from the plans)."""

    crop_cycle_id: str
    field_id: str
    field_name: str | None
    crop_id: str
    crop_name: str | None
    cost: Decimal
    sales: Decimal
    other_income: Decimal
    asset_investment: Decimal
    net_profit: Decimal
    settled: Decimal
    received: Decimal
    confirmation: str
    plan_total: int
    plan_completed: int
    plan_delayed: int
    work_log_count: int


def counted(cycle_status: str) -> bool:
    """A cancelled cycle is out of every figure (cancelled rows drop out of the aggregates, ADR-0057)."""
    return cycle_status != "CANCELLED"


# ---- query parsing --------------------------------------------------------------------------------------------------

def _invalid(name: str, message: str) -> AppError:
    return AppError(INVALID_QUERY, message, field_errors=[FieldError(name, "invalid_value", message)])


def parse_scope(raw: str | None) -> str:
    if raw is None:
        return DEFAULT_SCOPE
    if raw not in SCOPES:
        raise _invalid("scope", "scope는 field, crop, farm_business 중 하나입니다")
    return raw


def parse_basis(raw: str | None) -> str:
    if raw is None:
        return DEFAULT_BASIS
    if raw not in BASES:
        raise _invalid("basis", "basis는 CASH 또는 MANAGEMENT 중 하나입니다")
    return raw


def parse_period(raw: str | None, today: date) -> int:
    """The season year (``period=2027``); the current year when none is given."""
    if raw is None:
        return today.year
    if not re.fullmatch(r"\d{4}", raw) or not 1900 < int(raw) < 3000:
        raise _invalid("period", "period는 재배연도 4자리(예: 2027)입니다")
    return int(raw)


# ---- roll-up --------------------------------------------------------------------------------------------------------

def group_status(statuses: Iterable[str]) -> str:
    seen = set(statuses)
    if not seen or seen == {PROVISIONAL}:
        return PROVISIONAL
    if seen == {CONFIRMED}:
        return CONFIRMED
    return PARTIALLY_CONFIRMED


def rollup(facts: Sequence[CycleFacts]) -> dict[str, Any]:
    """The sums of the given cycles (exact decimals); ``profit_rate_pct`` is None when there are no sales."""
    sales = q2(sum((f.sales for f in facts), _ZERO))
    net = q2(sum((f.net_profit for f in facts), _ZERO))
    settled = q2(sum((f.settled for f in facts), _ZERO))
    received = q2(sum((f.received for f in facts), _ZERO))
    status = group_status(f.confirmation for f in facts)
    return {
        "cycle_count": len(facts),
        "total_cost_amount": q2(sum((f.cost for f in facts), _ZERO)),
        "total_sales_amount": sales,
        "other_income_amount": q2(sum((f.other_income for f in facts), _ZERO)),
        "asset_investment_amount": q2(sum((f.asset_investment for f in facts), _ZERO)),
        "net_profit_amount": net,
        "profit_rate_pct": None if sales == 0 else q1(net / sales * _HUNDRED),
        "settled_amount": settled,
        "received_amount": received,
        "outstanding_amount": q2(settled - received),
        "confirmation_status": status,
        "confirmation_label": LABELS[status],
        "plan_total_count": sum(f.plan_total for f in facts),
        "plan_completed_count": sum(f.plan_completed for f in facts),
        "plan_delayed_count": sum(f.plan_delayed for f in facts),
        "work_log_count": sum(f.work_log_count for f in facts),
    }


def group_facts(facts: Sequence[CycleFacts], scope: str, farm_key: str) -> list[dict[str, Any]]:
    """One row per field / crop (in first-seen order of the sorted input), or the single account row. Each row holds
    the roll-up plus ``group_key``, ``group_type``, ``name`` and the ``cycle_ids`` (internal; ``project`` drops it)."""
    if scope == "farm_business":
        return [{**rollup(facts), "group_key": farm_key, "group_type": scope, "name": None,
                 "cycle_ids": [f.crop_cycle_id for f in facts]}]
    buckets: dict[str, list[CycleFacts]] = {}
    names: dict[str, str | None] = {}
    for f in facts:
        key, name = (f.field_id, f.field_name) if scope == "field" else (f.crop_id, f.crop_name)
        buckets.setdefault(key, []).append(f)
        names[key] = name
    return [
        {**rollup(items), "group_key": key, "group_type": scope, "name": names[key],
         "cycle_ids": [f.crop_cycle_id for f in items]}
        for key, items in buckets.items()
    ]


# ---- what each role sees --------------------------------------------------------------------------------------------

def views_for(roles: Iterable[str]) -> frozenset[str]:
    """The widgets of the roles that granted the permission; a role outside the seed adds nothing."""
    out: set[str] = set()
    for role in roles:
        out |= _ROLE_VIEWS.get(role, frozenset())
    return frozenset(out)


def role_view(roles: Iterable[str]) -> str:
    held = set(roles)
    for role in _ROLE_ORDER:
        if role in held:
            return _ROLE_VIEW_NAMES[role]
    return "NONE"


def project(row: Mapping[str, Any], views: Iterable[str]) -> dict[str, Any]:
    """The keys of ``row`` the views allow (plus the group base); every other key is absent from the result."""
    keep = {k for k in GROUP_BASE_KEYS}
    for v in views:
        keep.update(_VIEW_KEYS.get(v, ()))
    return {k: v for k, v in row.items() if k in keep}


def delayed_plan_count(plans: Sequence[Mapping[str, Any]], today: date) -> int:
    """Plans marked DELAYED plus PLANNED ones whose date has passed (the batch marks them later, ADR-0052)."""
    n = 0
    for p in plans:
        if p["status"] == "DELAYED":
            n += 1
        elif p["status"] == "PLANNED" and date.fromisoformat(str(p["planned_date"])[:10]) < today:
            n += 1
    return n


def worker_view(
    cycles: Sequence[Mapping[str, Any]], plans: Sequence[Mapping[str, Any]], my_log_count: int, today: date
) -> dict[str, Any]:
    """The FIELD_WORKER view: work only. Plans keep a whitelist of keys (no cost, price or profit key exists here)."""
    mine = [{k: p[k] for k in _WORKER_PLAN_KEYS if k in p} for p in plans]
    today_plans = [p for p in mine if str(p["planned_date"])[:10] == today.isoformat() and p["status"] in _OPEN]
    return {
        "role_view": "WORKER",
        "cycles": [{k: c.get(k) for k in ("crop_cycle_id", "field_id", "field_name", "crop_name", "status")}
                   for c in cycles],
        "plans": mine,
        "today_plans": today_plans,
        "today_plan_count": len(today_plans),
        "my_work_log_count": my_log_count,
    }
