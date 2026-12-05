"""POST /cost-logs: manual registration, validation, permissions, one row per registration (ADR-0110 section 3), total
amount without VAT handling, land rent of leased fields, equipment holding costs (FR-COST-05, FR-COST-06, FR-EQUIP-03;
ADR-0012, ADR-0029, ADR-0053, ADR-0054, ADR-0098, ADR-0110).

@trace FR-COST-05, FR-COST-06, FR-EQUIP-03
"""
from __future__ import annotations

import pytest
from cost_tcmark import COSTS, field_errors, tc

CREATORS = ["FARM_OWNER", "FARM_MANAGER"]
REFUSED = ["FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]
IDS = ("TC-FR-COST-05-01-IT", "TC-FR-COST-06-01-IT", "TC-FR-EQUIP-03-03-IT")
VALID_IDS = ("TC-FR-COST-05-02-IT", "TC-FR-COST-06-02-IT", "TC-FR-EQUIP-03-04-IT")
PERM_IDS = ("TC-FR-COST-05-03-IT", "TC-FR-COST-06-03-IT")


def _rows(rows, cycle):
    return rows("SELECT * FROM cost_log WHERE crop_cycle_id = %s ORDER BY created_at", (cycle["crop_cycle_id"],))


# @trace FR-COST-05, FR-COST-06, FR-EQUIP-03
@tc(*IDS)
@pytest.mark.parametrize("role", CREATORS)
@pytest.mark.parametrize("named_farm", [False, True])
def test_create_by_permitted_roles_writes_one_manual_row(tc, role, named_farm, post_cost, good, world, mk_cycle, rows):
    c = mk_cycle()
    r = post_cost(good(c), role=role, farm_query=str(world["fid"]) if named_farm else None)
    assert r.status_code == 201, r.text
    j = r.json()
    assert j["crop_cycle_id"] == c["crop_cycle_id"] and float(j["amount"]) == 100000
    assert j["cost_origin"] == "DIRECT" and j["recognition_basis"] == "MANAGEMENT" and j["source_table"] is None
    assert j["incurred_date"] == "2027-05-10" and j["is_cancelled"] is False and j["cost_category"] == "ETC"
    assert j["cost_detail_code"] == "OTHER_COST" and j["updated_at"]
    assert j["allocation_group_id"] is None and j["subsidy_type_code"] is None
    db = _rows(rows, c)
    assert len(db) == 1 and db[0]["cost_origin"] == "DIRECT" and db[0]["recognition_basis"] == "MANAGEMENT"
    # an audit row (CREATE) records who created it
    a = rows("SELECT * FROM audit_log WHERE entity_type='cost_log' AND entity_id=%s", (j["cost_log_id"],))
    assert len(a) == 1 and a[0]["action_type"] == "CREATE" and a[0]["actor_role"] == role


# @trace FR-COST-05
@tc("TC-FR-COST-05-01-IT")
@pytest.mark.parametrize("basis", ["CASH", "MANAGEMENT"])
def test_one_registration_is_one_row_with_a_single_basis(tc, basis, post_cost, good, mk_cycle, rows):
    """ADR-0110 section 3: never a CASH row plus a MANAGEMENT row for the same registration."""
    c = mk_cycle()
    r = post_cost(good(c, recognition_basis=basis))
    assert r.status_code == 201, r.text
    db = _rows(rows, c)
    assert len(db) == 1 and db[0]["recognition_basis"] == basis and r.json()["recognition_basis"] == basis
    both = post_cost(good(c, recognition_basis="BOTH"))
    assert both.status_code == 400 and "recognition_basis" in field_errors(both)
    assert len(_rows(rows, c)) == 1


# @trace FR-COST-05, FR-COST-06, FR-EQUIP-03
@tc(*VALID_IDS)
def test_required_and_format_violations_are_400_and_change_nothing(tc, post_cost, good, mk_cycle, rows, codes):
    c = mk_cycle()
    for key in ("crop_cycle_id", "cost_category", "cost_detail_code_id", "amount", "incurred_date"):
        r = post_cost(good(c, **{key: "__omit__"}))
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (key, r.text)
        assert key in field_errors(r), (key, r.text)
    bad = [
        ("cost_category", ""), ("cost_category", "   "), ("cost_category", 5), ("cost_category", "NOT_A_CATEGORY"),
        ("cost_detail_code_id", "not-a-uuid"), ("cost_detail_code_id", None),
        ("amount", "abc"), ("amount", -1), ("amount", 0), ("amount", True), ("amount", None), ("amount", 1e15),
        ("amount", "10.123"),
        ("incurred_date", "2027-13-45"), ("incurred_date", "x"), ("incurred_date", None), ("incurred_date", ""),
        ("crop_cycle_id", ""), ("crop_cycle_id", 5), ("recognition_basis", 1),
    ]
    for key, value in bad:
        r = post_cost(good(c, **{key: value}))
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (key, value, r.text)
        assert key in field_errors(r), (key, value, r.text)
    # a code of another class than the category is a business error: 422 (UNPROCESSABLE), a UUID of nothing as well
    r = post_cost(good(c, cost_category="LABOR"))  # OTHER_COST belongs to ETC
    assert r.status_code == 422 and "cost_detail_code_id" in field_errors(r), r.text
    r = post_cost(good(c, cost_detail_code_id="00000000-0000-0000-0000-000000000000"))
    assert r.status_code == 422 and "cost_detail_code_id" in field_errors(r), r.text
    r = post_cost(good(c, cost_detail_code_id=codes["TRACTOR"]))  # an equipment code is no cost code
    assert r.status_code == 422, r.text
    assert _rows(rows, c) == []  # nothing was written
    # unknown or server-owned fields are refused, not silently taken
    for extra in ({"cost_origin": "ALLOCATED"}, {"cost_log_id": "x"}, {"source_table": "input_usage"},
                  {"allocation_group_id": "00000000-0000-0000-0000-000000000000"}, {"subsidy_type_code": "X"}):
        r = post_cost(good(c, **extra))
        assert r.status_code == 400, (extra, r.text)
    assert _rows(rows, c) == []


# @trace FR-COST-05, FR-COST-06
@tc(*PERM_IDS)
def test_create_permissions_and_scope(tc, client, world, post_cost, good, mk_cycle, rows):
    c = mk_cycle()
    for role in REFUSED:
        for fq in (None, str(world["fid"])):
            r = post_cost(good(c), role=role, farm_query=fq)
            assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, fq, r.text)
    for hdr in (world["h_b"], world["h_lonely"]):
        assert post_cost(good(c), headers=hdr).status_code == 403
        assert post_cost(good(c), headers=hdr, farm_query=str(world["fid"])).status_code == 403
    assert post_cost(good(c), farm_query=str(world["fid_b"])).status_code == 403  # the cycle is not in that account
    assert post_cost(good(c, crop_cycle_id="2027-NOSUCH-RICE-V1-TRANSPLANT_GENERAL-0001")).status_code == 403
    assert client.post(COSTS, json=good(c)).status_code == 401
    assert _rows(rows, c) == []


