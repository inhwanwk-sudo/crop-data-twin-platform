"""POST / PATCH / cancel of disaster logs (WO-404; FR-DISASTER-01: ADR-0038, ADR-0054, ADR-0056, ADR-0104, ADR-0156 #7,
ADR-0176 section 2).

The create is multipart (``evidence_photos[]`` is a file list, 1..5 photos): form values are text, so the validation
cases send text and read the standard 400 body.
"""
from __future__ import annotations

import pytest
from disaster_tcmark import ADMIN_ROLES, LOGS, WRITE_ROLES, field_errors, tc


def _n(rows, table="disaster_log") -> int:
    return rows(f"SELECT count(*) AS n FROM {table}")[0]["n"]


# ---- POST /disaster-logs ------------------------------------------------------------------------------------------

@tc("TC-FR-DISASTER-01-05-IT")
@pytest.mark.parametrize("role", WRITE_ROLES)
def test_post_disaster_log_creates_row_photo_and_audit(tc, post_d, good, scene, rows, role):
    cycle = scene()
    r = post_d(good(cycle, field_id=str(cycle["field_id"])), role=role, photos=2)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["crop_cycle_id"] == cycle["crop_cycle_id"] and body["end_date"] is None
    assert body["is_ongoing"] is True and float(body["damaged_area_m2"]) == 1200.0
    assert len(body["evidence_photos"]) == 2 and all(p["file_id"] for p in body["evidence_photos"])
    assert all("file_url" not in p for p in body["evidence_photos"])  # the storage key never leaves
    row = rows("SELECT * FROM disaster_log WHERE disaster_log_id = %s", (body["disaster_log_id"],))[0]
    assert str(row["field_id"]) == str(cycle["field_id"]) and row["cancelled_at"] is None
    photos = rows("SELECT * FROM evidence_photo WHERE disaster_log_id = %s", (body["disaster_log_id"],))
    assert len(photos) == 2 and {p["upload_channel"] for p in photos} == {"MOBILE"}
    audit = rows("SELECT * FROM audit_log WHERE entity_type = 'disaster_log' AND entity_id = %s",
                 (body["disaster_log_id"],))
    assert len(audit) == 1 and audit[0]["action_type"] == "CREATE" and audit[0]["actor_role"] == role


@tc("TC-FR-DISASTER-01-06-IT")
@pytest.mark.parametrize(
    "mutate",
    [("del", "crop_cycle_id"), ("del", "disaster_detail_id"), ("del", "start_date"), ("del", "damaged_area_m2"),
     ("set", "crop_cycle_id", "not-a-uuid"), ("set", "disaster_detail_id", "not-a-uuid"),
     ("set", "start_date", "2027-13-45"), ("set", "start_date", "yesterday"), ("set", "damaged_area_m2", "abc"),
     ("set", "damaged_area_m2", "-1"), ("set", "end_date", "not-a-date"), ("set", "estimated_loss_amount", "-5"),
     ("set", "channel", "WEB"), ("set", "symptom_detail_id", "not-a-uuid"), ("set", "field_id", "not-a-uuid")],
)
def test_post_disaster_log_validation_400_and_no_change(tc, post_d, good, scene, rows, mutate):
    cycle = scene()
    over = {mutate[1]: "__omit__"} if mutate[0] == "del" else {mutate[1]: mutate[2]}
    n_log, n_photo = _n(rows), _n(rows, "evidence_photo")
    r = post_d(good(cycle, **over), photos=1)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert mutate[1] in field_errors(r), r.json()
    assert (_n(rows), _n(rows, "evidence_photo")) == (n_log, n_photo)


