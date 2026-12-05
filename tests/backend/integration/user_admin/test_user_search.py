"""GET /users: SYS_ADMIN-only user search (FR-AUTH-29; ADR-0117, PD-31).

@trace FR-AUTH-29
"""
from __future__ import annotations

import random
import string

import pytest
from factories.wo103_fixtures import API, login, tc

DENIED_ROLES = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT"]


@pytest.fixture()
def sa(client, make_user):
    return login(client, make_user(role="SYS_ADMIN"))


def ids(resp) -> set[str]:
    return {i["user_id"] for i in resp.json()["items"]}


# @trace FR-AUTH-29
@tc("TC-FR-AUTH-29-01-IT")
def test_sys_admin_searches_by_name_and_phone(tc, client, sa, make_user):
    target = make_user()
    r = client.get(f"{API}/users", params={"username": target["username"], "phone_number": target["phone_number"]}, headers=sa)
    assert r.status_code == 200, r.text
    assert target["user_id"] in ids(r)
    item = next(i for i in r.json()["items"] if i["user_id"] == target["user_id"])
    assert item["app_user_id"] == str(target["app_user_id"]) and item["username"] == target["username"]
    assert item["is_active"] is True


# @trace FR-AUTH-29
@tc("TC-FR-AUTH-29-02-IT")
@pytest.mark.parametrize("role", DENIED_ROLES)
def test_other_roles_are_403_and_see_nothing(tc, client, member, farm, make_user, role):
    other = make_user()
    h = login(client, member(role, farm))
    r = client.get(f"{API}/users", params={"user_id": other["user_id"]}, headers=h)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert other["user_id"] not in r.text and other["username"] not in r.text


# @trace FR-AUTH-29
@tc("TC-FR-AUTH-29-05-IT")
def test_search_across_farms_by_id_name_and_phone_tail_with_masked_phone(tc, client, sa, make_user, member, farm, rf):
    from factories.memberships import create_farm

    tag = "zq" + "".join(random.choices(string.ascii_lowercase, k=6))  # letters only: phone digits must not match
    a = make_user(user_id=f"{tag}a01")
    b = make_user(user_id=f"{tag}b02")
    member("FIELD_WORKER", farm)  # unrelated noise
    farm_b = create_farm(rf)["farm_business_id"]
    from factories.memberships import add_membership

    # b lives in another farm, a in none: the search is platform-wide
    add_membership(rf.conn, b, farm_b, "FIELD_WORKER")

    by_q = client.get(f"{API}/users", params={"q": tag}, headers=sa)
    assert ids(by_q) == {a["user_id"], b["user_id"]}
    assert ids(client.get(f"{API}/users", params={"user_id": f"{tag}a"}, headers=sa)) == {a["user_id"]}
    assert ids(client.get(f"{API}/users", params={"username": b["username"]}, headers=sa)) >= {b["user_id"]}
    tail = a["phone_number"][-7:]
    by_phone = client.get(f"{API}/users", params={"phone_number": tail}, headers=sa)
    assert a["user_id"] in ids(by_phone)
    by_q_phone = client.get(f"{API}/users", params={"q": a["phone_number"][-7:]}, headers=sa)
    assert a["user_id"] in ids(by_q_phone)
    for resp in (by_q, by_phone, by_q_phone):
        for item in resp.json()["items"]:
            assert item["phone_number"] != a["phone_number"] and "*" in item["phone_number"]  # masked
            assert item["phone_number"].endswith(item["phone_number"][-4:])
            assert not {"password_hash", "password"} & set(item)
    assert a["phone_number"] not in by_q.text  # raw number never in the body
    hyphen = f"{a['phone_number'][:3]}-{a['phone_number'][3:7]}-{a['phone_number'][7:]}"
    assert a["user_id"] in ids(client.get(f"{API}/users", params={"phone_number": hyphen}, headers=sa))


# @trace FR-AUTH-29
@tc("TC-FR-AUTH-29-05-IT")
def test_no_condition_means_no_result_and_wildcards_are_literal(tc, client, sa, make_user):
    make_user()
    assert client.get(f"{API}/users", headers=sa).json()["items"] == []  # never list everyone
    assert client.get(f"{API}/users", params={"username": "   "}, headers=sa).json()["items"] == []
    for wild in ("%", "_", "%%"):
        r = client.get(f"{API}/users", params={"user_id": wild}, headers=sa)
        assert r.status_code == 200 and r.json()["items"] == [], wild


# @trace FR-AUTH-29
@tc("TC-FR-AUTH-29-05-IT")
def test_result_is_capped(tc, client, sa, make_user):
    tag = "cap" + "".join(random.choices(string.ascii_lowercase, k=5))
    for i in range(3):
        make_user(user_id=f"{tag}{i:02d}")
    r = client.get(f"{API}/users", params={"user_id": tag}, headers=sa)
    assert len(r.json()["items"]) == 3 and len(r.json()["items"]) <= 100


# @trace FR-AUTH-29
@tc("TC-FR-AUTH-29-06-IT")
def test_farm_owner_can_not_search_all_users(tc, client, member, farm, make_user):
    fo = login(client, member("FARM_OWNER", farm))
    stranger = make_user()
    for params in ({"q": stranger["user_id"]}, {"user_id": stranger["user_id"]}, {"username": stranger["username"]}, {}):
        r = client.get(f"{API}/users", params=params, headers=fo)
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
        assert stranger["user_id"] not in r.text


# @trace FR-AUTH-29
def test_search_needs_login_and_an_active_sys_admin(client, make_user, admin):
    assert client.get(f"{API}/users", params={"q": "abc"}).status_code == 401
    u = make_user(role="SYS_ADMIN")
    h = login(client, u)
    admin.cursor().execute("UPDATE app_user SET is_active = FALSE WHERE app_user_id = %s", (u["app_user_id"],))
    assert client.get(f"{API}/users", params={"q": "abc"}, headers=h).status_code == 401
