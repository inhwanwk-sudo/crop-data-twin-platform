"""GET·POST /farm-businesses/{id}/consents, POST .../consents/revoke (FR-CONSENT-02/03/04, ADR-0074/0154, BMD-0019/0021).

Append-only: a grant is a new ``consent_log`` row, a revoke is another new row (``revoked_at``, ``granted_at`` NULL); no
endpoint edits or deletes a row. The current state per type is the last row. Real PostgreSQL (PD-21).
"""
from __future__ import annotations

import uuid

import pytest
from consent_tcmark import login, tc

ALLOWED_VIEW = ["FARM_OWNER", "ACCOUNT_MANAGER"]
DENIED_VIEW = ["FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "CONSULTANT", "SYS_ADMIN"]
DENIED_WRITE = ["ACCOUNT_MANAGER", *DENIED_VIEW]
ANON, AI = "ANONYMOUS_STATISTICS", "AI_TRAINING"


def _url(fid, tail: str = "") -> str:
    return f"/api/v1/farm-businesses/{fid}/consents{tail}"


def _log(rows, fid, ctype=None):
    sql = "SELECT * FROM consent_log WHERE farm_business_id = %s"
    args: tuple = (fid,)
    if ctype:
        sql += " AND consent_type = %s"
        args += (ctype,)
    return rows(sql + " ORDER BY COALESCE(granted_at, revoked_at), consent_id", args)


def _state(client, fid, h) -> dict[str, str]:
    r = client.get(_url(fid), headers=h)
    assert r.status_code == 200, r.text
    return {s["consent_type"]: s["status"] for s in r.json()["current"]}


def _audit(rows, consent_id):
    return rows("SELECT * FROM audit_log WHERE entity_type = 'consent_log' AND entity_id = %s", (consent_id,))


# @trace FR-CONSENT-02, FR-CONSENT-03
@tc("TC-FR-CONSENT-02-01-IT", "TC-FR-CONSENT-03-01-IT")
@pytest.mark.parametrize("role", ALLOWED_VIEW)
def test_get_lists_history_and_current_state(tc, client, member, farm, owner, role):
    fid = farm["farm_business_id"]
    u = owner if role == "FARM_OWNER" else member(role, fid)
    r = client.get(_url(fid), headers=login(client, u))
    assert r.status_code == 200, r.text
    assert r.json()["items"] == []
    assert {s["consent_type"]: s["status"] for s in r.json()["current"]} == {ANON: "NONE", AI: "NONE"}
    h = login(client, owner)
    assert client.post(_url(fid), json={"consent_type": ANON}, headers=h).status_code == 201
    b = client.get(_url(fid), headers=login(client, u)).json()
    assert len(b["items"]) == 1
    it = b["items"][0]
    assert {"consent_id", "consent_type", "action", "granted_at", "revoked_at", "processed_at", "processed_by",
            "reason", "terms_version", "data_category", "scope_type", "scope_ref_id"} <= set(it)
    assert {s["consent_type"]: s["status"] for s in b["current"]} == {ANON: "GRANTED", AI: "NONE"}


# @trace FR-CONSENT-02, FR-CONSENT-04
@tc("TC-FR-CONSENT-02-02-IT", "TC-FR-CONSENT-02-08-IT", "TC-FR-CONSENT-04-01-IT")
@pytest.mark.parametrize("ctype", [ANON, AI])
def test_owner_grants_a_new_row(tc, client, farm, owner, rows, ctype):
    fid = farm["farm_business_id"]
    r = client.post(_url(fid), json={"consent_type": ctype}, headers=login(client, owner))
    assert r.status_code == 201, r.text
    b = r.json()
    assert b["consent_type"] == ctype and b["action"] == "GRANT" and b["granted_at"] and b["revoked_at"] is None
    assert b["processed_by"] == owner["user_id"]
    log = _log(rows, fid, ctype)
    assert len(log) == 1
    row = log[0]
    assert str(row["consent_id"]) == b["consent_id"] and row["granted_at"] is not None and row["revoked_at"] is None
    assert row["granted_by"] == owner["app_user_id"]
    # ADR-0154 hooks: FARM scope by default, no reference, no category or version from the API
    assert row["scope_type"] == "FARM" and row["scope_ref_id"] is None
    assert row["terms_version"] is None and row["data_category"] is None


# @trace FR-CONSENT-02, FR-CONSENT-04
@tc("TC-FR-CONSENT-02-03-IT", "TC-FR-CONSENT-04-02-IT")
@pytest.mark.parametrize(
    "body, field",
    [
        ({}, "consent_type"),
        ({"reason": "r"}, "consent_type"),
        ({"consent_type": ""}, "consent_type"),
        ({"consent_type": "테스트"}, "consent_type"),
        ({"consent_type": "ai_training"}, "consent_type"),
        ({"consent_type": None}, "consent_type"),
        ({"consent_type": 5}, "consent_type"),
        ({"consent_type": "PHYSICAL_AI"}, "consent_type"),  # BMD-0021: physical-AI rights are not a consent type
        ({"consent_type": ANON, "reason": 5}, "reason"),
        ({"consent_type": ANON, "scope_type": "FIELD"}, "scope_type"),
        ({"consent_type": ANON, "scope_ref_id": "5b3e5c0c-0000-4000-8000-000000000001"}, "scope_ref_id"),
        ({"consent_type": ANON, "granted_by": "x"}, "granted_by"),
    ],
)
def test_post_validation_is_400_and_changes_nothing(tc, client, farm, owner, rows, body, field):
    fid = farm["farm_business_id"]
    n = rows("SELECT count(*) AS n FROM audit_log")[0]["n"]
    r = client.post(_url(fid), json=body, headers=login(client, owner))
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert field in {fe["field"].split(".")[0] for fe in r.json()["field_errors"]}
    assert _log(rows, fid) == []
    assert rows("SELECT count(*) AS n FROM audit_log")[0]["n"] == n


# @trace FR-CONSENT-03
@tc("TC-FR-CONSENT-03-03-IT")
@pytest.mark.parametrize(
    "body, field",
    [
        ({}, "consent_type"),
        ({"consent_type": ""}, "consent_type"),
        ({"consent_type": "테스트"}, "consent_type"),
        ({"consent_type": None}, "consent_type"),
        ({"consent_type": ANON, "reason": 5}, "reason"),
        ({"consent_type": ANON, "revoked_at": "2020-01-01T00:00:00Z"}, "revoked_at"),
    ],
)
def test_revoke_validation_is_400_and_changes_nothing(tc, client, farm, owner, rows, body, field):
    fid, h = farm["farm_business_id"], login(client, owner)
    assert client.post(_url(fid), json={"consent_type": ANON}, headers=h).status_code == 201
    before = _log(rows, fid)
    r = client.post(_url(fid, "/revoke"), json=body, headers=h)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert field in {fe["field"].split(".")[0] for fe in r.json()["field_errors"]}
    assert _log(rows, fid) == before


# @trace FR-CONSENT-02, FR-CONSENT-04
@tc("TC-FR-CONSENT-02-04-IT", "TC-FR-CONSENT-04-03-IT")
def test_grant_is_audited_with_actor_role_reason_and_after(tc, client, farm, owner, rows):
    # Spec (API Core v1.26 section 14.1) says ``reason?`` = optional; the case text says "reason missing -> 400".
    # Written to the approved spec; the conflict is reported in RESULT-WO-108 for a qa correction.
    fid, h = farm["farm_business_id"], login(client, owner)
    r = client.post(_url(fid), json={"consent_type": ANON, "reason": "농가 동의서 접수"}, headers=h)
    assert r.status_code == 201, r.text
    aud = _audit(rows, r.json()["consent_id"])
    assert len(aud) == 1
    a = aud[0]
    assert a["action_type"] == "GRANT" and a["reason"] == "농가 동의서 접수"
    assert a["performed_by"] == owner["app_user_id"] and a["actor_role"] == "FARM_OWNER"
    assert a["before_value"] == {"status": "NONE"}
    assert a["after_value"]["status"] == "GRANTED" and a["after_value"]["consent_type"] == ANON
    r2 = client.post(_url(fid), json={"consent_type": AI}, headers=h)  # no reason: allowed by the spec
    assert r2.status_code == 201
    aud2 = _audit(rows, r2.json()["consent_id"])
    assert len(aud2) == 1 and aud2[0]["reason"] is None


# @trace FR-CONSENT-03
@tc("TC-FR-CONSENT-03-04-IT")
def test_revoke_is_audited_with_before_and_after(tc, client, farm, owner, rows):
    # same spec/case conflict on ``reason`` as TC-FR-CONSENT-02-04 (see RESULT-WO-108)
    fid, h = farm["farm_business_id"], login(client, owner)
    g = client.post(_url(fid), json={"consent_type": AI}, headers=h).json()
    r = client.post(_url(fid, "/revoke"), json={"consent_type": AI, "reason": "농가 요청"}, headers=h)
    assert r.status_code == 201, r.text
    aud = _audit(rows, r.json()["consent_id"])
    assert len(aud) == 1
    a = aud[0]
    assert a["action_type"] == "REVOKE" and a["reason"] == "농가 요청"
    assert a["performed_by"] == owner["app_user_id"] and a["actor_role"] == "FARM_OWNER"
    assert a["before_value"]["status"] == "GRANTED" and a["before_value"]["consent_id"] == g["consent_id"]
    assert a["after_value"]["status"] == "REVOKED" and a["after_value"]["consent_type"] == AI
    assert len(_audit(rows, g["consent_id"])) == 1  # the grant keeps its own audit row


# @trace FR-CONSENT-02, FR-CONSENT-03
@tc("TC-FR-CONSENT-02-05-IT", "TC-FR-CONSENT-03-05-IT")
def test_get_is_403_for_other_roles_and_outside_accounts(tc, client, member, farm, farm_b):
    fid = farm["farm_business_id"]
    for role in DENIED_VIEW:
        r = client.get(_url(fid), headers=login(client, member(role, fid)))
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", role
    other_owner = member("FARM_OWNER", farm_b["farm_business_id"])
    r = client.get(_url(fid), headers=login(client, other_owner))
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert client.get(_url(fid)).status_code == 401


# @trace FR-CONSENT-04
@tc("TC-FR-CONSENT-04-04-IT")
def test_post_and_revoke_are_403_for_everyone_but_the_owner(tc, client, member, farm, farm_b, rows):
    fid = farm["farm_business_id"]
    for role in DENIED_WRITE:
        h = login(client, member(role, fid))
        for path in ("", "/revoke"):
            r = client.post(_url(fid, path), json={"consent_type": AI}, headers=h)
            assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, path)
    other_owner = member("FARM_OWNER", farm_b["farm_business_id"])
    assert client.post(_url(fid), json={"consent_type": AI}, headers=login(client, other_owner)).status_code == 403
    assert client.post(_url(fid), json={"consent_type": AI}).status_code == 401
    assert _log(rows, fid) == []
    assert _log(rows, farm_b["farm_business_id"]) == []


