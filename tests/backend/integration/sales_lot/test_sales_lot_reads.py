"""GET /sales-logs/{id}/allocations and GET /sales-logs/allocation-suggestion (FR-SALE-03, FR-SALE-08; ADR-0068).

@trace FR-SALE-03, FR-SALE-08
"""
from __future__ import annotations

from decimal import Decimal as D

import pytest
from sl_tcmark import NO_VIEW_ROLES, NOBODY, VIEW_ROLES, tc


def _sug(r):
    j = r.json()
    return [(i["storage_lot_id"], D(str(i["suggested_qty"]))) for i in j["items"]]


# ---- allocations of a sale -------------------------------------------------------------------------------------------

# @trace FR-SALE-03
@tc("TC-FR-SALE-03-02-IT")
@pytest.mark.parametrize("role", list(VIEW_ROLES))
@pytest.mark.parametrize("named_farm", [False, True])
def test_allocations_of_a_sale_for_view_roles(tc, role, named_farm, get_allocs, mk_sale, lot_scene, world):
    c, (a, b) = lot_scene()
    sale = mk_sale(c, [(a, 400), (b, 300)])
    r = get_allocs(sale["sales_log_id"], role=role, params={"farm_business_id": str(world["fid"])} if named_farm else None)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["sales_log_id"] == sale["sales_log_id"] and j["total"] == 2 and j["total_allocated_qty"] == 700
    by = {i["storage_lot_id"]: i for i in j["items"]}
    assert set(by) == {str(a["storage_lot_id"]), str(b["storage_lot_id"])}
    first = by[str(a["storage_lot_id"])]
    assert first["allocated_qty"] == 400 and first["allocation_id"] and first["created_at"]
    assert first["lot_code"] == a["lot_code"] and first["stored_at"] == "2027-10-01" and first["unit"] == "kg"
    assert first["balance_qty"] == 200 and first["lot_cancelled"] is False
    assert [i["stored_at"] for i in j["items"]] == ["2027-10-01", "2027-10-05"]  # oldest stored lot first


# @trace FR-SALE-03
@tc("TC-FR-SALE-03-02-IT")
def test_allocations_stay_readable_after_a_cancel_and_a_lot_cancel(tc, get_allocs, mk_sale, cancel_sale, lot_scene, rows):
    c, (a, b) = lot_scene()
    sale = mk_sale(c, [(a, 400), (b, 300)])
    assert cancel_sale(sale["sales_log_id"], {"reason": "x"}).status_code == 200
    rows("UPDATE storage_lot SET cancelled_at=now(), cancel_reason='x' WHERE storage_lot_id=%s", (str(b["storage_lot_id"]),))
    r = get_allocs(sale["sales_log_id"])
    assert r.status_code == 200 and r.json()["total"] == 2
    cancelled = {i["storage_lot_id"]: i["lot_cancelled"] for i in r.json()["items"]}
    assert cancelled == {str(a["storage_lot_id"]): False, str(b["storage_lot_id"]): True}
    assert {i["storage_lot_id"]: i["balance_qty"] for i in r.json()["items"]}[str(b["storage_lot_id"])] == 0


# @trace FR-SALE-03
@tc("TC-FR-SALE-03-02-IT")
def test_a_core_sale_has_an_empty_allocation_list(tc, get_allocs, post_sale, good, mk_cycle, mk_harvest):
    c = mk_cycle()
    mk_harvest(c, 3800)
    sale = post_sale(good(c, sold_qty=100)).json()
    r = get_allocs(sale["sales_log_id"])
    assert r.status_code == 200 and r.json()["items"] == [] and r.json()["total"] == 0


# @trace FR-SALE-03
@tc("TC-FR-SALE-03-02-IT")
def test_allocations_are_paged(tc, get_allocs, mk_sale, lot_scene):
    c, lots = lot_scene(((100, "2027-10-01"), (100, "2027-10-02"), (100, "2027-10-03")))
    sale = mk_sale(c, [(lot, 10) for lot in lots])
    r = get_allocs(sale["sales_log_id"], params={"limit": 2, "offset": 1})
    assert r.status_code == 200
    j = r.json()
    assert j["total"] == 3 and j["limit"] == 2 and j["offset"] == 1 and [i["stored_at"] for i in j["items"]] == [
        "2027-10-02", "2027-10-03"]
    for bad in ({"limit": 0}, {"limit": 100000}, {"offset": -1}, {"limit": "x"}):
        assert get_allocs(sale["sales_log_id"], params=bad).status_code in (400, 422), bad


