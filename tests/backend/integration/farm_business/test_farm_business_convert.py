"""POST /farm-businesses/{id}/convert and the FARM_STARTUP_PREP restriction (FR-AUTH-15, FR-AUTH-06; ADR-0032).

Permission ACCOUNT_CONVERT (FARM_OWNER, ACCOUNT_MANAGER). A prep account becomes one of the four formal types once, with
history in ``audit_log``; there is no way back. The prep restriction is a state check usable by any endpoint
(``require_operational_account``); it is exercised here through test-only routes because the W3 sales/settlement
endpoints do not exist yet. Real PostgreSQL (PD-21).
"""
from __future__ import annotations

import pytest
from farm_tcmark import login, tc

API = "/api/v1/farm-businesses"
FORMAL = ["INDIVIDUAL_FARMER", "INDIVIDUAL_BUSINESS_FARMER", "CORPORATE_FARM", "JOINT_FARMING_ORG"]
DENIED = ["FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "CONSULTANT"]


def _type(rows, fid) -> str:
    return rows("SELECT business_type FROM farm_business WHERE farm_business_id = %s", (fid,))[0]["business_type"]


# @trace FR-AUTH-15
@tc("TC-FR-AUTH-15-01-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "ACCOUNT_MANAGER"])
def test_prep_account_is_converted_by_permitted_roles(tc, client, make_user, make_farm, member, rows, role):
    owner = make_user(role="FARM_OWNER")
    prep = make_farm(owner, business_type="FARM_STARTUP_PREP")
    fid = prep["farm_business_id"]
    u = owner if role == "FARM_OWNER" else member(role, fid)
    r = client.post(f"{API}/{fid}/convert", json={"business_type": "INDIVIDUAL_BUSINESS_FARMER"}, headers=login(client, u))
    assert r.status_code == 200, r.text
    assert r.json()["business_type"] == "INDIVIDUAL_BUSINESS_FARMER" and r.json()["farm_business_id"] == str(fid)
    assert _type(rows, fid) == "INDIVIDUAL_BUSINESS_FARMER"


# @trace FR-AUTH-15
@tc("TC-FR-AUTH-15-06-IT")
def test_conversion_is_recorded_in_audit_history(tc, client, make_user, make_farm, rows):
    owner = make_user(role="FARM_OWNER")
    fid = make_farm(owner, business_type="FARM_STARTUP_PREP")["farm_business_id"]
    r = client.post(f"{API}/{fid}/convert", json={"business_type": "CORPORATE_FARM", "reason": "경영체 등록 완료"},
                    headers=login(client, owner))
    assert r.status_code == 200
    aud = rows("SELECT * FROM audit_log WHERE entity_type = 'farm_business' AND entity_id = %s AND action_type = 'CONVERT'",
               (fid,))
    assert len(aud) == 1
    assert aud[0]["before_value"]["business_type"] == "FARM_STARTUP_PREP"
    assert aud[0]["after_value"]["business_type"] == "CORPORATE_FARM"
    assert aud[0]["performed_by"] == owner["app_user_id"] and aud[0]["actor_role"] == "FARM_OWNER"
    assert aud[0]["reason"] == "경영체 등록 완료"


# @trace FR-AUTH-15
@tc("TC-FR-AUTH-15-02-IT", "TC-FR-AUTH-15-06-IT")
def test_converting_a_formal_account_or_twice_is_409_and_nothing_changes(tc, client, make_user, make_farm, rows):
    owner = make_user(role="FARM_OWNER")
    h = login(client, owner)
    formal = make_farm(owner, business_type="INDIVIDUAL_FARMER")["farm_business_id"]
    n = rows("SELECT count(*) AS n FROM audit_log")[0]["n"]
    r = client.post(f"{API}/{formal}/convert", json={"business_type": "CORPORATE_FARM"}, headers=h)
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert _type(rows, formal) == "INDIVIDUAL_FARMER" and rows("SELECT count(*) AS n FROM audit_log")[0]["n"] == n
    prep = make_farm(owner, business_type="FARM_STARTUP_PREP")["farm_business_id"]
    assert client.post(f"{API}/{prep}/convert", json={"business_type": "CORPORATE_FARM"}, headers=h).status_code == 200
    again = client.post(f"{API}/{prep}/convert", json={"business_type": "INDIVIDUAL_FARMER"}, headers=h)
    assert again.status_code == 409 and again.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert _type(rows, prep) == "CORPORATE_FARM"


# @trace FR-AUTH-15
@tc("TC-FR-AUTH-15-06-IT")
def test_there_is_no_way_back_to_prep(tc, client, make_user, make_farm, rows):
    owner = make_user(role="FARM_OWNER")
    h = login(client, owner)
    fid = make_farm(owner, business_type="FARM_STARTUP_PREP")["farm_business_id"]
    assert client.post(f"{API}/{fid}/convert", json={"business_type": "INDIVIDUAL_FARMER"}, headers=h).status_code == 200
    # converting "into" prep is a bad request, and PATCH cannot revert either (409, see the read/update tests)
    r = client.post(f"{API}/{fid}/convert", json={"business_type": "FARM_STARTUP_PREP"}, headers=h)
    assert r.status_code in (400, 409)
    assert client.patch(f"{API}/{fid}", json={"business_type": "FARM_STARTUP_PREP", "reason": "r"},
                        headers=h).status_code == 409
    assert _type(rows, fid) == "INDIVIDUAL_FARMER"


# @trace FR-AUTH-15
@tc("TC-FR-AUTH-15-01-IT")
@pytest.mark.parametrize(
    "body",
    [{}, {"business_type": ""}, {"business_type": "FARM_STARTUP_PREP"}, {"business_type": "개인 농업인"},
     {"business_type": None}, {"business_type": "CORPORATE_FARM", "extra": 1}],
)
def test_conversion_needs_a_formal_target_type(tc, client, make_user, make_farm, rows, body):
    owner = make_user(role="FARM_OWNER")
    fid = make_farm(owner, business_type="FARM_STARTUP_PREP")["farm_business_id"]
    r = client.post(f"{API}/{fid}/convert", json=body, headers=login(client, owner))
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert _type(rows, fid) == "FARM_STARTUP_PREP"


# @trace FR-AUTH-15
@tc("TC-FR-AUTH-15-03-IT")
def test_other_roles_and_outside_accounts_get_403(tc, client, make_user, make_farm, member, farm_b, rows):
    owner = make_user(role="FARM_OWNER")
    fid = make_farm(owner, business_type="FARM_STARTUP_PREP")["farm_business_id"]
    for role in DENIED:
        r = client.post(f"{API}/{fid}/convert", json={"business_type": "CORPORATE_FARM"},
                        headers=login(client, member(role, fid)))
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", role
    # a SYS_ADMIN role inside the account carries no ACCOUNT_CONVERT (DDL 18 seed)
    sa = member("SYS_ADMIN", fid)
    assert client.post(f"{API}/{fid}/convert", json={"business_type": "CORPORATE_FARM"},
                       headers=login(client, sa)).status_code == 403
    outsider = member("FARM_OWNER", farm_b["farm_business_id"])
    assert client.post(f"{API}/{fid}/convert", json={"business_type": "CORPORATE_FARM"},
                       headers=login(client, outsider)).status_code == 403
    assert client.post(f"{API}/{fid}/convert", json={"business_type": "CORPORATE_FARM"}).status_code == 401
    assert _type(rows, fid) == "FARM_STARTUP_PREP"


# @trace FR-AUTH-06
@tc("TC-FR-AUTH-06-07-IT")
def test_prep_account_is_blocked_from_operational_endpoints_but_not_planning(tc, client, make_user, make_farm, member):
    owner = make_user(role="FARM_OWNER")
    prep = make_farm(owner, business_type="FARM_STARTUP_PREP")["farm_business_id"]
    # SALES_VIEW stands for the sales/settlement endpoints guarded by the state check; FIELD_VIEW for planning/wiki
    sm = member("SALES_MANAGER", prep)
    r = client.get(f"/api/v1/_test/farms/{prep}/operational", headers=login(client, sm))
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert "FARM_STARTUP_PREP" in r.json()["message"] or "전환" in r.json()["message"]
    fo = login(client, owner)
    assert client.get(f"/api/v1/_test/farms/{prep}/planning", headers=fo).status_code == 200


# @trace FR-AUTH-06
@tc("TC-FR-AUTH-06-08-IT")
def test_restriction_is_lifted_after_conversion(tc, client, make_user, make_farm, member):
    owner = make_user(role="FARM_OWNER")
    prep = make_farm(owner, business_type="FARM_STARTUP_PREP")["farm_business_id"]
    sm = login(client, member("SALES_MANAGER", prep))
    assert client.get(f"/api/v1/_test/farms/{prep}/operational", headers=sm).status_code == 403
    assert client.post(f"{API}/{prep}/convert", json={"business_type": "INDIVIDUAL_FARMER"},
                       headers=login(client, owner)).status_code == 200
    assert client.get(f"/api/v1/_test/farms/{prep}/operational", headers=sm).status_code == 200  # same call, now 200


# @trace FR-AUTH-06
@tc("TC-FR-AUTH-06-07-IT")
def test_formal_accounts_are_never_blocked_by_the_state_check(tc, client, make_user, make_farm, member):
    owner = make_user(role="FARM_OWNER")
    fid = make_farm(owner, business_type="CORPORATE_FARM")["farm_business_id"]
    assert client.get(f"/api/v1/_test/farms/{fid}/operational", headers=login(client, member("SALES_MANAGER", fid))
                      ).status_code == 200
    # permission still comes first: a role without SALES_VIEW is 403 for the usual reason, not the state
    assert client.get(f"/api/v1/_test/farms/{fid}/operational", headers=login(client, member("FIELD_WORKER", fid))
                      ).status_code == 403


# @trace FR-AUTH-15
@tc("TC-FR-AUTH-15-01-IT")
@pytest.mark.parametrize("target", ["INDIVIDUAL_FARMER", "INDIVIDUAL_BUSINESS_FARMER", "CORPORATE_FARM", "JOINT_FARMING_ORG"])
def test_every_formal_type_is_a_valid_target_and_reason_is_optional(tc, client, make_user, make_farm, rows, target):
    """Corrected 15-01: body {business_type: one of the 4 formal types, reason?} -> 2xx for each, audit before/after."""
    owner = make_user(role="FARM_OWNER")
    fid = make_farm(owner, business_type="FARM_STARTUP_PREP")["farm_business_id"]
    r = client.post(f"{API}/{fid}/convert", json={"business_type": target}, headers=login(client, owner))
    assert r.status_code == 200, r.text
    assert _type(rows, fid) == target
    aud = rows("SELECT * FROM audit_log WHERE entity_id = %s AND action_type = 'CONVERT'", (fid,))
    assert len(aud) == 1 and aud[0]["before_value"]["business_type"] == "FARM_STARTUP_PREP"
    assert aud[0]["after_value"]["business_type"] == target


# @trace FR-AUTH-15
@tc("TC-FR-AUTH-15-01-IT")
def test_missing_or_prep_target_is_400_already_formal_is_409_with_no_audit(tc, client, make_user, make_farm, rows):
    owner = make_user(role="FARM_OWNER")
    h = login(client, owner)
    prep = make_farm(owner, business_type="FARM_STARTUP_PREP")["farm_business_id"]
    formal = make_farm(owner, business_type="CORPORATE_FARM")["farm_business_id"]
    n = rows("SELECT count(*) AS n FROM audit_log")[0]["n"]
    for body in ({}, {"reason": "r"}, {"business_type": "FARM_STARTUP_PREP"}):
        r = client.post(f"{API}/{prep}/convert", json=body, headers=h)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", body
        assert "business_type" in {fe["field"] for fe in r.json()["field_errors"]}
    assert client.post(f"{API}/{formal}/convert", json={"business_type": "INDIVIDUAL_FARMER"},
                       headers=h).status_code == 409
    assert _type(rows, prep) == "FARM_STARTUP_PREP" and _type(rows, formal) == "CORPORATE_FARM"
    assert rows("SELECT count(*) AS n FROM audit_log")[0]["n"] == n
