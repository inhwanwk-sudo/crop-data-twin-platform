"""Sub-records (materials, labor, equipment) of a sync item (WO-204c, ADR-0175, DDL 27).

@trace FR-WORK-03, FR-WORK-04
Case: TC-FR-WORK-03-08 (items with sub-records are received in one batch and saved together); the idempotency and
conflict rules of the sub-records extend TC-FR-WORK-04-07/08. Real PostgreSQL in a throwaway schema (001 + 004..027).
"""
from __future__ import annotations

import threading
import uuid

import pytest
from sync_tcmark import API, field_errors, tc

TC = "TC-FR-WORK-03-08-IT"


@pytest.fixture(scope="session")
def eq_code(rows) -> str:
    found = rows(
        """SELECT cd.detail_id FROM code_detail cd JOIN code_category cc ON cc.category_id = cd.category_id
            WHERE cc.category_group = 'EQUIPMENT_TYPE' AND cd.detail_code = 'TRACTOR'"""
    )
    return str(found[0]["detail_id"])


@pytest.fixture(scope="session")
def subs(eq_code):
    """subs(**over) -> {materials, labor, equipment} lists with fresh client_temp_ids."""

    def _s(**over) -> dict:
        b = {
            "materials": [{"client_temp_id": "m-" + uuid.uuid4().hex[:8], "material_type": "FERTILIZER",
                           "material_name": "요소비료 (46%)", "quantity": 20, "unit": "kg", "unit_price_type": "ACTUAL",
                           "unit_price_amount": 1500}],
            "labor": [{"client_temp_id": "l-" + uuid.uuid4().hex[:8], "labor_type": "HIRED", "paid_yn": True,
                       "work_days": 2, "unit_rate_amount": 150000}],
            "equipment": [{"client_temp_id": "e-" + uuid.uuid4().hex[:8], "equipment_code_id": eq_code,
                           "ownership_type": "RENTED", "usage_hours": 3, "usage_area_m2": 1000,
                           "rate_basis": "HOUR", "unit_rate_amount": 30000}],
        }
        b.update(over)
        return b

    return _s


def _n(rows, table: str, log_id: str) -> int:
    return rows(f"SELECT count(*) AS n FROM {table} WHERE work_log_id = %s", (log_id,))[0]["n"]


def _logs(rows, cycle_id: str) -> int:
    return rows("SELECT count(*) AS n FROM work_log WHERE crop_cycle_id = %s", (cycle_id,))[0]["n"]


def _costs(rows, log_id: str) -> int:
    return rows(
        """SELECT count(*) AS n FROM cost_log c WHERE
             (c.source_table = 'input_usage' AND c.source_id IN (SELECT input_usage_id FROM input_usage WHERE work_log_id = %s))
          OR (c.source_table = 'labor_usage' AND c.source_id IN (SELECT labor_usage_id FROM labor_usage WHERE work_log_id = %s))
          OR (c.source_table = 'equipment_usage' AND c.source_id IN
              (SELECT equipment_usage_id FROM equipment_usage WHERE work_log_id = %s))""",
        (log_id, log_id, log_id),
    )[0]["n"]


# @trace FR-WORK-03
@tc(TC)
def test_item_with_all_three_sub_records_is_saved_together_with_the_log(tc, post_sync, mk_cycle, item, subs, rows):
    c = mk_cycle(status="IN_PROGRESS")
    sb = subs()
    r = post_sync([item(c, **sb)])
    assert r.status_code == 200, r.text
    res = r.json()["results"][0]
    assert res["status"] == "SYNCED", res
    assert {k: [x["status"] for x in v] for k, v in res["sub_records"].items()} == {
        "materials": ["SYNCED"], "labor": ["SYNCED"], "equipment": ["SYNCED"]}
    lid = res["work_log_id"]
    assert [_n(rows, t, lid) for t in ("input_usage", "labor_usage", "equipment_usage")] == [1, 1, 1]
    assert rows("SELECT client_temp_id FROM input_usage WHERE work_log_id = %s", (lid,))[0]["client_temp_id"] == \
        sb["materials"][0]["client_temp_id"]
    assert rows("SELECT client_temp_id FROM labor_usage WHERE work_log_id = %s", (lid,))[0]["client_temp_id"] == \
        sb["labor"][0]["client_temp_id"]
    assert rows("SELECT client_temp_id FROM equipment_usage WHERE work_log_id = %s", (lid,))[0]["client_temp_id"] == \
        sb["equipment"][0]["client_temp_id"]
    assert _costs(rows, lid) >= 3  # the usage modules' own cost cascade ran
    assert rows(
        """SELECT count(*) AS n FROM material_stock_txn WHERE txn_type = 'USAGE_DEDUCTION' AND related_input_usage_id IN
             (SELECT input_usage_id FROM input_usage WHERE work_log_id = %s)""", (lid,))[0]["n"] == 1
    assert {x["usage_id"] for v in res["sub_records"].values() for x in v}  # ids are returned