@tc("TC-FR-DISASTER-01-17-IT")
def test_ongoing_log_without_end_date_needs_area_and_one_to_five_photos(tc, post_d, good, scene, rows, get_d):
    cycle = scene()
    r = post_d(good(cycle), photos=1)  # no end_date: in progress
    assert r.status_code == 201 and r.json()["end_date"] is None and r.json()["is_ongoing"] is True
    assert post_d(good(cycle, damaged_area_m2="__omit__"), photos=1).status_code == 400  # area is mandatory
    n_log, n_photo = _n(rows), _n(rows, "evidence_photo")
    zero = post_d(good(cycle), photos=0)
    assert zero.status_code == 400 and "evidence_photos" in field_errors(zero)
    six = post_d(good(cycle), photos=6)
    assert six.status_code == 400 and "evidence_photos" in field_errors(six)
    assert (_n(rows), _n(rows, "evidence_photo")) == (n_log, n_photo)  # nothing was half-written
    for k in (1, 5):  # both ends of 1..5 are allowed
        ok = post_d(good(cycle), photos=k)
        assert ok.status_code == 201 and len(ok.json()["evidence_photos"]) == k
    assert len(get_d(f"/{r.json()['disaster_log_id']}").json()["evidence_photos"]) == 1


def test_end_date_before_start_is_422_and_same_day_is_allowed(post_d, good, scene, rows):
    cycle = scene()
    n = _n(rows)
    bad = post_d(good(cycle, end_date="2027-05-09"), photos=1)
    assert bad.status_code == 422 and "end_date" in field_errors(bad), bad.text
    assert _n(rows) == n
    same = post_d(good(cycle, end_date="2027-05-10"), photos=1)
    assert same.status_code == 201 and same.json()["is_ongoing"] is False
    later = post_d(good(cycle, end_date="2027-05-12"), photos=1)
    assert later.status_code == 201


@tc("TC-FR-DISASTER-01-18-IT")
@pytest.mark.parametrize("role", ADMIN_ROLES)
def test_loss_estimate_is_recorded_by_owner_and_manager(tc, post_d, good, scene, rows, role):
    cycle = scene()
    r = post_d(good(cycle, estimated_loss_amount="350000"), role=role, photos=1)
    assert r.status_code == 201, r.text
    assert float(r.json()["estimated_loss_amount"]) == 350000.0
    row = rows("SELECT estimated_loss_amount FROM disaster_log WHERE disaster_log_id = %s",
               (r.json()["disaster_log_id"],))[0]
    assert float(row["estimated_loss_amount"]) == 350000.0


@tc("TC-FR-DISASTER-01-18-IT")
def test_field_worker_sending_the_loss_estimate_is_403_and_never_sees_it(
    tc, post_d, good, scene, rows, get_d, mk_log, patch_d
):
    cycle = scene()
    n = _n(rows)
    r = post_d(good(cycle, estimated_loss_amount="1000"), role="FIELD_WORKER", photos=1)  # ADR-0176 #2, not 422
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    assert any(fe["field"] == "estimated_loss_amount" and fe["code"] == "money_not_allowed"
               for fe in r.json()["field_errors"])
    assert _n(rows) == n
    fw = mk_log(cycle, role="FIELD_WORKER")  # without the amount a field worker records normally
    assert "estimated_loss_amount" not in fw
    fm = mk_log(cycle, role="FARM_MANAGER", estimated_loss_amount="777")
    assert float(fm["estimated_loss_amount"]) == 777.0
    detail = get_d(f"/{fm['disaster_log_id']}", role="FIELD_WORKER")
    assert detail.status_code == 200 and "estimated_loss_amount" not in detail.json()
    listed = get_d("", params={"crop_cycle_id": cycle["crop_cycle_id"]}, role="FIELD_WORKER").json()["items"]
    assert listed and all("estimated_loss_amount" not in i for i in listed)
    # a field worker may not send the amount in a correction either, even to the log they wrote
    p = patch_d(fw["disaster_log_id"], {"estimated_loss_amount": 5, "reason": "금액"}, role="FIELD_WORKER")
    assert p.status_code == 403 and p.json()["error_code"] == "PERMISSION_DENIED"
    assert rows("SELECT estimated_loss_amount FROM disaster_log WHERE disaster_log_id = %s",
                (fw["disaster_log_id"],))[0]["estimated_loss_amount"] is None


