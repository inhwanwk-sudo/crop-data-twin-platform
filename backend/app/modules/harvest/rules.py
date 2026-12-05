"""Pure rules of the harvest module (WO-303): quantity bounds, the stage chain, period and totals, the committed floor.

No database and no framework here, so the rules are unit-tested on their own.

* Raw quantity > 0 (FR-HARV-04); every other stage quantity >= 0 (a stage may be 0: nothing came out of it).
* Stage chain (FR-HARV-03, assumption A-2 of RESULT-WO-303): raw -> dried -> processed -> (marketable + non-marketable).
  Each stage is at most the nearest earlier stage that was entered (a skipped stage is skipped); marketable plus
  non-marketable is at most the nearest stage before them. ``marketable_qty`` is the sellable quantity read by the sales
  rule (FR-SALE-06).
* Cancelled rows are out of every period and total (ADR-0057). A missing stage counts as 0 in a total.
* Floor of a correction / cancellation (API spec section 11, FR-SALE-06): the live sellable total may not drop below the
  quantity already committed: direct sales + stored lots, a sale taken out of a lot is inside the lot (counted once).
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

MIN_YEAR, MAX_YEAR = 2000, 2100
MAX_QTY = Decimal("1000000000000")  # exclusive upper bound of every quantity (NUMERIC without scale in the DDL)

# A cycle in one of these statuses takes, corrects and cancels harvests; the others (SETTLED, CLOSED, CANCELLED,
# FAILED) do not (assumption A-1). Registering a harvest never changes the cycle status.
OPEN_CYCLE_STATUSES: tuple[str, ...] = ("PLANNED", "IN_PROGRESS", "HARVESTED")

STAGE_FIELDS: tuple[str, ...] = ("dried_qty", "processed_qty", "marketable_qty", "non_marketable_qty")
ZERO = Decimal(0)


@dataclass(frozen=True)
class StageIssue:
    field: str
    code: str
    message: str


def raw_issue(raw: Decimal) -> StageIssue | None:
    """FR-HARV-04: the raw harvest quantity must be above zero."""
    if raw <= 0:
        return StageIssue("raw_harvest_qty", "must_be_positive", "원물수확량은 0보다 커야 합니다")
    return None


def stage_issues(
    *, raw: Decimal, dried: Decimal | None, processed: Decimal | None, marketable: Decimal | None,
    non_marketable: Decimal | None,
) -> list[StageIssue]:
    """Problems of the stage chain; an empty list means consistent. Negative stages are reported first."""
    out: list[StageIssue] = []
    named = {"dried_qty": dried, "processed_qty": processed, "marketable_qty": marketable,
             "non_marketable_qty": non_marketable}
    for name, value in named.items():
        if value is not None and value < 0:
            out.append(StageIssue(name, "negative", "단계별 수량은 0 이상이어야 합니다"))
    if out:
        return out
    if dried is not None and dried > raw:
        out.append(StageIssue("dried_qty", "above_previous_stage", "건조후수량은 원물수확량을 넘을 수 없습니다"))
    base = dried if dried is not None else raw
    if processed is not None and processed > base:
        out.append(StageIssue("processed_qty", "above_previous_stage", "가공후수량은 앞 단계 수량을 넘을 수 없습니다"))
    if processed is not None:
        base = processed
    elif dried is None:
        base = raw
    if marketable is not None and marketable > base:
        out.append(StageIssue("marketable_qty", "above_previous_stage", "상품량은 앞 단계 수량을 넘을 수 없습니다"))
    if non_marketable is not None and non_marketable > base:
        msg = "비상품량은 앞 단계 수량을 넘을 수 없습니다"
        out.append(StageIssue("non_marketable_qty", "above_previous_stage", msg))
    if not out and marketable is not None and non_marketable is not None and marketable + non_marketable > base:
        msg = "상품량과 비상품량의 합은 앞 단계 수량을 넘을 수 없습니다"
        out.append(StageIssue("marketable_qty", "sum_above_previous_stage", msg))
        out.append(StageIssue("non_marketable_qty", "sum_above_previous_stage", msg))
    return out


@dataclass(frozen=True)
class HarvestFact:
    harvest_date: date
    raw_harvest_qty: Decimal
    dried_qty: Decimal | None = None
    processed_qty: Decimal | None = None
    marketable_qty: Decimal | None = None
    non_marketable_qty: Decimal | None = None
    cancelled: bool = False


@dataclass(frozen=True)
class Summary:
    count: int
    period_start: date | None
    period_end: date | None
    raw_total: Decimal
    dried_total: Decimal
    processed_total: Decimal
    marketable_total: Decimal
    non_marketable_total: Decimal


def summarize(facts: Iterable[HarvestFact]) -> Summary:
    """Harvest period = MIN..MAX(harvest_date) and the stage totals of the live rows (FR-HARV-02)."""
    live = [f for f in facts if not f.cancelled]
    dates = [f.harvest_date for f in live]
    return Summary(
        count=len(live),
        period_start=min(dates) if dates else None,
        period_end=max(dates) if dates else None,
        raw_total=sum((f.raw_harvest_qty for f in live), ZERO),
        dried_total=sum((f.dried_qty or ZERO for f in live), ZERO),
        processed_total=sum((f.processed_qty or ZERO for f in live), ZERO),
        marketable_total=sum((f.marketable_qty or ZERO for f in live), ZERO),
        non_marketable_total=sum((f.non_marketable_qty or ZERO for f in live), ZERO),
    )


def committed_quantity(*, sales_total: Decimal, sold_from_lots: Decimal, lots_total: Decimal) -> Decimal:
    """Quantity already taken out of the sellable stock: sales that did not come from a lot, plus what was stored."""
    direct = sales_total - sold_from_lots
    return max(direct, ZERO) + lots_total


def below_committed(marketable_total_after: Decimal, committed: Decimal) -> bool:
    return marketable_total_after < committed
