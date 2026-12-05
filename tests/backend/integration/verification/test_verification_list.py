"""GET /farm-businesses/{id}/verifications and GET /verifications?status= (WO-112b; ADR-0170 #2, FR-AUTH-08/10/17,
BMD-0016, ADR-0020/0030).

No TC id exists for these endpoints (ADR-0170 came after the case catalog), so the tests are traced to the FRs only.
Account list: ACCOUNT_VERIFY holders of THAT account (FARM_OWNER, ACCOUNT_MANAGER). Global list: the platform
SYS_ADMIN (``primary_role_code``) sees the pending self declarations of all accounts (the manual approval path of
BMD-0016). A verification list is not a look-up of an external identifier: it only carries the stored masked value, so
no audit row is written. Real PostgreSQL in a throwaway schema (PD-21).
"""
from __future__ import annotations

import pytest
from ver_tcmark import login

API = "/api/v1"
ROLES = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]
ALLOWED = {"FARM_OWNER", "ACCOUNT_MANAGER"}
RAW_BIZ = "123-45-67890"
RAW_CORP = "1101111234567"
BIZ = {"verification_type": "FARM_BUSINESS_REG_NO", "external_id_value": RAW_BIZ}
SELF = {"verification_type": "SELF_DECLARATION", "external_id_value": "SELF-1234"}
KEYS = {"verification_id", "farm_business_id", "verification_type", "external_id_value_masked", "verification_status",
        "requested_by", "requested_by_user_id", "requested_at", "processed_by", "processed_by_user_id", "processed_at"}


def _furl(fid) -> str:
    return f"{API}/farm-businesses/{fid}/verifications"


@pytest.fixture()
def world(client, make_user, make_farm, member):
    owner = make_user(role="FARM_OWNER")
    farm = make_farm(owner)
    fid = farm["farm_business_id"]
    am = member("ACCOUNT_MANAGER", fid)
    return {"owner": owner, "am": am, "fid": fid, "ho": login(client, owner), "ha": login(client, am)}


def _joint(client, make_user, make_farm, body=SELF):
    """A non-legal joint farming organisation whose owner already filed the given verification."""
    owner = make_user(role="FARM_OWNER")
    farm = make_farm(owner, business_type="JOINT_FARMING_ORG")
    h = login(client, owner)
    r = client.post(_furl(farm["farm_business_id"]), json=body, headers=h)
    assert r.status_code == 201, r.text
    return owner, farm["farm_business_id"], r.json()["verification_id"], h


# @trace FR-AUTH-08, FR-AUTH-10, FR-AUTH-17
@pytest.mark.parametrize("role", ROLES)
def test_account_list_seven_roles(role, client, world, member, rows):
    fid = world["fid"]
    assert client.post(_furl(fid), json=BIZ, headers=world["ho"]).status_code == 201
    h = world["ho"] if role == "FARM_OWNER" else world["ha"] if role == "ACCOUNT_MANAGER" else login(
        client, member(role, fid))
    r = client.get(_furl(fid), headers=h)
    if role in ALLOWED:
        assert r.status_code == 200, r.text
        assert len(r.json()["items"]) == 1
    else:
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text


