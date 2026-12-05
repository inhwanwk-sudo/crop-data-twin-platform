"""WO-230: QA-D-057 (``include_cancelled`` on GET /work-logs) and QA-D-058 BE side (FIELD_WORKER corrects an own log).

ADR-0177 decisions 3 and 4; FR-WORK-02/05 (list), FR-WORK-07 (own-log correction before close).
The PATCH route lives in ``work_log_edit``; its contract for a FIELD_WORKER is proved here, nothing is changed there.
"""
from __future__ import annotations

import pytest
from log_tcmark import API, tc

# @trace FR-WORK-07, FR-WORK-02


def _ids(resp) -> set[str]:
    return {i["work_log_id"] for i in resp.json()["items"]}


# ---- QA-D-057 ------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER"])
def test_QAD057_admins_see_cancelled_logs_only_when_asked(role, client, world, mk_cycle, mk_log, assign):
    cycle = mk_cycle()
    assign(cycle, world["users"]["FIELD_WORKER"])
    live = mk_log(cycle, world["users"]["FIELD_WORKER"])
    gone = mk_log(cycle, world["users"]["FIELD_WORKER"], cancelled=True)
    q = {"crop_cycle_id": cycle["crop_cycle_id"]}
    default = client.get(API, params=q, headers=world["h"][role])
    assert default.status_code == 200 and _ids(default) == {str(live["work_log_id"])}
    off = client.get(API, params={**q, "include_cancelled": "false"}, headers=world["h"][role])
    assert _ids(off) == {str(live["work_log_id"])}
    on = client.get(API, params={**q, "include_cancelled": "true"}, headers=world["h"][role])
    assert on.status_code == 200, on.text
    assert _ids(on) == {str(live["work_log_id"]), str(gone["work_log_id"])}
    by_id = {i["work_log_id"]: i for i in on.json()["items"]}
    assert by_id[str(gone["work_log_id"])]["cancelled_at"] is not None
    assert by_id[str(live["work_log_id"])]["cancelled_at"] is None


@pytest.mark.parametrize("role", ["FIELD_WORKER", "CONSULTANT", "SALES_MANAGER", "ACCOUNT_MANAGER"])
def test_QAD057_other_roles_cannot_ask_for_cancelled_logs(role, client, world, mk_cycle, mk_log, assign):
    cycle = mk_cycle()
    assign(cycle, world["users"]["FIELD_WORKER"])
    mk_log(cycle, world["users"]["FIELD_WORKER"], cancelled=True)
    r = client.get(API, params={"crop_cycle_id": cycle["crop_cycle_id"], "include_cancelled": "true"},
                   headers=world["h"][role])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    # the plain call (no flag, or false) is unchanged for roles that may view
    if role in ("FIELD_WORKER", "CONSULTANT"):
        ok = client.get(API, params={"crop_cycle_id": cycle["crop_cycle_id"], "include_cancelled": "false"},
                        headers=world["h"][role])
        assert ok.status_code == 200 and ok.json()["items"] == []


