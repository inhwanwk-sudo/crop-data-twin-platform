"""PATCH /cost-logs/{id} and POST /cost-logs/{id}/cancel: correction of manual rows with a reason and an audit trail,
automatic and allocated rows refused with guidance, status cancel (pattern A), closed months, optimistic lock
(FR-COST-08; ADR-0019, ADR-0054, ADR-0057, ADR-0059, ADR-0110).

@trace FR-COST-08
"""
from __future__ import annotations

import pytest
from cost_tcmark import COSTS, NOBODY, field_errors, tc

EDITORS = ["FARM_OWNER", "FARM_MANAGER"]
REFUSED = ["FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]


def _row(rows, cost_id):
    return rows("SELECT * FROM cost_log WHERE cost_log_id = %s", (cost_id,))[0]


def _audits(rows, cost_id, action=None):
    q = "SELECT * FROM audit_log WHERE entity_type='cost_log' AND entity_id=%s"
    a = rows(q + " ORDER BY performed_at", (cost_id,))
    return [r for r in a if action is None or r["action_type"] == action]


# @trace FR-COST-08
@tc("TC-FR-COST-08-01-IT", "TC-FR-COST-08-11-IT")
@pytest.mark.parametrize("role", EDITORS)
@pytest.mark.parametrize("named_farm", [False, True])
def test_patch_by_permitted_roles_corrects_item_amount_and_date_with_audit(
    tc, role, named_farm, patch_cost, manual, mk_cycle, codes, world, rows
):
    c = mk_cycle()
    row = manual(c)
    r = patch_cost(row["cost_log_id"], {"cost_detail_code_id": codes["TRANSPORT_COST"], "amount": 120000,
                                       "incurred_date": "2027-05-20", "reason": "운임 정정"},
                   role=role, farm_query=str(world["fid"]) if named_farm else None)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["cost_detail_code"] == "TRANSPORT_COST" and j["cost_category"] == "LOGISTICS"  # class follows the item
    assert float(j["amount"]) == 120000 and j["incurred_date"] == "2027-05-20" and j["cost_log_id"] == row["cost_log_id"]
    assert j["updated_at"] != row["updated_at"]
    db = _row(rows, row["cost_log_id"])
    assert float(db["amount"]) == 120000 and db["recognition_basis"] == "MANAGEMENT" and db["cost_origin"] == "DIRECT"
    a = _audits(rows, row["cost_log_id"], "UPDATE")
    assert len(a) == 1 and a[0]["reason"] == "운임 정정" and a[0]["actor_role"] == role
    assert float(a[0]["before_value"]["amount"]) == 100000 and float(a[0]["after_value"]["amount"]) == 120000
    assert a[0]["before_value"]["incurred_date"] == "2027-05-10" and a[0]["after_value"]["incurred_date"] == "2027-05-20"


# @trace FR-COST-08
@tc("TC-FR-COST-08-02-IT")
def test_patch_format_violations_are_400_and_change_nothing(tc, patch_cost, manual, mk_cycle, rows):
    c = mk_cycle()
    row = manual(c)
    cid = row["cost_log_id"]
    before = _row(rows, cid)
    for body in ({"cost_detail_code_id": "not-a-uuid", "amount": 100000, "reason": "x"},
                 {"cost_detail_code_id": None, "reason": "x"},
                 {"cost_detail_code_id": 5, "reason": "x"},
                 {"amount": -1, "reason": "x"}, {"amount": 0, "reason": "x"}, {"amount": None, "reason": "x"},
                 {"amount": "abc", "reason": "x"}, {"amount": 1.234, "reason": "x"}, {"amount": True, "reason": "x"},
                 {"incurred_date": "nope", "reason": "x"}, {"incurred_date": None, "reason": "x"},
                 {"amount": 5, "reason": ""}, {"amount": 5, "reason": "   "}, {"amount": 5, "reason": None},
                 {"amount": 5}, {"reason": "x"},  # nothing to change / no reason
                 {"amount": 100000, "reason": "same value"},  # no change at all
                 {"recognition_basis": "CASH", "amount": 5, "reason": "x"}, {"cost_category": "ETC", "reason": "x"},
                 {"crop_cycle_id": "x", "reason": "x"}, {"source_table": "x", "reason": "x"}):
        r = patch_cost(cid, body)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (body, r.text)
    after = _row(rows, cid)
    assert after["amount"] == before["amount"] and after["updated_at"] == before["updated_at"]
    assert _audits(rows, cid, "UPDATE") == []


# @trace FR-COST-08
@tc("TC-FR-COST-08-02-IT")
def test_patch_is_partial_an_omitted_field_means_no_change(tc, patch_cost, manual, mk_cycle, codes, rows):
    """A PATCH body leaves out what it does not change (the cases that remove a field and expect 400 are reported
    in RESULT-WO-301 section 5: they contradict partial update)."""
    c = mk_cycle()
    row = manual(c)
    r = patch_cost(row["cost_log_id"], {"amount": 90000, "reason": "금액만"})
    assert r.status_code == 200 and float(r.json()["amount"]) == 90000 and r.json()["incurred_date"] == "2027-05-10"
    assert r.json()["cost_detail_code"] == "OTHER_COST"
    r = patch_cost(row["cost_log_id"], {"cost_detail_code_id": codes["WATER_COST"], "reason": "항목만"})
    assert r.status_code == 200 and r.json()["cost_detail_code"] == "WATER_COST" and float(r.json()["amount"]) == 90000


# @trace FR-COST-08
@tc("TC-FR-COST-08-03-IT")
def test_patch_needs_a_reason_and_leaves_one_audit_row(tc, patch_cost, manual, mk_cycle, rows):
    c = mk_cycle()
    row = manual(c)
    cid = row["cost_log_id"]
    r = patch_cost(cid, {"amount": 1000})
    assert r.status_code == 400 and "reason" in field_errors(r)
    assert _audits(rows, cid, "UPDATE") == [] and float(_row(rows, cid)["amount"]) == 100000
    r = patch_cost(cid, {"amount": 1000, "reason": "입력 오류 정정"})
    assert r.status_code == 200
    a = _audits(rows, cid, "UPDATE")
    assert len(a) == 1 and a[0]["reason"] == "입력 오류 정정" and a[0]["performed_by"] is not None
    assert a[0]["before_value"] is not None and a[0]["after_value"] is not None
    # the earlier CREATE row is still there: history only grows (ADR-0019)
    assert len(_audits(rows, cid)) == 2


# @trace FR-COST-08
@tc("TC-FR-COST-08-08-IT")
def test_patch_permissions_and_scope(tc, client, world, patch_cost, manual, mk_cycle, rows):
    c = mk_cycle()
    row = manual(c)
    cid = row["cost_log_id"]
    body = {"amount": 5000, "reason": "정정"}
    for role in REFUSED:
        for fq in (None, str(world["fid"])):
            r = patch_cost(cid, body, role=role, farm_query=fq)
            assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, fq, r.text)
    for hdr in (world["h_b"], world["h_lonely"]):
        assert patch_cost(cid, body, headers=hdr).status_code == 403
    assert patch_cost(cid, body, farm_query=str(world["fid_b"])).status_code == 403
    assert patch_cost(NOBODY, body).status_code == 403  # an unknown id looks like another account's id
    assert patch_cost("not-a-uuid", body).status_code == 404
    assert client.patch(f"{COSTS}/{cid}", json=body).status_code == 401
    assert float(_row(rows, cid)["amount"]) == 100000


