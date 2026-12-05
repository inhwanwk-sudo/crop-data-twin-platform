"""POST /crop-cycles: id composition, numbering, validation, permissions (FR-CYCLE-01, 02, 04, 08; ADR-0006/0050/0159).

@trace FR-CYCLE-01, FR-CYCLE-02, FR-CYCLE-04, FR-CYCLE-08
"""
from __future__ import annotations

import threading
import uuid

import pytest
from cycle_tcmark import API, HAPPY_IDS, ID_RE, PERM_IDS, VALID_IDS, field_errors, tc


# @trace FR-CYCLE-01, FR-CYCLE-02, FR-CYCLE-04, FR-CYCLE-05, FR-CYCLE-07, FR-CYCLE-08
@tc(*HAPPY_IDS)
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER"])
def test_create_by_roles_with_the_permission(tc, role, new_field, new_variety, body, post_cycle):
    f, v = new_field(), new_variety()
    r = post_cycle(body(f, v), role=role)
    assert r.status_code == 201, r.text
    j = r.json()
    assert ID_RE.match(j["crop_cycle_id"]) and j["status"] == "PLANNED" and j["cycle_seq"] == 1
    assert j["crop_cycle_id"] == f"2027-{f['field_code']}-RICE-{v['variety_code']}-TRANSPLANT_GENERAL-0001"
    assert j["field_id"] == f["field_id"] and j["farm_business_id"] == str(f["farm_business_id"])
    assert j["target_harvest_qty"] is None and j["target_revenue_amount"] is None  # optional (FR-CYCLE-07)


# @trace FR-CYCLE-01, FR-CYCLE-02, FR-CYCLE-04, FR-CYCLE-05, FR-CYCLE-07, FR-CYCLE-08
@tc(*VALID_IDS)
def test_create_validation_is_400_and_changes_nothing(tc, new_field, new_variety, body, post_cycle, rows):
    f, v = new_field(), new_variety()
    before = rows("SELECT count(*) AS n FROM crop_cycle")[0]["n"]
    good = body(f, v)
    for key in ("field_id", "season_year", "crop_id", "variety_id", "cultivation_type"):
        b = {k: x for k, x in good.items() if k != key}
        r = post_cycle(b)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (key, r.text)
        assert key in field_errors(r), (key, r.text)
    for key, bad in [("field_id", "not-a-uuid"), ("season_year", ""), ("crop_id", "not-a-uuid"),
                     ("variety_id", "not-a-uuid"), ("season_year", "2027"), ("season_year", 1999),
                     ("season_year", 2101), ("cultivation_type", ""), ("variety_id", None), ("field_id", None),
                     ("cultivation_area_m2", 0), ("cultivation_area_m2", -5), ("target_harvest_qty", 0),
                     ("target_harvest_qty", -1), ("target_revenue_amount", -1)]:
        r = post_cycle({**good, key: bad})
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (key, bad, r.text)
        assert key in field_errors(r), (key, bad, r.text)
    assert rows("SELECT count(*) AS n FROM crop_cycle")[0]["n"] == before


# @trace FR-CYCLE-01, FR-CYCLE-08
@tc("TC-FR-CYCLE-08-02-IT")
def test_server_owned_and_unknown_body_fields_are_400(tc, new_field, new_variety, body, post_cycle):
    f, v = new_field(), new_variety()
    for extra in ({"crop_cycle_id": "2027-A01-RICE-X-TRANSPLANT_GENERAL-0001"}, {"cycle_seq": 5}, {"status": "HARVESTED"},
                  {"plot_code": "A"}, {"farm_business_id": str(uuid.uuid4())}, {"nonsense": 1}):
        r = post_cycle(body(f, v, **extra))
        assert r.status_code == 400, (extra, r.text)


# @trace FR-CYCLE-08
@tc("TC-FR-CYCLE-08-02-IT")
def test_hyphen_in_a_component_is_400_before_the_database(tc, new_field, new_variety, body, post_cycle, rows):
    f = new_field()
    v = new_variety()
    r = post_cycle(body(f, v, cultivation_type="DIRECT-WET"))
    assert r.status_code == 400 and "cultivation_type" in field_errors(r), r.text
    assert any(fe["code"] == "hyphen_not_allowed" for fe in r.json()["field_errors"])
    # codes that already live in the master data cannot carry a hyphen (DDL 20), so the application check is the only
    # guard for the cultivation type; the other components are proven through the pure function (unit test).
    assert rows("SELECT count(*) AS n FROM crop_cycle WHERE field_id = %s", (f["field_id"],))[0]["n"] == 0


