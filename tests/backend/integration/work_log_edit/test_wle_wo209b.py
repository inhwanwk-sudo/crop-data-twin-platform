"""WO-209b: ADR-0176 sections 2, 3 and 5 (QA-D-041, QA-D-047, QA-D-050).

* FIELD_WORKER may not send money (unit price, daily rate, amounts): 403 ``PERMISSION_DENIED`` naming the field; the
  worker of a labor line is the caller (or nobody); a plan assigned to somebody else can not be linked.
* ``sync_conflict_data`` shown to a FIELD_WORKER carries no money key.
* Cancelling a work log cancels its photos (``cancelled_at``, the log's reason, audit); ``GET /files/{id}`` is 404 then.
"""
from __future__ import annotations

import json

import pytest
from wle_tcmark import LOGS, field_errors

API = "/api/v1"
FW = "FIELD_WORKER"
MAT = {"material_type": "FERTILIZER", "material_name": "요소비료", "quantity": 5, "unit": "kg",
       "unit_price_type": "ACTUAL"}
LAB = {"labor_type": "HIRED", "paid_yn": True, "work_days": 1, "pay_basis": "DAY"}


def _eq(eq_ids, **over):
    return {"equipment_code_id": eq_ids["TRACTOR"], "ownership_type": "RENTED", "usage_hours": 2, **over}


def _costs(rows, cycle):
    return rows("SELECT count(*) AS n FROM cost_log WHERE crop_cycle_id=%s", (cycle["crop_cycle_id"],))[0]["n"]


# ---- section 2: FIELD_WORKER money input ------------------------------------------------------------------------------

# @trace FR-AUTH-04, FR-MATERIAL-01, FR-LABOR-01, FR-EQUIP-01
@pytest.mark.trace("FR-AUTH-04", "FR-MATERIAL-01", "FR-LABOR-01", "FR-EQUIP-01")
@pytest.mark.parametrize("kind,field,value", [
    ("materials", "unit_price_amount", 999999), ("materials", "unit_price_amount", 0), ("materials", "unit_price_amount", None),
    ("labor", "unit_rate_amount", 5000000), ("labor", "unit_rate_amount", None),
    ("equipment", "unit_rate_amount", 30000),
])
def test_a_field_worker_sending_a_price_or_rate_is_403_and_nothing_is_written(kind, field, value, api, scene, eq_ids,
                                                                              rows):
    c, log = scene(author=FW)
    body = {"materials": MAT, "labor": LAB, "equipment": _eq(eq_ids)}[kind] | {field: value}
    r = api("POST", f"{LOGS}/{log['work_log_id']}/{kind}", body, role=FW)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    assert field in field_errors(r)
    assert _costs(rows, c) == 0
    ok = api("POST", f"{LOGS}/{log['work_log_id']}/{kind}", {k: v for k, v in body.items() if k != field}, role=FW)
    assert ok.status_code == 201, ok.text  # the same line without the money field is accepted (server prices it)


# @trace FR-AUTH-04
@pytest.mark.trace("FR-AUTH-04")
def test_managers_and_owners_may_still_enter_money(api, scene, eq_ids):
    _c, log = scene(author="FARM_OWNER")
    for role in ("FARM_OWNER", "FARM_MANAGER"):
        assert api("POST", f"{LOGS}/{log['work_log_id']}/materials", MAT | {"unit_price_amount": 100}, role=role
                   ).status_code == 201
        assert api("POST", f"{LOGS}/{log['work_log_id']}/labor", LAB | {"unit_rate_amount": 100}, role=role
                   ).status_code == 201
        assert api("POST", f"{LOGS}/{log['work_log_id']}/equipment",
                   _eq(eq_ids, rate_basis="HOUR", unit_rate_amount=100), role=role).status_code == 201


