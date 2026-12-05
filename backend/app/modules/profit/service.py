"""Profit summary logic (FR-PROFIT-01, 02, 04, 06, 07, 08, 09; ADR-0015/0055/0098/0101/0110/0156, BMD-0013; WO-308).

Read-through with a stored copy: every read recalculates the figures of the crop cycle from the sources and upserts
``profit_summary`` (one row per cycle and basis, ``UNIQUE (crop_cycle_id, profit_basis)``), so the figures follow every
cost, sale, settlement, payment and subsidy write at once without a hook in the writing modules (the hook request is
in RESULT-WO-308). The service never commits: the router commits once.

Other modules are reached only through their public functions (PD-33): ``cost.cost_total_by_basis`` (labor cash comes
from ``labor_usage.cash_cost_amount`` there, no double counting), ``subsidy.subsidy_breakdown_of_cycle``,
``harvest.total_harvest_qty``, ``sales.list_sales_of_cycle`` / ``net_sales_amount``, ``settlement.settled_amount`` /
``settlement_statuses_of_sales``, ``payment.received_amount``, ``crop_cycle.get_crop_cycle``.

Assumptions (RESULT-WO-308 section 5, conservative defaults):
* total sales = the non-cancelled sales (pending and confirmed) of the cycle, the same figure on both bases;
* confirmation = share of those sales that have a CONFIRMED settlement (cancelled settlement goes back);
* breakeven and the realized unit price use CONFIRMED sales only, net of the confirmed settlement deductions;
* the harvest quantity compared with the target is the live raw (``raw_harvest_qty``) total, the profit compared with
  the target is the net profit of the chosen basis;
* ``loss_factors`` is an empty list unless the cycle has a live storage lot or disaster log (then the object of the
  Extended modules, WO-407); it never changes the net profit (ADR-0055).
"""
from __future__ import annotations

from collections.abc import Callable, Sequence
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import audit
from app.core.errors import INVALID_QUERY, AppError, FieldError
from app.modules.cost import cost_total_by_basis
from app.modules.crop_cycle import get_crop_cycle
from app.modules.harvest import total_harvest_qty
from app.modules.payment import received_amount
from app.modules.profit import rules
from app.modules.sales import list_sales_of_cycle, net_sales_amount
from app.modules.settlement import settled_amount, settlement_statuses_of_sales
from app.modules.subsidy import Breakdown, subsidy_breakdown_of_cycle

_ZERO = Decimal(0)


def parse_basis(basis: str | None, profit_basis: str | None) -> str | None:
    """The basis of a request (``basis`` or its alias ``profit_basis``); ``None`` when none is given. A value other than
    CASH / MANAGEMENT, or two different values, is 400 INVALID_QUERY."""
    given = [(n, v) for n, v in (("basis", basis), ("profit_basis", profit_basis)) if v is not None]
    for name, value in given:
        if value not in rules.BASES:
            msg = "basis는 CASH 또는 MANAGEMENT 중 하나입니다"
            raise AppError(INVALID_QUERY, msg, field_errors=[FieldError(name, "invalid_value", msg)])
    if len({v for _, v in given}) > 1:
        msg = "basis와 profit_basis가 서로 다릅니다"
        raise AppError(INVALID_QUERY, msg, field_errors=[FieldError("profit_basis", "conflict", msg)])
    return given[0][1] if given else None


def _dec(value: Any) -> Decimal | None:
    return None if value is None else Decimal(str(value))