# @trace FR-CYCLE-01
@tc("TC-FR-CYCLE-01-02-IT")
def test_references_must_exist_and_fit_together(tc, new_field, new_variety, crop, body, post_cycle, client, world, rows):
    f, v = new_field(), new_variety()
    r = post_cycle(body(f, v, crop_id=str(uuid.uuid4())))
    assert r.status_code == 400 and "crop_id" in field_errors(r), r.text
    r = post_cycle(body(f, v, variety_id=str(uuid.uuid4())))
    assert r.status_code == 400 and "variety_id" in field_errors(r), r.text
    other_crop_variety = new_variety("ONION")  # a variety of another crop
    r = post_cycle(body(f, other_crop_variety, crop_id=str(crop("RICE")["crop_id"])))
    assert r.status_code == 400 and "variety_id" in field_errors(r), r.text
    r = post_cycle(body(f, v, cultivation_type="NO_SUCH_TYPE"))
    assert r.status_code == 400 and "cultivation_type" in field_errors(r), r.text
    # a cancelled crop and a deprecated variety are not selectable
    dep = new_variety()
    rows("UPDATE crop_variety SET review_status = 'DEPRECATED' WHERE variety_id = %s", (dep["variety_id"],))
    r = post_cycle(body(f, dep))
    assert r.status_code == 400 and "variety_id" in field_errors(r), r.text
    # a field that does not exist is the same 403 as a field of another account (no existence hint)
    r = post_cycle(body(f, v, field_id=str(uuid.uuid4())))
    assert r.status_code == 403, r.text
    # a cancelled field cannot get new cycles
    cf = new_field()
    client.post(f"/api/v1/fields/{cf['field_id']}/cancel", json={"reason": "x"}, headers=world["h"]["FARM_OWNER"])
    r = post_cycle(body(cf, v))
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text


# @trace FR-CYCLE-01, FR-CYCLE-02, FR-CYCLE-04, FR-CYCLE-05, FR-CYCLE-08
@tc(*PERM_IDS)
def test_create_permission_roles_and_other_accounts(tc, new_field, new_variety, body, post_cycle, rows, client, world):
    f, v = new_field(), new_variety()
    before = rows("SELECT count(*) AS n FROM crop_cycle")[0]["n"]
    for role in ("FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"):
        r = post_cycle(body(f, v), role=role)
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, r.text)
    # another account's owner names farm A: no membership there; naming his own farm with farm A's field: IDOR
    r = client.post(API, params={"farm_business_id": str(world["fid"])}, json=body(f, v), headers=world["h_b"])
    assert r.status_code == 403, r.text
    r = client.post(API, params={"farm_business_id": str(world["fid_b"])}, json=body(f, v), headers=world["h_b"])
    assert r.status_code == 403, r.text
    r = client.post(API, params={"farm_business_id": str(world["fid"])}, json=body(f, v), headers=world["h_lonely"])
    assert r.status_code == 403, r.text
    r = client.post(API, params={"farm_business_id": str(world["fid"])}, json=body(f, v))
    assert r.status_code == 401, r.text
    assert rows("SELECT count(*) AS n FROM crop_cycle")[0]["n"] == before


# @trace FR-CYCLE-01
@tc("TC-FR-CYCLE-01-02-IT")
def test_create_needs_the_account_in_the_query(tc, new_field, new_variety, body, post_cycle):
    f, v = new_field(), new_variety()
    r = post_cycle(body(f, v), query=False)
    assert r.status_code == 400 and "farm_business_id" in field_errors(r), r.text


