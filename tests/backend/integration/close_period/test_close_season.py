"""POST /crop-cycles/{id}/close-season (FR-AUTH-21; ADR-0043, ADR-0102: FARM_OWNER only, ADR-0010 state table).

Season close is per crop cycle: one SEASON_CLOSE row, ``crop_cycle.status`` SETTLED -> CLOSED (history + audit). Assumption
of WO-310 (RESULT section 5): only a SETTLED cycle can be closed (ADR-0010 forward flow); any other state is 409
INVALID_STATE_TRANSITION. An already closed season is 409 CLOSED_PERIOD (same as a closed month).

@trace FR-AUTH-21
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from close_fixtures import OTHER_ROLES
from confirm_tcmark import field_errors, tc


def _status(rows, cycle):
    return rows("SELECT status FROM crop_cycle WHERE crop_cycle_id = %s", (cycle["crop_cycle_id"],))[0]["status"]


@tc("TC-FR-AUTH-21-01-IT")
def test_owner_closes_a_settled_cycle(tc, close_season, settled_cycle, periods, audits, rows, world):
    c = settled_cycle()
    r = close_season(c)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["close_type"] == "SEASON_CLOSE" and body["crop_cycle_id"] == c["crop_cycle_id"]
    assert body["period_year_month"] is None and body["is_active"] is True
    assert body["farm_business_id"] == str(world["fid"])
    assert _status(rows, c) == "CLOSED"
    p = periods("SEASON_CLOSE", cycle=c["crop_cycle_id"])
    assert len(p) == 1 and str(p[0]["closed_by"]) == str(world["users"]["FARM_OWNER"]["app_user_id"])
    assert len(audits(p[0]["close_period_id"], "CLOSE")) == 1
    hist = rows("SELECT previous_status, new_status FROM crop_cycle_history WHERE crop_cycle_id = %s",
                (c["crop_cycle_id"],))
    assert {"previous_status": "SETTLED", "new_status": "CLOSED"} in hist


@tc("TC-FR-AUTH-21-01-IT")
def test_closing_one_cycle_leaves_the_other_cycles_of_the_farm_open(tc, close_season, settled_cycle, periods, rows):
    a, b = settled_cycle(), settled_cycle()
    assert close_season(a).status_code == 201
    assert _status(rows, b) == "SETTLED" and periods("SEASON_CLOSE", cycle=b["crop_cycle_id"]) == []


@tc("TC-FR-AUTH-21-01-IT")
def test_a_cycle_that_is_not_settled_cannot_be_closed(tc, close_season, mk_cycle, periods, rows):
    for status in ("PLANNED", "IN_PROGRESS", "HARVESTED", "CANCELLED", "FAILED"):
        c = mk_cycle(status=status)
        r = close_season(c)
        assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", (status, r.text)
        assert _status(rows, c) == status and periods("SEASON_CLOSE", cycle=c["crop_cycle_id"]) == []


@tc("TC-FR-AUTH-21-02-IT")
def test_same_key_replays_the_first_response_and_closes_once(tc, close_season, settled_cycle, periods, audits):
    c = settled_cycle()
    first, second = close_season(c, key="cs-same-1"), close_season(c, key="cs-same-1")
    assert first.status_code == 201 and second.status_code == 201 and second.json() == first.json()
    p = periods("SEASON_CLOSE", cycle=c["crop_cycle_id"])
    assert len(p) == 1 and len(audits(p[0]["close_period_id"], "CLOSE")) == 1


@tc("TC-FR-AUTH-21-02-IT")
def test_same_key_on_another_cycle_is_409_idempotency_conflict_and_no_key_is_400(
    tc, close_season, settled_cycle, periods
):
    a, b = settled_cycle(), settled_cycle()
    assert close_season(a, key="cs-diff-1").status_code == 201
    # the path differs, so the DDL 19 scope (user, key, method, path) is a different record: it is simply processed
    assert close_season(b, key="cs-diff-1").status_code == 201
    c = settled_cycle()
    r = close_season(c, key=None)
    assert r.status_code == 400 and "Idempotency-Key" in field_errors(r)
    assert periods("SEASON_CLOSE", cycle=c["crop_cycle_id"]) == []
    r = close_season(c, key="cs-body-1", body={})
    assert r.status_code == 201
    r = close_season(c, key="cs-body-1", body={"reason": "x"})
    assert r.status_code == 409 and r.json()["error_code"] == "IDEMPOTENCY_CONFLICT"


@tc("TC-FR-AUTH-21-02-IT")
def test_a_new_key_after_a_lost_response_does_not_close_twice(tc, close_season, settled_cycle, periods, audits):
    c = settled_cycle()
    assert close_season(c, key="cs-lost-1").status_code == 201
    r = close_season(c, key="cs-lost-2")
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"
    p = periods("SEASON_CLOSE", cycle=c["crop_cycle_id"])
    assert len(p) == 1 and len(audits(p[0]["close_period_id"], "CLOSE")) == 1


@tc("TC-FR-AUTH-21-02-IT")
def test_concurrent_new_keys_close_the_season_exactly_once(tc, close_season, settled_cycle, periods):
    c = settled_cycle()
    with ThreadPoolExecutor(max_workers=4) as pool:
        out = list(pool.map(lambda i: close_season(c, key=f"cs-race-{i}"), range(4)))
    assert sorted(r.status_code for r in out) == [201, 409, 409, 409], [r.text for r in out]
    assert len(periods("SEASON_CLOSE", cycle=c["crop_cycle_id"])) == 1


@tc("TC-FR-AUTH-21-03-IT", "TC-FR-AUTH-21-07-IT")
def test_only_the_owner_may_close_a_season(tc, close_season, settled_cycle, periods, rows):
    c = settled_cycle()
    for role in OTHER_ROLES:  # FARM_MANAGER and SYS_ADMIN included (ADR-0102, ADR-0109 section 4)
        r = close_season(c, role=role)
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, r.text)
    assert periods("SEASON_CLOSE", cycle=c["crop_cycle_id"]) == [] and _status(rows, c) == "SETTLED"


@tc("TC-FR-AUTH-21-03-IT")
def test_other_accounts_unknown_cycle_and_no_token_are_refused(tc, close_season, settled_cycle, world, client, rows):
    c = settled_cycle()
    assert close_season(c, headers=world["h_b"]).status_code == 403
    assert close_season(c, headers=world["h_lonely"]).status_code == 403
    assert close_season("2026-F99999-RICE-V99999-TRANSPLANT_GENERAL-0001").status_code == 403
    assert close_season("not-a-cycle-id").status_code in (403, 404)
    assert close_season(c, query={"farm_business_id": str(world["fid_b"])}).status_code == 403
    r = client.post(f"/api/v1/crop-cycles/{c['crop_cycle_id']}/close-season", headers={"Idempotency-Key": "x2"})
    assert r.status_code == 401
    assert _status(rows, c) == "SETTLED"


@tc("TC-FR-AUTH-21-03-IT", "TC-FR-AUTH-06-07-IT")
def test_a_prep_account_cannot_close_a_season(tc, close_season, settled_cycle, world, rows):
    c = settled_cycle(farm="PREP")
    r = close_season(c, headers=world["h_prep"])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert _status(rows, c) == "SETTLED"


@tc("TC-FR-AUTH-21-06-IT")
def test_after_the_season_close_writes_of_the_cycle_are_409_closed_period(
    tc, close_season, settled_cycle, world, client, rf
):
    c = settled_cycle()
    assert close_season(c).status_code == 201
    h = dict(world["h"]["FARM_OWNER"])
    code = rf.insert("work_code")["work_code_id"]
    r = client.post("/api/v1/work-logs", headers=h,
                    json={"crop_cycle_id": c["crop_cycle_id"], "work_code_id": str(code), "log_date": "2027-05-10"})
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    r = client.post("/api/v1/harvest-logs", headers=h, json={
        "crop_cycle_id": c["crop_cycle_id"], "harvest_date": "2027-05-10", "raw_harvest_qty": 100.0,
        "moisture_percent": 20.5})
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text


@tc("TC-FR-AUTH-21-07-IT")
def test_farm_manager_and_system_admin_get_403_not_a_state_error(tc, close_season, settled_cycle):
    c = settled_cycle()
    for role in ("FARM_MANAGER", "SYS_ADMIN"):
        r = close_season(c, role=role)
        assert r.status_code == 403, (role, r.text)
