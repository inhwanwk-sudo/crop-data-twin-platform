"""POST /work-logs/sync: batch, idempotent resend, conflict keeping, item-by-item handling (WO-204).

@trace FR-WORK-03, FR-WORK-04
Cases: TC-FR-WORK-03-01/02/03/08, TC-FR-WORK-04-01/02/03/07/08 (04-09 is the resolve endpoint of WO-209).
Real PostgreSQL in a throwaway schema (DDL 001 + 004..025, PD-21); no database mock.
"""
from __future__ import annotations

import threading
import uuid

import pytest
from sync_tcmark import ALLOWED, API, DENIED, field_errors, tc

TC_HAPPY = ("TC-FR-WORK-03-01-IT", "TC-FR-WORK-04-01-IT")
TC_VALID = ("TC-FR-WORK-03-02-IT", "TC-FR-WORK-04-02-IT")
TC_PERM = ("TC-FR-WORK-03-03-IT", "TC-FR-WORK-04-03-IT")


def _count(rows, cycle_id: str) -> int:
    return rows("SELECT count(*) AS n FROM work_log WHERE crop_cycle_id = %s", (cycle_id,))[0]["n"]


def _row(rows, work_log_id: str) -> dict:
    return rows("SELECT * FROM work_log WHERE work_log_id = %s", (work_log_id,))[0]


def _audit(rows, work_log_id: str) -> int:
    return rows("SELECT count(*) AS n FROM audit_log WHERE entity_type = 'work_log' AND entity_id = %s",
                (work_log_id,))[0]["n"]


# ---- happy -----------------------------------------------------------------------------------------------------------

# @trace FR-WORK-03, FR-WORK-04
@tc(*TC_HAPPY)
@pytest.mark.parametrize("role", ALLOWED)
def test_allowed_roles_sync_a_new_log(tc, role, post_sync, world, mk_cycle, assign, item, rows):
    c = mk_cycle(status="IN_PROGRESS")
    if role == "FIELD_WORKER":
        assign(c, world["users"]["FIELD_WORKER"])
    it = item(c, details="논두렁 점검", actual_qty="12.5", actual_unit="kg")
    r = post_sync([it], role=role)
    assert r.status_code == 200, r.text
    res = r.json()["results"][0]
    assert res["status"] == "SYNCED" and res["index"] == 0 and res["client_temp_id"] == it["client_temp_id"]
    assert res["sync_status"] == "SYNCED" and res["work_log"]["details"] == "논두렁 점검"
    row = _row(rows, res["work_log_id"])
    assert row["client_temp_id"] == it["client_temp_id"] and row["sync_status"] == "SYNCED"
    assert str(row["user_id"]) == str(world["users"][role]["app_user_id"])
    assert row["sync_conflict_data"] is None and row["cancelled_at"] is None
    assert r.json()["summary"] == {"total": 1, "synced": 1, "duplicate": 0, "conflict": 0, "error": 0}


# @trace FR-WORK-03
@tc("TC-FR-WORK-03-01-IT")
def test_work_log_alias_of_items_is_accepted(tc, post_sync, mk_cycle, item, rows):
    c = mk_cycle(status="IN_PROGRESS")
    r = post_sync(body={"work_log": [item(c)]})
    assert r.status_code == 200 and r.json()["results"][0]["status"] == "SYNCED", r.text
    assert _count(rows, c["crop_cycle_id"]) == 1


# ---- batch -----------------------------------------------------------------------------------------------------------

# @trace FR-WORK-03
@tc("TC-FR-WORK-03-08-IT")
def test_batch_reports_one_result_per_item_in_order(tc, post_sync, world, mk_cycle, item, rows):
    c = mk_cycle(status="IN_PROGRESS")
    a, b, d = item(c), item(c, details="두 번째"), item(c, log_date="2027-05-11")
    first = post_sync([a])
    assert first.json()["results"][0]["status"] == "SYNCED"
    r = post_sync([a, b, d, item(c, details="")])  # a = resend, the last one is invalid
    assert r.status_code == 200, r.text
    st = [x["status"] for x in r.json()["results"]]
    assert st == ["DUPLICATE", "SYNCED", "SYNCED", "ERROR"]
    assert [x["index"] for x in r.json()["results"]] == [0, 1, 2, 3]
    assert r.json()["summary"] == {"total": 4, "synced": 2, "duplicate": 1, "conflict": 0, "error": 1}
    assert _count(rows, c["crop_cycle_id"]) == 3


