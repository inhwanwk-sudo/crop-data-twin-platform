"""POST /farm-businesses (FR-AUTH-23, FR-AUTH-07; ADR-0030/0032/0044/0094; API spec Core v1.26 section 14).

A signed-up user without any membership creates the first account; the same transaction adds the membership, the
FARM_OWNER role and the representative attribute. Real PostgreSQL in a throwaway schema (PD-21).
"""
from __future__ import annotations

import pytest
from farm_tcmark import login, tc

API = "/api/v1/farm-businesses"
ROLES = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]
TYPES = ["INDIVIDUAL_FARMER", "INDIVIDUAL_BUSINESS_FARMER", "CORPORATE_FARM", "JOINT_FARMING_ORG", "FARM_STARTUP_PREP"]
GOOD = {"business_name": "무안 테스트농장", "business_type": "INDIVIDUAL_FARMER"}


def _count(rows, table="farm_business") -> int:
    return rows(f"SELECT count(*) AS n FROM {table}")[0]["n"]


# @trace FR-AUTH-23, FR-AUTH-07
@tc("TC-FR-AUTH-23-01-IT", "TC-FR-AUTH-07-05-IT")
def test_first_account_creation_returns_201_with_representative(tc, client, make_user, rows):
    u = make_user(role="FARM_OWNER")  # a signed-up user: no membership yet
    r = client.post(API, json=GOOD, headers=login(client, u))
    assert r.status_code == 201, r.text
    b = r.json()
    assert b["business_name"] == GOOD["business_name"] and b["business_type"] == "INDIVIDUAL_FARMER"
    assert b["is_active"] is True
    # ADR-0094: representative name and contact are taken from the user (no copy), contact only as a reference
    assert b["representative"] == {"user_id": u["user_id"], "username": u["username"], "phone_number": u["phone_number"]}
    assert "representative_name" not in b
    fb = rows("SELECT * FROM farm_business WHERE farm_business_id = %s", (b["farm_business_id"],))[0]
    assert fb["representative_user_id"] == u["user_id"] and fb["created_by"] == u["app_user_id"]


# @trace FR-AUTH-23, FR-AUTH-07
@tc("TC-FR-AUTH-23-02-IT", "TC-FR-AUTH-07-06-IT")
@pytest.mark.parametrize(
    "mutate, field",
    [
        (lambda b: b.pop("business_name"), "business_name"),
        (lambda b: b.pop("business_type"), "business_type"),
        (lambda b: b.update(business_name=""), "business_name"),
        (lambda b: b.update(business_name="   "), "business_name"),
        (lambda b: b.update(business_type=""), "business_type"),
        (lambda b: b.update(business_type="개인 농업인"), "business_type"),
        (lambda b: b.update(business_type="COMPANY"), "business_type"),
        (lambda b: b.update(labor_hours_per_day=0), "labor_hours_per_day"),
        (lambda b: b.update(labor_hours_per_day=25), "labor_hours_per_day"),
        (lambda b: b.update(location={"latitude": 91, "longitude": 126}), "location"),
        (lambda b: b.update(primary_role_code="SYS_ADMIN"), "primary_role_code"),
        (lambda b: b.update(role_code="SYS_ADMIN"), "role_code"),
    ],
)
def test_validation_failures_are_400_and_change_nothing(tc, client, make_user, rows, mutate, field):
    h = login(client, make_user(role="FARM_OWNER"))
    body = dict(GOOD)
    mutate(body)
    n_fb, n_role, n_aud = _count(rows), _count(rows, "user_farm_role"), _count(rows, "audit_log")
    r = client.post(API, json=body, headers=h)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert field in {fe["field"].split(".")[0] for fe in r.json()["field_errors"]}
    assert (_count(rows), _count(rows, "user_farm_role"), _count(rows, "audit_log")) == (n_fb, n_role, n_aud)


# @trace FR-AUTH-23, FR-AUTH-07
@tc("TC-FR-AUTH-23-03-IT")
@pytest.mark.parametrize("role", ROLES)
def test_every_signed_in_user_without_membership_may_create_the_first_account(tc, client, make_user, role):
    """Case: allowed FO FM FW SM AM CO SA, denied none (ACCOUNT_CREATE has no role restriction, SCR-ACCOUNT-01).
    A user who holds no role yet (every role label is only the display role here) is never blocked."""
    r = client.post(API, json=GOOD, headers=login(client, make_user(role=role)))
    assert r.status_code == 201, (role, r.text)