def _view(basis: str, fig: rules.Figures, realized: rules.Realized, harvest_qty: Decimal,
          target_qty: Decimal | None, target_profit: Decimal | None) -> dict[str, Any]:
    be = rules.breakeven(fig.total_cost_amount, realized)
    return {
        "basis": basis,
        "total_cost_amount": fig.total_cost_amount,
        "total_sales_amount": fig.total_sales_amount,
        "other_income_amount": fig.other_income_amount,
        "asset_investment_amount": fig.asset_investment_amount,
        "net_profit_amount": fig.net_profit_amount,
        "profit_rate_pct": fig.profit_rate_pct,
        "profit_rate_reason": fig.profit_rate_reason,
        "breakeven_qty_kg": be.qty_kg,
        "breakeven_price_per_kg": be.price_per_kg,
        "realized_unit_price": be.realized_unit_price,
        "breakeven_unavailable_reason": be.reason,
        "breakeven_unavailable_message": None if be.reason is None else rules.REASON_MESSAGES[be.reason],
        "target_gap": rules.target_gap(target_qty, harvest_qty, target_profit, fig.net_profit_amount),
    }


def _calculate(conn: Connection, crop_cycle_id: str) -> dict[str, Any]:
    """All figures of one cycle from the sources: one view per basis plus the cycle-level facts (exact decimals)."""
    cycle = get_crop_cycle(conn, crop_cycle_id)  # 404 when unknown
    cid = str(cycle["crop_cycle_id"])
    raw = subsidy_breakdown_of_cycle(conn, cid)
    breakdown = Breakdown(
        Decimal(str(raw["operating_offset_amount"])), Decimal(str(raw["income_offset_amount"])),
        Decimal(str(raw["asset_investment_amount"])),
    )
    sales = list_sales_of_cycle(conn, cid)  # live rows only (cancelled sales are out of every figure)
    statuses = settlement_statuses_of_sales(conn, [s["sales_log_id"] for s in sales])  # one statement (QA-D-067)
    facts = [
        rules.SaleFact(
            str(s["approval_status"]), Decimal(str(s["sold_qty"])), Decimal(str(s["sales_amount"])),
            statuses[str(s["sales_log_id"])] == rules.SALE_CONFIRMED,
        )
        for s in sales
    ]
    settled_total = settled_amount(conn, cid)
    realized = rules.realized_sales(facts, settled_total)
    sales_total = net_sales_amount(conn, cid)
    harvest_qty = total_harvest_qty(conn, cid).raw_total
    target_qty = _dec(cycle.get("target_harvest_qty"))
    target_profit = _dec(cycle.get("target_revenue_amount"))
    costs = {b: cost_total_by_basis(conn, cid, b) for b in rules.BASES}
    figs = {b: rules.figures(costs[b], sales_total, breakdown) for b in rules.BASES}
    views = {b: _view(b, figs[b], realized, harvest_qty, target_qty, target_profit) for b in rules.BASES}
    settled_sales = sum(1 for f in facts if f.settled)
    received = received_amount(conn, cid)
    has_cost = any(v != 0 for v in costs.values()) or any(
        v != 0 for v in (breakdown.operating_offset_amount, breakdown.income_offset_amount,
                         breakdown.asset_investment_amount))
    status = rules.confirmation_status(len(facts), settled_sales)
    return {
        "crop_cycle_id": cid,
        "views": views,
        "figures": figs,
        "breakdown": breakdown,
        "status": status,
        "sales_count": len(facts),
        "confirmed_sales_count": realized.count,
        "settled_sales_count": settled_sales,
        "settled_amount": settled_total,
        "received_amount": received,
        "outstanding_amount": rules.q2(settled_total - received),
        "notice": rules.data_notice(has_cost=has_cost, has_sales=bool(facts)),
    }