# @trace FR-AUTH-04, FR-MATERIAL-07, FR-LABOR-05, FR-EQUIP-05
@pytest.mark.trace("FR-AUTH-04", "FR-MATERIAL-07", "FR-LABOR-05", "FR-EQUIP-05")
def test_a_field_worker_correcting_a_price_or_rate_is_403_but_a_quantity_correction_is_fine(api, scene, eq_ids, rows):
    c, log = scene(author="FARM_OWNER")
    base = f"{LOGS}/{log['work_log_id']}"
    # the owner registered the usage with money; the worker (assigned, author of the log) corrects other fields only
    _c2, mine = scene(author=FW)
    mbase = f"{LOGS}/{mine['work_log_id']}"
    m = api("POST", f"{mbase}/materials", MAT, role=FW).json()
    lab = api("POST", f"{mbase}/labor", LAB, role=FW).json()
    eq = api("POST", f"{mbase}/equipment", _eq(eq_ids), role=FW).json()
    for url, key in ((f"{API}/material-usages/{m['input_usage_id']}", "unit_price_amount"),
                     (f"{API}/labor-usages/{lab['labor_usage_id']}", "unit_rate_amount"),
                     (f"{API}/equipment-usages/{eq['equipment_usage_id']}", "unit_rate_amount")):
        r = api("PATCH", url, {key: 7, "reason": "단가 정정"}, role=FW)
        assert r.status_code == 403 and key in field_errors(r), (url, r.text)
    assert api("PATCH", f"{API}/material-usages/{m['input_usage_id']}", {"quantity": 6, "reason": "수량"},
               role=FW).status_code == 200
    assert api("PATCH", f"{API}/labor-usages/{lab['labor_usage_id']}", {"work_days": 2, "reason": "일수"},
               role=FW).status_code == 200
    assert api("PATCH", f"{API}/equipment-usages/{eq['equipment_usage_id']}", {"usage_hours": 3, "reason": "시간"},
               role=FW).status_code == 200
    assert base and c  # the owner's log is only the second scene of the helper


# @trace FR-AUTH-04, FR-LABOR-01
@pytest.mark.trace("FR-AUTH-04", "FR-LABOR-01")
def test_a_field_worker_may_name_only_himself_as_the_worker_of_a_labor_line(api, world, scene, rows):
    c, log = scene(author=FW)
    url = f"{LOGS}/{log['work_log_id']}/labor"
    other = world["users"]["FARM_MANAGER"]
    r = api("POST", url, LAB | {"worker_id": str(other["app_user_id"])}, role=FW)
    assert r.status_code == 403 and "worker_id" in field_errors(r), r.text
    mine = str(world["users"][FW]["app_user_id"])
    assert api("POST", url, LAB | {"worker_id": mine}, role=FW).status_code == 201
    assert api("POST", url, LAB, role=FW).status_code == 201  # nobody named
    # a manager may register the line of a colleague
    assert api("POST", url, LAB | {"worker_id": str(other["app_user_id"])}, role="FARM_MANAGER").status_code == 201
    assert _costs(rows, c) == 3


# @trace FR-AUTH-04, FR-WORK-01
@pytest.mark.trace("FR-AUTH-04", "FR-WORK-01")
def test_a_field_worker_can_not_link_a_plan_assigned_to_somebody_else(api, world, scene, mk_plan, mk_code, rows):
    c, _seed = scene()
    fm, fw = world["users"]["FARM_MANAGER"], world["users"][FW]
    theirs, mine, nobody = mk_plan(c, assignee=fm), mk_plan(c, assignee=fw), mk_plan(c, assignee=None)
    body = {"crop_cycle_id": c["crop_cycle_id"], "work_code_id": str(mk_code()["work_code_id"]),
            "log_date": "2027-05-10", "complete_plan": True}
    r = api("POST", LOGS, body | {"work_plan_id": str(theirs["work_plan_id"])}, role=FW)
    assert r.status_code == 403 and "work_plan_id" in field_errors(r), r.text
    assert rows("SELECT status FROM work_plan WHERE work_plan_id=%s", (theirs["work_plan_id"],))[0]["status"] == "PLANNED"
    assert rows("SELECT count(*) AS n FROM work_log WHERE work_plan_id=%s", (theirs["work_plan_id"],))[0]["n"] == 0
    assert api("POST", LOGS, body | {"work_plan_id": str(mine["work_plan_id"])}, role=FW).status_code == 201
    assert api("POST", LOGS, body | {"work_plan_id": str(nobody["work_plan_id"])}, role=FW).status_code == 201
    # the manager side is not restricted
    again = mk_plan(c, assignee=fw)
    assert api("POST", LOGS, body | {"work_plan_id": str(again["work_plan_id"])}, role="FARM_OWNER").status_code == 201


