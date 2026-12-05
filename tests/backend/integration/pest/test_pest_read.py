"""Reading pest logs: list filters, detail, access rules (FR-PEST-01; API spec Extended v1.10 section 2).

@trace FR-PEST-01
"""
from __future__ import annotations

import pytest
from pest_tcmark import DENIED_VIEW, NOBODY, VIEW_ROLES, field_errors


@pytest.mark.parametrize("role", VIEW_ROLES)
def test_view_roles_read_list_and_detail(role, scene, mk_log, get_p):
    cycle = scene()
    log = mk_log(cycle)
    lst = get_p("", {"crop_cycle_id": cycle["crop_cycle_id"]}, role=role)
    assert lst.status_code == 200, lst.text
    assert [i["pest_log_id"] for i in lst.json()["items"]] == [log["pest_log_id"]]
    assert lst.json()["total"] == 1 and lst.json()["limit"] == 100 and lst.json()["offset"] == 0
    d = get_p(f"/{log['pest_log_id']}", role=role)
    assert d.status_code == 200 and d.json()["pest_log_id"] == log["pest_log_id"]
    assert d.json()["ai_advice"] is None and d.json()["photos"] == []


@pytest.mark.parametrize("role", DENIED_VIEW)
def test_roles_without_view_permission_are_403(role, scene, mk_log, get_p):
    cycle = scene()
    log = mk_log(cycle)
    assert get_p("", {"crop_cycle_id": cycle["crop_cycle_id"]}, role=role).status_code == 403
    assert get_p(f"/{log['pest_log_id']}", role=role).status_code == 403


def test_detail_and_list_scope(scene, mk_log, get_p, world):
    cycle = scene()
    log = mk_log(cycle)
    pid = log["pest_log_id"]
    for h in (world["h_b"], world["h_lonely"], world["h_fw_b"], world["h_fw2"]):
        assert get_p(f"/{pid}", headers=h).status_code == 403
        assert get_p("", {"crop_cycle_id": cycle["crop_cycle_id"]}, headers=h).status_code == 403
    assert get_p(f"/{pid}", params={"farm_business_id": str(world["fid_b"])}).status_code == 403
    assert get_p("/not-a-uuid").status_code == 404
    assert get_p(f"/{NOBODY}").status_code == 403  # an unknown id looks like another account's id


def test_list_needs_a_farm_or_a_cycle(get_p):
    r = get_p("")
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"
    assert "farm_business_id" in field_errors(r)


def test_list_by_farm_filters_by_cycle_and_pest_code(scene, mk_log, get_p, world, code):
    a, b = scene(), scene()
    la = mk_log(a, pest_detail_id=code("BLAST"))
    lb = mk_log(b, pest_detail_id=code("PLANTHOPPER"))
    lb2 = mk_log(b, pest_detail_id=code("BLAST"), occurred_date="2027-05-20")
    farm = {"farm_business_id": str(world["fid"])}
    allr = {i["pest_log_id"] for i in get_p("", farm).json()["items"]}
    assert {la["pest_log_id"], lb["pest_log_id"], lb2["pest_log_id"]} <= allr
    by_cycle = get_p("", {"crop_cycle_id": b["crop_cycle_id"]}).json()
    assert {i["pest_log_id"] for i in by_cycle["items"]} == {lb["pest_log_id"], lb2["pest_log_id"]}
    assert [i["pest_log_id"] for i in by_cycle["items"]] == [lb2["pest_log_id"], lb["pest_log_id"]]  # newest first
    by_code = get_p("", {"crop_cycle_id": b["crop_cycle_id"], "pest_detail_id": code("PLANTHOPPER")}).json()
    assert [i["pest_log_id"] for i in by_code["items"]] == [lb["pest_log_id"]]
    # the farm of another account is never listed
    assert get_p("", {"farm_business_id": str(world["fid_b"])}).status_code == 403


@pytest.mark.parametrize("params", [{"crop_cycle_id": "nope"}, {"pest_detail_id": "nope"}, {"limit": 0}, {"limit": 501},
                                    {"offset": -1}, {"include_cancelled": "maybe"}])
def test_list_query_errors_are_400(params, scene, get_p, world):
    r = get_p("", {"farm_business_id": str(world["fid"]), **params})
    assert r.status_code == 400, r.text


def test_list_pagination_total_limit_offset(scene, mk_log, get_p):
    cycle = scene()
    ids = [mk_log(cycle, occurred_date=f"2027-05-{d:02d}")["pest_log_id"] for d in (1, 2, 3)]
    p1 = get_p("", {"crop_cycle_id": cycle["crop_cycle_id"], "limit": 2, "offset": 0}).json()
    p2 = get_p("", {"crop_cycle_id": cycle["crop_cycle_id"], "limit": 2, "offset": 2}).json()
    assert p1["total"] == 3 and len(p1["items"]) == 2 and len(p2["items"]) == 1
    assert [i["pest_log_id"] for i in p1["items"] + p2["items"]] == ids[::-1]


def test_a_field_worker_lists_only_cycles_they_are_assigned_to(scene, mk_cycle, mk_log, get_p, world):
    mine, not_mine = scene(), mk_cycle()
    own = mk_log(mine)
    other = mk_log(not_mine)
    farm = {"farm_business_id": str(world["fid"])}
    got = {i["pest_log_id"] for i in get_p("", farm, role="FIELD_WORKER").json()["items"]}
    assert own["pest_log_id"] in got and other["pest_log_id"] not in got
    assert get_p("", {"crop_cycle_id": not_mine["crop_cycle_id"]}, role="FIELD_WORKER").status_code == 403
    assert get_p(f"/{other['pest_log_id']}", role="FIELD_WORKER").status_code == 403
    assert get_p(f"/{own['pest_log_id']}", role="FIELD_WORKER").status_code == 200


def test_response_has_no_money_key_and_no_storage_key(scene, mk_log):
    log = mk_log(scene())
    blob = str(sorted(log))
    assert "amount" not in blob and "file_url" not in blob
