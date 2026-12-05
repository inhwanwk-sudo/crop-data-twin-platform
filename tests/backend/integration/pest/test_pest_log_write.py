"""Pest / disease occurrence logs: register, correct, cancel (FR-PEST-01; API spec Extended v1.10 section 2, DOM-11;
ADR-0048, 0054, 0056, 0057, 0156 #8, 0168, 0178 #1).

@trace FR-PEST-01
"""
from __future__ import annotations

import pytest
from pest_tcmark import (
    DENIED_WRITE,
    NOBODY,
    WRITE_ROLES,
    field_errors,
    tc,
)

REQUIRED = ("crop_cycle_id", "pest_detail_id", "occurred_date", "severity_level")


def _count(rows) -> int:
    return rows("SELECT count(*) AS n FROM pest_disease_log")[0]["n"]


# ---- create ----------------------------------------------------------------------------------------------------------

# @trace FR-PEST-01
@tc("TC-FR-PEST-01-01-IT")
@pytest.mark.parametrize("role", WRITE_ROLES)
def test_create_by_roles_with_pest_disease_create(tc, role, scene, good, post_p, rows, world, code):
    cycle = scene()
    r = post_p(good(cycle), role=role)
    assert r.status_code == 201, r.text
    j = r.json()
    assert j["crop_cycle_id"] == cycle["crop_cycle_id"] and j["occurred_date"] == "2027-05-10"
    assert j["severity_level"] == "MEDIUM" and j["damaged_area_m2"] == 500 and j["action_taken"] == "약제 살포"
    assert j["pest_detail_id"] == code("BLAST") and j["pest_detail_code"] == "BLAST"
    assert j["pest_category_code"] == "DISEASE" and j["photos"] == [] and j["ai_response_id"] is None
    assert j["ai_advice"] is None and j["cancelled_at"] is None
    (row,) = rows("SELECT * FROM pest_disease_log WHERE pest_log_id = %s", (j["pest_log_id"],))
    assert str(row["field_id"]) == str(cycle["field_id"])  # field_id omitted: filled from the cycle [INFERENCE]
    assert str(row["created_by"]) == str(world["users"][role]["app_user_id"])
    audit = rows("SELECT * FROM audit_log WHERE entity_type = 'pest_disease_log' AND entity_id = %s",
                 (j["pest_log_id"],))
    assert len(audit) == 1 and audit[0]["action_type"] == "CREATE" and audit[0]["actor_role"] == role


# @trace FR-PEST-01
@tc("TC-FR-PEST-01-02-IT")
@pytest.mark.parametrize("name", REQUIRED)
def test_missing_required_field_is_400(tc, name, scene, good, post_p, rows):
    n = _count(rows)
    r = post_p(good(scene(), **{name: "__omit__"}))
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert name in field_errors(r)
    assert _count(rows) == n


# @trace FR-PEST-01
@tc("TC-FR-PEST-01-02-IT")
@pytest.mark.parametrize(
    ("over", "bad"),
    [({"crop_cycle_id": "not-a-uuid"}, "crop_cycle_id"), ({"pest_detail_id": "not-a-uuid"}, "pest_detail_id"),
     ({"pest_detail_id": 5}, "pest_detail_id"), ({"occurred_date": "2027-13-40"}, "occurred_date"),
     ({"occurred_date": "10/05/2027"}, "occurred_date"), ({"occurred_date": 20270510}, "occurred_date"),
     ({"occurred_date": "1999-01-01"}, "occurred_date"),
     ({"severity_level": "테스트"}, "severity_level"), ({"severity_level": "low"}, "severity_level"),
     ({"severity_level": ""}, "severity_level"), ({"severity_level": None}, "severity_level"),
     ({"damaged_area_m2": -1}, "damaged_area_m2"), ({"damaged_area_m2": "abc"}, "damaged_area_m2"),
     ({"damaged_area_m2": True}, "damaged_area_m2"), ({"damaged_area_m2": 10 ** 12}, "damaged_area_m2"),
     ({"action_taken": 7}, "action_taken"), ({"action_taken": "x" * 2001}, "action_taken"),
     ({"field_id": "x"}, "field_id"), ({"work_log_id": "x"}, "work_log_id"),
     ({"ai_response_id": NOBODY}, "ai_response_id"), ({"created_by": NOBODY}, "created_by"),
     ({"cancelled_at": "2027-05-10"}, "cancelled_at")],
)
def test_format_and_range_violations_are_400(tc, over, bad, scene, good, post_p, rows):
    n = _count(rows)
    r = post_p(good(scene(), **over))
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert bad in field_errors(r)
    assert _count(rows) == n


