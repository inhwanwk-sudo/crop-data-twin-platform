"""GET /crop-cycles and /crop-cycles/{id}: roles, ASSIGNED_FIELDS (ADR-0168), sensitive fields, query rules, the shape the
field screen waits for (FR-CYCLE-06, FR-AUTH-02, FR-AUTH-04; ADR-0041, ADR-0168).

@trace FR-CYCLE-06
"""
from __future__ import annotations

import uuid

from cycle_tcmark import API, field_errors, tc

VIEW_ROLES = ("FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT")


# @trace FR-CYCLE-06
@tc("TC-FR-CYCLE-06-01-IT")
def test_list_by_every_viewing_role(tc, client, world, mk_cycle, new_field, assign_fw):
    f = new_field()
    a, b = mk_cycle(field=f), mk_cycle(field=f)
    assign_fw(a)
    for role in VIEW_ROLES:
        r = client.get(API, params={"farm_business_id": str(world["fid"]), "field_id": f["field_id"]},
                       headers=world["h"][role])
        assert r.status_code == 200, (role, r.text)
        ids = {x["crop_cycle_id"] for x in r.json()["items"]}
        want = {a["crop_cycle_id"]} if role == "FIELD_WORKER" else {a["crop_cycle_id"], b["crop_cycle_id"]}
        assert ids == want, (role, ids)


# @trace FR-CYCLE-06
@tc("TC-FR-CYCLE-06-01-IT")
def test_list_shape_matches_what_the_field_screen_waits_for(tc, client, world, mk_cycle, new_field):
    """frontend/src/features/field/types.ts parseCycles: {items:[{crop_cycle_id, field_id, field_plot_id, status}]}."""
    f = new_field()
    c = mk_cycle(field=f)
    r = client.get(API, params={"field_id": f["field_id"]}, headers=world["h"]["FARM_OWNER"])  # no farm query needed
    assert r.status_code == 200
    (item,) = r.json()["items"]
    assert item["crop_cycle_id"] == c["crop_cycle_id"] and item["field_id"] == f["field_id"]
    assert item["field_plot_id"] is None and item["status"] == "PLANNED"
    for key in ("crop_code", "variety_code", "season_year", "cultivation_type", "cycle_seq", "plot_code",
                "cultivation_area_m2", "planned_start_date", "end_date", "target_harvest_qty",
                "cultivation_type_review_status", "variety_review_status"):
        assert key in item, key


# @trace FR-CYCLE-06
@tc("TC-FR-CYCLE-06-01-IT")
def test_list_by_account_filters_and_order(tc, client, world, mk_cycle, new_field, new_variety, crop):
    f = new_field()
    h = world["h"]["FARM_OWNER"]
    rice = mk_cycle(field=f)
    onion = mk_cycle(field=f, variety=new_variety("ONION"))
    q = {"farm_business_id": str(world["fid"])}
    r = client.get(API, params={**q, "field_id": f["field_id"], "crop_id": str(crop("ONION")["crop_id"])}, headers=h)
    assert [x["crop_cycle_id"] for x in r.json()["items"]] == [onion["crop_cycle_id"]]
    r = client.get(API, params={**q, "field_id": f["field_id"], "status": "PLANNED"}, headers=h)
    assert {x["crop_cycle_id"] for x in r.json()["items"]} == {rice["crop_cycle_id"], onion["crop_cycle_id"]}
    r = client.get(API, params={**q, "field_id": f["field_id"], "status": "HARVESTED"}, headers=h)
    assert r.json()["items"] == []
    whole = client.get(API, params=q, headers=h).json()["items"]  # the whole account
    assert {rice["crop_cycle_id"], onion["crop_cycle_id"]} <= {x["crop_cycle_id"] for x in whole}
    assert all(x["farm_business_id"] == str(world["fid"]) for x in whole)
    assert [x["crop_cycle_id"] for x in whole] == sorted(x["crop_cycle_id"] for x in whole)