# @trace FR-COST-05
@tc("TC-FR-COST-05-06-IT")
def test_amount_is_the_total_paid_and_no_vat_fields_exist(tc, post_cost, good, mk_cycle, rows):
    c = mk_cycle()
    r = post_cost(good(c, amount=110000))
    assert r.status_code == 201 and float(r.json()["amount"]) == 110000
    assert float(_rows(rows, c)[0]["amount"]) == 110000  # stored as given, nothing split into supply value and VAT
    for vat in ({"vat_amount": 10000}, {"tax_type": "TAXABLE"}, {"vat_type": "FREE"}, {"supply_amount": 100000},
                {"deductible": True}):
        rv = post_cost(good(c, amount=110000, **vat))
        assert rv.status_code == 400 and next(iter(vat)) in field_errors(rv), (vat, rv.text)
    assert len(_rows(rows, c)) == 1
    d = post_cost(good(c, amount="1234.56"))  # won, up to two decimals: stored exactly
    assert d.status_code == 201 and float(d.json()["amount"]) == 1234.56


# @trace FR-COST-06
@tc("TC-FR-COST-06-06-IT")
def test_land_rent_counts_only_for_leased_fields(tc, post_cost, good, mk_cycle, codes, get_sum, rows):
    leased = mk_cycle(ownership="LEASED")
    owned = mk_cycle(ownership="OWNED")
    unknown = mk_cycle()  # ownership never entered
    body = lambda c: good(c, cost_category="ETC", cost_detail_code_id=codes["LAND_RENT_COST"], amount=500000)
    r = post_cost(body(leased))
    assert r.status_code == 201, r.text
    assert r.json()["cost_detail_code"] == "LAND_RENT_COST" and r.json()["cost_category"] == "ETC"
    for cyc in (owned, unknown):  # a self-owned field carries no rent
        rr = post_cost(body(cyc))
        assert rr.status_code == 422 and "cost_detail_code_id" in field_errors(rr), rr.text
        assert _rows(rows, cyc) == []
    s = get_sum({"crop_cycle_id": leased["crop_cycle_id"], "basis": "MANAGEMENT"}).json()
    assert float(s["total_amount"]) == 500000  # part of the cycle cost, in both bases
    assert float(get_sum({"crop_cycle_id": leased["crop_cycle_id"], "basis": "CASH"}).json()["total_amount"]) == 500000