def test_optional_fields_may_be_left_out_and_area_zero_is_allowed(scene, good, post_p):
    r = post_p(good(scene(), damaged_area_m2="__omit__", action_taken="__omit__"))
    assert r.status_code == 201 and r.json()["damaged_area_m2"] is None and r.json()["action_taken"] is None
    zero = post_p(good(scene(), damaged_area_m2=0))
    assert zero.status_code == 201 and zero.json()["damaged_area_m2"] == 0


def test_severity_levels_low_medium_high_are_accepted(scene, good, post_p):
    for level in ("LOW", "MEDIUM", "HIGH"):
        assert post_p(good(scene(), severity_level=level)).json()["severity_level"] == level


# @trace FR-PEST-01
@tc("TC-FR-PEST-01-09-IT")
@pytest.mark.parametrize("role", DENIED_WRITE)
def test_roles_without_pest_disease_create_are_403(tc, role, scene, good, post_p, rows):
    n = _count(rows)
    r = post_p(good(scene()), role=role)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    assert _count(rows) == n


# @trace FR-PEST-01
@tc("TC-FR-PEST-01-09-IT")
def test_other_farm_no_membership_or_unassigned_worker_is_403(tc, scene, mk_cycle, good, post_p, world, rows):
    n = _count(rows)
    cycle = scene()
    assert post_p(good(cycle), headers=world["h_b"]).status_code == 403  # another farm's owner
    assert post_p(good(cycle), headers=world["h_lonely"]).status_code == 403  # no membership anywhere
    assert post_p(good(cycle), headers=world["h_fw_b"]).status_code == 403
    assert post_p(good(cycle), headers=world["h_fw2"]).status_code == 403  # worker of the farm, not assigned
    assert post_p(good(cycle), farm_query=str(world["fid_b"])).status_code == 403  # a farm that is not the cycle's
    other = mk_cycle(farm="B")
    assert post_p(good(other)).status_code == 403  # the owner of A writing into farm B's cycle
    assert post_p(good(cycle, crop_cycle_id="2027-X-Y-Z-W-0001")).status_code == 403  # unknown cycle: same 403
    assert _count(rows) == n


# @trace FR-PEST-01
@tc("TC-FR-PEST-01-13-IT")
def test_accept_register_with_all_attributes_and_a_photo(tc, scene, good, post_p, add_photo, get_p, code):
    cycle = scene()
    r = post_p(good(cycle, pest_detail_id=code("PLANTHOPPER"), severity_level="MEDIUM", damaged_area_m2=500))
    assert r.status_code == 201, r.text
    pid = r.json()["pest_log_id"]
    p = add_photo(pid, channel="MOBILE", description="멸구 군집")
    assert p.status_code == 201, p.text
    detail = get_p(f"/{pid}").json()
    assert detail["pest_detail_code"] == "PLANTHOPPER" and detail["pest_category_code"] == "PEST"
    assert len(detail["photos"]) == 1 and detail["photos"][0]["file_id"] == p.json()["file_id"]
    bad = post_p(good(cycle, severity_level="CRITICAL"))
    assert bad.status_code == 400 and "severity_level" in field_errors(bad)


def test_field_id_must_be_the_cycles_field_and_can_be_given(scene, mk_cycle, good, post_p, rf, world):
    cycle = scene()
    ok = post_p(good(cycle, field_id=str(cycle["field_id"])))
    assert ok.status_code == 201 and ok.json()["field_id"] == str(cycle["field_id"])
    other_field = rf.insert("field", farm_business_id=world["fid"])
    r = post_p(good(cycle, field_id=str(other_field["field_id"])))
    assert r.status_code == 422 and r.json()["error_code"] == "UNPROCESSABLE" and "field_id" in field_errors(r)


# ---- pest classification code (FR-PEST-04 use; ADR-0048) --------------------------------------------------------------

