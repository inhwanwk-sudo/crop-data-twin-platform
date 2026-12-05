"""POST /quality-tests/{id}/grade-changes, GET /quality-grade-changes, GET /quality-tests/{id}/history (FR-QUAL-04;
ADR-0013, ADR-0056, ADR-0105, ADR-0054, ADR-0178 section 1; API spec Extended v1.10 section 4).

@trace FR-QUAL-04
"""

from __future__ import annotations

import pytest
from qc_tcmark import CHANGES, NOBODY, QUALITY_TESTS, field_errors, tc


def _hist(rows, qid):
    return rows("SELECT * FROM quality_test_history WHERE quality_test_id=%s ORDER BY changed_at", (qid,))


def _audit(rows, hid, action="CREATE"):
    return rows("SELECT * FROM audit_log WHERE entity_type='quality_test_history' AND entity_id=%s AND action_type=%s",
                (hid, action))


# ---- request (TC-FR-QUAL-04-10, -11, -12) ---------------------------------------------------------------------------

# @trace FR-QUAL-04
@tc("TC-FR-QUAL-04-10-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER"])
def test_request_by_permitted_roles_creates_a_pending_row_with_server_filled_codes(
    tc, role, mk_test, request_change, grades, world, rows
):
    _, q = mk_test(official="GRADE1")
    r = request_change(q["quality_test_id"], "OFFICIAL", grades["PREMIUM"], reason="재검사 결과", role=role)
    assert r.status_code == 201, r.text
    j = r.json()
    assert j["approval_status"] == "PENDING" and j["grade_type"] == "OFFICIAL" and j["reason"] == "재검사 결과"
    (row,) = _hist(rows, q["quality_test_id"])
    assert str(row["history_id"]) == j["history_id"]
    assert str(row["previous_grade_detail_id"]) == grades["GRADE1"] and str(row["new_grade_detail_id"]) == grades["PREMIUM"]
    assert row["previous_grade_code"] == "GRADE1" and row["new_grade_code"] == "PREMIUM"  # filled by the server
    assert str(row["changed_by"]) == str(world["users"][role]["app_user_id"])
    assert row["approved_by"] is None and row["approved_at"] is None
    (t,) = rows("SELECT official_grade_detail_id FROM quality_test WHERE quality_test_id=%s", (q["quality_test_id"],))
    assert str(t["official_grade_detail_id"]) == grades["GRADE1"]  # the grade moves only on approval


@tc("TC-FR-QUAL-04-10-IT")
def test_buyer_grade_request_and_a_test_without_a_previous_grade(
    tc, mk_test, request_change, buyer_grades, rows
):
    _, q = mk_test(official=None, buyer=buyer_grades[0])
    r = request_change(q["quality_test_id"], "BUYER", buyer_grades[1])
    assert r.status_code == 201, r.text
    assert r.json()["previous_grade_code"] == "QC_BUYER_A" and r.json()["new_grade_code"] == "QC_BUYER_B"
    _, q2 = mk_test(official=None)  # no official grade yet: the previous side is empty
    r2 = request_change(q2["quality_test_id"], "OFFICIAL", rows(
        "SELECT detail_id FROM code_detail WHERE detail_code='PREMIUM'")[0]["detail_id"])
    assert r2.status_code == 201 and r2.json()["previous_grade_detail_id"] is None


