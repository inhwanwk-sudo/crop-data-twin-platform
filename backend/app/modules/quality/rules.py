"""Pure rules of the quality module (no database; FR-QUAL-03; ADR-0055).

KPI commercialization rate = Σ marketable_qty ÷ Σ raw_harvest_qty and defect rate = Σ non_marketable_qty ÷ Σ
raw_harvest_qty, both over the LIVE ``harvest_log`` rows of a crop cycle (cancelled rows are out; the denominator is the
raw quantity). The rates the quality test itself carries (``marketable_rate`` / ``defect_rate``) are sample values and
only shown apart as reference (``sample_rates``); they never feed the KPI.

Assumptions (RESULT-WO-405):
* A-1 A percent is shown with one decimal, half up (the rule ``profit.rules.q1`` already uses for ``profit_rate_pct``);
  the API spec names no rounding rule.
* A-2 A harvest whose ``marketable_qty`` / ``non_marketable_qty`` is not entered counts as 0 in the numerator while its
  raw quantity stays in the denominator (the spec's literal sums); the count of such harvests is returned so a screen
  can warn that the rate is incomplete.
* A-3 No live harvest, or a raw total of 0, gives ``None`` rates with the reason ``NO_HARVEST`` (never a division by 0).
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

NO_HARVEST = "NO_HARVEST"
_ZERO = Decimal(0)
_HUNDRED = Decimal(100)
_TENTH = Decimal("0.1")


def q1(value: Decimal) -> Decimal:
    """One decimal, half up (percent)."""
    return value.quantize(_TENTH, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class HarvestFact:
    raw: Decimal
    marketable: Decimal | None
    non_marketable: Decimal | None
    cancelled: bool = False


@dataclass(frozen=True)
class KpiRates:
    raw_total: Decimal
    marketable_total: Decimal
    non_marketable_total: Decimal
    harvest_count: int
    marketable_missing_count: int
    non_marketable_missing_count: int
    marketable_rate_pct: Decimal | None
    defect_rate_pct: Decimal | None
    null_reason: str | None


def kpi_rates(facts: Iterable[HarvestFact]) -> KpiRates:
    live = [f for f in facts if not f.cancelled]
    raw = sum((f.raw for f in live), _ZERO)
    marketable = sum((f.marketable or _ZERO for f in live), _ZERO)
    non_marketable = sum((f.non_marketable or _ZERO for f in live), _ZERO)
    counts = (len(live), sum(1 for f in live if f.marketable is None),
              sum(1 for f in live if f.non_marketable is None))
    if not live or raw == 0:
        return KpiRates(raw, marketable, non_marketable, *counts, None, None, NO_HARVEST)
    return KpiRates(raw, marketable, non_marketable, *counts, q1(marketable / raw * _HUNDRED),
                    q1(non_marketable / raw * _HUNDRED), None)


@dataclass(frozen=True)
class SampleFact:
    marketable_rate: Decimal | None
    defect_rate: Decimal | None
    whole_grain_rate: Decimal | None
    moisture: Decimal | None
    cancelled: bool = False


@dataclass(frozen=True)
class SampleRates:
    test_count: int
    marketable_rate_avg: Decimal | None
    defect_rate_avg: Decimal | None
    whole_grain_rate_avg: Decimal | None
    moisture_avg: Decimal | None


def _mean(values: list[Decimal]) -> Decimal | None:
    return q1(sum(values, _ZERO) / len(values)) if values else None


def sample_rates(facts: Iterable[SampleFact]) -> SampleRates:
    """Reference values: the plain mean of the entered values of the live tests (a value left empty is not a 0)."""
    live = [f for f in facts if not f.cancelled]

    def entered(name: str) -> list[Decimal]:
        return [v for f in live if (v := getattr(f, name)) is not None]

    return SampleRates(len(live), _mean(entered("marketable_rate")), _mean(entered("defect_rate")),
                       _mean(entered("whole_grain_rate")), _mean(entered("moisture")))
