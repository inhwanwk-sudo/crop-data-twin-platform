"""Sensitive-field removal at serialization time (WO-004; FR-AUTH-04 mechanism, FR-AUTH-18)."""
from __future__ import annotations

from app.core.sensitive import (
    FIELD_WORKER_HIDDEN_FIELDS,
    PAYMENT_AMOUNT_FIELDS,
    PROFIT_FIELDS,
    SALES_UNIT_PRICE_FIELDS,
    filter_sensitive,
    must_hide_sensitive,
    strip_fields,
)


# @trace FR-AUTH-04
def test_field_sets_are_the_three_named_categories_only():
    assert FIELD_WORKER_HIDDEN_FIELDS == SALES_UNIT_PRICE_FIELDS | PAYMENT_AMOUNT_FIELDS | PROFIT_FIELDS
    assert "unit_price_amount" in SALES_UNIT_PRICE_FIELDS
    assert "paid_amount" in PAYMENT_AMOUNT_FIELDS
    assert {"net_profit_amount", "profit_rate_pct"} <= PROFIT_FIELDS


# @trace FR-AUTH-04
def test_hide_only_when_every_effective_role_is_field_worker():
    assert must_hide_sensitive({"FIELD_WORKER"}) is True
    assert must_hide_sensitive({"FIELD_WORKER", "FARM_OWNER"}) is False
    assert must_hide_sensitive({"FARM_OWNER"}) is False
    assert must_hide_sensitive(set()) is True  # no known role: fail closed


# @trace FR-AUTH-04
def test_strip_is_recursive_removes_keys_not_values_and_does_not_mutate():
    data = {"id": 1, "unit_price_amount": 10, "rows": [{"paid_amount": 5, "qty": 2}, {"x": {"net_profit_amount": 1, "ok": 1}}]}
    out = strip_fields(data, FIELD_WORKER_HIDDEN_FIELDS)
    assert out == {"id": 1, "rows": [{"qty": 2}, {"x": {"ok": 1}}]}
    assert "unit_price_amount" in data  # original untouched


# @trace FR-AUTH-04
def test_filter_sensitive_uses_roles():
    data = {"qty": 1, "paid_amount": 3}
    assert filter_sensitive({"FIELD_WORKER"}, data) == {"qty": 1}
    assert filter_sensitive({"FARM_OWNER"}, data) == data