# @trace FR-CONSENT-02
@tc("TC-FR-CONSENT-02-09-IT")
def test_view_is_for_account_manager_and_above(tc, client, member, farm):
    fid = farm["farm_business_id"]
    assert client.get(_url(fid), headers=login(client, member("ACCOUNT_MANAGER", fid))).status_code == 200
    assert client.get(_url(fid), headers=login(client, member("FIELD_WORKER", fid))).status_code == 403


# @trace FR-CONSENT-03
@tc("TC-FR-CONSENT-03-02-IT", "TC-FR-CONSENT-03-08-IT")
def test_revoke_adds_a_row_and_leaves_the_grant_untouched(tc, client, farm, owner, rows):
    fid, h = farm["farm_business_id"], login(client, owner)
    g = client.post(_url(fid), json={"consent_type": ANON}, headers=h).json()
    grant_row = _log(rows, fid)[0]
    r = client.post(_url(fid, "/revoke"), json={"consent_type": ANON, "reason": "철회 요청"}, headers=h)
    assert r.status_code == 201, r.text
    b = r.json()
    assert b["action"] == "REVOKE" and b["revoked_at"] and b["granted_at"] is None
    assert b["processed_by"] == owner["user_id"] and b["reason"] == "철회 요청"
    log = _log(rows, fid)
    assert len(log) == 2
    assert log[0] == grant_row  # the grant row is unchanged
    rev = log[1]
    assert str(rev["consent_id"]) == b["consent_id"] and b["consent_id"] != g["consent_id"]
    assert rev["revoked_at"] is not None and rev["granted_at"] is None and rev["scope_type"] == "FARM"
    assert rev["scope_ref_id"] is None
    items = client.get(_url(fid), headers=h).json()["items"]
    rv = next(i for i in items if i["action"] == "REVOKE")
    assert rv["processed_by"] == owner["user_id"] and rv["reason"] == "철회 요청" and rv["revoked_at"]
    assert _state(client, fid, h)[ANON] == "REVOKED"