# @trace FR-WORK-03
@tc("TC-FR-WORK-03-08-IT")
def test_items_of_several_cycles_and_dates_in_one_batch(tc, post_sync, mk_cycle, item, rows):
    c1, c2 = mk_cycle(status="IN_PROGRESS"), mk_cycle(status="IN_PROGRESS")
    r = post_sync([item(c1), item(c2), item(c1, log_date="2027-05-12")])
    assert [x["status"] for x in r.json()["results"]] == ["SYNCED"] * 3
    assert _count(rows, c1["crop_cycle_id"]) == 2 and _count(rows, c2["crop_cycle_id"]) == 1


# ---- validation ------------------------------------------------------------------------------------------------------

# @trace FR-WORK-03, FR-WORK-04
@tc(*TC_VALID)
@pytest.mark.parametrize(
    "body",
    [
        {},  # the required work_log / items removed
        {"work_log": ""},
        {"items": ""},
        {"items": []},
        {"items": None},
        {"items": ["x"]},
        {"items": {"a": 1}},
        {"items": [1]},
        {"work_log": 5},
    ],
)
def test_envelope_violations_are_400_and_change_nothing(tc, body, post_sync, rows):
    before = rows("SELECT count(*) AS n FROM work_log")[0]["n"]
    r = post_sync(body=body)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert r.json()["field_errors"], r.text
    assert rows("SELECT count(*) AS n FROM work_log")[0]["n"] == before


# @trace FR-WORK-03, FR-WORK-04
@tc(*TC_VALID)
def test_both_names_or_unknown_top_level_key_or_too_many_items_are_400(tc, post_sync, mk_cycle, item, rows):
    c = mk_cycle(status="IN_PROGRESS")
    it = item(c)
    assert post_sync(body={"items": [it], "work_log": [it]}).status_code == 400
    assert post_sync(body={"items": [it], "other": 1}).status_code == 400
    assert post_sync([item(c) for _ in range(101)]).status_code == 400
    assert _count(rows, c["crop_cycle_id"]) == 0
    assert post_sync([item(c) for _ in range(100)]).status_code == 200


# @trace FR-WORK-03, FR-WORK-04
@tc(*TC_VALID)
def test_malformed_json_body_is_400(tc, client, world):
    r = client.post(API, content=b"{not json", headers={**world["h"]["FARM_OWNER"], "content-type": "application/json"})
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text


# @trace FR-WORK-03, FR-WORK-04
@tc(*TC_VALID)
@pytest.mark.parametrize(
    "field,value,expect",
    [
        ("client_temp_id", None, "client_temp_id"),
        ("client_temp_id", "", "client_temp_id"),
        ("client_temp_id", "x" * 129, "client_temp_id"),
        ("crop_cycle_id", None, "crop_cycle_id"),
        ("crop_cycle_id", "bad-id", "crop_cycle_id"),
        ("work_code_id", None, "work_code_id"),
        ("work_code_id", "nope", "work_code_id"),
        ("log_date", None, "log_date"),
        ("log_date", "2027-13-40", "log_date"),
        ("log_date", 20270510, "log_date"),
        ("log_date", "1999-01-01", "log_date"),
        ("actual_qty", -1, "actual_qty"),
        ("actual_qty", "abc", "actual_qty"),
        ("actual_qty", True, "actual_qty"),
        ("details", "", "details"),
        ("is_exception_work", "yes", "is_exception_work"),
        ("sync_status", "SYNCED", "sync_status"),  # server owned
        ("user_id", str(uuid.uuid4()), "user_id"),
        ("sync_conflict_data", {"a": 1}, "sync_conflict_data"),
    ],
)
def test_item_violations_are_item_errors_and_other_items_still_sync(tc, field, value, expect, post_sync, mk_cycle,
                                                                    item, rows):
    c = mk_cycle(status="IN_PROGRESS")
    bad = item(c)
    if value is None:
        bad.pop(field)
    else:
        bad[field] = value
    good = item(c, log_date="2027-05-11")
    r = post_sync([bad, good])
    assert r.status_code == 200, r.text
    first, second = r.json()["results"]
    assert first["status"] == "ERROR" and first["error"]["error_code"] == "VALIDATION_FAILED", first
    assert first["error"]["status_code"] == 400 and expect in field_errors(first["error"]), first
    assert second["status"] == "SYNCED"
    assert _count(rows, c["crop_cycle_id"]) == 1


