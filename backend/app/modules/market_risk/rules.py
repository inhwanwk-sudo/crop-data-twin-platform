"""Pure rules of the market-risk module (DOM-22; FR-RISK-01, FR-RISK-02, FR-RISK-04; ADR-0016, 0052, 0056, 0107, 0180).

No database access. The one place for the closed value sets, the alert recipients, the unit-cost arithmetic and the
reference gap, so a later correction of a rule is one edit here.

@trace FR-RISK-01, FR-RISK-02, FR-RISK-04
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

ZERO = Decimal(0)
HUNDRED = Decimal(100)
CENT = Decimal("0.01")

# Closed value sets = the CHECK constraints of ``market_risk_log`` (DDL 001).
RISK_LEVELS: tuple[str, ...] = ("LOW", "MEDIUM", "HIGH")
RISK_TYPES: tuple[str, ...] = ("PRICE_DROP", "PRICE_SURGE", "STORAGE_LOSS", "MARKET_SHORTAGE")
# Sell now / keep in storage / split sale / contract review (FR-RISK-02). The case RISK-02-11 spells the split sale
# ``SPLIT_SALE``; the stored value is ``PARTIAL_SALE`` (DDL), which is what is accepted (RESULT-WO-411 section 5).
DECISION_ACTIONS: tuple[str, ...] = ("SELL_NOW", "HOLD_STORAGE", "PARTIAL_SALE", "REVIEW_CONTRACT")

# FR-RISK-04 / ADR-0052: the level at which an alert is raised ("일정 기준 이상" = HIGH, spec section 8).
ALERT_LEVEL = "HIGH"
ALERT_DOMAIN = "DOM-22"
ALERT_TYPE = "MARKET_RISK_ALERT"
ALERT_ENTITY_TYPE = "market_risk_log"
# Who is alerted: API spec Extended v1.10 HG-19 and the 총괄 supplement of WO-411 (ADR-0180 section 3) name the sales
# manager, the farm manager and the farm owner. The case RISK-04-10 (as of the start of WO-411) lists the first two
# only;
# when qa corrects the case nothing but this constant may change.
ALERT_ROLES: tuple[str, ...] = ("SALES_MANAGER", "FARM_MANAGER", "FARM_OWNER")
# no amount in the body (ADR-0086 #5, FR-AUTH-04)
ALERT_MESSAGE = "시장위험 등급이 높음(HIGH)으로 기록되었습니다. 상세 내용을 확인하세요."

# FR-AUTH-04 / ADR-0176 section 2: amount fields. Removed from a FIELD_WORKER response; sent by one: 403.
MONEY_FIELDS: frozenset[str] = frozenset(
    {"market_price", "internal_cost_per_kg", "target_price", "reference_gap", "total_cost_amount"}
)
MONEY_INPUT_FIELDS: frozenset[str] = frozenset({"market_price", "internal_cost_per_kg", "target_price"})

MAX_AMOUNT = Decimal("1000000000000")  # sanity ceiling of a price per kg (10^12)
MAX_PAGE = 500
DEFAULT_PAGE = 100


def q2(value: Decimal) -> Decimal:
    """Two decimals, half up (assumption A-4 of RESULT-WO-411: the spec names no rounding for these figures)."""
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def becomes_high(old_level: str | None, new_level: str | None) -> bool:
    """True when a record turns HIGH (new record or a change): the moment an alert is raised. HIGH to HIGH is not."""
    return new_level == ALERT_LEVEL and old_level != ALERT_LEVEL


# ---- internal cost (FR-RISK-01, ADR-0107) ----------------------------------------------------------------------------

def unit_cost(total_cost: Decimal, marketable_qty: Decimal) -> Decimal | None:
    """Internal cost per kg of one cycle = total cost / marketable quantity; unknown (``None``) without a quantity."""
    if marketable_qty <= ZERO:
        return None
    return q2(total_cost / marketable_qty)


@dataclass(frozen=True)
class CycleCost:
    crop_cycle_id: str
    total_cost: Decimal
    marketable_qty: Decimal
    cancelled: bool = False


@dataclass(frozen=True)
class WeightedCost:
    unit_cost: Decimal | None
    total_cost: Decimal
    total_qty: Decimal
    included_cycle_count: int
    excluded_cycle_count: int


def weighted_unit_cost(cycles: Iterable[CycleCost]) -> WeightedCost:
    """Crop-level internal cost = sum of the cycle costs / sum of the cycle quantities (production-weighted, ADR-0107).

    A cancelled cycle is not part of the crop (neither included nor counted as excluded); a cycle without marketable
    quantity is left out of the average and counted in ``excluded_cycle_count``."""
    total_cost, total_qty, included, excluded = ZERO, ZERO, 0, 0
    for c in cycles:
        if c.cancelled:
            continue
        if c.marketable_qty <= ZERO:
            excluded += 1
            continue
        total_cost += c.total_cost
        total_qty += c.marketable_qty
        included += 1
    return WeightedCost(unit_cost(total_cost, total_qty), total_cost, total_qty, included, excluded)


# ---- reference gap (response of POST / GET, FR-RISK-01/02) ----------------------------------------------------------

def _gap(market_price: Decimal | None, reference: Decimal | None) -> Decimal | None:
    if market_price is None or reference is None or market_price <= ZERO:
        return None
    return q2((reference - market_price) / market_price * HUNDRED)


def reference_gap(
    market_price: Decimal | None, internal_cost_per_kg: Decimal | None, target_price: Decimal | None
) -> dict[str, Decimal | bool | None]:
    """Cost and target price against the market price, as a percentage of the market price (a reference value only).

    ``cost_gap_pct = (cost - market) / market x 100``: positive means the cost is above the market price (a loss
    signal); ``target_gap_pct`` the same for the target price (positive: the target is not reached by the market).
    Unknown (``None``) when an input is missing or the market price is not positive. Assumption A-3 of RESULT-WO-411."""
    known = market_price is not None and market_price > ZERO
    return {
        "cost_gap_pct": _gap(market_price, internal_cost_per_kg),
        "target_gap_pct": _gap(market_price, target_price),
        "market_below_cost": (market_price < internal_cost_per_kg) if known and internal_cost_per_kg is not None
        and market_price is not None else None,
        "market_below_target": (market_price < target_price) if known and target_price is not None
        and market_price is not None else None,
    }