@tc("TC-FR-DISASTER-01-19-IT")
def test_cause_and_symptom_are_recorded_apart(tc, post_d, good, scene, code, rows, get_d):
    cycle = scene()
    r = post_d(good(cycle, disaster_detail_id=code("TYPHOON"), symptom_detail_id=code("LODGING")), photos=1)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["disaster_detail_id"] == code("TYPHOON") and body["symptom_detail_id"] == code("LODGING")
    assert body["disaster_detail_name"] == "태풍" and body["symptom_detail_name"] == "도복"
    shown = get_d(f"/{body['disaster_log_id']}").json()
    assert shown["symptom_detail_id"] == code("LODGING") and shown["symptom_detail_name"] == "도복"
    n = _n(rows)
    wrong = post_d(good(cycle, symptom_detail_id=code("FLOOD")), photos=1)  # a WEATHER code is not a symptom
    assert wrong.status_code == 422 and "symptom_detail_id" in field_errors(wrong), wrong.text
    top = post_d(good(cycle, symptom_detail_id=code("GROWTH_DAMAGE")), photos=1)  # the group itself is no symptom either
    assert top.status_code == 422 and _n(rows) == n
    assert post_d(good(cycle), photos=1).json()["symptom_detail_id"] is None  # the symptom may be left out


def test_cause_must_be_a_selectable_disaster_detail(post_d, good, scene, code, rows):
    cycle = scene()
    n = _n(rows)
    group = post_d(good(cycle, disaster_detail_id=code("WEATHER")), photos=1)  # a group is not a cause
    assert group.status_code == 422 and "disaster_detail_id" in field_errors(group)
    other = rows("SELECT detail_id FROM code_detail d JOIN code_category c USING (category_id) "
                 "WHERE c.category_group = 'UNIT_TYPE' LIMIT 1")[0]["detail_id"]
    assert post_d(good(cycle, disaster_detail_id=str(other)), photos=1).status_code == 422
    unknown = post_d(good(cycle, disaster_detail_id="00000000-0000-4000-8000-000000000000"), photos=1)
    assert unknown.status_code == 400 and "disaster_detail_id" in field_errors(unknown)
    assert _n(rows) == n


def test_field_must_be_the_cycles_field(post_d, good, scene, rf, world, rows):
    cycle = scene()
    other = rf.insert("field", farm_business_id=world["fid"])
    n = _n(rows)
    r = post_d(good(cycle, field_id=str(other["field_id"])), photos=1)
    assert r.status_code == 422 and "field_id" in field_errors(r), r.text
    assert _n(rows) == n


def test_create_checks_account_scope_and_assignment(post_d, good, scene, mk_cycle, world, assign):
    cycle = scene()
    # a field worker of farm A without an assignment on this very cycle: 403 (ADR-0168)
    r = post_d(good(mk_cycle()), role="FIELD_WORKER", photos=1)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    # farm B's owner and a membership-less owner cannot reach farm A's cycle; an unknown cycle id is the same 403
    assert post_d(good(cycle), headers=world["h_b"], photos=1).status_code == 403
    assert post_d(good(cycle), headers=world["h_lonely"], photos=1).status_code == 403
    ghost = post_d(good(cycle, crop_cycle_id="2099-F99999-RICE-V99999-TRANSPLANT_GENERAL-0001"), photos=1)
    assert ghost.status_code == 403
    # a farm_business_id naming another account than the cycle's is 403
    assert post_d(good(cycle), farm_query=str(world["fid_b"]), photos=1).status_code == 403
    assert post_d(good(cycle), role="SALES_MANAGER", photos=1).status_code == 403
    assert post_d(good(cycle), role="CONSULTANT", photos=1).status_code == 403