@pytest.mark.parametrize("detail", ["BLAST", "SHEATH", "GRAIN", "BLIGHT", "ETC_DISEASE", "PLANTHOPPER", "LEAFROLLER",
                                    "STEMBORER", "ETC_PEST"])
def test_every_seeded_detail_code_is_accepted(detail, scene, good, post_p, code):
    r = post_p(good(scene(), pest_detail_id=code(detail)))
    assert r.status_code == 201 and r.json()["pest_detail_code"] == detail


def test_a_code_of_another_category_or_the_major_class_is_422(scene, good, post_p, rows, code):
    other = rows("SELECT d.detail_id FROM code_detail d JOIN code_category c USING (category_id) "
                 "WHERE c.category_group = 'DISASTER_TYPE' LIMIT 1")[0]["detail_id"]
    n = _count(rows)
    for value in (str(other), code("DISEASE"), code("PEST"), NOBODY):
        r = post_p(good(scene(), pest_detail_id=value))
        assert r.status_code == 422 and r.json()["error_code"] == "UNPROCESSABLE", (value, r.text)
        assert "pest_detail_id" in field_errors(r)
    assert _count(rows) == n


def test_an_inactive_or_deprecated_code_is_422_and_a_draft_candidate_is_accepted(
    scene, good, post_p, rows, code, admin
):
    blast = code("ETC_PEST")
    rows("UPDATE code_detail SET review_status = 'DEPRECATED' WHERE detail_id = %s", (blast,))
    try:
        assert post_p(good(scene(), pest_detail_id=blast)).status_code == 422
    finally:
        rows("UPDATE code_detail SET review_status = 'APPROVED' WHERE detail_id = %s", (blast,))
    rows("UPDATE code_detail SET is_active = FALSE WHERE detail_id = %s", (blast,))
    try:
        assert post_p(good(scene(), pest_detail_id=blast)).status_code == 422
    finally:
        rows("UPDATE code_detail SET is_active = TRUE WHERE detail_id = %s", (blast,))
    rows("UPDATE code_detail SET review_status = 'DRAFT' WHERE detail_id = %s", (blast,))
    try:
        assert post_p(good(scene(), pest_detail_id=blast)).status_code == 201  # a candidate code is still usable
    finally:
        rows("UPDATE code_detail SET review_status = 'APPROVED' WHERE detail_id = %s", (blast,))


# ---- link to a control work log (work_log_id) -----------------------------------------------------------------------

def test_work_log_link_must_be_a_live_log_of_the_same_cycle(scene, mk_cycle, good, post_p, rf, world):
    cycle = scene()
    other = mk_cycle()
    mine = rf.insert("work_log", crop_cycle_id=cycle["crop_cycle_id"])
    theirs = rf.insert("work_log", crop_cycle_id=other["crop_cycle_id"])
    ok = post_p(good(cycle, work_log_id=str(mine["work_log_id"])))
    assert ok.status_code == 201 and ok.json()["work_log_id"] == str(mine["work_log_id"])
    other_cycle = post_p(good(cycle, work_log_id=str(theirs["work_log_id"])))
    assert other_cycle.status_code == 422 and "work_log_id" in field_errors(other_cycle)
    unknown = post_p(good(cycle, work_log_id=NOBODY))
    assert unknown.status_code == 400 and "work_log_id" in field_errors(unknown)
    foreign_field = rf.insert("field", farm_business_id=world["fid_b"])
    foreign_cycle = rf.insert("crop_cycle", farm_business_id=world["fid_b"], field_id=foreign_field["field_id"])
    foreign = rf.insert("work_log", crop_cycle_id=foreign_cycle["crop_cycle_id"])
    leak = post_p(good(cycle, work_log_id=str(foreign["work_log_id"])))
    assert leak.status_code == 400 and "work_log_id" in field_errors(leak)  # same answer as an unknown id
    cancelled = rf.insert("work_log", crop_cycle_id=cycle["crop_cycle_id"],
                          cancelled_at="2027-05-01T00:00:00Z", cancel_reason="t")
    c = post_p(good(cycle, work_log_id=str(cancelled["work_log_id"])))
    assert c.status_code == 409 and c.json()["error_code"] == "INVALID_STATE_TRANSITION"


