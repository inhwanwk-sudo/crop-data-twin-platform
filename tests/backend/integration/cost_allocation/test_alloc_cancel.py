"""POST /cost-logs/allocations/{allocation_group_id}/cancel: whole-group cancel (FR-COST-09; ADR-0054, ADR-0057).

@trace FR-COST-09
"""
from __future__ import annotations

import pytest
from alloc_tcmark import NOBODY, field_errors, tc

REFUSED = ["FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]


# @trace FR-COST-09
@tc("TC-FR-COST-09-01-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER"])
def test_cancel_marks_every_row_of_the_group_and_drops_it_from_the_totals(tc, role, made, cancel_alloc, group_rows, get_sum):
    j, cs = made(2000, 3000)
    gid = j["allocation_group_id"]
    r = cancel_alloc(gid, {"reason": "잘못 입력", "expected_updated_at": j["updated_at"]}, role=role)
    assert r.status_code == 200, r.text
    assert r.json()["is_cancelled"] is True and all(i["is_cancelled"] for i in r.json()["items"])
    db = group_rows(gid)
    assert len(db) == 2  # never deleted (ADR-0019)
    assert all(x["cancelled_at"] is not None and x["cancel_reason"] == "잘못 입력" and x["cancelled_by"] for x in db)
    for c in cs:
        assert float(get_sum({"crop_cycle_id": c["crop_cycle_id"], "basis": "MANAGEMENT"}).json()["total_amount"]) == 0


# @trace FR-COST-09
@tc("TC-FR-COST-09-02-IT", "TC-FR-COST-09-05-IT")
def test_reason_is_mandatory(tc, made, cancel_alloc, group_rows):
    j, _ = made(2000, 3000)
    gid = j["allocation_group_id"]
    for body in ({}, {"reason": ""}, {"reason": "   "}, {"reason": 5}, {"reason": None}):
        r = cancel_alloc(gid, body)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (body, r.text)
        assert "reason" in field_errors(r)
    assert cancel_alloc(gid, {"reason": "x", "other": 1}).status_code == 400
    assert all(x["cancelled_at"] is None for x in group_rows(gid))


# @trace FR-COST-09
@tc("TC-FR-COST-09-03-IT")
def test_closed_month_or_season_of_any_row_rejects_the_cancel(tc, made, cancel_alloc, world, rows, group_rows):
    j, cs = made(2000, 3000, incurred_date="2027-10-10")
    gid = j["allocation_group_id"]
    rows("""INSERT INTO close_period (farm_business_id, close_type, crop_cycle_id, is_active)
            VALUES (%s, 'SEASON_CLOSE', %s, TRUE)""", (world["fid"], cs[1]["crop_cycle_id"]))
    r = cancel_alloc(gid, {"reason": "마감 뒤 취소"})
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD" and "재오픈" in r.json()["message"]
    j2, _ = made(1000, 1000, incurred_date="2027-11-10")
    rows("""INSERT INTO close_period (farm_business_id, close_type, period_year_month, is_active)
            VALUES (%s, 'MONTHLY_CLOSE', '2027-11', TRUE)""", (world["fid"],))
    r = cancel_alloc(j2["allocation_group_id"], {"reason": "마감 뒤 취소"})
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"
    assert all(x["cancelled_at"] is None for x in group_rows(gid) + group_rows(j2["allocation_group_id"]))


# @trace FR-COST-09
@tc("TC-FR-COST-09-04-IT", "TC-FR-COST-09-05-IT")
def test_second_cancel_is_409_and_exactly_one_audit_row_keeps_before_and_after(tc, made, cancel_alloc, rows):
    j, _ = made(2000, 3000)
    gid = j["allocation_group_id"]
    q = "SELECT * FROM audit_log WHERE entity_type='cost_log' AND entity_id=%s AND action_type='CANCEL'"
    first = cancel_alloc(gid, {"reason": "취소 사유"}, key="cx-1")
    assert first.status_code == 200
    again = cancel_alloc(gid, {"reason": "취소 사유"}, key="cx-1")  # same key: the first answer
    assert again.status_code == 200 and again.json() == first.json()
    retry = cancel_alloc(gid, {"reason": "취소 사유"}, key="cx-2")  # NEW key after a lost response: no second cancel
    assert retry.status_code == 409 and retry.json()["error_code"] == "INVALID_STATE_TRANSITION", retry.text
    other = cancel_alloc(gid, {"reason": "다른 사유"}, key="cx-1")
    assert other.status_code == 409 and other.json()["error_code"] == "IDEMPOTENCY_CONFLICT"
    assert cancel_alloc(gid, {"reason": "취소 사유"}, key=None).status_code == 400
    (a,) = rows(q, (gid,))
    assert a["reason"] == "취소 사유" and a["actor_role"] == "FARM_OWNER" and a["performed_by"]
    assert a["before_value"]["is_cancelled"] is False and a["after_value"]["is_cancelled"] is True
    assert len(a["before_value"]["items"]) == 2


# @trace FR-COST-09
@tc("TC-FR-COST-09-12-IT")
def test_cancel_permissions_and_scope(tc, made, cancel_alloc, world, group_rows):
    j, _ = made(2000, 3000)
    gid = j["allocation_group_id"]
    for role in REFUSED:
        r = cancel_alloc(gid, {"reason": "x"}, role=role)
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, r.text)
    assert cancel_alloc(gid, {"reason": "x"}, headers=world["h_b"]).status_code == 403
    assert cancel_alloc(gid, {"reason": "x"}, farm_query=str(world["fid_b"])).status_code == 403
    assert cancel_alloc(NOBODY, {"reason": "x"}).status_code == 403
    assert cancel_alloc("not-a-uuid", {"reason": "x"}).status_code == 404
    assert all(x["cancelled_at"] is None for x in group_rows(gid))


# @trace FR-COST-09
@tc("TC-FR-COST-09-12-IT")
def test_prep_account_is_refused_on_cancel_and_on_put(tc, mk_cycle, cancel_alloc, put_alloc, world, rows):
    import uuid

    cs = [mk_cycle(farm="PREP", area=1000), mk_cycle(farm="PREP", area=1000)]
    gid = str(uuid.uuid4())
    for c in cs:
        rows("""INSERT INTO cost_log (crop_cycle_id, cost_category, cost_origin, allocation_basis, allocation_group_id,
                                      amount, incurred_date, recognition_basis)
                VALUES (%s, 'ETC', 'ALLOCATED', 'AREA', %s, 500, '2027-05-10', 'MANAGEMENT')""",
             (c["crop_cycle_id"], gid))
    r = cancel_alloc(gid, {"reason": "x"}, headers=world["h_prep"])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    r = put_alloc(gid, {"amount": 900, "allocation_basis": "AREA", "reason": "x",
                        "expected_updated_at": "2020-01-01T00:00:00+00:00"}, headers=world["h_prep"])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    assert all(x["cancelled_at"] is None and x["amount"] == 500
               for x in rows("SELECT * FROM cost_log WHERE allocation_group_id = %s", (gid,)))


# @trace FR-COST-09
@tc("TC-FR-COST-09-10-IT")
def test_stale_version_on_cancel_is_409(tc, made, cancel_alloc):
    j, _ = made(2000, 3000)
    stale = cancel_alloc(j["allocation_group_id"], {"reason": "x", "expected_updated_at": "2020-01-01T00:00:00+00:00"})
    assert stale.status_code == 409 and stale.json()["error_code"] == "CONCURRENT_UPDATE"
