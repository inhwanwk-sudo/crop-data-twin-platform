"""Dashboard roll-up and role views (FR-PROFIT-03, FR-PROFIT-05; ADR-0015, ADR-0041, ADR-0176; WO-309).

The money of a cycle is computed from the sources through the batch functions of the owning modules (ADR-0183, WO-438):
cost_totals_of_cycles, subsidy_breakdowns_of_cycles, sales_totals_of_cycles, settlement_totals_of_cycles,
received_amounts_of_cycles, list_plans_of_cycles and, for the Extended loss widget, profit.loss_factors_of_cycles
(the hook the storage module fills; this package imports no Extended module, ADR-0180). That is a constant number of
read statements whatever the cycle count and NO write: ``profit_summary`` is neither read nor stored here, so the
figures follow every cost, sale, settlement and payment at once. The arithmetic (net profit, subsidy effect,
confirmation state) is the profit module's public ``figures_from_totals`` / ``confirmation_of_counts``, so the values
equal those of ``GET /crop-cycles/{id}/profit-summary``. Other modules are reached through their public functions only
(PD-33). The service never writes or commits.

Assumptions (RESULT-WO-309 section 5): the roll-up covers the cycles of one season year (``period``) of one account that
the caller may see (data scope); cancelled cycles are out; a delayed plan is a DELAYED one or an open one past its date.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy.engine import Connection

from app.core import audit
from app.core.errors import PERMISSION_DENIED, AppError
from app.core.permissions import AuthzContext
from app.modules.cost import cost_totals_of_cycles
from app.modules.crop_cycle import visible_cycle_ids
from app.modules.dashboard import repo, rules
from app.modules.payment import received_amounts_of_cycles
from app.modules.profit import confirmation_of_counts, figures_from_totals, loss_factors_of_cycles
from app.modules.sales import sales_totals_of_cycles
from app.modules.settlement import pending_settlement_confirmations, settlement_totals_of_cycles
from app.modules.subsidy import subsidy_breakdowns_of_cycles
from app.modules.work_plan import list_plans_of_cycles

_OPEN = ("PLANNED", "DELAYED", "IN_PROGRESS")
_SEOUL = ZoneInfo("Asia/Seoul")


def today_seoul() -> date:
    return datetime.now(_SEOUL).date()


def _dec(value: Any) -> Decimal:
    return Decimal(str(value)) if value is not None else Decimal(0)


def _visible(conn: Connection, ctx: AuthzContext, farm: uuid.UUID, year: int) -> list[dict[str, Any]]:
    cycles = repo.list_cycles(conn, farm, year)
    allowed = visible_cycle_ids(conn, ctx)
    return cycles if allowed is None else [c for c in cycles if c["crop_cycle_id"] in allowed]


def _plan_counts(plans: list[dict[str, Any]], today: date) -> tuple[int, int, int, int, int]:
    """(total, completed, delayed, open, due today) of the live plans of one cycle."""
    due = sum(1 for p in plans if p["status"] in _OPEN and str(p["planned_date"])[:10] == today.isoformat())
    return (len(plans), sum(1 for p in plans if p["status"] == "COMPLETED"), rules.delayed_plan_count(plans, today),
            sum(1 for p in plans if p["status"] in _OPEN), due)


def build_metrics(
    conn: Connection, ctx: AuthzContext, farm: uuid.UUID, scope: str, year: int, basis: str, today: date | None = None
) -> dict[str, Any]:
    """The dashboard of ``farm`` for a season year, shaped by the views of the roles that granted PROFIT_VIEW."""
    views = rules.views_for(ctx.roles)
    if not views:  # defence in depth: the permission gate has already refused such a caller
        raise AppError(PERMISSION_DENIED, "접근 권한이 없습니다")
    day = today if today is not None else today_seoul()
    cycles = _visible(conn, ctx, farm, year)
    ids = [c["crop_cycle_id"] for c in cycles]

    summaries: dict[str, dict[str, Any]] = {}
    if rules.FINANCE in views or rules.COST in views:
        summaries = _summaries(conn, ids, basis)
    plans = list_plans_of_cycles(conn, ids) if rules.OPERATIONS in views else {}
    logs = repo.live_log_counts(conn, ids) if rules.OPERATIONS in views else {}

    facts: list[rules.CycleFacts] = []
    ops = {"today_plan_count": 0, "delayed_plan_count": 0, "open_plan_count": 0, "work_log_count": 0}
    for c in cycles:
        cid = c["crop_cycle_id"]
        s = summaries.get(cid, {})
        total, done, late, open_, due = _plan_counts(plans.get(cid, []), day)
        ops["today_plan_count"] += due
        ops["delayed_plan_count"] += late
        ops["open_plan_count"] += open_
        ops["work_log_count"] += logs.get(cid, 0)
        facts.append(rules.CycleFacts(
            crop_cycle_id=cid, field_id=c["field_id"], field_name=c["field_name"], crop_id=c["crop_id"],
            crop_name=c["crop_name"], cost=_dec(s.get("total_cost_amount")), sales=_dec(s.get("total_sales_amount")),
            other_income=_dec(s.get("other_income_amount")), asset_investment=_dec(s.get("asset_investment_amount")),
            net_profit=_dec(s.get("net_profit_amount")), settled=_dec(s.get("settled_amount")),
            received=_dec(s.get("received_amount")), confirmation=s.get("confirmation_status", rules.PROVISIONAL),
            plan_total=total, plan_completed=done, plan_delayed=late, work_log_count=logs.get(cid, 0),
        ))

    whole = rules.project(rules.group_facts(facts, "farm_business", str(farm))[0], views)
    out: dict[str, Any] = {
        "farm_business_id": str(farm), "scope": scope, "period": year, "basis": basis,
        "role_view": rules.role_view(ctx.roles), "views": sorted(views), "cycle_count": len(facts),
        "totals": {k: v for k, v in whole.items() if k not in ("group_key", "group_type", "name")},
        "groups": [rules.project(g, views) for g in rules.group_facts(facts, scope, str(farm))],
    }
    if rules.OPERATIONS in views:
        out["operations"] = ops
    if rules.APPROVALS in views:
        idset = set(ids)
        pending_sales = sum(v["pending_count"] for v in sales_totals_of_cycles(conn, ids).values())
        waiting = [i for i in pending_settlement_confirmations(conn, [farm], include_amount=False)
                   if i["crop_cycle_id"] in idset]
        out["approvals"] = {"pending_sales_confirm_count": pending_sales, "pending_settlement_count": len(waiting)}
    if rules.FINANCE in views:
        out["extended"] = {"loss_factors": _loss_widget(conn, ids, summaries)}  # Extended (ADR-0055)
    return audit.to_jsonable(out)


def _summaries(conn: Connection, ids: list[str], basis: str) -> dict[str, dict[str, Any]]:
    """The profit figures of every cycle on ``basis`` from the batch reads (read-only; ADR-0183 decision 1). The keys
    are those of the profit view the roll-up reads. Nothing is stored."""
    costs = cost_totals_of_cycles(conn, ids)
    subsidies = subsidy_breakdowns_of_cycles(conn, ids)
    sales = sales_totals_of_cycles(conn, ids)
    settled = settlement_totals_of_cycles(conn, ids)
    received = received_amounts_of_cycles(conn, ids)
    zero = Decimal(0)
    out: dict[str, dict[str, Any]] = {}
    for cid in ids:
        sub = subsidies.get(cid, {})
        fig = figures_from_totals(
            costs.get(cid, {}).get(basis, zero), sales.get(cid, {}).get("sales_amount", zero),
            sub.get("operating_offset_amount", zero), sub.get("income_offset_amount", zero),
            sub.get("asset_investment_amount", zero),
        )
        out[cid] = {
            **fig, "settled_amount": settled.get(cid, {}).get("settled_amount", zero),
            "received_amount": received.get(cid, zero),
            "confirmation_status": confirmation_of_counts(
                sales.get(cid, {}).get("live_count", 0), settled.get(cid, {}).get("settled_sale_count", 0)),
        }
    return out


def _loss_widget(conn: Connection, ids: list[str], summaries: dict[str, dict[str, Any]]) -> Any:
    """Sum of the ``loss_factors`` figures of the cycles of the roll-up (ADR-0055, ADR-0180 #1; WO-407, WO-438). Only a
    cycle with a live storage lot or a live disaster log carries them (the others stay the W3 empty list); when no cycle
    has any the widget stays ``[]``. Figures only: no money total of the roll-up changes."""
    per_cycle = loss_factors_of_cycles(conn, {cid: _dec(summaries[cid]["total_cost_amount"]) for cid in ids})
    if not per_cycle:
        return []
    objects = list(per_cycle.values())
    return {
        "storage_loss_qty": sum((o["storage_loss_qty"] for o in objects), Decimal(0)),
        "storage_loss_amount": sum((o["storage_loss_amount"] for o in objects), Decimal(0)),
        "disaster_estimated_loss_amount": sum((o["disaster_estimated_loss_amount"] for o in objects), Decimal(0)),
        "disaster_is_estimate": True,
    }


def worker_dashboard(
    conn: Connection, ctx: AuthzContext, farm: uuid.UUID, year: int, today: date | None = None
) -> dict[str, Any]:
    """Public: the FIELD_WORKER view: assigned cycles, the caller's own plans and log count, no money key at all.

    Served by GET /dashboard/worker (WORK_LOG_VIEW); the metrics route refuses FIELD_WORKER (RESULT-WO-309)."""
    day = today if today is not None else today_seoul()
    cycles = _visible(conn, ctx, farm, year)
    me = str(ctx.user_id)
    by_cycle = list_plans_of_cycles(conn, [c["crop_cycle_id"] for c in cycles], assignee_id=ctx.user_id)
    mine = [p for c in cycles for p in by_cycle[c["crop_cycle_id"]] if str(p.get("assignee_id")) == me]
    counts = repo.live_log_counts(conn, [c["crop_cycle_id"] for c in cycles], ctx.user_id)
    view = rules.worker_view(cycles, mine, sum(counts.values()), day)
    return audit.to_jsonable(view)