def test_create_in_a_closed_period_is_409_with_reopen_guidance(post_d, good, scene, lock_month, lock_season, rows):
    cycle = scene()
    lock_month("2027-05")
    n = _n(rows)
    r = post_d(good(cycle, start_date="2027-05-20"), photos=1)
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    assert "재오픈" in r.json()["message"]  # the reopen guidance, not a plain permission error
    assert _n(rows) == n
    assert post_d(good(cycle, start_date="2027-06-02"), photos=1).status_code == 201  # another month is open
    lock_season(cycle)
    s = post_d(good(cycle, start_date="2027-06-03"), photos=1)
    assert s.status_code == 409 and s.json()["error_code"] == "CLOSED_PERIOD"


# ---- PATCH /disaster-logs/{id} -------------------------------------------------------------------------------------

@tc("TC-FR-DISASTER-01-02-IT")
@pytest.mark.parametrize("role", WRITE_ROLES)
def test_patch_ends_an_ongoing_disaster(tc, mk_log, patch_d, scene, rows, role):
    log = mk_log(scene(), role=role)
    r = patch_d(log["disaster_log_id"], {"end_date": "2027-05-12", "damaged_area_m2": 1500, "reason": "종료 확인"},
                role=role)
    assert r.status_code == 200, r.text
    assert r.json()["end_date"] == "2027-05-12" and r.json()["is_ongoing"] is False
    row = rows("SELECT * FROM disaster_log WHERE disaster_log_id = %s", (log["disaster_log_id"],))[0]
    assert str(row["end_date"]) == "2027-05-12" and float(row["damaged_area_m2"]) == 1500.0
    assert str(row["start_date"]) == "2027-05-10"  # not sent: unchanged


def test_patch_changes_cause_and_symptom(mk_log, patch_d, scene, code):
    log = mk_log(scene())
    r = patch_d(log["disaster_log_id"], {"disaster_detail_id": code("FLOOD"), "symptom_detail_id": code("LODGING"),
                                         "reason": "원인 정정"})
    assert r.status_code == 200 and r.json()["disaster_detail_id"] == code("FLOOD")
    assert r.json()["symptom_detail_id"] == code("LODGING")
    bad = patch_d(log["disaster_log_id"], {"symptom_detail_id": code("DROUGHT"), "reason": "잘못된 증상"})
    assert bad.status_code == 422 and "symptom_detail_id" in field_errors(bad)
    cleared = patch_d(log["disaster_log_id"], {"symptom_detail_id": None, "reason": "증상 삭제"})
    assert cleared.status_code == 200 and cleared.json()["symptom_detail_id"] is None


@tc("TC-FR-DISASTER-01-03-IT")
@pytest.mark.parametrize(
    "bad",
    [{"disaster_detail_id": "not-a-uuid"}, {"start_date": "2027-13-45"}, {"damaged_area_m2": "abc"},
     {"damaged_area_m2": -1}, {"end_date": "not-a-date"}, {"estimated_loss_amount": -3}, {"symptom_detail_id": "x"},
     {"damaged_area_m2": None}, {"start_date": None}, {"disaster_detail_id": None},  # NOT NULL fields: no null
     {"crop_cycle_id": "2027-F00001-RICE-V00001-TRANSPLANT_GENERAL-0001"},  # a log never moves to another cycle
     {"unknown_field": 1}],
)
def test_patch_validation_400_and_no_change(tc, mk_log, patch_d, scene, rows, bad):
    log = mk_log(scene())
    before = rows("SELECT * FROM disaster_log WHERE disaster_log_id = %s", (log["disaster_log_id"],))
    n_audit = _n(rows, "audit_log")
    r = patch_d(log["disaster_log_id"], {**bad, "reason": "형식 위반"})
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert field_errors(r) & set(bad), r.json()
    assert rows("SELECT * FROM disaster_log WHERE disaster_log_id = %s", (log["disaster_log_id"],)) == before
    assert _n(rows, "audit_log") == n_audit