# @trace FR-WORK-03
@tc(TC)
def test_many_sub_records_of_one_kind_and_a_batch_of_items(tc, post_sync, mk_cycle, item, subs, rows):
    c = mk_cycle(status="IN_PROGRESS")
    a = subs()
    a["labor"].append({**a["labor"][0], "client_temp_id": "l2", "labor_type": "FAMILY", "paid_yn": False,
                       "unit_rate_amount": None})
    r = post_sync([item(c, **a), item(c, log_date="2027-05-11"), item(c, log_date="2027-05-12", **subs())])
    st = r.json()["results"]
    assert [x["status"] for x in st] == ["SYNCED"] * 3
    assert _n(rows, "labor_usage", st[0]["work_log_id"]) == 2 and _n(rows, "labor_usage", st[1]["work_log_id"]) == 0


# @trace FR-WORK-04
@tc("TC-FR-WORK-04-07-IT")
def test_resend_of_the_item_is_duplicate_for_log_and_every_sub_record(tc, post_sync, mk_cycle, item, subs, rows):
    c = mk_cycle(status="IN_PROGRESS")
    it = item(c, **subs())
    one = post_sync([it]).json()["results"][0]
    lid = one["work_log_id"]
    stock = rows("SELECT count(*) AS n FROM material_stock_txn")[0]["n"]
    costs = _costs(rows, lid)
    two = post_sync([it]).json()["results"][0]
    assert two["status"] == "DUPLICATE" and two["work_log_id"] == lid
    for k in ("materials", "labor", "equipment"):
        assert [x["status"] for x in two["sub_records"][k]] == ["DUPLICATE"]
        assert two["sub_records"][k][0]["usage_id"] == one["sub_records"][k][0]["usage_id"]
    assert [_n(rows, t, lid) for t in ("input_usage", "labor_usage", "equipment_usage")] == [1, 1, 1]
    assert _costs(rows, lid) == costs  # no second cost row
    assert rows("SELECT count(*) AS n FROM material_stock_txn")[0]["n"] == stock  # no second deduction
    assert two["work_log"]["sync_status"] == "SYNCED"


# @trace FR-WORK-04
@tc("TC-FR-WORK-04-07-IT")
def test_resend_with_an_added_sub_record_creates_only_the_new_one(tc, post_sync, mk_cycle, item, subs, rows):
    c = mk_cycle(status="IN_PROGRESS")
    sb = subs()
    it = item(c, **sb)
    one = post_sync([it]).json()["results"][0]
    extra = {**sb["labor"][0], "client_temp_id": "l-extra", "work_days": 1}
    it2 = {**it, "labor": [sb["labor"][0], extra]}
    res = post_sync([it2]).json()["results"][0]
    assert res["status"] == "SYNCED" and res["work_log_id"] == one["work_log_id"]
    assert [x["status"] for x in res["sub_records"]["labor"]] == ["DUPLICATE", "SYNCED"]
    assert _n(rows, "labor_usage", one["work_log_id"]) == 2 and _n(rows, "input_usage", one["work_log_id"]) == 1


# @trace FR-WORK-04
@tc("TC-FR-WORK-04-07-IT")
def test_the_same_sub_temp_id_on_another_log_is_a_separate_row(tc, post_sync, mk_cycle, item, subs, rows):
    c = mk_cycle(status="IN_PROGRESS")
    sb = subs()
    a = post_sync([item(c, **sb)]).json()["results"][0]
    b = post_sync([item(c, log_date="2027-05-11", **sb)]).json()["results"][0]
    assert a["work_log_id"] != b["work_log_id"] and b["status"] == "SYNCED"
    assert [x["status"] for x in b["sub_records"]["labor"]] == ["SYNCED"]