# @trace FR-EQUIP-03
@tc("TC-FR-EQUIP-03-03-IT")
@pytest.mark.parametrize("code", ["DEPRECIATION_COST", "FUEL_COST", "REPAIR_COST", "INSURANCE_COST",
                                  "EQUIPMENT_RENTAL_COST"])
def test_equipment_holding_costs_register_with_their_machine(tc, code, post_cost, good, mk_cycle, codes, rows):
    c = mk_cycle()
    r = post_cost(good(c, cost_category="EQUIPMENT", cost_detail_code_id=codes[code], equipment_code_id=codes["TRACTOR"],
                       amount=70000, **({"recognition_basis": "CASH"} if code != "DEPRECIATION_COST" else {})))
    assert r.status_code == 201, r.text
    assert r.json()["cost_detail_code"] == code and r.json()["equipment_code_id"] == codes["TRACTOR"]
    # a machine can only be named on an equipment cost; and it must be an equipment type code
    bad = post_cost(good(c, equipment_code_id=codes["TRACTOR"]))  # an ETC cost with a machine
    assert bad.status_code == 422 and "equipment_code_id" in field_errors(bad), bad.text
    bad = post_cost(good(c, cost_category="EQUIPMENT", cost_detail_code_id=codes[code], equipment_code_id=codes["ETC"]))
    assert bad.status_code == 422 and "equipment_code_id" in field_errors(bad), bad.text
    bad = post_cost(good(c, cost_category="EQUIPMENT", cost_detail_code_id=codes[code], equipment_code_id="nope"))
    assert bad.status_code == 400 and "equipment_code_id" in field_errors(bad)


# @trace FR-EQUIP-03, FR-COST-05
@tc("TC-FR-EQUIP-03-03-IT")
def test_depreciation_is_not_a_cash_cost(tc, post_cost, good, mk_cycle, codes, rows):
    """ADR-0098: depreciation is non-cash, so a CASH depreciation row is refused (422)."""
    c = mk_cycle()
    r = post_cost(good(c, cost_category="EQUIPMENT", cost_detail_code_id=codes["DEPRECIATION_COST"],
                       recognition_basis="CASH"))
    assert r.status_code == 422 and "recognition_basis" in field_errors(r), r.text
    assert _rows(rows, c) == []


# @trace FR-COST-05
@tc("TC-FR-COST-05-01-IT")
def test_closed_month_and_season_reject_registration_with_reopen_guidance(tc, post_cost, good, mk_cycle, world, rows):
    c = mk_cycle()
    rows("""INSERT INTO close_period (farm_business_id, close_type, period_year_month, is_active)
            VALUES (%s, 'MONTHLY_CLOSE', '2027-07', TRUE)""", (world["fid"],))
    r = post_cost(good(c, incurred_date="2027-07-15"))
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD" and "재오픈" in r.json()["message"]
    assert post_cost(good(c, incurred_date="2027-08-15")).status_code == 201  # other months stay open
    rows("""INSERT INTO close_period (farm_business_id, close_type, crop_cycle_id, is_active)
            VALUES (%s, 'SEASON_CLOSE', %s, TRUE)""", (world["fid"], c["crop_cycle_id"]))
    r = post_cost(good(c, incurred_date="2027-09-15"))
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"
    assert len(_rows(rows, c)) == 1


