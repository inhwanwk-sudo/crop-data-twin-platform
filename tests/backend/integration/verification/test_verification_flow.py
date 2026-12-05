"""Qualification verification (FR-AUTH-08/10/17; ADR-0030/0020, BMD-0016/0017; API spec Core v1.26 section 14).

Request -> PENDING; another ACCOUNT_VERIFY holder approves or rejects (reason required); a self declaration of a
non-legal joint organisation is decided by the platform SYS_ADMIN only; the raw identifier is never stored or echoed.
Real PostgreSQL in a throwaway schema (PD-21).
"""
from __future__ import annotations

import logging
import uuid

import pytest
from factories.memberships import add_membership
from ver_tcmark import login, tc

RAW = "1234567890123"
RAW_BIZ = "123-45-67890"
GOOD = {"verification_type": "FARM_BUSINESS_REG_NO", "external_id_value": RAW_BIZ}
DENIED = ["FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "CONSULTANT"]


def _vurl(farm_id) -> str:
    return f"/api/v1/farm-businesses/{farm_id}/verifications"


def _req(client, h, farm_id, body=None):
    return client.post(_vurl(farm_id), json=GOOD if body is None else body, headers=h)


def _status(rows, vid) -> str:
    return rows("SELECT verification_status FROM farm_business_verification WHERE verification_id = %s", (vid,))[0][
        "verification_status"]


@pytest.fixture()
def world(client, make_user, make_farm, member):
    owner = make_user(role="FARM_OWNER")
    farm = make_farm(owner)
    fid = farm["farm_business_id"]
    am = member("ACCOUNT_MANAGER", fid)
    co_owner = member("FARM_OWNER", fid)
    return {"owner": owner, "am": am, "co": co_owner, "fid": fid, "ho": login(client, owner), "ha": login(client, am),
            "hc": login(client, co_owner)}


# @trace FR-AUTH-08, FR-AUTH-10, FR-AUTH-17
@tc("TC-FR-AUTH-08-01-IT", "TC-FR-AUTH-10-01-IT", "TC-FR-AUTH-17-01-IT")
@pytest.mark.parametrize("who", ["ho", "ha"])
def test_permitted_roles_request_a_verification(tc, client, world, rows, who):
    r = _req(client, world[who], world["fid"])
    assert r.status_code == 201, r.text
    b = r.json()
    assert b["verification_status"] == "PENDING" and b["farm_business_id"] == str(world["fid"])
    assert b["verification_type"] == "FARM_BUSINESS_REG_NO" and b["verified_by"] is None and b["verified_at"] is None
    assert rows("SELECT count(*) AS n FROM audit_log WHERE entity_type = 'farm_business_verification' AND entity_id = %s "
                "AND action_type = 'CREATE'", (b["verification_id"],))[0]["n"] == 1


# @trace FR-AUTH-08, FR-AUTH-10, FR-AUTH-17
@tc("TC-FR-AUTH-08-02-IT", "TC-FR-AUTH-10-02-IT", "TC-FR-AUTH-17-02-IT")
@pytest.mark.parametrize(
    "mutate, field",
    [
        (lambda b: b.pop("verification_type"), "verification_type"),
        (lambda b: b.pop("external_id_value"), "external_id_value"),
        (lambda b: b.update(verification_type=""), "verification_type"),
        (lambda b: b.update(verification_type="PASSPORT"), "verification_type"),
        (lambda b: b.update(external_id_value=""), "external_id_value"),
        (lambda b: b.update(external_id_value="12"), "external_id_value"),
        (lambda b: b.update(external_id_value="1" * 31), "external_id_value"),
        (lambda b: b.update(external_id_value="12 34 56"), "external_id_value"),
        (lambda b: b.update(external_id_value=None), "external_id_value"),
        (lambda b: b.update(verification_status="APPROVED"), "verification_status"),
    ],
)
def test_request_validation_is_400_and_stores_nothing(tc, client, world, rows, mutate, field):
    body = dict(GOOD)
    mutate(body)
    n = rows("SELECT count(*) AS n FROM farm_business_verification")[0]["n"]
    r = _req(client, world["ho"], world["fid"], body)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert field in {fe["field"].split(".")[0] for fe in r.json()["field_errors"]}
    assert rows("SELECT count(*) AS n FROM farm_business_verification")[0]["n"] == n


# @trace FR-AUTH-08, FR-AUTH-10, FR-AUTH-17
@tc("TC-FR-AUTH-08-09-IT", "TC-FR-AUTH-10-09-IT", "TC-FR-AUTH-17-09-IT")
def test_other_roles_and_outside_accounts_cannot_request(tc, client, world, member, farm_b, rows):
    n = rows("SELECT count(*) AS n FROM farm_business_verification")[0]["n"]
    for role in DENIED + ["SYS_ADMIN"]:  # SYS_ADMIN as an account role: no ACCOUNT_VERIFY in the seed
        r = _req(client, login(client, member(role, world["fid"])), world["fid"])
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", role
    outsider = login(client, member("FARM_OWNER", farm_b["farm_business_id"]))
    assert _req(client, outsider, world["fid"]).status_code == 403
    assert client.post(_vurl(world["fid"]), json=GOOD).status_code == 401
    assert client.post(_vurl(world["fid"]), json={}).status_code == 401
    assert rows("SELECT count(*) AS n FROM farm_business_verification")[0]["n"] == n
    # permission first, then validation
    assert _req(client, outsider, world["fid"], {}).status_code == 403


# @trace FR-AUTH-08
@tc("TC-FR-AUTH-08-12-IT")
def test_only_masked_values_in_response_storage_audit_and_logs(tc, client, world, rows, caplog):
    with caplog.at_level(logging.DEBUG):
        r = _req(client, world["ho"], world["fid"], {"verification_type": "RESIDENT_ID", "external_id_value": RAW})
        r2 = _req(client, world["ho"], world["fid"], {"verification_type": "BUSINESS_REG_NO",
                                                      "external_id_value": RAW_BIZ})
    for resp, plain in ((r, RAW), (r2, RAW_BIZ)):
        assert resp.status_code == 201
        assert plain not in resp.text and plain.replace("-", "") not in resp.text
        assert "*" in resp.json()["external_id_value_masked"]
    assert r.json()["external_id_value_masked"] == "*" * len(RAW)  # a resident number is hidden completely
    assert r2.json()["external_id_value_masked"].endswith("7890")
    stored = rows("SELECT external_id_value_masked FROM farm_business_verification WHERE verification_id IN (%s, %s)",
                  (r.json()["verification_id"], r2.json()["verification_id"]))
    assert {s["external_id_value_masked"] for s in stored} == {r.json()["external_id_value_masked"],
                                                               r2.json()["external_id_value_masked"]}
    assert RAW not in str(rows("SELECT before_value, after_value FROM audit_log")) and RAW not in caplog.text
    assert RAW_BIZ not in caplog.text
    # the account key is the platform's own UUID, unrelated to the number (ADR-0030)
    assert r.json()["farm_business_id"] == str(world["fid"]) and uuid.UUID(r.json()["farm_business_id"])
    assert RAW not in r.json()["farm_business_id"]


def _pending(client, world, rows):
    return _req(client, world["ho"], world["fid"]).json()["verification_id"]


# @trace FR-AUTH-08, FR-AUTH-10, FR-AUTH-17
@tc("TC-FR-AUTH-08-03-IT", "TC-FR-AUTH-10-03-IT", "TC-FR-AUTH-17-03-IT")
@pytest.mark.parametrize("who", ["ha", "hc"])
def test_another_permitted_user_approves(tc, client, world, rows, who):
    vid = _pending(client, world, rows)
    r = client.post(f"/api/v1/verifications/{vid}/approve", headers=world[who])
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["verification_status"] == "APPROVED" and b["verified_by"] and b["verified_at"]
    assert _status(rows, vid) == "APPROVED"
    aud = rows("SELECT * FROM audit_log WHERE entity_id = %s AND action_type = 'APPROVE'", (vid,))
    assert len(aud) == 1 and aud[0]["before_value"]["verification_status"] == "PENDING"
    assert aud[0]["after_value"]["verification_status"] == "APPROVED"
    # the account's verification status follows (derived from the latest verification, no extra column)
    farm = client.get(f"/api/v1/farm-businesses/{world['fid']}", headers=world["ho"]).json()
    assert farm["verification_status"] == "APPROVED"


# @trace FR-AUTH-08, FR-AUTH-10, FR-AUTH-17
@tc("TC-FR-AUTH-08-04-IT", "TC-FR-AUTH-10-04-IT", "TC-FR-AUTH-17-04-IT")
def test_approving_a_decided_verification_is_409_and_nothing_changes(tc, client, world, rows):
    vid = _pending(client, world, rows)
    assert client.post(f"/api/v1/verifications/{vid}/approve", headers=world["ha"]).status_code == 200
    n = rows("SELECT count(*) AS n FROM audit_log WHERE entity_id = %s", (vid,))[0]["n"]
    for h in (world["ha"], world["hc"]):
        r = client.post(f"/api/v1/verifications/{vid}/approve", headers=h)
        assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    vid2 = _pending(client, world, rows)
    assert client.post(f"/api/v1/verifications/{vid2}/reject", json={"reason": "r"}, headers=world["ha"]).status_code == 200
    assert client.post(f"/api/v1/verifications/{vid2}/approve", headers=world["ha"]).status_code == 409
    assert _status(rows, vid2) == "REJECTED"
    assert rows("SELECT count(*) AS n FROM audit_log WHERE entity_id = %s", (vid,))[0]["n"] == n


# @trace FR-AUTH-08, FR-AUTH-10, FR-AUTH-17
@tc("TC-FR-AUTH-08-05-IT", "TC-FR-AUTH-10-05-IT", "TC-FR-AUTH-17-05-IT")
def test_another_permitted_user_rejects_with_a_reason(tc, client, world, rows):
    vid = _pending(client, world, rows)
    r = client.post(f"/api/v1/verifications/{vid}/reject", json={"reason": "서류 불일치"}, headers=world["ha"])
    assert r.status_code == 200, r.text
    assert r.json()["verification_status"] == "REJECTED" and r.json()["verified_by"]
    assert _status(rows, vid) == "REJECTED"


# @trace FR-AUTH-08, FR-AUTH-10, FR-AUTH-17
@tc("TC-FR-AUTH-08-06-IT", "TC-FR-AUTH-10-06-IT", "TC-FR-AUTH-17-06-IT")
@pytest.mark.parametrize("body", [{}, {"reason": ""}, {"reason": "  "}, {"reason": None}, {"reason": 3}, {"why": "x"}])
def test_reject_validation_is_400_and_changes_nothing(tc, client, world, rows, body):
    vid = _pending(client, world, rows)
    r = client.post(f"/api/v1/verifications/{vid}/reject", json=body, headers=world["ha"])
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert _status(rows, vid) == "PENDING"


# @trace FR-AUTH-08, FR-AUTH-10, FR-AUTH-17
@tc("TC-FR-AUTH-08-07-IT", "TC-FR-AUTH-10-07-IT", "TC-FR-AUTH-17-07-IT")
def test_rejecting_a_decided_verification_is_409(tc, client, world, rows):
    vid = _pending(client, world, rows)
    assert client.post(f"/api/v1/verifications/{vid}/reject", json={"reason": "r"}, headers=world["ha"]).status_code == 200
    r = client.post(f"/api/v1/verifications/{vid}/reject", json={"reason": "again"}, headers=world["hc"])
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    vid2 = _pending(client, world, rows)
    assert client.post(f"/api/v1/verifications/{vid2}/approve", headers=world["ha"]).status_code == 200
    assert client.post(f"/api/v1/verifications/{vid2}/reject", json={"reason": "x"}, headers=world["hc"]).status_code == 409
    assert _status(rows, vid2) == "APPROVED"


# @trace FR-AUTH-08, FR-AUTH-10, FR-AUTH-17
@tc("TC-FR-AUTH-08-08-IT", "TC-FR-AUTH-10-08-IT", "TC-FR-AUTH-17-08-IT")
def test_reject_audit_has_reason_actor_and_before_after(tc, client, world, rows):
    vid = _pending(client, world, rows)
    n = rows("SELECT count(*) AS n FROM audit_log WHERE entity_id = %s", (vid,))[0]["n"]
    assert client.post(f"/api/v1/verifications/{vid}/reject", json={}, headers=world["ha"]).status_code == 400
    assert rows("SELECT count(*) AS n FROM audit_log WHERE entity_id = %s", (vid,))[0]["n"] == n  # nothing without reason
    assert client.post(f"/api/v1/verifications/{vid}/reject", json={"reason": "번호 오기재"}, headers=world["ha"]
                       ).status_code == 200
    aud = rows("SELECT * FROM audit_log WHERE entity_id = %s AND action_type = 'REJECT'", (vid,))
    assert len(aud) == 1 and aud[0]["reason"] == "번호 오기재" and aud[0]["actor_role"] == "ACCOUNT_MANAGER"
    assert aud[0]["performed_by"] == world["am"]["app_user_id"]
    assert aud[0]["before_value"]["verification_status"] == "PENDING"
    assert aud[0]["after_value"]["verification_status"] == "REJECTED"
    assert RAW_BIZ not in str(aud[0]["before_value"]) + str(aud[0]["after_value"])


# @trace FR-AUTH-08
@tc("TC-FR-AUTH-08-13-IT")
def test_the_requester_cannot_decide_but_another_holder_can(tc, client, world, rows):
    vid = _pending(client, world, rows)  # requested by the owner
    r = client.post(f"/api/v1/verifications/{vid}/approve", headers=world["ho"])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    r = client.post(f"/api/v1/verifications/{vid}/reject", json={"reason": "own"}, headers=world["ho"])
    assert r.status_code == 403
    assert _status(rows, vid) == "PENDING"
    assert client.post(f"/api/v1/verifications/{vid}/approve", headers=world["hc"]).status_code == 200
    # the account manager who requested cannot approve either, the owner can
    vid2 = _req(client, world["ha"], world["fid"]).json()["verification_id"]
    assert client.post(f"/api/v1/verifications/{vid2}/approve", headers=world["ha"]).status_code == 403
    assert client.post(f"/api/v1/verifications/{vid2}/reject", json={"reason": "no"}, headers=world["ho"]).status_code == 200
    # a reject without a reason stays 400 for the other user
    vid3 = _pending(client, world, rows)
    assert client.post(f"/api/v1/verifications/{vid3}/reject", json={}, headers=world["ha"]).status_code == 400


# @trace FR-AUTH-08
@tc("TC-FR-AUTH-08-13-IT")
def test_permission_to_decide_unknown_ids_and_outsiders(tc, client, world, member, farm_b, rows):
    vid = _pending(client, world, rows)
    for role in DENIED:
        h = login(client, member(role, world["fid"]))
        assert client.post(f"/api/v1/verifications/{vid}/approve", headers=h).status_code == 403, role
        assert client.post(f"/api/v1/verifications/{vid}/reject", json={"reason": "r"}, headers=h).status_code == 403
    outsider = login(client, member("FARM_OWNER", farm_b["farm_business_id"]))
    assert client.post(f"/api/v1/verifications/{vid}/approve", headers=outsider).status_code == 403
    # unknown id: 403 for everyone, authorised or not (ADR-0172 #2, QA-D-036: no 404 hint; was 404 for ACCOUNT_VERIFY holders)
    unknown = uuid.uuid4()
    assert client.post(f"/api/v1/verifications/{unknown}/approve",
                       headers=login(client, member("FIELD_WORKER", world["fid"]))).status_code == 403
    r = client.post(f"/api/v1/verifications/{unknown}/approve", headers=world["ha"])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert client.post(f"/api/v1/verifications/{vid}/approve").status_code == 401
    assert client.post(f"/api/v1/verifications/{vid}/reject", json={}).status_code == 401
    assert client.post("/api/v1/verifications/not-a-uuid/approve", headers=world["ha"]).status_code == 400
    assert _status(rows, vid) == "PENDING"


# @trace FR-AUTH-10
@tc("TC-FR-AUTH-10-12-IT")
def test_legal_joint_organisation_uses_the_registration_number_flow(tc, client, make_user, make_farm, member, rows):
    owner = make_user(role="FARM_OWNER")
    fid = make_farm(owner, business_type="JOINT_FARMING_ORG")["farm_business_id"]
    am = member("ACCOUNT_MANAGER", fid)
    ho, ha = login(client, owner), login(client, am)
    r = _req(client, ho, fid, {"verification_type": "CORP_REG_NO", "external_id_value": "110111-1234567"})
    assert r.status_code == 201 and "*" in r.json()["external_id_value_masked"]
    # other number types do not describe a joint organisation
    for vt in ("BUSINESS_REG_NO", "RESIDENT_ID", "FARM_BUSINESS_REG_NO"):
        bad = _req(client, ho, fid, {"verification_type": vt, "external_id_value": "123456789"})
        assert bad.status_code == 400 and bad.json()["field_errors"][0]["field"] == "verification_type", vt
    # the legal-entity flow is the ordinary one: another account user decides, no platform SYS_ADMIN needed
    assert client.post(f"/api/v1/verifications/{r.json()['verification_id']}/approve", headers=ha).status_code == 200


# @trace FR-AUTH-10, FR-AUTH-17
@tc("TC-FR-AUTH-10-12-IT", "TC-FR-AUTH-17-12-IT")
def test_non_legal_joint_organisation_self_declaration_needs_the_platform_sys_admin(
    tc, client, make_user, make_farm, member, rows
):
    owner = make_user(role="FARM_OWNER")
    fid = make_farm(owner, business_type="JOINT_FARMING_ORG")["farm_business_id"]
    am = member("ACCOUNT_MANAGER", fid)
    co = member("FARM_OWNER", fid)
    ho, ha, hc = login(client, owner), login(client, am), login(client, co)
    sysadmin = login(client, make_user(role="SYS_ADMIN"))  # platform operator, no membership
    body = {"verification_type": "SELF_DECLARATION", "external_id_value": "작목반-자기신고"}
    r = _req(client, ho, fid, {"verification_type": "SELF_DECLARATION", "external_id_value": "SELF-1234"})
    assert r.status_code == 201, r.text
    vid = r.json()["verification_id"]
    assert r.json()["verification_status"] == "PENDING" and r.json()["external_id_value_masked"] is None
    assert _req(client, ho, fid, body).status_code == 400  # not an identifier-shaped value: rejected as format
    # the representative cannot approve their own declaration, and neither can other account holders
    for h in (ho, ha, hc):
        r2 = client.post(f"/api/v1/verifications/{vid}/approve", headers=h)
        assert r2.status_code == 403 and r2.json()["error_code"] == "PERMISSION_DENIED"
    assert _status(rows, vid) == "PENDING"
    ok = client.post(f"/api/v1/verifications/{vid}/approve", headers=sysadmin)
    assert ok.status_code == 200 and ok.json()["verification_status"] == "APPROVED"
    aud = rows("SELECT actor_role FROM audit_log WHERE entity_id = %s AND action_type = 'APPROVE'", (vid,))
    assert aud[0]["actor_role"] == "SYS_ADMIN"
    assert client.post(f"/api/v1/verifications/{vid}/approve", headers=sysadmin).status_code == 409
    # a rejection by the platform SYS_ADMIN needs a reason too
    vid2 = _req(client, ho, fid, {"verification_type": "SELF_DECLARATION", "external_id_value": "SELF-5678"}
                ).json()["verification_id"]
    assert client.post(f"/api/v1/verifications/{vid2}/reject", json={}, headers=sysadmin).status_code == 400
    assert client.post(f"/api/v1/verifications/{vid2}/reject", json={"reason": "구성원 명단 누락"},
                       headers=sysadmin).status_code == 200


# @trace FR-AUTH-10
@tc("TC-FR-AUTH-10-12-IT")
def test_self_declaration_is_only_for_joint_organisations(tc, client, world):
    r = _req(client, world["ho"], world["fid"], {"verification_type": "SELF_DECLARATION", "external_id_value": "SELF-1234"})
    assert r.status_code == 400 and r.json()["field_errors"][0]["field"] == "verification_type"


# @trace FR-AUTH-17
@tc("TC-FR-AUTH-17-12-IT")
def test_a_sys_admin_role_inside_the_account_cannot_decide_a_self_declaration(
    tc, client, make_user, make_farm, member, admin
):
    """Only the platform SYS_ADMIN (primary role) counts; an account-level SYS_ADMIN role has no ACCOUNT_VERIFY."""
    owner = make_user(role="FARM_OWNER")
    fid = make_farm(owner, business_type="JOINT_FARMING_ORG")["farm_business_id"]
    vid = _req(client, login(client, owner), fid, {"verification_type": "SELF_DECLARATION",
                                                    "external_id_value": "SELF-9999"}).json()["verification_id"]
    inside = member("FARM_MANAGER", fid)
    add_membership(admin, inside, fid, "SYS_ADMIN")
    assert client.post(f"/api/v1/verifications/{vid}/approve", headers=login(client, inside)).status_code == 403