# @trace FR-AUTH-04, FR-WORK-03
@pytest.mark.trace("FR-AUTH-04", "FR-WORK-03")
def test_sync_items_of_a_field_worker_follow_the_same_money_and_plan_rules(api, world, scene, mk_plan, mk_code, rows):
    c, _seed = scene()
    theirs = mk_plan(c, assignee=world["users"]["FARM_MANAGER"])
    code = str(mk_code()["work_code_id"])

    def item(tag, **over):
        return {"client_temp_id": f"it-{tag}", "crop_cycle_id": c["crop_cycle_id"], "work_code_id": code,
                "log_date": "2027-05-12", **over}

    items = [
        item("money", materials=[{"client_temp_id": "m-1"} | MAT | {"unit_price_amount": 1}]),
        item("plan", work_plan_id=str(theirs["work_plan_id"])),
        item("clean", materials=[{"client_temp_id": "m-2"} | MAT]),
    ]
    r = api("POST", f"{LOGS}/sync", {"items": items}, role=FW)
    assert r.status_code == 200, r.text
    res = r.json()["results"]
    assert [x["status"] for x in res] == ["ERROR", "ERROR", "SYNCED"], res
    assert res[0]["error"]["status_code"] == 403 and "unit_price_amount" in {
        f["field"] for f in res[0]["error"]["field_errors"]}
    assert res[1]["error"]["status_code"] == 403 and "work_plan_id" in {
        f["field"] for f in res[1]["error"]["field_errors"]}
    assert rows("SELECT count(*) AS n FROM work_log WHERE client_temp_id IN ('it-money','it-plan')")[0]["n"] == 0


# ---- section 3: sync_conflict_data without money for a FIELD_WORKER --------------------------------------------------

CONFLICT = {
    "details": {"local": "로컬", "server": "서버"},
    "materials[m-1].unit_price_amount": {"local": 1, "server": 98765},
    "materials[m-1].quantity": {"local": 4, "server": 5},
    "labor[l-1].unit_rate_amount": {"local": 1, "server": 120000},
    "labor[l-1].pay_basis": {"local": "JOB", "server": "DAY"},
    "labor[l-1].management_cost_amount": {"local": 0, "server": 1},
    "equipment[e-1].unit_rate_amount": {"local": 2, "server": 3},
    "equipment[e-1].total_cost_amount": {"local": 2, "server": 3},
}
MONEY_KEYS = {k for k in CONFLICT if k.endswith(("_amount",))}


def _conflicted(scene, rows):
    c, log = scene(author=FW, details="서버")
    rows("UPDATE work_log SET sync_status='SYNC_FAILED', sync_conflict_data=%s::jsonb WHERE work_log_id=%s",
         (json.dumps(CONFLICT, ensure_ascii=False), log["work_log_id"]))
    return c, log


# @trace FR-AUTH-04, FR-WORK-04
@pytest.mark.trace("FR-AUTH-04", "FR-WORK-04")
def test_a_field_worker_reads_a_conflict_without_any_money_key(api, scene, rows):
    c, log = _conflicted(scene, rows)
    url = f"{LOGS}/{log['work_log_id']}"
    one = api("GET", url, role=FW).json()["sync_conflict_data"]
    assert set(one) == set(CONFLICT) - MONEY_KEYS and one["details"] == CONFLICT["details"]
    assert "98765" not in api("GET", url, role=FW).text and "120000" not in api("GET", url, role=FW).text
    listed = api("GET", f"{LOGS}?crop_cycle_id={c['crop_cycle_id']}&sync_status=SYNC_FAILED", role=FW).json()["items"]
    assert [set(i["sync_conflict_data"]) for i in listed] == [set(CONFLICT) - MONEY_KEYS]
    # administrators still see everything (the resolver needs both sides)
    assert set(api("GET", url, role="FARM_OWNER").json()["sync_conflict_data"]) == set(CONFLICT)
    assert set(api("GET", url, role="FARM_MANAGER").json()["sync_conflict_data"]) == set(CONFLICT)


# @trace FR-AUTH-04
@pytest.mark.trace("FR-AUTH-04")
def test_the_conflict_hider_covers_the_sync_response_shape_and_leaves_other_roles_alone():
    from app.modules.work_log import hide_conflict_money

    data = {"results": [{"status": "CONFLICT", "conflict_fields": sorted(CONFLICT), "sync_conflict_data": CONFLICT,
                         "work_log": {"sync_conflict_data": CONFLICT, "unit_price_type": "ACTUAL"}}],
            "summary": {"conflict": 1}}
    hidden = hide_conflict_money({"FIELD_WORKER"}, data)
    r0 = hidden["results"][0]
    keep = set(CONFLICT) - MONEY_KEYS
    assert set(r0["sync_conflict_data"]) == keep and set(r0["work_log"]["sync_conflict_data"]) == keep
    assert set(r0["conflict_fields"]) == keep and r0["work_log"]["unit_price_type"] == "ACTUAL"
    assert data["results"][0]["sync_conflict_data"] == CONFLICT  # the input is not mutated
    assert hide_conflict_money({"FARM_OWNER"}, data) == data
    assert hide_conflict_money({"FIELD_WORKER", "FARM_MANAGER"}, data) == data
    assert hide_conflict_money({"FIELD_WORKER"}, {"sync_conflict_data": None, "x": [1]}) == {
        "sync_conflict_data": None, "x": [1]}


