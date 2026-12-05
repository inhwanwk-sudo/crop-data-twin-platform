"""GET·PATCH /farm-businesses/{id}/data-policy (FR-CONSENT-01, ADR-0074, BMD-0019, PD-21 real PostgreSQL).

GET: CONSENT_VIEW (FARM_OWNER, ACCOUNT_MANAGER). PATCH: CONSENT_MANAGE (FARM_OWNER only). Default FARM_ONLY, no row is
made by a GET; a change needs a reason and writes ``audit_log`` before/after.
"""
from __future__ import annotations

import pytest
from consent_tcmark import login, tc

ALLOWED = ["FARM_OWNER", "ACCOUNT_MANAGER"]
DENIED = ["FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "CONSULTANT"]


def _url(fid) -> str:
    return f"/api/v1/farm-businesses/{fid}/data-policy"


def _policy_rows(rows, fid):
    return rows("SELECT * FROM farm_data_policy WHERE farm_business_id = %s", (fid,))


# @trace FR-CONSENT-01
@tc("TC-FR-CONSENT-01-01-IT", "TC-FR-CONSENT-01-09-IT")
@pytest.mark.parametrize("role", ALLOWED)
def test_get_defaults_to_farm_only_and_creates_no_row(tc, client, member, farm, owner, rows, role):
    fid = farm["farm_business_id"]
    u = owner if role == "FARM_OWNER" else member(role, fid)
    r = client.get(_url(fid), headers=login(client, u))
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["data_use_scope"] == "FARM_ONLY"
    assert {"data_use_scope", "updated_at", "updated_by"} <= set(b)
    assert _policy_rows(rows, fid) == []


# @trace FR-CONSENT-01
@tc("TC-FR-CONSENT-01-02-IT", "TC-FR-CONSENT-01-08-IT")
def test_patch_by_owner_sets_scope_and_reuses_the_row(tc, client, farm, owner, rows):
    fid, h = farm["farm_business_id"], login(client, owner)
    r = client.patch(_url(fid), json={"data_use_scope": "ANONYMOUS_STATISTICS_OPT_IN", "reason": "통계 참여"}, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["data_use_scope"] == "ANONYMOUS_STATISTICS_OPT_IN"
    assert r.json()["updated_by"] == owner["user_id"]
    pr = _policy_rows(rows, fid)
    assert len(pr) == 1 and pr[0]["data_use_scope"] == "ANONYMOUS_STATISTICS_OPT_IN"
    assert pr[0]["updated_by"] == owner["app_user_id"]
    got = client.get(_url(fid), headers=h).json()
    assert got["data_use_scope"] == "ANONYMOUS_STATISTICS_OPT_IN"
    r2 = client.patch(_url(fid), json={"data_use_scope": "FARM_ONLY", "reason": "철회"}, headers=h)
    assert r2.status_code == 200 and r2.json()["data_use_scope"] == "FARM_ONLY"
    assert len(_policy_rows(rows, fid)) == 1  # one row per farm, updated in place


# @trace FR-CONSENT-01
@tc("TC-FR-CONSENT-01-03-IT")
@pytest.mark.parametrize(
    "body, field",
    [
        ({"reason": "r"}, "data_use_scope"),
        ({"data_use_scope": "FARM_ONLY"}, "reason"),
        ({"data_use_scope": "", "reason": "r"}, "data_use_scope"),
        ({"data_use_scope": "ALL", "reason": "r"}, "data_use_scope"),
        ({"data_use_scope": None, "reason": "r"}, "data_use_scope"),
        ({"data_use_scope": "FARM_ONLY", "reason": ""}, "reason"),
        ({"data_use_scope": "FARM_ONLY", "reason": "   "}, "reason"),
        ({"data_use_scope": "FARM_ONLY", "reason": 5}, "reason"),
        ({"data_use_scope": "FARM_ONLY", "reason": "r", "updated_by": "x"}, "updated_by"),
    ],
)
def test_patch_validation_is_400_and_changes_nothing(tc, client, farm, owner, rows, body, field):
    fid = farm["farm_business_id"]
    n = rows("SELECT count(*) AS n FROM audit_log")[0]["n"]
    r = client.patch(_url(fid), json=body, headers=login(client, owner))
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert field in {fe["field"].split(".")[0] for fe in r.json()["field_errors"]}
    assert _policy_rows(rows, fid) == []
    assert rows("SELECT count(*) AS n FROM audit_log")[0]["n"] == n


# @trace FR-CONSENT-01
@tc("TC-FR-CONSENT-01-04-IT")
def test_patch_needs_reason_and_audits_before_after(tc, client, farm, owner, rows):
    fid, h = farm["farm_business_id"], login(client, owner)
    assert client.patch(_url(fid), json={"data_use_scope": "FARM_ONLY"}, headers=h).status_code == 400
    r = client.patch(_url(fid), json={"data_use_scope": "ANONYMOUS_STATISTICS_OPT_IN", "reason": "참여 결정"}, headers=h)
    assert r.status_code == 200, r.text
    pid = _policy_rows(rows, fid)[0]["policy_id"]
    aud = rows("SELECT * FROM audit_log WHERE entity_type = 'farm_data_policy' AND entity_id = %s", (pid,))
    assert len(aud) == 1
    a = aud[0]
    assert a["reason"] == "참여 결정" and a["performed_by"] == owner["app_user_id"] and a["actor_role"] == "FARM_OWNER"
    assert a["before_value"]["data_use_scope"] == "FARM_ONLY"  # the effective default before the first change
    assert a["after_value"]["data_use_scope"] == "ANONYMOUS_STATISTICS_OPT_IN"
    r = client.patch(_url(fid), json={"data_use_scope": "FARM_ONLY", "reason": "되돌림"}, headers=h)
    aud = rows("SELECT * FROM audit_log WHERE entity_id = %s ORDER BY performed_at", (pid,))
    assert len(aud) == 2
    assert aud[1]["before_value"]["data_use_scope"] == "ANONYMOUS_STATISTICS_OPT_IN"
    assert aud[1]["after_value"]["data_use_scope"] == "FARM_ONLY"


# @trace FR-CONSENT-01
@tc("TC-FR-CONSENT-01-05-IT")
def test_get_is_403_for_other_roles_and_outside_accounts(tc, client, member, farm, farm_b, admin):
    fid = farm["farm_business_id"]
    for role in DENIED:
        r = client.get(_url(fid), headers=login(client, member(role, fid)))
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", role
    sa = member("SYS_ADMIN", fid)  # a SYS_ADMIN role held in the account carries no CONSENT_VIEW (DDL 18 seed)
    assert client.get(_url(fid), headers=login(client, sa)).status_code == 403
    other_owner = member("FARM_OWNER", farm_b["farm_business_id"])
    r = client.get(_url(fid), headers=login(client, other_owner))
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert client.get(_url(fid)).status_code == 401


# @trace FR-CONSENT-01
@tc("TC-FR-CONSENT-01-09-IT")
def test_only_the_owner_may_change_the_policy(tc, client, member, farm, farm_b, rows):
    fid = farm["farm_business_id"]
    body = {"data_use_scope": "ANONYMOUS_STATISTICS_OPT_IN", "reason": "r"}
    for role in ["ACCOUNT_MANAGER", *DENIED, "SYS_ADMIN"]:
        r = client.patch(_url(fid), json=body, headers=login(client, member(role, fid)))
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", role
    other_owner = member("FARM_OWNER", farm_b["farm_business_id"])
    assert client.patch(_url(fid), json=body, headers=login(client, other_owner)).status_code == 403
    assert _policy_rows(rows, fid) == []