# ---- close period (ADR-0178 #1: before every other check) ----------------------------------------------------------------

def test_closed_month_blocks_create_before_the_code_check(scene, good, post_p, lock_month, rows):
    lock_month("2027-05")
    n = _count(rows)
    r = post_p(good(scene(), pest_detail_id=NOBODY))  # the code is wrong too: the lock is reported first
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    assert _count(rows) == n
    assert post_p(good(scene(), occurred_date="2027-06-01")).status_code == 201  # another month stays open


def test_closed_season_blocks_create(scene, good, post_p, lock_season):
    cycle = scene()
    lock_season(cycle)
    r = post_p(good(cycle))
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"


# ---- correction (PATCH; ADR-0054 pattern B) --------------------------------------------------------------------------------

def test_patch_changes_values_with_reason_and_audit_before_after(scene, mk_log, patch_p, rows, code):
    log = mk_log(scene())
    r = patch_p(log["pest_log_id"], {"severity_level": "HIGH", "damaged_area_m2": 800, "action_taken": "재방제",
                                     "pest_detail_id": code("SHEATH"), "occurred_date": "2027-05-12",
                                     "reason": "현장 재확인"})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["severity_level"] == "HIGH" and j["damaged_area_m2"] == 800 and j["pest_detail_code"] == "SHEATH"
    assert j["occurred_date"] == "2027-05-12" and j["action_taken"] == "재방제"
    audit = rows("SELECT * FROM audit_log WHERE entity_type = 'pest_disease_log' AND entity_id = %s "
                 "AND action_type = 'UPDATE'", (log["pest_log_id"],))
    assert len(audit) == 1 and audit[0]["reason"] == "현장 재확인" and audit[0]["actor_role"] == "FARM_OWNER"
    assert audit[0]["before_value"]["severity_level"] == "MEDIUM" and audit[0]["after_value"]["severity_level"] == "HIGH"


def test_patch_is_partial_and_an_omitted_field_is_unchanged(scene, mk_log, patch_p):
    log = mk_log(scene())
    r = patch_p(log["pest_log_id"], {"action_taken": "추가 방제", "reason": "기록 보완"})
    assert r.status_code == 200 and r.json()["action_taken"] == "추가 방제"
    assert r.json()["severity_level"] == "MEDIUM" and r.json()["damaged_area_m2"] == 500
    cleared = patch_p(log["pest_log_id"], {"damaged_area_m2": None, "action_taken": None, "reason": "삭제"})
    assert cleared.status_code == 200 and cleared.json()["damaged_area_m2"] is None
    assert cleared.json()["action_taken"] is None


@pytest.mark.parametrize(
    ("body", "bad"),
    [({"reason": ""}, "reason"), ({"severity_level": "HIGH"}, "reason"), ({"severity_level": "HIGH", "reason": "  "}, "reason"),
     ({"crop_cycle_id": "2027-X-Y-Z-W-0001", "reason": "r"}, "crop_cycle_id"),  # a cycle is never moved
     ({"severity_level": None, "reason": "r"}, "severity_level"), ({"pest_detail_id": None, "reason": "r"}, "pest_detail_id"),
     ({"occurred_date": None, "reason": "r"}, "occurred_date"), ({"field_id": None, "reason": "r"}, "field_id"),
     ({"severity_level": "NONE", "reason": "r"}, "severity_level"), ({"occurred_date": "x", "reason": "r"}, "occurred_date"),
     ({"damaged_area_m2": -5, "reason": "r"}, "damaged_area_m2"), ({"ai_response_id": NOBODY, "reason": "r"}, "ai_response_id"),
     ({"pest_log_id": NOBODY, "reason": "r"}, "pest_log_id"), ({"reason": "r"}, None), ({"severity_level": "MEDIUM", "reason": "r"}, None)],
)
def test_patch_validation_is_400_and_changes_nothing(body, bad, scene, mk_log, patch_p, rows):
    log = mk_log(scene())
    before = rows("SELECT * FROM pest_disease_log WHERE pest_log_id = %s", (log["pest_log_id"],))[0]
    r = patch_p(log["pest_log_id"], body)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    if bad:
        assert bad in field_errors(r)
    assert rows("SELECT * FROM pest_disease_log WHERE pest_log_id = %s", (log["pest_log_id"],))[0] == before
    assert rows("SELECT 1 FROM audit_log WHERE entity_id = %s AND action_type = 'UPDATE'", (log["pest_log_id"],)) == []


