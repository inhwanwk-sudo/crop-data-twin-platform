"""GET /farm-businesses, GET·PATCH /farm-businesses/{id} (FR-AUTH-06/07/09, ADR-0030/0067/0094/0117, PD-31).

Permission ACCOUNT_MANAGE (FARM_OWNER, ACCOUNT_MANAGER). The list shows every account the caller belongs to (N:M);
a platform SYS_ADMIN (``primary_role_code``) sees all (PD-31, no new permission code). Real PostgreSQL (PD-21).
"""
from __future__ import annotations

import logging

import pytest
from farm_tcmark import login, tc

API = "/api/v1/farm-businesses"
ALLOWED = ["FARM_OWNER", "ACCOUNT_MANAGER"]
DENIED = ["FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "CONSULTANT"]
RAW_ID = "9001011234567"  # looks like a resident number: must never appear in any response or log


def _row(rows, fid):
    return rows("SELECT * FROM farm_business WHERE farm_business_id = %s", (fid,))[0]


# @trace FR-AUTH-06, FR-AUTH-07, FR-AUTH-09
@tc("TC-FR-AUTH-06-01-IT", "TC-FR-AUTH-07-02-IT", "TC-FR-AUTH-09-02-IT")
@pytest.mark.parametrize("role", ALLOWED)
def test_get_detail_by_permitted_roles(tc, client, member, farm, owner, role):
    u = owner if role == "FARM_OWNER" else member(role, farm["farm_business_id"])
    r = client.get(f"{API}/{farm['farm_business_id']}", headers=login(client, u))
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["farm_business_id"] == str(farm["farm_business_id"])
    assert {"business_name", "business_type", "location", "labor_hours_per_day", "is_active", "representative",
            "verification_status", "updated_at"} <= set(b)
    assert b["representative"]["user_id"] == owner["user_id"]
    assert b["labor_hours_per_day"] == 8


# @trace FR-AUTH-06, FR-AUTH-07, FR-AUTH-09
@tc("TC-FR-AUTH-06-02-IT", "TC-FR-AUTH-07-03-IT", "TC-FR-AUTH-09-03-IT")
@pytest.mark.parametrize("role", ALLOWED)
def test_patch_by_permitted_roles_updates_and_audits(tc, client, member, farm, owner, rows, role):
    fid = farm["farm_business_id"]
    u = owner if role == "FARM_OWNER" else member(role, fid)
    h = login(client, u)
    # the minimal body of the case ({reason}) is accepted and changes nothing
    r0 = client.patch(f"{API}/{fid}", json={"reason": "테스트 사유"}, headers=h)
    assert r0.status_code == 200, r0.text
    before_audit = rows("SELECT count(*) AS n FROM audit_log WHERE entity_id = %s", (fid,))[0]["n"]
    r = client.patch(
        f"{API}/{fid}",
        json={"business_name": "바뀐 이름", "labor_hours_per_day": 6.5, "location": {"latitude": 35.0, "longitude": 126.5},
              "reason": "정보 정정"},
        headers=h,
    )
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["business_name"] == "바뀐 이름" and b["labor_hours_per_day"] == 6.5
    assert b["location"] == {"latitude": pytest.approx(35.0), "longitude": pytest.approx(126.5)}
    assert b["updated_at"] != r0.json()["updated_at"]
    aud = rows(
        "SELECT * FROM audit_log WHERE entity_type = 'farm_business' AND entity_id = %s AND action_type = 'UPDATE' "
        "ORDER BY performed_at DESC", (fid,),
    )
    assert len(aud) == 1 and aud[0]["reason"] == "정보 정정" and aud[0]["performed_by"] == u["app_user_id"]
    assert aud[0]["actor_role"] == role
    assert aud[0]["before_value"]["business_name"] == farm["business_name"]
    assert aud[0]["after_value"]["business_name"] == "바뀐 이름"
    assert rows("SELECT count(*) AS n FROM audit_log WHERE entity_id = %s", (fid,))[0]["n"] == before_audit + 1


# @trace FR-AUTH-06, FR-AUTH-07, FR-AUTH-09
@tc("TC-FR-AUTH-06-03-IT", "TC-FR-AUTH-07-04-IT", "TC-FR-AUTH-09-04-IT")
@pytest.mark.parametrize(
    "body, field",
    [
        ({}, "reason"),
        ({"business_name": "x"}, "reason"),
        ({"reason": ""}, "reason"),
        ({"reason": "   "}, "reason"),
        ({"reason": 5}, "reason"),
        ({"reason": "r", "business_name": ""}, "business_name"),
        ({"reason": "r", "business_name": None}, "business_name"),
        ({"reason": "r", "business_type": "COMPANY"}, "business_type"),
        ({"reason": "r", "business_type": ""}, "business_type"),
        ({"reason": "r", "labor_hours_per_day": 0}, "labor_hours_per_day"),
        ({"reason": "r", "labor_hours_per_day": 25}, "labor_hours_per_day"),
        ({"reason": "r", "location": {"latitude": 95, "longitude": 0}}, "location"),
        ({"reason": "r", "location": {"latitude": 1}}, "location"),
        ({"reason": "r", "representative_user_id": None}, "representative_user_id"),
        ({"reason": "r", "representative_user_id": ["a", "b"]}, "representative_user_id"),
        ({"reason": "r", "is_active": False}, "is_active"),
        ({"reason": "r", "expected_updated_at": "not-a-date"}, "expected_updated_at"),
    ],
)
def test_patch_validation_is_400_and_changes_nothing(tc, client, farm, owner, rows, body, field):
    fid = farm["farm_business_id"]
    before = _row(rows, fid)
    n = rows("SELECT count(*) AS n FROM audit_log")[0]["n"]
    r = client.patch(f"{API}/{fid}", json=body, headers=login(client, owner))
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert field in {fe["field"].split(".")[0] for fe in r.json()["field_errors"]}
    assert _row(rows, fid) == before
    assert rows("SELECT count(*) AS n FROM audit_log")[0]["n"] == n


# @trace FR-AUTH-06
@tc("TC-FR-AUTH-06-04-IT")
def test_get_detail_is_403_for_other_roles_and_outside_accounts(
    tc, client, member, farm, farm_b, make_user, admin
):
    fid = farm["farm_business_id"]
    for role in DENIED:
        r = client.get(f"{API}/{fid}", headers=login(client, member(role, fid)))
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", role
    # case lists SA among the denied: a SYS_ADMIN role held in the account carries no ACCOUNT_MANAGE (DDL 18 seed)
    sa = make_user(role="FARM_MANAGER")  # display role is not SYS_ADMIN here, only the account role is
    from factories.memberships import add_membership

    add_membership(admin, sa, fid, "SYS_ADMIN")
    assert client.get(f"{API}/{fid}", headers=login(client, sa)).status_code == 403
    # a FARM_OWNER of another account is outside the scope
    other_owner = member("FARM_OWNER", farm_b["farm_business_id"])
    r = client.get(f"{API}/{fid}", headers=login(client, other_owner))
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert client.get(f"{API}/{fid}").status_code == 401


# @trace FR-AUTH-06
@tc("TC-FR-AUTH-06-04-IT")
def test_denied_patch_changes_nothing(tc, client, member, farm, rows):
    fid = farm["farm_business_id"]
    before, n = _row(rows, fid), rows("SELECT count(*) AS n FROM audit_log")[0]["n"]
    for role in DENIED:
        r = client.patch(f"{API}/{fid}", json={"business_name": "해킹", "reason": "r"},
                         headers=login(client, member(role, fid)))
        assert r.status_code == 403, role
    assert _row(rows, fid) == before and rows("SELECT count(*) AS n FROM audit_log")[0]["n"] == n


# @trace FR-AUTH-06
@tc("TC-FR-AUTH-06-04-IT")
def test_unknown_or_inactive_account_is_403_not_a_leak(tc, client, owner, farm, admin):
    h = login(client, owner)
    assert client.get(f"{API}/00000000-0000-0000-0000-000000000000", headers=h).status_code == 403
    assert client.get(f"{API}/not-a-uuid", headers=h).status_code == 400
    cur = admin.cursor()
    cur.execute("UPDATE farm_business SET is_active = FALSE WHERE farm_business_id = %s", (farm["farm_business_id"],))
    cur.close()
    assert client.get(f"{API}/{farm['farm_business_id']}", headers=h).status_code == 403


# @trace FR-AUTH-07, FR-AUTH-09
@tc("TC-FR-AUTH-07-01-IT", "TC-FR-AUTH-09-01-IT")
@pytest.mark.parametrize("role", ALLOWED)
def test_list_shows_own_accounts_with_filters(tc, client, make_user, make_farm, member, rf, rows, role):
    owner = make_user(role="FARM_OWNER")
    mine = make_farm(owner, business_name="가나다 농장", business_type="CORPORATE_FARM")
    make_farm(owner, business_name="라마바 농장", business_type="INDIVIDUAL_FARMER")
    make_farm(make_user(role="FARM_OWNER"), business_name="남의 농장")
    u = owner if role == "FARM_OWNER" else member(role, mine["farm_business_id"])
    h = login(client, u)
    r = client.get(API, headers=h)
    assert r.status_code == 200, r.text
    names = [i["business_name"] for i in r.json()["items"]]
    assert "가나다 농장" in names and "남의 농장" not in names
    assert ("라마바 농장" in names) == (role == "FARM_OWNER")  # the account manager belongs to one account only
    assert [i["business_name"] for i in client.get(API, params={"q": "가나"}, headers=h).json()["items"]] == ["가나다 농장"]
    assert client.get(API, params={"q": "%"}, headers=h).json()["items"] == []  # LIKE wildcards are literal
    typed = client.get(API, params={"business_type": "CORPORATE_FARM"}, headers=h).json()["items"]
    assert [i["business_name"] for i in typed] == ["가나다 농장"]
    assert client.get(API, params={"business_type": "NOPE"}, headers=h).status_code == 400
    assert client.get(API, params={"verification_status": "NOPE"}, headers=h).status_code == 400
    assert client.get(API, params={"verification_status": "APPROVED"}, headers=h).json()["items"] == []
    rows("INSERT INTO farm_business_verification (farm_business_id, verification_type, external_id_value_masked, "
         "verification_status) VALUES (%s, 'FARM_BUSINESS_REG_NO', '******-***1234', 'APPROVED')",
         (mine["farm_business_id"],))
    approved = client.get(API, params={"verification_status": "APPROVED"}, headers=h).json()["items"]
    assert [i["business_name"] for i in approved] == ["가나다 농장"] and approved[0]["verification_status"] == "APPROVED"


# @trace FR-AUTH-07, FR-AUTH-09
@tc("TC-FR-AUTH-07-07-IT", "TC-FR-AUTH-09-05-IT")
def test_list_is_403_for_other_roles_and_users_without_membership(tc, client, member, farm, make_user):
    fid = farm["farm_business_id"]
    for role in DENIED:
        r = client.get(API, headers=login(client, member(role, fid)))
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", role
    # no membership at all (a user who has not created an account yet)
    assert client.get(API, headers=login(client, make_user(role="FARM_OWNER"))).status_code == 403
    assert client.get(API).status_code == 401


# @trace FR-AUTH-07, FR-AUTH-09
@tc("TC-FR-AUTH-07-07-IT", "TC-FR-AUTH-09-05-IT")
def test_sys_admin_role_inside_an_account_is_denied_but_platform_sys_admin_sees_all(
    tc, client, make_user, farm, farm_b, admin
):
    """Case text lists SA as denied (membership role without ACCOUNT_MANAGE: still 403). API spec 14 and PD-31 give a
    platform SYS_ADMIN (``primary_role_code``) the global list; reported in RESULT as a case/spec difference."""
    from factories.memberships import add_membership

    in_account = make_user(role="FARM_MANAGER")
    add_membership(admin, in_account, farm["farm_business_id"], "SYS_ADMIN")
    assert client.get(API, headers=login(client, in_account)).status_code == 403

    platform = make_user(role="SYS_ADMIN")  # no membership anywhere
    r = client.get(API, headers=login(client, platform))
    assert r.status_code == 200, r.text
    ids = {i["farm_business_id"] for i in r.json()["items"]}
    assert {str(farm["farm_business_id"]), str(farm_b["farm_business_id"])} <= ids
    # a global list is not a farm-scoped read: the detail still needs membership (PD-27 #3)
    assert client.get(f"{API}/{farm['farm_business_id']}", headers=login(client, platform)).status_code == 403


# @trace FR-AUTH-09
@tc("TC-FR-AUTH-09-08-IT")
def test_one_user_belongs_to_several_accounts_with_different_roles(tc, client, make_user, make_farm, member, admin):
    from factories.memberships import add_membership

    a = make_farm(make_user(role="FARM_OWNER"), business_name="A 농장")
    b = make_farm(make_user(role="FARM_OWNER"), business_name="B 농장")
    u = make_user(role="FARM_OWNER")
    add_membership(admin, u, a["farm_business_id"], "FARM_OWNER")
    add_membership(admin, u, b["farm_business_id"], "FIELD_WORKER")
    h = login(client, u)
    names = {i["business_name"] for i in client.get(API, headers=h).json()["items"]}
    assert {"A 농장", "B 농장"} <= names
    # the role of each account decides there (intersection, never a union across accounts)
    assert client.get(f"{API}/{a['farm_business_id']}", headers=h).status_code == 200
    assert client.get(f"{API}/{b['farm_business_id']}", headers=h).status_code == 403
    assert client.patch(f"{API}/{b['farm_business_id']}", json={"business_name": "x", "reason": "r"},
                        headers=h).status_code == 403
    # and the other way round: a field worker in A plus an owner in B does not manage A
    v = make_user(role="FARM_OWNER")
    add_membership(admin, v, a["farm_business_id"], "FIELD_WORKER")
    add_membership(admin, v, b["farm_business_id"], "FARM_OWNER")
    hv = login(client, v)
    assert client.get(f"{API}/{a['farm_business_id']}", headers=hv).status_code == 403
    assert client.get(f"{API}/{b['farm_business_id']}", headers=hv).status_code == 200


# @trace FR-AUTH-09
@tc("TC-FR-AUTH-09-08-IT")
def test_removed_invited_and_revoked_memberships_do_not_list(tc, client, make_user, make_farm, admin):
    from factories.memberships import add_membership

    owner_a = make_user(role="FARM_OWNER")
    a = make_farm(owner_a, business_name="활성 농장")
    removed = make_farm(make_user(role="FARM_OWNER"), business_name="제거됨 농장")
    revoked = make_farm(make_user(role="FARM_OWNER"), business_name="회수됨 농장")
    add_membership(admin, owner_a, removed["farm_business_id"], "FARM_OWNER", status="REMOVED")
    add_membership(admin, owner_a, revoked["farm_business_id"], "FARM_OWNER", revoked=True)
    names = {i["business_name"] for i in client.get(API, headers=login(client, owner_a)).json()["items"]}
    assert names == {a["business_name"]}


# @trace FR-AUTH-07
@tc("TC-FR-AUTH-07-11-IT")
def test_representative_change_rules(tc, client, make_user, make_farm, member, admin, rows):
    from factories.memberships import add_membership

    owner = make_user(role="FARM_OWNER")
    farm = make_farm(owner)
    fid = farm["farm_business_id"]
    co_owner = member("FARM_OWNER", fid)
    manager = member("FARM_MANAGER", fid)
    outsider = make_user(role="FARM_OWNER")
    acct = member("ACCOUNT_MANAGER", fid)
    h = login(client, owner)
    url = f"{API}/{fid}"
    body = {"reason": "대표자 변경"}
    # not an active FARM_OWNER (a manager, an outsider, an unknown id) -> 400
    for bad in (manager["user_id"], outsider["user_id"], "nosuchuser"):
        r = client.patch(url, json={**body, "representative_user_id": bad}, headers=h)
        assert r.status_code == 400 and r.json()["field_errors"][0]["field"] == "representative_user_id", bad
    # a revoked FARM_OWNER role or a removed membership does not qualify either
    ghost = make_user(role="FARM_OWNER")
    add_membership(admin, ghost, fid, "FARM_OWNER", revoked=True)
    assert client.patch(url, json={**body, "representative_user_id": ghost["user_id"]}, headers=h).status_code == 400
    assert rows("SELECT representative_user_id FROM farm_business WHERE farm_business_id = %s", (fid,))[0][
        "representative_user_id"] == owner["user_id"]
    # only the current representative may transfer: a co-owner and the account manager get 403
    for u in (co_owner, acct):
        r = client.patch(url, json={**body, "representative_user_id": co_owner["user_id"]}, headers=login(client, u))
        assert r.status_code == 403, u["primary_role_code"]
    # the representative hands over to an active FARM_OWNER member: 200, one representative, audited
    r = client.patch(url, json={**body, "representative_user_id": co_owner["user_id"]}, headers=h)
    assert r.status_code == 200 and r.json()["representative"]["user_id"] == co_owner["user_id"]
    assert rows("SELECT count(*) AS n FROM farm_business WHERE farm_business_id = %s AND representative_user_id = %s",
                (fid, co_owner["user_id"]))[0]["n"] == 1
    aud = rows("SELECT before_value, after_value FROM audit_log WHERE entity_id = %s AND action_type = 'UPDATE'", (fid,))
    assert aud[-1]["before_value"]["representative_user_id"] == owner["user_id"]
    assert aud[-1]["after_value"]["representative_user_id"] == co_owner["user_id"]
    # the previous representative keeps the FARM_OWNER role (default) but is no longer the one who may transfer
    r = client.patch(url, json={**body, "representative_user_id": owner["user_id"]}, headers=h)
    assert r.status_code == 403


# @trace FR-AUTH-06, FR-AUTH-07
@tc("TC-FR-AUTH-06-02-IT", "TC-FR-AUTH-07-03-IT")
def test_business_type_cannot_cross_the_prep_boundary_via_patch(tc, client, make_user, make_farm, rows):
    owner = make_user(role="FARM_OWNER")
    prep = make_farm(owner, business_type="FARM_STARTUP_PREP")
    formal = make_farm(owner, business_type="INDIVIDUAL_FARMER")
    h = login(client, owner)
    # formal <-> formal is a plain edit
    assert client.patch(f"{API}/{formal['farm_business_id']}", json={"business_type": "CORPORATE_FARM", "reason": "r"},
                        headers=h).status_code == 200
    # leaving the prep type is the convert endpoint's job (FR-AUTH-15); going back to it is impossible
    for fid, to in ((prep["farm_business_id"], "INDIVIDUAL_FARMER"), (formal["farm_business_id"], "FARM_STARTUP_PREP")):
        r = client.patch(f"{API}/{fid}", json={"business_type": to, "reason": "r"}, headers=h)
        assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", to
    assert rows("SELECT business_type FROM farm_business WHERE farm_business_id = %s", (prep["farm_business_id"],))[0][
        "business_type"] == "FARM_STARTUP_PREP"


# @trace FR-AUTH-07
@tc("TC-FR-AUTH-07-03-IT")
def test_concurrent_update_is_409_when_expected_updated_at_is_stale(tc, client, farm, owner):
    h = login(client, owner)
    fid = farm["farm_business_id"]
    first = client.get(f"{API}/{fid}", headers=h).json()["updated_at"]
    ok = client.patch(f"{API}/{fid}", json={"business_name": "첫 수정", "reason": "r", "expected_updated_at": first},
                      headers=h)
    assert ok.status_code == 200
    stale = client.patch(f"{API}/{fid}", json={"business_name": "늦은 수정", "reason": "r", "expected_updated_at": first},
                         headers=h)
    assert stale.status_code == 409 and stale.json()["error_code"] == "CONCURRENT_UPDATE"
    assert client.get(f"{API}/{fid}", headers=h).json()["business_name"] == "첫 수정"
    fresh = client.patch(f"{API}/{fid}", json={"business_name": "다시", "reason": "r",
                                               "expected_updated_at": ok.json()["updated_at"]}, headers=h)
    assert fresh.status_code == 200


# @trace FR-AUTH-14
@tc("TC-FR-AUTH-14-06-IT")
def test_account_responses_and_logs_never_contain_the_raw_identifier(tc, client, farm, owner, rows, caplog):
    fid = farm["farm_business_id"]
    rows("INSERT INTO farm_business_verification (farm_business_id, verification_type, external_id_value_masked, "
         "verification_status) VALUES (%s, 'RESIDENT_ID', %s, 'PENDING')", (fid, RAW_ID))
    h = login(client, owner)
    with caplog.at_level(logging.DEBUG):
        responses = [
            client.get(f"{API}/{fid}", headers=h),
            client.get(API, headers=h),
            client.patch(f"{API}/{fid}", json={"business_name": "이름", "reason": "r"}, headers=h),
        ]
    for r in responses:
        assert r.status_code == 200 and RAW_ID not in r.text
    assert RAW_ID not in caplog.text
    assert RAW_ID not in " ".join(str(x) for x in rows("SELECT before_value, after_value FROM audit_log"))


# @trace FR-AUTH-07, FR-AUTH-09
@tc("TC-FR-AUTH-07-07-IT", "TC-FR-AUTH-09-05-IT")
def test_naming_an_account_makes_the_list_account_scoped(tc, client, make_user, make_farm, member, farm, farm_b):
    """Like every route (ADR-0163 section 1): a call that names ``farm_business_id`` needs membership and ACCOUNT_MANAGE
    in THAT account; the platform SYS_ADMIN shortcut applies to the call that names none."""
    fid, fid_b = farm["farm_business_id"], farm_b["farm_business_id"]
    outsider = member("FARM_OWNER", fid_b)
    r = client.get(API, params={"farm_business_id": str(fid)}, headers=login(client, outsider))
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    platform = make_user(role="SYS_ADMIN")
    assert client.get(API, params={"farm_business_id": str(fid)}, headers=login(client, platform)).status_code == 403
    assert client.get(API, params={"farm_business_id": "x"}, headers=login(client, outsider)).status_code == 400
    ok = client.get(API, params={"farm_business_id": str(fid_b)}, headers=login(client, outsider))
    assert ok.status_code == 200 and [i["farm_business_id"] for i in ok.json()["items"]] == [str(fid_b)]
    for role in DENIED:
        r = client.get(API, params={"farm_business_id": str(fid)}, headers=login(client, member(role, fid)))
        assert r.status_code == 403, role


# @trace FR-AUTH-06, FR-AUTH-15, FR-AUTH-23
def test_unauthenticated_writes_with_invalid_bodies_are_401_not_400(client, farm):
    fid = farm["farm_business_id"]
    for method, url in (("POST", API), ("PATCH", f"{API}/{fid}"), ("POST", f"{API}/{fid}/convert")):
        r = client.request(method, url, json={})
        assert r.status_code == 401 and r.json()["error_code"] == "AUTH_REQUIRED", (method, url)