def test_patch_is_partial_and_an_empty_change_is_400(mk_log, patch_d, scene, rows):
    log = mk_log(scene())
    only = patch_d(log["disaster_log_id"], {"damaged_area_m2": 99, "reason": "면적만"})  # nothing else is required
    assert only.status_code == 200 and str(only.json()["start_date"]) == "2027-05-10"
    same = patch_d(log["disaster_log_id"], {"damaged_area_m2": 99, "reason": "같은 값"})
    assert same.status_code == 400 and "damaged_area_m2" in field_errors(same)
    nothing = patch_d(log["disaster_log_id"], {"reason": "아무것도 안 바꿈"})
    assert nothing.status_code == 400
    end = patch_d(log["disaster_log_id"], {"end_date": "2027-05-01", "reason": "시작일 이전"})
    assert end.status_code == 422 and "end_date" in field_errors(end)
    move = patch_d(log["disaster_log_id"], {"start_date": "2027-06-01", "end_date": "2027-06-03", "reason": "기간"})
    assert move.status_code == 200 and move.json()["end_date"] == "2027-06-03"
    late = patch_d(log["disaster_log_id"], {"start_date": "2027-06-10", "reason": "시작일이 종료일 뒤"})
    assert late.status_code == 422 and "end_date" in field_errors(late)  # judged on the merged values


@tc("TC-FR-DISASTER-01-04-IT")
def test_patch_needs_a_reason_and_writes_before_after_to_audit(tc, mk_log, patch_d, scene, rows, world):
    log = mk_log(scene())
    lid = log["disaster_log_id"]
    miss = patch_d(lid, {"damaged_area_m2": 2000})
    assert miss.status_code == 400 and "reason" in field_errors(miss)
    for blank in ("", "   ", None, 5):
        r = patch_d(lid, {"damaged_area_m2": 2000, "reason": blank})
        assert r.status_code == 400 and "reason" in field_errors(r), blank
    assert float(rows("SELECT damaged_area_m2 FROM disaster_log WHERE disaster_log_id = %s", (lid,))[0][
        "damaged_area_m2"]) == 1200.0
    ok = patch_d(lid, {"damaged_area_m2": 2000, "reason": "현장 재측정"})
    assert ok.status_code == 200
    audit = rows("SELECT * FROM audit_log WHERE entity_type = 'disaster_log' AND entity_id = %s "
                 "AND action_type = 'UPDATE'", (lid,))
    assert len(audit) == 1, audit
    a = audit[0]
    assert a["reason"] == "현장 재측정" and a["actor_role"] == "FARM_OWNER"
    assert str(a["performed_by"]) == str(world["users"]["FARM_OWNER"]["app_user_id"])
    assert float(a["before_value"]["damaged_area_m2"]) == 1200.0 and float(a["after_value"]["damaged_area_m2"]) == 2000.0


def test_first_loss_estimate_needs_no_reason_but_a_change_does(mk_log, patch_d, scene, rows):
    log = mk_log(scene())
    lid = log["disaster_log_id"]
    first = patch_d(lid, {"estimated_loss_amount": 100000}, role="FARM_MANAGER")  # ADR-0056: no value -> value
    assert first.status_code == 200 and float(first.json()["estimated_loss_amount"]) == 100000.0
    a = rows("SELECT * FROM audit_log WHERE entity_id = %s AND action_type = 'UPDATE'", (lid,))
    assert len(a) == 1 and a[0]["reason"] is None  # still audited, with before/after
    again = patch_d(lid, {"estimated_loss_amount": 120000}, role="FARM_MANAGER")  # a correction: reason mandatory
    assert again.status_code == 400 and "reason" in field_errors(again)
    ok = patch_d(lid, {"estimated_loss_amount": 120000, "reason": "재산정"}, role="FARM_MANAGER")
    assert ok.status_code == 200 and float(ok.json()["estimated_loss_amount"]) == 120000.0
    mixed = mk_log(scene())  # the first input together with another change still needs the reason
    r = patch_d(mixed["disaster_log_id"], {"estimated_loss_amount": 5, "damaged_area_m2": 7})
    assert r.status_code == 400 and "reason" in field_errors(r)