def test_patch_code_and_field_and_work_log_rules(scene, mk_log, patch_p, code, rf, mk_cycle, world):
    cycle = scene()
    log = mk_log(cycle)
    pid = log["pest_log_id"]
    r = patch_p(pid, {"pest_detail_id": code("DISEASE"), "reason": "r"})
    assert r.status_code == 422 and "pest_detail_id" in field_errors(r)
    other_field = rf.insert("field", farm_business_id=world["fid"])
    assert patch_p(pid, {"field_id": str(other_field["field_id"]), "reason": "r"}).status_code == 422
    other = mk_cycle()
    wl = rf.insert("work_log", crop_cycle_id=other["crop_cycle_id"])
    assert patch_p(pid, {"work_log_id": str(wl["work_log_id"]), "reason": "r"}).status_code == 422
    mine = rf.insert("work_log", crop_cycle_id=cycle["crop_cycle_id"])
    linked = patch_p(pid, {"work_log_id": str(mine["work_log_id"]), "reason": "방제 작업 연결"})
    assert linked.status_code == 200 and linked.json()["work_log_id"] == str(mine["work_log_id"])
    unlinked = patch_p(pid, {"work_log_id": None, "reason": "연결 해제"})
    assert unlinked.status_code == 200 and unlinked.json()["work_log_id"] is None


def test_patch_optimistic_lock_when_expected_updated_at_is_sent(scene, mk_log, patch_p, get_p):
    log = mk_log(scene())
    pid = log["pest_log_id"]
    stale = log["updated_at"]
    assert patch_p(pid, {"severity_level": "LOW", "reason": "r", "expected_updated_at": stale}).status_code == 200
    r = patch_p(pid, {"severity_level": "HIGH", "reason": "r", "expected_updated_at": stale})
    assert r.status_code == 409 and r.json()["error_code"] == "CONCURRENT_UPDATE"
    assert get_p(f"/{pid}").json()["severity_level"] == "LOW"


def test_patch_roles_and_scope(scene, mk_log, patch_p, world):
    cycle = scene()
    log = mk_log(cycle)
    pid = log["pest_log_id"]
    body = {"severity_level": "LOW", "reason": "r"}
    for role in DENIED_WRITE:
        assert patch_p(pid, body, role=role).status_code == 403, role
    assert patch_p(pid, body, headers=world["h_b"]).status_code == 403
    assert patch_p(pid, body, headers=world["h_lonely"]).status_code == 403
    assert patch_p(pid, body, headers=world["h_fw2"]).status_code == 403
    assert patch_p(pid, body, farm_query=str(world["fid_b"])).status_code == 403
    assert patch_p("not-a-uuid", body).status_code == 404
    assert patch_p(NOBODY, body).status_code == 403  # an unknown id looks like another account's id
    assert patch_p(pid, body, role="FARM_MANAGER").status_code == 200  # a manager corrects the owner's record


def test_field_worker_corrects_only_their_own_record(scene, mk_log, patch_p, cancel_p, add_photo, world):
    cycle = scene()
    own = mk_log(cycle, role="FIELD_WORKER")
    owners = mk_log(cycle, role="FARM_OWNER")
    body = {"severity_level": "LOW", "reason": "r"}
    assert patch_p(own["pest_log_id"], body, role="FIELD_WORKER").status_code == 200
    assert add_photo(own["pest_log_id"], role="FIELD_WORKER").status_code == 201
    assert patch_p(owners["pest_log_id"], body, role="FIELD_WORKER").status_code == 403
    assert cancel_p(owners["pest_log_id"], {"reason": "r"}, role="FIELD_WORKER").status_code == 403
    assert add_photo(owners["pest_log_id"], role="FIELD_WORKER").status_code == 403
    assert cancel_p(own["pest_log_id"], {"reason": "내 기록"}, role="FIELD_WORKER").status_code == 200


