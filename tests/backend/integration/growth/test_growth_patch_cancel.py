"""PATCH and cancel of growth observations (WO-401; FR-GROW-01, FR-AUTH-25: ADR-0054, 0057, 0078, 0178 section 1)."""
from __future__ import annotations

import pytest
from growth_tcmark import NO_WRITE_ROLES, WRITE_ROLES, error_codes, field_errors, tc


def _audit(rows, oid, action):
    return rows("SELECT * FROM audit_log WHERE entity_type = 'growth_observation' AND entity_id = %s "
                "AND action_type = %s", (oid, action))


# ---- PATCH ----------------------------------------------------------------------------------------------------------

@pytest.mark.trace("FR-GROW-01", "FR-GROW-04")
@pytest.mark.parametrize("role", WRITE_ROLES)
def test_patch_updates_and_audits_before_after(post_g, patch_g, mk_obs, scene, rows, role):
    obs = mk_obs(scene(), role=role)
    r = patch_g(obs["observation_id"], {"plant_height_cm": 80, "reason": "재측정"}, role=role)
    assert r.status_code == 200, r.text
    assert float(r.json()["plant_height_cm"]) == 80.0
    a = _audit(rows, obs["observation_id"], "UPDATE")
    assert len(a) == 1 and a[0]["reason"] == "재측정" and a[0]["actor_role"] == role
    assert float(a[0]["before_value"]["plant_height_cm"]) == 75.5 and float(a[0]["after_value"]["plant_height_cm"]) == 80.0


@pytest.mark.trace("FR-GROW-01")
def test_patch_reason_is_mandatory_and_nothing_changes(patch_g, mk_obs, scene, rows):
    obs = mk_obs(scene())
    oid = obs["observation_id"]
    for body in ({"plant_height_cm": 80}, {"plant_height_cm": 80, "reason": ""}, {"plant_height_cm": 80, "reason": 3}):
        r = patch_g(oid, body)
        assert r.status_code == 400 and "reason" in field_errors(r), r.text
    assert not _audit(rows, oid, "UPDATE")
    assert float(rows("SELECT plant_height_cm FROM growth_observation WHERE observation_id = %s", (oid,))[0]
                 ["plant_height_cm"]) == 75.5


@pytest.mark.trace("FR-GROW-01", "FR-GROW-04")
def test_patch_keeps_the_stage_rules_and_the_one_measurement_rule(patch_g, mk_obs, scene, stage):
    cycle = scene()
    til = mk_obs(cycle, growth_stage_detail_id=stage("TILLERING"), plant_height_cm="__omit__", tiller_count=10)
    # clearing the required item is a 422; changing the stage to one with other required items is a 422 as well
    r = patch_g(til["observation_id"], {"tiller_count": None, "plant_height_cm": 30, "reason": "삭제"})
    assert r.status_code == 422 and error_codes(r) == {"tiller_count": "REQUIRED_BY_STAGE"}, r.text
    r2 = patch_g(til["observation_id"], {"growth_stage_detail_id": stage("HEADING"), "reason": "단계 정정"})
    assert r2.status_code == 422 and set(error_codes(r2)) == {"heading_date", "heading_rate_pct"}
    ok = patch_g(til["observation_id"], {"growth_stage_detail_id": stage("HEADING"), "heading_date": "2027-08-20",
                                         "heading_rate_pct": 50, "reason": "단계 정정"})
    assert ok.status_code == 200 and ok.json()["growth_stage_code"] == "RICE-STAGE-HEADING"
    one = mk_obs(cycle)
    r3 = patch_g(one["observation_id"], {"plant_height_cm": None, "reason": "x"})  # the only measurement
    assert r3.status_code == 400 and "plant_height_cm" in field_errors(r3)
    r4 = patch_g(one["observation_id"], {"heading_rate_pct": 120, "reason": "x"})
    assert r4.status_code == 422 and error_codes(r4) == {"heading_rate_pct": "OUT_OF_RANGE"}


@pytest.mark.trace("FR-GROW-01")
def test_patch_input_errors_are_400(patch_g, mk_obs, scene):
    oid = mk_obs(scene())["observation_id"]
    assert patch_g(oid, {"reason": "x"}).status_code == 400  # nothing to change
    same = patch_g(oid, {"plant_height_cm": 75.5, "reason": "x"})
    assert same.status_code == 400  # the same value is no change
    for body in ({"crop_cycle_id": "2027-A-B-C-D-0001", "reason": "x"}, {"work_log_id": None, "reason": "x"},
                 {"created_by": "x", "reason": "x"}):
        r = patch_g(oid, body)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", body
    for field in ("observed_date", "growth_stage_detail_id"):
        r = patch_g(oid, {field: None, "reason": "x"})
        assert r.status_code == 400 and field in field_errors(r)
    assert patch_g(oid, {"plant_height_cm": "abc", "reason": "x"}).status_code == 400


