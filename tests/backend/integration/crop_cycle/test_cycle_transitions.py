"""State transitions, history, audit and preserved failed cycles (FR-CYCLE-03, FR-CYCLE-06; ADR-0010, ADR-0019, ADR-0043).

@trace FR-CYCLE-03, FR-CYCLE-06
"""
from __future__ import annotations

import uuid

import pytest
from cycle_tcmark import API, field_errors, tc


def _go(client, world, cycle_id, to, reason="전이 사유", role="FARM_OWNER"):
    return client.post(f"{API}/{cycle_id}/transitions", json={"new_status": to, "reason": reason},
                       headers=world["h"][role])


# @trace FR-CYCLE-03
@tc("TC-FR-CYCLE-03-02-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER"])
def test_transition_by_roles_with_the_permission(tc, role, client, world, mk_cycle, rows):
    c = mk_cycle()
    r = _go(client, world, c["crop_cycle_id"], "IN_PROGRESS", role=role)
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "IN_PROGRESS" and r.json()["crop_cycle_id"] == c["crop_cycle_id"]
    (h,) = rows("SELECT * FROM crop_cycle_history WHERE crop_cycle_id=%s", (c["crop_cycle_id"],))
    assert (h["previous_status"], h["new_status"], h["reason"]) == ("PLANNED", "IN_PROGRESS", "전이 사유")
    assert str(h["changed_by"]) == str(world["users"][role]["app_user_id"]) and h["changed_at"] is not None


# @trace FR-CYCLE-03
@tc("TC-FR-CYCLE-03-02-IT")
def test_transition_permission_denied_roles(tc, client, world, mk_cycle, assign_fw, rows):
    c = mk_cycle()
    assign_fw(c)
    for role in ("FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"):
        r = _go(client, world, c["crop_cycle_id"], "IN_PROGRESS", role=role)
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, r.text)
    r = client.post(f"{API}/{c['crop_cycle_id']}/transitions", json={"new_status": "IN_PROGRESS", "reason": "x"},
                    headers=world["h_b"])
    assert r.status_code == 403, r.text
    assert rows("SELECT status FROM crop_cycle WHERE crop_cycle_id=%s", (c["crop_cycle_id"],))[0]["status"] == "PLANNED"
    assert rows("SELECT count(*) AS n FROM crop_cycle_history WHERE crop_cycle_id=%s", (c["crop_cycle_id"],))[0]["n"] == 0


# @trace FR-CYCLE-03
@tc("TC-FR-CYCLE-03-03-IT")
def test_transition_validation_is_400(tc, client, world, mk_cycle, rows):
    c = mk_cycle()
    url = f"{API}/{c['crop_cycle_id']}/transitions"
    h = world["h"]["FARM_OWNER"]
    good = {"new_status": "IN_PROGRESS", "reason": "착수"}
    for key in ("new_status", "reason"):
        r = client.post(url, json={k: v for k, v in good.items() if k != key}, headers=h)
        assert r.status_code == 400 and key in field_errors(r), (key, r.text)
    for bad in ({"new_status": "", "reason": "x"}, {"new_status": "IN_PROGRESS", "reason": ""},
                {"new_status": "IN_PROGRESS", "reason": "   "}, {"new_status": "FLYING", "reason": "x"},
                {"new_status": "planned", "reason": "x"}, {"new_status": None, "reason": "x"},
                {"new_status": "IN_PROGRESS", "reason": None}, {"new_status": "IN_PROGRESS", "reason": "x", "z": 1}):
        r = client.post(url, json=bad, headers=h)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (bad, r.text)
    assert rows("SELECT status FROM crop_cycle WHERE crop_cycle_id=%s", (c["crop_cycle_id"],))[0]["status"] == "PLANNED"
    assert rows("SELECT count(*) AS n FROM crop_cycle_history WHERE crop_cycle_id=%s", (c["crop_cycle_id"],))[0]["n"] == 0


# @trace FR-CYCLE-03
@tc("TC-FR-CYCLE-03-04-IT")
def test_transition_audit_keeps_before_after_reason_actor_and_role(tc, client, world, mk_cycle, rows):
    c = mk_cycle()
    cid = c["crop_cycle_id"]
    assert _go(client, world, cid, "IN_PROGRESS", reason="").status_code == 400  # no reason, no change
    assert rows("SELECT count(*) AS n FROM audit_log WHERE entity_type='crop_cycle' AND entity_ref=%s AND "
                "action_type <> 'CREATE'", (cid,))[0]["n"] == 0
    assert _go(client, world, cid, "IN_PROGRESS", reason="모내기 시작", role="FARM_MANAGER").status_code == 200
    (a,) = rows("SELECT * FROM audit_log WHERE entity_type='crop_cycle' AND entity_ref=%s AND action_type <> 'CREATE'",
                (cid,))
    assert a["entity_id"] is None and a["reason"] == "모내기 시작" and a["actor_role"] == "FARM_MANAGER"
    assert a["before_value"]["status"] == "PLANNED" and a["after_value"]["status"] == "IN_PROGRESS"
    assert str(a["performed_by"]) == str(world["users"]["FARM_MANAGER"]["app_user_id"])
    # cancelling goes through the cancel helper: action CANCEL, string key in entity_ref
    d = mk_cycle()
    assert _go(client, world, d["crop_cycle_id"], "CANCELLED", reason="계획 취소").status_code == 200
    (a2,) = rows("SELECT * FROM audit_log WHERE entity_type='crop_cycle' AND entity_ref=%s AND action_type='CANCEL'",
                 (d["crop_cycle_id"],))
    assert a2["entity_id"] is None and a2["reason"] == "계획 취소"
    assert a2["before_value"]["status"] == "PLANNED" and a2["after_value"]["status"] == "CANCELLED"


