"""POST /cost-logs/allocations: shared cost split over crop cycles (FR-COST-03; ADR-0012, ADR-0054, ADR-0098, ADR-0110).

@trace FR-COST-03
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from alloc_tcmark import ALLOC, field_errors, has_field_error, tc

CREATORS = ["FARM_OWNER", "FARM_MANAGER"]
REFUSED = ["FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]


def _all_rows(rows):
    return rows("SELECT * FROM cost_log WHERE cost_origin = 'ALLOCATED'")


def _count(rows) -> int:
    return len(_all_rows(rows))


# @trace FR-COST-03
@tc("TC-FR-COST-03-01-IT", "TC-FR-COST-03-09-IT")
@pytest.mark.parametrize("role", CREATORS)
@pytest.mark.parametrize("named_farm", [False, True])
def test_area_allocation_writes_one_allocated_row_per_target(tc, role, named_farm, post_alloc, body, cycles, rows, world):
    a, b = cycles(2000, 3000)
    r = post_alloc(body([a, b]), role=role, farm_query=str(world["fid"]) if named_farm else None)
    assert r.status_code == 201, r.text
    j = r.json()
    gid = j["allocation_group_id"]
    assert float(j["amount"]) == 1000000 and j["allocation_basis"] == "AREA" and j["updated_at"]
    items = {i["crop_cycle_id"]: i for i in j["items"]}
    assert float(items[a["crop_cycle_id"]]["amount"]) == 400000
    assert float(items[b["crop_cycle_id"]]["amount"]) == 600000
    db = rows("SELECT * FROM cost_log WHERE allocation_group_id = %s", (gid,))
    assert len(db) == 2 and {d["cost_origin"] for d in db} == {"ALLOCATED"}
    assert {d["allocation_basis"] for d in db} == {"AREA"} and {d["recognition_basis"] for d in db} == {"MANAGEMENT"}
    assert all(d["source_table"] is None and d["subsidy_type_code"] is None for d in db)
    assert sum(d["amount"] for d in db) == Decimal(1000000)
    assert {str(d["incurred_date"]) for d in db} == {"2027-05-10"}
    audit = rows("SELECT * FROM audit_log WHERE entity_type='cost_log' AND entity_id=%s AND action_type='CREATE'", (gid,))
    assert len(audit) == 1 and audit[0]["actor_role"] == role


# @trace FR-COST-03
@tc("TC-FR-COST-03-09-IT")
def test_period_basis_uses_cultivation_days_and_basis_alias_is_accepted(tc, post_alloc, body, mk_cycle, rows):
    a = mk_cycle(start=date(2027, 4, 1), end=date(2027, 4, 10))  # 10 days
    b = mk_cycle(start=date(2027, 4, 1), end=date(2027, 4, 30))  # 30 days
    r = post_alloc({k: v for k, v in body([a, b], allocation_basis="PERIOD", amount=400000).items()})
    assert r.status_code == 201, r.text
    got = {i["crop_cycle_id"]: float(i["amount"]) for i in r.json()["items"]}
    assert got == {a["crop_cycle_id"]: 100000.0, b["crop_cycle_id"]: 300000.0}
    c, d = mk_cycle(area=1000), mk_cycle(area=1000)
    legacy = body([c, d], amount=10)
    legacy["basis"] = legacy.pop("allocation_basis")  # the case text calls the field ``basis``
    r = post_alloc(legacy)
    assert r.status_code == 201 and r.json()["allocation_basis"] == "AREA", r.text


# @trace FR-COST-03
@tc("TC-FR-COST-03-09-IT")
def test_explicit_amounts_per_cycle_are_taken_when_they_add_up(tc, post_alloc, body, cycles, rows):
    a, b = cycles(1000, 1000)
    amounts = [{"crop_cycle_id": a["crop_cycle_id"], "amount": 700000},
               {"crop_cycle_id": b["crop_cycle_id"], "amount": 300000}]
    r = post_alloc(body([a, b], allocation_basis="USAGE", allocated_amounts=amounts))
    assert r.status_code == 201, r.text
    got = {i["crop_cycle_id"]: float(i["amount"]) for i in r.json()["items"]}
    assert got == {a["crop_cycle_id"]: 700000.0, b["crop_cycle_id"]: 300000.0}
    # the sum must be the total (API spec v1.26 E: 422), the cycles must be the targets
    bad = post_alloc(body([a, b], allocated_amounts=[{**amounts[0], "amount": 700001}, amounts[1]]))
    assert bad.status_code == 422 and "allocated_amounts" in field_errors(bad), bad.text
    other = post_alloc(body([a, b], allocated_amounts=[amounts[0], {"crop_cycle_id": "x", "amount": 300000}]))
    assert other.status_code in (400, 422) and "allocated_amounts" in field_errors(other), other.text
    assert len(rows("SELECT 1 FROM cost_log WHERE cost_origin='ALLOCATED' AND crop_cycle_id IN (%s, %s)",
                    (a["crop_cycle_id"], b["crop_cycle_id"]))) == 2


# @trace FR-COST-03
@tc("TC-FR-COST-03-09-IT")
def test_rounding_remainder_goes_to_the_largest_share_and_total_is_kept(tc, post_alloc, body, cycles, group_rows):
    cs = cycles(1000, 1000, 1000)
    r = post_alloc(body(cs, amount="100000.01"))
    assert r.status_code == 201, r.text
    rowsdb = group_rows(r.json()["allocation_group_id"])
    assert sum(x["amount"] for x in rowsdb) == Decimal("100000.01")
    assert sorted(x["amount"] for x in rowsdb) == [Decimal("33333.33"), Decimal("33333.33"), Decimal("33333.35")]


# @trace FR-COST-03
@tc("TC-FR-COST-03-02-IT")
def test_required_and_format_violations_are_400_and_change_nothing(tc, post_alloc, body, cycles, rows, codes):
    cs = cycles(2000, 3000)
    before = _count(rows)
    for key in ("cost_category", "cost_detail_code_id", "amount", "allocation_basis", "target_crop_cycle_ids"):
        r = post_alloc(body(cs, **{key: "__omit__"}))
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (key, r.text)
        assert key in field_errors(r), (key, r.text)
    one = [cs[0]["crop_cycle_id"]]
    bad = [
        ("cost_category", ""), ("cost_category", 5), ("cost_category", "NOT_A_CATEGORY"),
        ("cost_detail_code_id", "not-a-uuid"), ("cost_detail_code_id", None),
        ("amount", "abc"), ("amount", -1), ("amount", 0), ("amount", True), ("amount", None), ("amount", 1e15),
        ("amount", "10.123"),
        ("allocation_basis", ""), ("allocation_basis", 5), ("allocation_basis", "BY_MOOD"),
        ("target_crop_cycle_ids", []), ("target_crop_cycle_ids", one), ("target_crop_cycle_ids", "x"),
        ("target_crop_cycle_ids", [5, 6]), ("target_crop_cycle_ids", [""] * 2),
        ("target_crop_cycle_ids", one * 2), ("incurred_date", "2027-13-45"), ("recognition_basis", "BOTH"),
    ]
    for key, value in bad:
        r = post_alloc(body(cs, **{key: value}))
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (key, value, r.text)
        assert has_field_error(r, key), (key, value, r.text)
    for extra in ({"cost_origin": "DIRECT"}, {"allocation_group_id": "00000000-0000-0000-0000-000000000000"},
                  {"subsidy_type_code": "OPERATING_OFFSET"}, {"source_table": "input_usage"}):
        assert post_alloc(body(cs, **extra)).status_code == 400, extra
    # business errors are 422: a code of another class, a UUID of nothing, an equipment code
    r = post_alloc(body(cs, cost_category="LABOR"))
    assert r.status_code == 422 and "cost_detail_code_id" in field_errors(r), r.text
    r = post_alloc(body(cs, cost_detail_code_id="00000000-0000-0000-0000-000000000000"))
    assert r.status_code == 422 and "cost_detail_code_id" in field_errors(r), r.text
    r = post_alloc(body(cs, cost_detail_code_id=codes["TRACTOR"]))
    assert r.status_code == 422, r.text
    assert _count(rows) == before


# @trace FR-COST-03
@tc("TC-FR-COST-03-02-IT")
def test_basis_data_missing_is_422_with_guidance(tc, post_alloc, body, cycles, mk_cycle, rows, codes):
    before = _count(rows)
    no_area = [mk_cycle(area=1000), mk_cycle()]  # no cultivation area on the second cycle
    r = post_alloc(body(no_area))
    assert r.status_code == 422 and "target_crop_cycle_ids" in field_errors(r), r.text
    r = post_alloc(body(cycles(1000, 1000), allocation_basis="USAGE"))  # usage has no figure to read: amounts needed
    assert r.status_code == 422 and "allocated_amounts" in field_errors(r), r.text
    r = post_alloc(body(cycles(1000, 1000), allocation_basis="PERIOD"))  # no start/end dates on the cycles
    assert r.status_code == 422, r.text
    r = post_alloc(body(cycles(1000, 1000), cost_category="EQUIPMENT", cost_detail_code_id=codes["DEPRECIATION_COST"],
                        recognition_basis="CASH"))  # depreciation is no cash cost (ADR-0098)
    assert r.status_code == 422 and "recognition_basis" in field_errors(r), r.text
    assert _count(rows) == before


# @trace FR-COST-03
@tc("TC-FR-COST-03-04-IT")
def test_permissions_and_account_scope(tc, client, world, post_alloc, body, cycles, mk_cycle, rows):
    cs = cycles(2000, 3000)
    before = _count(rows)
    for role in REFUSED:
        for fq in (None, str(world["fid"])):
            r = post_alloc(body(cs), role=role, farm_query=fq)
            assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, fq, r.text)
    assert post_alloc(body(cs), headers=world["h_b"]).status_code == 403  # a member of another account
    assert post_alloc(body(cs), farm_query=str(world["fid_b"])).status_code == 403  # the cycles are not in that account
    foreign = mk_cycle(farm="B", area=1000)
    assert post_alloc(body([cs[0], foreign])).status_code == 403  # a target of another account, nothing leaks
    ghost = post_alloc(body([cs[0], {"crop_cycle_id": "2027-NOSUCH-RICE-V1-TRANSPLANT_GENERAL-0001"}]))
    assert ghost.status_code == 403
    assert client.post(ALLOC, json=body(cs), headers={"Idempotency-Key": "k"}).status_code == 401
    assert _count(rows) == before


# @trace FR-COST-03
@tc("TC-FR-COST-03-04-IT")
def test_field_worker_money_fields_are_refused_with_403(tc, post_alloc, body, cycles, rows):
    """ADR-0176 section 2: a FIELD_WORKER who sends an amount is refused 403 PERMISSION_DENIED, nothing is written."""
    cs = cycles(2000, 3000)
    before = _count(rows)
    r = post_alloc(body(cs), role="FIELD_WORKER")
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert _count(rows) == before


# @trace FR-COST-03
@tc("TC-FR-COST-03-04-IT")
def test_prep_account_is_refused(tc, post_alloc, body, mk_cycle, world, rows):
    cs = [mk_cycle(farm="PREP", area=1000), mk_cycle(farm="PREP", area=1000)]
    r = post_alloc(body(cs), headers=world["h_prep"])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    assert rows("SELECT 1 FROM cost_log WHERE crop_cycle_id = %s", (cs[0]["crop_cycle_id"],)) == []


# @trace FR-COST-03
@tc("TC-FR-COST-03-03-IT")
def test_idempotency_replay_conflict_missing_key_and_new_key_retry(tc, post_alloc, body, cycles, rows, world):
    cs = cycles(2000, 3000)
    b = body(cs)
    first = post_alloc(b, key="alloc-key-1")
    assert first.status_code == 201, first.text
    again = post_alloc(b, key="alloc-key-1")  # same key, same body: the first answer, one group
    assert again.status_code == 201 and again.json() == first.json()
    gid = first.json()["allocation_group_id"]
    assert len(rows("SELECT 1 FROM cost_log WHERE allocation_group_id = %s", (gid,))) == 2
    assert len(rows("SELECT 1 FROM audit_log WHERE entity_type='cost_log' AND entity_id=%s", (gid,))) == 1
    other = post_alloc(body(cs, amount=5), key="alloc-key-1")  # same key, other body
    assert other.status_code == 409 and other.json()["error_code"] == "IDEMPOTENCY_CONFLICT"
    none = post_alloc(b, key=None)  # no key
    assert none.status_code == 400 and "Idempotency-Key" in field_errors(none)
    # a lost response and a NEW key: the business duplicate guard refuses it, no second group
    retry = post_alloc(b, key="alloc-key-2")
    assert retry.status_code == 409 and retry.json()["error_code"] == "CONFLICT", retry.text
    assert len(rows("SELECT DISTINCT allocation_group_id FROM cost_log WHERE crop_cycle_id = %s",
                    (cs[0]["crop_cycle_id"],))) == 1
    assert post_alloc(body(cs, amount=2000000), key="alloc-key-3").status_code == 201  # a really different cost
    # a 4xx is not stored: the same key works after the fix
    bad = post_alloc(body(cs, amount=-1), key="alloc-key-4")
    assert bad.status_code == 400
    assert post_alloc(body(cs, amount=3000000), key="alloc-key-4").status_code == 201


# @trace FR-COST-03
@tc("TC-FR-COST-03-09-IT")
def test_closed_month_and_closed_season_of_any_target_reject_the_whole_allocation(
    tc, post_alloc, body, cycles, world, rows
):
    cs = cycles(2000, 3000)
    rows("""INSERT INTO close_period (farm_business_id, close_type, period_year_month, is_active)
            VALUES (%s, 'MONTHLY_CLOSE', '2027-07', TRUE)""", (world["fid"],))
    r = post_alloc(body(cs, incurred_date="2027-07-15"))
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD" and "재오픈" in r.json()["message"]
    rows("""INSERT INTO close_period (farm_business_id, close_type, crop_cycle_id, is_active)
            VALUES (%s, 'SEASON_CLOSE', %s, TRUE)""", (world["fid"], cs[1]["crop_cycle_id"]))
    r = post_alloc(body(cs))  # only the SECOND target is season-closed: all or nothing
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"
    assert rows("SELECT 1 FROM cost_log WHERE crop_cycle_id = ANY(%s)", ([c["crop_cycle_id"] for c in cs],)) == []


# @trace FR-COST-03
@tc("TC-FR-COST-03-09-IT")
def test_allocated_rows_count_in_both_bases_and_cannot_be_patched_directly(tc, made, get_sum, client, world, rows):
    j, cs = made(2000, 3000)
    for basis in ("MANAGEMENT", "CASH"):
        s = get_sum({"crop_cycle_id": cs[0]["crop_cycle_id"], "basis": basis}).json()
        assert float(s["total_amount"]) == 400000, (basis, s)
    row = next(i for i in j["items"] if i["crop_cycle_id"] == cs[0]["crop_cycle_id"])
    r = client.patch(f"/api/v1/cost-logs/{row['cost_log_id']}", json={"amount": 1, "reason": "x"},
                     headers={**world["h"]["FARM_OWNER"], "Idempotency-Key": "direct-patch-1"})
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert "/cost-logs/allocations/" in r.json()["message"]  # the guidance names the allocation PUT


# @trace FR-COST-03
@tc("TC-FR-COST-03-01-IT")
def test_public_services_return_the_group_and_the_cycle_rows(tc, made, engine):
    from app.modules.cost_allocation import (
        get_allocation_group,
        list_allocations_of_cycle,
    )

    j, cs = made(2000, 3000)
    with engine.connect() as conn:
        g = get_allocation_group(conn, j["allocation_group_id"])
        assert g["allocation_group_id"] == j["allocation_group_id"] and float(g["amount"]) == 1000000
        assert len(g["items"]) == 2 and g["is_cancelled"] is False
        mine = list_allocations_of_cycle(conn, cs[0]["crop_cycle_id"])
        assert [x["allocation_group_id"] for x in mine] == [j["allocation_group_id"]]
        assert float(mine[0]["amount"]) == 400000  # the share of THIS cycle
