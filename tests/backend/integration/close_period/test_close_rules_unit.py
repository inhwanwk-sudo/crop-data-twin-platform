"""Pure rules of the close-period module (WO-310): year-month parsing, previous month, the AF-20 order rule.

@trace FR-AUTH-20
"""
import pytest
from app.modules.close_period import rules


@pytest.mark.parametrize("value", ["2027-03", "2000-01", "2100-12", "2027-12"])
def test_valid_year_months_are_returned_unchanged(value):
    assert rules.parse_year_month(value) == value


@pytest.mark.parametrize(
    "value", ["2027-13", "2027-00", "2027-3", "27-03", "1999-12", "2101-01", "2027-03-01", "", " 2027-03", "abc", None,
              202703, True]
)
def test_invalid_year_months_raise_value_error(value):
    with pytest.raises(ValueError):
        rules.parse_year_month(value)


@pytest.mark.parametrize("ym,expected", [("2027-03", "2027-02"), ("2027-01", "2026-12"), ("2000-01", "1999-12")])
def test_previous_month_crosses_the_year(ym, expected):
    assert rules.previous_month(ym) == expected


@pytest.mark.parametrize(
    "earlier,previous_closed,blocked",
    [(False, False, False), (False, True, False), (True, True, False), (True, False, True)],
)
def test_order_rule_blocks_only_a_gap_after_an_earlier_closing(earlier, previous_closed, blocked):
    assert rules.gap_blocks_close(earlier_close_exists=earlier, previous_month_closed=previous_closed) is blocked
