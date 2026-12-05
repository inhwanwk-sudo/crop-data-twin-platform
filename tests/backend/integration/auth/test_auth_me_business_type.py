"""GET /auth/me carries the account type of every farm entry (ADR-0179 decision 2; WO-314; FR-AUTH-13).

Cases TC-FR-AUTH-13-11..13 (formerly proposed ``NEW-ME-BT-01..03``; renamed by qa, QA-D-074).
Real PostgreSQL in a throwaway schema.

@trace FR-AUTH-13
"""
from __future__ import annotations

import pytest
from tcmark import bearer, do_login, tc

URL = "/api/v1/auth/me"
TYPES = ["INDIVIDUAL_FARMER", "INDIVIDUAL_BUSINESS_FARMER", "CORPORATE_FARM", "JOINT_FARMING_ORG", "FARM_STARTUP_PREP"]


@pytest.fixture()
def new_farm(admin, auth_schema):
    from factories.db_rows import RowFactory
    from factories.memberships import create_farm

    rf = RowFactory(admin, auth_schema)

    def _f(**kw):
        return create_farm(rf, **kw)

    return _f


@pytest.fixture()
def member(admin, make_user):
    from factories.memberships import add_membership

    def _m(role, farm_id, user=None, **kw):
        u = user or make_user(role=role)
        u["user_farm_role_id"] = add_membership(admin, u, farm_id, role, **kw)
        return u

    return _m


def _me(client, user) -> dict:
    r = do_login(client, user["user_id"], user["plain_password"])
    assert r.status_code == 200, r.text
    got = client.get(URL, headers=bearer(r.json()["access_token"]))
    assert got.status_code == 200, got.text
    return got.json()


@tc("TC-FR-AUTH-13-11-IT")
@pytest.mark.parametrize("btype", TYPES)
def test_TC_FR_AUTH_13_11_every_farm_entry_has_its_business_type(tc, btype, client, member, new_farm):
    farm = new_farm(business_type=btype)
    u = member("FARM_OWNER", farm["farm_business_id"])
    body = _me(client, u)
    assert [m["business_type"] for m in body["memberships"]] == [btype]


@tc("TC-FR-AUTH-13-12-IT")
def test_TC_FR_AUTH_13_12_two_farms_two_types_and_existing_fields_are_unchanged(
    tc, client, make_user, member, new_farm
):
    fa = new_farm(business_name="가농장", business_type="FARM_STARTUP_PREP")
    fb = new_farm(business_name="나농장", business_type="CORPORATE_FARM")
    u = make_user()
    member("FARM_OWNER", fa["farm_business_id"], user=u)
    member("FIELD_WORKER", fb["farm_business_id"], user=u)
    body = _me(client, u)
    by_farm = {m["farm_business_id"]: m for m in body["memberships"]}
    assert by_farm[str(fa["farm_business_id"])]["business_type"] == "FARM_STARTUP_PREP"
    assert by_farm[str(fb["farm_business_id"])]["business_type"] == "CORPORATE_FARM"
    for m in body["memberships"]:
        assert {"farm_business_id", "farm_name", "role_code", "data_scope", "permissions"} <= set(m)
    assert set(body) == {"user", "memberships", "global_permissions"}  # nothing else added


@tc("TC-FR-AUTH-13-13-IT")
def test_TC_FR_AUTH_13_13_no_membership_means_no_entry_and_no_type(tc, client, make_user):
    assert _me(client, make_user())["memberships"] == []