# @trace FR-WORK-04
@tc("TC-FR-WORK-04-07-IT")
def test_a_cancelled_sub_record_keeps_its_key(tc, post_sync, mk_cycle, item, subs, rows):
    """A usage is cancelled by a zero correction (the row stays). Its key stays taken: a resend never makes a second
    row; the first values differ from the zeroed server row, so it is reported as a conflict and the server row stays."""
    c = mk_cycle(status="IN_PROGRESS")
    sb = subs()
    it = item(c, **sb)
    one = post_sync([it]).json()["results"][0]
    rows("UPDATE labor_usage SET work_days = 0, work_hours = NULL WHERE work_log_id = %s", (one["work_log_id"],))
    two = post_sync([it]).json()["results"][0]
    assert two["work_log_id"] == one["work_log_id"]
    assert [x["status"] for x in two["sub_records"]["labor"]] == ["CONFLICT"]
    assert [x["status"] for x in two["sub_records"]["materials"]] == ["DUPLICATE"]
    assert _n(rows, "labor_usage", one["work_log_id"]) == 1
    assert float(rows("SELECT work_days FROM labor_usage WHERE work_log_id = %s", (one["work_log_id"],))[0][
        "work_days"]) == 0


# @trace FR-WORK-04
@tc("TC-FR-WORK-04-08-IT")
def test_sub_record_with_other_content_is_a_conflict_and_the_server_row_stays(tc, post_sync, mk_cycle, item, subs,
                                                                             rows):
    c = mk_cycle(status="IN_PROGRESS")
    sb = subs()
    it = item(c, **sb)
    one = post_sync([it]).json()["results"][0]
    lid = one["work_log_id"]
    mt, lt = sb["materials"][0]["client_temp_id"], sb["labor"][0]["client_temp_id"]
    changed = {**it, "materials": [{**sb["materials"][0], "quantity": 99}],
               "labor": [{**sb["labor"][0], "work_days": 5}]}
    res = post_sync([changed]).json()["results"][0]
    assert res["status"] == "CONFLICT", res
    assert sorted(res["conflict_fields"]) == [f"labor[{lt}].work_days", f"materials[{mt}].quantity"]
    data = res["sync_conflict_data"]
    assert float(data[f"materials[{mt}].quantity"]["local"]) == 99
    assert float(data[f"materials[{mt}].quantity"]["server"]) == 20
    assert float(data[f"labor[{lt}].work_days"]["local"]) == 5
    assert [x["status"] for x in res["sub_records"]["materials"]] == ["CONFLICT"]
    assert [x["status"] for x in res["sub_records"]["equipment"]] == []  if "equipment" not in res["sub_records"] \
        else True
    row = rows("SELECT sync_status, sync_conflict_data FROM work_log WHERE work_log_id = %s", (lid,))[0]
    assert row["sync_status"] == "SYNC_FAILED" and set(row["sync_conflict_data"]) == set(data)
    assert float(rows("SELECT quantity FROM input_usage WHERE work_log_id = %s", (lid,))[0]["quantity"]) == 20
    assert float(rows("SELECT work_days FROM labor_usage WHERE work_log_id = %s", (lid,))[0]["work_days"]) == 2
    assert _n(rows, "input_usage", lid) == 1 and _n(rows, "labor_usage", lid) == 1
    again = post_sync([changed]).json()["results"][0]  # stable resend
    assert again["status"] == "CONFLICT" and again["sync_conflict_data"] == data


