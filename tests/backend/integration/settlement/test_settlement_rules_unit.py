"""Pure rules of the settlement (WO-306; FR-SETTLE-01, FR-SETTLE-04, FR-SETTLE-05; ADR-0014, ADR-0054, BMD-0017).

@trace FR-SETTLE-01, FR-SETTLE-04, FR-SETTLE-05
"""

from __future__ import annotations

from decimal import Decimal

import pytest


def test_settlement_amount_is_sales_minus_the_three_deductions():
    from app.modules.settlement import rules

    assert rules.settlement_amount(Decimal(2500000), Decimal(400000), Decimal(100000), Decimal(0)) == Decimal(
        2000000)
    assert rules.settlement_amount(Decimal(1000), Decimal(0), Decimal(0), Decimal(0)) == Decimal(1000)
    assert rules.settlement_amount(Decimal(1000), Decimal(600), Decimal(300), Decimal(100)) == Decimal(0)
    assert rules.deductions_exceed(Decimal(1000), Decimal(600), Decimal(300), Decimal(101)) is True
    assert rules.deductions_exceed(Decimal(1000), Decimal(600), Decimal(300), Decimal(100)) is False


def test_state_rules():
    from app.modules.settlement import rules

    assert rules.cancel_permission("PENDING") == "SETTLEMENT_CONFIRM"
    assert rules.cancel_permission("CONFIRMED") == "SETTLEMENT_CANCEL"
    assert rules.cancel_permission("CANCELLED") is None
    assert rules.can_settle_sale("CONFIRMED") is True
    for st in ("PENDING", "CANCELLED"):
        assert rules.can_settle_sale(st) is False
    assert rules.is_live("PENDING") and rules.is_live("CONFIRMED") and not rules.is_live("CANCELLED")


@pytest.mark.parametrize("value,ok", [("0", True), ("0.01", True), ("12.50", True), ("0.005", False), ("1.234", False)])
def test_two_decimal_places_at_most(value, ok):
    from app.modules.settlement import rules

    assert rules.has_money_scale(Decimal(value)) is ok
