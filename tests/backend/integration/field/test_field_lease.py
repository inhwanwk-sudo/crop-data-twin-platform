"""Lease contracts: GET/POST /fields/{id}/lease-contracts, PATCH /lease-contracts/{id}, POST .../cancel (FR-FIELD-04).

@trace FR-FIELD-04
"""
from __future__ import annotations

import pytest
from field_tcmark import field_body, tc

OK = {"lessor_name": "홍길동", "contract_start_date": "2027-05-10", "contract_end_date": "2028-05-09",
      "rent_amount": 100000}


def _leased(client, w, ownership="LEASED"):
    r = client.post("/api/v1/fields", params={"farm_business_id": str(w["fid"])},
                    json=field_body(ownership_type=ownership), headers=w["h"]["FARM_OWNER"])
    assert r.status_code == 201, r.text
    return r.json()


def _lease(client, w, fid, role="FARM_OWNER", **over):
    return client.post(f"/api/v1/fields/{fid}/lease-contracts", json={**OK, **over}, headers=w["h"][role])


# @trace FR-FIELD-04
@tc("TC-FR-FIELD-04-01-IT", "TC-FR-FIELD-04-04-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER"])
def test_post_and_get_lease_contracts(tc, client, world, role):
    f = _leased(client, world)
    r = _lease(client, world, f["field_id"], role)
    assert r.status_code == 201, r.text
    b = r.json()
    assert (b["lessor_name"], b["contract_start_date"], b["contract_end_date"], b["rent_amount"], b["is_renewed"]) == (
        "홍길동", "2027-05-10", "2028-05-09", 100000, False)
    g = client.get(f"/api/v1/fields/{f['field_id']}/lease-contracts", headers=world["h"][role])
    assert g.status_code == 200 and [i["lease_contract_id"] for i in g.json()["items"]] == [b["lease_contract_id"]]


# @trace FR-FIELD-04
@tc("TC-FR-FIELD-04-02-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER"])
def test_patch_lease_contract(tc, client, world, rows, role):
    f = _leased(client, world)
    c = _lease(client, world, f["field_id"]).json()
    r = client.patch(f"/api/v1/lease-contracts/{c['lease_contract_id']}",
                     json={"is_renewed": True, "contract_end_date": "2029-05-09", "reason": "정정 사유"}, headers=world["h"][role])
    assert r.status_code == 200, r.text
    assert r.json()["is_renewed"] is True and r.json()["contract_end_date"] == "2029-05-09"
    aud = rows("SELECT * FROM audit_log WHERE entity_type='field_lease_contract' AND entity_id=%s AND action_type='UPDATE'",
               (c["lease_contract_id"],))
    assert len(aud) == 1 and aud[0]["before_value"]["contract_end_date"] == "2028-05-09"


# @trace FR-FIELD-04
@tc("TC-FR-FIELD-04-03-IT")
def test_patch_lease_validation(tc, client, world, rows):
    f = _leased(client, world)
    c = _lease(client, world, f["field_id"]).json()
    h = world["h"]["FARM_OWNER"]
    url = f"/api/v1/lease-contracts/{c['lease_contract_id']}"
    for body in ({"is_renewed": ""}, {"is_renewed": "테스트"}, {"contract_end_date": "2027-13-40"},
                 {"contract_end_date": None}, {"contract_end_date": "2027-05-01"}, {"lessor_name": "x"}):
        r = client.patch(url, json={**body, "reason": "정정 사유"}, headers=h)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", body
    assert rows("SELECT contract_end_date::text AS d FROM field_lease_contract WHERE lease_contract_id=%s",
                (c["lease_contract_id"],))[0]["d"] == "2028-05-09"
    # ASSUMPTION (ADR-0166 precedent): omitted fields in a PATCH are not an error (case step 1 conflicts, see RESULT)
    assert client.patch(url, json={"reason": "정정 사유"}, headers=h).status_code == 200


