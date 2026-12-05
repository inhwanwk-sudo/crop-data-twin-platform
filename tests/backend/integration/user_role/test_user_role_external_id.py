"""GET /users/{id}/external-id (FR-AUTH-14; ADR-0020/0031; API spec Core v1.26 section 14).

Permission ACCOUNT_VERIFY (FARM_OWNER, ACCOUNT_MANAGER in the seed). The service only ever returns the MASKED value kept
in ``farm_business_verification`` (DDL stores no plain identifier), and every lookup writes one ``audit_log`` row with
``entity_type = 'EXTERNAL_ID_VIEW'``. Real PostgreSQL in a throwaway schema (PD-21).
"""
from __future__ import annotations

import logging

import pytest
from role_tcmark import login, tc

RAW = "9001011234567"  # a raw resident number: must never be returned or logged
RAW_BIZ = "123-45-67890"
DENIED = ["FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "CONSULTANT"]  # roles without ACCOUNT_VERIFY in the seed


def _url(user) -> str:
    return f"/api/v1/users/{user['app_user_id']}/external-id"


def _views(rows, user):
    return rows("SELECT * FROM audit_log WHERE entity_type = 'EXTERNAL_ID_VIEW' AND entity_id = %s ORDER BY performed_at",
                (user["app_user_id"],))


@pytest.fixture()
def verified(farm, rows):
    fid = farm["farm_business_id"]
    rows("INSERT INTO farm_business_verification (farm_business_id, verification_type, external_id_value_masked, "
         "verification_status) VALUES (%s, 'FARM_BUSINESS_REG_NO', '******-***4567', 'APPROVED')", (fid,))
    return fid


# @trace FR-AUTH-14
@tc("TC-FR-AUTH-14-01-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "ACCOUNT_MANAGER"])
def test_permitted_roles_get_masked_values_and_the_lookup_is_logged(tc, client, farm, owner, member, verified, rows, role):
    fid = farm["farm_business_id"]
    actor = owner if role == "FARM_OWNER" else member(role, fid)
    target = member("FARM_MANAGER", fid)
    r = client.get(_url(target), headers=login(client, actor))
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["app_user_id"] == str(target["app_user_id"]) and b["user_id"] == target["user_id"]
    assert [(i["verification_type"], i["external_id_value_masked"], i["verification_status"]) for i in b["items"]] == [
        ("FARM_BUSINESS_REG_NO", "******-***4567", "APPROVED")]
    v = _views(rows, target)
    assert len(v) == 1 and v[0]["performed_by"] == actor["app_user_id"] and v[0]["actor_role"] == role
    assert v[0]["action_type"] == "VIEW"


# @trace FR-AUTH-14
@tc("TC-FR-AUTH-14-02-IT")
def test_other_roles_and_outside_accounts_are_403_and_leave_no_view_record(
    tc, client, farm, farm_b, member, owner, verified, rows
):
    """The case text lists FO and AM among the denied roles, but the seed (DDL 18, Permission map v1.12) and API spec 14
    give ACCOUNT_VERIFY to FARM_OWNER and ACCOUNT_MANAGER, so those two cannot be denied (reported in RESULT).
    Everyone else the case names, and an owner of another account, is checked here."""
    fid = farm["farm_business_id"]
    target = member("FARM_MANAGER", fid)
    n = rows("SELECT count(*) AS n FROM audit_log")[0]["n"]
    for role in DENIED:
        r = client.get(_url(target), headers=login(client, member(role, fid)))
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", role
    sa_in_account = member("SYS_ADMIN", fid)  # no ACCOUNT_VERIFY in the seed for SYS_ADMIN
    assert client.get(_url(target), headers=login(client, sa_in_account)).status_code == 403
    outsider = member("FARM_OWNER", farm_b["farm_business_id"])  # holds the code, but not in the target's account
    # naming the account: account scope fails first -> 403; without naming it the target is simply not in the
    # outsider's scope -> 404 (the case allows "403/404" for accounts outside the scope)
    r = client.get(_url(target), params={"farm_business_id": str(fid)}, headers=login(client, outsider))
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    r = client.get(_url(target), headers=login(client, outsider))
    assert r.status_code == 404 and r.json()["error_code"] == "NOT_FOUND"
    assert client.get(_url(target)).status_code == 401
    assert rows("SELECT count(*) AS n FROM audit_log")[0]["n"] == n and _views(rows, target) == []


# @trace FR-AUTH-14
@tc("TC-FR-AUTH-14-02-IT")
def test_unknown_target_is_indistinguishable_from_a_target_outside_the_scope(tc, client, owner, farm, make_user, rows):
    import uuid

    h = login(client, owner)
    stranger = make_user(role="FARM_MANAGER")
    r1 = client.get(_url(stranger), headers=h)
    r2 = client.get(f"/api/v1/users/{uuid.uuid4()}/external-id", headers=h)
    assert r1.status_code == r2.status_code == 404 and r1.json()["error_code"] == "NOT_FOUND"
    assert r1.json()["message"] == r2.json()["message"]
    assert client.get("/api/v1/users/not-a-uuid/external-id", headers=h).status_code == 400
    assert rows("SELECT count(*) AS n FROM audit_log WHERE entity_type = 'EXTERNAL_ID_VIEW' AND entity_id = %s",
                (stranger["app_user_id"],))[0]["n"] == 0  # nothing was looked up, nothing is recorded


# @trace FR-AUTH-14
@tc("TC-FR-AUTH-14-05-IT")
def test_only_masked_values_are_returned_and_each_lookup_by_an_admin_is_recorded(
    tc, client, farm, owner, member, rows, caplog
):
    fid = farm["farm_business_id"]
    target = member("FARM_MANAGER", fid)
    # even a stored value that is not masked (bad data) is masked on the way out
    rows("INSERT INTO farm_business_verification (farm_business_id, verification_type, external_id_value_masked, "
         "verification_status) VALUES (%s, 'RESIDENT_ID', %s, 'PENDING'), (%s, 'BUSINESS_REG_NO', %s, 'PENDING')",
         (fid, RAW, fid, RAW_BIZ))
    h = login(client, owner)
    with caplog.at_level(logging.DEBUG):
        r = client.get(_url(target), headers=h)
        r2 = client.get(_url(target) + "?unmask=true&reveal=1", headers=h)  # there is no way to ask for the raw value
    for resp in (r, r2):
        assert resp.status_code == 200
        assert RAW not in resp.text and RAW_BIZ not in resp.text and RAW_BIZ.replace("-", "") not in resp.text
        assert all("*" in i["external_id_value_masked"] for i in resp.json()["items"])
    assert RAW not in caplog.text and RAW_BIZ not in caplog.text
    v = _views(rows, target)
    assert len(v) == 2  # one record per lookup, the 2nd call counts too
    assert all(RAW not in str(x["before_value"]) + str(x["after_value"]) for x in v)  # the log holds ids, not values
    assert v[0]["after_value"]["farm_business_ids"] == [str(fid)] and len(v[0]["after_value"]["verification_ids"]) == 2


# @trace FR-AUTH-14
@tc("TC-FR-AUTH-14-05-IT")
def test_an_empty_result_is_still_a_logged_lookup_and_only_shared_accounts_count(
    tc, client, farm, farm_b, owner, member, make_user, admin, rows
):
    fid = farm["farm_business_id"]
    target = member("FARM_MANAGER", fid)
    # verification of ANOTHER account the target also belongs to must not be shown to this account's owner
    rows("INSERT INTO farm_business_verification (farm_business_id, verification_type, external_id_value_masked, "
         "verification_status) VALUES (%s, 'CORP_REG_NO', '******-*****99', 'APPROVED')", (farm_b["farm_business_id"],))
    cur = admin.cursor()
    cur.execute("INSERT INTO user_farm_business (user_id, farm_business_id, status) VALUES (%s, %s, 'ACTIVE')",
                (target["app_user_id"], farm_b["farm_business_id"]))
    cur.close()
    r = client.get(_url(target), headers=login(client, owner))
    assert r.status_code == 200 and r.json()["items"] == []
    assert len(_views(rows, target)) == 1
    # a removed member is outside the scope: 404
    cur = admin.cursor()
    cur.execute("UPDATE user_farm_business SET status = 'REMOVED' WHERE user_id = %s AND farm_business_id = %s",
                (target["app_user_id"], fid))
    cur.close()
    assert client.get(_url(target), headers=login(client, owner)).status_code == 404


# @trace FR-AUTH-14
@tc("TC-FR-AUTH-14-06-IT")
def test_ordinary_account_user_and_role_responses_never_carry_the_raw_value(
    tc, client, farm, owner, member, verified, rows, caplog
):
    fid = farm["farm_business_id"]
    target = member("FARM_MANAGER", fid)
    rows("INSERT INTO farm_business_verification (farm_business_id, verification_type, external_id_value_masked, "
         "verification_status) VALUES (%s, 'RESIDENT_ID', %s, 'PENDING')", (fid, RAW))
    h = login(client, owner)
    with caplog.at_level(logging.DEBUG):
        texts = [
            client.get(f"/api/v1/farm-businesses/{fid}", headers=h).text,
            client.get("/api/v1/farm-businesses", headers=h).text,
            client.get("/api/v1/auth/me", headers=h).text,
            client.post(f"/api/v1/users/{target['app_user_id']}/roles",
                        json={"role_code": "SALES_MANAGER", "farm_business_id": str(fid)}, headers=h).text,
            client.get(_url(target), headers=h).text,
        ]
    assert all(RAW not in t for t in texts) and RAW not in caplog.text
    assert RAW not in str(rows("SELECT before_value, after_value, reason FROM audit_log"))