# @trace FR-SALE-03
@tc("TC-FR-SALE-03-06-IT", "TC-FR-SALE-03-02-IT")
class TestAllocationAccess:
    @pytest.mark.parametrize("role", list(NO_VIEW_ROLES))
    def test_roles_without_sales_view_are_403(self, tc, role, get_allocs, mk_sale, lot_scene):
        c, (a, _b) = lot_scene()
        sale = mk_sale(c, [(a, 10)])
        r = get_allocs(sale["sales_log_id"], role=role)
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text

    def test_other_farm_unaffiliated_and_unknown_ids_are_the_same_403(self, tc, get_allocs, mk_sale, lot_scene, world):
        c, (a, _b) = lot_scene()
        sale = mk_sale(c, [(a, 10)])
        for h in (world["h_b"], world["h_lonely"]):
            assert get_allocs(sale["sales_log_id"], headers=h).status_code == 403
        assert get_allocs(NOBODY).status_code == 403
        assert get_allocs(sale["sales_log_id"], params={"farm_business_id": str(world["fid_b"])}).status_code == 403

    def test_a_key_that_is_not_a_uuid_is_404(self, tc, get_allocs):
        assert get_allocs("not-a-uuid").status_code == 404


# ---- suggestion -----------------------------------------------------------------------------------------------------

# @trace FR-SALE-03, FR-SALE-08
@tc("TC-FR-SALE-03-01-IT", "TC-FR-SALE-08-01-IT")
@pytest.mark.parametrize("role", list(VIEW_ROLES))
@pytest.mark.parametrize("named_farm", [False, True])
def test_suggestion_for_view_roles_is_fifo_with_the_shortage(tc, role, named_farm, get_suggest, lot_scene, world):
    c, lots = lot_scene(((400, "2027-10-10"), (300, "2027-10-01"), (500, "2027-10-05")))
    _c0, b_, a_ = lots  # C (10/10, 400), A (10/01, 300), B (10/05, 500)
    params = {"crop_cycle_id": c["crop_cycle_id"], "sold_qty": 700}
    if named_farm:
        params["farm_business_id"] = str(world["fid"])
    r = get_suggest(params, role=role)
    assert r.status_code == 200, r.text
    j = r.json()
    assert _sug(r) == [(str(b_["storage_lot_id"]), D(300)), (str(a_["storage_lot_id"]), D(400))]
    assert j["requested_qty"] == 700 and j["suggested_total_qty"] == 700 and j["shortage_qty"] == 0
    first = j["items"][0]
    assert first["lot_code"] == b_["lot_code"] and first["stored_at"] == "2027-10-01" and first["balance_qty"] == 300
    assert [i["rank"] for i in j["items"]] == [1, 2]


# @trace FR-SALE-08
@tc("TC-FR-SALE-08-01-IT")
def test_the_shortage_is_reported_and_cancelled_and_empty_lots_are_left_out(
    tc, get_suggest, lot_scene, mk_lot, mk_sale, balance
):
    c, (a, b) = lot_scene(((300, "2027-10-01"), (100, "2027-10-02")))
    mk_lot(c, 999, "2027-09-01", cancelled=True)  # the oldest, but cancelled
    mk_sale(c, [(b, 100)])  # B is empty now
    r = get_suggest({"crop_cycle_id": c["crop_cycle_id"], "sold_qty": 450})
    assert r.status_code == 200, r.text
    assert _sug(r) == [(str(a["storage_lot_id"]), D(300))]
    assert r.json()["shortage_qty"] == 150 and r.json()["suggested_total_qty"] == 300


# @trace FR-SALE-08
@tc("TC-FR-SALE-08-01-IT")
def test_ties_go_by_creation_then_lot_code(tc, get_suggest, lot_scene):
    c, (a, b, d) = lot_scene(((10, "2027-10-01"), (10, "2027-10-01"), (10, "2027-10-01")))
    r = get_suggest({"crop_cycle_id": c["crop_cycle_id"], "sold_qty": 30})
    assert [i["storage_lot_id"] for i in r.json()["items"]] == [str(x["storage_lot_id"]) for x in (a, b, d)]


# @trace FR-SALE-08
@tc("TC-FR-SALE-08-01-IT")
def test_a_cycle_without_lots_gets_an_empty_suggestion(tc, get_suggest, mk_cycle):
    c = mk_cycle()
    r = get_suggest({"crop_cycle_id": c["crop_cycle_id"], "sold_qty": 5})
    assert r.status_code == 200 and r.json()["items"] == [] and r.json()["shortage_qty"] == 5


# @trace FR-SALE-08
@tc("TC-FR-SALE-08-01-IT")
class TestSuggestionQuery:
    def test_crop_cycle_id_and_sold_qty_are_required(self, tc, get_suggest, lot_scene):
        c, _ = lot_scene()
        assert get_suggest({"sold_qty": 5}).status_code == 400
        r = get_suggest({"crop_cycle_id": c["crop_cycle_id"]})
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text

    @pytest.mark.parametrize("qty", ["0", "-5", "abc", "1e400", "nan", ""])
    def test_a_bad_sold_qty_is_400(self, tc, qty, get_suggest, lot_scene):
        c, _ = lot_scene()
        r = get_suggest({"crop_cycle_id": c["crop_cycle_id"], "sold_qty": qty})
        assert r.status_code == 400, r.text

    def test_a_bad_cycle_id_is_400_and_an_unknown_one_403(self, tc, get_suggest):
        assert get_suggest({"crop_cycle_id": "not-a-cycle", "sold_qty": 5}).status_code == 400
        assert get_suggest({"crop_cycle_id": "2027-X-Y-Z-W-0001", "sold_qty": 5}).status_code == 403


