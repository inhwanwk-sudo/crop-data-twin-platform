"""Plots of a field: GET/POST /fields/{id}/plots, PATCH /plots/{id}, POST /plots/{id}/cancel (FR-FIELD-02, ADR-0156 s2).

@trace FR-FIELD-02
"""
from __future__ import annotations

import pytest
from field_tcmark import field_body, tc


def _field(client, w, area=12345):
    r = client.post("/api/v1/fields", params={"farm_business_id": str(w["fid"])}, json=field_body(area_m2=area),
                    headers=w["h"]["FARM_OWNER"])
    assert r.status_code == 201, r.text
    return r.json()


def _plot(client, w, fid, code="A", area=6000, role="FARM_OWNER"):
    return client.post(f"/api/v1/fields/{fid}/plots", json={"plot_code": code, "area_m2": area}, headers=w["h"][role])


# @trace FR-FIELD-02
@tc("TC-FR-FIELD-02-10-IT")
def test_plot_register_update_cancel(tc, client, world, rows):
    f = _field(client, world)
    r = _plot(client, world, f["field_id"], "A", 6000)
    assert r.status_code == 201, r.text
    p = r.json()
    h = world["h"]["FARM_OWNER"]
    assert _plot(client, world, f["field_id"], "A", 100).status_code == 409  # duplicate code in the field
    r = client.patch(f"/api/v1/plots/{p['plot_id']}", json={"area_m2": 5000, "reason": "측량"}, headers=h)
    assert r.status_code == 200 and r.json()["area_m2"] == 5000
    for body in ({"area_m2": 4000}, {"area_m2": 4000, "reason": ""}):
        assert client.patch(f"/api/v1/plots/{p['plot_id']}", json=body, headers=h).status_code == 400
    r = client.patch(f"/api/v1/plots/{p['plot_id']}", json={"plot_code": "B", "reason": "x"}, headers=h)
    assert r.status_code == 400 and "plot_code" in {fe["field"] for fe in r.json()["field_errors"]}
    assert client.post(f"/api/v1/plots/{p['plot_id']}/cancel", json={}, headers=h).status_code == 400
    r = client.post(f"/api/v1/plots/{p['plot_id']}/cancel", json={"reason": "통합"}, headers=h)
    assert r.status_code == 200 and r.json()["cancelled_at"]
    assert client.post(f"/api/v1/plots/{p['plot_id']}/cancel", json={"reason": "again"}, headers=h).status_code == 409
    assert client.patch(f"/api/v1/plots/{p['plot_id']}", json={"area_m2": 1, "reason": "x"}, headers=h).status_code == 409
    assert _plot(client, world, f["field_id"], "A", 100).status_code == 201  # cancelled code can be reused
    lst = client.get(f"/api/v1/fields/{f['field_id']}/plots", headers=h).json()["items"]
    assert [x["plot_code"] for x in lst] == ["A"] and lst[0]["area_m2"] == 100
    inc = client.get(f"/api/v1/fields/{f['field_id']}/plots", params={"include_cancelled": "true"}, headers=h)
    assert len(inc.json()["items"]) == 2
    aud = rows("SELECT action_type FROM audit_log WHERE entity_type='field_plot' AND entity_id=%s ORDER BY performed_at",
               (p["plot_id"],))
    assert [a["action_type"] for a in aud] == ["CREATE", "UPDATE", "CANCEL"]


# @trace FR-FIELD-02
@tc("TC-FR-FIELD-02-10-IT")
def test_plot_validation_and_permissions(tc, client, world):
    f = _field(client, world)
    for area in (0, -5):
        assert _plot(client, world, f["field_id"], "Q", area).status_code == 400
    assert _plot(client, world, f["field_id"], "", 10).status_code == 400
    assert _plot(client, world, f["field_id"], "Q", 10, role="FARM_MANAGER").status_code == 201
    for role in ("FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"):
        assert _plot(client, world, f["field_id"], "Z" + role[:2], 10, role=role).status_code == 403
    assert client.post(f"/api/v1/fields/{f['field_id']}/plots", json={"plot_code": "Y", "area_m2": 1},
                       headers=world["h_b"]).status_code == 403