def test_patch_rejects_stale_expected_updated_at(mk_log, patch_d, scene):
    log = mk_log(scene())
    lid = log["disaster_log_id"]
    stale = patch_d(lid, {"damaged_area_m2": 5, "reason": "낡은 시각", "expected_updated_at": "2020-01-01T00:00:00Z"})
    assert stale.status_code == 409 and stale.json()["error_code"] == "CONCURRENT_UPDATE"
    fresh = patch_d(lid, {"damaged_area_m2": 5, "reason": "최신 시각", "expected_updated_at": log["updated_at"]})
    assert fresh.status_code == 200


def test_field_worker_corrects_only_own_records(mk_log, patch_d, cancel_d, add_photo, scene, rows):
    cycle = scene()
    owners = mk_log(cycle, role="FARM_OWNER")
    own = mk_log(cycle, role="FIELD_WORKER")
    lid = owners["disaster_log_id"]
    assert patch_d(lid, {"damaged_area_m2": 1, "reason": "남의 기록"}, role="FIELD_WORKER").status_code == 403
    assert cancel_d(lid, {"reason": "남의 기록"}, role="FIELD_WORKER").status_code == 403
    assert add_photo(lid, role="FIELD_WORKER").status_code == 403
    assert rows("SELECT cancelled_at FROM disaster_log WHERE disaster_log_id = %s", (lid,))[0]["cancelled_at"] is None
    assert patch_d(own["disaster_log_id"], {"damaged_area_m2": 1, "reason": "내 기록"},
                   role="FIELD_WORKER").status_code == 200
    # the owner and the manager may correct anybody's record of the account
    assert patch_d(own["disaster_log_id"], {"damaged_area_m2": 2, "reason": "관리자"},
                   role="FARM_MANAGER").status_code == 200


def test_patch_and_cancel_scope_and_ids(mk_log, patch_d, cancel_d, scene, world, get_d):
    log = mk_log(scene())
    lid = log["disaster_log_id"]
    for role in ("SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT"):
        assert patch_d(lid, {"damaged_area_m2": 3, "reason": "권한"}, role=role).status_code == 403
        assert cancel_d(lid, {"reason": "권한"}, role=role).status_code == 403
    assert patch_d(lid, {"damaged_area_m2": 3, "reason": "다른 농가"}, headers=world["h_b"]).status_code == 403
    assert patch_d(lid, {"damaged_area_m2": 3, "reason": "무소속"}, headers=world["h_lonely"]).status_code == 403
    assert patch_d(lid, {"damaged_area_m2": 3, "reason": "다른 계정"}, farm_query=str(world["fid_b"])).status_code == 403
    assert patch_d("not-a-uuid", {"damaged_area_m2": 3, "reason": "x"}).status_code == 404
    unknown = patch_d("00000000-0000-4000-8000-000000000000", {"damaged_area_m2": 3, "reason": "x"})
    assert unknown.status_code == 403  # an unknown id looks like another account's id (QA-D-036)
    assert get_d("/not-a-uuid").status_code == 404
    assert get_d("/00000000-0000-4000-8000-000000000000").status_code == 403