# @trace FR-AUTH-08, FR-AUTH-10, FR-AUTH-17
def test_account_list_body_masked_value_requester_processor_and_no_raw_identifier(client, world, rows, caplog):
    fid = world["fid"]
    v1 = client.post(_furl(fid), json=BIZ, headers=world["ho"]).json()["verification_id"]
    v2 = client.post(_furl(fid), json={"verification_type": "FARM_BUSINESS_REG_NO", "external_id_value": "987-65-43210"},
                     headers=world["ha"]).json()["verification_id"]
    assert client.post(f"{API}/verifications/{v1}/approve", headers=world["ha"]).status_code == 200  # AM approves FO's
    before = rows("SELECT count(*) AS n FROM audit_log")[0]["n"]
    with caplog.at_level("DEBUG"):
        r = client.get(_furl(fid), headers=world["ho"])
    assert r.status_code == 200, r.text
    items = {i["verification_id"]: i for i in r.json()["items"]}
    assert set(r.json()) == {"items"} and set(items) == {v1, v2}
    for it in items.values():
        assert set(it) == KEYS
        assert it["farm_business_id"] == str(fid) and it["verification_type"] == "FARM_BUSINESS_REG_NO"
        assert it["external_id_value_masked"] and RAW_BIZ not in it["external_id_value_masked"]
    a, b = items[v1], items[v2]
    assert a["verification_status"] == "APPROVED" and b["verification_status"] == "PENDING"
    assert a["requested_by"] == str(world["owner"]["app_user_id"])
    assert a["requested_by_user_id"] == world["owner"]["user_id"]
    assert a["processed_by"] == str(world["am"]["app_user_id"]) and a["processed_by_user_id"] == world["am"]["user_id"]
    assert a["processed_at"] is not None and a["requested_at"] is not None
    assert b["requested_by"] == str(world["am"]["app_user_id"])
    assert b["processed_by"] is None and b["processed_by_user_id"] is None and b["processed_at"] is None
    for raw in (RAW_BIZ, "987-65-43210", "9876543210", "1234567890"):
        assert raw not in r.text and raw not in caplog.text
    # newest first, and no audit row for a list read (not an identifier look-up, ADR-0170)
    assert [i["verification_id"] for i in r.json()["items"]] == [v2, v1]
    assert rows("SELECT count(*) AS n FROM audit_log")[0]["n"] == before


# @trace FR-AUTH-08, FR-AUTH-10, FR-AUTH-17
def test_account_list_is_empty_for_an_account_without_verifications_and_never_shows_other_accounts(
    client, world, make_user, make_farm
):
    other_owner = make_user(role="FARM_OWNER")
    other = make_farm(other_owner)["farm_business_id"]
    ho_other = login(client, other_owner)
    assert client.post(_furl(other), json=BIZ, headers=ho_other).status_code == 201
    r = client.get(_furl(world["fid"]), headers=world["ho"])
    assert r.status_code == 200 and r.json() == {"items": []}
    # IDOR both ways: naming the other account is 403 (account scope first), never the other's rows
    for h, fid in ((world["ho"], other), (ho_other, world["fid"])):
        d = client.get(_furl(fid), headers=h)
        assert d.status_code == 403 and d.json()["error_code"] == "PERMISSION_DENIED"


# @trace FR-AUTH-08, FR-AUTH-10, FR-AUTH-17
def test_account_list_platform_admin_without_membership_and_unauthenticated(client, world, make_user):
    sa = login(client, make_user(role="SYS_ADMIN"))
    assert client.get(_furl(world["fid"]), headers=sa).status_code == 403  # ACCOUNT_VERIFY is an account right
    assert client.get(_furl(world["fid"])).status_code == 401


# @trace FR-AUTH-08, FR-AUTH-10, FR-AUTH-17
def test_global_pending_list_is_the_platform_admins_manual_approval_queue(client, make_user, make_farm, world):
    o1, f1, v1, _ = _joint(client, make_user, make_farm)
    _o2, _f2, v2, _ = _joint(client, make_user, make_farm)
    # a normal verification and an already decided self declaration must not be in the pending queue
    client.post(_furl(world["fid"]), json=BIZ, headers=world["ho"])
    _o3, _f3, v3, _ = _joint(client, make_user, make_farm)
    sa = login(client, make_user(role="SYS_ADMIN"))  # no membership anywhere
    assert client.post(f"{API}/verifications/{v3}/approve", headers=sa).status_code == 200
    r = client.get(f"{API}/verifications", params={"status": "PENDING"}, headers=sa)
    assert r.status_code == 200, r.text
    items = {i["verification_id"]: i for i in r.json()["items"]}
    assert {v1, v2} <= set(items) and v3 not in items
    assert all(i["verification_type"] == "SELF_DECLARATION" and i["verification_status"] == "PENDING"
               for i in items.values())
    one = items[v1]
    assert KEYS <= set(one) and one["farm_business_id"] == str(f1) and one["business_name"]
    assert one["requested_by"] == str(o1["app_user_id"]) and one["requested_by_user_id"] == o1["user_id"]
    assert one["external_id_value_masked"] is None  # a self declaration stores no identifier (WO-105)
    # decided ones show under their status
    ap = client.get(f"{API}/verifications", params={"status": "APPROVED"}, headers=sa).json()["items"]
    assert v3 in {i["verification_id"] for i in ap} and v1 not in {i["verification_id"] for i in ap}
    done = next(i for i in ap if i["verification_id"] == v3)
    assert done["processed_by"] and done["processed_at"]