# @trace FR-CYCLE-06
@tc("TC-FR-CYCLE-06-01-IT")
def test_query_rules(tc, client, world, new_field):
    h = world["h"]["FARM_OWNER"]
    f = new_field()
    r = client.get(API, headers=h)  # neither account nor field
    assert r.status_code == 400 and "farm_business_id" in field_errors(r), r.text
    r = client.get(API, params={"farm_business_id": str(world["fid"]), "status": "BOGUS"}, headers=h)
    assert r.status_code == 400 and r.json()["error_code"] == "INVALID_QUERY", r.text
    r = client.get(API, params={"farm_business_id": str(world["fid"]), "crop_id": "nope"}, headers=h)
    assert r.status_code == 400 and r.json()["error_code"] in ("INVALID_QUERY", "VALIDATION_FAILED"), r.text
    r = client.get(API, params={"field_id": "nope"}, headers=h)
    assert r.status_code == 400, r.text
    # the field fixes the account: a different account in the query is refused
    r = client.get(API, params={"field_id": f["field_id"], "farm_business_id": str(world["fid_b"])}, headers=h)
    assert r.status_code == 403, r.text
    assert client.get(API, params={"field_id": str(uuid.uuid4())}, headers=h).status_code == 403


# @trace FR-CYCLE-06
@tc("TC-FR-CYCLE-06-02-IT")
def test_list_denied_for_sys_admin_other_accounts_and_anonymous(tc, client, world, mk_cycle, new_field):
    f = new_field()
    mk_cycle(field=f)
    p = {"farm_business_id": str(world["fid"]), "field_id": f["field_id"]}
    for h in (world["h"]["SYS_ADMIN"], world["h_b"], world["h_lonely"]):
        r = client.get(API, params=p, headers=h)
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    assert client.get(API, params=p).status_code == 401
    r = client.get(API, params={"farm_business_id": str(world["fid_b"])}, headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 403, r.text


# @trace FR-CYCLE-06
@tc("TC-FR-CYCLE-06-01-IT")
def test_field_worker_sees_only_assigned_cycles_and_loses_them_when_the_assignment_ends(tc, client, world, mk_cycle,
                                                                                      new_field, assign_fw):
    f = new_field()
    assigned, other = mk_cycle(field=f), mk_cycle(field=f)
    fw = world["h"]["FIELD_WORKER"]
    q = {"farm_business_id": str(world["fid"])}
    assert client.get(API, params={**q, "field_id": f["field_id"]}, headers=fw).status_code == 403  # not assigned yet
    asg = assign_fw(assigned)
    mine = client.get(API, params={**q, "field_id": f["field_id"]}, headers=fw).json()["items"]
    assert [x["crop_cycle_id"] for x in mine] == [assigned["crop_cycle_id"]]
    assert client.get(f"{API}/{assigned['crop_cycle_id']}", headers=fw).status_code == 200
    r = client.get(f"{API}/{other['crop_cycle_id']}", headers=fw)  # same field, not this cycle
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    assert client.get(f"{API}/{other['crop_cycle_id']}/history", headers=fw).status_code == 403
    whole = client.get(API, params=q, headers=fw).json()["items"]
    assert assigned["crop_cycle_id"] in {x["crop_cycle_id"] for x in whole}
    assert other["crop_cycle_id"] not in {x["crop_cycle_id"] for x in whole}
    ended = client.post(f"/api/v1/field-assignments/{asg['field_assignment_id']}/end", json={"reason": "배정 종료"},
                        headers=world["h"]["FARM_OWNER"])
    assert ended.status_code == 200
    assert client.get(f"{API}/{assigned['crop_cycle_id']}", headers=fw).status_code == 403
    whole = client.get(API, params=q, headers=fw).json()["items"]
    assert assigned["crop_cycle_id"] not in {x["crop_cycle_id"] for x in whole}


# @trace FR-CYCLE-06
@tc("TC-FR-CYCLE-06-01-IT")
def test_money_target_is_hidden_from_a_field_worker(tc, client, world, mk_cycle, assign_fw):
    c = mk_cycle(target_harvest_qty=100, target_revenue_amount=900000)
    assign_fw(c)
    fw = client.get(f"{API}/{c['crop_cycle_id']}", headers=world["h"]["FIELD_WORKER"]).json()
    fo = client.get(f"{API}/{c['crop_cycle_id']}", headers=world["h"]["FARM_OWNER"]).json()
    assert "target_revenue_amount" not in fw and float(fw["target_harvest_qty"]) == 100
    assert float(fo["target_revenue_amount"]) == 900000
    lst = client.get(API, params={"field_id": c["field_id"]}, headers=world["h"]["FIELD_WORKER"]).json()["items"]
    assert lst and all("target_revenue_amount" not in x for x in lst)
    for role in ("FARM_MANAGER", "ACCOUNT_MANAGER", "SALES_MANAGER", "CONSULTANT"):
        got = client.get(f"{API}/{c['crop_cycle_id']}", headers=world["h"][role]).json()
        assert float(got["target_revenue_amount"]) == 900000, role


# @trace FR-CYCLE-06
@tc("TC-FR-CYCLE-06-01-IT")
def test_detail_of_unknown_other_account_and_malformed_ids(tc, client, world, mk_cycle, new_field, new_variety, body):
    c = mk_cycle()
    h = world["h"]["FARM_OWNER"]
    assert client.get(f"{API}/{c['crop_cycle_id']}", headers=world["h_b"]).status_code == 403
    assert client.get(f"{API}/{c['crop_cycle_id']}", params={"farm_business_id": str(world["fid_b"])},
                      headers=h).status_code == 403
    assert client.get(f"{API}/{c['crop_cycle_id']}", params={"farm_business_id": "bad"}, headers=h).status_code == 400
    # same status for an id that does not exist (no existence hint), plain 404 for a key that cannot exist
    assert client.get(f"{API}/2027-QQQ-RICE-NONE-TRANSPLANT_GENERAL-0009", headers=h).status_code == 403
    assert client.get(f"{API}/garbage", headers=h).status_code == 404
    assert client.get(f"{API}/{c['crop_cycle_id']}", params={"farm_business_id": str(world["fid"])},
                      headers=h).status_code == 200


# @trace FR-CYCLE-01, FR-CYCLE-03, FR-CYCLE-06, FR-CYCLE-07
@tc("TC-FR-CYCLE-06-02-IT")
def test_permission_matrix_of_every_cycle_route(tc, client, world, mk_cycle, assign_fw, new_field):
    """The shape tests/qa/test_permission_matrix.py applies to every route (until WO-216 registers ``crop_cycle_id``
    there): allowed roles pass the permission layer, every other role gets 403 PERMISSION_DENIED, an outsider naming
    its own account or the cycle's account is refused, and ``?farm_business_id=`` is accepted."""
    f = new_field()
    c = mk_cycle(field=f)
    assign_fw(c)
    cid, fid = c["crop_cycle_id"], str(world["fid"])
    routes = [
        ("POST", API, {"farm_business_id": fid}, {}, {"FARM_OWNER", "FARM_MANAGER"}),
        ("GET", API, {"farm_business_id": fid}, None, set(VIEW_ROLES)),
        ("GET", f"{API}/{cid}", {"farm_business_id": fid}, None, set(VIEW_ROLES)),
        ("PATCH", f"{API}/{cid}", {"farm_business_id": fid}, {}, {"FARM_OWNER", "FARM_MANAGER"}),
        ("POST", f"{API}/{cid}/transitions", {"farm_business_id": fid}, {}, {"FARM_OWNER", "FARM_MANAGER"}),
        ("GET", f"{API}/{cid}/history", {"farm_business_id": fid}, None, set(VIEW_ROLES)),
    ]
    for method, url, params, js, allowed in routes:
        for role, h in world["h"].items():
            r = client.request(method, url, params=params, json=js, headers=h)
            if role in allowed:
                assert r.status_code not in (401, 403, 404, 500), (method, url, role, r.status_code, r.text[:200])
            else:
                assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (method, url, role)
        for farm in (fid, str(world["fid_b"])):
            r = client.request(method, url, params={"farm_business_id": farm}, json=js, headers=world["h_b"])
            # a collection route naming the outsider's OWN account is his business: GET answers 200 with his own
            # list, POST fails on the empty body (400) before the field is looked at. The real IDOR case (the body names
            # the other account's field) is test_create_permission_roles_and_other_accounts.
            own_collection = url == API and farm == str(world["fid_b"])
            assert r.status_code in ((403, 400, 200) if own_collection else (403,)), (method, url, farm, r.status_code)
            if own_collection and r.status_code == 200:
                assert all(x["farm_business_id"] == str(world["fid_b"]) for x in r.json()["items"])  # only his own
        assert client.request(method, url, params=params, json=js).status_code == 401, (method, url)