# @trace FR-CONSENT-02, FR-CONSENT-03
@tc("TC-FR-CONSENT-02-02-IT", "TC-FR-CONSENT-03-02-IT")
def test_invalid_state_is_409_and_changes_nothing(tc, client, farm, owner, rows):
    fid, h = farm["farm_business_id"], login(client, owner)
    r = client.post(_url(fid, "/revoke"), json={"consent_type": ANON}, headers=h)  # nothing granted yet
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert _log(rows, fid) == []
    assert client.post(_url(fid), json={"consent_type": ANON}, headers=h).status_code == 201
    r = client.post(_url(fid), json={"consent_type": ANON}, headers=h)  # already GRANTED
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert len(_log(rows, fid)) == 1
    assert client.post(_url(fid, "/revoke"), json={"consent_type": ANON}, headers=h).status_code == 201
    r = client.post(_url(fid, "/revoke"), json={"consent_type": ANON}, headers=h)  # already REVOKED
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert len(_log(rows, fid)) == 2


# @trace FR-CONSENT-03
@tc("TC-FR-CONSENT-03-09-IT")
def test_state_follows_the_last_row_per_type(tc, client, farm, owner, rows):
    fid, h = farm["farm_business_id"], login(client, owner)
    assert client.post(_url(fid), json={"consent_type": ANON}, headers=h).status_code == 201
    assert client.post(_url(fid, "/revoke"), json={"consent_type": ANON}, headers=h).status_code == 201
    assert _state(client, fid, h)[ANON] == "REVOKED"
    assert client.post(_url(fid), json={"consent_type": ANON}, headers=h).status_code == 201  # re-grant is allowed
    assert _state(client, fid, h)[ANON] == "GRANTED"
    assert len(_log(rows, fid, ANON)) == 3  # the whole history is kept
    items = client.get(_url(fid), headers=h).json()["items"]
    assert [i["action"] for i in items] == ["GRANT", "REVOKE", "GRANT"]  # oldest first