# @trace FR-AUTH-23
@tc("TC-FR-AUTH-23-03-IT")
@pytest.mark.parametrize("role", [r for r in ROLES if r != "CONSULTANT"])
def test_members_with_a_writing_role_may_create_another_account(tc, client, member, farm_b, role):
    r = client.post(API, json=GOOD, headers=login(client, member(role, farm_b["farm_business_id"])))
    assert r.status_code == 201, (role, r.text)


# @trace FR-AUTH-23
@tc("TC-FR-AUTH-23-03-IT")
def test_a_read_only_consultant_member_is_refused_unlike_the_case_text(tc, client, member, farm_b, admin, rows):
    """DIFFERENCE TO THE CASE (reported): TC-FR-AUTH-23-03 lists CO as allowed, but PD-26 (auto-approved, also
    asserted by tests/qa test_permission_matrix) makes the server refuse CONSULTANT x ACCOUNT_CREATE (READ_ONLY scope
    allows VIEW only, evaluated like every other permission). Once he also holds a writing role he may create."""
    from factories.memberships import add_membership

    fid = farm_b["farm_business_id"]
    co = member("CONSULTANT", fid)
    n = rows("SELECT count(*) AS n FROM farm_business")[0]["n"]
    r = client.post(API, json=GOOD, headers=login(client, co))
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert rows("SELECT count(*) AS n FROM farm_business")[0]["n"] == n
    add_membership(admin, co, fid, "FARM_MANAGER")
    assert client.post(API, json=GOOD, headers=login(client, co)).status_code == 201


# @trace FR-AUTH-23
@tc("TC-FR-AUTH-23-03-IT")
def test_unauthenticated_and_inactive_users_get_401_and_nothing_is_created(tc, client, make_user, rows, admin):
    n = _count(rows)
    r = client.post(API, json=GOOD)
    assert r.status_code == 401 and r.json()["error_code"] == "AUTH_REQUIRED"
    u = make_user(role="FARM_OWNER")
    h = login(client, u)
    cur = admin.cursor()
    cur.execute("UPDATE app_user SET is_active = FALSE WHERE app_user_id = %s", (u["app_user_id"],))
    cur.close()
    assert client.post(API, json=GOOD, headers=h).status_code == 401
    assert _count(rows) == n


# @trace FR-AUTH-23
@tc("TC-FR-AUTH-23-06-IT")
def test_creator_becomes_active_farm_owner_member_and_representative_atomically(tc, client, make_user, rows):
    u = make_user(role="FARM_OWNER")
    r = client.post(API, json=GOOD, headers=login(client, u))
    assert r.status_code == 201, r.text
    fid = r.json()["farm_business_id"]
    roles = rows(
        "SELECT role_code, revoked_at, granted_by FROM user_farm_role WHERE user_id = %s AND farm_business_id = %s",
        (u["app_user_id"], fid),
    )
    assert [(x["role_code"], x["revoked_at"]) for x in roles] == [("FARM_OWNER", None)]
    assert roles[0]["granted_by"] == u["app_user_id"]
    mem = rows("SELECT status FROM user_farm_business WHERE user_id = %s AND farm_business_id = %s",
               (u["app_user_id"], fid))
    assert [m["status"] for m in mem] == ["ACTIVE"]
    # audit trail: farm creation and role grant
    aud = rows("SELECT entity_type, action_type FROM audit_log WHERE performed_by = %s", (u["app_user_id"],))
    assert {a["entity_type"] for a in aud} >= {"farm_business", "user_farm_role"}
    # the new owner can use the account at once (membership is effective immediately)
    assert client.get(f"{API}/{fid}", headers=login(client, u)).status_code == 200
    # PD-27 #4: creating an account never touches the display role of the user
    assert rows("SELECT primary_role_code FROM app_user WHERE app_user_id = %s", (u["app_user_id"],))[0][
        "primary_role_code"] == "FARM_OWNER"