# ---- section 5: photos follow the cancelled work log -----------------------------------------------------------------

def _photo(rf, log, user, **over):
    return rf.insert("work_log_photo", work_log_id=log["work_log_id"], user_id=user["app_user_id"],
                     created_by=user["app_user_id"], file_url=f"work_log/{log['work_log_id']}/p.jpg", **over)


# @trace FR-WORK-06, FR-WORK-10
@pytest.mark.trace("FR-WORK-06", "FR-WORK-10")
def test_cancelling_a_work_log_cancels_its_live_photos_and_the_file_is_404(api, world, rf, scene, rows):
    _c, log = scene(author=FW)
    fw = world["users"][FW]
    live = [_photo(rf, log, fw), _photo(rf, log, world["users"]["FARM_OWNER"], upload_channel="PC")]
    earlier = _photo(rf, log, fw)
    rows("UPDATE work_log_photo SET cancelled_at = now() - interval '1 day', cancel_reason='먼저 취소' WHERE photo_id=%s",
         (earlier["photo_id"],))
    r = api("POST", f"{LOGS}/{log['work_log_id']}/cancel", {"reason": "일지 전체 취소"}, role="FARM_MANAGER")
    assert r.status_code == 200, r.text
    assert r.json()["cascade"]["photos"] == 2
    for p in live:
        (db,) = rows("SELECT * FROM work_log_photo WHERE photo_id=%s", (p["photo_id"],))
        assert db["cancelled_at"] is not None and db["cancel_reason"] == "일지 전체 취소"
        assert str(db["cancelled_by"]) == str(world["users"]["FARM_MANAGER"]["app_user_id"])
        (a,) = rows("SELECT * FROM audit_log WHERE entity_type='work_log_photo' AND entity_id=%s AND "
                    "action_type='CANCEL'", (p["photo_id"],))
        assert a["reason"] == "일지 전체 취소" and a["actor_role"] == "FARM_MANAGER"
        assert a["before_value"]["cancelled_at"] is None and a["after_value"]["cancelled_at"] is not None
        assert api("GET", f"{API}/files/{p['photo_id']}", role="FARM_OWNER").status_code == 404
    kept = rows("SELECT cancel_reason FROM work_log_photo WHERE photo_id=%s", (earlier["photo_id"],))[0]
    assert kept["cancel_reason"] == "먼저 취소"  # an earlier cancel keeps its own reason
    assert api("GET", f"{LOGS}/{log['work_log_id']}/photos", role="FARM_OWNER").json()["items"] == []


# @trace FR-WORK-06, FR-WORK-10
@pytest.mark.trace("FR-WORK-06", "FR-WORK-10")
def test_a_failure_after_the_photo_cascade_rolls_the_photos_back(api, rf, scene, mk_plan, rows, monkeypatch):
    from app.modules.work_log_edit import service

    c, log = scene(author="FARM_OWNER")
    plan = mk_plan(c, status="COMPLETED")
    rows("UPDATE work_log SET work_plan_id=%s WHERE work_log_id=%s", (plan["work_plan_id"], log["work_log_id"]))
    photo = _photo(rf, log, {"app_user_id": log["user_id"]})

    def boom(*a, **k):
        raise RuntimeError("injected")

    monkeypatch.setattr(service, "revert_plan_completion", boom)  # the last step, after the photos were cancelled
    assert api("POST", f"{LOGS}/{log['work_log_id']}/cancel", {"reason": "실패 주입"}).status_code == 500
    db = rows("SELECT cancelled_at FROM work_log_photo WHERE photo_id=%s", (photo["photo_id"],))[0]
    assert db["cancelled_at"] is None
    monkeypatch.undo()
    assert api("POST", f"{LOGS}/{log['work_log_id']}/cancel", {"reason": "정상"}).status_code == 200
    assert rows("SELECT cancelled_at FROM work_log_photo WHERE photo_id=%s", (photo["photo_id"],))[0]["cancelled_at"]


# @trace FR-WORK-10
@pytest.mark.trace("FR-WORK-10")
def test_the_photo_module_offers_a_public_cascade_function():
    from app.modules import work_log_photo

    assert "cancel_photos_for_work_log" in work_log_photo.__all__