# @trace FR-CONSENT-03
@tc("TC-FR-CONSENT-03-08-IT")
def test_no_endpoint_edits_or_deletes_a_consent_record(tc, client, farm, owner, rows):
    fid, h = farm["farm_business_id"], login(client, owner)
    g = client.post(_url(fid), json={"consent_type": ANON}, headers=h).json()
    before = _log(rows, fid)
    for method in ("put", "patch", "delete"):
        for path in (_url(fid), _url(fid, "/revoke"), _url(fid, "/" + g["consent_id"])):
            r = getattr(client, method)(path, headers=h)
            assert r.status_code in (404, 405), (method, path, r.status_code)
    assert _log(rows, fid) == before


# @trace FR-CONSENT-04
@tc("TC-FR-CONSENT-04-07-IT")
def test_anonymous_statistics_and_ai_training_are_separate_items(tc, client, farm, owner, rows):
    fid, h = farm["farm_business_id"], login(client, owner)
    a = client.post(_url(fid), json={"consent_type": ANON}, headers=h).json()
    b = client.post(_url(fid), json={"consent_type": AI}, headers=h).json()
    assert a["consent_id"] != b["consent_id"]
    assert len(_log(rows, fid, ANON)) == 1 and len(_log(rows, fid, AI)) == 1
    assert _state(client, fid, h) == {ANON: "GRANTED", AI: "GRANTED"}
    assert client.post(_url(fid, "/revoke"), json={"consent_type": AI}, headers=h).status_code == 201
    assert _state(client, fid, h) == {ANON: "GRANTED", AI: "REVOKED"}  # one revoke never touches the other type
    assert len(_log(rows, fid, ANON)) == 1
    # a consent never changes the data-use policy (its own item)
    assert client.get(f"/api/v1/farm-businesses/{fid}/data-policy", headers=h).json()["data_use_scope"] == "FARM_ONLY"


# @trace FR-CONSENT-04
@tc("TC-FR-CONSENT-04-08-IT")
def test_ai_training_eligibility_is_decided_from_the_consent_records(tc, client, engine, make_farm, make_user):
    from app.modules.consent import service

    owners = {k: make_user(role="FARM_OWNER") for k in ("none", "granted", "revoked", "anon_only")}
    farms = {k: uuid.UUID(str(make_farm(u)["farm_business_id"])) for k, u in owners.items()}
    for k in ("granted", "revoked"):
        h = login(client, owners[k])
        assert client.post(_url(farms[k]), json={"consent_type": AI}, headers=h).status_code == 201
    assert client.post(_url(farms["revoked"], "/revoke"), json={"consent_type": AI},
                       headers=login(client, owners["revoked"])).status_code == 201
    assert client.post(_url(farms["anon_only"]), json={"consent_type": ANON},
                       headers=login(client, owners["anon_only"])).status_code == 201
    with engine.connect() as conn:
        eligible = service.ai_training_eligible_farms(conn, list(farms.values()))
        assert eligible == {farms["granted"]}  # never consented, revoked, or only the other type: excluded
        assert service.is_ai_training_allowed(conn, farms["granted"]) is True
        for k in ("none", "revoked", "anon_only"):
            assert service.is_ai_training_allowed(conn, farms[k]) is False, k
