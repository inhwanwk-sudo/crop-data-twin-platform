"""POST /growth-observations (WO-401; FR-GROW-01, 03, 04: ADR-0054, 0056, 0077, 0078, 0178 section 1).

Status codes follow the API spec (Extended v1.10 section 1) and ADR-0078 section 3, which are later than the generated
case text: a missing required field or a wrong type is ``400 VALIDATION_FAILED``; a violation of the stage table or of a
range is ``422 VALIDATION_FAILED`` with the field code ``REQUIRED_BY_STAGE`` / ``OUT_OF_RANGE`` (RESULT-WO-401 section 5).
"""
from __future__ import annotations

import pytest
from growth_tcmark import (
    NO_WRITE_ROLES,
    OBS,
    WRITE_ROLES,
    error_codes,
    field_errors,
    tc,
)


def _n(rows, table="growth_observation") -> int:
    return rows(f"SELECT count(*) AS n FROM {table}")[0]["n"]


# ---- happy path -----------------------------------------------------------------------------------------------------

@tc("TC-FR-GROW-01-02-IT", "TC-FR-GROW-03-01-IT", "TC-FR-GROW-04-01-IT")
@pytest.mark.parametrize("role", WRITE_ROLES)
def test_post_growth_observation_creates_row_and_audit(tc, post_g, good, scene, rows, role):
    cycle = scene()
    r = post_g(good(cycle, extra_data={"measure_method": "표본 20주 평균"}), role=role)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["crop_cycle_id"] == cycle["crop_cycle_id"] and body["observed_date"] == "2027-05-10"
    assert float(body["plant_height_cm"]) == 75.5 and body["tiller_count"] is None
    assert body["growth_stage_code"] == "RICE-STAGE-ROOTING" and body["growth_stage_name"] == "활착기"
    assert body["extra_data"] == {"measure_method": "표본 20주 평균"}
    assert body["photos"] == [] and body["photo_count"] == 0 and body["cancelled_at"] is None
    row = rows("SELECT * FROM growth_observation WHERE observation_id = %s", (body["observation_id"],))[0]
    assert str(row["created_by"]) == str(body["created_by"]) and row["cancelled_at"] is None
    audit = rows("SELECT * FROM audit_log WHERE entity_type = 'growth_observation' AND entity_id = %s",
                 (body["observation_id"],))
    assert len(audit) == 1 and audit[0]["action_type"] == "CREATE" and audit[0]["actor_role"] == role
    assert audit[0]["before_value"] is None and audit[0]["after_value"]["crop_cycle_id"] == cycle["crop_cycle_id"]


@tc("TC-FR-GROW-03-08-IT")
def test_one_measurement_is_enough_to_save(tc, post_g, good, scene):
    r = post_g(good(scene(), plant_height_cm=61))  # only the plant height
    assert r.status_code == 201 and float(r.json()["plant_height_cm"]) == 61.0


@tc("TC-FR-GROW-01-14-IT")
def test_record_tillering_survey_with_values_then_photo(tc, post_g, good, scene, stage, add_photo, get_g, rows):
    cycle = scene()
    r = post_g(good(cycle, growth_stage_detail_id=stage("TILLERING"), plant_height_cm=75.5, tiller_count=18),
               role="FIELD_WORKER")
    assert r.status_code == 201, r.text
    oid = r.json()["observation_id"]
    p = add_photo(oid, role="FIELD_WORKER", channel="MOBILE", description="분얼 상태")
    assert p.status_code == 201, p.text
    d = get_g(f"/{oid}").json()
    assert float(d["plant_height_cm"]) == 75.5 and float(d["tiller_count"]) == 18.0
    assert [x["upload_channel"] for x in d["photos"]] == ["MOBILE"] and d["photos"][0]["file_id"] == p.json()["file_id"]
    saved = rows("SELECT * FROM observation_photo WHERE growth_observation_id = %s", (oid,))
    assert len(saved) == 1 and saved[0]["pest_log_id"] is None and saved[0]["description"] == "분얼 상태"


# ---- 400: required fields and formats -------------------------------------------------------------------------------

