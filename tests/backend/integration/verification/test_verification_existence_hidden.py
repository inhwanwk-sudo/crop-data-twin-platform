"""QA-D-036 / ADR-0172 #2: approve/reject answer an unknown id and another account's id identically (403).

The only difference that can remain is timing (the unknown id skips the permission lookup of the owning account); this
is documented in app/core/README.md and not asserted.

@trace FR-AUTH-08
"""
from __future__ import annotations

import uuid

import pytest
from ver_tcmark import login

GOOD = {"verification_type": "FARM_BUSINESS_REG_NO", "external_id_value": "123-45-67890"}


def _req(client, h, farm_id, body):
    return client.post(f"/api/v1/farm-businesses/{farm_id}/verifications", json=body, headers=h)


@pytest.fixture()
def world(client, make_user, make_farm, member):
    owner = make_user(role="FARM_OWNER")
    fid = make_farm(owner)["farm_business_id"]
    am = member("ACCOUNT_MANAGER", fid)
    co = member("FARM_OWNER", fid)
    return {"fid": fid, "ho": login(client, owner), "ha": login(client, am), "hc": login(client, co)}


def _body(r) -> dict:
    b = dict(r.json())
    b.pop("request_id", None)
    b.pop("correlation_id", None)  # per request, not part of the answer
    return b


@pytest.mark.parametrize("action", ["approve", "reject"])
def test_unknown_id_and_other_accounts_id_are_the_same_403(client, world, farm_b, member, action):
    other_vid = _req(client, login(client, member("FARM_OWNER", farm_b["farm_business_id"])),
                     farm_b["farm_business_id"], GOOD).json()["verification_id"]
    unknown = uuid.uuid4()
    json = {"reason": "r"} if action == "reject" else None
    for h in (world["ha"], world["hc"], world["ho"]):  # callers holding ACCOUNT_VERIFY in their own account
        a = client.post(f"/api/v1/verifications/{other_vid}/{action}", json=json, headers=h)
        b = client.post(f"/api/v1/verifications/{unknown}/{action}", json=json, headers=h)
        assert a.status_code == b.status_code == 403
        assert _body(a) == _body(b) and a.json()["error_code"] == "PERMISSION_DENIED"
        # naming the caller's own account does not turn the unknown id into a 404 hint either
        c = client.post(f"/api/v1/verifications/{unknown}/{action}?farm_business_id={world['fid']}",
                        json=json, headers=h)
        assert c.status_code == 403 and _body(c) == _body(a)