# @trace FR-WORK-03
@tc("TC-FR-WORK-03-02-IT")
def test_business_rule_violations_are_item_errors(tc, post_sync, mk_cycle, mk_code, mk_plan, item, rows):
    c = mk_cycle(status="IN_PROGRESS")
    other = mk_cycle(status="IN_PROGRESS")
    dead = mk_code(is_active=False)
    plan_other = mk_plan(other)
    plan_cancelled = mk_plan(c, status="CANCELLED")
    cases = [
        (item(c, work_code_id=str(dead["work_code_id"])), "work_code_id"),
        (item(c, actual_qty="3"), "actual_unit"),  # quantity without unit and no plan unit
        (item(c, actual_unit="kg"), "actual_qty"),
        (item(c, work_plan_id=str(plan_other["work_plan_id"])), "work_plan_id"),
        (item(c, work_plan_id=str(uuid.uuid4())), "work_plan_id"),
        (item(c, work_plan_id=str(plan_cancelled["work_plan_id"])), None),  # 409
        (item(c, is_exception_work=True, work_plan_id=str(mk_plan(c)["work_plan_id"])), "is_exception_work"),
    ]
    r = post_sync([i for i, _ in cases])
    assert r.status_code == 200, r.text
    for (_, fld), res in zip(cases, r.json()["results"], strict=True):
        assert res["status"] == "ERROR", res
        if fld is None:
            assert res["error"]["error_code"] == "INVALID_STATE_TRANSITION" and res["error"]["status_code"] == 409
        else:
            assert res["error"]["status_code"] == 400 and fld in field_errors(res["error"]), res
    assert _count(rows, c["crop_cycle_id"]) == 0


# ---- permission ------------------------------------------------------------------------------------------------------

# @trace FR-WORK-03, FR-WORK-04
@tc(*TC_PERM)
@pytest.mark.parametrize("role", DENIED)
def test_roles_without_the_permission_are_403_and_nothing_is_written(tc, role, post_sync, mk_cycle, item, rows):
    c = mk_cycle(status="IN_PROGRESS")
    r = post_sync([item(c)], role=role)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    assert _count(rows, c["crop_cycle_id"]) == 0


# @trace FR-WORK-03, FR-WORK-04
@tc(*TC_PERM)
def test_other_account_and_unassigned_worker_and_anonymous_are_refused(tc, post_sync, world, mk_cycle, assign, item,
                                                                      rows, client):
    c = mk_cycle(status="IN_PROGRESS")
    cb = mk_cycle("B", status="IN_PROGRESS")
    # owner of farm B on a cycle of farm A: 403, nothing written
    r = post_sync([item(c)], headers=world["h_b"])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    # a farm query for the other account is 403 as well
    assert post_sync([item(c)], farm_query=str(world["fid_b"])).status_code == 403
    assert post_sync([item(cb)], farm_query=str(world["fid"])).status_code == 403
    # an unknown cycle looks the same as another account's cycle
    ghost = item(c, crop_cycle_id="2027-F99999-RICE-V99999-TRANSPLANT_GENERAL-0001")
    assert post_sync([ghost]).status_code == 403
    # FIELD_WORKER without assignment (also with a revoked one)
    assert post_sync([item(c)], role="FIELD_WORKER").status_code == 403
    assign(c, world["users"]["FIELD_WORKER"], revoked=True)
    assert post_sync([item(c)], role="FIELD_WORKER").status_code == 403
    # a user without any membership
    assert post_sync([item(c)], headers=world["h_lonely"]).status_code == 403
    # no token
    anon = client.post(API, json={"items": [item(c)]})
    assert anon.status_code == 401
    assert _count(rows, c["crop_cycle_id"]) == 0 and _count(rows, cb["crop_cycle_id"]) == 0


# @trace FR-WORK-03
@tc("TC-FR-WORK-03-03-IT")
def test_some_items_outside_the_scope_are_item_403_and_the_rest_is_processed(tc, post_sync, world, mk_cycle, item,
                                                                            rows):
    c = mk_cycle(status="IN_PROGRESS")
    cb = mk_cycle("B", status="IN_PROGRESS")
    r = post_sync([item(cb), item(c)], headers=world["h_b"])  # farm B owner: first item is theirs, second is not
    assert r.status_code == 200, r.text
    first, second = r.json()["results"]
    assert first["status"] == "SYNCED"
    assert second["status"] == "ERROR" and second["error"]["status_code"] == 403
    assert second["error"]["error_code"] == "PERMISSION_DENIED"
    assert _count(rows, c["crop_cycle_id"]) == 0 and _count(rows, cb["crop_cycle_id"]) == 1


