"""POST /farm-businesses/{id}/invitations and GET list (FR-AUTH-11; ADR-0072, ADR-0092, ADR-0054).

Permission ACCOUNT_INVITE (FARM_OWNER, ACCOUNT_MANAGER) in the account of the path. Target = verified phone number
(API spec Core v1.26 section 14, ADR-0092). Real PostgreSQL (PD-21), time = fake clock.
"""
from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from inv_tcmark import login, tc

DENIED = ["FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "CONSULTANT", "SYS_ADMIN"]  # case: denied FM FW SM CO SA


def _inv_rows(rows, farm_id):
    return rows("SELECT * FROM farm_business_invitation WHERE farm_business_id = %s ORDER BY invited_at", (farm_id,))


# @trace FR-AUTH-11
@tc("TC-FR-AUTH-11-01-IT")
@pytest.mark.parametrize("actor_role", ["FARM_OWNER", "ACCOUNT_MANAGER"])
def test_permitted_roles_send_an_invitation(tc, client, clock, farm, owner, member, invitee, send, rows, actor_role):
    fid = farm["farm_business_id"]
    actor = owner if actor_role == "FARM_OWNER" else member("ACCOUNT_MANAGER", fid)
    who = invitee()
    offered = "FARM_MANAGER" if actor_role == "FARM_OWNER" else "CONSULTANT"  # ADR-0169 #3 cap for AM
    r = send(login(client, actor), fid, who, offered)
    assert r.status_code == 201, r.text
    b = r.json()
    assert b["status"] == "PENDING" and b["invited_role_code"] == offered
    assert b["farm_business_id"] == str(fid) and b["invited_by"] == str(actor["app_user_id"])
    # ADR-0072: expires_at = invited_at + 6 days, both from the server clock
    assert datetime.fromisoformat(b["invited_at"]) == clock.now()
    assert datetime.fromisoformat(b["expires_at"]) == clock.now() + timedelta(days=6)
    assert who["phone_number"] not in str(b), "the number is masked in responses"
    assert b["invited_phone_number"].endswith(who["phone_number"][-4:]) and "*" in b["invited_phone_number"]
    got = _inv_rows(rows, fid)
    assert len(got) == 1 and got[0]["status"] == "PENDING" and got[0]["invited_phone_number"] == who["phone_number"]
    assert got[0]["invited_by"] == actor["app_user_id"] and got[0]["responded_at"] is None
    aud = rows("SELECT * FROM audit_log WHERE entity_type = 'farm_business_invitation' AND entity_id = %s",
               (got[0]["invitation_id"],))
    assert len(aud) == 1 and aud[0]["action_type"] == "CREATE" and aud[0]["performed_by"] == actor["app_user_id"]
    assert aud[0]["actor_role"] == actor_role and aud[0]["before_value"] is None
    assert aud[0]["after_value"]["status"] == "PENDING"
    assert who["phone_number"] not in str(aud[0]["after_value"]), "audit keeps the masked number only"


# @trace FR-AUTH-11
@tc("TC-FR-AUTH-11-01-IT")
def test_hyphenated_number_is_stored_digits_only(tc, client, farm, owner, invitee, send, rows):
    who = invitee()
    p = who["phone_number"]
    r = send(login(client, owner), farm["farm_business_id"], f"{p[:3]}-{p[3:7]}-{p[7:]}")
    assert r.status_code == 201, r.text
    assert _inv_rows(rows, farm["farm_business_id"])[0]["invited_phone_number"] == p


# @trace FR-AUTH-11
@tc("TC-FR-AUTH-11-02-IT")
@pytest.mark.parametrize(
    "mutate, field",
    [
        (lambda b: b.pop("invited_phone_number"), "invited_phone_number"),
        (lambda b: b.pop("invited_role_code"), "invited_role_code"),
        (lambda b: b.update(invited_phone_number=""), "invited_phone_number"),
        (lambda b: b.update(invited_phone_number="테스트"), "invited_phone_number"),
        (lambda b: b.update(invited_phone_number="02-123-4567"), "invited_phone_number"),
        (lambda b: b.update(invited_phone_number="010123"), "invited_phone_number"),
        (lambda b: b.update(invited_phone_number=None), "invited_phone_number"),
        (lambda b: b.update(invited_phone_number=1012345678), "invited_phone_number"),
        (lambda b: b.update(invited_role_code=""), "invited_role_code"),
        (lambda b: b.update(invited_role_code="테스트"), "invited_role_code"),
        (lambda b: b.update(invited_role_code="ROOT"), "invited_role_code"),
        (lambda b: b.update(invited_role_code=None), "invited_role_code"),
        (lambda b: b.update(invited_role_code="SYS_ADMIN"), "invited_role_code"),  # PD-27 #4
        (lambda b: b.update(invited_role_code="FARM_OWNER"), "invited_role_code"),
        (lambda b: b.update(primary_role_code="SYS_ADMIN"), "primary_role_code"),
        (lambda b: b.update(expires_at="2030-01-01T00:00:00Z"), "expires_at"),
    ],
)
def test_send_validation_is_400_and_changes_nothing(tc, client, farm, owner, invitee, rows, mutate, field):
    fid = farm["farm_business_id"]
    body = {"invited_phone_number": invitee()["phone_number"], "invited_role_code": "FIELD_WORKER"}
    mutate(body)
    n_aud = rows("SELECT count(*) AS n FROM audit_log")[0]["n"]
    r = client.post(f"/api/v1/farm-businesses/{fid}/invitations", json=body, headers=login(client, owner))
    assert r.status_code == 400, r.text
    e = r.json()
    assert e["error_code"] == "VALIDATION_FAILED" and field in {f["field"] for f in e["field_errors"]}
    assert _inv_rows(rows, fid) == []
    assert rows("SELECT count(*) AS n FROM audit_log")[0]["n"] == n_aud


# @trace FR-AUTH-11
@tc("TC-FR-AUTH-11-07-IT")
@pytest.mark.parametrize("role", DENIED)
def test_roles_without_invite_permission_get_403(tc, client, farm, member, invitee, send, rows, role):
    fid = farm["farm_business_id"]
    actor = member(role, fid)
    r = send(login(client, actor), fid, invitee())
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert _inv_rows(rows, fid) == []


# @trace FR-AUTH-11
@tc("TC-FR-AUTH-11-07-IT")
def test_other_account_and_anonymous_callers_are_refused(tc, client, farm, farm_b, owner_b, invitee, send, rows):
    fid = farm["farm_business_id"]
    r = send(login(client, owner_b), fid, invitee())  # the owner of ANOTHER account invites into this one
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    anon = send({}, fid, invitee())
    assert anon.status_code == 401
    assert _inv_rows(rows, fid) == []


# @trace FR-AUTH-11
@tc("TC-FR-AUTH-11-01-IT")
def test_second_pending_invitation_to_the_same_number_is_409(tc, client, farm, owner, invitee, send, rows):
    fid = farm["farm_business_id"]
    h = login(client, owner)
    who = invitee()
    assert send(h, fid, who).status_code == 201
    r = send(h, fid, who, "FARM_MANAGER")
    assert r.status_code == 409 and r.json()["error_code"] == "CONFLICT"
    assert len(_inv_rows(rows, fid)) == 1


# @trace FR-AUTH-11
@tc("TC-FR-AUTH-11-01-IT")
def test_same_number_may_be_invited_to_another_account(tc, client, farm, farm_b, owner, owner_b, invitee, send):
    who = invitee()
    assert send(login(client, owner), farm["farm_business_id"], who).status_code == 201
    assert send(login(client, owner_b), farm_b["farm_business_id"], who).status_code == 201


# @trace FR-AUTH-11
@tc("TC-FR-AUTH-11-11-IT")
def test_expired_pending_invitation_does_not_block_a_new_one(tc, client, clock, farm, owner, invitee, send, rows):
    fid = farm["farm_business_id"]
    who = invitee()
    assert send(login(client, owner), fid, who).status_code == 201
    clock.advance(days=6, seconds=1)
    r = send(login(client, owner), fid, who)  # ADR-0072 #5: EXPIRED does not count as pending
    assert r.status_code == 201, r.text
    assert len(_inv_rows(rows, fid)) == 2


# @trace FR-AUTH-11
@tc("TC-FR-AUTH-11-10-IT")
def test_declined_and_cancelled_numbers_can_be_invited_again(tc, client, farm, owner, send, rows, pending):
    fid = farm["farm_business_id"]
    h = login(client, owner)
    iid, who = pending()
    assert client.post(f"/api/v1/invitations/{iid}/decline", json={}, headers=login(client, who)).status_code == 200
    assert send(h, fid, who).status_code == 201  # ADR-0071 #5
    iid2 = rows("SELECT invitation_id FROM farm_business_invitation WHERE status = 'PENDING' AND "
                "farm_business_id = %s", (fid,))[0]["invitation_id"]
    assert client.post(f"/api/v1/invitations/{iid2}/cancel", json={"reason": "다시"}, headers=h).status_code == 200
    assert send(h, fid, who).status_code == 201


# @trace FR-AUTH-11
@tc("TC-FR-AUTH-11-10-IT")
def test_list_shows_status_and_expiry_without_writing(tc, client, clock, farm, owner, invitee, send, rows):
    fid = farm["farm_business_id"]
    a, b = invitee(), invitee()
    assert send(login(client, owner), fid, a).status_code == 201
    clock.advance(days=7)  # a is now past its expiry; b is sent afterwards
    h = login(client, owner)
    assert send(h, fid, b, "SALES_MANAGER").status_code == 201
    r = client.get(f"/api/v1/farm-businesses/{fid}/invitations", headers=h)
    assert r.status_code == 200, r.text
    items = r.json()["items"]
    by_role = {i["invited_role_code"]: i for i in items}
    assert by_role["FIELD_WORKER"]["status"] == "EXPIRED"  # shown as expired (ADR-0072 #4) ...
    assert by_role["SALES_MANAGER"]["status"] == "PENDING"
    assert all(set(i) >= {"invitation_id", "status", "expires_at", "invited_role_code", "invited_at"} for i in items)
    assert [x["status"] for x in _inv_rows(rows, fid)] == ["PENDING", "PENDING"]  # ... the read wrote nothing
    only = client.get(f"/api/v1/farm-businesses/{fid}/invitations?status=EXPIRED", headers=h).json()["items"]
    assert [i["invited_role_code"] for i in only] == ["FIELD_WORKER"]
    bad = client.get(f"/api/v1/farm-businesses/{fid}/invitations?status=NOPE", headers=h)
    assert bad.status_code == 400 and bad.json()["error_code"] in ("VALIDATION_FAILED", "INVALID_QUERY")


# @trace FR-AUTH-11
@tc("TC-FR-AUTH-11-07-IT")
@pytest.mark.parametrize("role", DENIED)
def test_list_is_permission_gated(tc, client, farm, member, role):
    fid = farm["farm_business_id"]
    r = client.get(f"/api/v1/farm-businesses/{fid}/invitations", headers=login(client, member(role, fid)))
    assert r.status_code == 403


# @trace FR-AUTH-11
@tc("TC-FR-AUTH-11-07-IT")
def test_list_of_another_account_is_403(tc, client, farm, farm_b, owner_b):
    r = client.get(f"/api/v1/farm-businesses/{farm['farm_business_id']}/invitations", headers=login(client, owner_b))
    assert r.status_code == 403


# @trace FR-AUTH-11
@tc("TC-FR-AUTH-11-01-IT")
@pytest.mark.parametrize("role", ["FARM_MANAGER", "SALES_MANAGER", "ACCOUNT_MANAGER"])
def test_account_manager_cannot_offer_roles_above_the_cap(tc, client, farm, member, invitee, send, rows, role):
    """QA-D-024 / ADR-0169 #3: the reproduction (AM invites FARM_MANAGER, was 201) is now 403, nothing is written."""
    fid = farm["farm_business_id"]
    am = member("ACCOUNT_MANAGER", fid)
    n_aud = rows("SELECT count(*) AS n FROM audit_log")[0]["n"]
    r = send(login(client, am), fid, invitee(), role)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert _inv_rows(rows, fid) == []
    assert rows("SELECT count(*) AS n FROM audit_log")[0]["n"] == n_aud


# @trace FR-AUTH-11
@tc("TC-FR-AUTH-11-01-IT")
@pytest.mark.parametrize("role", ["FIELD_WORKER", "CONSULTANT"])
def test_account_manager_may_offer_field_worker_and_consultant(tc, client, farm, member, invitee, send, role):
    fid = farm["farm_business_id"]
    assert send(login(client, member("ACCOUNT_MANAGER", fid)), fid, invitee(), role).status_code == 201


# @trace FR-AUTH-11
@tc("TC-FR-AUTH-11-01-IT")
@pytest.mark.parametrize("role", ["FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT"])
def test_farm_owner_may_offer_every_invitable_role(tc, client, farm, owner, invitee, send, role):
    assert send(login(client, owner), farm["farm_business_id"], invitee(), role).status_code == 201