# @trace FR-SALE-03, FR-SALE-08
@tc("TC-FR-SALE-03-06-IT", "TC-FR-SALE-08-02-IT")
class TestSuggestionAccess:
    @pytest.mark.parametrize("role", list(NO_VIEW_ROLES))
    def test_roles_without_sales_view_are_403(self, tc, role, get_suggest, lot_scene):
        c, _ = lot_scene()
        r = get_suggest({"crop_cycle_id": c["crop_cycle_id"], "sold_qty": 5}, role=role)
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text

    def test_other_farm_and_unaffiliated_users_and_a_wrong_farm_query_are_403(self, tc, get_suggest, lot_scene, world):
        c, _ = lot_scene()
        q = {"crop_cycle_id": c["crop_cycle_id"], "sold_qty": 5}
        for h in (world["h_b"], world["h_lonely"]):
            assert get_suggest(q, headers=h).status_code == 403
        assert get_suggest({**q, "farm_business_id": str(world["fid_b"])}).status_code == 403

    def test_a_prep_account_is_403(self, tc, get_suggest, lot_scene, world):
        c, _ = lot_scene(farm="PREP")
        r = get_suggest({"crop_cycle_id": c["crop_cycle_id"], "sold_qty": 5}, headers=world["h_prep"])
        assert r.status_code == 403, r.text

    def test_a_denied_call_changes_nothing(self, tc, get_suggest, lot_scene, counts, balance):
        c, (a, _b) = lot_scene()
        before = (counts(c), balance(a))
        get_suggest({"crop_cycle_id": c["crop_cycle_id"], "sold_qty": 5}, role="FIELD_WORKER")
        assert (counts(c), balance(a)) == before


# @trace FR-SALE-08
@tc("TC-FR-SALE-08-07-IT")
def test_the_suggestion_only_reads_and_the_stock_moves_with_the_confirmed_post(
    tc, get_suggest, post_sale, good, lot_scene, counts, balance, rows
):
    c, (a, b) = lot_scene(((300, "2027-10-01"), (500, "2027-10-05")))
    audit_n = rows("SELECT count(*) AS n FROM audit_log")[0]["n"]
    before = (counts(c), balance(a), balance(b))
    r = get_suggest({"crop_cycle_id": c["crop_cycle_id"], "sold_qty": 700})
    assert r.status_code == 200 and _sug(r) == [(str(a["storage_lot_id"]), D(300)), (str(b["storage_lot_id"]), D(400))]
    r2 = get_suggest({"crop_cycle_id": c["crop_cycle_id"], "sold_qty": 700})
    assert r2.json() == r.json()
    assert (counts(c), balance(a), balance(b)) == before == ((0, 0, 0), D(300), D(500))
    assert rows("SELECT count(*) AS n FROM audit_log")[0]["n"] == audit_n  # a read leaves no trace
    # the user confirms an allocation (here: the suggestion as given)
    sug = [(a, 300), (b, 400)]
    assert post_sale(good(c, sug)).status_code == 201
    assert (balance(a), balance(b)) == (D(0), D(100))
    r3 = get_suggest({"crop_cycle_id": c["crop_cycle_id"], "sold_qty": 700})
    assert _sug(r3) == [(str(b["storage_lot_id"]), D(100))] and r3.json()["shortage_qty"] == 600


# @trace FR-SALE-08
@tc("TC-FR-SALE-08-07-IT")
def test_the_route_is_get_only_and_does_not_collide_with_a_sale_id(tc, client, world, lot_scene):
    c, _ = lot_scene()
    h = world["h"]["FARM_OWNER"]
    r = client.post("/api/v1/sales-logs/allocation-suggestion", headers={**h, "Idempotency-Key": "k-x"}, json={})
    assert r.status_code in (404, 405)
    r = client.get("/api/v1/sales-logs/allocation-suggestion", headers=h,
                   params={"crop_cycle_id": c["crop_cycle_id"], "sold_qty": 1})
    assert r.status_code == 200


# ---- public services (PD-33) -----------------------------------------------------------------------------------------

# @trace FR-SALE-03, FR-SALE-08
@tc("TC-FR-SALE-03-02-IT", "TC-FR-SALE-08-01-IT")
def test_public_services_work_on_the_callers_connection(tc, engine, mk_sale, lot_scene):
    from app.modules import sales_lot

    assert set(sales_lot.__all__) >= {"allocations_of_sale", "suggest_allocation"}
    c, (a, b) = lot_scene(((300, "2027-10-01"), (500, "2027-10-05")))
    sale = mk_sale(c, [(a, 100), (b, 50)])
    with engine.connect() as conn:
        items = sales_lot.allocations_of_sale(conn, sale["sales_log_id"])
        assert sorted(i["allocated_qty"] for i in items) == [50, 100]
        s = sales_lot.suggest_allocation(conn, c["crop_cycle_id"], 300)
        assert [i["suggested_qty"] for i in s["items"]] == [200, 100] and s["shortage_qty"] == 0
        conn.rollback()