@tc("TC-FR-QUAL-04-11-IT")
@pytest.mark.parametrize("omit", ["grade_type", "new_grade_detail_id", "reason"])
def test_missing_required_field_is_400(tc, omit, mk_test, client, world, grades, rows):
    _, q = mk_test()
    body = {"grade_type": "OFFICIAL", "new_grade_detail_id": grades["PREMIUM"], "reason": "사유"}
    body.pop(omit)
    r = client.post(f"{QUALITY_TESTS}/{q['quality_test_id']}/grade-changes", json=body, headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert omit in field_errors(r)
    assert _hist(rows, q["quality_test_id"]) == []


@tc("TC-FR-QUAL-04-11-IT")
@pytest.mark.parametrize("field,value", [
    ("grade_type", "__INVALID__"), ("grade_type", "official"), ("new_grade_detail_id", "not-a-uuid"),
    ("reason", ""), ("reason", "   "), ("reason", "x" * 501), ("reason", 5),
])
def test_format_violations_are_400(tc, field, value, mk_test, client, world, grades, rows):
    _, q = mk_test()
    body = {"grade_type": "OFFICIAL", "new_grade_detail_id": grades["PREMIUM"], "reason": "사유", field: value}
    r = client.post(f"{QUALITY_TESTS}/{q['quality_test_id']}/grade-changes", json=body, headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert field in field_errors(r)
    assert _hist(rows, q["quality_test_id"]) == []


@tc("TC-FR-QUAL-04-11-IT")
def test_server_owned_fields_are_refused(tc, mk_test, client, world, grades, rows):
    _, q = mk_test()
    body = {"grade_type": "OFFICIAL", "new_grade_detail_id": grades["PREMIUM"], "reason": "x",
            "approval_status": "APPROVED", "changed_by": world["users"]["FARM_OWNER"]["app_user_id"]}
    r = client.post(f"{QUALITY_TESTS}/{q['quality_test_id']}/grade-changes", json=body, headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 400, r.text
    assert _hist(rows, q["quality_test_id"]) == []


@tc("TC-FR-QUAL-04-12-IT")
def test_reason_is_required_and_the_audit_row_has_actor_role_reason_and_values(
    tc, mk_test, request_change, grades, world, rows
):
    _, q = mk_test()
    assert request_change(q["quality_test_id"], "OFFICIAL", grades["PREMIUM"], reason=None).status_code == 400
    assert _hist(rows, q["quality_test_id"]) == []
    r = request_change(q["quality_test_id"], "OFFICIAL", grades["PREMIUM"], reason="재검사", role="FARM_MANAGER")
    assert r.status_code == 201, r.text
    (a,) = _audit(rows, r.json()["history_id"])
    assert str(a["performed_by"]) == str(world["users"]["FARM_MANAGER"]["app_user_id"])
    assert a["actor_role"] == "FARM_MANAGER" and a["reason"] == "재검사"
    assert a["after_value"]["approval_status"] == "PENDING" and a["after_value"]["new_grade_code"] == "PREMIUM"
    assert "before_value" in a  # create: no earlier state


@tc("TC-FR-QUAL-04-10-IT")
@pytest.mark.parametrize("role", ["FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"])
def test_roles_without_quality_create_are_403(tc, role, mk_test, request_change, grades, rows):
    _, q = mk_test()
    r = request_change(q["quality_test_id"], "OFFICIAL", grades["PREMIUM"], role=role)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert _hist(rows, q["quality_test_id"]) == []


@tc("TC-FR-QUAL-04-10-IT")
@pytest.mark.parametrize("who", ["h_b", "h_lonely"])
def test_other_farm_and_no_membership_are_403_unknown_is_403_malformed_is_404(
    tc, who, mk_test, request_change, grades, world, rows
):
    _, q = mk_test()
    r = request_change(q["quality_test_id"], "OFFICIAL", grades["PREMIUM"], headers=world[who])
    assert r.status_code == 403
    assert request_change(NOBODY, "OFFICIAL", grades["PREMIUM"]).status_code == 403
    assert request_change("abc", "OFFICIAL", grades["PREMIUM"]).status_code == 404
    assert _hist(rows, q["quality_test_id"]) == []


# ---- business rules -------------------------------------------------------------------------------------------------

@tc("TC-FR-QUAL-04-10-IT")
def test_a_second_pending_request_of_the_same_type_is_409_and_the_other_type_is_free(
    tc, mk_test, request_change, grades, buyer_grades, rows
):
    _, q = mk_test()
    assert request_change(q["quality_test_id"], "OFFICIAL", grades["PREMIUM"]).status_code == 201
    dup = request_change(q["quality_test_id"], "OFFICIAL", grades["GRADE2"], role="FARM_OWNER")
    assert dup.status_code == 409 and dup.json()["error_code"] == "CONFLICT", dup.text
    assert len(_hist(rows, q["quality_test_id"])) == 1
    assert request_change(q["quality_test_id"], "BUYER", buyer_grades[0]).status_code == 201  # BUYER is separate
    assert len(_hist(rows, q["quality_test_id"])) == 2


@tc("TC-FR-QUAL-04-10-IT")
def test_after_the_pending_request_is_settled_a_new_one_is_allowed(
    tc, mk_test, request_change, decide, grades, rows
):
    _, q = mk_test()
    first = request_change(q["quality_test_id"], "OFFICIAL", grades["PREMIUM"]).json()
    assert decide(first["history_id"], "reject", body={"reason": "근거 부족"}).status_code == 200
    assert request_change(q["quality_test_id"], "OFFICIAL", grades["GRADE2"]).status_code == 201


@tc("TC-FR-QUAL-04-10-IT")
def test_two_parallel_requests_create_one_pending_row(tc, mk_test, grades, client, world, rows):
    from concurrent.futures import ThreadPoolExecutor

    _, q = mk_test()
    url = f"{QUALITY_TESTS}/{q['quality_test_id']}/grade-changes"
    body = {"grade_type": "OFFICIAL", "new_grade_detail_id": grades["PREMIUM"], "reason": "병렬"}

    def go(_):
        return client.post(url, json=body, headers=world["h"]["FARM_MANAGER"]).status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        codes = sorted(pool.map(go, range(4)))
    assert codes == [201, 409, 409, 409]
    assert len(_hist(rows, q["quality_test_id"])) == 1


@tc("TC-FR-QUAL-04-10-IT")
def test_same_grade_as_the_current_one_is_422(tc, mk_test, request_change, grades, rows):
    _, q = mk_test(official="GRADE1")
    r = request_change(q["quality_test_id"], "OFFICIAL", grades["GRADE1"])
    assert r.status_code == 422, r.text
    assert _hist(rows, q["quality_test_id"]) == []


@tc("TC-FR-QUAL-04-10-IT")
def test_grade_of_the_other_system_or_not_a_grade_is_400(
    tc, mk_test, request_change, grades, buyer_grades, rows
):
    _, q = mk_test()
    wrong = request_change(q["quality_test_id"], "OFFICIAL", buyer_grades[0])
    assert wrong.status_code == 400 and "new_grade_detail_id" in field_errors(wrong)
    system = request_change(q["quality_test_id"], "OFFICIAL", grades["OFFICIAL"])  # the system row, not a grade
    assert system.status_code == 400
    unknown = request_change(q["quality_test_id"], "OFFICIAL", NOBODY)
    assert unknown.status_code == 400
    assert _hist(rows, q["quality_test_id"]) == []


@tc("TC-FR-QUAL-04-10-IT")
def test_a_cancelled_test_takes_no_request(tc, mk_test, request_change, grades, client, world, rows):
    _, q = mk_test()
    c = client.post(f"{QUALITY_TESTS}/{q['quality_test_id']}/cancel", json={"reason": "오염"},
                    headers=world["h"]["FARM_OWNER"])
    assert c.status_code == 200, c.text
    r = request_change(q["quality_test_id"], "OFFICIAL", grades["PREMIUM"])
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert _hist(rows, q["quality_test_id"]) == []


@tc("TC-FR-QUAL-04-10-IT")
def test_closed_month_is_409_closed_period_before_the_duplicate_check(
    tc, mk_test, request_change, grades, lock_month, rows
):
    _, q = mk_test(test_date="2027-06-10")
    assert request_change(q["quality_test_id"], "OFFICIAL", grades["PREMIUM"]).status_code == 201
    lock_month("2027-06")
    r = request_change(q["quality_test_id"], "OFFICIAL", grades["GRADE2"])  # would be a duplicate 409 otherwise
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    assert len(_hist(rows, q["quality_test_id"])) == 1


@tc("TC-FR-QUAL-04-10-IT")
def test_closed_season_is_409_closed_period(tc, mk_test, request_change, grades, lock_season, rows):
    c, q = mk_test()
    lock_season(c)
    r = request_change(q["quality_test_id"], "OFFICIAL", grades["PREMIUM"])
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    assert _hist(rows, q["quality_test_id"]) == []


# ---- reads (TC-FR-QUAL-04-02, -03) ----------------------------------------------------------------------------------

@tc("TC-FR-QUAL-04-02-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER", "SALES_MANAGER", "CONSULTANT"])
def test_pending_list_for_roles_with_quality_view(tc, role, pending, client, world):
    _, q, h = pending
    r = client.get(f"{CHANGES}?status=PENDING&farm_business_id={world['fid']}", headers=world["h"][role])
    assert r.status_code == 200, r.text
    items = [i for i in r.json()["items"] if i["history_id"] == h["history_id"]]
    assert len(items) == 1
    i = items[0]
    assert i["quality_test_id"] == q["quality_test_id"] and i["grade_type"] == "OFFICIAL"
    assert i["new_grade_code"] == "PREMIUM" and i["approval_status"] == "PENDING"
    assert i["requested_by"] == str(world["users"]["FARM_MANAGER"]["app_user_id"])
    assert i["crop_cycle_id"] == q["crop_cycle_id"]
    assert {"items", "total", "limit", "offset"} <= set(r.json())


@tc("TC-FR-QUAL-04-02-IT")
def test_pending_list_shows_only_pending_by_default_and_filters_by_status(
    tc, pending, decide, client, world
):
    _, _q, h = pending
    decide(h["history_id"], "reject", body={"reason": "아님"})
    url = f"{CHANGES}?farm_business_id={world['fid']}"
    default = client.get(url, headers=world["h"]["FARM_OWNER"]).json()["items"]
    assert h["history_id"] not in [i["history_id"] for i in default]
    rejected = client.get(url + "&status=REJECTED", headers=world["h"]["FARM_OWNER"]).json()["items"]
    assert h["history_id"] in [i["history_id"] for i in rejected]
    bad = client.get(url + "&status=BOGUS", headers=world["h"]["FARM_OWNER"])
    assert bad.status_code == 400 and bad.json()["error_code"] == "INVALID_QUERY"


@tc("TC-FR-QUAL-04-02-IT")
def test_pending_list_paginates_and_never_shows_another_farm(tc, pending, client, world):
    r = client.get(f"{CHANGES}?farm_business_id={world['fid']}&limit=1&offset=0", headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 200 and len(r.json()["items"]) <= 1 and r.json()["limit"] == 1
    assert client.get(f"{CHANGES}?farm_business_id={world['fid']}&limit=501",
                      headers=world["h"]["FARM_OWNER"]).status_code == 400
    other = client.get(f"{CHANGES}?farm_business_id={world['fid_b']}", headers=world["h"]["FARM_OWNER"])
    assert other.status_code == 403  # the caller has no membership in farm B
    ours = client.get(f"{CHANGES}?farm_business_id={world['fid_b']}", headers=world["h_b"])
    assert ours.status_code == 200 and ours.json()["items"] == []


@tc("TC-FR-QUAL-04-02-IT")
@pytest.mark.parametrize("role", ["FIELD_WORKER", "ACCOUNT_MANAGER", "SYS_ADMIN"])
def test_pending_list_roles_without_quality_view_are_403(tc, role, pending, client, world):
    r = client.get(f"{CHANGES}?farm_business_id={world['fid']}", headers=world["h"][role])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"


@tc("TC-FR-QUAL-04-02-IT")
def test_pending_list_without_a_farm_is_400_and_without_token_401(tc, client, world):
    assert client.get(CHANGES, headers=world["h"]["FARM_OWNER"]).status_code == 400
    assert client.get(CHANGES).status_code == 401


@tc("TC-FR-QUAL-04-03-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER", "SALES_MANAGER", "CONSULTANT"])
def test_history_of_a_test_lists_its_requests_oldest_first(
    tc, role, mk_test, request_change, decide, grades, buyer_grades, client, world
):
    _, q = mk_test()
    first = request_change(q["quality_test_id"], "OFFICIAL", grades["PREMIUM"]).json()
    decide(first["history_id"], "reject", body={"reason": "아님"})
    second = request_change(q["quality_test_id"], "BUYER", buyer_grades[0]).json()
    r = client.get(f"{QUALITY_TESTS}/{q['quality_test_id']}/history", headers=world["h"][role])
    assert r.status_code == 200, r.text
    items = r.json()["items"]
    assert [i["history_id"] for i in items] == [first["history_id"], second["history_id"]]
    assert items[0]["approval_status"] == "REJECTED" and items[1]["approval_status"] == "PENDING"


@tc("TC-FR-QUAL-04-03-IT")
@pytest.mark.parametrize("role", ["FIELD_WORKER", "ACCOUNT_MANAGER", "SYS_ADMIN"])
def test_history_roles_without_quality_view_are_403(tc, role, mk_test, client, world):
    _, q = mk_test()
    r = client.get(f"{QUALITY_TESTS}/{q['quality_test_id']}/history", headers=world["h"][role])
    assert r.status_code == 403


@tc("TC-FR-QUAL-04-03-IT")
def test_history_other_farm_unknown_and_malformed_ids(tc, mk_test, client, world):
    _, q = mk_test()
    assert client.get(f"{QUALITY_TESTS}/{q['quality_test_id']}/history", headers=world["h_b"]).status_code == 403
    assert client.get(f"{QUALITY_TESTS}/{q['quality_test_id']}/history", headers=world["h_lonely"]).status_code == 403
    assert client.get(f"{QUALITY_TESTS}/{NOBODY}/history", headers=world["h"]["FARM_OWNER"]).status_code == 403
    assert client.get(f"{QUALITY_TESTS}/abc/history", headers=world["h"]["FARM_OWNER"]).status_code == 404
    assert client.get(f"{QUALITY_TESTS}/{q['quality_test_id']}/history").status_code == 401


def test_the_history_of_a_test_without_requests_is_an_empty_list(mk_test, client, world):
    _, q = mk_test()
    r = client.get(f"{QUALITY_TESTS}/{q['quality_test_id']}/history", headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 200
    items = r.json()["items"]
    assert items == []