# @trace FR-CYCLE-03
@tc("TC-FR-CYCLE-03-08-IT")
def test_seven_states_and_the_history(tc, client, world, mk_cycle, rows):
    main = mk_cycle()
    cid = main["crop_cycle_id"]
    flow = ["IN_PROGRESS", "HARVESTED", "SETTLED", "CLOSED"]
    for i, to in enumerate(flow):
        r = _go(client, world, cid, to, reason=f"단계 {i}")
        assert r.status_code == 200 and r.json()["status"] == to, r.text
    cancelled, failed = mk_cycle(), mk_cycle()
    assert _go(client, world, cancelled["crop_cycle_id"], "CANCELLED", "계획 취소").json()["status"] == "CANCELLED"
    assert _go(client, world, failed["crop_cycle_id"], "IN_PROGRESS", "착수").status_code == 200
    assert _go(client, world, failed["crop_cycle_id"], "FAILED", "냉해로 재배 실패").json()["status"] == "FAILED"
    h = client.get(f"{API}/{cid}/history", headers=world["h"]["FARM_OWNER"])
    assert h.status_code == 200, h.text
    items = h.json()["items"]
    assert [(i["previous_status"], i["new_status"], i["reason"]) for i in items] == [
        ("PLANNED", "IN_PROGRESS", "단계 0"), ("IN_PROGRESS", "HARVESTED", "단계 1"),
        ("HARVESTED", "SETTLED", "단계 2"), ("SETTLED", "CLOSED", "단계 3")]
    assert all(i["changed_at"] and i["changed_by"] == str(world["users"]["FARM_OWNER"]["app_user_id"]) for i in items)
    assert h.json()["crop_cycle_id"] == cid
    hf = client.get(f"{API}/{failed['crop_cycle_id']}/history", headers=world["h"]["FARM_OWNER"]).json()["items"]
    assert [i["new_status"] for i in hf] == ["IN_PROGRESS", "FAILED"]
    hc = client.get(f"{API}/{cancelled['crop_cycle_id']}/history", headers=world["h"]["FARM_OWNER"]).json()["items"]
    assert [(i["previous_status"], i["new_status"]) for i in hc] == [("PLANNED", "CANCELLED")]


# @trace FR-CYCLE-03
@tc("TC-FR-CYCLE-03-09-IT")
def test_disallowed_transitions_are_409_and_leave_no_trace(tc, client, world, mk_cycle, rows):
    c = mk_cycle()
    cid = c["crop_cycle_id"]
    for to in ("SETTLED", "HARVESTED", "CLOSED", "PLANNED"):
        r = _go(client, world, cid, to)
        assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", (to, r.text)
    assert rows("SELECT status FROM crop_cycle WHERE crop_cycle_id=%s", (cid,))[0]["status"] == "PLANNED"
    assert rows("SELECT count(*) AS n FROM crop_cycle_history WHERE crop_cycle_id=%s", (cid,))[0]["n"] == 0
    assert rows("SELECT count(*) AS n FROM audit_log WHERE entity_ref=%s AND action_type <> 'CREATE'", (cid,))[0]["n"] == 0
    # terminal states do not move on, and no step back
    assert _go(client, world, cid, "CANCELLED").status_code == 200
    for to in ("PLANNED", "IN_PROGRESS", "CANCELLED", "FAILED"):
        assert _go(client, world, cid, to).status_code == 409, to
    d = mk_cycle()
    assert _go(client, world, d["crop_cycle_id"], "IN_PROGRESS").status_code == 200
    assert _go(client, world, d["crop_cycle_id"], "PLANNED").status_code == 409
    assert _go(client, world, d["crop_cycle_id"], "IN_PROGRESS").status_code == 409  # same state again