# @trace FR-FIELD-04
@tc("TC-FR-FIELD-04-05-IT")
def test_post_lease_validation(tc, client, world, rows):
    f = _leased(client, world)
    n0 = rows("SELECT count(*) AS n FROM field_lease_contract WHERE field_id=%s", (f["field_id"],))[0]["n"]
    for key in OK:
        body = {k: v for k, v in OK.items() if k != key}
        r = client.post(f"/api/v1/fields/{f['field_id']}/lease-contracts", json=body, headers=world["h"]["FARM_OWNER"])
        assert r.status_code == 400 and key in {fe["field"] for fe in r.json()["field_errors"]}, key
    bad = {"lessor_name": "", "contract_start_date": "2027-13-40", "contract_end_date": "2027-13-40", "rent_amount": -1}
    for key, val in bad.items():
        assert _lease(client, world, f["field_id"], **{key: val}).status_code == 400, key
    assert _lease(client, world, f["field_id"], contract_end_date="2027-05-09").status_code == 400  # end before start
    assert _lease(client, world, f["field_id"], contract_end_date="2027-05-10").status_code == 201  # same day is fine
    assert rows("SELECT count(*) AS n FROM field_lease_contract WHERE field_id=%s", (f["field_id"],))[0]["n"] == n0 + 1


# @trace FR-FIELD-04
@tc("TC-FR-FIELD-04-06-IT", "TC-FR-FIELD-04-15-IT")
def test_cancel_lease_contract(tc, client, world, rows):
    f = _leased(client, world)
    c = _lease(client, world, f["field_id"]).json()
    c2 = _lease(client, world, f["field_id"], contract_start_date="2029-01-01", contract_end_date="2029-12-31").json()
    h = world["h"]["FARM_MANAGER"]
    r = client.post(f"/api/v1/lease-contracts/{c['lease_contract_id']}/cancel", json={"reason": "해지"}, headers=h)
    assert r.status_code == 200 and r.json()["cancelled_at"] and r.json()["cancel_reason"] == "해지"
    items = client.get(f"/api/v1/fields/{f['field_id']}/lease-contracts", headers=h).json()["items"]
    assert [i["lease_contract_id"] for i in items] == [c2["lease_contract_id"]]  # cancelled row leaves the list
    inc = client.get(f"/api/v1/fields/{f['field_id']}/lease-contracts", params={"include_cancelled": "true"}, headers=h)
    assert len(inc.json()["items"]) == 2
    assert rows("SELECT 1 FROM field_lease_contract WHERE lease_contract_id=%s", (c["lease_contract_id"],))  # no delete


# @trace FR-FIELD-04
@tc("TC-FR-FIELD-04-07-IT")
def test_cancel_lease_validation(tc, client, world, rows):
    f = _leased(client, world)
    c = _lease(client, world, f["field_id"]).json()
    for body in ({}, {"reason": ""}):
        r = client.post(f"/api/v1/lease-contracts/{c['lease_contract_id']}/cancel", json=body, headers=world["h"]["FARM_OWNER"])
        assert r.status_code == 400 and "reason" in {fe["field"] for fe in r.json()["field_errors"]}
    assert rows("SELECT cancelled_at FROM field_lease_contract WHERE lease_contract_id=%s",
                (c["lease_contract_id"],))[0]["cancelled_at"] is None


# @trace FR-FIELD-04
@tc("TC-FR-FIELD-04-08-IT", "TC-FR-FIELD-04-09-IT")
def test_cancel_lease_state_and_audit(tc, client, world, rows):
    f = _leased(client, world)
    c = _lease(client, world, f["field_id"]).json()
    h = world["h"]["FARM_OWNER"]
    url = f"/api/v1/lease-contracts/{c['lease_contract_id']}"
    assert client.post(f"{url}/cancel", json={"reason": "해지"}, headers=h).status_code == 200
    r = client.post(f"{url}/cancel", json={"reason": "again"}, headers=h)
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert client.patch(url, json={"is_renewed": True, "reason": "정정 사유"}, headers=h).status_code == 409
    aud = rows("SELECT * FROM audit_log WHERE entity_type='field_lease_contract' AND entity_id=%s AND action_type='CANCEL'",
               (c["lease_contract_id"],))
    assert len(aud) == 1 and aud[0]["reason"] == "해지" and aud[0]["actor_role"] == "FARM_OWNER"
    assert aud[0]["before_value"]["cancelled_at"] is None and aud[0]["after_value"]["cancelled_at"]