@tc("TC-FR-GROW-01-03-IT", "TC-FR-GROW-03-02-IT", "TC-FR-GROW-04-02-IT")
@pytest.mark.parametrize(
    "mutate",
    [("del", "crop_cycle_id"), ("del", "growth_stage_detail_id"), ("del", "observed_date"),
     ("set", "crop_cycle_id", "not-a-uuid"), ("set", "growth_stage_detail_id", "not-a-uuid"),
     ("set", "observed_date", "2027-13-45"), ("set", "observed_date", "yesterday"),
     ("set", "plant_height_cm", "abc"), ("set", "plant_height_cm", True), ("set", "tiller_count", "x1"),
     ("set", "heading_date", "2027-02-30"), ("set", "ripening_status", "GREEN"), ("set", "lodging_yn", "yes"),
     ("set", "extra_data", "text"), ("set", "extra_data", ["a"]), ("set", "leaf_color", 5),
     ("set", "work_log_id", "not-a-uuid")],
)
def test_post_validation_400_and_no_change(tc, post_g, good, scene, rows, mutate):
    cycle = scene()
    over = {mutate[1]: "__omit__"} if mutate[0] == "del" else {mutate[1]: mutate[2]}
    n_row, n_audit = _n(rows), _n(rows, "audit_log")
    r = post_g(good(cycle, **over))
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert mutate[1] in field_errors(r), r.json()
    assert (_n(rows), _n(rows, "audit_log")) == (n_row, n_audit)


def test_unknown_field_and_non_object_body_are_400(post_g, good, scene, client, world, rows):
    cycle = scene()
    n = _n(rows)
    r = post_g(good(cycle, created_by="x"))
    assert r.status_code == 400 and "created_by" in field_errors(r)
    r2 = client.post(OBS, content=b"[1,2]", headers={**world["h"]["FARM_OWNER"], "Content-Type": "application/json"})
    assert r2.status_code == 400 and r2.json()["error_code"] == "VALIDATION_FAILED"
    r3 = client.post(OBS, content=b"{not json", headers={**world["h"]["FARM_OWNER"], "Content-Type": "application/json"})
    assert r3.status_code == 400
    assert _n(rows) == n


@tc("TC-FR-GROW-03-07-IT")
def test_cycle_date_stage_and_one_measurement_are_required(tc, post_g, good, scene, stage, rows):
    cycle = scene()
    n = _n(rows)
    no_measure = post_g(good(cycle, plant_height_cm="__omit__"))
    assert no_measure.status_code == 400 and no_measure.json()["error_code"] == "VALIDATION_FAILED"
    assert {"plant_height_cm", "tiller_count", "leaf_color", "heading_date", "heading_rate_pct", "ripening_status",
            "lodging_yn"} <= field_errors(no_measure)  # the missing measurement fields are named
    # a stage that has required items: "no measurement at all" is still the 400 of the general rule (checked first)
    til = post_g(good(cycle, growth_stage_detail_id=stage("TILLERING"), plant_height_cm="__omit__"))
    assert til.status_code == 400
    # empty text and null do not count as a measurement
    blank = post_g(good(cycle, plant_height_cm=None, leaf_color="  "))
    assert blank.status_code == 400
    no_stage = post_g(good(cycle, growth_stage_detail_id="__omit__"))
    assert no_stage.status_code == 400 and "growth_stage_detail_id" in field_errors(no_stage)
    no_date = post_g(good(cycle, observed_date="__omit__"))
    assert no_date.status_code == 400 and "observed_date" in field_errors(no_date)
    assert post_g(good(cycle, crop_cycle_id="__omit__")).status_code == 400
    assert _n(rows) == n


def test_zero_and_false_count_as_measurements(post_g, good, scene):
    cycle = scene()
    assert post_g(good(cycle, plant_height_cm=0)).status_code == 201
    assert post_g(good(cycle, plant_height_cm="__omit__", lodging_yn=False)).status_code == 201


# ---- 422: stage table (ADR-0078) and ranges -------------------------------------------------------------------------

STAGE_CASES = [
    # (stage, body without the required items, the field reported)
    ("TILLERING", {"plant_height_cm": 30}, ["tiller_count"]),
    ("PANICLE", {"plant_height_cm": 80}, ["leaf_color"]),
    ("PANICLE", {"leaf_color": "진녹색"}, ["plant_height_cm"]),
    ("HEADING", {"heading_date": "2027-08-20"}, ["heading_rate_pct"]),
    ("HEADING", {"heading_rate_pct": 40}, ["heading_date"]),
    ("RIPENING", {"ripening_status": "MILKY"}, ["lodging_yn"]),
    ("RIPENING", {"lodging_yn": False}, ["ripening_status"]),
]


