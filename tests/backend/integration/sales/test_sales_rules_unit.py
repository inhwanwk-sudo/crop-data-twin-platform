"""Pure rules of the sales module (no database): amount, remaining sellable quantity without cancelled sales, channel
code check, edit/cancel state rule, net sales (FR-SALE-01, FR-SALE-06, FR-SALE-07; ADR-0014, ADR-0054, ADR-0100).

@trace FR-SALE-01, FR-SALE-06, FR-SALE-07
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest
from app.modules.sales import rules
from sale_tcmark import tc


def _sale(qty, price=0, status="PENDING"):
    return rules.SaleFact(sold_qty=D(str(qty)), sales_amount=D(str(price)), status=status)


# @trace FR-SALE-06
@tc("TC-FR-SALE-06-05-UT")
@pytest.mark.parametrize(
    ("qty", "price", "expected"),
    [("1000", "2500", "2500000"), ("0.001", "1000", "1.00"), ("0.005", "1", "0.01"), ("0.004", "1", "0.00"),
     ("123456789.123", "0", "0"), ("1", "0", "0"), ("2.5", "1000.005", "2500.01")],
)
def test_sales_amount_is_qty_times_price_rounded_half_up_to_two_places(tc, qty, price, expected):
    assert rules.sales_amount(D(qty), D(price)) == D(expected)


# @trace FR-SALE-06
@tc("TC-FR-SALE-06-05-UT")
def test_remaining_is_marketable_minus_live_sales_cancelled_excluded(tc):
    sales = [_sale(1000), _sale(500, status="CONFIRMED"), _sale(900, status="CANCELLED")]
    assert rules.live_sold_total(sales) == D(1500)
    assert rules.remaining_qty(D(3800), rules.live_sold_total(sales)) == D(2300)
    assert rules.remaining_qty(D(3800), D(0)) == D(3800)
    assert rules.remaining_qty(D(0), D(0)) == D(0)
    assert rules.live_sold_total([]) == D(0)
    assert rules.live_sold_total([_sale(10, status="CANCELLED")]) == D(0)


# @trace FR-SALE-06
@tc("TC-FR-SALE-06-05-UT")
@pytest.mark.parametrize(
    ("qty", "remaining", "over"),
    [("2800", "2800", False), ("2800.001", "2800", True), ("0.001", "0", True), ("3000", "2800", True),
     ("1", "2800", False)],
)
def test_exceeds_remaining_boundary_is_inclusive(tc, qty, remaining, over):
    assert rules.exceeds_remaining(D(qty), D(remaining)) is over


# @trace FR-SALE-06
@tc("TC-FR-SALE-06-05-UT")
def test_negative_remaining_reads_as_nothing_left(tc):
    assert rules.remaining_qty(D(100), D(150)) == D(-50)  # kept honest for the caller to show; nothing can be sold
    assert rules.exceeds_remaining(D("0.001"), D(-50)) is True


# @trace FR-SALE-01
@tc("TC-FR-SALE-06-05-UT")
@pytest.mark.parametrize("code", ["DIRECT", "AUCTION_MARKET", "WHOLESALE_MARKET", "ONLINE", "OTHER"])
def test_channel_codes_are_the_five_of_adr_0100(tc, code):
    assert rules.channel_issue(code, None if code != "OTHER" else "산지 직거래장") is None


# @trace FR-SALE-01
@tc("TC-FR-SALE-06-05-UT")
@pytest.mark.parametrize(
    ("code", "name", "expected"),
    [("AUCTION", None, "unknown_channel"), ("", None, "unknown_channel"), ("direct", None, "unknown_channel"),
     ("OTHER", None, "name_required"), ("OTHER", "   ", "name_required"), ("DIRECT", "x", "name_not_allowed")],
)
def test_channel_violations(tc, code, name, expected):
    assert rules.channel_issue(code, name) == expected


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-12-UT")
@pytest.mark.parametrize(("status", "editable"), [("PENDING", True), ("CONFIRMED", False), ("CANCELLED", False)])
def test_only_pending_sales_are_corrected(tc, status, editable):
    assert rules.is_editable(status) is editable


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-12-UT")
@pytest.mark.parametrize(
    ("status", "code"), [("PENDING", "SALES_CREATE"), ("CONFIRMED", "SALES_CANCEL"), ("CANCELLED", None)],
)
def test_cancel_permission_by_status(tc, status, code):
    assert rules.cancel_permission(status) == code


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-12-UT")
def test_net_sales_amount_excludes_cancelled_and_zero_when_empty(tc):
    sales = [_sale(1, 1000), _sale(2, 4000, "CONFIRMED"), _sale(5, 99999, "CANCELLED")]
    assert rules.net_sales(sales) == D(5000)
    assert rules.net_sales([]) == D(0)
    assert rules.net_sales([_sale(1, 10, "CANCELLED")]) == D(0)


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-12-UT")
def test_duplicate_guard_matches_only_the_same_business_content(tc):
    a = {"buyer_name": "무안농협", "sold_qty": D(1000), "unit_price_amount": D(2500), "sold_at": "2027-11-02",
         "sales_channel": "DIRECT", "sales_order_id": None}
    assert rules.same_content(a, dict(a)) is True
    assert rules.same_content(a, {**a, "sold_qty": D("1000.0")}) is True  # numeric equality, not text
    assert rules.same_content(a, {**a, "sold_qty": D(999)}) is False
    assert rules.same_content(a, {**a, "buyer_name": "다른곳"}) is False
    assert rules.same_content(a, {**a, "sales_order_id": "x"}) is False
