"""POST /invitations/{id}/accept and /decline (FR-AUTH-11; ADR-0071, ADR-0072, ADR-0092, PD-27 #4).

No Permission code: only the invited person (logged in, verified phone number equal to the invited number).
"""
from __future__ import annotations

import threading

import pytest
from inv_tcmark import login, tc

API = "/api/v1/invitations"


def _inv(rows, iid):
    return rows("SELECT * FROM farm_business_invitation WHERE invitation_id = %s", (iid,))[0]


def _member_rows(rows, user, fid):
    return (
        rows("SELECT * FROM user_farm_business WHERE user_id = %s AND farm_business_id = %s",
             (user["app_user_id"], fid)),
        rows("SELECT * FROM user_farm_role WHERE user_id = %s AND farm_business_id = %s",
             (user["app_user_id"], fid)),
    )


# @trace FR-AUTH-11
@tc("TC-FR-AUTH-11-03-IT", "TC-FR-AUTH-11-10-IT")
def test_invitee_accepts_and_gets_membership_and_role(tc, client, farm, owner, pending, rows):
    fid = farm["farm_business_id"]
    iid, who = pending("FARM_MANAGER")
    h = login(client, who)
    assert client.get("/api/v1/auth/me", headers=h).json()["memberships"] == []
    r = client.post(f"{API}/{iid}/accept", headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "ACCEPTED"
    inv = _inv(rows, iid)
    assert inv["status"] == "ACCEPTED" and inv["responded_at"] is not None
    ub, ur = _member_rows(rows, who, fid)
    assert [x["status"] for x in ub] == ["ACTIVE"]
    assert [(x["role_code"], x["revoked_at"], x["granted_by"]) for x in ur] == [
        ("FARM_MANAGER", None, owner["app_user_id"])]
    aud = rows("SELECT * FROM audit_log WHERE entity_type = 'farm_business_invitation' AND entity_id = %s "
               "AND action_type = 'ACCEPT'", (iid,))
    assert len(aud) == 1 and aud[0]["performed_by"] == who["app_user_id"]
    assert aud[0]["before_value"]["status"] == "PENDING" and aud[0]["after_value"]["status"] == "ACCEPTED"
    me = client.get("/api/v1/auth/me", headers=h).json()["memberships"]  # first membership is visible at once
    assert [(m["farm_business_id"], m["role_code"]) for m in me] == [(str(fid), "FARM_MANAGER")]
    # the display role is never touched by an invitation (PD-27 #4)
    assert rows("SELECT primary_role_code FROM app_user WHERE app_user_id = %s",
                (who["app_user_id"],))[0]["primary_role_code"] == "FIELD_WORKER"


# @trace FR-AUTH-11
@tc("TC-FR-AUTH-11-12-IT")
def test_only_the_invited_verified_number_may_accept(tc, client, farm, pending, invitee, rows):
    fid = farm["farm_business_id"]
    iid, who = pending()
    stranger = invitee()
    for cmd in ("accept", "decline"):
        r = client.post(f"{API}/{iid}/{cmd}", headers=login(client, stranger))
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert _inv(rows, iid)["status"] == "PENDING"
    assert _member_rows(rows, stranger, fid) == ([], [])
    # the right number but not verified (ADR-0092: authenticated phone number) is refused as well
    rows("UPDATE app_user SET phone_verified_at = NULL WHERE app_user_id = %s", (who["app_user_id"],))
    assert client.post(f"{API}/{iid}/accept", headers=login(client, who)).status_code == 403
    assert _inv(rows, iid)["status"] == "PENDING"


# @trace FR-AUTH-11
def test_unknown_and_anonymous_accept(client, invitee):
    import uuid

    assert client.post(f"{API}/{uuid.uuid4()}/accept", headers=login(client, invitee())).status_code == 404
    assert client.post(f"{API}/{uuid.uuid4()}/accept").status_code == 401


# @trace FR-AUTH-11
@tc("TC-FR-AUTH-11-11-IT")
def test_six_day_boundary(tc, client, clock, farm, owner, invitee, send, rows):
    fid = farm["farm_business_id"]
    a, b, c = invitee(), invitee(), invitee()
    ids = []
    for who in (a, b, c):
        ids.append(send(login(client, owner), fid, who).json()["invitation_id"])
    clock.advance(days=5, hours=23, minutes=59)
    assert client.post(f"{API}/{ids[0]}/accept", headers=login(client, a)).status_code == 200
    clock.advance(minutes=1)  # exactly 6 days: expires_at is "passed" only when exceeded (ADR-0072 #3)
    assert client.post(f"{API}/{ids[1]}/accept", headers=login(client, b)).status_code == 200
    clock.advance(seconds=1)  # 6 days 1 second
    r = client.post(f"{API}/{ids[2]}/accept", headers=login(client, c))
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert "만료" in r.json()["message"]
    assert _inv(rows, ids[2])["status"] == "EXPIRED"  # written before the 409 (ADR-0072 #3)
    assert _member_rows(rows, c, fid) == ([], [])
    assert len(rows("SELECT 1 FROM audit_log WHERE entity_id = %s AND action_type = 'EXPIRE'", (ids[2],))) == 1
    again = client.post(f"{API}/{ids[2]}/accept", headers=login(client, c))
    assert again.status_code == 409


# @trace FR-AUTH-11
@tc("TC-FR-AUTH-11-11-IT")
def test_expired_decline_is_409_and_marks_expired(tc, client, clock, farm, pending, rows):
    iid, who = pending()
    clock.advance(days=6, seconds=1)
    r = client.post(f"{API}/{iid}/decline", json={}, headers=login(client, who))
    assert r.status_code == 409 and _inv(rows, iid)["status"] == "EXPIRED"


# @trace FR-AUTH-11
@tc("TC-FR-AUTH-24-08-IT")
@pytest.mark.parametrize("final", ["ACCEPTED", "DECLINED", "CANCELLED"])
def test_finished_invitations_cannot_be_answered_again(tc, client, farm, owner, pending, rows, final):
    iid, who = pending()
    h = login(client, who)
    if final == "ACCEPTED":
        assert client.post(f"{API}/{iid}/accept", headers=h).status_code == 200
    elif final == "DECLINED":
        assert client.post(f"{API}/{iid}/decline", json={}, headers=h).status_code == 200
    else:
        assert client.post(f"{API}/{iid}/cancel", json={"reason": "회수"}, headers=login(client, owner)).status_code == 200
    before = _inv(rows, iid)
    for cmd in ("accept", "decline"):
        r = client.post(f"{API}/{iid}/{cmd}", json={}, headers=h)
        assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert _inv(rows, iid) == before


# @trace FR-AUTH-11
@tc("TC-FR-AUTH-11-03-IT")
def test_sys_admin_cannot_be_made_by_an_invitation(tc, client, farm, pending, rows):
    fid = farm["farm_business_id"]
    iid, who = pending()
    rows("UPDATE farm_business_invitation SET invited_role_code = 'SYS_ADMIN' WHERE invitation_id = %s", (iid,))
    r = client.post(f"{API}/{iid}/accept", headers=login(client, who))
    assert r.status_code == 403
    assert _member_rows(rows, who, fid) == ([], []) and _inv(rows, iid)["status"] == "PENDING"


# @trace FR-AUTH-11
@tc("TC-FR-AUTH-11-03-IT")
def test_accept_reactivates_removed_membership_and_revoked_role(tc, client, farm, admin, pending, rows):
    fid = farm["farm_business_id"]
    iid, who = pending("CONSULTANT")
    rows("INSERT INTO user_farm_business (user_id, farm_business_id, status) VALUES (%s, %s, 'REMOVED')",
         (who["app_user_id"], fid))
    rows("INSERT INTO user_farm_role (user_id, farm_business_id, role_code, revoked_at) VALUES (%s, %s, "
         "'CONSULTANT', now())", (who["app_user_id"], fid))
    assert client.post(f"{API}/{iid}/accept", headers=login(client, who)).status_code == 200
    ub, ur = _member_rows(rows, who, fid)
    assert [x["status"] for x in ub] == ["ACTIVE"] and len(ur) == 1 and ur[0]["revoked_at"] is None


# @trace FR-AUTH-11
@tc("TC-FR-AUTH-11-03-IT")
def test_concurrent_double_accept_applies_once(tc, client, farm, pending, rows):
    fid = farm["farm_business_id"]
    iid, who = pending()
    h = login(client, who)
    codes: list[int] = []

    def go():
        codes.append(client.post(f"{API}/{iid}/accept", headers=h).status_code)

    ts = [threading.Thread(target=go) for _ in range(2)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert sorted(codes) == [200, 409]
    ub, ur = _member_rows(rows, who, fid)
    assert len(ub) == 1 and len(ur) == 1


# @trace FR-AUTH-11
@tc("TC-FR-AUTH-11-04-IT", "TC-FR-AUTH-11-06-IT")
def test_invitee_declines_with_reason(tc, client, farm, pending, rows):
    fid = farm["farm_business_id"]
    iid, who = pending("SALES_MANAGER")
    r = client.post(f"{API}/{iid}/decline", json={"reason": "다른 농장에서 일합니다"}, headers=login(client, who))
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "DECLINED"
    inv = _inv(rows, iid)
    assert inv["status"] == "DECLINED" and inv["responded_at"] is not None
    assert _member_rows(rows, who, fid) == ([], [])  # no membership, no role (ADR-0071 #4)
    aud = rows("SELECT * FROM audit_log WHERE entity_type = 'farm_business_invitation' AND entity_id = %s "
               "AND action_type = 'DECLINE'", (iid,))
    assert len(aud) == 1
    a = aud[0]
    assert a["performed_by"] == who["app_user_id"] and a["actor_role"] == "SALES_MANAGER"
    assert a["reason"] == "다른 농장에서 일합니다"
    assert a["before_value"]["status"] == "PENDING" and a["after_value"]["status"] == "DECLINED"


# @trace FR-AUTH-11
@tc("TC-FR-AUTH-11-04-IT", "TC-FR-AUTH-11-06-IT")
@pytest.mark.parametrize("body", [None, {}])
def test_decline_reason_is_optional_per_adr_0071(tc, client, pending, rows, body):
    iid, who = pending()
    kw = {} if body is None else {"json": body}
    r = client.post(f"{API}/{iid}/decline", headers=login(client, who), **kw)
    assert r.status_code == 200, r.text
    aud = rows("SELECT reason FROM audit_log WHERE entity_id = %s AND action_type = 'DECLINE'", (iid,))
    assert len(aud) == 1 and aud[0]["reason"] is None


# @trace FR-AUTH-11
@tc("TC-FR-AUTH-11-05-IT")
@pytest.mark.parametrize("body", [{"reason": ""}, {"reason": "   "}, {"reason": 123}, {"reason": "x" * 501},
                                  {"reason": "ok", "status": "ACCEPTED"}])
def test_decline_format_violations_are_400(tc, client, pending, rows, body):
    iid, who = pending()
    r = client.post(f"{API}/{iid}/decline", json=body, headers=login(client, who))
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert _inv(rows, iid)["status"] == "PENDING"


# --- corrected cases TC-FR-AUTH-11-05 / 11-06 (reason optional, ADR-0071; qa 2026-11-19) ---------------------------

# @trace FR-AUTH-11
@tc("TC-FR-AUTH-11-05-IT")
def test_decline_without_reason_is_accepted_and_only_format_violations_are_400(tc, client, pending, rows):
    """Corrected 11-05: omitting `reason` is 200; empty / blank / non-text / over-500 / extra field are 400."""
    iid, who = pending()
    h = login(client, who)
    for body in ({"reason": ""}, {"reason": "  "}, {"reason": 7}, {"reason": "x" * 501}, {"reason": "ok", "x": 1}):
        r = client.post(f"{API}/{iid}/decline", json=body, headers=h)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"
        assert _inv(rows, iid)["status"] == "PENDING"
    r = client.post(f"{API}/{iid}/decline", json={}, headers=h)
    assert r.status_code == 200 and _inv(rows, iid)["status"] == "DECLINED"


# @trace FR-AUTH-11
@tc("TC-FR-AUTH-11-06-IT")
def test_decline_without_reason_is_200_with_one_audit_row(tc, client, pending, rows):
    """Corrected 11-06: no reason -> 200 and exactly one audit_log row with before/after (reason NULL)."""
    iid, who = pending()
    r = client.post(f"{API}/{iid}/decline", headers=login(client, who))
    assert r.status_code == 200, r.text
    aud = rows("SELECT * FROM audit_log WHERE entity_id = %s AND action_type = 'DECLINE'", (iid,))
    assert len(aud) == 1 and aud[0]["reason"] is None and aud[0]["performed_by"] == who["app_user_id"]
    assert aud[0]["actor_role"] and aud[0]["before_value"]["status"] == "PENDING"
    assert aud[0]["after_value"]["status"] == "DECLINED"