# @trace FR-WORK-03
@tc("TC-FR-WORK-03-03-IT")
def test_assigned_worker_may_sync_only_the_assigned_cycle(tc, post_sync, world, mk_cycle, assign, item, rows):
    mine, theirs = mk_cycle(status="IN_PROGRESS"), mk_cycle(status="IN_PROGRESS")
    assign(mine, world["users"]["FIELD_WORKER"])
    r = post_sync([item(mine), item(theirs)], role="FIELD_WORKER")
    assert r.status_code == 200, r.text
    assert [x["status"] for x in r.json()["results"]] == ["SYNCED", "ERROR"]
    assert r.json()["results"][1]["error"]["status_code"] == 403
    assert _count(rows, theirs["crop_cycle_id"]) == 0


# ---- idempotency -----------------------------------------------------------------------------------------------------

# @trace FR-WORK-04
@tc("TC-FR-WORK-04-07-IT")
def test_second_send_of_the_same_key_is_a_duplicate_without_a_new_row(tc, post_sync, mk_cycle, item, rows):
    c = mk_cycle(status="IN_PROGRESS")
    it = item(c, details="처음", actual_qty="5", actual_unit="kg")
    one = post_sync([it]).json()["results"][0]
    two = post_sync([it]).json()["results"][0]
    assert one["status"] == "SYNCED" and two["status"] == "DUPLICATE"
    assert two["work_log_id"] == one["work_log_id"] and two["work_log"]["details"] == "처음"
    assert _count(rows, c["crop_cycle_id"]) == 1
    assert _audit(rows, one["work_log_id"]) == 1  # a replay writes nothing


# @trace FR-WORK-04
@tc("TC-FR-WORK-04-07-IT")
def test_same_key_twice_in_one_batch_and_replayed_batch(tc, post_sync, mk_cycle, item, rows):
    c = mk_cycle(status="IN_PROGRESS")
    it = item(c)
    r = post_sync([it, dict(it)]).json()
    assert [x["status"] for x in r["results"]] == ["SYNCED", "DUPLICATE"]
    assert r["results"][0]["work_log_id"] == r["results"][1]["work_log_id"]
    again = post_sync([it, dict(it)]).json()
    assert [x["status"] for x in again["results"]] == ["DUPLICATE", "DUPLICATE"]
    assert _count(rows, c["crop_cycle_id"]) == 1


# @trace FR-WORK-04
@tc("TC-FR-WORK-04-07-IT")
def test_every_part_of_the_key_makes_a_separate_entry(tc, post_sync, world, mk_cycle, mk_code, item, rows):
    c1, c2 = mk_cycle(status="IN_PROGRESS"), mk_cycle(status="IN_PROGRESS")
    code = str(mk_code()["work_code_id"])
    tid = str(uuid.uuid4())
    base = {"work_code_id": code, "client_temp_id": tid}
    variants = [
        item(c1, **base),
        item(c1, **base, log_date="2027-05-11"),  # other work date
        item(c1, **{**base, "work_code_id": str(mk_code()["work_code_id"])}),  # other work type
        item(c2, **base),  # other cycle
        item(c1, **{**base, "client_temp_id": str(uuid.uuid4())}),  # other temporary id (same content)
    ]
    r = post_sync(variants).json()
    assert [x["status"] for x in r["results"]] == ["SYNCED"] * 5
    other_user = post_sync([variants[0]], role="FARM_MANAGER").json()["results"][0]  # other user, same temp id
    assert other_user["status"] == "SYNCED"
    assert len({x["work_log_id"] for x in r["results"]} | {other_user["work_log_id"]}) == 6


