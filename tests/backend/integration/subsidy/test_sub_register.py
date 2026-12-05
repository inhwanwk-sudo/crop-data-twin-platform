"""POST /cost-logs/subsidies: three subsidy types, free-text name, FARM_OWNER only (FR-COST-04, FR-COST-07; ADR-0037,
ADR-0156 section 6, ADR-0098 section 3).

@trace FR-COST-04, FR-COST-07
"""
from __future__ import annotations

from decimal import Decimal

import pytest
from sub_tcmark import SUBSIDIES, field_errors, tc

TYPES = ["OPERATING_OFFSET", "INCOME_OFFSET", "ASSET_INVESTMENT"]
REFUSED = ["FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]


def _subs(rows, cycle):
    return rows("SELECT * FROM cost_log WHERE crop_cycle_id = %s AND subsidy_type_code IS NOT NULL ORDER BY created_at",
                (cycle["crop_cycle_id"],))


# @trace FR-COST-04, FR-COST-07
@tc("TC-FR-COST-04-01-IT", "TC-FR-COST-07-01-IT", "TC-FR-COST-07-06-IT")
@pytest.mark.parametrize("subsidy_type", TYPES)
@pytest.mark.parametrize("named_farm", [False, True])
def test_farm_owner_registers_each_type_with_a_free_text_name(tc, subsidy_type, named_farm, post_sub, good, mk_cycle, rows, world):
    c = mk_cycle()
    r = post_sub(good(c, subsidy_type_code=subsidy_type), farm_query=str(world["fid"]) if named_farm else None)
    assert r.status_code == 201, r.text
    j = r.json()
    assert j["subsidy_type_code"] == subsidy_type and j["subsidy_name"] == "2027 친환경 직불"
    assert float(j["amount"]) == 300000 and j["crop_cycle_id"] == c["crop_cycle_id"] and j["is_cancelled"] is False
    db = _subs(rows, c)
    assert len(db) == 1 and db[0]["subsidy_name"] == "2027 친환경 직불" and db[0]["cost_origin"] == "DIRECT"
    assert db[0]["subsidy_type_code"] == subsidy_type and db[0]["source_table"] is None
    assert str(db[0]["incurred_date"]) == "2027-05-10"
    audit = rows("SELECT * FROM audit_log WHERE entity_type='cost_log' AND entity_id=%s AND action_type='CREATE'",
                 (j["cost_log_id"],))
    assert len(audit) == 1 and audit[0]["actor_role"] == "FARM_OWNER"


# @trace FR-COST-07
@tc("TC-FR-COST-07-06-IT")
def test_names_are_free_text_but_bounded(tc, post_sub, good, mk_cycle):
    c = mk_cycle()
    for name in ("직불금", "Eco-friendly 2027 (시범) 사업", "가" * 200):
        assert post_sub(good(c, subsidy_name=name, amount=1000 + len(name))).status_code == 201, name
    r = post_sub(good(c, subsidy_name="가" * 201))
    assert r.status_code == 400 and "subsidy_name" in field_errors(r)


# @trace FR-COST-04
@tc("TC-FR-COST-04-07-IT")
def test_subsidies_are_in_neither_total_and_are_reported_by_type(tc, post_sub, good, mk_cycle, get_sum):
    c = mk_cycle()
    for t, amount in zip(TYPES, (300000, 500000, 2000000), strict=True):
        assert post_sub(good(c, subsidy_type_code=t, amount=amount, subsidy_name=f"보조 {t}")).status_code == 201
    for basis in ("MANAGEMENT", "CASH"):
        s = get_sum({"crop_cycle_id": c["crop_cycle_id"], "basis": basis}).json()
        assert float(s["total_amount"]) == 0, (basis, s)  # a subsidy is never a cost row of the totals
        assert {k: float(v) for k, v in s["subsidy_breakdown"].items()} == {
            "OPERATING_OFFSET": 300000.0, "INCOME_OFFSET": 500000.0, "ASSET_INVESTMENT": 2000000.0}


# @trace FR-COST-04
@tc("TC-FR-COST-04-09-IT")
def test_breakdown_service_feeds_the_profit_figures_of_adr_0156(tc, post_sub, good, mk_cycle, engine, rows):
    """The ``profit-summary`` endpoint itself belongs to WO-308; this proves the figures it will read: the public
    ``subsidy_breakdown_of_cycle`` and the rule ``profit_effect`` (operating offset out of the cost, income offset as
    other income, asset investment apart)."""
    from app.modules.cost import cost_total_by_basis
    from app.modules.subsidy import profit_effect, subsidy_breakdown_of_cycle

    c = mk_cycle()
    rows("""INSERT INTO cost_log (crop_cycle_id, cost_category, cost_origin, amount, incurred_date, recognition_basis)
            VALUES (%s,'ETC','DIRECT',1000000,'2027-05-10','MANAGEMENT')""", (c["crop_cycle_id"],))
    for t, amount in zip(TYPES, (300000, 500000, 2000000), strict=True):
        assert post_sub(good(c, subsidy_type_code=t, amount=amount)).status_code == 201
    with engine.connect() as conn:
        bd = subsidy_breakdown_of_cycle(conn, c["crop_cycle_id"])
        assert (bd["operating_offset_amount"], bd["income_offset_amount"], bd["asset_investment_amount"]) == (
            Decimal(300000), Decimal(500000), Decimal(2000000))
        cost = cost_total_by_basis(conn, c["crop_cycle_id"], "MANAGEMENT")
    assert cost == Decimal(1000000)  # the subsidies did not enter the cost total
    from app.modules.subsidy import Breakdown

    eff = profit_effect(cost, Decimal(3000000), Breakdown(bd["operating_offset_amount"], bd["income_offset_amount"],
                                                          bd["asset_investment_amount"]))
    assert eff.total_cost_amount == Decimal(700000)
    assert eff.net_profit_amount == Decimal(3000000) + Decimal(500000) - Decimal(700000)
    assert eff.asset_investment_amount == Decimal(2000000)


# @trace FR-COST-04
@tc("TC-FR-COST-04-07-IT")
def test_cancelled_and_corrected_subsidies_follow_into_the_breakdown(tc, post_sub, good, mk_cycle, cancel_cost, patch_cost,
                                                                     engine):
    from app.modules.subsidy import subsidy_breakdown_of_cycle

    c = mk_cycle()
    a = post_sub(good(c, subsidy_type_code="OPERATING_OFFSET", amount=300000)).json()
    b = post_sub(good(c, subsidy_type_code="INCOME_OFFSET", amount=500000, subsidy_name="소득 보전")).json()
    assert patch_cost(a["cost_log_id"], {"amount": 350000, "reason": "금액 정정"}).status_code == 200
    assert cancel_cost(b["cost_log_id"], {"reason": "취소"}).status_code == 200
    with engine.connect() as conn:
        bd = subsidy_breakdown_of_cycle(conn, c["crop_cycle_id"])
    assert bd["operating_offset_amount"] == Decimal(350000) and bd["income_offset_amount"] == Decimal(0)


# @trace FR-COST-04, FR-COST-07
@tc("TC-FR-COST-04-02-IT", "TC-FR-COST-07-02-IT")
def test_required_and_format_violations_are_400_and_change_nothing(tc, post_sub, good, mk_cycle, rows):
    c = mk_cycle()
    for key in ("crop_cycle_id", "subsidy_type_code", "subsidy_name", "amount"):
        r = post_sub(good(c, **{key: "__omit__"}))
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (key, r.text)
        assert key in field_errors(r), (key, r.text)
    bad = [
        ("subsidy_type_code", ""), ("subsidy_type_code", "OTHER"), ("subsidy_type_code", "operating_offset"),
        ("subsidy_type_code", 5), ("subsidy_type_code", None),
        ("subsidy_name", ""), ("subsidy_name", "   "), ("subsidy_name", 5), ("subsidy_name", None),
        ("amount", "abc"), ("amount", -1), ("amount", 0), ("amount", True), ("amount", None), ("amount", 1e15),
        ("amount", "10.123"),
        ("incurred_date", "2027-13-45"), ("incurred_date", "x"), ("incurred_date", ""),
        ("crop_cycle_id", ""), ("crop_cycle_id", 5), ("crop_cycle_id", None),
    ]
    for key, value in bad:
        r = post_sub(good(c, **{key: value}))
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (key, value, r.text)
        assert key in field_errors(r), (key, value, r.text)
    for extra in ({"cost_origin": "ALLOCATED"}, {"allocation_group_id": "00000000-0000-0000-0000-000000000000"},
                  {"source_table": "input_usage"}, {"recognition_basis": "BOTH"}):
        assert post_sub(good(c, **extra)).status_code == 400, extra
    r = post_sub(good(c, cost_detail_code_id="00000000-0000-0000-0000-000000000000"))  # a code of nothing
    assert r.status_code == 422 and "cost_detail_code_id" in field_errors(r), r.text
    r = post_sub(good(c, cost_detail_code_id="not-a-uuid"))
    assert r.status_code == 400 and "cost_detail_code_id" in field_errors(r)
    assert _subs(rows, c) == []


# @trace FR-COST-04, FR-COST-07
@tc("TC-FR-COST-04-03-IT", "TC-FR-COST-07-03-IT", "TC-FR-COST-07-07-IT")
def test_only_the_farm_owner_registers_and_other_accounts_are_refused(tc, client, post_sub, good, mk_cycle, world, rows):
    c = mk_cycle()
    for role in REFUSED:  # FARM_MANAGER holds COST_CREATE but FR-COST-07 names the owner only (Permission map v1.12)
        for fq in (None, str(world["fid"])):
            r = post_sub(good(c), role=role, farm_query=fq)
            assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, fq, r.text)
    assert post_sub(good(c), headers=world["h_b"]).status_code == 403  # an owner of ANOTHER account
    assert post_sub(good(c), farm_query=str(world["fid_b"])).status_code == 403
    assert post_sub(good(c, crop_cycle_id="2027-NOSUCH-RICE-V1-TRANSPLANT_GENERAL-0001")).status_code == 403
    assert client.post(SUBSIDIES, json=good(c), headers={"Idempotency-Key": "k"}).status_code == 401
    assert _subs(rows, c) == []


