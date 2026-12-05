"""PATCH /crop-cycles/{id}: targets only, until the plan is confirmed; identity attributes are immutable
(FR-CYCLE-07, FR-CYCLE-08; ADR-0006, ADR-0042, ADR-0050, ADR-0159).

@trace FR-CYCLE-07, FR-CYCLE-08
"""
from __future__ import annotations

import pytest
from cycle_tcmark import API, field_errors, tc


def _patch(client, world, cid, body, role="FARM_OWNER"):
    # ADR-0182 decision 1: a correction carries its reason (a body that names its own ``reason`` keeps it)
    return client.patch(f"{API}/{cid}", json={"reason": "정정 사유", **body}, headers=world["h"][role])


# @trace FR-CYCLE-07
@tc("TC-FR-CYCLE-07-01-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER"])
def test_patch_targets_by_roles_with_the_permission(tc, role, client, world, mk_cycle, rows):
    c = mk_cycle()
    r = _patch(client, world, c["crop_cycle_id"], {"target_harvest_qty": 100.0, "target_revenue_amount": 100000}, role)
    assert r.status_code == 200, r.text
    j = r.json()
    assert float(j["target_harvest_qty"]) == 100 and float(j["target_revenue_amount"]) == 100000
    assert j["crop_cycle_id"] == c["crop_cycle_id"] and j["updated_by"] == str(world["users"][role]["app_user_id"])
    (a,) = rows("SELECT * FROM audit_log WHERE entity_type='crop_cycle' AND entity_ref=%s AND action_type='UPDATE'",
                (c["crop_cycle_id"],))
    assert a["before_value"]["target_harvest_qty"] is None and a["after_value"]["target_harvest_qty"] == 100
    assert a["actor_role"] == role


# @trace FR-CYCLE-07
@tc("TC-FR-CYCLE-07-02-IT")
def test_patch_validation_is_400(tc, client, world, mk_cycle, rows):
    c = mk_cycle(target_harvest_qty=50, target_revenue_amount=1000)
    cid = c["crop_cycle_id"]
    for bad in ({"target_harvest_qty": -1}, {"target_harvest_qty": 0}, {"target_revenue_amount": -1},
                {"target_harvest_qty": "abc"}, {"target_revenue_amount": "1,000"}, {"target_harvest_qty": True},
                {"target_harvest_qty": 1e30}, {"unknown_field": 1}, {"reason": 5}):
        r = _patch(client, world, cid, bad)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (bad, r.text)
        assert field_errors(r) & set(bad), (bad, r.text)
    r = client.patch(f"{API}/{cid}", content="[1]", headers={**world["h"]["FARM_OWNER"], "Content-Type": "application/json"})
    assert r.status_code == 400, r.text
    row = rows("SELECT target_harvest_qty, target_revenue_amount FROM crop_cycle WHERE crop_cycle_id=%s", (cid,))[0]
    assert float(row["target_harvest_qty"]) == 50 and float(row["target_revenue_amount"]) == 1000


# @trace FR-CYCLE-07
@tc("TC-FR-CYCLE-07-02-IT")
def test_patch_is_partial_omitted_is_unchanged_and_null_clears_a_target(tc, client, world, mk_cycle, rows):
    """CONFLICT with the case wording 'remove each field -> 400': PATCH is a partial update (ADR-0166 precedent,
    RESULT-WO-201 section 5). Out-of-range values and unknown fields are the 400s."""
    c = mk_cycle(target_harvest_qty=50, target_revenue_amount=1000)
    cid = c["crop_cycle_id"]
    r = _patch(client, world, cid, {"target_harvest_qty": 70})
    assert r.status_code == 200 and float(r.json()["target_harvest_qty"]) == 70
    assert float(r.json()["target_revenue_amount"]) == 1000  # omitted -> unchanged
    r = _patch(client, world, cid, {})
    assert r.status_code == 200 and float(r.json()["target_harvest_qty"]) == 70
    n = rows("SELECT count(*) AS n FROM audit_log WHERE entity_ref=%s AND action_type='UPDATE'", (cid,))[0]["n"]
    assert n == 1  # the no-op wrote nothing
    r = _patch(client, world, cid, {"target_harvest_qty": 70})  # same value: no change, no audit
    assert r.status_code == 200
    assert rows("SELECT count(*) AS n FROM audit_log WHERE entity_ref=%s AND action_type='UPDATE'", (cid,))[0]["n"] == 1
    r = _patch(client, world, cid, {"target_revenue_amount": None})  # null = "목표 미설정"
    assert r.status_code == 200 and r.json()["target_revenue_amount"] is None
    assert float(r.json()["target_harvest_qty"]) == 70


