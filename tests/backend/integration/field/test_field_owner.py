"""Owner change on PATCH /fields/{id} (FR-FIELD-03; ADR-0156 section 3, ADR-0094).

@trace FR-FIELD-03
"""
from __future__ import annotations

import pytest
from field_tcmark import field_body, tc

API = "/api/v1/fields"


def _mk(client, w):
    r = client.post(API, params={"farm_business_id": str(w["fid"])}, json=field_body(), headers=w["h"]["FARM_OWNER"])
    assert r.status_code == 201, r.text
    return r.json()


# @trace FR-FIELD-03
@tc("TC-FR-FIELD-03-07-IT")
def test_owner_change_by_farm_owner_is_audited(tc, client, world, member, owner, rows):
    f = _mk(client, world)
    new = member("FARM_MANAGER", world["fid"])
    r = client.patch(f"{API}/{f['field_id']}", json={"owner_id": new["user_id"], "reason": "양도"},
                     headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 200, r.text
    assert r.json()["owner_id"] == new["user_id"]
    aud = rows("SELECT * FROM audit_log WHERE entity_type='field' AND entity_id=%s AND action_type='UPDATE'",
               (f["field_id"],))
    assert len(aud) == 1 and aud[0]["reason"] == "양도"
    assert aud[0]["before_value"]["owner_id"] == owner["user_id"] and aud[0]["after_value"]["owner_id"] == new["user_id"]
    assert aud[0]["actor_role"] == "FARM_OWNER"


# @trace FR-FIELD-03
@tc("TC-FR-FIELD-03-07-IT")
def test_owner_change_farm_manager_is_forbidden_even_with_field_update(tc, client, world, member, rows):
    f = _mk(client, world)
    new = member("FIELD_WORKER", world["fid"])
    r = client.patch(f"{API}/{f['field_id']}", json={"owner_id": new["user_id"], "reason": "x"},
                     headers=world["h"]["FARM_MANAGER"])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert rows("SELECT owner_id FROM field WHERE field_id=%s", (f["field_id"],))[0]["owner_id"] == f["owner_id"]
    # the same owner again is no change: a FARM_MANAGER may still send the other fields
    r = client.patch(f"{API}/{f['field_id']}", json={"owner_id": f["owner_id"], "name": "n", "reason": "정정 사유"},
                     headers=world["h"]["FARM_MANAGER"])
    assert r.status_code == 200


# @trace FR-FIELD-03
@tc("TC-FR-FIELD-03-07-IT")
def test_owner_change_target_must_be_active_member_of_same_account(tc, client, world, member, make_user, rows):
    f = _mk(client, world)
    h = world["h"]["FARM_OWNER"]
    stranger = make_user(role="FARM_MANAGER")  # no membership anywhere
    r = client.patch(f"{API}/{f['field_id']}", json={"owner_id": stranger["user_id"], "reason": "x"}, headers=h)
    assert r.status_code == 422 and r.json()["error_code"] == "UNPROCESSABLE"
    removed = member("FARM_MANAGER", world["fid"], status="REMOVED")
    assert client.patch(f"{API}/{f['field_id']}", json={"owner_id": removed["user_id"], "reason": "x"},
                        headers=h).status_code == 422
    other = member("FARM_MANAGER", world["fid_b"])  # active member of ANOTHER account
    assert client.patch(f"{API}/{f['field_id']}", json={"owner_id": other["user_id"], "reason": "x"},
                        headers=h).status_code == 422
    assert client.patch(f"{API}/{f['field_id']}", json={"owner_id": "nouser9999", "reason": "x"},
                        headers=h).status_code == 422
    assert rows("SELECT owner_id FROM field WHERE field_id=%s", (f["field_id"],))[0]["owner_id"] == f["owner_id"]


# @trace FR-FIELD-03
@tc("TC-FR-FIELD-03-07-IT")
def test_owner_change_requires_reason(tc, client, world, member, rows):
    f = _mk(client, world)
    new = member("FARM_MANAGER", world["fid"])
    h = world["h"]["FARM_OWNER"]
    for body in ({"owner_id": new["user_id"]}, {"owner_id": new["user_id"], "reason": "  "}):
        r = client.patch(f"{API}/{f['field_id']}", json=body, headers=h)
        assert r.status_code == 400 and "reason" in {fe["field"] for fe in r.json()["field_errors"]}
    assert rows("SELECT owner_id FROM field WHERE field_id=%s", (f["field_id"],))[0]["owner_id"] == f["owner_id"]


# @trace FR-FIELD-03
@tc("TC-FR-FIELD-03-07-IT")
def test_sys_admin_is_not_reachable_with_seed_grants(tc, client, world):
    """CONFLICT (RESULT): the case lists SYS_ADMIN -> 200, but DDL 18 gives SYS_ADMIN no FIELD_UPDATE and
    TC-FR-FIELD-02-07 lists SA as denied. The seed wins: the PATCH gate answers 403 before the owner rule."""
    f = _mk(client, world)
    r = client.patch(f"{API}/{f['field_id']}", json={"owner_id": f["owner_id"], "reason": "x"},
                     headers=world["h"]["SYS_ADMIN"])
    assert r.status_code == 403


def test_owner_gate_function_allows_owner_and_sys_admin_only():
    from app.modules.field import service

    assert service.may_change_owner(frozenset({"FARM_OWNER"})) and service.may_change_owner(frozenset({"SYS_ADMIN"}))
    assert service.may_change_owner(frozenset({"FARM_MANAGER", "FARM_OWNER"}))
    assert not service.may_change_owner(frozenset({"FARM_MANAGER"}))


# @trace FR-FIELD-03
def test_owner_set_at_creation_follows_the_same_gate(client, world, member):
    new = member("FARM_MANAGER", world["fid"])
    q = {"farm_business_id": str(world["fid"])}
    r = client.post(API, params=q, json=field_body(owner_id=new["user_id"]), headers=world["h"]["FARM_MANAGER"])
    assert r.status_code == 403
    r = client.post(API, params=q, json=field_body(owner_id=new["user_id"]), headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 201 and r.json()["owner_id"] == new["user_id"]


# @trace FR-FIELD-03
@tc("TC-FR-FIELD-03-06-IT", "TC-FR-FIELD-03-08-IT")
def test_owner_and_farm_changes_leave_history_untouched(tc, client, world, member, rf, mk_cycle, rows):
    f = _mk(client, world)
    cyc = mk_cycle(world["fid"], f["field_id"], status="CLOSED")
    rf.insert("cost_log", crop_cycle_id=cyc["crop_cycle_id"], amount=1000)
    snap_c = rows("SELECT * FROM crop_cycle WHERE crop_cycle_id=%s", (cyc["crop_cycle_id"],))
    snap_l = rows("SELECT * FROM cost_log WHERE crop_cycle_id=%s", (cyc["crop_cycle_id"],))
    new = member("FARM_MANAGER", world["fid"])
    h = world["h"]["FARM_OWNER"]
    assert client.patch(f"{API}/{f['field_id']}", json={"owner_id": new["user_id"], "reason": "양도"},
                        headers=h).status_code == 200
    # the owning account can never be moved by PATCH
    r = client.patch(f"{API}/{f['field_id']}", json={"farm_business_id": str(world["fid_b"]), "reason": "x"}, headers=h)
    assert r.status_code == 400
    assert rows("SELECT * FROM crop_cycle WHERE crop_cycle_id=%s", (cyc["crop_cycle_id"],)) == snap_c
    assert rows("SELECT * FROM cost_log WHERE crop_cycle_id=%s", (cyc["crop_cycle_id"],)) == snap_l
    assert rows("SELECT farm_business_id FROM field WHERE field_id=%s", (f["field_id"],))[0]["farm_business_id"] == world["fid"]


@pytest.mark.parametrize("bad", ["", "ab", "UPPER1234", "x" * 21])
def test_owner_id_format(client, world, bad):
    f = _mk(client, world)
    r = client.patch(f"{API}/{f['field_id']}", json={"owner_id": bad, "reason": "x"}, headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 400
