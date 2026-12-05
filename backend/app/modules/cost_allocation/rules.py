"""Pure rules of the shared-cost allocation: no database (FR-COST-03, FR-COST-09; ADR-0012, ADR-0054 pattern B').

* A shared cost is split over several crop cycles by a basis: ``AREA`` (cultivation area), ``PERIOD`` (cultivation
  days) or ``USAGE`` (the caller names the amount of every cycle; there is no usage figure to read from the data).
  These three are the ones named by FR-COST-03; the other ADR-0012 bases (work hours, sales share, stored/shipped
  quantity) need a decision before they get a code.
* Amounts are exact decimals with at most two places (won and jeon). Each share is cut DOWN to 0.01 and the rest (at
  most one cent per cycle) goes to the cycle with the largest weight, the first listed on a tie, so the shares
  always add up to the total to the last cent. There is no ADR for the remainder; this is the conservative default
  of RESULT-WO-302.
* Re-allocation never deletes a row: a cycle that drops out of the targets keeps its row with amount 0, a new
  cycle gets a new row, a cycle that comes back reuses its row (ADR-0054 pattern B').
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_DOWN, Decimal, localcontext

AREA = "AREA"
PERIOD = "PERIOD"
USAGE = "USAGE"
BASES: tuple[str, ...] = (AREA, PERIOD, USAGE)

CENT = Decimal("0.01")
ZERO = Decimal(0)
MAX_AMOUNT = Decimal("1000000000000")  # exclusive upper bound of one amount (same bound as the cost module)


def _is_cents(value: Decimal) -> bool:
    exp = value.as_tuple().exponent
    return isinstance(exp, int) and exp >= -2


def split_by_weights(total: Decimal, weights: Sequence[tuple[str, Decimal]]) -> dict[str, Decimal]:
    """Shares of ``total`` by weight, to the cent, adding up exactly to ``total``. ``ValueError`` on a negative total or
    weight, a total with more than two places, no weights, a repeated key or weights that add up to zero."""
    if total < 0 or not total.is_finite() or not _is_cents(total):
        raise ValueError("total must be a non-negative amount with at most two decimal places")
    if not weights:
        raise ValueError("at least one weight is required")
    keys = [k for k, _ in weights]
    if len(set(keys)) != len(keys):
        raise ValueError("a target is listed twice")
    if any(w < 0 or not w.is_finite() for _, w in weights):
        raise ValueError("weights must not be negative")
    weight_sum = sum((w for _, w in weights), ZERO)
    if weight_sum <= 0:
        raise ValueError("the weights add up to zero")
    with localcontext() as ctx:
        ctx.prec = 60
        shares = {k: (total * w / weight_sum).quantize(CENT, rounding=ROUND_DOWN) for k, w in weights}
    remainder = total - sum(shares.values(), ZERO)
    if remainder:
        biggest = max(weights, key=lambda kw: kw[1])[0]  # max() keeps the first of equal weights
        shares[biggest] += remainder
    return shares


def period_days(start: date, end: date) -> int:
    """Cultivation days, both ends counted."""
    if end < start:
        raise ValueError("the end is before the start")
    return (end - start).days + 1


def check_explicit_amounts(
    total: Decimal, targets: Sequence[str], amounts: Mapping[str, Decimal]
) -> dict[str, Decimal]:
    """The per-cycle amounts the caller named: exactly the targets, none negative, to the cent, adding up to ``total``
    (API spec Core v1.26 section E: a sum different from the amount is refused). Returns them in target order."""
    if set(amounts) != set(targets) or len(amounts) != len(targets):
        raise ValueError("the amounts must name exactly the target cycles")
    if any(a < 0 or not a.is_finite() or not _is_cents(a) for a in amounts.values()):
        raise ValueError("amounts must be non-negative with at most two decimal places")
    if sum(amounts.values(), ZERO) != total:
        raise ValueError("the amounts do not add up to the total")
    return {t: amounts[t] for t in targets}


@dataclass(frozen=True)
class ReallocationPlan:
    amounts: dict[str, Decimal]  # every cycle of the group after the change (dropped ones at 0)
    update: list[str]  # cycles that already have a row (rewritten, dropped ones included)
    insert: list[str]  # cycles that get a new row
    zeroed: list[str]  # cycles that dropped out: their row stays with amount 0


def plan_reallocation(existing: Sequence[str], shares: Mapping[str, Decimal]) -> ReallocationPlan:
    """Which rows of an allocation group are rewritten, added or set to zero when the shares change."""
    amounts: dict[str, Decimal] = {c: shares.get(c, ZERO) for c in existing}
    insert = [c for c in shares if c not in amounts]
    amounts.update({c: shares[c] for c in insert})
    zeroed = [c for c in existing if c not in shares]
    return ReallocationPlan(amounts, list(existing), insert, zeroed)


def live_total(rows: Iterable[tuple[Decimal, bool]]) -> Decimal:
    """Sum of ``(amount, cancelled)`` rows without the cancelled ones (a cancelled row is in no aggregate)."""
    return sum((a for a, cancelled in rows if not cancelled), ZERO)