@tc("TC-FR-GROW-04-07-IT")
@pytest.mark.parametrize(("stage_suffix", "partial", "missing"), STAGE_CASES)
def test_stage_required_items_missing_is_422_required_by_stage(
    tc, post_g, good, scene, stage, rows, stage_suffix, partial, missing
):
    cycle = scene()
    n = _n(rows)
    body = good(cycle, growth_stage_detail_id=stage(stage_suffix), **{"plant_height_cm": "__omit__", **partial})
    r = post_g(body)
    assert r.status_code == 422 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    codes = error_codes(r)
    assert set(codes) == set(missing) and set(codes.values()) == {"REQUIRED_BY_STAGE"}, r.json()
    assert _n(rows) == n


FULL = {
    "TILLERING": {"tiller_count": 18},
    "PANICLE": {"plant_height_cm": 80, "leaf_color": "진녹색"},
    "HEADING": {"heading_date": "2027-08-20", "heading_rate_pct": 40},
    "RIPENING": {"ripening_status": "DOUGH", "lodging_yn": True},
}


@tc("TC-FR-GROW-04-07-IT")
@pytest.mark.parametrize("stage_suffix", list(FULL))
def test_stage_required_items_present_is_201(tc, post_g, good, scene, stage, stage_suffix):
    r = post_g(good(scene(), growth_stage_detail_id=stage(stage_suffix),
                    **{"plant_height_cm": "__omit__", **FULL[stage_suffix]}))
    assert r.status_code == 201, r.text
    assert r.json()["growth_stage_code"] == f"RICE-STAGE-{stage_suffix}"


@pytest.mark.parametrize("stage_suffix", ["PLAN", "SEED", "FIELD", "TRANSPLANT", "ROOTING", "HARVEST"])
def test_other_stages_need_only_one_measurement(post_g, good, scene, stage, stage_suffix):
    r = post_g(good(scene(), growth_stage_detail_id=stage(stage_suffix), plant_height_cm="__omit__", leaf_color="연두"))
    assert r.status_code == 201, r.text


@tc("TC-FR-GROW-04-07-IT")
def test_all_missing_items_are_reported_together(tc, post_g, good, scene, stage):
    r = post_g(good(scene(), growth_stage_detail_id=stage("RIPENING"), plant_height_cm=70))
    assert r.status_code == 422
    assert error_codes(r) == {"ripening_status": "REQUIRED_BY_STAGE", "lodging_yn": "REQUIRED_BY_STAGE"}


@pytest.mark.trace("FR-GROW-04")
@pytest.mark.parametrize(("rate", "status"), [(-1, 422), (0, 201), (100, 201), (100.1, 422), ("100.01", 422), (55.5, 201)])
def test_heading_rate_is_0_to_100_over_http(post_g, good, scene, stage, rate, status):
    r = post_g(good(scene(), growth_stage_detail_id=stage("HEADING"), plant_height_cm="__omit__",
                    heading_date="2027-08-20", heading_rate_pct=rate))
    assert r.status_code == status, r.text
    if status == 422:
        assert r.json()["error_code"] == "VALIDATION_FAILED" and error_codes(r) == {"heading_rate_pct": "OUT_OF_RANGE"}


@pytest.mark.parametrize(
    "over",
    [{"plant_height_cm": -0.1}, {"tiller_count": -1}, {"heading_rate_pct": 101}, {"plant_height_cm": 1e9}],
)
def test_ranges_apply_on_every_stage_and_are_422_out_of_range(post_g, good, scene, rows, over):
    n = _n(rows)
    r = post_g(good(scene(), **over))
    assert r.status_code == 422, r.text
    assert set(error_codes(r).values()) == {"OUT_OF_RANGE"} and set(error_codes(r)) == set(over)
    assert _n(rows) == n


