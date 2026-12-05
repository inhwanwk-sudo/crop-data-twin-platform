"""GET /dashboard/metrics: permissions, the roll-up of crop-cycle profit to field / crop / account, the role-specific
responses, data scope and NULL-safety (FR-PROFIT-03, FR-PROFIT-05; ADR-0015, ADR-0041, ADR-0055, ADR-0098, ADR-0176;
WO-309).

@trace FR-PROFIT-03, FR-PROFIT-05
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from confirm_tcmark import tc
from dashboard_fixtures import DENIED, SCOPES, VIEWERS, all_keys, money_keys
from factories.memberships import assign_field

ROOT = Path(__file__).resolve().parents[4] / "backend" / "app" / "modules" / "dashboard"
HAPPY = ("TC-FR-PROFIT-03-01-IT", "TC-FR-PROFIT-05-01-IT")
PERM = ("TC-FR-PROFIT-03-02-IT", "TC-FR-PROFIT-05-02-IT")

BASE = {"farm_business_id", "scope", "period", "basis", "role_view", "views", "cycle_count", "totals", "groups"}
GROUP_BASE = {"group_key", "group_type", "name", "cycle_count"}
COST = {"total_cost_amount"}
FINANCE = {"total_cost_amount", "total_sales_amount", "other_income_amount", "asset_investment_amount",
           "net_profit_amount", "profit_rate_pct", "confirmation_status", "confirmation_label", "settled_amount",
           "received_amount", "outstanding_amount"}
OPS = {"plan_total_count", "plan_completed_count", "plan_delayed_count", "work_log_count"}
SNAPSHOT = {  # role -> (top-level keys, group keys)
    "FARM_OWNER": (BASE | {"operations", "approvals", "extended"}, GROUP_BASE | FINANCE | OPS),
    "FARM_MANAGER": (BASE | {"operations"}, GROUP_BASE | COST | OPS),
    "SALES_MANAGER": (BASE | {"extended"}, GROUP_BASE | FINANCE),
    "ACCOUNT_MANAGER": (BASE | {"extended"}, GROUP_BASE | FINANCE),
}


def D(v) -> Decimal:
    return Decimal(str(v))


def by_key(groups):
    return {g["group_key"]: g for g in groups}


# ---- happy path (03-01, 05-01) -------------------------------------------------------------------------------------

@pytest.mark.parametrize("role", VIEWERS)
@pytest.mark.parametrize("scope", SCOPES)
@tc(*HAPPY)
def test_roles_with_profit_view_read_the_dashboard(tc, role, scope, build_scene, get_dash):
    s = build_scene()
    r = get_dash({"scope": scope, "period": str(s.year)}, role=role)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["scope"] == scope and j["period"] == s.year and j["basis"] == "MANAGEMENT"
    assert j["cycle_count"] == 3 and j["groups"], "the cancelled cycle is out, the three live cycles are in"
    assert j["groups"][0]["group_type"] == scope


@tc("TC-FR-PROFIT-03-01-IT")
def test_defaults_are_the_whole_account_and_the_current_year(tc, get_dash):
    r = get_dash()
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["scope"] == "farm_business" and j["period"] == datetime.now(ZoneInfo("Asia/Seoul")).year
    assert len(j["groups"]) == 1 and j["groups"][0]["group_key"] == j["farm_business_id"]


# ---- permissions (03-02, 05-02) ------------------------------------------------------------------------------------

@tc(*PERM)
def test_roles_without_profit_view_and_other_accounts_are_refused(tc, build_scene, get_dash, world, rows):
    s = build_scene()
    q = {"scope": "field", "period": str(s.year)}
    before = rows("SELECT count(*) AS n FROM profit_summary")[0]["n"]
    for role in DENIED:
        r = get_dash(q, role=role)
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, r.text)
        assert not money_keys(r.json()) - {"error_code"}, "a refused call must not carry amounts"
    for hdr in (world["h_b"], world["h_lonely"]):  # another account's owner / a user with no account
        assert get_dash(q, headers=hdr).status_code == 403
    assert get_dash(q, role="FARM_OWNER", farm=str(world["fid_b"])).status_code == 403  # not a member there
    assert get_dash(q, role="FARM_OWNER", farm=str(uuid.uuid4())).status_code == 403  # unknown account, no hint
    assert get_dash(q, headers={}).status_code == 401
    assert rows("SELECT count(*) AS n FROM profit_summary")[0]["n"] == before  # nothing was written by a refusal


@tc(*PERM)
def test_the_account_is_mandatory_and_the_query_is_strict(tc, build_scene, get_dash):
    s = build_scene()
    assert get_dash({"period": str(s.year)}, farm=None).status_code == 400
    assert get_dash({}, farm="not-a-uuid").status_code == 400
    for bad in ({"scope": "region"}, {"scope": ""}, {"basis": "cash"}, {"profit_basis": "X"}, {"period": "27"},
                {"period": "abcd"}, {"period": ""}):
        r = get_dash(bad)
        assert r.status_code == 400 and r.json()["error_code"] == "INVALID_QUERY", (bad, r.text)


@tc("TC-FR-PROFIT-03-02-IT")
def test_the_dashboard_is_read_only(tc, client, world):
    for method in ("POST", "PUT", "PATCH", "DELETE"):
        r = client.request(method, "/api/v1/dashboard/metrics", headers=world["h"]["FARM_OWNER"])
        assert r.status_code in (404, 405), (method, r.status_code)


# ---- roll-up (03-06) -----------------------------------------------------------------------------------------------

@tc("TC-FR-PROFIT-03-06-IT")
def test_the_account_total_is_the_sum_of_its_live_cycles(tc, build_scene, get_dash, get_profit):
    s = build_scene()
    j = get_dash({"scope": "farm_business", "period": str(s.year)}).json()
    t = j["totals"]
    assert D(t["total_cost_amount"]) == 1700000  # 1,000,000 + 500,000 + 200,000; cancelled cost and cycle are out
    assert D(t["total_sales_amount"]) == 4500000 and D(t["net_profit_amount"]) == 2800000
    assert D(t["profit_rate_pct"]) == D("62.2") and t["cycle_count"] == 3
    # the oracle is the profit endpoint of each cycle: the dashboard adds exactly those figures
    per = [get_profit(cid).json() for cid in s.ids]
    for key in ("total_cost_amount", "total_sales_amount", "net_profit_amount", "other_income_amount",
                "settled_amount", "received_amount", "outstanding_amount"):
        assert D(t[key]) == sum(D(p[key]) for p in per), key
    assert len(j["groups"]) == 1 and D(j["groups"][0]["net_profit_amount"]) == D(t["net_profit_amount"])


@tc("TC-FR-PROFIT-03-06-IT")
def test_fields_are_the_sum_of_their_cycles(tc, build_scene, get_dash):
    s = build_scene()
    j = get_dash({"scope": "field", "period": str(s.year)}).json()
    g = by_key(j["groups"])
    assert set(g) == {str(s.field1["field_id"]), str(s.field2["field_id"])}
    f1, f2 = g[str(s.field1["field_id"])], g[str(s.field2["field_id"])]
    assert f1["name"] == s.field1["name"] and f1["cycle_count"] == 2
    assert (D(f1["total_cost_amount"]), D(f1["total_sales_amount"]), D(f1["net_profit_amount"])) == (
        1500000, 4500000, 3000000)
    assert f2["cycle_count"] == 1 and D(f2["total_cost_amount"]) == 200000 and D(f2["total_sales_amount"]) == 0
    assert D(f2["net_profit_amount"]) == -200000 and f2["profit_rate_pct"] is None  # no sales: no rate, no error
    assert sum(D(x["net_profit_amount"]) for x in j["groups"]) == D(j["totals"]["net_profit_amount"])


@tc("TC-FR-PROFIT-03-06-IT")
def test_crops_are_the_sum_of_their_cycles(tc, build_scene, get_dash):
    s = build_scene()
    j = get_dash({"scope": "crop", "period": str(s.year)}).json()
    g = by_key(j["groups"])
    x, y = g[str(s.crop_x["crop_id"])], g[str(s.crop_y["crop_id"])]
    assert x["name"] == s.crop_x["name"] and x["cycle_count"] == 2  # cycle a and cycle c
    assert (D(x["total_cost_amount"]), D(x["total_sales_amount"])) == (1200000, 2500000)
    assert (D(y["total_cost_amount"]), D(y["total_sales_amount"])) == (500000, 2000000)
    assert sum(D(v["total_cost_amount"]) for v in j["groups"]) == D(j["totals"]["total_cost_amount"])


@tc("TC-FR-PROFIT-03-06-IT")
def test_settlement_and_receivables_follow_the_payments(tc, build_scene, get_dash):
    s = build_scene()
    t = get_dash({"period": str(s.year)}).json()["totals"]
    assert D(t["settled_amount"]) == 2000000 and D(t["received_amount"]) == 600000
    assert D(t["outstanding_amount"]) == 1400000


@tc("TC-FR-PROFIT-03-06-IT")
def test_a_partly_settled_roll_up_is_labelled_as_expected_profit(tc, build_scene, get_dash):
    s = build_scene()
    g = by_key(get_dash({"scope": "field", "period": str(s.year)}).json()["groups"])
    assert g[str(s.field1["field_id"])]["confirmation_status"] == "PARTIALLY_CONFIRMED"
    assert g[str(s.field1["field_id"])]["confirmation_label"] == "예상손익(부분확정)"
    assert g[str(s.field2["field_id"])]["confirmation_status"] == "PROVISIONAL"
    t = get_dash({"period": str(s.year)}).json()["totals"]
    assert t["confirmation_status"] == "PARTIALLY_CONFIRMED"  # never silently "confirmed"


@tc("TC-FR-PROFIT-03-06-IT")
def test_both_cost_bases_are_available_and_labor_is_not_counted_twice(tc, build_scene, get_dash, mk_labor, mk_cost):
    s = build_scene()
    mk_labor(s.c, cash=100000, management=300000, labor_type="HIRED")
    mk_cost(s.c, 50000, basis="CASH")
    cash = get_dash({"period": str(s.year), "basis": "CASH"}).json()
    mgmt = get_dash({"period": str(s.year), "profit_basis": "MANAGEMENT"}).json()
    assert cash["basis"] == "CASH" and mgmt["basis"] == "MANAGEMENT"
    # management: 1,700,000 + the cash-recognised row 50,000 (ADR-0098: paid costs are in both bases) + labor 300,000 once
    # (a second counting would show up as a different total); cash: the same rows + the labor cash 100,000, not 300,000
    assert D(mgmt["totals"]["total_cost_amount"]) == 2050000
    cash_cost = D(cash["totals"]["total_cost_amount"])
    assert cash_cost == 1700000 + 50000 + 100000 and D(cash["totals"]["net_profit_amount"]) == 4500000 - cash_cost
    clash = get_dash({"period": str(s.year), "basis": "CASH", "profit_basis": "MANAGEMENT"})
    assert clash.status_code == 400 and clash.json()["error_code"] == "INVALID_QUERY"  # two different bases


@tc("TC-FR-PROFIT-03-06-IT")
def test_subsidies_follow_the_profit_rules_and_asset_subsidy_is_shown_apart(tc, build_scene, get_dash, mk_subsidy):
    s = build_scene()
    mk_subsidy(s.c, "OPERATING_OFFSET", 50000)
    mk_subsidy(s.c, "INCOME_OFFSET", 30000)
    mk_subsidy(s.c, "ASSET_INVESTMENT", 70000)
    t = get_dash({"period": str(s.year)}).json()["totals"]
    # net profit = sales + income-offset subsidy - (cost net of operating-offset subsidy); asset subsidy is apart
    assert D(t["total_cost_amount"]) == 1650000 and D(t["other_income_amount"]) == 30000
    assert D(t["net_profit_amount"]) == 4500000 + 30000 - 1650000
    assert D(t["asset_investment_amount"]) == 70000


# ---- scope of data (03-07) -----------------------------------------------------------------------------------------

@tc("TC-FR-PROFIT-03-07-IT")
def test_other_accounts_are_not_added_up(tc, build_scene, get_dash, world):
    s = build_scene()
    mine = get_dash({"period": str(s.year)}).json()
    assert mine["cycle_count"] == 3 and D(mine["totals"]["total_cost_amount"]) == 1700000  # farm B's 123,456 is out
    theirs = get_dash({"period": str(s.year)}, headers=world["h_b"], farm=str(world["fid_b"])).json()
    assert theirs["cycle_count"] == 1 and D(theirs["totals"]["total_cost_amount"]) == 123456
    assert theirs["farm_business_id"] == str(world["fid_b"])
    # no group of mine mentions a field of the other account (crops are shared master data: their sums are checked above)
    j = get_dash({"scope": "field", "period": str(s.year)}).json()
    other = get_dash({"scope": "field", "period": str(s.year)}, headers=world["h_b"], farm=str(world["fid_b"])).json()
    assert not {g["group_key"] for g in j["groups"]} & {g["group_key"] for g in other["groups"]}


@tc("TC-FR-PROFIT-03-07-IT")
def test_only_the_asked_season_year_is_added_up(tc, build_scene, get_dash):
    s = build_scene()
    assert get_dash({"period": str(s.year + 400)}).json()["cycle_count"] == 0
    assert get_dash({"period": str(s.year)}).json()["cycle_count"] == 3


@tc("TC-FR-PROFIT-03-07-IT")
def test_no_data_is_an_empty_but_valid_dashboard(tc, fresh_year, get_dash):
    year = fresh_year()
    for scope in SCOPES:
        for role in VIEWERS:
            r = get_dash({"scope": scope, "period": str(year)}, role=role)
            assert r.status_code == 200, (scope, role, r.text)
            j = r.json()
            assert j["cycle_count"] == 0
            assert (j["groups"] == []) == (scope != "farm_business")
            if "total_sales_amount" in j["totals"]:
                assert D(j["totals"]["total_sales_amount"]) == 0 and j["totals"]["profit_rate_pct"] is None
                assert j["extended"]["loss_factors"] == []  # Extended is not built: an empty widget, not an error


# ---- role-specific responses (05-05) ---------------------------------------------------------------------------------

@pytest.mark.parametrize("role", VIEWERS)
@tc("TC-FR-PROFIT-05-05-IT")
def test_each_role_gets_exactly_its_keys(tc, role, build_scene, get_dash):
    s = build_scene()
    j = get_dash({"scope": "field", "period": str(s.year)}, role=role).json()
    top, group = SNAPSHOT[role]
    assert set(j) == top, role
    assert set(j["totals"]) == group - {"group_key", "group_type", "name"}, role
    for g in j["groups"]:
        assert set(g) == group, role


@tc("TC-FR-PROFIT-05-05-IT")
def test_the_owner_sees_profit_settlement_and_approvals(tc, build_scene, get_dash, mk_sale, mk_cyc):
    s = build_scene()
    extra = mk_cyc(s.field2, s.crop_x, s.year)
    mk_sale(extra)  # one PENDING sale waits for its confirmation
    j = get_dash({"period": str(s.year)}).json()
    assert j["role_view"] == "OWNER" and set(j["views"]) == {"FINANCE", "COST", "OPERATIONS", "APPROVALS"}
    assert j["approvals"] == {"pending_sales_confirm_count": 1, "pending_settlement_count": 1}  # cycle b waits for a settlement
    assert "net_profit_amount" in j["totals"] and "outstanding_amount" in j["totals"]


@tc("TC-FR-PROFIT-05-05-IT")
def test_the_manager_sees_work_and_cost_but_no_sales_or_profit(tc, build_scene, get_dash):
    s = build_scene()
    for scope in SCOPES:
        j = get_dash({"scope": scope, "period": str(s.year)}, role="FARM_MANAGER").json()
        assert j["role_view"] == "MANAGER" and "approvals" not in j and "extended" not in j
        # recursive: the only amount key anywhere is the cost
        assert money_keys(j) == {"total_cost_amount"}, scope
        assert D(j["totals"]["total_cost_amount"]) == 1700000
        assert set(j["operations"]) == {"today_plan_count", "delayed_plan_count", "open_plan_count", "work_log_count"}


@tc("TC-FR-PROFIT-05-05-IT")
@pytest.mark.parametrize("role", ["SALES_MANAGER", "ACCOUNT_MANAGER"])
def test_sales_and_accounting_see_the_money_but_no_work_or_approvals(tc, role, build_scene, get_dash):
    s = build_scene()
    j = get_dash({"period": str(s.year)}, role=role).json()
    assert j["role_view"] in ("SALES", "ACCOUNTING") and "operations" not in j and "approvals" not in j
    assert D(j["totals"]["total_sales_amount"]) == 4500000
    assert not (all_keys(j) & (OPS | {"today_plan_count"}))


@tc("TC-FR-PROFIT-05-05-IT")
def test_the_work_widgets_count_plans_and_logs(tc, build_scene, get_dash, rf):
    s = build_scene()
    code = rf.insert("work_code")["work_code_id"]
    today = datetime.now(ZoneInfo("Asia/Seoul")).date()

    def plan(cycle, status, day):
        rf.insert("work_plan", crop_cycle_id=cycle["crop_cycle_id"], work_code_id=code, planned_date=day, status=status)

    plan(s.a, "COMPLETED", date(2020, 1, 1))
    plan(s.a, "PLANNED", date(2020, 1, 1))  # open and past its date: late
    plan(s.a, "DELAYED", date(2020, 1, 2))
    plan(s.c, "PLANNED", date(2999, 1, 1))
    plan(s.c, "PLANNED", today)
    plan(s.c, "CANCELLED", date(2020, 1, 1))  # cancelled plans are out of every count
    rf.insert("work_log", crop_cycle_id=s.a["crop_cycle_id"], log_date=date(2027, 5, 1))
    rf.insert("work_log", crop_cycle_id=s.a["crop_cycle_id"], log_date=date(2027, 5, 2))
    rf.insert("work_log", crop_cycle_id=s.a["crop_cycle_id"], log_date=date(2027, 5, 3), cancelled_at="2027-05-04 10:00+09",
              cancel_reason="테스트")
    for role in ("FARM_OWNER", "FARM_MANAGER"):
        j = get_dash({"period": str(s.year)}, role=role).json()
        t = j["totals"]
        assert (t["plan_total_count"], t["plan_completed_count"], t["plan_delayed_count"], t["work_log_count"]) == (
            5, 1, 2, 2), role
        assert j["operations"] == {"today_plan_count": 1, "delayed_plan_count": 2, "open_plan_count": 4,
                                   "work_log_count": 2}


# ---- FIELD_WORKER (ADR-0176 section 2) ---------------------------------------------------------------------------------

@tc("TC-FR-PROFIT-05-05-IT")
def test_a_field_worker_is_refused_and_the_refusal_carries_no_money(tc, build_scene, get_dash):
    s = build_scene()
    r = get_dash({"scope": "field", "period": str(s.year), "net_profit_amount": "1"}, role="FIELD_WORKER")
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert not (money_keys(r.json()) - {"error_code"})


@tc("TC-FR-PROFIT-05-05-IT")
def test_the_field_worker_view_shows_assigned_work_only_and_no_money(tc, build_scene, engine, world, rf, admin):
    """The worker view is a service (no route yet: FIELD_WORKER holds no PROFIT_VIEW, RESULT-WO-309 section 5)."""
    from app.core.permissions import authorize
    from app.modules.dashboard import worker_dashboard

    s = build_scene()
    fw, fm = world["users"]["FIELD_WORKER"], world["users"]["FARM_MANAGER"]
    assign_field(admin, fw, s.a["crop_cycle_id"])
    code = rf.insert("work_code")["work_code_id"]
    today = datetime.now(ZoneInfo("Asia/Seoul")).date()
    mine = rf.insert("work_plan", crop_cycle_id=s.a["crop_cycle_id"], work_code_id=code, planned_date=today,
                     status="PLANNED", assignee_id=fw["app_user_id"], expected_cost_amount=90000)
    rf.insert("work_plan", crop_cycle_id=s.a["crop_cycle_id"], work_code_id=code, planned_date=today, status="PLANNED",
              assignee_id=fm["app_user_id"])  # somebody else's plan
    rf.insert("work_plan", crop_cycle_id=s.b["crop_cycle_id"], work_code_id=code, planned_date=today, status="PLANNED",
              assignee_id=fw["app_user_id"])  # a cycle he is not assigned to
    rf.insert("work_log", crop_cycle_id=s.a["crop_cycle_id"], log_date=date(2027, 5, 1), user_id=fw["app_user_id"])
    rf.insert("work_log", crop_cycle_id=s.a["crop_cycle_id"], log_date=date(2027, 5, 2), user_id=fm["app_user_id"])
    with engine.connect() as conn:
        farm = uuid.UUID(str(world["fid"]))
        ctx = authorize(conn, uuid.UUID(str(fw["app_user_id"])), "WORK_PLAN_VIEW", farm)
        out = worker_dashboard(conn, ctx, farm, s.year, today=today)
    assert out["role_view"] == "WORKER"
    assert [c["crop_cycle_id"] for c in out["cycles"]] == [s.a["crop_cycle_id"]]
    assert [p["work_plan_id"] for p in out["today_plans"]] == [str(mine["work_plan_id"])]
    assert out["today_plan_count"] == 1 and out["my_work_log_count"] == 1
    assert not money_keys(out) and "expected_cost_amount" not in all_keys(out)


# ---- source guards (PD-33, ADR-0019) -------------------------------------------------------------------------------

@tc("TC-FR-PROFIT-03-06-IT")
def test_the_module_reaches_other_modules_only_through_their_public_functions(tc):
    import re

    text = "\n".join(p.read_text(encoding="utf-8") for p in ROOT.glob("*.py"))
    bad = re.findall(r"from app\.modules\.(\w+)\.(router|repo|service|rules|gates|schemas)\b", text)
    assert [b for b in bad if b[0] != "dashboard"] == [], "only app.modules.<name> (its __all__) may be imported"
    for table in ("cost_log", "sales_log", "settlement_log", "payment_log", "profit_summary", "labor_usage"):
        assert not re.search(rf"\b(FROM|JOIN|INTO|UPDATE)\s+{table}\b", text, re.IGNORECASE), f"{table} is read through its module"
    assert not re.search(r"\b(INSERT|UPDATE|DELETE)\b", text.replace("# ", "")), "the dashboard writes nothing"
    assert "@trace FR-PROFIT-03" in text and "FR-PROFIT-05" in text