# @trace FR-WORK-04
@tc("TC-FR-WORK-04-07-IT")
def test_cancelled_log_keeps_its_key_and_the_resend_returns_the_first_result(tc, post_sync, mk_cycle, item, rows):
    c = mk_cycle(status="IN_PROGRESS")
    it = item(c)
    one = post_sync([it]).json()["results"][0]
    rows("UPDATE work_log SET cancelled_at = now(), cancel_reason = 't' WHERE work_log_id = %s", (one["work_log_id"],))
    two = post_sync([it]).json()["results"][0]
    assert two["status"] == "DUPLICATE" and two["work_log_id"] == one["work_log_id"]
    assert two["work_log"]["cancelled_at"] is not None
    assert _count(rows, c["crop_cycle_id"]) == 1


# @trace FR-WORK-04
@tc("TC-FR-WORK-04-07-IT")
def test_concurrent_sends_of_the_same_batch_make_no_duplicate_row(tc, client, world, mk_cycle, item, rows):
    """Race: 8 threads send the same batch at once; every key ends up with exactly one row."""
    c = mk_cycle(status="IN_PROGRESS")
    batch = [item(c, log_date=f"2027-05-{d:02d}") for d in range(1, 6)]
    barrier = threading.Barrier(8)
    out: list = []

    def run() -> None:
        barrier.wait()
        out.append(client.post(API, json={"items": batch}, headers=world["h"]["FARM_OWNER"]))

    threads = [threading.Thread(target=run) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert [r.status_code for r in out] == [200] * 8, [r.text for r in out if r.status_code != 200]
    assert _count(rows, c["crop_cycle_id"]) == 5
    statuses = [x["status"] for r in out for x in r.json()["results"]]
    assert statuses.count("SYNCED") == 5 and statuses.count("DUPLICATE") == 35 and "ERROR" not in statuses
    for i, it in enumerate(batch):  # every thread got the same server id for the same key
        assert len({r.json()["results"][i]["work_log_id"] for r in out}) == 1


# @trace FR-WORK-04
@tc("TC-FR-WORK-04-07-IT")
def test_concurrent_batches_in_opposite_order_do_not_deadlock(tc, client, world, mk_cycle, item, rows):
    c = mk_cycle(status="IN_PROGRESS")
    batch = [item(c, log_date=f"2027-06-{d:02d}") for d in range(1, 7)]
    barrier = threading.Barrier(2)
    out: dict = {}

    def run(name: str, items: list) -> None:
        barrier.wait()
        out[name] = client.post(API, json={"items": items}, headers=world["h"]["FARM_OWNER"])

    ta = threading.Thread(target=run, args=("a", batch))
    tb = threading.Thread(target=run, args=("b", list(reversed(batch))))
    ta.start()
    tb.start()
    ta.join(60)
    tb.join(60)
    assert out["a"].status_code == 200 and out["b"].status_code == 200, (out["a"].text, out["b"].text)
    assert _count(rows, c["crop_cycle_id"]) == 6
    assert "ERROR" not in [x["status"] for r in out.values() for x in r.json()["results"]]


# @trace FR-WORK-04
@tc("TC-FR-WORK-04-07-IT")
def test_service_level_race_with_two_connections(tc, engine, world, mk_cycle, mk_code, rows):
    """Two connections run ``sync_items`` for the same key at once (no HTTP layer in between)."""
    from app.core.permissions import authorize
    from app.modules.work_log_sync import sync_items

    c = mk_cycle(status="IN_PROGRESS")
    owner = world["users"]["FARM_OWNER"]
    raw = {"crop_cycle_id": c["crop_cycle_id"], "work_code_id": str(mk_code()["work_code_id"]),
           "log_date": "2027-07-01", "client_temp_id": "race-1"}
    barrier = threading.Barrier(6)
    res: list = []

    def run() -> None:
        with engine.connect() as conn:
            ctx = authorize(conn, uuid.UUID(str(owner["app_user_id"])), "WORK_LOG_CREATE", uuid.UUID(str(world["fid"])))
            barrier.wait()
            res.append(sync_items(conn, ctx, [dict(raw)])[0])

    ts = [threading.Thread(target=run) for _ in range(6)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert sorted(r["status"] for r in res) == ["DUPLICATE"] * 5 + ["SYNCED"]
    assert _count(rows, c["crop_cycle_id"]) == 1


# ---- conflict --------------------------------------------------------------------------------------------------------

def _synced(post_sync, it: dict) -> dict:
    res = post_sync([it]).json()["results"][0]
    assert res["status"] == "SYNCED", res
    return res


# @trace FR-WORK-04
@tc("TC-FR-WORK-04-08-IT")
def test_log_changed_on_the_server_first_keeps_both_sides_and_is_not_overwritten(tc, post_sync, mk_cycle, item, rows):
    """ADR-0148: SYNC_FAILED + sync_conflict_data {field: {local, server}}. (The case text names the state 'CONFLICT';
    the DDL CHECK and the API spec allow only SYNC_FAILED - see RESULT-WO-204 section 5.)"""
    c = mk_cycle(status="IN_PROGRESS")
    it = item(c, details="처음 값", actual_qty="8", actual_unit="kg", category="방제")
    one = _synced(post_sync, it)
    rows("""UPDATE work_log SET details = '서버에서 고친 값', actual_qty = 7.5, updated_at = now() + interval '1 minute'
             WHERE work_log_id = %s""", (one["work_log_id"],))
    audit_before = _audit(rows, one["work_log_id"])
    r = post_sync([it])  # the offline copy (still the first values) comes in again
    res = r.json()["results"][0]
    assert r.status_code == 200 and res["status"] == "CONFLICT", r.text
    assert res["work_log_id"] == one["work_log_id"] and res["sync_status"] == "SYNC_FAILED"
    assert sorted(res["conflict_fields"]) == ["actual_qty", "details"]
    data = res["sync_conflict_data"]
    assert data["details"] == {"local": "처음 값", "server": "서버에서 고친 값"}
    assert float(data["actual_qty"]["local"]) == 8 and float(data["actual_qty"]["server"]) == 7.5
    assert "category" not in data and "actual_unit" not in data  # only the fields that differ
    row = _row(rows, one["work_log_id"])
    assert row["sync_status"] == "SYNC_FAILED" and row["details"] == "서버에서 고친 값"  # no overwrite
    assert float(row["actual_qty"]) == 7.5
    assert row["sync_conflict_data"]["details"] == {"local": "처음 값", "server": "서버에서 고친 값"}
    assert _count(rows, c["crop_cycle_id"]) == 1
    assert _audit(rows, one["work_log_id"]) == audit_before + 1  # the state change is audited
    assert r.json()["summary"]["conflict"] == 1


# @trace FR-WORK-04
@tc("TC-FR-WORK-04-08-IT")
def test_resend_of_a_conflict_is_stable_and_a_new_local_value_replaces_the_stored_one(tc, post_sync, mk_cycle, item,
                                                                                    rows):
    c = mk_cycle(status="IN_PROGRESS")
    it = item(c, details="로컬 A")
    one = _synced(post_sync, it)
    rows("UPDATE work_log SET details = '서버 B' WHERE work_log_id = %s", (one["work_log_id"],))
    assert post_sync([it]).json()["results"][0]["status"] == "CONFLICT"
    n = _audit(rows, one["work_log_id"])
    again = post_sync([it]).json()["results"][0]
    assert again["status"] == "CONFLICT" and again["sync_conflict_data"]["details"]["local"] == "로컬 A"
    assert _audit(rows, one["work_log_id"]) == n  # same conflict: nothing new written
    newer = post_sync([{**it, "details": "로컬 C"}]).json()["results"][0]
    assert newer["status"] == "CONFLICT" and newer["sync_conflict_data"]["details"] == {"local": "로컬 C",
                                                                                         "server": "서버 B"}
    assert _row(rows, one["work_log_id"])["details"] == "서버 B"


# @trace FR-WORK-04
@tc("TC-FR-WORK-04-08-IT")
def test_same_key_with_other_content_is_a_conflict_even_if_the_server_did_not_change(tc, post_sync, mk_cycle, item,
                                                                                    rows):
    """Conservative reading: an edited offline copy is never applied silently (no last-write-wins)."""
    c = mk_cycle(status="IN_PROGRESS")
    it = item(c, details="원본")
    one = _synced(post_sync, it)
    res = post_sync([{**it, "details": "수정본", "extra_data": {"k": 1}}]).json()["results"][0]
    assert res["status"] == "CONFLICT" and sorted(res["conflict_fields"]) == ["details", "extra_data"]
    assert _row(rows, one["work_log_id"])["details"] == "원본"


# @trace FR-WORK-04
@tc("TC-FR-WORK-04-08-IT")
def test_cancelled_log_with_other_content_is_a_conflict_with_the_data_kept(tc, post_sync, mk_cycle, item, rows):
    c = mk_cycle(status="IN_PROGRESS")
    it = item(c, details="처음")
    one = _synced(post_sync, it)
    rows("UPDATE work_log SET cancelled_at = now(), cancel_reason = 't' WHERE work_log_id = %s", (one["work_log_id"],))
    res = post_sync([{**it, "details": "오프라인 수정"}]).json()["results"][0]
    assert res["status"] == "CONFLICT" and res["sync_conflict_data"]["details"]["local"] == "오프라인 수정"
    row = _row(rows, one["work_log_id"])
    assert row["cancelled_at"] is not None and row["sync_status"] == "SYNC_FAILED"
    assert _count(rows, c["crop_cycle_id"]) == 1


# @trace FR-WORK-04
@tc("TC-FR-WORK-04-08-IT")
def test_conflict_shows_in_the_review_queue_list(tc, post_sync, client, world, mk_cycle, item):
    c = mk_cycle(status="IN_PROGRESS")
    it = item(c, details="로컬")
    one = _synced(post_sync, it)
    post_sync([{**it, "details": "다른 값"}])
    r = client.get("/api/v1/work-logs", params={"crop_cycle_id": c["crop_cycle_id"], "sync_status": "SYNC_FAILED"},
                   headers=world["h"]["FARM_MANAGER"])
    assert r.status_code == 200, r.text
    items = r.json()["items"]
    assert [i["work_log_id"] for i in items] == [one["work_log_id"]]
    assert items[0]["sync_conflict_data"]["details"] == {"local": "다른 값", "server": "로컬"}


# @trace FR-WORK-04
@tc("TC-FR-WORK-04-08-IT")
def test_validation_failure_is_not_a_value_conflict(tc, post_sync, mk_cycle, item, rows):
    c = mk_cycle(status="IN_PROGRESS")
    it = item(c, details="x")
    one = _synced(post_sync, it)
    bad = post_sync([{**it, "actual_qty": -5}]).json()["results"][0]
    assert bad["status"] == "ERROR" and bad["error"]["status_code"] == 400
    row = _row(rows, one["work_log_id"])
    assert row["sync_status"] == "SYNCED" and row["sync_conflict_data"] is None


# ---- closed period ---------------------------------------------------------------------------------------------------

# @trace FR-WORK-03, FR-WORK-04
@tc("TC-FR-WORK-03-08-IT")
def test_closed_month_items_are_409_with_guidance_and_the_rest_is_synced(tc, post_sync, world, rf, mk_cycle, item,
                                                                         rows):
    c = mk_cycle(status="IN_PROGRESS")
    cp = rf.insert("close_period", farm_business_id=world["fid"], close_type="MONTHLY_CLOSE",
                   period_year_month="2027-05")
    r = post_sync([item(c, log_date="2027-05-31"), item(c, log_date="2027-06-01"), item(c, log_date="2027-04-30")])
    assert r.status_code == 200, r.text
    first, second, third = r.json()["results"]
    assert first["status"] == "ERROR" and first["error"]["error_code"] == "CLOSED_PERIOD"
    assert first["error"]["status_code"] == 409 and "재오픈" in first["error"]["message"]
    assert second["status"] == "SYNCED" and third["status"] == "SYNCED"
    assert _count(rows, c["crop_cycle_id"]) == 2
    rows("UPDATE close_period SET is_active = FALSE WHERE close_period_id = %s", (cp["close_period_id"],))
    assert post_sync([item(c, log_date="2027-05-31")]).json()["results"][0]["status"] == "SYNCED"  # reopened


# @trace FR-WORK-03
@tc("TC-FR-WORK-03-08-IT")
def test_season_close_item_is_409_closed_period(tc, post_sync, world, rf, mk_cycle, item, rows):
    c = mk_cycle(status="IN_PROGRESS")
    rf.insert("close_period", farm_business_id=world["fid"], crop_cycle_id=c["crop_cycle_id"],
              close_type="SEASON_CLOSE")
    res = post_sync([item(c)]).json()["results"][0]
    assert res["status"] == "ERROR" and res["error"]["error_code"] == "CLOSED_PERIOD"
    assert _count(rows, c["crop_cycle_id"]) == 0


# @trace FR-WORK-04
@tc("TC-FR-WORK-04-07-IT", "TC-FR-WORK-04-08-IT")
def test_resend_into_a_closed_month_is_read_only(tc, post_sync, world, rf, mk_cycle, item, rows):
    c = mk_cycle(status="IN_PROGRESS")
    month = "2028-01" if tc.endswith("07-IT") else "2028-02"  # the farm is shared: one month per parametrised run
    it = item(c, log_date=month + "-15", details="원본")
    one = _synced(post_sync, it)
    rf.insert("close_period", farm_business_id=world["fid"], close_type="MONTHLY_CLOSE", period_year_month=month)
    dup = post_sync([it]).json()["results"][0]  # an identical replay writes nothing, so it is still fine
    assert dup["status"] == "DUPLICATE" and dup["work_log_id"] == one["work_log_id"]
    res = post_sync([{**it, "details": "다른 값"}]).json()["results"][0]  # a conflict mark would be a write
    assert res["status"] == "ERROR" and res["error"]["error_code"] == "CLOSED_PERIOD"
    row = _row(rows, one["work_log_id"])
    assert row["sync_status"] == "SYNCED" and row["sync_conflict_data"] is None and row["details"] == "원본"


# ---- side effects of a created log (same as POST /work-logs) -----------------------------------------------------------

# @trace FR-WORK-03
@tc("TC-FR-WORK-03-01-IT")
def test_first_synced_log_starts_the_cycle_and_complete_plan_completes_the_plan(tc, post_sync, mk_cycle, mk_plan,
                                                                               item, rows):
    c = mk_cycle(status="PLANNED")
    p = mk_plan(c, target_unit="kg")
    res = post_sync([item(c, work_plan_id=str(p["work_plan_id"]), complete_plan=True, actual_qty="3")]).json()[
        "results"][0]
    assert res["status"] == "SYNCED", res
    assert res["work_log"]["actual_unit"] == p["target_unit"]
    assert rows("SELECT status FROM crop_cycle WHERE crop_cycle_id = %s", (c["crop_cycle_id"],))[0]["status"] == \
        "IN_PROGRESS"
    assert rows("SELECT status FROM work_plan WHERE work_plan_id = %s", (p["work_plan_id"],))[0]["status"] == \
        "COMPLETED"


# @trace FR-WORK-03
@tc("TC-FR-WORK-03-02-IT")
@pytest.mark.parametrize("status", ["CLOSED", "CANCELLED", "FAILED"])
def test_cycle_that_takes_no_new_logs_is_an_item_409(tc, status, post_sync, mk_cycle, item, rows):
    c = mk_cycle(status=status)
    res = post_sync([item(c)]).json()["results"][0]
    assert res["status"] == "ERROR" and res["error"]["error_code"] == "INVALID_STATE_TRANSITION"
    assert _count(rows, c["crop_cycle_id"]) == 0


# @trace FR-WORK-03
@tc("TC-FR-WORK-03-01-IT")
def test_synced_log_is_audited_like_a_normal_create(tc, post_sync, mk_cycle, item, rows):
    c = mk_cycle(status="IN_PROGRESS")
    res = _synced(post_sync, item(c))
    a = rows("SELECT action_type, performed_by FROM audit_log WHERE entity_type = 'work_log' AND entity_id = %s",
             (res["work_log_id"],))
    assert [x["action_type"] for x in a] == ["CREATE"]


# @trace FR-WORK-03
@tc("TC-FR-WORK-03-01-IT")
def test_field_worker_response_hides_money_fields(tc, post_sync, world, mk_cycle, assign, item):
    c = mk_cycle(status="IN_PROGRESS")
    assign(c, world["users"]["FIELD_WORKER"])
    body = post_sync([item(c)], role="FIELD_WORKER").json()
    assert "expected_cost_amount" not in str(body)


# @trace FR-WORK-03
@tc("TC-FR-WORK-03-01-IT")
def test_public_function_is_declared(tc):
    from app.modules import work_log_sync

    assert "sync_items" in work_log_sync.__all__ and callable(work_log_sync.sync_items)


# ---- scope of the offline sync (ADR-0065) ----------------------------------------------------------------------------

# @trace FR-WORK-03
@tc("TC-FR-WORK-03-01-IT")
def test_no_sync_path_exists_for_other_records(tc, client, world):
    """ADR-0065: only the work log is synced offline; there is no sync route for harvest, cost and so on."""
    for path in ("harvests/sync", "cost-logs/sync", "growth-observations/sync", "work-logs/sync/photos"):
        r = client.post("/api/v1/" + path, json={"items": []}, headers=world["h"]["FARM_OWNER"])
        assert r.status_code in (404, 405), (path, r.status_code)