# @trace FR-CYCLE-01
@tc("TC-FR-CYCLE-01-06-IT")
def test_register_in_the_planning_stage_with_audit(tc, new_field, new_variety, body, post_cycle, rows, world):
    f, v = new_field(), new_variety()
    r = post_cycle(body(f, v, season_year=2027, planned_start_date="2027-05-01", end_date="2027-10-31",
                        cultivation_area_m2=5000, target_harvest_qty=3000, target_revenue_amount=9000000))
    assert r.status_code == 201, r.text
    j = r.json()
    assert j["status"] == "PLANNED" and j["crop_cycle_id"].startswith(f"2027-{f['field_code']}-RICE-")
    assert j["planned_start_date"] == "2027-05-01" and j["end_date"] == "2027-10-31"
    assert float(j["cultivation_area_m2"]) == 5000 and float(j["target_harvest_qty"]) == 3000
    assert j["created_by"] == str(world["users"]["FARM_OWNER"]["app_user_id"])
    # PD-15: the provisional master status is shown as it is
    assert j["cultivation_type_review_status"] == "DRAFT" and j["variety_review_status"] == "DRAFT"
    assert j["crop_code"] == "RICE" and j["variety_code"] == v["variety_code"]
    (a,) = rows("SELECT * FROM audit_log WHERE entity_type='crop_cycle' AND entity_ref=%s", (j["crop_cycle_id"],))
    assert a["action_type"] == "CREATE" and a["entity_id"] is None and a["actor_role"] == "FARM_OWNER"
    assert a["before_value"] is None and a["after_value"]["crop_cycle_id"] == j["crop_cycle_id"]
    # the history of a fresh cycle is empty (creation is audited, not a state transition)
    assert rows("SELECT count(*) AS n FROM crop_cycle_history WHERE crop_cycle_id=%s", (j["crop_cycle_id"],))[0]["n"] == 0


# @trace FR-CYCLE-02
@tc("TC-FR-CYCLE-02-06-IT")
def test_same_combination_is_numbered_0001_0002(tc, new_field, new_variety, body, post_cycle, client, world):
    f, v = new_field(), new_variety()
    a = post_cycle(body(f, v))
    b = post_cycle(body(f, v))
    assert a.status_code == b.status_code == 201
    assert a.json()["crop_cycle_id"].endswith("-0001") and b.json()["crop_cycle_id"].endswith("-0002")
    assert (a.json()["cycle_seq"], b.json()["cycle_seq"]) == (1, 2)
    # another cultivation type or year is another combination and starts again at 0001
    c = post_cycle(body(f, v, cultivation_type="DIRECT_WET"))
    d = post_cycle(body(f, v, season_year=2028))
    assert c.json()["crop_cycle_id"].endswith("-0001") and d.json()["crop_cycle_id"].endswith("-0001")


