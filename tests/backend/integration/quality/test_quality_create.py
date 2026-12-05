"""POST /quality-tests: registration linked to a harvest, validation, grade systems, permissions, closing lock
(FR-QUAL-01, FR-QUAL-02; ADR-0013, ADR-0055, ADR-0056, ADR-0043; API spec Extended v1.10 section 4).

@trace FR-QUAL-01, FR-QUAL-02
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from qual_tcmark import QUALITY_TESTS, field_errors, tc

ABSENT = "00000000-0000-0000-0000-000000000000"


def _count(rows, cycle):
    return rows("SELECT count(*) AS n FROM quality_test WHERE crop_cycle_id=%s", (cycle["crop_cycle_id"],))[0]["n"]


# @trace FR-QUAL-01, FR-QUAL-02
@tc("TC-FR-QUAL-01-01-IT", "TC-FR-QUAL-02-01-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER"])
def test_create_by_permitted_roles(tc, role, post_q, world, scene, good, rows):
    c, h = scene()
    r = post_q(good(c, h), role=role)
    assert r.status_code == 201, r.text
    j = r.json()
    assert j["crop_cycle_id"] == c["crop_cycle_id"] and str(j["harvest_log_id"]) == str(h["harvest_log_id"])
    assert j["test_date"] == "2027-05-10" and j["moisture_percent"] == 20.5 and j["whole_grain_rate"] == 85.5
    assert j["defect_rate"] == 3.5 and j["marketable_rate"] == 90.0 and j["cancelled_at"] is None
    uid = str(world["users"][role]["app_user_id"])
    (row,) = rows("SELECT * FROM quality_test WHERE quality_test_id=%s", (j["quality_test_id"],))
    assert str(row["graded_by"]) == uid and row["whole_grain_rate"] == Decimal("85.5")
    (a,) = rows("SELECT * FROM audit_log WHERE entity_type='quality_test' AND entity_id=%s AND action_type='CREATE'",
                (j["quality_test_id"],))
    assert str(a["performed_by"]) == uid and a["after_value"]["moisture_percent"] == 20.5


# @trace FR-QUAL-01, FR-QUAL-02
@tc("TC-FR-QUAL-01-02-IT", "TC-FR-QUAL-02-02-IT")
@pytest.mark.parametrize("missing", ["harvest_log_id", "crop_cycle_id", "test_date", "moisture_percent"])
def test_missing_required_field_is_400(tc, missing, post_q, scene, good, rows):
    c, h = scene()
    r = post_q(good(c, h, **{missing: "__omit__"}))
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert missing in field_errors(r)
    assert _count(rows, c) == 0


# @trace FR-QUAL-01, FR-QUAL-02
@tc("TC-FR-QUAL-01-02-IT", "TC-FR-QUAL-02-02-IT")
@pytest.mark.parametrize(
    ("over", "bad"),
    [
        ({"harvest_log_id": "not-a-uuid"}, "harvest_log_id"),
        ({"crop_cycle_id": "not-a-uuid"}, "crop_cycle_id"),
        ({"crop_cycle_id": 5}, "crop_cycle_id"),
        ({"test_date": "2027-13-40"}, "test_date"),
        ({"test_date": 20270510}, "test_date"),
        ({"test_date": "1999-12-31"}, "test_date"),
        ({"moisture_percent": 100.01}, "moisture_percent"),
        ({"moisture_percent": -0.1}, "moisture_percent"),
        ({"moisture_percent": "wet"}, "moisture_percent"),
        ({"moisture_percent": True}, "moisture_percent"),
        ({"moisture_percent": None}, "moisture_percent"),
        ({"defect_rate": 100.5}, "defect_rate"),
        ({"defect_rate": -1}, "defect_rate"),
        ({"marketable_rate": 101}, "marketable_rate"),
        ({"marketable_rate": "x"}, "marketable_rate"),
        ({"whole_grain_rate": 120}, "whole_grain_rate"),
        ({"whole_grain_rate": -0.01}, "whole_grain_rate"),
        ({"official_grade_detail_id": "not-a-uuid"}, "official_grade_detail_id"),
        ({"buyer_grade_detail_id": 7}, "buyer_grade_detail_id"),
        ({"graded_by": "00000000-0000-0000-0000-000000000000"}, "graded_by"),  # server-owned
        ({"cancelled_at": "2027-01-01T00:00:00Z"}, "cancelled_at"),  # server-owned
        ({"approved_by": "00000000-0000-0000-0000-000000000000"}, "approved_by"),
        ({"inspection_org": "농협"}, "inspection_org"),  # no column in DDL 001~028: refused, never dropped silently
        ({"certificate_no": "A-1"}, "certificate_no"),
    ],
)
def test_format_and_range_violations_are_400(tc, over, bad, post_q, scene, good, rows):
    c, h = scene()
    r = post_q(good(c, h, **over))
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert bad in field_errors(r)
    assert _count(rows, c) == 0


# @trace FR-QUAL-01, FR-QUAL-02
@tc("TC-FR-QUAL-01-02-IT", "TC-FR-QUAL-02-02-IT")
@pytest.mark.parametrize("value", [0, 100, 0.0, 100.0])
def test_rate_bounds_are_closed_range(tc, value, post_q, scene, good):
    c, h = scene()
    r = post_q(good(c, h, defect_rate=value, marketable_rate=value, whole_grain_rate=value, moisture_percent=value))
    assert r.status_code == 201, r.text


# @trace FR-QUAL-01, FR-QUAL-02
@tc("TC-FR-QUAL-01-07-IT", "TC-FR-QUAL-02-03-IT")
@pytest.mark.parametrize("role", ["FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"])
def test_roles_without_quality_create_are_403(tc, role, post_q, scene, good, rows):
    c, h = scene()
    r = post_q(good(c, h), role=role)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    assert _count(rows, c) == 0


# @trace FR-QUAL-01, FR-QUAL-02
@tc("TC-FR-QUAL-01-07-IT", "TC-FR-QUAL-02-03-IT")
@pytest.mark.parametrize("who", ["h_b", "h_lonely"])
def test_other_farm_or_no_membership_is_403(tc, who, post_q, world, scene, good, rows):
    c, h = scene()
    r = post_q(good(c, h), headers=world[who])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    assert _count(rows, c) == 0


# @trace FR-QUAL-01
def test_no_token_is_401(client, scene, good):
    c, h = scene()
    assert client.post(QUALITY_TESTS, json=good(c, h)).status_code == 401


# @trace FR-QUAL-01
@tc("TC-FR-QUAL-01-10-IT")
def test_accept_register_linked_to_harvest_with_grade_and_whole_grain(tc, post_q, scene, good, grades, rows):
    c, h = scene()
    r = post_q(good(c, h, official_grade_detail_id=grades["GRADE1"]), role="FARM_MANAGER")
    assert r.status_code == 201, r.text
    j = r.json()
    assert str(j["harvest_log_id"]) == str(h["harvest_log_id"]) and j["whole_grain_rate"] == 85.5
    assert str(j["official_grade_detail_id"]) == grades["GRADE1"]
    (row,) = rows("SELECT harvest_log_id, official_grade_detail_id FROM quality_test WHERE quality_test_id=%s",
                  (j["quality_test_id"],))
    assert str(row["harvest_log_id"]) == str(h["harvest_log_id"])


# @trace FR-QUAL-01
@tc("TC-FR-QUAL-01-10-IT")
def test_accept_without_harvest_is_400(tc, post_q, scene, good, rows):
    c, h = scene()
    r = post_q(good(c, h, harvest_log_id=ABSENT))
    assert r.status_code == 400 and "harvest_log_id" in field_errors(r), r.text
    assert _count(rows, c) == 0


# @trace FR-QUAL-01
def test_harvest_of_another_farm_looks_like_no_harvest(post_q, scene, good, mk_cycle, mk_harvest, rows):
    c, _ = scene()
    other_h = mk_harvest(mk_cycle(farm="B"))
    r = post_q(good(c, other_h))
    assert r.status_code == 400 and "harvest_log_id" in field_errors(r), r.text  # no existence hint across farms
    assert _count(rows, c) == 0


# @trace FR-QUAL-01
def test_cycle_different_from_the_harvests_is_422(post_q, scene, good, mk_cycle, rows):
    c, h = scene()
    other_cycle = mk_cycle()
    r = post_q(good(other_cycle, h))
    assert r.status_code == 422, r.text
    assert _count(rows, other_cycle) == 0 and _count(rows, c) == 0


# @trace FR-QUAL-01
def test_unknown_or_foreign_cycle_is_403(post_q, scene, good, mk_cycle):
    c, h = scene()
    foreign = mk_cycle(farm="B")
    assert post_q(good(foreign, h)).status_code == 403
    assert post_q(good(c, h, crop_cycle_id="2027-NOPE-RICE-X-Y-0001")).status_code == 403


# @trace FR-QUAL-01
def test_cancelled_harvest_cannot_be_tested(post_q, mk_cycle, mk_harvest, good, rows):
    c = mk_cycle()
    h = mk_harvest(c, cancelled=True)
    r = post_q(good(c, h))
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert _count(rows, c) == 0


# @trace FR-QUAL-01
def test_closed_month_is_409_closed_period_before_other_checks(post_q, lock_month, scene, good, rows):
    c, h = scene()
    lock_month("2027-05")
    r = post_q(good(c, h))
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    # the close check comes before the reference checks: a missing harvest in a closed month is still CLOSED_PERIOD
    r2 = post_q(good(c, h, harvest_log_id=ABSENT))
    assert r2.status_code == 409 and r2.json()["error_code"] == "CLOSED_PERIOD", r2.text
    assert _count(rows, c) == 0


# @trace FR-QUAL-01
def test_closed_season_is_409_closed_period(post_q, lock_season, scene, good):
    c, h = scene()
    lock_season(c)
    r = post_q(good(c, h))
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text


# @trace FR-QUAL-02
@tc("TC-FR-QUAL-02-06-IT")
def test_both_grade_systems_register_and_read_back(tc, post_q, client, world, scene, good, grades, buyer_grade):
    c, h = scene()
    for body_extra, key, expect in (
        ({"official_grade_detail_id": grades["PREMIUM"]}, "official_grade", "PREMIUM"),
        ({"buyer_grade_detail_id": buyer_grade}, "buyer_grade", "BUYER_A"),
        ({"official_grade_detail_id": grades["GRADE2"], "buyer_grade_detail_id": buyer_grade}, "official_grade",
         "GRADE2"),
    ):
        r = post_q(good(c, h, **body_extra))
        assert r.status_code == 201, r.text
        assert r.json()[key]["detail_code"] == expect
        g = client.get(f"{QUALITY_TESTS}/{r.json()['quality_test_id']}", headers=world["h"]["FARM_MANAGER"])
        assert g.status_code == 200 and g.json()[key]["detail_code"] == expect


# @trace FR-QUAL-02
@tc("TC-FR-QUAL-02-06-IT")
@pytest.mark.parametrize("field", ["official_grade_detail_id", "buyer_grade_detail_id"])
def test_grade_of_the_other_system_is_400(tc, field, post_q, scene, good, grades, buyer_grade, rows):
    c, h = scene()
    wrong = buyer_grade if field == "official_grade_detail_id" else grades["GRADE1"]
    r = post_q(good(c, h, **{field: wrong}))
    assert r.status_code == 400 and field in field_errors(r), r.text
    assert _count(rows, c) == 0


# @trace FR-QUAL-02
@pytest.mark.parametrize("field", ["official_grade_detail_id", "buyer_grade_detail_id"])
def test_grade_must_be_a_detail_of_the_grade_system(field, post_q, scene, good, grades, rows):
    c, h = scene()
    other = rows("""SELECT d.detail_id FROM code_detail d JOIN code_category c USING (category_id)
                     WHERE c.category_group <> 'QUALITY_GRADE_SYSTEM' LIMIT 1""")[0]["detail_id"]
    for bad in (str(other), ABSENT, grades["OFFICIAL"], grades["BUYER"]):  # not a grade, absent, the system itself
        r = post_q(good(c, h, **{field: bad}))
        assert r.status_code == 400 and field in field_errors(r), (bad, r.text)
    assert _count(rows, c) == 0


# @trace FR-QUAL-02
def test_deactivated_or_deprecated_grade_is_400(post_q, scene, good, grades, rows):
    c, h = scene()
    rows("UPDATE code_detail SET is_active = FALSE WHERE detail_id = %s", (grades["GRADE2"],))
    try:
        r = post_q(good(c, h, official_grade_detail_id=grades["GRADE2"]))
        assert r.status_code == 400 and "official_grade_detail_id" in field_errors(r), r.text
    finally:
        rows("UPDATE code_detail SET is_active = TRUE WHERE detail_id = %s", (grades["GRADE2"],))
    assert _count(rows, c) == 0


# @trace FR-QUAL-02
def test_record_without_any_grade_is_allowed_and_shows_none(post_q, scene, good):
    c, h = scene()
    r = post_q(good(c, h))
    assert r.status_code == 201
    j = r.json()
    assert j["official_grade_detail_id"] is None and j["buyer_grade_detail_id"] is None
    assert j["official_grade"] is None and j["buyer_grade"] is None


# @trace FR-QUAL-01
def test_two_tests_for_one_harvest_are_allowed(post_q, scene, good, rows):
    c, h = scene()
    assert post_q(good(c, h)).status_code == 201
    assert post_q(good(c, h, test_date="2027-05-11")).status_code == 201
    assert _count(rows, c) == 2