@pytest.mark.trace("FR-GROW-01")
def test_patch_optimistic_lock_when_sent_and_cancelled_row(patch_g, cancel_g, mk_obs, scene):
    cycle = scene()
    obs = mk_obs(cycle)
    oid = obs["observation_id"]
    stale = patch_g(oid, {"plant_height_cm": 70, "reason": "x", "expected_updated_at": "2020-01-01T00:00:00+00:00"})
    assert stale.status_code == 409 and stale.json()["error_code"] == "CONCURRENT_UPDATE"
    ok = patch_g(oid, {"plant_height_cm": 70, "reason": "x", "expected_updated_at": obs["updated_at"]})
    assert ok.status_code == 200
    assert cancel_g(oid, {"reason": "오기록"}).status_code == 200
    gone = patch_g(oid, {"plant_height_cm": 71, "reason": "x"})
    assert gone.status_code == 409 and gone.json()["error_code"] == "INVALID_STATE_TRANSITION"


@pytest.mark.trace("FR-GROW-01")
def test_patch_and_cancel_in_a_closed_month_are_409_first(patch_g, cancel_g, mk_obs, scene, lock_month, lock_season):
    cycle = scene()
    a, b, c = mk_obs(cycle), mk_obs(cycle), mk_obs(cycle, observed_date="2027-06-03")
    assert cancel_g(b["observation_id"], {"reason": "오기록"}).status_code == 200
    lock_month("2027-05")
    p = patch_g(a["observation_id"], {"plant_height_cm": 70})  # no reason: the close check still comes first
    assert p.status_code == 409 and p.json()["error_code"] == "CLOSED_PERIOD"
    assert patch_g(b["observation_id"], {"plant_height_cm": 70, "reason": "x"}).json()["error_code"] == "CLOSED_PERIOD"
    assert cancel_g(a["observation_id"], {"reason": "x"}).json()["error_code"] == "CLOSED_PERIOD"
    assert cancel_g(b["observation_id"], {"reason": "x"}).json()["error_code"] == "CLOSED_PERIOD"  # not INVALID_STATE
    move = patch_g(c["observation_id"], {"observed_date": "2027-05-20", "reason": "날짜 정정"})  # into the closed month
    assert move.status_code == 409 and move.json()["error_code"] == "CLOSED_PERIOD"
    assert patch_g(c["observation_id"], {"plant_height_cm": 70, "reason": "x"}).status_code == 200
    season = scene()
    s = mk_obs(season, observed_date="2027-07-01")
    lock_season(season)
    assert patch_g(s["observation_id"], {"plant_height_cm": 70, "reason": "x"}).json()["error_code"] == "CLOSED_PERIOD"


@pytest.mark.trace("FR-GROW-01")
def test_field_worker_corrects_and_cancels_only_own_records(patch_g, cancel_g, mk_obs, scene, world):
    cycle = scene()
    own = mk_obs(cycle, role="FIELD_WORKER")
    owner_made = mk_obs(cycle, role="FARM_OWNER")
    assert patch_g(own["observation_id"], {"plant_height_cm": 70, "reason": "x"}, role="FIELD_WORKER").status_code == 200
    assert patch_g(owner_made["observation_id"], {"plant_height_cm": 70, "reason": "x"},
                   role="FIELD_WORKER").status_code == 403
    assert cancel_g(owner_made["observation_id"], {"reason": "x"}, role="FIELD_WORKER").status_code == 403
    assert patch_g(own["observation_id"], {"plant_height_cm": 66, "reason": "x"}, role="FARM_MANAGER").status_code == 200
    assert cancel_g(own["observation_id"], {"reason": "x"}, role="FIELD_WORKER").status_code == 200


