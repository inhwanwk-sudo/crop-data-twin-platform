"""GET /farm-businesses/{id}/close-status?month=YYYY-MM (ADR-0177 decision 2, QA-D-056; read only).

Answers "is this month closed" and "which crop cycles are season-closed" with the SAME rule as the write guard
(``core.close_guard``): only ``is_active`` rows lock. Permission CROP_CYCLE_VIEW (the read right every writing role holds;
assumption, RESULT section 5); a FIELD_WORKER sees only the season-closed cycles it is assigned to (ASSIGNED_FIELDS).

@trace FR-WORK-09
"""
from __future__ import annotations

from close_fixtures import MONTH
from confirm_tcmark import field_errors, tc

READERS = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT"]


@tc("TC-FR-WORK-09-01-IT")
def test_an_open_month_is_reported_open(tc, get_close_status, world):
    r = get_close_status(MONTH)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["farm_business_id"] == str(world["fid"]) and d["month"] == MONTH
    assert d["monthly_closed"] is False and d["monthly_close_period_id"] is None
    assert d["season_closed_cycles"] == []


@tc("TC-FR-WORK-09-01-IT")
def test_a_closed_month_is_reported_closed_and_other_months_stay_open(tc, get_close_status, closed_month):
    cp = closed_month(MONTH)
    d = get_close_status(MONTH).json()
    assert d["monthly_closed"] is True and d["monthly_close_period_id"] == cp["close_period_id"]
    assert d["closed_at"]
    assert get_close_status("2027-04").json()["monthly_closed"] is False
    assert get_close_status("2027-02").json()["monthly_closed"] is False


@tc("TC-FR-WORK-09-01-IT")
def test_a_reopened_month_is_open_again(tc, get_close_status, closed_month, req_reopen, reopen):
    cp = closed_month(MONTH)
    assert req_reopen(cp["close_period_id"]).status_code == 201
    assert get_close_status(MONTH).json()["monthly_closed"] is True  # a pending request does not unlock
    assert reopen(cp["close_period_id"]).status_code == 200
    assert get_close_status(MONTH).json()["monthly_closed"] is False


@tc("TC-FR-WORK-09-01-IT")
def test_season_closed_cycles_are_listed_and_a_reopened_one_is_not(
    tc, get_close_status, close_season, settled_cycle, req_reopen, reopen
):
    a, b = settled_cycle(), settled_cycle()
    cpa = close_season(a).json()
    close_season(b)
    d = get_close_status(MONTH).json()
    assert {c["crop_cycle_id"] for c in d["season_closed_cycles"]} == {a["crop_cycle_id"], b["crop_cycle_id"]}
    one = next(c for c in d["season_closed_cycles"] if c["crop_cycle_id"] == a["crop_cycle_id"])
    assert one["close_period_id"] == cpa["close_period_id"] and one["closed_at"]
    assert req_reopen(cpa["close_period_id"]).status_code == 201 and reopen(cpa["close_period_id"]).status_code == 200
    d = get_close_status(MONTH).json()
    assert {c["crop_cycle_id"] for c in d["season_closed_cycles"]} == {b["crop_cycle_id"]}


@tc("TC-FR-WORK-09-01-IT")
def test_the_answer_equals_what_the_write_guard_does(tc, get_close_status, closed_month, client, world, rf):
    """Parity with ``close_guard.assert_open``: closed per the status API <=> a write of that month is CLOSED_PERIOD."""
    closed_month("2027-01")
    cycle = rf.insert("crop_cycle", farm_business_id=world["fid"], field_id=rf.insert(
        "field", farm_business_id=world["fid"])["field_id"], status="IN_PROGRESS")
    code = str(rf.insert("work_code")["work_code_id"])
    for ym in ("2027-01", "2027-02"):
        closed = get_close_status(ym).json()["monthly_closed"]
        r = client.post("/api/v1/work-logs", headers=world["h"]["FARM_OWNER"], json={
            "crop_cycle_id": cycle["crop_cycle_id"], "work_code_id": code, "log_date": f"{ym}-10"})
        assert (r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD") is closed, (ym, r.text)


@tc("TC-FR-WORK-09-01-IT")
def test_every_role_with_the_read_right_may_ask_and_the_others_may_not(tc, get_close_status, world):
    for role in READERS:
        assert get_close_status(role=role).status_code == 200, role
    r = get_close_status(role="SYS_ADMIN")
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert get_close_status(headers=world["h_b"]).status_code == 403
    assert get_close_status(headers=world["h_lonely"]).status_code == 403
    assert get_close_status(farm="00000000-0000-0000-0000-000000000000").status_code == 403
    assert get_close_status(headers={}).status_code == 401


@tc("TC-FR-WORK-09-01-IT")
def test_a_field_worker_sees_only_the_season_closed_cycles_it_is_assigned_to(
    tc, get_close_status, close_season, settled_cycle, admin, world
):
    from factories.memberships import assign_field

    mine, other = settled_cycle(), settled_cycle()
    assign_field(admin, world["users"]["FIELD_WORKER"], mine["crop_cycle_id"])
    close_season(mine)
    close_season(other)
    seen = {c["crop_cycle_id"] for c in get_close_status(role="FIELD_WORKER").json()["season_closed_cycles"]}
    assert seen == {mine["crop_cycle_id"]}
    all_seen = {c["crop_cycle_id"] for c in get_close_status(role="FARM_OWNER").json()["season_closed_cycles"]}
    assert {mine["crop_cycle_id"], other["crop_cycle_id"]} <= all_seen


@tc("TC-FR-WORK-09-01-IT")
def test_the_month_is_required_and_must_be_a_year_month(tc, get_close_status):
    for bad in (None, "", "2027-13", "2027-3", "27-03", "2027-03-01", "abc", "1999-12"):
        r = get_close_status(bad)
        assert r.status_code == 400, (bad, r.text)
        assert r.json()["error_code"] in ("INVALID_QUERY", "VALIDATION_FAILED") and "month" in field_errors(r)


@tc("TC-FR-WORK-09-01-IT")
def test_a_prep_account_may_read_its_own_status_which_is_always_open(tc, get_close_status, world):
    """A read is not an operation of the money/approval group (FR-AUTH-06 blocks those only)."""
    r = get_close_status("2030-01", headers=world["h_prep"], farm=world["prep_farm"]["farm_business_id"])
    assert r.status_code == 200 and r.json()["monthly_closed"] is False
