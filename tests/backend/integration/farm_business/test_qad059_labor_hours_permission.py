"""Day-conversion hours permission (WO-230; QA-D-059; ADR-0177 decision 5; FR-LABOR-02, FR-LABOR-03).

``PATCH /farm-businesses/{id}``: ``labor_hours_per_day`` alone may be saved by a holder of LABOR_MANAGE (FARM_OWNER,
FARM_MANAGER). Every other field keeps ACCOUNT_MANAGE (FARM_OWNER, ACCOUNT_MANAGER). The LABOR_MANAGE-only caller gets
back only ``farm_business_id``, ``labor_hours_per_day`` and ``updated_at``.
Not done here (reported in RESULT-WO-230): reading the value through ``GET /farm-businesses/{id}`` for FARM_MANAGER;
TC-FR-AUTH-06-04 still names FM among the roles refused on that route.
"""
from __future__ import annotations

import pytest
from farm_tcmark import login

API = "/api/v1/farm-businesses"

# @trace FR-LABOR-02, FR-LABOR-03


def _hours(rows, fid):
    return float(rows("SELECT labor_hours_per_day AS h FROM farm_business WHERE farm_business_id = %s", (fid,))[0]["h"])


def _audits(rows, fid):
    return rows("SELECT * FROM audit_log WHERE entity_type='farm_business' AND entity_id=%s AND action_type='UPDATE'",
                (fid,))


def test_QAD059_farm_manager_saves_the_hours_and_sees_only_that_field(client, member, farm, rows):
    fid = farm["farm_business_id"]
    fm = member("FARM_MANAGER", fid)
    r = client.patch(f"{API}/{fid}", json={"labor_hours_per_day": 6.5, "reason": "농장 하루 작업시간 조정"},
                     headers=login(client, fm))
    assert r.status_code == 200, r.text
    body = r.json()
    assert set(body) == {"farm_business_id", "labor_hours_per_day", "updated_at"} and body["labor_hours_per_day"] == 6.5
    assert _hours(rows, fid) == 6.5
    (a,) = _audits(rows, fid)
    assert a["reason"] == "농장 하루 작업시간 조정" and a["before_value"] and a["after_value"]
    assert str(a["performed_by"]) == str(fm["app_user_id"])


def test_QAD059_the_owner_keeps_the_full_response(client, owner, farm, rows):
    fid = farm["farm_business_id"]
    r = client.patch(f"{API}/{fid}", json={"labor_hours_per_day": 7, "reason": "조정"}, headers=login(client, owner))
    assert r.status_code == 200 and "business_name" in r.json() and r.json()["labor_hours_per_day"] == 7


def test_QAD059_account_manager_keeps_the_account_rule(client, member, farm, rows):
    fid = farm["farm_business_id"]
    am = member("ACCOUNT_MANAGER", fid)
    r = client.patch(f"{API}/{fid}", json={"business_name": "새 이름", "labor_hours_per_day": 5, "reason": "r"},
                     headers=login(client, am))
    assert r.status_code == 200 and r.json()["business_name"] == "새 이름", r.text


@pytest.mark.parametrize("body", [
    {"business_name": "해킹", "reason": "r"},
    {"business_name": "해킹", "labor_hours_per_day": 6, "reason": "r"},
    {"labor_hours_per_day": 6, "reason": "r", "business_type": "CORPORATE_FARM"},
    {"labor_hours_per_day": 6, "reason": "r", "representative_user_id": "someone"},
    {"labor_hours_per_day": 6, "reason": "r", "location": None},
    {"reason": "r"},
    {},
])
def test_QAD059_farm_manager_cannot_change_any_other_field(client, member, farm, rows, body):
    fid = farm["farm_business_id"]
    before = rows("SELECT * FROM farm_business WHERE farm_business_id = %s", (fid,))[0]
    n = len(_audits(rows, fid))
    r = client.patch(f"{API}/{fid}", json=body, headers=login(client, member("FARM_MANAGER", fid)))
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    assert rows("SELECT * FROM farm_business WHERE farm_business_id = %s", (fid,))[0] == before
    assert len(_audits(rows, fid)) == n


@pytest.mark.parametrize("role", ["FIELD_WORKER", "SALES_MANAGER", "CONSULTANT"])
def test_QAD059_roles_without_labor_manage_are_refused(client, member, farm, rows, role):
    fid = farm["farm_business_id"]
    before = _hours(rows, fid)
    r = client.patch(f"{API}/{fid}", json={"labor_hours_per_day": 3, "reason": "r"}, headers=login(client, member(role, fid)))
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    assert _hours(rows, fid) == before