# @trace FR-COST-04
@tc("TC-FR-COST-04-03-IT")
def test_prep_account_is_refused(tc, post_sub, good, mk_cycle, world, rows):
    c = mk_cycle(farm="PREP")
    r = post_sub(good(c), headers=world["h_prep"])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    assert _subs(rows, c) == []


# @trace FR-COST-04
@tc("TC-FR-COST-04-01-IT")
def test_idempotency_replay_conflict_missing_key_and_new_key_retry(tc, post_sub, good, mk_cycle, rows):
    c = mk_cycle()
    body = good(c)
    first = post_sub(body, key="sub-key-1")
    assert first.status_code == 201, first.text
    again = post_sub(body, key="sub-key-1")
    assert again.status_code == 201 and again.json() == first.json()
    assert len(_subs(rows, c)) == 1
    other = post_sub(good(c, amount=5), key="sub-key-1")
    assert other.status_code == 409 and other.json()["error_code"] == "IDEMPOTENCY_CONFLICT"
    none = post_sub(body, key=None)
    assert none.status_code == 400 and "Idempotency-Key" in field_errors(none)
    retry = post_sub(body, key="sub-key-2")  # lost response, NEW key: the business duplicate guard, no second row
    assert retry.status_code == 409 and retry.json()["error_code"] == "CONFLICT", retry.text
    assert len(_subs(rows, c)) == 1
    assert post_sub(good(c, amount=400000), key="sub-key-3").status_code == 201  # another subsidy is fine
    assert post_sub(good(c, subsidy_name="다른 사업"), key="sub-key-4").status_code == 201