# @trace FR-CYCLE-02
@tc("TC-FR-CYCLE-02-07-UT")
def test_a_cancelled_cycle_keeps_its_number(tc, new_field, new_variety, body, post_cycle, client, world):
    f, v = new_field(), new_variety()
    a = post_cycle(body(f, v)).json()
    r = client.post(f"{API}/{a['crop_cycle_id']}/transitions", json={"new_status": "CANCELLED", "reason": "계획 취소"},
                    headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 200, r.text
    b = post_cycle(body(f, v)).json()
    assert a["crop_cycle_id"].endswith("-0001") and b["crop_cycle_id"].endswith("-0002")


# @trace FR-CYCLE-02
@tc("TC-FR-CYCLE-02-06-IT")
def test_concurrent_requests_never_share_a_number(tc, new_field, new_variety, body, post_cycle, rows):
    """Advisory lock on the combination key (+ the DB unique constraints as the second line): 12 parallel POSTs of
    one combination all succeed with the distinct numbers 0001..0012."""
    f, v = new_field(), new_variety()
    out: list[tuple[int, str]] = []

    def go():
        r = post_cycle(body(f, v))
        out.append((r.status_code, r.json().get("crop_cycle_id", r.text)))

    ts = [threading.Thread(target=go) for _ in range(12)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert sorted(s for s, _ in out) == [201] * 12, out
    ids = [i for _, i in out]
    assert len(set(ids)) == 12 and all(ID_RE.match(i) for i in ids)
    assert sorted(int(i[-4:]) for i in ids) == list(range(1, 13))
    n = rows("SELECT count(DISTINCT cycle_seq) AS n FROM crop_cycle WHERE field_id=%s", (f["field_id"],))[0]["n"]
    assert n == 12


# @trace FR-CYCLE-02, FR-CYCLE-08
@tc("TC-FR-CYCLE-02-06-IT")
def test_two_accounts_with_the_same_field_code_do_not_collide(tc, rf, world, new_variety, body, post_cycle):
    """Field codes are unique per account only (every account starts at A01), the crop_cycle_id is a global primary
    key: the sequence is taken over the whole id prefix, so the second account gets 0002 instead of a primary key
    violation (design gap, RESULT-WO-201 section 5)."""
    fa = rf.insert("field", farm_business_id=world["fid"], field_code="QX1", area_m2=10000)
    fb = rf.insert("field", farm_business_id=world["fid_b"], field_code="QX1", area_m2=10000)
    v = new_variety()
    ra = post_cycle(body(fa, v), farm="A")
    rb = post_cycle(body(fb, v), farm="B")
    assert ra.status_code == 201 and rb.status_code == 201, (ra.text, rb.text)
    ids = {ra.json()["crop_cycle_id"], rb.json()["crop_cycle_id"]}
    assert len(ids) == 2 and all(i.startswith(f"2027-QX1-RICE-{v['variety_code']}-TRANSPLANT_GENERAL-") for i in ids)
    assert {ra.json()["cycle_seq"], rb.json()["cycle_seq"]} == {1, 2}


# @trace FR-CYCLE-02
@tc("TC-FR-CYCLE-02-06-IT")
def test_concurrent_requests_of_two_accounts_on_one_prefix_never_share_a_number(tc, rf, world, new_variety, body,
                                                                                 post_cycle):
    """The field row lock cannot serialise two accounts; the advisory lock on the id prefix does."""
    fa = rf.insert("field", farm_business_id=world["fid"], field_code="QX3", area_m2=10000)
    fb = rf.insert("field", farm_business_id=world["fid_b"], field_code="QX3", area_m2=10000)
    v = new_variety()
    out: list[tuple[int, str]] = []

    def go(field, farm):
        r = post_cycle(body(field, v), farm=farm)
        out.append((r.status_code, r.json().get("crop_cycle_id", r.text)))

    ts = [threading.Thread(target=go, args=(fa, "A")) for _ in range(5)]
    ts += [threading.Thread(target=go, args=(fb, "B")) for _ in range(5)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert sorted(s for s, _ in out) == [201] * 10, out
    assert sorted(int(i[-4:]) for _, i in out) == list(range(1, 11))


# @trace FR-CYCLE-04
@tc("TC-FR-CYCLE-04-06-IT")
def test_several_cycles_on_one_field_and_plot(tc, new_field, new_variety, body, post_cycle, client, world, rows):
    f = new_field(20000)
    h = world["h"]["FARM_OWNER"]
    pr = client.post(f"/api/v1/fields/{f['field_id']}/plots", json={"plot_code": "P1", "area_m2": 8000}, headers=h)
    assert pr.status_code == 201, pr.text
    plot = pr.json()
    rice, onion = new_variety("RICE"), new_variety("ONION")
    a = post_cycle(body(f, rice, field_plot_id=plot["plot_id"], planned_start_date="2027-04-01",
                        end_date="2027-09-30", cultivation_area_m2=4000))
    b = post_cycle(body(f, onion, field_plot_id=plot["plot_id"], planned_start_date="2027-10-01",
                        end_date="2028-05-31", cultivation_area_m2=4000))
    assert a.status_code == 201 and b.status_code == 201, (a.text, b.text)
    assert a.json()["plot_code"] == "P1" and b.json()["field_plot_id"] == plot["plot_id"]
    lst = client.get(API, params={"field_id": f["field_id"]}, headers=h).json()["items"]
    assert {x["crop_cycle_id"] for x in lst} == {a.json()["crop_cycle_id"], b.json()["crop_cycle_id"]}
    assert all(x["plot_code"] == "P1" for x in lst)
    # a plot of another field is refused
    other = new_field()
    op = client.post(f"/api/v1/fields/{other['field_id']}/plots", json={"plot_code": "Q", "area_m2": 100}, headers=h).json()
    r = post_cycle(body(f, rice, field_plot_id=op["plot_id"]))
    assert r.status_code == 422 and "field_plot_id" in field_errors(r), r.text
    # a cancelled plot is refused
    p2 = client.post(f"/api/v1/fields/{f['field_id']}/plots", json={"plot_code": "P2", "area_m2": 100}, headers=h).json()
    assert client.post(f"/api/v1/plots/{p2['plot_id']}/cancel", json={"reason": "x"}, headers=h).status_code == 200
    r = post_cycle(body(f, rice, field_plot_id=p2["plot_id"]))
    assert r.status_code == 409, r.text
    assert rows("SELECT plot_code FROM crop_cycle WHERE crop_cycle_id=%s", (a.json()["crop_cycle_id"],))[0] == {
        "plot_code": "P1"}


# @trace FR-CYCLE-04
@tc("TC-FR-CYCLE-04-06-IT")
def test_plot_code_stays_empty_without_a_plot(tc, new_field, new_variety, body, post_cycle):
    f, v = new_field(), new_variety()
    j = post_cycle(body(f, v)).json()
    assert j["field_plot_id"] is None and j["plot_code"] is None