# @trace FR-COST-08
@tc("TC-FR-COST-08-12-IT")
def test_automatic_and_allocated_rows_can_not_be_edited_or_cancelled_directly(
    tc, client, world, scene, patch_cost, cancel_cost, rows, codes, mk_cycle
):
    c, log = scene()
    r = client.post(f"/api/v1/work-logs/{log['work_log_id']}/materials", headers=world["h"]["FARM_OWNER"],
                    json={"material_type": "FERTILIZER", "material_name": "요소", "quantity": 10, "unit": "kg",
                          "unit_price_type": "ACTUAL", "unit_price_amount": 1000})
    assert r.status_code == 201, r.text
    auto = rows("SELECT cost_log_id FROM cost_log WHERE source_table='input_usage' AND crop_cycle_id=%s",
                (c["crop_cycle_id"],))[0]["cost_log_id"]
    alloc = rows(
        """INSERT INTO cost_log (crop_cycle_id, cost_category, cost_origin, allocation_basis, allocation_group_id,
                                 amount, incurred_date, recognition_basis)
           VALUES (%s, 'ETC', 'ALLOCATED', 'AREA', uuid_generate_v4(), 5000, '2027-05-10', 'MANAGEMENT')
           RETURNING cost_log_id""", (c["crop_cycle_id"],))[0]["cost_log_id"]
    for cid, hint in ((auto, "원천"), (alloc, "배분")):
        p = patch_cost(cid, {"amount": 1, "reason": "직접 정정 시도"})
        assert p.status_code == 409 and p.json()["error_code"] == "INVALID_STATE_TRANSITION", p.text
        assert hint in p.json()["message"], p.text
        x = cancel_cost(cid, {"reason": "직접 취소 시도"})
        assert x.status_code == 409 and x.json()["error_code"] == "INVALID_STATE_TRANSITION", x.text
        assert hint in x.json()["message"]
        row = _row(rows, cid)
        assert row["cancelled_at"] is None and float(row["amount"]) in (10000.0, 5000.0)
        assert _audits(rows, cid, "UPDATE") == [] and _audits(rows, cid, "CANCEL") == []
    # the source record is the way to correct an automatic row, and the cost follows it (FR-COST-02 cascade)
    uid = rows("SELECT source_id FROM cost_log WHERE cost_log_id=%s", (auto,))[0]["source_id"]
    fix = client.patch(f"/api/v1/material-usages/{uid}", json={"quantity": 20, "reason": "수량 정정"},
                       headers=world["h"]["FARM_OWNER"])
    assert fix.status_code == 200, fix.text
    assert float(_row(rows, auto)["amount"]) == 20000