# @trace FR-COST-05
@tc("TC-FR-COST-05-01-IT")
def test_prep_account_is_refused_on_every_cost_write(tc, post_cost, patch_cost, cancel_cost, good, mk_cycle, world, rows):
    """Money endpoints carry the prep-account state check (FR-AUTH-06; coordinator instruction)."""
    c = mk_cycle(farm="PREP")
    h = world["h_prep"]
    r = post_cost(good(c), headers=h)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    row = rows("""INSERT INTO cost_log (crop_cycle_id, cost_category, cost_origin, amount, incurred_date, recognition_basis)
                  VALUES (%s,'ETC','DIRECT',10,'2027-05-10','MANAGEMENT') RETURNING cost_log_id""",
               (c["crop_cycle_id"],))[0]["cost_log_id"]
    assert patch_cost(row, {"amount": 5, "reason": "x"}, headers=h).status_code == 403
    assert cancel_cost(row, {"reason": "x"}, headers=h).status_code == 403
    assert len(_rows(rows, c)) == 1


# @trace FR-COST-05
@tc("TC-FR-COST-05-01-IT")
def test_idempotency_key_replay_conflict_missing_and_new_key_retry(tc, post_cost, good, mk_cycle, rows):
    c = mk_cycle()
    body = good(c)
    first = post_cost(body, key="cost-key-1")
    assert first.status_code == 201, first.text
    again = post_cost(body, key="cost-key-1")  # same key, same body: the first answer, one row
    assert again.status_code == 201 and again.json()["cost_log_id"] == first.json()["cost_log_id"]
    assert len(_rows(rows, c)) == 1
    other = post_cost(good(c, amount=5), key="cost-key-1")  # same key, other body
    assert other.status_code == 409 and other.json()["error_code"] == "IDEMPOTENCY_CONFLICT"
    none = post_cost(body, key=None)  # no key
    assert none.status_code == 400 and "Idempotency-Key" in field_errors(none)
    retry = post_cost(body, key="cost-key-2")  # lost response, NEW key: business duplicate guard, no second row
    assert retry.status_code == 409 and retry.json()["error_code"] == "CONFLICT", retry.text
    assert len(_rows(rows, c)) == 1
    assert post_cost(good(c, amount=200000), key="cost-key-3").status_code == 201  # a really different cost is fine


# @trace FR-COST-08
@tc("TC-FR-COST-08-01-IT", "TC-FR-COST-08-04-IT")
def test_patch_and_cancel_idempotency(tc, patch_cost, cancel_cost, manual, mk_cycle, rows):
    c = mk_cycle()
    cid = manual(c)["cost_log_id"]
    p1 = patch_cost(cid, {"amount": 5000, "reason": "정정"}, key="pk-1")
    assert p1.status_code == 200
    assert patch_cost(cid, {"amount": 5000, "reason": "정정"}, key="pk-1").json() == p1.json()  # replay
    n = rows("SELECT count(*) AS n FROM audit_log WHERE entity_type='cost_log' AND entity_id=%s AND action_type='UPDATE'",
             (cid,))[0]["n"]
    assert n == 1
    assert patch_cost(cid, {"amount": 6000, "reason": "정정"}, key="pk-1").status_code == 409  # other body
    assert patch_cost(cid, {"amount": 7000, "reason": "정정"}, key=None).status_code == 400
    x1 = cancel_cost(cid, {"reason": "취소"}, key="ck-1")
    assert x1.status_code == 200 and cancel_cost(cid, {"reason": "취소"}, key="ck-1").json() == x1.json()
    assert cancel_cost(cid, {"reason": "다른 사유"}, key="ck-1").status_code == 409  # same key, other body
    assert cancel_cost(cid, {"reason": "취소"}, key=None).status_code == 400
    retry = cancel_cost(cid, {"reason": "취소"}, key="ck-2")  # new key after a lost response: state transition 409
    assert retry.status_code == 409 and retry.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert len(_audits_cancel(rows, cid)) == 1


def _audits_cancel(rows, cid):
    return rows("SELECT 1 FROM audit_log WHERE entity_type='cost_log' AND entity_id=%s AND action_type='CANCEL'", (cid,))
