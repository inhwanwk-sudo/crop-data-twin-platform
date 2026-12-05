"""Corrected CONSENT cases 02-04 / 03-04 / 04-03 (qa 2026-11-19, PD-07; WO-106c): `reason` is optional, a missing reason
is 2xx with exactly one audit row, a given reason lands in audit_log.reason, a non-string reason is 400 and nothing
changes.

@trace FR-CONSENT-02, FR-CONSENT-03, FR-CONSENT-04
"""
from __future__ import annotations

from consent_tcmark import login, tc

ANON, AI = "ANONYMOUS_STATISTICS", "AI_TRAINING"
NON_STRINGS = [5, 0, 1.5, True, False, ["사유"], {"a": 1}]


def _url(fid, tail: str = "") -> str:
    return f"/api/v1/farm-businesses/{fid}/consents{tail}"


def _log(rows, fid):
    return rows("SELECT * FROM consent_log WHERE farm_business_id = %s ORDER BY consent_id", (fid,))


def _audits(rows, consent_id):
    return rows("SELECT * FROM audit_log WHERE entity_type = 'consent_log' AND entity_id = %s", (consent_id,))


# @trace FR-CONSENT-02, FR-CONSENT-04
@tc("TC-FR-CONSENT-02-04-IT", "TC-FR-CONSENT-04-03-IT")
def test_grant_reason_optional_stored_and_non_string_is_400(tc, client, farm, owner, rows):
    fid, h = farm["farm_business_id"], login(client, owner)
    for bad in NON_STRINGS:
        n_aud = rows("SELECT count(*) AS n FROM audit_log")[0]["n"]
        r = client.post(_url(fid), json={"consent_type": ANON, "reason": bad}, headers=h)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (bad, r.text)
        assert "reason" in {fe["field"] for fe in r.json()["field_errors"]}
        assert _log(rows, fid) == [] and rows("SELECT count(*) AS n FROM audit_log")[0]["n"] == n_aud
    r1 = client.post(_url(fid), json={"consent_type": ANON}, headers=h)  # no reason
    assert r1.status_code == 201, r1.text
    a1 = _audits(rows, r1.json()["consent_id"])
    assert len(a1) == 1 and a1[0]["reason"] is None and a1[0]["actor_role"] == "FARM_OWNER"
    assert a1[0]["performed_by"] == owner["app_user_id"] and a1[0]["before_value"] and a1[0]["after_value"]
    r2 = client.post(_url(fid), json={"consent_type": AI, "reason": "동의서 접수"}, headers=h)  # with a reason
    a2 = _audits(rows, r2.json()["consent_id"])
    assert r2.status_code == 201 and len(a2) == 1 and a2[0]["reason"] == "동의서 접수"


# @trace FR-CONSENT-03
@tc("TC-FR-CONSENT-03-04-IT")
def test_revoke_reason_optional_stored_and_non_string_is_400(tc, client, farm, owner, rows):
    fid, h = farm["farm_business_id"], login(client, owner)
    assert client.post(_url(fid), json={"consent_type": ANON}, headers=h).status_code == 201
    assert client.post(_url(fid), json={"consent_type": AI}, headers=h).status_code == 201
    before = _log(rows, fid)
    for bad in NON_STRINGS:
        r = client.post(_url(fid, "/revoke"), json={"consent_type": ANON, "reason": bad}, headers=h)
        assert r.status_code == 400 and "reason" in {fe["field"] for fe in r.json()["field_errors"]}, (bad, r.text)
        assert _log(rows, fid) == before
    r1 = client.post(_url(fid, "/revoke"), json={"consent_type": ANON}, headers=h)  # no reason
    assert r1.status_code == 201, r1.text
    a1 = _audits(rows, r1.json()["consent_id"])
    assert len(a1) == 1 and a1[0]["reason"] is None and a1[0]["before_value"]["status"] == "GRANTED"
    assert a1[0]["after_value"]["status"] == "REVOKED" and a1[0]["actor_role"] == "FARM_OWNER"
    r2 = client.post(_url(fid, "/revoke"), json={"consent_type": AI, "reason": "농가 요청"}, headers=h)
    a2 = _audits(rows, r2.json()["consent_id"])
    assert r2.status_code == 201 and len(a2) == 1 and a2[0]["reason"] == "농가 요청"