# @trace FR-AUTH-23
@tc("TC-FR-AUTH-23-06-IT")
def test_creation_cannot_make_a_user_sys_admin(tc, client, make_user, rows):
    u = make_user(role="FIELD_WORKER")
    r = client.post(API, json=GOOD, headers=login(client, u))
    assert r.status_code == 201
    assert rows("SELECT primary_role_code FROM app_user WHERE app_user_id = %s", (u["app_user_id"],))[0][
        "primary_role_code"] == "FIELD_WORKER"
    # the account role is FARM_OWNER regardless of the request; the request cannot name a role
    assert rows("SELECT role_code FROM user_farm_role WHERE user_id = %s", (u["app_user_id"],))[0][
        "role_code"] == "FARM_OWNER"


# @trace FR-AUTH-23
@tc("TC-FR-AUTH-23-06-IT")
def test_failure_in_the_middle_rolls_everything_back(tc, client, make_user, rows, monkeypatch):
    from app.modules.farm_business import service

    def boom(*a, **k):
        raise RuntimeError("audit failed")

    monkeypatch.setattr(service.audit, "record", boom)
    u = make_user(role="FARM_OWNER")
    n_fb, n_role, n_mem = _count(rows), _count(rows, "user_farm_role"), _count(rows, "user_farm_business")
    r = client.post(API, json=GOOD, headers=login(client, u))
    assert r.status_code == 500
    assert (_count(rows), _count(rows, "user_farm_role"), _count(rows, "user_farm_business")) == (n_fb, n_role, n_mem)


# @trace FR-AUTH-07
@tc("TC-FR-AUTH-07-10-IT")
@pytest.mark.parametrize("btype", TYPES)
def test_five_business_types_are_created(tc, client, make_user, btype):
    r = client.post(API, json={"business_name": f"유형 {btype}", "business_type": btype},
                    headers=login(client, make_user(role="FARM_OWNER")))
    assert r.status_code == 201, r.text
    assert r.json()["business_type"] == btype


# @trace FR-AUTH-07
@tc("TC-FR-AUTH-07-10-IT")
@pytest.mark.parametrize(
    "bad", ["", "개인 농업인", "개인사업자 농업인", "농업법인", "공동영농조직", "귀농창농준비자", "individual_farmer", None, 1]
)
def test_other_type_values_are_400(tc, client, make_user, bad):
    r = client.post(API, json={"business_name": "x", "business_type": bad},
                    headers=login(client, make_user(role="FARM_OWNER")))
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"


# @trace FR-AUTH-07
@tc("TC-FR-AUTH-07-11-IT")
def test_creation_names_exactly_one_representative_the_creator(tc, client, make_user, rows):
    u, other = make_user(role="FARM_OWNER"), make_user(role="FARM_OWNER")
    h = login(client, u)
    # a representative other than the creator is not an active FARM_OWNER member of the new account: 400
    r = client.post(API, json={**GOOD, "representative_user_id": other["user_id"]}, headers=h)
    assert r.status_code == 400 and r.json()["field_errors"][0]["field"] == "representative_user_id"
    # two representatives (a list) is a type error
    r = client.post(API, json={**GOOD, "representative_user_id": [u["user_id"], other["user_id"]]}, headers=h)
    assert r.status_code == 400
    # naming the creator himself is fine and yields the same single representative
    r = client.post(API, json={**GOOD, "representative_user_id": u["user_id"]}, headers=h)
    assert r.status_code == 201 and r.json()["representative"]["user_id"] == u["user_id"]
    assert rows("SELECT count(*) AS n FROM farm_business WHERE representative_user_id = %s", (other["user_id"],))[0][
        "n"] == 0


# @trace FR-AUTH-07
@tc("TC-FR-AUTH-07-05-IT")
def test_optional_location_and_labor_hours_are_stored_and_returned(tc, client, make_user):
    h = login(client, make_user(role="FARM_OWNER"))
    r = client.post(API, json={**GOOD, "location": {"latitude": 34.99, "longitude": 126.4}, "labor_hours_per_day": 7.5},
                    headers=h)
    assert r.status_code == 201, r.text
    assert r.json()["location"] == {"latitude": pytest.approx(34.99), "longitude": pytest.approx(126.4)}
    assert r.json()["labor_hours_per_day"] == 7.5
    r2 = client.post(API, json=GOOD, headers=h)
    assert r2.json()["labor_hours_per_day"] == 8 and r2.json()["location"] is None  # DDL 5 default