# @trace FR-FIELD-04
@tc("TC-FR-FIELD-04-10-IT")
@pytest.mark.parametrize("role", ["FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"])
def test_lease_permissions_denied(tc, client, world, role):
    f = _leased(client, world)
    c = _lease(client, world, f["field_id"]).json()
    h = world["h"][role]
    assert client.get(f"/api/v1/fields/{f['field_id']}/lease-contracts", headers=h).status_code == 403
    assert _lease(client, world, f["field_id"], role).status_code == 403
    assert client.patch(f"/api/v1/lease-contracts/{c['lease_contract_id']}", json={"is_renewed": True}, headers=h).status_code == 403
    assert client.post(f"/api/v1/lease-contracts/{c['lease_contract_id']}/cancel", json={"reason": "x"}, headers=h).status_code == 403


# @trace FR-FIELD-04
@tc("TC-FR-FIELD-04-10-IT")
def test_lease_other_account_denied(tc, client, world):
    f = _leased(client, world)
    c = _lease(client, world, f["field_id"]).json()
    h = world["h_b"]
    assert client.get(f"/api/v1/fields/{f['field_id']}/lease-contracts", headers=h).status_code == 403
    assert client.patch(f"/api/v1/lease-contracts/{c['lease_contract_id']}", json={"is_renewed": True}, headers=h).status_code == 403
    r = client.get(f"/api/v1/fields/{f['field_id']}/lease-contracts", params={"farm_business_id": str(world["fid_b"])},
                   headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 403


# @trace FR-FIELD-04
@tc("TC-FR-FIELD-04-13-IT")
def test_ownership_type_switch_and_multiple_contracts(tc, client, world):
    f = _leased(client, world, "OWNED")
    h = world["h"]["FARM_OWNER"]
    assert _lease(client, world, f["field_id"]).status_code == 422  # only a leased field takes a contract
    assert client.patch(f"/api/v1/fields/{f['field_id']}", json={"ownership_type": "LEASED", "reason": "정정 사유"}, headers=h).status_code == 200
    a = _lease(client, world, f["field_id"], is_renewed=False)
    b = _lease(client, world, f["field_id"], contract_start_date="2028-05-10", contract_end_date="2029-05-09",
               is_renewed=True)
    assert a.status_code == b.status_code == 201 and b.json()["is_renewed"] is True
    assert len(client.get(f"/api/v1/fields/{f['field_id']}/lease-contracts", headers=h).json()["items"]) == 2
    assert client.patch(f"/api/v1/fields/{f['field_id']}", json={"ownership_type": "OWNED", "reason": "정정 사유"}, headers=h).status_code == 200


# @trace FR-FIELD-04
@tc("TC-FR-FIELD-04-14-IT")
def test_lease_changes_do_not_touch_past_cycles(tc, client, world, rf, mk_cycle, rows):
    f = _leased(client, world)
    cyc = mk_cycle(world["fid"], f["field_id"], status="CLOSED")
    rf.insert("cost_log", crop_cycle_id=cyc["crop_cycle_id"], amount=500)
    before_c = rows("SELECT * FROM crop_cycle WHERE crop_cycle_id=%s", (cyc["crop_cycle_id"],))
    before_l = rows("SELECT * FROM cost_log WHERE crop_cycle_id=%s", (cyc["crop_cycle_id"],))
    c = _lease(client, world, f["field_id"]).json()
    h = world["h"]["FARM_OWNER"]
    client.patch(f"/api/v1/lease-contracts/{c['lease_contract_id']}", json={"is_renewed": True, "reason": "정정 사유"}, headers=h)
    client.patch(f"/api/v1/fields/{f['field_id']}", json={"ownership_type": "OWNED", "reason": "정정 사유"}, headers=h)
    client.post(f"/api/v1/lease-contracts/{c['lease_contract_id']}/cancel", json={"reason": "x"}, headers=h)
    assert rows("SELECT * FROM crop_cycle WHERE crop_cycle_id=%s", (cyc["crop_cycle_id"],)) == before_c
    assert rows("SELECT * FROM cost_log WHERE crop_cycle_id=%s", (cyc["crop_cycle_id"],)) == before_l