def test_patch_of_a_cancelled_log_is_409_and_the_close_check_comes_first(scene, mk_log, patch_p, cancel_p, lock_month):
    cycle = scene()
    log = mk_log(cycle)
    pid = log["pest_log_id"]
    assert cancel_p(pid, {"reason": "오기록"}).status_code == 200
    r = patch_p(pid, {"severity_level": "LOW", "reason": "r"})
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    lock_month("2027-05")
    closed = patch_p(pid, {"severity_level": "LOW", "reason": "r"})
    assert closed.status_code == 409 and closed.json()["error_code"] == "CLOSED_PERIOD"  # also on the cancelled log


def test_patch_into_or_out_of_a_closed_month_is_409(scene, mk_log, patch_p, lock_month):
    log = mk_log(scene())
    lock_month("2027-06")
    r = patch_p(log["pest_log_id"], {"occurred_date": "2027-06-03", "reason": "r"})  # moving into a closed month
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"
    lock_month("2027-05")
    out = patch_p(log["pest_log_id"], {"severity_level": "LOW", "reason": "r"})  # the record itself sits in one
    assert out.status_code == 409 and out.json()["error_code"] == "CLOSED_PERIOD"


# ---- cancel (ADR-0057 pattern: cancelled_at columns) -------------------------------------------------------------------------

# @trace FR-PEST-01
@tc("TC-FR-PEST-01-03-IT")
@pytest.mark.parametrize("role", WRITE_ROLES)
def test_cancel_by_roles_with_pest_disease_create(tc, role, scene, mk_log, cancel_p, rows, world):
    log = mk_log(scene(), role=role)
    r = cancel_p(log["pest_log_id"], {"reason": "테스트 사유"}, role=role)
    assert r.status_code == 200, r.text
    assert r.json()["cancelled_at"] is not None and r.json()["cancel_reason"] == "테스트 사유"
    (row,) = rows("SELECT * FROM pest_disease_log WHERE pest_log_id = %s", (log["pest_log_id"],))
    assert row["cancelled_at"] is not None and str(row["cancelled_by"]) == str(world["users"][role]["app_user_id"])


# @trace FR-PEST-01
@tc("TC-FR-PEST-01-04-IT")
@pytest.mark.parametrize("body", [{}, {"reason": ""}, {"reason": "   "}, {"reason": None}, {"reason": 5}, {"memo": "x"}])
def test_cancel_reason_violations_are_400(tc, body, scene, mk_log, cancel_p, rows):
    log = mk_log(scene())
    r = cancel_p(log["pest_log_id"], body)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert "reason" in field_errors(r) or "memo" in field_errors(r)
    (row,) = rows("SELECT cancelled_at FROM pest_disease_log WHERE pest_log_id = %s", (log["pest_log_id"],))
    assert row["cancelled_at"] is None


# @trace FR-PEST-01
@tc("TC-FR-PEST-01-05-IT")
def test_second_cancel_is_409_invalid_state_transition(tc, scene, mk_log, cancel_p, rows):
    log = mk_log(scene())
    pid = log["pest_log_id"]
    assert cancel_p(pid, {"reason": "오기록"}).status_code == 200
    first = rows("SELECT cancelled_at, cancel_reason FROM pest_disease_log WHERE pest_log_id = %s", (pid,))[0]
    again = cancel_p(pid, {"reason": "다시"})
    assert again.status_code == 409 and again.json()["error_code"] == "INVALID_STATE_TRANSITION", again.text
    assert rows("SELECT cancelled_at, cancel_reason FROM pest_disease_log WHERE pest_log_id = %s", (pid,))[0] == first
    assert rows("SELECT count(*) AS n FROM audit_log WHERE entity_id = %s AND action_type = 'CANCEL'",
                (pid,))[0]["n"] == 1


# @trace FR-PEST-01
@tc("TC-FR-PEST-01-06-IT")
def test_cancel_audit_row_has_actor_role_reason_before_after(tc, scene, mk_log, cancel_p, rows, world):
    log = mk_log(scene())
    pid = log["pest_log_id"]
    assert cancel_p(pid, {}).status_code == 400
    assert rows("SELECT 1 FROM audit_log WHERE entity_id = %s AND action_type = 'CANCEL'", (pid,)) == []
    assert cancel_p(pid, {"reason": "잘못 입력"}, role="FARM_MANAGER").status_code == 200
    (a,) = rows("SELECT * FROM audit_log WHERE entity_id = %s AND action_type = 'CANCEL'", (pid,))
    assert a["entity_type"] == "pest_disease_log" and a["reason"] == "잘못 입력" and a["actor_role"] == "FARM_MANAGER"
    assert str(a["performed_by"]) == str(world["users"]["FARM_MANAGER"]["app_user_id"])
    assert a["before_value"]["cancelled_at"] is None and a["after_value"]["cancelled_at"] is not None


