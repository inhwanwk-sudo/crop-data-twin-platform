"""Pure rules of the payment module (WO-307): receivable = settlement amount - live payments (FR-SETTLE-03), overpayment
and the duplicate-payment guard (FR-SETTLE-02, FR-SETTLE-06). No database.

@trace FR-SETTLE-02, FR-SETTLE-03, FR-SETTLE-06
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from confirm_tcmark import tc

D = Decimal


def _rules():
    from app.modules.payment import rules

    return rules


@tc("TC-FR-SETTLE-03-06-UT", "TC-FR-SETTLE-03-03-UT")
def test_receivable_is_the_settlement_amount_minus_the_live_payments(tc):
    r = _rules()
    pays = [(D("1000000"), False), (D("1500000"), False), (D("500000"), True)]  # the cancelled one is out
    assert r.paid_total(pays) == D("2500000")
    assert r.receivable(D("3500000"), pays) == D("1000000")


@pytest.mark.parametrize("settlement,pays,expected", [
    (D("0"), [], D("0")),
    (D("100"), [], D("100")),
    (D("100"), [(D("100"), False)], D("0")),
    (D("100"), [(D("100.005"), False)], D("-0.01")),  # half up at the second decimal
    (D("100.10"), [(D("0.05"), False), (D("0.05"), False)], D("100.00")),
    (D("999999999999.99"), [(D("0.01"), False)], D("999999999999.98")),
    (D("100"), [(D("40"), True), (D("60"), True)], D("100")),  # every payment cancelled
    (D("100"), [(D("130"), False)], D("-30")),  # overpaid: signed, over_amount carries the excess
])
@tc("TC-FR-SETTLE-03-03-UT")
def test_receivable_boundaries_zero_cancelled_and_rounding(tc, settlement, pays, expected):
    assert _rules().receivable(settlement, pays) == expected


@tc("TC-FR-SETTLE-03-03-UT", "TC-FR-SETTLE-06-18-IT")
def test_over_amount_is_the_excess_over_the_settlement_amount_only(tc):
    r = _rules()
    assert r.over_amount(D("3500000"), D("3600000")) == D("100000")
    assert r.over_amount(D("3500000"), D("3500000")) == D("0")
    assert r.over_amount(D("3500000"), D("1")) == D("0")


@tc("TC-FR-SETTLE-02-02-IT", "TC-FR-SETTLE-06-02-IT")
def test_money_scale_accepts_at_most_two_decimals(tc):
    r = _rules()
    assert r.has_money_scale(D("1")) and r.has_money_scale(D("1.25")) and r.has_money_scale(D("1E+3"))
    assert not r.has_money_scale(D("1.255"))


@tc("TC-FR-SETTLE-02-03-IT", "TC-FR-SETTLE-06-12-IT")
def test_duplicate_guard_window_is_ten_minutes_for_the_same_four_values(tc):
    r = _rules()
    now = datetime(2027, 11, 20, 12, 0, tzinfo=UTC)
    a = {"paid_amount": D("100000"), "paid_at": "2027-11-20", "payment_method": "계좌이체"}
    assert r.is_duplicate(a, dict(a), now - timedelta(minutes=9, seconds=59), now)
    assert not r.is_duplicate(a, dict(a), now - timedelta(minutes=10, seconds=1), now)
    assert not r.is_duplicate(a, {**a, "paid_amount": D("100001")}, now, now)
    assert not r.is_duplicate(a, {**a, "paid_at": "2027-11-21"}, now, now)
    assert not r.is_duplicate(a, {**a, "payment_method": "현금"}, now, now)
    assert r.is_duplicate(a, {**a, "paid_amount": D("100000.00")}, now, now)