# @trace FR-AUTH-08, FR-AUTH-10, FR-AUTH-17
@pytest.mark.parametrize("role", ROLES)
def test_global_list_seven_roles_only_the_platform_admin(role, client, world, member, make_user):
    if role == "SYS_ADMIN":
        h = login(client, make_user(role="SYS_ADMIN"))
    else:
        h = world["ho"] if role == "FARM_OWNER" else login(client, member(role, world["fid"]))
    r = client.get(f"{API}/verifications", params={"status": "PENDING"}, headers=h)
    if role == "SYS_ADMIN":
        assert r.status_code == 200, r.text
    else:
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, r.text)


# @trace FR-AUTH-08, FR-AUTH-10, FR-AUTH-17
def test_global_list_is_not_opened_by_a_sys_admin_role_row_alone(client, make_user, world, admin):
    """The platform shortcut is ``primary_role_code``: holding a SYS_ADMIN role row of an account is not enough."""
    from factories.memberships import add_membership

    u = make_user(role="FARM_MANAGER")
    add_membership(admin, u, world["fid"], "SYS_ADMIN")
    r = client.get(f"{API}/verifications", params={"status": "PENDING"}, headers=login(client, u))
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"


# @trace FR-AUTH-08, FR-AUTH-10, FR-AUTH-17
def test_global_list_status_filter_validation_and_default(client, make_user, make_farm):
    _o, _f, v, _h = _joint(client, make_user, make_farm)
    sa = login(client, make_user(role="SYS_ADMIN"))
    for bad in ("DONE", "pending", "", "PENDING;DROP"):
        r = client.get(f"{API}/verifications", params={"status": bad}, headers=sa)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (bad, r.status_code)
    default = client.get(f"{API}/verifications", headers=sa)  # the queue is the default view
    assert default.status_code == 200 and v in {i["verification_id"] for i in default.json()["items"]}
    assert client.get(f"{API}/verifications").status_code == 401


# @trace FR-AUTH-08, FR-AUTH-10, FR-AUTH-17
def test_global_list_with_an_account_named_is_account_scoped_like_every_other_route(client, world, make_user):
    """Naming ``farm_business_id`` makes the call account-scoped (ACCOUNT_VERIFY in THAT account, no SYS_ADMIN
    shortcut), the same rule as GET /farm-businesses; no cross-account rows can be read through it."""
    assert client.post(_furl(world["fid"]), json=BIZ, headers=world["ho"]).status_code == 201
    r = client.get(f"{API}/verifications", params={"farm_business_id": str(world["fid"])}, headers=world["ho"])
    assert r.status_code == 200 and {i["farm_business_id"] for i in r.json()["items"]} == {str(world["fid"])}
    sa = login(client, make_user(role="SYS_ADMIN"))
    assert client.get(f"{API}/verifications", params={"farm_business_id": str(world["fid"])}, headers=sa
                      ).status_code == 403
    other = login(client, make_user(role="FARM_OWNER"))
    assert client.get(f"{API}/verifications", params={"farm_business_id": str(world["fid"])}, headers=other
                      ).status_code == 403