def _upsert(conn: Connection, calc: dict[str, Any]) -> dict[str, Any]:
    """Store both bases; returns ``{basis: calculated_at}``. One row per cycle and basis (no physical delete)."""
    stamps: dict[str, Any] = {}
    for basis, v in calc["views"].items():
        stamps[basis] = conn.execute(
            text(
                """INSERT INTO profit_summary
                       (crop_cycle_id, profit_basis, total_cost_amount, total_sales_amount, net_profit_amount,
                        confirmation_status, operating_offset_amount, other_income_amount, asset_investment_amount,
                        profit_rate_pct, calculated_at)
                   VALUES (:c, :b, :cost, :sales, :net, :st, :op, :inc, :asset, :rate, now())
                   ON CONFLICT (crop_cycle_id, profit_basis) DO UPDATE SET
                       total_cost_amount = EXCLUDED.total_cost_amount,
                       total_sales_amount = EXCLUDED.total_sales_amount,
                       net_profit_amount = EXCLUDED.net_profit_amount,
                       confirmation_status = EXCLUDED.confirmation_status,
                       operating_offset_amount = EXCLUDED.operating_offset_amount,
                       other_income_amount = EXCLUDED.other_income_amount,
                       asset_investment_amount = EXCLUDED.asset_investment_amount,
                       profit_rate_pct = EXCLUDED.profit_rate_pct,
                       calculated_at = now()
                   RETURNING calculated_at"""
            ),
            {
                "c": calc["crop_cycle_id"], "b": basis, "cost": v["total_cost_amount"],
                "sales": v["total_sales_amount"], "net": v["net_profit_amount"], "st": calc["status"],
                "op": calc["breakdown"].operating_offset_amount, "inc": v["other_income_amount"],
                "asset": v["asset_investment_amount"], "rate": v["profit_rate_pct"],
            },
        ).scalar_one()
    return stamps


LossFactorsProvider = Callable[[Connection, str, Decimal], Any]
_loss_factors_provider: LossFactorsProvider | None = None


def register_loss_factors_provider(provider: LossFactorsProvider | None) -> None:
    """Hook of the Extended modules (ADR-0055, ADR-0180 #1; WO-407): ``provider(conn, crop_cycle_id, total_cost)``
    answers the ``loss_factors`` of a cycle (an object when the cycle has a live storage lot or disaster log, else the
    W3 empty list). Registered when the storage module loads; this module imports no Extended module. ``None``
    removes it."""
    global _loss_factors_provider
    _loss_factors_provider = provider


LossFactorsBatchProvider = Callable[[Connection, dict[str, Decimal]], dict[str, dict[str, Decimal]]]
_loss_factors_batch_provider: LossFactorsBatchProvider | None = None


def register_loss_factors_batch_provider(provider: LossFactorsBatchProvider | None) -> None:
    """Hook of the Extended modules (ADR-0183, WO-438): ``provider(conn, {cycle_id: total_cost})`` answers the
    ``loss_factors`` figures of MANY cycles in a constant number of statements (only cycles with a live storage lot or
    disaster log are in the answer). Registered when the storage module loads, next to the per-cycle provider; this
    module imports no Extended module. ``None`` removes it."""
    global _loss_factors_batch_provider
    _loss_factors_batch_provider = provider


def loss_factors_of_cycles(conn: Connection, total_costs: dict[str, Decimal]) -> dict[str, dict[str, Decimal]]:
    """Public (ADR-0183, WO-438): the ``loss_factors`` figures of many cycles for the dashboard roll-up, read-only. An
    empty answer when no Extended module registered the batch hook (the W3 behavior: no widget figures)."""
    if _loss_factors_batch_provider is None or not total_costs:
        return {}
    return _loss_factors_batch_provider(conn, total_costs)


def _loss_factors(conn: Connection, cid: str, total_cost: Decimal) -> Any:
    """``loss_factors`` of a cycle: figures only, the net profit is never touched (ADR-0055)."""
    return [] if _loss_factors_provider is None else _loss_factors_provider(conn, cid, total_cost)