@pytest.mark.parametrize("bad", ["yes", "1", "", "TRUEE", "2"])
def test_QAD057_invalid_flag_is_400_invalid_query(bad, client, world, mk_cycle):
    cycle = mk_cycle()
    r = client.get(API, params={"crop_cycle_id": cycle["crop_cycle_id"], "include_cancelled": bad},
                   headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 400 and r.json()["error_code"] == "INVALID_QUERY", r.text
    assert any(fe["field"] == "include_cancelled" for fe in r.json()["field_errors"])


def test_QAD057_other_accounts_cancelled_logs_never_leak(client, world, mk_cycle, mk_log):
    other = mk_cycle(farm="B")
    gone = mk_log(other, world["fw_b"], cancelled=True)
    r = client.get(API, params={"farm_business_id": str(world["fid"]), "include_cancelled": "true"},
                   headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 200 and str(gone["work_log_id"]) not in _ids(r)
    denied = client.get(API, params={"crop_cycle_id": other["crop_cycle_id"], "include_cancelled": "true"},
                        headers=world["h"]["FARM_OWNER"])
    assert denied.status_code == 403


def test_QAD057_filters_combine_with_the_flag(client, world, mk_cycle, mk_log, assign):
    cycle = mk_cycle()
    from datetime import date

    a = mk_log(cycle, world["users"]["FARM_OWNER"], log_date=date(2027, 6, 1), cancelled=True)
    mk_log(cycle, world["users"]["FARM_OWNER"], log_date=date(2027, 6, 2), cancelled=True)
    r = client.get(API, params={"crop_cycle_id": cycle["crop_cycle_id"], "log_date": "2027-06-01",
                                "include_cancelled": "true"}, headers=world["h"]["FARM_OWNER"])
    assert _ids(r) == {str(a["work_log_id"])}


# ---- QA-D-058 (backend contract) -------------------------------------------------------------------------------------

def _fw_scene(world, mk_cycle, mk_log, assign, **over):
    cycle = mk_cycle()
    fw = world["users"]["FIELD_WORKER"]
    assign(cycle, fw)
    return cycle, mk_log(cycle, fw, details="처음 내용", **over)


def _row(rows, log):
    return rows("SELECT * FROM work_log WHERE work_log_id = %s", (log["work_log_id"],))[0]


def _patch(client, world, log, body, role="FIELD_WORKER"):
    return client.patch(f"{API}/{log['work_log_id']}", json=body, headers=world["h"][role],
                        params={"farm_business_id": str(world["fid"])})


@tc("TC-FR-WORK-07-13-IT")
def test_QAD058_field_worker_corrects_the_own_log_with_reason_history_and_audit(
        tc, client, world, mk_cycle, mk_log, assign, rows):
    _c, log = _fw_scene(world, mk_cycle, mk_log, assign)
    r = _patch(client, world, log, {"details": "고친 내용", "reason": "오입력 정정"})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["details"] == "고친 내용"
    assert not {"unit_price_amount", "total_amount", "expected_cost_amount", "cost_amount"} & set(j)  # no money keys
    assert _row(rows, log)["details"] == "고친 내용"
    hist = rows("SELECT * FROM work_log_history WHERE work_log_id = %s", (log["work_log_id"],))
    assert hist and all(h["change_reason"] == "오입력 정정" for h in hist)
    aud = rows("SELECT * FROM audit_log WHERE entity_type='work_log' AND entity_id=%s AND action_type='UPDATE'",
               (log["work_log_id"],))
    assert len(aud) == 1 and aud[0]["reason"] == "오입력 정정" and aud[0]["before_value"] and aud[0]["after_value"]
    assert str(aud[0]["performed_by"]) == str(world["users"]["FIELD_WORKER"]["app_user_id"])


def test_QAD058_another_workers_log_is_403_even_when_assigned(client, world, mk_cycle, mk_log, assign, rows):
    cycle, _own = _fw_scene(world, mk_cycle, mk_log, assign)
    assign(cycle, world["fw2"])
    theirs = mk_log(cycle, world["fw2"], details="남의 것")
    r = _patch(client, world, theirs, {"details": "가로채기", "reason": "r"})
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    assert _row(rows, theirs)["details"] == "남의 것"
    managers = mk_log(cycle, world["users"]["FARM_MANAGER"], details="관리자 것")
    assert _patch(client, world, managers, {"details": "x", "reason": "r"}).status_code == 403


def test_QAD058_a_revoked_assignment_ends_the_right_to_edit(client, world, mk_cycle, mk_log, assign, rows):
    cycle = mk_cycle()
    fw = world["users"]["FIELD_WORKER"]
    assign(cycle, fw, revoked=True)
    log = mk_log(cycle, fw, details="처음 내용")
    r = _patch(client, world, log, {"details": "고침", "reason": "r"})
    assert r.status_code == 403, r.text
    assert _row(rows, log)["details"] == "처음 내용"


def test_QAD058_closed_month_is_409_closed_period_and_closed_season_too(
        client, world, mk_cycle, mk_log, assign, rows, rf):
    _c, log = _fw_scene(world, mk_cycle, mk_log, assign)
    cp = rf.insert("close_period", farm_business_id=world["fid"], close_type="MONTHLY_CLOSE",
                   period_year_month="2027-05")
    try:
        r = _patch(client, world, log, {"details": "마감 후", "reason": "r"})
        assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
        assert _row(rows, log)["details"] == "처음 내용"
    finally:  # the farm is shared by the whole session: reopen so other tests keep their month
        rows("UPDATE close_period SET is_active = FALSE WHERE close_period_id = %s", (cp["close_period_id"],))
    cycle2, log2 = _fw_scene(world, mk_cycle, mk_log, assign, log_date=__import__("datetime").date(2027, 8, 10))
    rf.insert("close_period", farm_business_id=world["fid"], close_type="SEASON_CLOSE",
              crop_cycle_id=cycle2["crop_cycle_id"])
    r2 = _patch(client, world, log2, {"details": "시즌 마감 후", "reason": "r"})
    assert r2.status_code == 409 and r2.json()["error_code"] == "CLOSED_PERIOD", r2.text


@pytest.mark.parametrize("body", [{"details": "x"}, {"details": "x", "reason": ""}, {"details": "x", "reason": "  "}])
def test_QAD058_reason_is_required(body, client, world, mk_cycle, mk_log, assign, rows):
    _c, log = _fw_scene(world, mk_cycle, mk_log, assign)
    r = _patch(client, world, log, body)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert _row(rows, log)["details"] == "처음 내용"


@pytest.mark.parametrize("money", ["unit_price_amount", "cost_amount", "total_amount", "expected_cost_amount"])
def test_QAD058_a_money_field_from_a_field_worker_is_refused_and_nothing_changes(
        money, client, world, mk_cycle, mk_log, assign, rows):
    """WO text expects 403 money_not_allowed. PATCH /work-logs/{id} has no money field at all (extra=forbid), so the
    refusal is a 400 today (work_log_edit is outside this WO). The refusal and the unchanged row are asserted; the
    status difference is reported in RESULT-WO-230 section 5."""
    _c, log = _fw_scene(world, mk_cycle, mk_log, assign)
    r = _patch(client, world, log, {"details": "x", "reason": "r", money: 1000})
    assert r.status_code in (400, 403), r.text
    assert _row(rows, log)["details"] == "처음 내용"
    assert rows("SELECT count(*) AS n FROM work_log_history WHERE work_log_id = %s", (log["work_log_id"],))[0]["n"] == 0


def test_QAD058_stale_updated_at_is_409_and_a_fresh_one_passes(client, world, mk_cycle, mk_log, assign, rows):
    _c, log = _fw_scene(world, mk_cycle, mk_log, assign)
    stale = _patch(client, world, log, {"details": "x", "reason": "r", "expected_updated_at": "2000-01-01T00:00:00+00:00"})
    assert stale.status_code == 409 and stale.json()["error_code"] == "CONCURRENT_UPDATE", stale.text
    fresh = client.get(f"{API}/{log['work_log_id']}", headers=world["h"]["FIELD_WORKER"]).json()["updated_at"]
    ok = _patch(client, world, log, {"details": "x", "reason": "r", "expected_updated_at": fresh})
    assert ok.status_code == 200, ok.text


def test_QAD058_a_cancelled_log_cannot_be_corrected_and_unknown_ids_are_404_or_403(
        client, world, mk_cycle, mk_log, assign):
    _c, log = _fw_scene(world, mk_cycle, mk_log, assign, cancelled=True)
    r = _patch(client, world, log, {"details": "x", "reason": "r"})
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    nobody = client.patch(f"{API}/00000000-0000-0000-0000-000000000000", json={"details": "x", "reason": "r"},
                          headers=world["h"]["FIELD_WORKER"])
    assert nobody.status_code in (403, 404)


def test_QAD058_the_field_worker_response_hides_money_on_reads_too(client, world, mk_cycle, mk_log, assign):
    _c, log = _fw_scene(world, mk_cycle, mk_log, assign)
    j = client.get(f"{API}/{log['work_log_id']}", headers=world["h"]["FIELD_WORKER"]).json()
    assert not {"unit_price_amount", "total_amount", "expected_cost_amount", "cost_amount"} & set(j)
