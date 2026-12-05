"""Pure rules of the channel comparison (FR-SALE-05; unit, no database).

@trace FR-SALE-05
"""

from __future__ import annotations

from decimal import Decimal

from confirm_tcmark import tc

D = Decimal


def _row(channel, qty, amount, deduction=0):
    from app.modules.sales_confirm.rules import ChannelRow

    return ChannelRow(channel=channel, sold_qty=D(qty), sales_amount=D(amount), deduction_amount=D(deduction))


@tc("TC-FR-SALE-05-05-UT")
def test_net_profit_per_channel_subtracts_the_settlement_deductions(tc):
    from app.modules.sales_confirm.rules import summarize_channels

    out = summarize_channels([_row("DIRECT", 1000, 3_000_000, 0), _row("WHOLESALE_MARKET", 1000, 4_000_000, 500_000)])
    by = {r.channel: r for r in out}
    assert by["DIRECT"].net_amount == D(3_000_000)
    assert by["WHOLESALE_MARKET"].net_amount == D(3_500_000)
    assert by["WHOLESALE_MARKET"].deduction_amount == D(500_000)


@tc("TC-FR-SALE-05-05-UT")
def test_channels_are_sorted_by_net_amount_highest_first_ties_by_code(tc):
    from app.modules.sales_confirm.rules import summarize_channels

    out = summarize_channels([_row("DIRECT", 1, 3_000_000), _row("WHOLESALE_MARKET", 1, 4_000_000, 500_000),
                              _row("ONLINE", 1, 3_500_000)])
    assert [r.channel for r in out] == ["ONLINE", "WHOLESALE_MARKET", "DIRECT"]


@tc("TC-FR-SALE-05-05-UT")
def test_same_channel_rows_are_summed_and_the_average_price_is_amount_over_quantity(tc):
    from app.modules.sales_confirm.rules import summarize_channels

    out = summarize_channels([_row("DIRECT", 100, 250_000), _row("DIRECT", 300, 600_000, 10_000)])
    assert len(out) == 1
    r = out[0]
    assert r.sold_qty == D(400) and r.sales_amount == D(850_000) and r.net_amount == D(840_000)
    assert r.avg_unit_price == D("2125.00")  # 850,000 / 400 (weighted, half up to 2 decimals)
    assert r.sales_count == 2


@tc("TC-FR-SALE-05-05-UT")
def test_zero_quantity_has_no_average_and_no_rows_gives_an_empty_list(tc):
    from app.modules.sales_confirm.rules import summarize_channels

    assert summarize_channels([]) == []
    out = summarize_channels([_row("DIRECT", 0, 0)])
    assert out[0].avg_unit_price == D(0)