# @trace FR-PEST-01
@tc("TC-FR-PEST-01-14-IT")
def test_accept_cancel_is_not_a_delete(tc, scene, mk_log, cancel_p, get_p, add_photo, rows):
    cycle = scene()
    keep = mk_log(cycle)
    gone = mk_log(cycle)
    add_photo(gone["pest_log_id"])
    assert cancel_p(gone["pest_log_id"], {}).status_code == 400  # no reason: refused
    assert cancel_p(gone["pest_log_id"], {"reason": "중복 입력"}).status_code == 200
    ids = [i["pest_log_id"] for i in get_p("", {"crop_cycle_id": cycle["crop_cycle_id"]}).json()["items"]]
    assert ids == [keep["pest_log_id"]]  # out of the lists and so out of every aggregate
    shown = get_p("", {"crop_cycle_id": cycle["crop_cycle_id"], "include_cancelled": "true"}).json()["items"]
    assert {i["pest_log_id"] for i in shown} == {keep["pest_log_id"], gone["pest_log_id"]}
    assert get_p(f"/{gone['pest_log_id']}").json()["cancelled_at"] is not None  # still readable
    assert rows("SELECT count(*) AS n FROM pest_disease_log WHERE pest_log_id = %s", (gone["pest_log_id"],))[0]["n"] == 1
    assert rows("SELECT count(*) AS n FROM observation_photo WHERE pest_log_id = %s", (gone["pest_log_id"],))[0]["n"] == 1


def test_cancel_keeps_the_linked_ai_response_as_history(scene, mk_log, cancel_p, rows, rf):
    log = mk_log(scene())
    pid = log["pest_log_id"]
    resp = rf.insert("ai_response_log", feature_code="PEST_ADVICE")
    rows("UPDATE pest_disease_log SET ai_response_id = %s WHERE pest_log_id = %s", (resp["response_id"], pid))
    r = cancel_p(pid, {"reason": "오기록"})
    assert r.status_code == 200 and r.json()["ai_response_id"] == str(resp["response_id"])
    assert rows("SELECT count(*) AS n FROM ai_response_log WHERE response_id = %s", (resp["response_id"],))[0]["n"] == 1


def test_cancel_roles_scope_and_close_month(scene, mk_log, cancel_p, world, lock_month):
    log = mk_log(scene())
    pid = log["pest_log_id"]
    for role in DENIED_WRITE:
        assert cancel_p(pid, {"reason": "r"}, role=role).status_code == 403, role
    assert cancel_p(pid, {"reason": "r"}, headers=world["h_b"]).status_code == 403
    assert cancel_p("not-a-uuid", {"reason": "r"}).status_code == 404
    assert cancel_p(NOBODY, {"reason": "r"}).status_code == 403
    lock_month("2027-05")
    r = cancel_p(pid, {"reason": "r"})
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"
    assert "재오픈" in r.json()["message"]


# ---- offline: online only (ADR-0065; API spec Extended section 0) -----------------------------------------------------------------

def test_pest_logs_are_not_accepted_by_the_offline_sync_endpoint(client, world, scene, good, rows):
    n = _count(rows)
    cycle = scene()
    body = {"pest_logs": [good(cycle)]}
    r = client.post("/api/v1/work-logs/sync", json=body, headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 400, r.text  # sync knows work logs only; the unknown top-level key is refused
    item = {"items": [{**good(cycle), "type": "PEST_LOG", "client_temp_id": "t-1"}]}
    r2 = client.post("/api/v1/work-logs/sync", json=item, headers=world["h"]["FARM_OWNER"])
    assert r2.status_code in (200, 400)
    if r2.status_code == 200:
        assert r2.json()["summary"]["synced"] == 0
    assert _count(rows) == n