@pytest.mark.trace("FR-GROW-01")
def test_patch_and_cancel_scope(patch_g, cancel_g, mk_obs, scene, world):
    obs = mk_obs(scene())
    oid = obs["observation_id"]
    for role in NO_WRITE_ROLES:
        assert patch_g(oid, {"plant_height_cm": 1, "reason": "x"}, role=role).status_code == 403
        assert cancel_g(oid, {"reason": "x"}, role=role).status_code == 403
    for h in (world["h_b"], world["h_lonely"], world["h_fw2"], world["h_fw_b"]):
        assert patch_g(oid, {"plant_height_cm": 1, "reason": "x"}, headers=h).status_code == 403
        assert cancel_g(oid, {"reason": "x"}, headers=h).status_code == 403
    assert patch_g(oid, {"plant_height_cm": 1, "reason": "x"}, farm_query=str(world["fid_b"])).status_code == 403
    assert patch_g("not-a-uuid", {"plant_height_cm": 1, "reason": "x"}).status_code == 404
    assert cancel_g("not-a-uuid", {"reason": "x"}).status_code == 404
    unknown = "00000000-0000-4000-8000-000000000000"
    assert patch_g(unknown, {"plant_height_cm": 1, "reason": "x"}).status_code == 403  # same as another account's id
    assert cancel_g(unknown, {"reason": "x"}).status_code == 403


# ---- cancel ---------------------------------------------------------------------------------------------------------

@tc("TC-FR-GROW-01-04-IT")
@pytest.mark.parametrize("role", WRITE_ROLES)
def test_cancel_by_permitted_roles(tc, cancel_g, mk_obs, scene, rows, role):
    obs = mk_obs(scene(), role=role)
    r = cancel_g(obs["observation_id"], {"reason": "테스트 사유"}, role=role)
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["cancelled_at"] and b["cancel_reason"] == "테스트 사유" and b["cancelled_by"]
    row = rows("SELECT * FROM growth_observation WHERE observation_id = %s", (obs["observation_id"],))[0]
    assert row["cancelled_at"] is not None and str(row["cancelled_by"]) == b["cancelled_by"]


@tc("TC-FR-GROW-01-05-IT")
@pytest.mark.parametrize("body", [{}, {"reason": ""}, {"reason": "   "}, {"reason": 5}, {"reason": None}])
def test_cancel_reason_violations_are_400(tc, cancel_g, mk_obs, scene, rows, body):
    obs = mk_obs(scene())
    r = cancel_g(obs["observation_id"], body)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED" and "reason" in field_errors(r)
    assert rows("SELECT cancelled_at FROM growth_observation WHERE observation_id = %s",
                (obs["observation_id"],))[0]["cancelled_at"] is None


@tc("TC-FR-GROW-01-06-IT")
def test_second_cancel_is_409_invalid_state_transition(tc, cancel_g, mk_obs, scene, rows):
    oid = mk_obs(scene())["observation_id"]
    assert cancel_g(oid, {"reason": "a"}).status_code == 200
    again = cancel_g(oid, {"reason": "b"})
    assert again.status_code == 409 and again.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert rows("SELECT cancel_reason FROM growth_observation WHERE observation_id = %s", (oid,))[0]["cancel_reason"] == "a"
    assert len(_audit(rows, oid, "CANCEL")) == 1


@tc("TC-FR-GROW-01-07-IT")
def test_cancel_audit_row_has_actor_role_reason_before_after(tc, cancel_g, mk_obs, scene, rows):
    oid = mk_obs(scene(), role="FARM_MANAGER")["observation_id"]
    assert cancel_g(oid, {}, role="FARM_MANAGER").status_code == 400
    assert not _audit(rows, oid, "CANCEL")
    assert cancel_g(oid, {"reason": "오기록"}, role="FARM_MANAGER").status_code == 200
    (a,) = _audit(rows, oid, "CANCEL")
    assert a["actor_role"] == "FARM_MANAGER" and a["reason"] == "오기록"
    assert a["before_value"]["cancelled_at"] is None and a["after_value"]["cancelled_at"] is not None


@pytest.mark.trace("FR-GROW-01")
def test_cancelled_observation_leaves_list_and_summary_but_stays_readable(cancel_g, mk_obs, scene, get_g, get_summary):
    cycle = scene()
    keep, gone = mk_obs(cycle), mk_obs(cycle, observed_date="2027-05-11")
    assert cancel_g(gone["observation_id"], {"reason": "x"}).status_code == 200
    items = get_g("", {"crop_cycle_id": cycle["crop_cycle_id"]}).json()["items"]
    assert [i["observation_id"] for i in items] == [keep["observation_id"]]
    assert [o["observation_id"] for o in get_summary(cycle["crop_cycle_id"]).json()["observations"]] \
        == [keep["observation_id"]]
    d = get_g(f"/{gone['observation_id']}")
    assert d.status_code == 200 and d.json()["cancelled_at"]