# @trace FR-CYCLE-03
@tc("TC-FR-CYCLE-03-01-IT")
def test_history_readable_by_every_viewing_role(tc, client, world, mk_cycle, assign_fw):
    c = mk_cycle()
    assign_fw(c)
    assert _go(client, world, c["crop_cycle_id"], "IN_PROGRESS").status_code == 200
    for role in ("FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT"):
        r = client.get(f"{API}/{c['crop_cycle_id']}/history", headers=world["h"][role])
        assert r.status_code == 200 and len(r.json()["items"]) == 1, (role, r.text)


# @trace FR-CYCLE-03
@tc("TC-FR-CYCLE-03-05-IT")
def test_history_denied_for_sys_admin_other_accounts_and_unassigned_worker(tc, client, world, mk_cycle):
    c = mk_cycle()
    url = f"{API}/{c['crop_cycle_id']}/history"
    assert client.get(url, headers=world["h"]["SYS_ADMIN"]).status_code == 403
    assert client.get(url, headers=world["h"]["FIELD_WORKER"]).status_code == 403  # not assigned (ASSIGNED_FIELDS)
    assert client.get(url, headers=world["h_b"]).status_code == 403
    assert client.get(url, headers=world["h_lonely"]).status_code == 403
    assert client.get(url, params={"farm_business_id": str(world["fid_b"])}, headers=world["h"]["FARM_OWNER"]).status_code == 403
    assert client.get(url).status_code == 401
    # unknown ids look the same as another account's ids (no existence hint); a malformed key is a plain 404
    assert client.get(f"{API}/2027-ZZZ-RICE-NONE-TRANSPLANT_GENERAL-0001/history",
                      headers=world["h"]["FARM_OWNER"]).status_code == 403
    assert client.get(f"{API}/not-a-cycle-id/history", headers=world["h"]["FARM_OWNER"]).status_code == 404
    assert client.get(f"{API}/{uuid.uuid4()}/history", headers=world["h"]["FARM_OWNER"]).status_code == 404


# @trace FR-CYCLE-06
@tc("TC-FR-CYCLE-06-05-IT")
def test_failed_and_cancelled_cycles_are_kept_and_listed(tc, client, world, mk_cycle, new_field, rf, rows, crop):
    f = new_field()
    h = world["h"]["FARM_OWNER"]
    failed = mk_cycle(field=f)
    cancelled = mk_cycle(field=f)
    assert _go(client, world, failed["crop_cycle_id"], "FAILED", "냉해로 재배 실패").status_code == 200
    assert _go(client, world, cancelled["crop_cycle_id"], "CANCELLED", "계획 변경").status_code == 200
    # records of the failed cycle stay readable (work plan and cost rows hang on the same string key)
    rf.insert("work_plan", crop_cycle_id=failed["crop_cycle_id"])
    rf.insert("cost_log", crop_cycle_id=failed["crop_cycle_id"])
    got = client.get(API, params={"status": "FAILED", "field_id": f["field_id"]}, headers=h)
    assert got.status_code == 200
    assert [x["crop_cycle_id"] for x in got.json()["items"]] == [failed["crop_cycle_id"]]
    got = client.get(API, params={"status": "CANCELLED", "field_id": f["field_id"]}, headers=h)
    assert [x["crop_cycle_id"] for x in got.json()["items"]] == [cancelled["crop_cycle_id"]]
    one = client.get(f"{API}/{failed['crop_cycle_id']}", headers=h)
    assert one.status_code == 200 and one.json()["status"] == "FAILED"
    assert rows("SELECT count(*) AS n FROM work_plan WHERE crop_cycle_id=%s", (failed["crop_cycle_id"],))[0]["n"] == 1
    assert rows("SELECT count(*) AS n FROM cost_log WHERE crop_cycle_id=%s", (failed["crop_cycle_id"],))[0]["n"] == 1
    # no physical delete path exists
    assert client.delete(f"{API}/{failed['crop_cycle_id']}", headers=h).status_code in (404, 405)
    assert rows("SELECT count(*) AS n FROM crop_cycle WHERE field_id=%s", (f["field_id"],))[0]["n"] == 2
    # an unrelated crop_id filter keeps working next to the status filter
    other = client.get(API, params={"status": "FAILED", "field_id": f["field_id"], "crop_id": str(uuid.uuid4())}, headers=h)
    assert other.status_code == 200 and other.json()["items"] == []


# @trace FR-CYCLE-03
@tc("TC-FR-CYCLE-03-09-IT")
def test_season_closed_cycle_answers_closed_period_with_guidance(tc, client, world, mk_cycle, rf):
    c = mk_cycle()
    rf.insert("close_period", farm_business_id=world["fid"], close_type="SEASON_CLOSE", crop_cycle_id=c["crop_cycle_id"],
              period_year_month=None, is_active=True)
    r = _go(client, world, c["crop_cycle_id"], "IN_PROGRESS")
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    assert "재오픈" in r.json()["message"]
    r = client.patch(f"{API}/{c['crop_cycle_id']}", json={"target_harvest_qty": 10, "reason": "정정 사유"},
                     headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