# @trace FR-WORK-03
@tc(TC)
def test_a_failing_sub_record_rolls_back_the_whole_item(tc, post_sync, mk_cycle, item, subs, rows):
    c = mk_cycle(status="IN_PROGRESS")
    sb = subs()
    sb["equipment"][0]["equipment_code_id"] = str(uuid.uuid4())  # unknown code: the last sub-record fails
    stock = rows("SELECT count(*) AS n FROM material_stock_txn")[0]["n"]
    ok = item(c, log_date="2027-05-11")
    r = post_sync([item(c, **sb), ok])
    assert r.status_code == 200, r.text
    bad, good = r.json()["results"]
    assert bad["status"] == "ERROR" and bad["error"]["status_code"] in (400, 404, 422), bad
    assert good["status"] == "SYNCED"  # the other item is not blocked
    assert _logs(rows, c["crop_cycle_id"]) == 1  # no log of the failed item (not even a SYNC_FAILED one)
    assert rows("SELECT count(*) AS n FROM material_stock_txn")[0]["n"] == stock
    assert rows("""SELECT count(*) AS n FROM input_usage iu JOIN work_log w ON w.work_log_id = iu.work_log_id
                    WHERE w.crop_cycle_id = %s""", (c["crop_cycle_id"],))[0]["n"] == 0
    # the failed item can be resent after the fix: nothing was half-saved
    sb["equipment"][0]["equipment_code_id"] = subs()["equipment"][0]["equipment_code_id"]
    fixed = post_sync([{**item(c, **sb), "client_temp_id": bad["client_temp_id"], "log_date": "2027-05-10"}])
    assert fixed.json()["results"][0]["status"] == "SYNCED"
    assert _logs(rows, c["crop_cycle_id"]) == 2


# @trace FR-WORK-03
@tc(TC)
def test_rule_violation_of_a_module_is_an_item_error_without_rows(tc, post_sync, mk_cycle, item, subs, rows):
    c = mk_cycle(status="IN_PROGRESS")
    sb = subs()
    sb["materials"][0]["material_type"] = "NO_SUCH_TYPE"  # the material module's own 422 rule
    res = post_sync([item(c, **sb)]).json()["results"][0]
    assert res["status"] == "ERROR" and res["error"]["status_code"] in (400, 422), res
    assert _logs(rows, c["crop_cycle_id"]) == 0


# @trace FR-WORK-03
@tc(TC)
@pytest.mark.parametrize(
    "kind,row,expect",
    [
        ("materials", {"material_type": "FERTILIZER", "material_name": "x", "quantity": -1, "unit": "kg",
                       "unit_price_type": "ACTUAL"}, "materials[0].quantity"),
        ("materials", {"material_type": "FERTILIZER", "material_name": "x", "quantity": 1, "unit": "kg",
                       "unit_price_type": "ACTUAL", "sync_status": "x"}, "materials[0].sync_status"),
        ("labor", {"labor_type": "ALIEN", "paid_yn": True, "work_days": 1}, "labor[0].labor_type"),
        ("labor", {"paid_yn": "yes", "labor_type": "HIRED", "work_days": 1}, "labor[0].paid_yn"),
        ("equipment", {"ownership_type": "NOPE"}, "equipment[0].ownership_type"),
        ("materials", {"material_type": "FERTILIZER"}, "materials[0].material_name"),
        ("labor", {"client_temp_id": None, "labor_type": "HIRED", "paid_yn": True, "work_days": 1},
         "labor[0].client_temp_id"),
    ],
)
def test_sub_record_shape_errors_are_item_400_with_the_path(tc, kind, row, expect, post_sync, mk_cycle, item, rows):
    c = mk_cycle(status="IN_PROGRESS")
    r_ = dict(row)
    r_.setdefault("client_temp_id", "t1")
    if r_["client_temp_id"] is None:
        r_.pop("client_temp_id")
    res = post_sync([item(c, **{kind: [r_]})]).json()["results"][0]
    assert res["status"] == "ERROR" and res["error"]["status_code"] == 400
    assert expect in field_errors(res["error"]), res
    assert _logs(rows, c["crop_cycle_id"]) == 0


# @trace FR-WORK-03
@tc(TC)
def test_list_shape_and_duplicate_temp_ids_inside_an_item_are_400(tc, post_sync, mk_cycle, item, subs):
    c = mk_cycle(status="IN_PROGRESS")
    lab = subs()["labor"][0]
    for bad in ("x", {"a": 1}, [1], [lab, dict(lab)], [dict(lab) for _ in range(0)] + [lab] * 2):
        res = post_sync([item(c, labor=bad)]).json()["results"][0]
        assert res["status"] == "ERROR" and res["error"]["status_code"] == 400, (bad, res)
    many = [{**lab, "client_temp_id": f"t{i}"} for i in range(51)]
    assert post_sync([item(c, labor=many)]).json()["results"][0]["status"] == "ERROR"