# @trace FR-COST-08
@tc("TC-FR-COST-08-04-IT", "TC-FR-COST-08-13-IT")
@pytest.mark.parametrize("role", EDITORS)
@pytest.mark.parametrize("named_farm", [False, True])
def test_cancel_by_permitted_roles_marks_the_row_and_leaves_the_totals(
    tc, role, named_farm, cancel_cost, manual, mk_cycle, get_sum, world, rows
):
    c = mk_cycle()
    row = manual(c, amount=70000)
    manual(c, amount=30000)
    r = cancel_cost(row["cost_log_id"], {"reason": "이중 입력"}, role=role,
                    farm_query=str(world["fid"]) if named_farm else None)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["is_cancelled"] is True and j["cancel_reason"] == "이중 입력" and j["cancelled_at"] and j["cancelled_by"]
    db = _row(rows, row["cost_log_id"])
    assert db["cancelled_at"] is not None and db["cancel_reason"] == "이중 입력" and float(db["amount"]) == 70000
    a = _audits(rows, row["cost_log_id"], "CANCEL")
    assert len(a) == 1 and a[0]["reason"] == "이중 입력" and a[0]["actor_role"] == role
    assert a[0]["before_value"]["cancelled_at"] is None and a[0]["after_value"]["cancelled_at"] is not None
    # the row is kept (never deleted) but is in no total
    assert rows("SELECT count(*) AS n FROM cost_log WHERE cost_log_id=%s", (row["cost_log_id"],))[0]["n"] == 1
    for basis in ("CASH", "MANAGEMENT"):
        assert float(get_sum({"crop_cycle_id": c["crop_cycle_id"], "basis": basis}).json()["total_amount"]) == 30000


# @trace FR-COST-08
@tc("TC-FR-COST-08-05-IT", "TC-FR-COST-08-07-IT")
def test_cancel_needs_a_reason_and_audits_before_and_after(tc, cancel_cost, manual, mk_cycle, rows):
    c = mk_cycle()
    row = manual(c)
    cid = row["cost_log_id"]
    for body in ({}, {"reason": ""}, {"reason": "   "}, {"reason": None}, {"reason": 5}, {"note": "x"}):
        r = cancel_cost(cid, body)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (body, r.text)
    assert _row(rows, cid)["cancelled_at"] is None and _audits(rows, cid, "CANCEL") == []
    assert cancel_cost(cid, {"reason": "사유 있음"}).status_code == 200
    a = _audits(rows, cid, "CANCEL")
    assert len(a) == 1 and a[0]["reason"] == "사유 있음" and a[0]["performed_by"] is not None
    assert a[0]["before_value"] is not None and a[0]["after_value"] is not None


# @trace FR-COST-08
@tc("TC-FR-COST-08-06-IT")
def test_a_second_cancel_and_any_edit_of_a_cancelled_row_are_409(tc, cancel_cost, patch_cost, manual, mk_cycle, rows,
                                                                 get_sum):
    c = mk_cycle()
    row = manual(c)
    cid = row["cost_log_id"]
    assert cancel_cost(cid, {"reason": "1차"}).status_code == 200
    for r in (cancel_cost(cid, {"reason": "2차"}), patch_cost(cid, {"amount": 5, "reason": "되살리기"})):
        assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert len(_audits(rows, cid, "CANCEL")) == 1 and _row(rows, cid)["cancel_reason"] == "1차"
    assert float(get_sum({"crop_cycle_id": c["crop_cycle_id"], "basis": "MANAGEMENT"}).json()["total_amount"]) == 0