# @trace FR-CYCLE-07
@tc("TC-FR-CYCLE-07-05-IT")
def test_patch_permission(tc, client, world, mk_cycle, assign_fw, rows):
    c = mk_cycle()
    assign_fw(c)
    for role in ("FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"):
        r = _patch(client, world, c["crop_cycle_id"], {"target_harvest_qty": 1}, role)
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, r.text)
    for h in (world["h_b"], world["h_lonely"]):
        r = client.patch(f"{API}/{c['crop_cycle_id']}", json={"target_harvest_qty": 1}, headers=h)
        assert r.status_code == 403, r.text
    r = client.patch(f"{API}/{c['crop_cycle_id']}", params={"farm_business_id": str(world["fid_b"])},
                     json={"target_harvest_qty": 1}, headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 403, r.text
    assert client.patch(f"{API}/{c['crop_cycle_id']}", json={"target_harvest_qty": 1}).status_code == 401
    assert rows("SELECT target_harvest_qty FROM crop_cycle WHERE crop_cycle_id=%s",
                (c["crop_cycle_id"],))[0]["target_harvest_qty"] is None


# @trace FR-CYCLE-07
@tc("TC-FR-CYCLE-07-08-IT")
def test_targets_optional_and_editable_only_until_the_plan_is_confirmed(tc, client, world, mk_cycle):
    c = mk_cycle()  # created without targets
    cid = c["crop_cycle_id"]
    assert c["target_harvest_qty"] is None and c["target_revenue_amount"] is None
    r = _patch(client, world, cid, {"target_harvest_qty": 3000, "target_revenue_amount": 9000000})
    assert r.status_code == 200, r.text
    r = _patch(client, world, cid, {"target_harvest_qty": 3500})
    assert r.status_code == 200 and float(r.json()["target_harvest_qty"]) == 3500
    assert client.post(f"{API}/{cid}/transitions", json={"new_status": "IN_PROGRESS", "reason": "착수"},
                       headers=world["h"]["FARM_OWNER"]).status_code == 200
    r = _patch(client, world, cid, {"target_harvest_qty": 4000})
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    again = client.get(f"{API}/{cid}", headers=world["h"]["FARM_OWNER"]).json()
    assert float(again["target_harvest_qty"]) == 3500
    # even a no-op PATCH of a confirmed plan is refused (nothing to edit any more)
    assert _patch(client, world, cid, {}).status_code == 409


# @trace FR-CYCLE-07
@tc("TC-FR-CYCLE-07-09-IT")
def test_cycle_without_targets_keeps_them_null_so_deviation_reads_unset(tc, client, world, mk_cycle):
    """PARTIAL (RESULT-WO-201 section 6): the profit-summary endpoint that prints '목표 미설정' is FR-PROFIT-08 in W3.
    What W2 owns and proves here: no target is ever invented (NULL), a cleared target is NULL again and the cycle
    detail tells the consumer so, so the W3 deviation can be NULL-safe (ADR-0042)."""
    c = mk_cycle()
    one = client.get(f"{API}/{c['crop_cycle_id']}", headers=world["h"]["FARM_OWNER"]).json()
    assert one["target_harvest_qty"] is None and one["target_revenue_amount"] is None
    _patch(client, world, c["crop_cycle_id"], {"target_harvest_qty": 10, "target_revenue_amount": 10})
    r = _patch(client, world, c["crop_cycle_id"], {"target_harvest_qty": None, "target_revenue_amount": None})
    assert r.status_code == 200 and r.json()["target_harvest_qty"] is None and r.json()["target_revenue_amount"] is None


# @trace FR-CYCLE-08
@tc("TC-FR-CYCLE-08-08-IT")
@pytest.mark.parametrize("key", ["crop_cycle_id", "field_id", "season_year", "crop_id", "variety_id", "cultivation_type",
                                 "cycle_seq", "field_plot_id", "plot_code", "farm_business_id", "status"])
def test_identity_attributes_cannot_be_patched(tc, key, client, world, mk_cycle, new_variety, rows, new_field):
    c = mk_cycle()
    other = {"crop_cycle_id": "2028-A01-RICE-X-TRANSPLANT_GENERAL-0001", "field_id": new_field()["field_id"],
             "season_year": 2028, "crop_id": new_variety("ONION")["crop_id"], "variety_id": new_variety()["variety_id"],
             "cultivation_type": "DIRECT_WET", "cycle_seq": 9, "field_plot_id": None, "plot_code": "Z",
             "farm_business_id": str(world["fid_b"]), "status": "HARVESTED"}[key]
    before = rows("SELECT * FROM crop_cycle WHERE crop_cycle_id=%s", (c["crop_cycle_id"],))[0]
    r = _patch(client, world, c["crop_cycle_id"], {key: other})
    assert r.status_code == 400 and key in field_errors(r), r.text
    after = rows("SELECT * FROM crop_cycle WHERE crop_cycle_id=%s", (c["crop_cycle_id"],))
    assert after == [before]


# @trace FR-CYCLE-08
@tc("TC-FR-CYCLE-08-08-IT")
def test_change_of_field_crop_variety_means_a_new_registration_and_a_new_id(tc, client, world, mk_cycle, new_field,
                                                                           new_variety, body, post_cycle, admin):
    f, v = new_field(), new_variety()
    old = post_cycle(body(f, v)).json()
    f2, v2 = new_field(), new_variety("ONION")
    new = post_cycle(body(f2, v2)).json()  # the only way: register again
    assert new["crop_cycle_id"] != old["crop_cycle_id"]
    still = client.get(f"{API}/{old['crop_cycle_id']}", headers=world["h"]["FARM_OWNER"]).json()
    assert still["crop_cycle_id"] == old["crop_cycle_id"] and still["field_id"] == f["field_id"]
    # the database trigger (DDL 20) agrees: a direct UPDATE of an identity column is refused, status is not
    import psycopg2

    cur = admin.cursor()
    for col, val in (("season_year", "2030"), ("cultivation_type", "'DIRECT_WET'"), ("cycle_seq", "7")):
        with pytest.raises(psycopg2.Error):
            cur.execute(f"UPDATE crop_cycle SET {col} = {val} WHERE crop_cycle_id = %s", (old["crop_cycle_id"],))
    cur.execute("UPDATE crop_cycle SET status = 'PLANNED' WHERE crop_cycle_id = %s", (old["crop_cycle_id"],))
    cur.close()


# @trace FR-CYCLE-08
@tc("TC-FR-CYCLE-08-07-IT")
def test_one_string_id_links_every_area(tc, client, world, mk_cycle, assign_fw, rf, rows):
    """PARTIAL (RESULT-WO-201 section 6): work log / cost / sales / profit APIs arrive in later WOs. Proven here: the id
    is the only key in the cycle's own APIs (detail, list, history, transition, assignment) and the foreign keys of
    the dependent tables accept exactly this string."""
    c = mk_cycle()
    cid = c["crop_cycle_id"]
    assert "cycle_uuid" not in c and "crop_cycle_no" not in c
    assert client.get(f"{API}/{cid}", headers=world["h"]["FARM_OWNER"]).json()["crop_cycle_id"] == cid
    lst = client.get(API, params={"field_id": c["field_id"]}, headers=world["h"]["FARM_OWNER"]).json()["items"]
    assert [x["crop_cycle_id"] for x in lst] == [cid]
    asg = assign_fw(c)
    assert asg["crop_cycle_id"] == cid
    for table in ("work_plan", "work_log", "cost_log", "harvest_log", "sales_log", "profit_summary"):
        row = rf.insert(table, crop_cycle_id=cid)
        assert row["crop_cycle_id"] == cid, table
    (a,) = rows("SELECT count(*) AS n FROM audit_log WHERE entity_type='crop_cycle' AND entity_ref=%s", (cid,))
    assert a["n"] == 1