def test_patch_in_a_closed_period_is_409_before_any_state_check(mk_log, patch_d, cancel_d, scene, lock_month, rows):
    cycle = scene()
    log = mk_log(cycle)
    cancelled = mk_log(cycle)
    assert cancel_d(cancelled["disaster_log_id"], {"reason": "먼저 취소"}).status_code == 200
    lock_month("2027-05")
    r = patch_d(log["disaster_log_id"], {"damaged_area_m2": 7, "reason": "마감 후"})
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD" and "재오픈" in r.json()["message"]
    # the close check comes before the state check (ADR-0178 #1): a cancelled log in a closed month is CLOSED_PERIOD
    r2 = patch_d(cancelled["disaster_log_id"], {"damaged_area_m2": 7, "reason": "마감 후"})
    assert r2.status_code == 409 and r2.json()["error_code"] == "CLOSED_PERIOD"
    r3 = cancel_d(cancelled["disaster_log_id"], {"reason": "다시 취소"})
    assert r3.status_code == 409 and r3.json()["error_code"] == "CLOSED_PERIOD"
    r4 = cancel_d(log["disaster_log_id"], {"reason": "마감 후 취소"})
    assert r4.status_code == 409 and r4.json()["error_code"] == "CLOSED_PERIOD"
    # moving the start into a closed month is closed, too
    other = mk_log(cycle, start_date="2027-07-01")
    r5 = patch_d(other["disaster_log_id"], {"start_date": "2027-05-15", "reason": "옮김"})
    assert r5.status_code == 409 and r5.json()["error_code"] == "CLOSED_PERIOD"
    assert rows("SELECT cancelled_at FROM disaster_log WHERE disaster_log_id = %s",
                (log["disaster_log_id"],))[0]["cancelled_at"] is None


def test_patch_of_a_cancelled_log_is_409(mk_log, patch_d, cancel_d, scene):
    log = mk_log(scene())
    assert cancel_d(log["disaster_log_id"], {"reason": "오기록"}).status_code == 200
    r = patch_d(log["disaster_log_id"], {"damaged_area_m2": 7, "reason": "취소 후"})
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"


# ---- POST /disaster-logs/{id}/cancel -------------------------------------------------------------------------------

@tc("TC-FR-DISASTER-01-07-IT")
@pytest.mark.parametrize("role", WRITE_ROLES)
def test_cancel_sets_columns_and_leaves_the_loss_sum(tc, mk_log, cancel_d, scene, rows, get_loss, role):
    cycle = scene()
    keep = mk_log(cycle, role="FARM_OWNER", estimated_loss_amount="1000")
    log = mk_log(cycle, role=role)
    gone = mk_log(cycle, role="FARM_MANAGER", estimated_loss_amount="400")
    assert float(get_loss(cycle["crop_cycle_id"]).json()["total_estimated_loss_amount"]) == 1400.0
    r = cancel_d(log["disaster_log_id"], {"reason": "중복 입력"}, role=role)
    assert r.status_code == 200, r.text
    assert r.json()["cancelled_at"] is not None and r.json()["cancel_reason"] == "중복 입력"
    row = rows("SELECT * FROM disaster_log WHERE disaster_log_id = %s", (log["disaster_log_id"],))[0]
    assert row["cancelled_at"] is not None and row["cancel_reason"] == "중복 입력" and row["cancelled_by"] is not None
    assert cancel_d(gone["disaster_log_id"], {"reason": "금액 오류"}).status_code == 200
    out = get_loss(cycle["crop_cycle_id"]).json()
    assert float(out["total_estimated_loss_amount"]) == 1000.0 and out["record_count"] == 1  # cancelled rows drop out
    assert keep["disaster_log_id"]


@tc("TC-FR-DISASTER-01-08-IT")
@pytest.mark.parametrize("body", [{}, {"reason": ""}, {"reason": "   "}, {"reason": None}, {"reason": 5}])
def test_cancel_reason_is_mandatory(tc, mk_log, cancel_d, scene, rows, body):
    log = mk_log(scene())
    r = cancel_d(log["disaster_log_id"], body)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED" and "reason" in field_errors(r)
    assert rows("SELECT cancelled_at FROM disaster_log WHERE disaster_log_id = %s",
                (log["disaster_log_id"],))[0]["cancelled_at"] is None