# @trace FR-COST-08
@tc("TC-FR-COST-08-04-IT")
def test_cancel_permissions_and_scope(tc, client, world, cancel_cost, manual, mk_cycle, rows):
    c = mk_cycle()
    row = manual(c)
    cid = row["cost_log_id"]
    for role in REFUSED:
        assert cancel_cost(cid, {"reason": "x"}, role=role).status_code == 403, role
    for hdr in (world["h_b"], world["h_lonely"]):
        assert cancel_cost(cid, {"reason": "x"}, headers=hdr).status_code == 403
    assert cancel_cost(cid, {"reason": "x"}, farm_query=str(world["fid_b"])).status_code == 403
    assert cancel_cost(NOBODY, {"reason": "x"}).status_code == 403
    assert cancel_cost("not-a-uuid", {"reason": "x"}).status_code == 404
    assert client.post(f"{COSTS}/{cid}/cancel", json={"reason": "x"}).status_code == 401
    assert _row(rows, cid)["cancelled_at"] is None


# @trace FR-COST-08
@tc("TC-FR-COST-08-11-IT", "TC-FR-COST-08-13-IT")
def test_closed_month_rejects_correction_and_cancel_in_the_old_and_the_new_month(
    tc, patch_cost, cancel_cost, manual, mk_cycle, world, rows
):
    c = mk_cycle()
    inside = manual(c, incurred_date="2027-03-10")
    outside = manual(c, incurred_date="2027-04-10")
    rows("""INSERT INTO close_period (farm_business_id, close_type, period_year_month, is_active)
            VALUES (%s, 'MONTHLY_CLOSE', '2027-03', TRUE)""", (world["fid"],))
    for r in (patch_cost(inside["cost_log_id"], {"amount": 5, "reason": "마감 후"}),
              cancel_cost(inside["cost_log_id"], {"reason": "마감 후"})):
        assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD" and "재오픈" in r.json()["message"]
    # moving an open row INTO a closed month is refused as well
    r = patch_cost(outside["cost_log_id"], {"incurred_date": "2027-03-20", "reason": "이동"})
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"
    assert float(_row(rows, inside["cost_log_id"])["amount"]) == 100000
    assert str(_row(rows, outside["cost_log_id"])["incurred_date"]) == "2027-04-10"
    assert patch_cost(outside["cost_log_id"], {"amount": 7, "reason": "열린 달"}).status_code == 200
    # reopening (is_active = false) lifts the lock
    rows("UPDATE close_period SET is_active = FALSE WHERE period_year_month = '2027-03' AND farm_business_id = %s",
         (world["fid"],))
    assert patch_cost(inside["cost_log_id"], {"amount": 5, "reason": "재오픈 후"}).status_code == 200
    # a season closed cycle refuses every correction of its costs
    rows("""INSERT INTO close_period (farm_business_id, close_type, crop_cycle_id, is_active)
            VALUES (%s, 'SEASON_CLOSE', %s, TRUE)""", (world["fid"], c["crop_cycle_id"]))
    r = cancel_cost(outside["cost_log_id"], {"reason": "시즌 마감 후"})
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"


# @trace FR-COST-08
@tc("TC-FR-COST-08-01-IT")
def test_optimistic_lock_on_the_row_version(tc, patch_cost, cancel_cost, manual, mk_cycle, rows):
    c = mk_cycle()
    row = manual(c)
    cid = row["cost_log_id"]
    stale = row["updated_at"]
    assert patch_cost(cid, {"amount": 111, "reason": "1", "expected_updated_at": stale}).status_code == 200
    r = patch_cost(cid, {"amount": 222, "reason": "2", "expected_updated_at": stale})  # the stale version
    assert r.status_code == 409 and r.json()["error_code"] == "CONCURRENT_UPDATE", r.text
    assert float(_row(rows, cid)["amount"]) == 111
    r = cancel_cost(cid, {"reason": "취소", "expected_updated_at": stale})
    assert r.status_code == 409 and r.json()["error_code"] == "CONCURRENT_UPDATE" and _row(rows, cid)["cancelled_at"] is None
    fresh = patch_cost(cid, {"amount": 333, "reason": "3"}).json()["updated_at"]  # without a version: allowed
    assert cancel_cost(cid, {"reason": "취소", "expected_updated_at": fresh}).status_code == 200