# @trace FR-COST-04
@tc("TC-FR-COST-04-01-IT")
def test_closed_month_and_season_reject_registration(tc, post_sub, good, mk_cycle, world, rows):
    c = mk_cycle()
    rows("""INSERT INTO close_period (farm_business_id, close_type, period_year_month, is_active)
            VALUES (%s, 'MONTHLY_CLOSE', '2027-07', TRUE)""", (world["fid"],))
    r = post_sub(good(c, incurred_date="2027-07-15"))
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD" and "재오픈" in r.json()["message"]
    assert post_sub(good(c, incurred_date="2027-08-15")).status_code == 201
    rows("""INSERT INTO close_period (farm_business_id, close_type, crop_cycle_id, is_active)
            VALUES (%s, 'SEASON_CLOSE', %s, TRUE)""", (world["fid"], c["crop_cycle_id"]))
    r = post_sub(good(c, incurred_date="2027-09-15"))
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"
    assert len(_subs(rows, c)) == 1


# @trace FR-COST-04
@tc("TC-FR-COST-04-01-IT")
def test_date_defaults_to_today_and_item_may_name_the_offset_cost(tc, post_sub, good, mk_cycle, codes, rows):
    c = mk_cycle()
    body = good(c, cost_category="MATERIAL", cost_detail_code_id=codes["FERTILIZER_COST"])
    body.pop("incurred_date")
    r = post_sub(body)
    assert r.status_code == 201, r.text
    assert r.json()["cost_category"] == "MATERIAL" and r.json()["cost_detail_code"] == "FERTILIZER_COST"
    assert r.json()["incurred_date"] is not None
    c2 = mk_cycle()
    plain = good(c2)
    plain.pop("incurred_date")
    r2 = post_sub(plain)
    assert r2.status_code == 201 and r2.json()["cost_category"] == "ETC"  # no item named: the cost row is a plain ETC row