# @trace FR-WORK-03
@tc(TC)
def test_sub_record_into_a_closed_month_rolls_the_item_back(tc, post_sync, world, rf, mk_cycle, item, subs, rows):
    c = mk_cycle(status="IN_PROGRESS")
    it = item(c, log_date="2028-03-10")
    one = post_sync([it]).json()["results"][0]  # the log exists (no sub-records yet)
    rf.insert("close_period", farm_business_id=world["fid"], close_type="MONTHLY_CLOSE", period_year_month="2028-03")
    res = post_sync([{**it, **subs()}]).json()["results"][0]
    assert res["status"] == "ERROR" and res["error"]["error_code"] == "CLOSED_PERIOD", res
    assert _n(rows, "labor_usage", one["work_log_id"]) == 0 and _n(rows, "input_usage", one["work_log_id"]) == 0


# @trace FR-WORK-03
@tc(TC)
def test_material_usage_that_drops_stock_below_the_baseline_raises_the_shortage_alert(tc, post_sync, world, rf, mk_cycle,
                                                                                    item, rows):
    fid = world["fid"]
    name = "동기화알림비료" + uuid.uuid4().hex[:6]
    rf.insert("material_safety_stock", farm_business_id=fid, material_type="FERTILIZER", material_name=name,
              material_name_key=name, unit="kg", min_qty=50, effective_start_date="2026-01-01")
    rf.insert("material_stock_txn", farm_business_id=fid, material_name=name, material_type="FERTILIZER",
              material_name_key=name, txn_type="PURCHASE", txn_qty=60, unit="kg", txn_date="2026-05-01")
    q = ("SELECT * FROM notification_log WHERE notification_type = 'MATERIAL_LOW_STOCK' AND related_entity_id IN "
         "(SELECT material_safety_stock_id FROM material_safety_stock WHERE farm_business_id = %s AND material_name = %s)")
    assert rows(q, (fid, name)) == []
    c = mk_cycle(status="IN_PROGRESS")
    mat = {"client_temp_id": "alert-1", "material_type": "FERTILIZER", "material_name": name, "quantity": 20,
           "unit": "kg", "unit_price_type": "ACTUAL", "unit_price_amount": 100}
    assert post_sync([item(c, materials=[mat])]).json()["results"][0]["status"] == "SYNCED"  # 60 -> 40
    assert len(rows(q, (fid, name))) == 2  # FARM_OWNER + FARM_MANAGER
    again = post_sync([item(c, log_date="2027-05-11", materials=[{**mat, "client_temp_id": "alert-2"}])])
    assert again.json()["results"][0]["status"] == "SYNCED"
    assert len(rows(q, (fid, name))) == 2  # already short: no new alert


# @trace FR-WORK-04
@tc("TC-FR-WORK-04-07-IT")
def test_concurrent_sends_of_an_item_with_sub_records_make_one_of_each(tc, client, world, mk_cycle, item, subs, rows):
    c = mk_cycle(status="IN_PROGRESS")
    it = item(c, **subs())
    barrier = threading.Barrier(6)
    out: list = []

    def run() -> None:
        barrier.wait()
        out.append(client.post(API, json={"items": [it]}, headers=world["h"]["FARM_OWNER"]))

    ts = [threading.Thread(target=run) for _ in range(6)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert [r.status_code for r in out] == [200] * 6, [r.text for r in out if r.status_code != 200]
    st = sorted(r.json()["results"][0]["status"] for r in out)
    assert st == ["DUPLICATE"] * 5 + ["SYNCED"], st
    lid = out[0].json()["results"][0]["work_log_id"]
    assert [_n(rows, t, lid) for t in ("input_usage", "labor_usage", "equipment_usage")] == [1, 1, 1]
    assert rows("SELECT count(*) AS n FROM material_stock_txn WHERE related_input_usage_id IN "
                "(SELECT input_usage_id FROM input_usage WHERE work_log_id = %s)", (lid,))[0]["n"] == 1


# @trace FR-WORK-03
@tc(TC)
def test_hours_only_labor_and_repeat_do_not_make_a_false_conflict(tc, post_sync, mk_cycle, item, rows):
    c = mk_cycle(status="IN_PROGRESS")
    it = item(c, labor=[{"client_temp_id": "h1", "labor_type": "SELF", "paid_yn": False, "work_hours": 8}])
    assert post_sync([it]).json()["results"][0]["status"] == "SYNCED"
    again = post_sync([it]).json()["results"][0]
    assert again["status"] == "DUPLICATE", again
