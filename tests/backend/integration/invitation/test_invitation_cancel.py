"""POST /invitations/{id}/cancel and the expiry sweep (FR-AUTH-24, FR-AUTH-11; ADR-0054, ADR-0072)."""
from __future__ import annotations

import uuid
from datetime import timedelta

import pytest
from inv_tcmark import login, tc

API = "/api/v1/invitations"
DENIED = ["FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "CONSULTANT", "SYS_ADMIN"]


def _inv(rows, iid):
    return rows("SELECT * FROM farm_business_invitation WHERE invitation_id = %s", (iid,))[0]


def _cancel(client, h, iid, body=None):
    return client.post(f"{API}/{iid}/cancel", json={"reason": "잘못 보냄"} if body is None else body, headers=h)


# @trace FR-AUTH-24
@tc("TC-FR-AUTH-24-01-IT", "TC-FR-AUTH-24-07-IT")
@pytest.mark.parametrize("actor_role", ["FARM_OWNER", "ACCOUNT_MANAGER"])
def test_sender_withdraws_a_pending_invitation(tc, client, farm, owner, member, invitee, send, rows, actor_role):
    fid = farm["farm_business_id"]
    actor = owner if actor_role == "FARM_OWNER" else member("ACCOUNT_MANAGER", fid)
    h = login(client, actor)
    who = invitee()
    iid = send(h, fid, who).json()["invitation_id"]
    r = _cancel(client, h, iid)
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "CANCELLED"
    row = _inv(rows, iid)
    assert row["status"] == "CANCELLED" and row["responded_at"] is not None
    aud = rows("SELECT * FROM audit_log WHERE entity_id = %s AND action_type = 'CANCEL'", (iid,))
    assert len(aud) == 1


# @trace FR-AUTH-24
@tc("TC-FR-AUTH-24-03-IT")
def test_cancel_needs_a_reason_and_audits_before_after(tc, client, farm, owner, pending, rows):
    iid, _who = pending()
    h = login(client, owner)
    for body in ({}, {"reason": ""}, {"reason": "  "}, {"reason": 5}):
        r = _cancel(client, h, iid, body)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"
        assert "reason" in {f["field"] for f in r.json()["field_errors"]}
    assert _inv(rows, iid)["status"] == "PENDING"
    assert rows("SELECT 1 FROM audit_log WHERE entity_id = %s AND action_type = 'CANCEL'", (iid,)) == []
    assert _cancel(client, h, iid).status_code == 200
    a = rows("SELECT * FROM audit_log WHERE entity_id = %s AND action_type = 'CANCEL'", (iid,))
    assert len(a) == 1 and a[0]["reason"] == "잘못 보냄" and a[0]["performed_by"] == owner["app_user_id"]
    assert a[0]["actor_role"] == "FARM_OWNER"
    assert a[0]["before_value"]["status"] == "PENDING" and a[0]["after_value"]["status"] == "CANCELLED"


# @trace FR-AUTH-24
@tc("TC-FR-AUTH-24-02-IT", "TC-FR-AUTH-24-07-IT")
@pytest.mark.parametrize("final", ["ACCEPTED", "DECLINED", "CANCELLED"])
def test_cancel_outside_pending_is_409(tc, client, farm, owner, pending, rows, final):
    iid, who = pending()
    hw, ho = login(client, who), login(client, owner)
    if final == "ACCEPTED":
        assert client.post(f"{API}/{iid}/accept", headers=hw).status_code == 200
    elif final == "DECLINED":
        assert client.post(f"{API}/{iid}/decline", json={}, headers=hw).status_code == 200
    else:
        assert _cancel(client, ho, iid).status_code == 200
    before = _inv(rows, iid)
    r = _cancel(client, ho, iid)
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert _inv(rows, iid) == before
    if final == "ACCEPTED":  # the membership made by the acceptance stays
        assert len(rows("SELECT 1 FROM user_farm_business WHERE user_id = %s", (who["app_user_id"],))) == 1


# @trace FR-AUTH-24
@tc("TC-FR-AUTH-24-08-IT")
def test_withdrawn_invitation_cannot_be_accepted(tc, client, owner, pending, rows):
    iid, who = pending()
    assert _cancel(client, login(client, owner), iid).status_code == 200
    r = client.post(f"{API}/{iid}/accept", headers=login(client, who))
    assert r.status_code == 409
    assert rows("SELECT 1 FROM user_farm_business WHERE user_id = %s", (who["app_user_id"],)) == []


# @trace FR-AUTH-24
@tc("TC-FR-AUTH-24-04-IT")
@pytest.mark.parametrize("role", DENIED)
def test_roles_without_invite_permission_cannot_cancel(tc, client, farm, member, pending, rows, role):
    iid, _ = pending()
    r = _cancel(client, login(client, member(role, farm["farm_business_id"])), iid)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert _inv(rows, iid)["status"] == "PENDING"


# @trace FR-AUTH-24
@tc("TC-FR-AUTH-24-04-IT")
def test_other_account_anonymous_and_unknown(tc, client, owner_b, farm_b, pending, rows):
    iid, _ = pending()
    assert _cancel(client, login(client, owner_b), iid).status_code == 403
    assert _cancel(client, {}, iid).status_code == 401
    assert _cancel(client, login(client, owner_b), uuid.uuid4()).status_code == 404
    assert _inv(rows, iid)["status"] == "PENDING"


# @trace FR-AUTH-24
@tc("TC-FR-AUTH-24-04-IT")
def test_only_the_sender_withdraws(tc, client, farm, member, pending, rows):
    """FR-AUTH-24 / WO: the sender withdraws. Another ACCOUNT_INVITE holder of the account is refused."""
    iid, _ = pending()  # sent by the owner
    am = member("ACCOUNT_MANAGER", farm["farm_business_id"])
    r = _cancel(client, login(client, am), iid)
    assert r.status_code == 403
    assert _inv(rows, iid)["status"] == "PENDING"


# @trace FR-AUTH-24
@tc("TC-FR-AUTH-24-07-IT")
def test_expired_invitation_can_still_be_withdrawn(tc, client, clock, owner, pending, rows):
    iid, _who = pending()
    iid2, who2 = pending()
    clock.advance(days=7)
    h = login(client, owner)
    assert _cancel(client, h, iid).status_code == 200  # stored PENDING, time passed (ADR-0072 #6)
    assert client.post(f"{API}/{iid2}/accept", headers=login(client, who2)).status_code == 409  # now stored EXPIRED
    assert _cancel(client, h, iid2).status_code == 200  # spec 0.0.10: an expired invitation can be withdrawn too
    assert _inv(rows, iid)["status"] == "CANCELLED" and _inv(rows, iid2)["status"] == "CANCELLED"


# @trace FR-AUTH-11
@tc("TC-FR-AUTH-11-11-IT")
def test_expire_job_matches_lazy_judgement(tc, engine, clock, farm, owner, client, invitee, send, rows):
    from app.modules.invitation.service import expire_invitations

    fid = farm["farm_business_id"]
    h = login(client, owner)
    ids = [send(h, fid, invitee()).json()["invitation_id"] for _ in range(2)]
    clock.advance(days=3)
    h = login(client, owner)
    ids.append(send(h, fid, invitee()).json()["invitation_id"])
    now = clock.now() + timedelta(days=4)  # the first two are past 6 days, the third is not
    with engine.begin() as conn:
        assert expire_invitations(conn, now) >= 2  # the schema is shared: older PENDING rows of other tests count too
    with engine.begin() as conn:
        assert expire_invitations(conn, now) == 0  # idempotent
    assert [_inv(rows, i)["status"] for i in ids] == ["EXPIRED", "EXPIRED", "PENDING"]
    assert _inv(rows, ids[0])["responded_at"] is None