# @trace FR-COST-08
@tc("TC-FR-COST-08-11-IT")
def test_subsidy_rows_are_corrected_like_other_manual_rows(tc, patch_cost, cancel_cost, mk_cycle, rf, rows):
    """FR-COST-08 includes the subsidies registered by hand (WO-302 registers them; here a row is seeded)."""
    c = mk_cycle()
    r = rows(
        """INSERT INTO cost_log (crop_cycle_id, cost_category, cost_origin, amount, subsidy_type_code, subsidy_name,
                                incurred_date, recognition_basis)
           VALUES (%s, 'ETC', 'DIRECT', 80000, 'OPERATING_OFFSET', '직불금', '2027-05-10', 'MANAGEMENT')
           RETURNING cost_log_id""", (c["crop_cycle_id"],))[0]["cost_log_id"]
    p = patch_cost(r, {"amount": 90000, "reason": "금액 확정"})
    assert p.status_code == 200 and float(p.json()["amount"]) == 90000 and p.json()["subsidy_type_code"] == "OPERATING_OFFSET"
    assert cancel_cost(r, {"reason": "취소"}).status_code == 200
    assert _audits(rows, r, "UPDATE") and _audits(rows, r, "CANCEL")


# @trace FR-COST-08, FR-EQUIP-03
@tc("TC-FR-COST-08-11-IT")
def test_a_corrected_machine_cost_keeps_its_machine_and_stays_an_equipment_item(
    tc, patch_cost, post_cost, good, mk_cycle, codes, rows
):
    c = mk_cycle()
    r = post_cost(good(c, cost_category="EQUIPMENT", cost_detail_code_id=codes["FUEL_COST"],
                       equipment_code_id=codes["TRACTOR"], amount=40000))
    assert r.status_code == 201, r.text
    cid = r.json()["cost_log_id"]
    ok = patch_cost(cid, {"cost_detail_code_id": codes["REPAIR_COST"], "amount": 45000, "reason": "수리비로 정정"})
    assert ok.status_code == 200 and ok.json()["equipment_code_id"] == codes["TRACTOR"]
    assert ok.json()["cost_category"] == "EQUIPMENT" and ok.json()["cost_detail_code"] == "REPAIR_COST"
    bad = patch_cost(cid, {"cost_detail_code_id": codes["OTHER_COST"], "reason": "기타로"})  # a machine on a non-machine item
    assert bad.status_code == 422 and "equipment_code_id" in field_errors(bad), bad.text
    # WO-436 (ADR-0182 decision 4): the machine link is the DDL 29 column; the ``source_table = 'equipment_code'`` substitute
    # this line used to pin is gone (it was the derived behaviour QA-D-091 replaced)
    db = _row(rows, cid)
    assert db["source_table"] is None and str(db["equipment_code_id"]) == codes["TRACTOR"]


# @trace FR-COST-08
@tc("TC-FR-COST-08-06-IT")
def test_two_simultaneous_cancels_cancel_once(tc, client, world, manual, mk_cycle, rows):
    """The row lock makes the second request see the first one's result: one 200, one 409, one audit row."""
    from concurrent.futures import ThreadPoolExecutor

    c = mk_cycle()
    cid = manual(c)["cost_log_id"]

    def go(i):
        return client.post(f"{COSTS}/{cid}/cancel", json={"reason": f"동시 취소 {i}"}, headers={**world["h"]["FARM_OWNER"], "Idempotency-Key": f"k-{i}-{cid}"})

    with ThreadPoolExecutor(max_workers=2) as pool:
        codes_ = sorted(r.status_code for r in pool.map(go, (1, 2)))
    assert codes_ == [200, 409], codes_
    assert len(_audits(rows, cid, "CANCEL")) == 1


# @trace FR-COST-01
@tc("TC-FR-COST-01-07-IT")
def test_subsidies_are_reported_apart_and_in_no_total(tc, mk_cycle, manual, get_sum, rows):
    c = mk_cycle()
    manual(c, amount=100000)
    rows(
        """INSERT INTO cost_log (crop_cycle_id, cost_category, cost_origin, amount, subsidy_type_code, subsidy_name,
                                incurred_date, recognition_basis)
           VALUES (%s, 'ETC', 'DIRECT', 30000, 'OPERATING_OFFSET', '직불금', '2027-05-10', 'MANAGEMENT'),
                  (%s, 'ETC', 'DIRECT', 20000, 'ASSET_INVESTMENT', '시설 지원', '2027-05-10', 'MANAGEMENT')""",
        (c["crop_cycle_id"], c["crop_cycle_id"]),
    )
    for basis in ("CASH", "MANAGEMENT"):
        s = get_sum({"crop_cycle_id": c["crop_cycle_id"], "basis": basis}).json()
        assert float(s["total_amount"]) == 100000, basis
        assert {k: float(v) for k, v in s["subsidy_breakdown"].items()} == {"OPERATING_OFFSET": 30000,
                                                                              "ASSET_INVESTMENT": 20000}
        assert float(s["subsidy_total_amount"]) == 50000