def test_QAD059_a_manager_of_another_account_is_refused(client, member, farm, farm_b, rows):
    other = member("FARM_MANAGER", farm_b["farm_business_id"])
    fid = farm["farm_business_id"]
    before = _hours(rows, fid)
    r = client.patch(f"{API}/{fid}", json={"labor_hours_per_day": 3, "reason": "r"}, headers=login(client, other))
    assert r.status_code == 403 and _hours(rows, fid) == before


def test_QAD059_validation_reason_null_and_lock_apply_to_the_manager_too(client, member, farm, rows):
    fid = farm["farm_business_id"]
    h = login(client, member("FARM_MANAGER", fid))
    before = _hours(rows, fid)
    for body in ({"labor_hours_per_day": 6}, {"labor_hours_per_day": 0, "reason": "r"},
                 {"labor_hours_per_day": 25, "reason": "r"}, {"labor_hours_per_day": None, "reason": "r"}):
        r = client.patch(f"{API}/{fid}", json=body, headers=h)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (body, r.text)
    stale = client.patch(f"{API}/{fid}", json={"labor_hours_per_day": 6, "reason": "r",
                                                "expected_updated_at": "2000-01-01T00:00:00+00:00"}, headers=h)
    assert stale.status_code == 409 and stale.json()["error_code"] == "CONCURRENT_UPDATE", stale.text
    assert _hours(rows, fid) == before
    assert client.patch(f"{API}/{fid}", json={"labor_hours_per_day": 6, "reason": "r"}).status_code == 401


def test_QAD059_malformed_bodies_are_not_a_500(client, member, farm):
    fid = farm["farm_business_id"]
    h = login(client, member("FARM_MANAGER", fid))
    for raw in (b"not json", b"[1,2]", b"null"):
        r = client.patch(f"{API}/{fid}", content=raw, headers={**h, "Content-Type": "application/json"})
        assert r.status_code in (400, 403, 422), (raw, r.status_code)


# ---- read side: GET /farm-businesses/{id}/labor-settings (coordinator decision, WO-230 follow-up) ------------------

@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER"])
def test_QAD059_labor_settings_read_by_labor_manage_holders(client, member, farm, role, rows):
    fid = farm["farm_business_id"]
    r = client.get(f"{API}/{fid}/labor-settings", headers=login(client, member(role, fid)))
    assert r.status_code == 200, r.text
    assert set(r.json()) == {"farm_business_id", "labor_hours_per_day", "updated_at"}
    assert r.json()["farm_business_id"] == str(fid) and r.json()["labor_hours_per_day"] == _hours(rows, fid)


def test_QAD059_labor_settings_follows_a_saved_value(client, member, farm):
    fid = farm["farm_business_id"]
    h = login(client, member("FARM_MANAGER", fid))
    assert client.patch(f"{API}/{fid}", json={"labor_hours_per_day": 6.5, "reason": "조정"}, headers=h).status_code == 200
    assert client.get(f"{API}/{fid}/labor-settings", headers=h).json()["labor_hours_per_day"] == 6.5


@pytest.mark.parametrize("role", ["FIELD_WORKER", "SALES_MANAGER", "CONSULTANT", "ACCOUNT_MANAGER"])
def test_QAD059_labor_settings_refused_without_labor_manage(client, member, farm, role):
    fid = farm["farm_business_id"]
    r = client.get(f"{API}/{fid}/labor-settings", headers=login(client, member(role, fid)))
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text


def test_QAD059_labor_settings_other_account_unknown_id_and_anonymous(client, member, farm, farm_b):
    fid = farm["farm_business_id"]
    outsider = login(client, member("FARM_MANAGER", farm_b["farm_business_id"]))
    assert client.get(f"{API}/{fid}/labor-settings", headers=outsider).status_code == 403
    nobody = "00000000-0000-0000-0000-000000000000"
    assert client.get(f"{API}/{nobody}/labor-settings", headers=outsider).status_code in (403, 404)
    assert client.get(f"{API}/{fid}/labor-settings").status_code == 401
    assert client.get(f"{API}/not-a-uuid/labor-settings", headers=outsider).status_code in (400, 403, 404, 422)
