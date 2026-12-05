"""Pure rules of the dashboard roll-up (no database): boundaries, zero, cancelled leftovers, grouping, role views
(FR-PROFIT-03, FR-PROFIT-05; ADR-0015, ADR-0041, ADR-0176; WO-309).

@trace FR-PROFIT-03, FR-PROFIT-05
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from app.core.errors import AppError
from app.core.sensitive import strip_fields
from confirm_tcmark import tc

D = Decimal


def F(cid="C1", field="f1", crop="c1", **kw):
    from app.modules.dashboard import rules

    base = {
        "crop_cycle_id": cid, "field_id": field, "field_name": f"name-{field}", "crop_id": crop,
        "crop_name": f"crop-{crop}", "cost": D(0), "sales": D(0), "other_income": D(0), "asset_investment": D(0),
        "net_profit": D(0), "settled": D(0), "received": D(0), "confirmation": "PROVISIONAL", "plan_total": 0,
        "plan_completed": 0, "plan_delayed": 0, "work_log_count": 0,
    }
    base.update(kw)
    return rules.CycleFacts(**base)


@tc("TC-FR-PROFIT-03-03-UT")
def test_rollup_sums_the_cycles_and_derives_the_rate_from_the_sums(tc):
    from app.modules.dashboard import rules

    a = F("A", cost=D(1000), sales=D(3000), net_profit=D(2000))
    b = F("B", cost=D(500), sales=D(1000), net_profit=D(500))
    r = rules.rollup([a, b])
    assert (r["total_cost_amount"], r["total_sales_amount"], r["net_profit_amount"]) == (1500, 4000, 2500)
    assert r["profit_rate_pct"] == D("62.5")  # 2500 / 4000, not the mean of 66.7 and 50.0
    assert r["cycle_count"] == 2


@tc("TC-FR-PROFIT-03-03-UT")
def test_zero_and_empty_have_no_rate_and_no_error(tc):
    from app.modules.dashboard import rules

    r = rules.rollup([])
    assert r["cycle_count"] == 0 and r["total_sales_amount"] == 0 and r["net_profit_amount"] == 0
    assert r["profit_rate_pct"] is None and r["confirmation_status"] == "PROVISIONAL"
    assert rules.rollup([F(cost=D(100), net_profit=D(-100))])["profit_rate_pct"] is None  # no sales, no rate


@pytest.mark.parametrize("net,sales,expected", [
    ("1", "3", "33.3"), ("1", "8", "12.5"), ("1", "16", "6.3"), ("-1", "16", "-6.3"), ("0", "100", "0.0"),
    ("5", "1000", "0.5"), ("1", "1000000", "0.0"),
])
@tc("TC-FR-PROFIT-03-03-UT")
def test_profit_rate_is_one_decimal_half_up(tc, net, sales, expected):
    from app.modules.dashboard import rules

    r = rules.rollup([F(sales=D(sales), net_profit=D(net))])
    assert r["profit_rate_pct"] == D(expected)


@tc("TC-FR-PROFIT-03-03-UT")
def test_a_cancelled_cycle_is_not_counted_and_the_other_statuses_are(tc):
    from app.modules.dashboard import rules

    assert rules.counted("CANCELLED") is False
    for status in ("PLANNED", "IN_PROGRESS", "HARVESTED", "SETTLED", "CLOSED", "FAILED"):
        assert rules.counted(status) is True


@pytest.mark.parametrize("statuses,expected", [
    ([], "PROVISIONAL"), (["PROVISIONAL"], "PROVISIONAL"), (["CONFIRMED", "CONFIRMED"], "CONFIRMED"),
    (["CONFIRMED", "PROVISIONAL"], "PARTIALLY_CONFIRMED"), (["PARTIALLY_CONFIRMED"], "PARTIALLY_CONFIRMED"),
    (["PROVISIONAL", "PARTIALLY_CONFIRMED"], "PARTIALLY_CONFIRMED"),
])
@tc("TC-FR-PROFIT-03-03-UT")
def test_a_partly_settled_group_is_never_shown_as_confirmed(tc, statuses, expected):
    from app.modules.dashboard import rules

    r = rules.rollup([F(f"C{i}", confirmation=s) for i, s in enumerate(statuses)])
    assert r["confirmation_status"] == expected
    assert r["confirmation_label"] == {"PROVISIONAL": "예상손익", "PARTIALLY_CONFIRMED": "예상손익(부분확정)",
                                       "CONFIRMED": "확정"}[expected]


@tc("TC-FR-PROFIT-03-03-UT")
def test_outstanding_is_settled_minus_received_and_plan_counters_add_up(tc):
    from app.modules.dashboard import rules

    r = rules.rollup([F("A", settled=D(1000), received=D(400), plan_total=3, plan_completed=1, plan_delayed=1,
                        work_log_count=2),
                      F("B", settled=D(500), received=D(500), plan_total=1, plan_completed=1, work_log_count=1)])
    assert (r["settled_amount"], r["received_amount"], r["outstanding_amount"]) == (1500, 900, 600)
    assert (r["plan_total_count"], r["plan_completed_count"], r["plan_delayed_count"], r["work_log_count"]) == (
        4, 2, 1, 3)


@tc("TC-FR-PROFIT-03-03-UT")
def test_groups_by_field_by_crop_and_for_the_whole_account(tc):
    from app.modules.dashboard import rules

    facts = [F("A", "f1", "c1", cost=D(10)), F("B", "f1", "c2", cost=D(20)), F("C", "f2", "c1", cost=D(40))]
    by_field = {g["group_key"]: g for g in rules.group_facts(facts, "field", "farm")}
    assert set(by_field) == {"f1", "f2"} and by_field["f1"]["total_cost_amount"] == 30
    assert by_field["f1"]["cycle_ids"] == ["A", "B"] and by_field["f1"]["group_type"] == "field"
    by_crop = {g["group_key"]: g for g in rules.group_facts(facts, "crop", "farm")}
    assert by_crop["c1"]["total_cost_amount"] == 50 and by_crop["c2"]["total_cost_amount"] == 20
    whole = rules.group_facts(facts, "farm_business", "farm")
    assert len(whole) == 1 and whole[0]["group_key"] == "farm" and whole[0]["total_cost_amount"] == 70
    assert rules.group_facts([], "field", "farm") == []
    assert len(rules.group_facts([], "farm_business", "farm")) == 1  # the account always has its (empty) total


@tc("TC-FR-PROFIT-03-03-UT")
def test_query_parsing_is_strict(tc):
    from app.modules.dashboard import rules

    assert rules.parse_scope(None) == "farm_business" and rules.parse_scope("crop") == "crop"
    assert rules.parse_basis(None) == "MANAGEMENT" and rules.parse_basis("CASH") == "CASH"
    assert rules.parse_period("2027", date(2026, 1, 1)) == 2027 and rules.parse_period(None, date(2026, 5, 1)) == 2026
    for bad in ("", "FIELD", "farm", "field,crop"):
        with pytest.raises(AppError) as e:
            rules.parse_scope(bad)
        assert e.value.error_code == "INVALID_QUERY"
    for bad in ("", "cash", "X"):
        with pytest.raises(AppError):
            rules.parse_basis(bad)
    for bad in ("", "27", "20270", "abcd", "1899", "3000", "2027-05", "-2027"):
        with pytest.raises(AppError):
            rules.parse_period(bad, date(2026, 1, 1))


@tc("TC-FR-PROFIT-03-03-UT")
def test_delayed_plans_are_marked_ones_and_open_ones_past_their_date(tc):
    from app.modules.dashboard import rules

    plans = [
        {"status": "DELAYED", "planned_date": "2027-01-01"}, {"status": "PLANNED", "planned_date": "2027-01-01"},
        {"status": "PLANNED", "planned_date": "2027-06-01"}, {"status": "COMPLETED", "planned_date": "2026-01-01"},
        {"status": "IN_PROGRESS", "planned_date": "2026-01-01"},
    ]
    assert rules.delayed_plan_count(plans, date(2027, 3, 1)) == 2
    assert rules.delayed_plan_count([], date(2027, 3, 1)) == 0


@tc("TC-FR-PROFIT-05-05-IT")
def test_role_views_follow_the_permission_seed_and_never_widen(tc):
    from app.modules.dashboard import rules

    assert rules.views_for({"FARM_OWNER"}) == {"FINANCE", "COST", "OPERATIONS", "APPROVALS"}
    assert rules.views_for({"FARM_MANAGER"}) == {"COST", "OPERATIONS"}
    assert rules.views_for({"SALES_MANAGER"}) == {"FINANCE", "COST"}
    assert rules.views_for({"ACCOUNT_MANAGER"}) == {"FINANCE", "COST"}
    assert rules.views_for({"FIELD_WORKER"}) == frozenset()  # no profit permission: no view at all
    assert rules.views_for(set()) == frozenset() and rules.views_for({"CONSULTANT", "SYS_ADMIN"}) == frozenset()
    assert rules.views_for({"FARM_MANAGER", "ACCOUNT_MANAGER"}) == {"FINANCE", "COST", "OPERATIONS"}
    assert [rules.role_view(r) for r in ({"FARM_OWNER"}, {"FARM_MANAGER"}, {"SALES_MANAGER"}, {"ACCOUNT_MANAGER"})] == [
        "OWNER", "MANAGER", "SALES", "ACCOUNTING"]


@tc("TC-FR-PROFIT-05-05-IT")
def test_projection_keeps_only_the_keys_of_the_views(tc):
    from app.modules.dashboard import rules

    row = rules.group_facts([F(cost=D(1), sales=D(2), net_profit=D(1))], "farm_business", "farm")[0]
    manager = rules.project(row, frozenset({"COST", "OPERATIONS"}))
    assert {"group_key", "group_type", "name", "cycle_count", "total_cost_amount", "plan_total_count",
            "work_log_count"} <= set(manager)
    for key in ("total_sales_amount", "net_profit_amount", "profit_rate_pct", "settled_amount", "received_amount",
                "outstanding_amount", "confirmation_status", "other_income_amount", "cycle_ids"):
        assert key not in manager, key
    finance = rules.project(row, frozenset({"FINANCE", "COST"}))
    assert "net_profit_amount" in finance and "plan_total_count" not in finance
    assert set(rules.project(row, frozenset())) == {"group_key", "group_type", "name", "cycle_count"}


@tc("TC-FR-PROFIT-05-05-IT")
def test_worker_view_builder_has_no_money_key_at_any_depth(tc):
    from app.modules.dashboard import rules

    view = rules.worker_view(
        cycles=[{"crop_cycle_id": "C1", "field_id": "f1", "field_name": "A", "crop_name": "벼", "status": "IN_PROGRESS"}],
        plans=[{"work_plan_id": "p", "crop_cycle_id": "C1", "planned_date": "2027-03-01", "status": "PLANNED",
                "expected_cost_amount": 5000, "work_name": "모내기", "target_quantity": 3}],
        my_log_count=4, today=date(2027, 3, 1),
    )
    assert view["role_view"] == "WORKER" and view["my_work_log_count"] == 4
    assert view["today_plans"][0]["work_name"] == "모내기" and view["today_plan_count"] == 1
    flat = repr(view)
    for key in ("expected_cost_amount", "net_profit_amount", "unit_price_amount", "paid_amount", "profit_rate_pct",
                "total_sales_amount", "total_cost_amount", "_amount"):
        assert key not in flat, key
    assert strip_fields(view, rules.MONEY_KEYS) == view  # nothing left for the filter to remove