# @trace FR-FIELD-02
@tc("TC-FR-FIELD-02-11-IT")
def test_plot_area_sum_not_above_field_area(tc, client, world, rows):
    f = _field(client, world, 12345)
    assert _plot(client, world, f["field_id"], "A", 6000).status_code == 201
    assert _plot(client, world, f["field_id"], "B", 6345).status_code == 201  # sum == field area is allowed
    r = _plot(client, world, f["field_id"], "C", 100)
    assert r.status_code == 422 and r.json()["error_code"] == "UNPROCESSABLE"
    plots = client.get(f"/api/v1/fields/{f['field_id']}/plots", headers=world["h"]["FARM_OWNER"]).json()["items"]
    p = next(x for x in plots if x["plot_code"] == "A")
    r = client.patch(f"/api/v1/plots/{p['plot_id']}", json={"area_m2": 6001, "reason": "x"},
                     headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 422
    assert rows("SELECT count(*) AS n FROM field_plot WHERE field_id=%s", (f["field_id"],))[0]["n"] == 2
    # a cancelled plot frees its area
    client.post(f"/api/v1/plots/{p['plot_id']}/cancel", json={"reason": "x"}, headers=world["h"]["FARM_OWNER"])
    assert _plot(client, world, f["field_id"], "C", 100).status_code == 201


# @trace FR-FIELD-02
@tc("TC-FR-FIELD-02-12-IT")
@pytest.mark.parametrize("status", ["PLANNED", "IN_PROGRESS", "HARVESTED"])
def test_plot_with_running_cycle_cannot_be_cancelled(tc, client, world, rf, mk_cycle, status):
    f = _field(client, world)
    p = _plot(client, world, f["field_id"]).json()
    mk_cycle(world["fid"], f["field_id"], status=status, field_plot_id=p["plot_id"])
    r = client.post(f"/api/v1/plots/{p['plot_id']}/cancel", json={"reason": "x"}, headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"


# @trace FR-FIELD-02
@tc("TC-FR-FIELD-02-12-IT")
def test_plot_without_or_with_ended_cycle_can_be_cancelled(tc, client, world, mk_cycle):
    f = _field(client, world)
    p1 = _plot(client, world, f["field_id"], "A", 100).json()
    p2 = _plot(client, world, f["field_id"], "B", 100).json()
    mk_cycle(world["fid"], f["field_id"], status="CLOSED", field_plot_id=p2["plot_id"])
    h = world["h"]["FARM_MANAGER"]
    assert client.post(f"/api/v1/plots/{p1['plot_id']}/cancel", json={"reason": "x"}, headers=h).status_code == 200
    assert client.post(f"/api/v1/plots/{p2['plot_id']}/cancel", json={"reason": "x"}, headers=h).status_code == 200


# @trace FR-FIELD-02
def test_plot_cannot_shrink_below_running_cycle_area(client, world, mk_cycle):
    f = _field(client, world)
    p = _plot(client, world, f["field_id"], "A", 5000).json()
    mk_cycle(world["fid"], f["field_id"], status="IN_PROGRESS", field_plot_id=p["plot_id"], cultivation_area_m2=3000)
    h = world["h"]["FARM_OWNER"]
    assert client.patch(f"/api/v1/plots/{p['plot_id']}", json={"area_m2": 2999, "reason": "x"}, headers=h).status_code == 422
    assert client.patch(f"/api/v1/plots/{p['plot_id']}", json={"area_m2": 3000, "reason": "x"}, headers=h).status_code == 200


# @trace FR-FIELD-02, FR-AUTH-02
def test_plot_list_for_field_worker_only_when_assigned(client, world, mk_cycle, rf):
    f = _field(client, world)
    _plot(client, world, f["field_id"])
    fw = world["h"]["FIELD_WORKER"]
    assert client.get(f"/api/v1/fields/{f['field_id']}/plots", headers=fw).status_code == 403
    cyc = mk_cycle(world["fid"], f["field_id"], status="PLANNED")
    rf.insert("field_assignment", crop_cycle_id=cyc["crop_cycle_id"], user_id=world["users"]["FIELD_WORKER"]["app_user_id"])
    assert client.get(f"/api/v1/fields/{f['field_id']}/plots", headers=fw).status_code == 200