def _present(
    calc: dict[str, Any], stamps: dict[str, Any], basis: str, loss_factors: Any = None
) -> dict[str, Any]:
    views = calc["views"]
    chosen = dict(views[basis])
    b: Breakdown = calc["breakdown"]
    out: dict[str, Any] = {
        "crop_cycle_id": calc["crop_cycle_id"],
        "profit_basis": basis,  # the alias of ``basis`` (spec Core v1.26, EG-25)
        **chosen,
        "subsidy_breakdown": {
            "operating_offset_amount": b.operating_offset_amount,
            "income_offset_amount": b.income_offset_amount,
            "asset_investment_amount": b.asset_investment_amount,
        },
        "confirmation_status": calc["status"],
        "confirmation_label": rules.confirmation_label(calc["status"]),
        "sales_count": calc["sales_count"],
        "confirmed_sales_count": calc["confirmed_sales_count"],
        "settled_sales_count": calc["settled_sales_count"],
        "settled_amount": calc["settled_amount"],
        "received_amount": calc["received_amount"],
        "outstanding_amount": calc["outstanding_amount"],
        "data_notice": calc["notice"],
        "loss_factors": [] if loss_factors is None else loss_factors,  # ADR-0055: never subtracted from the net profit
        "by_basis": {k: dict(v) for k, v in views.items()},
        "basis_comparison": rules.compare_bases(calc["figures"][rules.CASH], calc["figures"][rules.MANAGEMENT]),
        "calculated_at": stamps[basis],
    }
    return audit.to_jsonable(out)


def recalculate_profit_summary(conn: Connection, crop_cycle_id: str, basis: str | None = None) -> dict[str, Any]:
    """Public: recalculate the figures of a crop cycle from the sources, upsert ``profit_summary`` (CASH and
    MANAGEMENT) and return the view of ``basis`` (default MANAGEMENT) with both bases under ``by_basis``.

    404 when the cycle is unknown. Never commits; the caller owns the transaction."""
    chosen = basis if basis is not None else rules.DEFAULT_BASIS
    if chosen not in rules.BASES:
        msg = "basis는 CASH 또는 MANAGEMENT 중 하나입니다"
        raise AppError(INVALID_QUERY, msg, field_errors=[FieldError("basis", "invalid_value", msg)])
    calc = _calculate(conn, crop_cycle_id)
    stamps = _upsert(conn, calc)
    factors = _loss_factors(conn, str(calc["crop_cycle_id"]), calc["views"][chosen]["total_cost_amount"])
    return _present(calc, stamps, chosen, factors)


def get_profit_summary(conn: Connection, crop_cycle_id: str, basis: str | None = None) -> dict[str, Any]:
    """Public: the profit summary of one cycle on one basis (default MANAGEMENT), calculated now from the sources and
    stored (read-through). Same shape as ``recalculate_profit_summary``."""
    return recalculate_profit_summary(conn, crop_cycle_id, basis)


def list_profit_summaries(
    conn: Connection, crop_cycle_ids: Sequence[str], basis: str | None = None
) -> list[dict[str, Any]]:
    """Public: ``get_profit_summary`` for each cycle, in the given order (for the dashboard roll-up, WO-309)."""
    return [get_profit_summary(conn, cid, basis) for cid in crop_cycle_ids]


def figures_from_totals(
    cost_total: Decimal, sales_total: Decimal, operating_offset: Decimal, income_offset: Decimal,
    asset_investment: Decimal,
) -> dict[str, Any]:
    """Public (ADR-0183, WO-438): the profit figures of ONE cycle and ONE basis from already-summed totals, by the very
    arithmetic of ``recalculate_profit_summary`` (``rules.figures``): nothing is read or stored. The dashboard feeds it
    the totals of a farm-level aggregate query. Returns exact ``Decimal`` values."""
    f = rules.figures(cost_total, sales_total, Breakdown(operating_offset, income_offset, asset_investment))
    return {
        "total_cost_amount": f.total_cost_amount, "total_sales_amount": f.total_sales_amount,
        "other_income_amount": f.other_income_amount, "asset_investment_amount": f.asset_investment_amount,
        "net_profit_amount": f.net_profit_amount,
    }


def confirmation_of_counts(live_sales: int, settled_sales: int) -> str:
    """Public (ADR-0183): the confirmation state of a cycle from its live and settled sale counts (FR-PROFIT-07)."""
    return rules.confirmation_status(live_sales, settled_sales)
