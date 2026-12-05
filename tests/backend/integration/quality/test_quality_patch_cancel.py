"""PATCH /quality-tests/{id} (measured values only) and POST /quality-tests/{id}/cancel (FR-QUAL-01, FR-QUAL-02;
ADR-0054 patterns A/B, ADR-0057, ADR-0178 section 1; API spec Extended v1.10 section 0 and 4).

@trace FR-QUAL-01, FR-QUAL-02
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from qual_tcmark import QUALITY_TESTS, field_errors, tc

NOBODY = "00000000-0000-0000-0000-000000000000"


def _audit(rows, qid, action):
    return rows("SELECT * FROM audit_log WHERE entity_type='quality_test' AND entity_id=%s AND action_type=%s",
                (qid, action))


@pytest.fixture()
def patch_q(client, world):
    def _p(qid, body, role="FARM_OWNER", headers=None):
        return client.patch(f"{QUALITY_TESTS}/{qid}", json=body,
                            headers=headers if headers is not None else world["h"][role])

    return _p


@pytest.fixture()
def cancel_q(client, world):
    def _c(qid, body, role="FARM_OWNER", headers=None):
        return client.post(f"{QUALITY_TESTS}/{qid}/cancel", json=body,
                           headers=headers if headers is not None else world["h"][role])

    return _c


@pytest.fixture()
def one(scene, make_test):
    c, h = scene()
    return c, h, make_test(c, h)


# ---- cancel --------------------------------------------------------------------------------------------------------

# @trace FR-QUAL-01
@tc("TC-FR-QUAL-01-03-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER"])
def test_cancel_by_permitted_roles(tc, role, cancel_q, one, world, rows):
    _, _, q = one
    r = cancel_q(q["quality_test_id"], {"reason": "시료 오염"}, role=role)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["cancelled_at"] is not None and j["cancel_reason"] == "시료 오염"
    (row,) = rows("SELECT * FROM quality_test WHERE quality_test_id=%s", (q["quality_test_id"],))
    assert row["cancelled_at"] is not None and str(row["cancelled_by"]) == str(world["users"][role]["app_user_id"])
    assert row["cancel_reason"] == "시료 오염"


# @trace FR-QUAL-01
@tc("TC-FR-QUAL-01-03-IT")
def test_cancel_with_pending_grade_change_is_409(tc, cancel_q, one, rf, rows):
    _, _, q = one
    rf.insert("quality_test_history", quality_test_id=q["quality_test_id"], approval_status="PENDING",
              grade_type="OFFICIAL", new_grade_code="GRADE1")
    r = cancel_q(q["quality_test_id"], {"reason": "x"})
    assert r.status_code == 409, r.text
    (row,) = rows("SELECT cancelled_at FROM quality_test WHERE quality_test_id=%s", (q["quality_test_id"],))
    assert row["cancelled_at"] is None
    # a settled (not pending) request does not block the cancel
    rows("UPDATE quality_test_history SET approval_status='REJECTED' WHERE quality_test_id=%s",
         (q["quality_test_id"],))
    assert cancel_q(q["quality_test_id"], {"reason": "x"}).status_code == 200


# @trace FR-QUAL-01
@tc("TC-FR-QUAL-01-04-IT")
@pytest.mark.parametrize("body", [{}, {"reason": ""}, {"reason": "   "}, {"reason": None}, {"reason": 5},
                                  {"reason": "x" * 501}])
def test_cancel_reason_violations_are_400(tc, body, cancel_q, one, rows):
    _, _, q = one
    r = cancel_q(q["quality_test_id"], body)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert "reason" in field_errors(r)
    (row,) = rows("SELECT cancelled_at FROM quality_test WHERE quality_test_id=%s", (q["quality_test_id"],))
    assert row["cancelled_at"] is None


# @trace FR-QUAL-01
@tc("TC-FR-QUAL-01-05-IT")
def test_second_cancel_is_409_invalid_state_transition(tc, cancel_q, one, rows):
    _, _, q = one
    assert cancel_q(q["quality_test_id"], {"reason": "1차"}).status_code == 200
    r = cancel_q(q["quality_test_id"], {"reason": "2차"})
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    (row,) = rows("SELECT cancel_reason FROM quality_test WHERE quality_test_id=%s", (q["quality_test_id"],))
    assert row["cancel_reason"] == "1차"
    assert len(_audit(rows, q["quality_test_id"], "CANCEL")) == 1


# @trace FR-QUAL-01
@tc("TC-FR-QUAL-01-06-IT")
def test_cancel_audit_row_has_actor_role_reason_before_after(tc, cancel_q, one, world, rows):
    _, _, q = one
    assert cancel_q(q["quality_test_id"], {}).status_code == 400
    assert _audit(rows, q["quality_test_id"], "CANCEL") == []
    assert cancel_q(q["quality_test_id"], {"reason": "재검사 예정"}, role="FARM_MANAGER").status_code == 200
    (a,) = _audit(rows, q["quality_test_id"], "CANCEL")
    assert str(a["performed_by"]) == str(world["users"]["FARM_MANAGER"]["app_user_id"])
    assert a["actor_role"] == "FARM_MANAGER" and a["reason"] == "재검사 예정"
    assert a["before_value"]["cancelled_at"] is None and a["after_value"]["cancelled_at"] is not None


# @trace FR-QUAL-01
@pytest.mark.parametrize("role", ["FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"])
def test_cancel_and_patch_denied_roles_are_403(role, cancel_q, patch_q, one, rows):
    _, _, q = one
    assert cancel_q(q["quality_test_id"], {"reason": "x"}, role=role).status_code == 403
    assert patch_q(q["quality_test_id"], {"moisture_percent": 10, "reason": "x"}, role=role).status_code == 403
    (row,) = rows("SELECT cancelled_at, moisture_percent FROM quality_test WHERE quality_test_id=%s",
                  (q["quality_test_id"],))
    assert row["cancelled_at"] is None and row["moisture_percent"] == Decimal("20.5")


# @trace FR-QUAL-01
def test_cancel_and_patch_other_farm_unknown_and_malformed_ids(cancel_q, patch_q, one, world):
    _, _, q = one
    assert cancel_q(q["quality_test_id"], {"reason": "x"}, headers=world["h_b"]).status_code == 403
    assert patch_q(q["quality_test_id"], {"moisture_percent": 1, "reason": "x"}, headers=world["h_b"]).status_code == 403
    assert cancel_q(NOBODY, {"reason": "x"}).status_code == 403  # same answer as another farm's id
    assert cancel_q("not-a-uuid", {"reason": "x"}).status_code == 404
    assert patch_q("not-a-uuid", {"moisture_percent": 1, "reason": "x"}).status_code == 404


# @trace FR-QUAL-01
def test_closed_month_blocks_cancel_before_the_state_check(cancel_q, one, lock_month):
    _, _, q = one
    assert cancel_q(q["quality_test_id"], {"reason": "1차"}).status_code == 200
    lock_month("2027-05")
    r = cancel_q(q["quality_test_id"], {"reason": "2차"})  # would be INVALID_STATE_TRANSITION without the lock
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text


# ---- patch ---------------------------------------------------------------------------------------------------------

# @trace FR-QUAL-01, FR-QUAL-02
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER"])
def test_patch_measured_values_with_audit(role, patch_q, one, world, rows):
    _, _, q = one
    r = patch_q(q["quality_test_id"], {"moisture_percent": 14.0, "whole_grain_rate": 90.5, "reason": "재측정"}, role=role)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["moisture_percent"] == 14.0 and j["whole_grain_rate"] == 90.5 and j["defect_rate"] == 3.5  # untouched
    (a,) = _audit(rows, q["quality_test_id"], "UPDATE")
    assert a["reason"] == "재측정" and a["actor_role"] == role
    assert a["before_value"]["moisture_percent"] == 20.5 and a["after_value"]["moisture_percent"] == 14.0
    assert str(a["performed_by"]) == str(world["users"][role]["app_user_id"])


# @trace FR-QUAL-01
def test_patch_can_clear_an_optional_rate_but_not_a_required_value(patch_q, one):
    _, _, q = one
    r = patch_q(q["quality_test_id"], {"defect_rate": None, "reason": "측정 불가"})
    assert r.status_code == 200 and r.json()["defect_rate"] is None
    for name in ("test_date", "moisture_percent"):
        r = patch_q(q["quality_test_id"], {name: None, "reason": "x"})
        assert r.status_code == 400 and name in field_errors(r), r.text


# @trace FR-QUAL-01
@pytest.mark.parametrize("body", [{}, {"reason": ""}, {"reason": "  "}])
def test_patch_needs_a_reason(body, patch_q, one, rows):
    _, _, q = one
    r = patch_q(q["quality_test_id"], {"moisture_percent": 10, **body})
    assert r.status_code == 400 and "reason" in field_errors(r), r.text
    assert _audit(rows, q["quality_test_id"], "UPDATE") == []


# @trace FR-QUAL-01
@pytest.mark.parametrize(
    ("over", "bad"),
    [({"moisture_percent": 101}, "moisture_percent"), ({"defect_rate": -1}, "defect_rate"),
     ({"marketable_rate": "x"}, "marketable_rate"), ({"whole_grain_rate": 100.1}, "whole_grain_rate"),
     ({"test_date": "2027-02-30"}, "test_date"), ({"harvest_log_id": NOBODY}, "harvest_log_id"),
     ({"crop_cycle_id": "2027-A-B-C-D-0001"}, "crop_cycle_id"), ({"graded_by": NOBODY}, "graded_by"),
     ({"inspection_org": "x"}, "inspection_org")],
)
def test_patch_violations_are_400(over, bad, patch_q, one):
    _, _, q = one
    r = patch_q(q["quality_test_id"], {"reason": "x", **over})
    assert r.status_code == 400 and bad in field_errors(r), r.text


# @trace FR-QUAL-01, FR-QUAL-02
@pytest.mark.parametrize("field", ["official_grade_detail_id", "buyer_grade_detail_id"])
def test_patch_with_a_grade_field_is_422_and_changes_nothing(field, patch_q, one, grades, rows):
    _, _, q = one
    r = patch_q(q["quality_test_id"], {"moisture_percent": 10, field: grades["GRADE1"], "reason": "등급 직접 변경"})
    assert r.status_code == 422, r.text
    (row,) = rows("SELECT moisture_percent, official_grade_detail_id, buyer_grade_detail_id FROM quality_test "
                  "WHERE quality_test_id=%s", (q["quality_test_id"],))
    assert row["moisture_percent"] == Decimal("20.5") and row[field] is None
    assert _audit(rows, q["quality_test_id"], "UPDATE") == []
    h = rows("SELECT count(*) AS n FROM quality_test_history WHERE quality_test_id=%s", (q["quality_test_id"],))
    assert h[0]["n"] == 0, "the grade-change history is written only by the change-request flow (WO-406)"


# @trace FR-QUAL-01
def test_patch_without_any_change_is_400(patch_q, one):
    _, _, q = one
    r = patch_q(q["quality_test_id"], {"moisture_percent": 20.5, "reason": "같은 값"})
    assert r.status_code == 400, r.text
    assert patch_q(q["quality_test_id"], {"reason": "값 없음"}).status_code == 400


# @trace FR-QUAL-01
def test_patch_optimistic_lock_when_expected_updated_at_is_sent(patch_q, one):
    _, _, q = one
    ok = patch_q(q["quality_test_id"], {"moisture_percent": 12, "reason": "a", "expected_updated_at": q["updated_at"]})
    assert ok.status_code == 200, ok.text
    stale = patch_q(q["quality_test_id"], {"moisture_percent": 13, "reason": "b", "expected_updated_at": q["updated_at"]})
    assert stale.status_code == 409 and stale.json()["error_code"] == "CONCURRENT_UPDATE", stale.text
    fresh = patch_q(q["quality_test_id"], {"moisture_percent": 13, "reason": "b",
                                           "expected_updated_at": ok.json()["updated_at"]})
    assert fresh.status_code == 200, fresh.text


# @trace FR-QUAL-01
def test_patch_cancelled_row_is_409(patch_q, cancel_q, one):
    _, _, q = one
    assert cancel_q(q["quality_test_id"], {"reason": "x"}).status_code == 200
    r = patch_q(q["quality_test_id"], {"moisture_percent": 1, "reason": "x"})
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text


# @trace FR-QUAL-01
def test_patch_closed_month_old_or_new_date_is_409_closed_period(patch_q, one, lock_month):
    _, _, q = one
    lock_month("2027-06")
    r = patch_q(q["quality_test_id"], {"test_date": "2027-06-02", "reason": "x"})  # moving INTO a closed month
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    lock_month("2027-05")
    r2 = patch_q(q["quality_test_id"], {"moisture_percent": 11, "reason": "x"})  # test_date is in the closed month
    assert r2.status_code == 409 and r2.json()["error_code"] == "CLOSED_PERIOD", r2.text


# @trace FR-QUAL-01
def test_cancel_and_patch_do_not_touch_the_harvest(cancel_q, one, rows):
    _, h, q = one
    before = rows("SELECT * FROM harvest_log WHERE harvest_log_id=%s", (h["harvest_log_id"],))[0]
    cancel_q(q["quality_test_id"], {"reason": "x"})
    after = rows("SELECT * FROM harvest_log WHERE harvest_log_id=%s", (h["harvest_log_id"],))[0]
    assert before == after