def test_stage_code_must_be_a_selectable_growth_stage(post_g, good, scene, rows, rf, stage):
    cycle = scene()
    n = _n(rows)
    unknown = post_g(good(cycle, growth_stage_detail_id="00000000-0000-4000-8000-000000000000"))
    assert unknown.status_code == 400 and "growth_stage_detail_id" in field_errors(unknown)
    other = rows("""SELECT d.detail_id FROM code_detail d JOIN code_category c USING (category_id)
                     WHERE c.category_group = 'DISASTER_TYPE' LIMIT 1""")[0]["detail_id"]
    wrong = post_g(good(cycle, growth_stage_detail_id=str(other)))
    assert wrong.status_code == 422 and "growth_stage_detail_id" in field_errors(wrong)
    rows("UPDATE code_detail SET is_active = FALSE WHERE detail_id = %s", (stage("HARVEST"),))
    try:
        off = post_g(good(cycle, growth_stage_detail_id=stage("HARVEST")))
        assert off.status_code == 422 and "growth_stage_detail_id" in field_errors(off)
    finally:
        rows("UPDATE code_detail SET is_active = TRUE WHERE detail_id = %s", (stage("HARVEST"),))
    assert _n(rows) == n


def test_work_log_must_belong_to_the_same_cycle(post_g, good, scene, rows, rf, world):
    cycle, other = scene(), scene()
    wl_other = rf.insert("work_log", crop_cycle_id=other["crop_cycle_id"])
    wl_same = rf.insert("work_log", crop_cycle_id=cycle["crop_cycle_id"])
    n = _n(rows)
    r = post_g(good(cycle, work_log_id=str(wl_other["work_log_id"])))
    assert r.status_code == 422 and "work_log_id" in field_errors(r)
    missing = post_g(good(cycle, work_log_id="00000000-0000-4000-8000-000000000000"))
    assert missing.status_code == 400 and "work_log_id" in field_errors(missing)
    ok = post_g(good(cycle, work_log_id=str(wl_same["work_log_id"])))
    assert ok.status_code == 201 and ok.json()["work_log_id"] == str(wl_same["work_log_id"])
    assert _n(rows) == n + 1


# ---- permission and scope -------------------------------------------------------------------------------------------

@tc("TC-FR-GROW-03-03-IT", "TC-FR-GROW-04-03-IT")
@pytest.mark.parametrize("role", NO_WRITE_ROLES)
def test_roles_without_growth_create_are_403(tc, post_g, good, scene, rows, role):
    n = _n(rows)
    r = post_g(good(scene()), role=role)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    assert _n(rows) == n


@tc("TC-FR-GROW-03-03-IT", "TC-FR-GROW-04-03-IT")
def test_other_account_no_membership_and_unassigned_worker_are_403(tc, post_g, good, scene, mk_cycle, world, rows):
    n = _n(rows)
    cycle = scene()
    assert post_g(good(cycle), headers=world["h_b"]).status_code == 403  # owner of another farm
    assert post_g(good(cycle), headers=world["h_lonely"]).status_code == 403
    assert post_g(good(cycle), headers=world["h_fw_b"]).status_code == 403
    assert post_g(good(cycle), headers=world["h_fw2"]).status_code == 403  # field worker of the farm, no assignment
    assert post_g(good(cycle), farm_query=str(world["fid_b"])).status_code == 403  # query names another account
    assert post_g(good(cycle, crop_cycle_id="2027-NOPE-RICE-V1-TRANSPLANT_GENERAL-0001")).status_code == 403
    unassigned = mk_cycle()  # the farm's own cycle the worker is not assigned to
    assert post_g(good(unassigned), role="FIELD_WORKER").status_code == 403
    assert post_g(good(unassigned), role="FARM_MANAGER").status_code == 201  # managers see every cycle of the farm
    assert _n(rows) == n + 1


def test_no_token_is_401(client, good, scene):
    assert client.post(OBS, json=good(scene())).status_code == 401


# ---- close period (ADR-0043, ADR-0178 section 1) --------------------------------------------------------------------

def test_closed_month_is_409_before_every_other_check(post_g, good, scene, lock_month, lock_season, stage, rows):
    cycle = scene()
    lock_month("2027-05")
    n = _n(rows)
    r = post_g(good(cycle))
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    # the close check comes before the stage table: a body that would be a 422 is still the 409
    bad = post_g(good(cycle, growth_stage_detail_id=stage("RIPENING"), plant_height_cm=-5))
    assert bad.status_code == 409 and bad.json()["error_code"] == "CLOSED_PERIOD"
    assert post_g(good(cycle, observed_date="2027-06-02")).status_code == 201  # another month is open
    season = scene()
    lock_season(season)
    s = post_g(good(season, observed_date="2027-07-01"))
    assert s.status_code == 409 and s.json()["error_code"] == "CLOSED_PERIOD"
    assert _n(rows) == n + 1