@tc("TC-FR-DISASTER-01-09-IT")
def test_second_cancel_is_409_and_state_is_unchanged(tc, mk_log, cancel_d, scene, rows):
    log = mk_log(scene())
    lid = log["disaster_log_id"]
    assert cancel_d(lid, {"reason": "첫 취소"}).status_code == 200
    again = cancel_d(lid, {"reason": "두 번째"})
    assert again.status_code == 409 and again.json()["error_code"] == "INVALID_STATE_TRANSITION"
    row = rows("SELECT * FROM disaster_log WHERE disaster_log_id = %s", (lid,))[0]
    assert row["cancel_reason"] == "첫 취소"
    assert len(rows("SELECT 1 FROM audit_log WHERE entity_id = %s AND action_type = 'CANCEL'", (lid,))) == 1


@tc("TC-FR-DISASTER-01-10-IT")
def test_cancel_audit_has_actor_role_reason_before_after(tc, mk_log, cancel_d, scene, rows, world):
    log = mk_log(scene())
    lid = log["disaster_log_id"]
    r = cancel_d(lid, {"reason": "재해 아님"}, role="FARM_MANAGER")
    assert r.status_code == 200
    a = rows("SELECT * FROM audit_log WHERE entity_type = 'disaster_log' AND entity_id = %s AND action_type = 'CANCEL'",
             (lid,))
    assert len(a) == 1
    assert a[0]["reason"] == "재해 아님" and a[0]["actor_role"] == "FARM_MANAGER"
    assert str(a[0]["performed_by"]) == str(world["users"]["FARM_MANAGER"]["app_user_id"])
    assert a[0]["before_value"]["cancelled_at"] is None and a[0]["after_value"]["cancelled_at"] is not None


# ---- offline (ADR-0065) ------------------------------------------------------------------------------------------

def test_disaster_is_online_only_and_not_accepted_by_sync(client, world, scene, code, rows):
    cycle = scene()
    n = _n(rows)
    h = world["h"]["FARM_OWNER"]
    item = {"client_temp_id": "t-1", "crop_cycle_id": cycle["crop_cycle_id"], "type": "DISASTER",
            "disaster_detail_id": code("TYPHOON"), "start_date": "2027-05-10", "damaged_area_m2": 10}
    r = client.post("/api/v1/work-logs/sync", json={"items": [item]}, headers=h)
    # the work-log sync answers per item: a disaster is not a work log, so the item is an ERROR and nothing is stored
    assert r.status_code == 200 and r.json()["summary"]["synced"] == 0 and r.json()["summary"]["error"] == 1, r.text
    assert r.json()["results"][0]["status"] == "ERROR"
    for path in (f"{LOGS}/sync", f"{LOGS}/batch"):
        s = client.post(path, json={"items": [item]}, headers=h)
        assert 400 <= s.status_code < 500
    assert _n(rows) == n


def test_a_json_body_is_a_400_not_a_server_error(client, world, good, scene, mk_log, rows):
    """The create is multipart: a JSON body carries no form fields and no file (the permission matrix sends such a
    call to every route), so it is the standard 400, and a PATCH body that is no JSON object is a 400 as well."""
    cycle = scene()
    n = _n(rows)
    h = world["h"]["FARM_OWNER"]
    r = client.post(LOGS, json=good(cycle), headers=h)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert "crop_cycle_id" in field_errors(r)  # the first missing form field is named
    assert client.post(LOGS, json={}, headers=h).status_code == 400
    assert _n(rows) == n
    log = mk_log(cycle)
    for bad in ([1, 2], "text", 5):
        p = client.patch(f"{LOGS}/{log['disaster_log_id']}", json=bad, headers=h)
        assert p.status_code == 400 and p.json()["error_code"] == "VALIDATION_FAILED", (bad, p.text)
    assert client.patch(f"{LOGS}/{log['disaster_log_id']}", content=b"{broken", headers={
        **h, "Content-Type": "application/json"}).status_code == 400
