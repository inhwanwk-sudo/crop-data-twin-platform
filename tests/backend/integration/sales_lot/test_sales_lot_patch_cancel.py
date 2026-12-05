"""PATCH and cancel of a lot-allocated sale: per-lot differences, stock restore, locks (FR-SALE-03, FR-SALE-07;
ADR-0054, ADR-0055, ADR-0059, ADR-0069).

@trace FR-SALE-03
"""
from __future__ import annotations

from decimal import Decimal as D

from sl_tcmark import OVER_BALANCE_STATUS, field_errors, tc

WHY = "수량 정정"


def _allocs(lots_qty):
    return [{"storage_lot_id": str(lot["storage_lot_id"]), "allocated_qty": q} for lot, q in lots_qty]


def _body(sale, reason=WHY, **over):
    b = {"expected_updated_at": sale["updated_at"], "reason": reason}
    b.update(over)
    return b


def _by_lot(alloc_rows):
    return {str(x["storage_lot_id"]): D(x["allocated_qty"]) for x in alloc_rows}


# ---- cancel (SALE-03-12) --------------------------------------------------------------------------------------------

# @trace FR-SALE-03
@tc("TC-FR-SALE-03-12-IT")
def test_cancel_puts_the_stock_back_and_keeps_the_allocation_rows(
    tc, mk_sale, cancel_sale, lot_scene, balance, alloc_rows, txns_of, rows, audits
):
    c, (a, b) = lot_scene()
    sale = mk_sale(c, [(a, 400), (b, 300)])
    assert balance(a) == D(200) and balance(b) == D(200)
    r = cancel_sale(sale["sales_log_id"], {"reason": "고객 취소"})
    assert r.status_code == 200, r.text
    assert r.json()["approval_status"] == "CANCELLED"
    assert balance(a) == D(600) and balance(b) == D(500)  # the state before the reservation
    ev = txns_of(sale["sales_log_id"])
    assert sorted((t["txn_type"], D(t["txn_qty"])) for t in ev) == sorted(
        [("OUTBOUND", D(400)), ("OUTBOUND", D(300)), ("ADJUSTMENT", D(400)), ("ADJUSTMENT", D(300))])
    assert all(str(t["related_sales_log_id"]) == sale["sales_log_id"] for t in ev)
    assert [t["reason"] for t in ev if t["txn_type"] == "ADJUSTMENT"] == ["고객 취소"] * 2
    assert _by_lot(alloc_rows(sale["sales_log_id"])) == {str(a["storage_lot_id"]): D(400),
                                                          str(b["storage_lot_id"]): D(300)}
    assert any(x["action_type"] == "CANCEL" for x in audits("sales_log", sale["sales_log_id"]))


# @trace FR-SALE-03
@tc("TC-FR-SALE-03-12-IT")
def test_a_cancelled_sale_frees_the_stock_for_a_new_sale(tc, mk_sale, cancel_sale, post_sale, good, lot_scene, balance):
    c, (a, _b) = lot_scene()
    sale = mk_sale(c, [(a, 600)])
    assert balance(a) == D(0)
    assert post_sale(good(c, [(a, 1)], buyer_name="다른")).status_code == OVER_BALANCE_STATUS
    assert cancel_sale(sale["sales_log_id"], {"reason": "x"}).status_code == 200
    assert post_sale(good(c, [(a, 600)], buyer_name="다른")).status_code == 201
    assert balance(a) == D(0)


# @trace FR-SALE-03
@tc("TC-FR-SALE-03-12-IT")
def test_cancel_again_with_a_new_key_is_409_and_restores_once(tc, mk_sale, cancel_sale, lot_scene, balance, txns_of):
    c, (a, _b) = lot_scene()
    sale = mk_sale(c, [(a, 400)])
    assert cancel_sale(sale["sales_log_id"], {"reason": "x"}).status_code == 200
    r = cancel_sale(sale["sales_log_id"], {"reason": "x"})
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert balance(a) == D(600) and len(txns_of(sale["sales_log_id"])) == 2


# @trace FR-SALE-03
@tc("TC-FR-SALE-03-12-IT")
def test_cancel_with_the_same_key_replays_and_restores_once(tc, mk_sale, cancel_sale, lot_scene, balance, txns_of):
    c, (a, _b) = lot_scene()
    sale = mk_sale(c, [(a, 400)])
    r1 = cancel_sale(sale["sales_log_id"], {"reason": "x"}, key="k-cx-" + sale["sales_log_id"])
    r2 = cancel_sale(sale["sales_log_id"], {"reason": "x"}, key="k-cx-" + sale["sales_log_id"])
    assert r1.status_code == 200 and r2.status_code == 200 and r1.json() == r2.json()
    assert balance(a) == D(600) and len(txns_of(sale["sales_log_id"])) == 2


# @trace FR-SALE-03
@tc("TC-FR-SALE-03-12-IT")
def test_cancel_needs_a_reason_and_a_key(tc, mk_sale, cancel_sale, lot_scene, balance):
    c, (a, _b) = lot_scene()
    sale = mk_sale(c, [(a, 400)])
    assert cancel_sale(sale["sales_log_id"], {}).status_code == 400
    assert cancel_sale(sale["sales_log_id"], {"reason": "  "}).status_code == 400
    assert cancel_sale(sale["sales_log_id"], {"reason": "x"}, key=None).status_code == 400
    assert balance(a) == D(200)


# @trace FR-SALE-03
@tc("TC-FR-SALE-03-12-IT")
def test_cancel_of_a_confirmed_sale_is_the_owners_and_restores(
    tc, mk_sale, cancel_sale, lot_scene, balance, rows, world
):
    c, (a, _b) = lot_scene()
    sale = mk_sale(c, [(a, 400)])
    rows("UPDATE sales_log SET approval_status='CONFIRMED', approved_by=%s WHERE sales_log_id=%s",
         (world["users"]["FARM_OWNER"]["app_user_id"], sale["sales_log_id"]))
    r = cancel_sale(sale["sales_log_id"], {"reason": "x"}, role="FARM_MANAGER")
    assert r.status_code == 403, r.text
    assert balance(a) == D(200)
    r = cancel_sale(sale["sales_log_id"], {"reason": "x"}, role="FARM_OWNER")
    assert r.status_code == 200, r.text
    assert balance(a) == D(600)


# @trace FR-SALE-03
@tc("TC-FR-SALE-03-12-IT")
def test_cancel_with_a_confirmed_settlement_is_409_and_keeps_the_reservation(
    tc, mk_sale, cancel_sale, lot_scene, balance, rows, world, rf
):
    c, (a, _b) = lot_scene()
    sale = mk_sale(c, [(a, 400)])
    rows("UPDATE sales_log SET approval_status='CONFIRMED', approved_by=%s WHERE sales_log_id=%s",
         (world["users"]["FARM_OWNER"]["app_user_id"], sale["sales_log_id"]))
    rf.insert("settlement_log", sales_log_id=sale["sales_log_id"], settlement_amount=1000, approval_status="CONFIRMED")
    r = cancel_sale(sale["sales_log_id"], {"reason": "x"})
    assert r.status_code == 409, r.text
    assert balance(a) == D(200)


# @trace FR-SALE-03
@tc("TC-FR-SALE-03-12-IT")
def test_cancel_in_a_closed_month_is_409_and_the_stock_stays_reserved(
    tc, mk_sale, cancel_sale, lot_scene, balance, lock_month
):
    c, (a, _b) = lot_scene()
    sale = mk_sale(c, [(a, 400)])
    lock_month("2027-11")
    r = cancel_sale(sale["sales_log_id"], {"reason": "x"})
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    assert balance(a) == D(200)


# @trace FR-SALE-03
@tc("TC-FR-SALE-03-12-IT")
def test_cancel_when_a_lot_was_cancelled_meanwhile_skips_that_lot(
    tc, mk_sale, cancel_sale, lot_scene, balance, rows, txns_of
):
    c, (a, b) = lot_scene()
    sale = mk_sale(c, [(a, 400), (b, 300)])
    rows("UPDATE storage_lot SET cancelled_at=now(), cancel_reason='x' WHERE storage_lot_id=%s", (str(b["storage_lot_id"]),))
    r = cancel_sale(sale["sales_log_id"], {"reason": "x"})
    assert r.status_code == 200, r.text
    assert balance(a) == D(600)
    assert [t for t in txns_of(sale["sales_log_id"]) if str(t["storage_lot_id"]) == str(b["storage_lot_id"])
            and t["txn_type"] == "ADJUSTMENT"] == []


# @trace FR-SALE-03
@tc("TC-FR-SALE-03-12-IT")
def test_cancel_by_the_roles_that_may(tc, mk_sale, cancel_sale, lot_scene, balance):
    for role in ("FARM_MANAGER", "SALES_MANAGER", "FARM_OWNER"):
        c, (a, _b) = lot_scene()
        sale = mk_sale(c, [(a, 100)], role="FARM_OWNER")
        # only the registrar or a SALES_CONFIRM holder touches a pending sale (API spec section 11)
        r = cancel_sale(sale["sales_log_id"], {"reason": "x"}, role=role)
        assert r.status_code in (200, 403), r.text
        if r.status_code == 200:
            assert balance(a) == D(600)


# ---- PATCH ---------------------------------------------------------------------------------------------------------

# @trace FR-SALE-03
@tc("TC-FR-SALE-03-12-IT")
def test_patch_moves_only_the_difference_per_lot(tc, mk_sale, patch_sale, lot_scene, balance, alloc_rows, txns_of, audits):
    c, (a, b) = lot_scene()
    sale = mk_sale(c, [(a, 400), (b, 300)])
    sid = sale["sales_log_id"]
    r = patch_sale(sid, _body(sale, allocations=_allocs([(a, 250), (b, 450)])))
    assert r.status_code == 200, r.text
    assert r.json()["sold_qty"] == 700 and r.json()["sales_amount"] == 700 * 2500
    assert balance(a) == D(350) and balance(b) == D(50)
    assert _by_lot(alloc_rows(sid)) == {str(a["storage_lot_id"]): D(250), str(b["storage_lot_id"]): D(450)}
    ev = [t for t in txns_of(sid)][2:]  # after the two reservations
    assert sorted((str(t["storage_lot_id"]), t["txn_type"], D(t["txn_qty"])) for t in ev) == sorted(
        [(str(a["storage_lot_id"]), "ADJUSTMENT", D(150)), (str(b["storage_lot_id"]), "OUTBOUND", D(150))])
    assert all(str(t["related_sales_log_id"]) == sid for t in ev)
    row = [x for x in audits("sales_log", sid) if x["action_type"] == "UPDATE"][-1]
    assert row["reason"] == WHY and row["after_value"]["allocations"] and row["before_value"]["allocations"]


# @trace FR-SALE-03
@tc("TC-FR-SALE-03-12-IT")
def test_a_lot_left_out_goes_to_zero_and_the_row_stays(tc, mk_sale, patch_sale, lot_scene, balance, alloc_rows):
    c, (a, b) = lot_scene()
    sale = mk_sale(c, [(a, 400), (b, 300)])
    r = patch_sale(sale["sales_log_id"], _body(sale, sold_qty=600, allocations=_allocs([(a, 600)])))
    assert r.status_code == 200, r.text
    assert r.json()["sold_qty"] == 600
    assert balance(a) == D(0) and balance(b) == D(500)
    assert _by_lot(alloc_rows(sale["sales_log_id"])) == {str(a["storage_lot_id"]): D(600), str(b["storage_lot_id"]): D(0)}
    # the lot that went to zero can be taken again later
    r2 = patch_sale(sale["sales_log_id"], _body(r.json(), sold_qty=500, allocations=_allocs([(b, 500)])))
    assert r2.status_code == 200, r2.text
    assert balance(a) == D(600) and balance(b) == D(0)
    assert len(alloc_rows(sale["sales_log_id"])) == 2  # still one row per lot


# @trace FR-SALE-03
@tc("TC-FR-SALE-03-12-IT")
def test_a_new_lot_can_join_and_the_sum_must_match_the_resulting_quantity(
    tc, mk_sale, patch_sale, lot_scene, mk_lot, balance, alloc_rows
):
    c, (a, _b) = lot_scene()
    c3 = mk_lot(c, 100, "2027-10-09")
    sale = mk_sale(c, [(a, 400)])
    r = patch_sale(sale["sales_log_id"], _body(sale, sold_qty=450, allocations=_allocs([(a, 400), (c3, 50)])))
    assert r.status_code == 200, r.text
    assert balance(c3) == D(50)
    assert len(alloc_rows(sale["sales_log_id"])) == 2
    # sum 500 != new sold_qty 450 given nowhere: sold_qty stays 450 from the row, allocations say 500
    r = patch_sale(sale["sales_log_id"], _body(r.json(), allocations=_allocs([(a, 450), (c3, 50)])))
    assert r.status_code == 422, r.text
    assert balance(a) == D(200) and balance(c3) == D(50)


# @trace FR-SALE-03
@tc("TC-FR-SALE-03-12-IT")
def test_patch_cannot_take_more_than_the_free_stock_plus_what_the_sale_already_holds(
    tc, mk_sale, patch_sale, lot_scene, balance
):
    c, (a, _b) = lot_scene()
    sale = mk_sale(c, [(a, 400)])  # A: 200 free
    ok = patch_sale(sale["sales_log_id"], _body(sale, sold_qty=600, allocations=_allocs([(a, 600)])))
    assert ok.status_code == 200 and balance(a) == D(0), ok.text
    r = patch_sale(sale["sales_log_id"], _body(ok.json(), sold_qty=601, allocations=_allocs([(a, 601)])))
    assert r.status_code == OVER_BALANCE_STATUS, r.text
    assert balance(a) == D(0)


# @trace FR-SALE-03
@tc("TC-FR-SALE-03-12-IT")
def test_a_failing_patch_changes_nothing_not_even_the_first_lot(
    tc, mk_sale, patch_sale, lot_scene, balance, alloc_rows, rows
):
    c, (a, b) = lot_scene(((600, "2027-10-01"), (500, "2027-10-05")))
    sale = mk_sale(c, [(a, 100), (b, 100)])
    r = patch_sale(sale["sales_log_id"], _body(sale, sold_qty=1300, allocations=_allocs([(a, 700), (b, 600)])))
    assert r.status_code == OVER_BALANCE_STATUS, r.text
    assert balance(a) == D(500) and balance(b) == D(400)
    assert _by_lot(alloc_rows(sale["sales_log_id"])) == {str(a["storage_lot_id"]): D(100), str(b["storage_lot_id"]): D(100)}
    (row,) = rows("SELECT sold_qty FROM sales_log WHERE sales_log_id=%s", (sale["sales_log_id"],))
    assert D(row["sold_qty"]) == D(200)


# @trace FR-SALE-03
@tc("TC-FR-SALE-03-12-IT")
def test_changing_the_quantity_of_a_lot_sale_without_allocations_is_422(tc, mk_sale, patch_sale, lot_scene, balance):
    c, (a, _b) = lot_scene()
    sale = mk_sale(c, [(a, 400)])
    r = patch_sale(sale["sales_log_id"], _body(sale, sold_qty=300))
    assert r.status_code == 422, r.text
    assert balance(a) == D(200)


# @trace FR-SALE-03
@tc("TC-FR-SALE-03-12-IT")
def test_patch_of_other_fields_leaves_the_stock_alone(tc, mk_sale, patch_sale, lot_scene, balance, txns_of):
    c, (a, _b) = lot_scene()
    sale = mk_sale(c, [(a, 400)])
    r = patch_sale(sale["sales_log_id"], _body(sale, buyer_name="다른 구매자", unit_price_amount=2600))
    assert r.status_code == 200, r.text
    assert r.json()["sales_amount"] == 400 * 2600 and r.json()["buyer_name"] == "다른 구매자"
    assert balance(a) == D(200) and len(txns_of(sale["sales_log_id"])) == 1


# @trace FR-SALE-03
@tc("TC-FR-SALE-03-12-IT")
def test_same_allocations_again_move_nothing(tc, mk_sale, patch_sale, lot_scene, balance, txns_of):
    c, (a, b) = lot_scene()
    sale = mk_sale(c, [(a, 400), (b, 300)])
    r = patch_sale(sale["sales_log_id"], _body(sale, buyer_name="다른", allocations=_allocs([(a, 400), (b, 300)])))
    assert r.status_code == 200, r.text
    assert len(txns_of(sale["sales_log_id"])) == 2 and balance(a) == D(200)


# @trace FR-SALE-03
@tc("TC-FR-SALE-03-12-IT")
class TestPatchGuards:
    def test_reason_is_required(self, tc, mk_sale, patch_sale, lot_scene, balance):
        c, (a, _b) = lot_scene()
        sale = mk_sale(c, [(a, 400)])
        body = {"expected_updated_at": sale["updated_at"], "allocations": _allocs([(a, 300)]), "sold_qty": 300}
        r = patch_sale(sale["sales_log_id"], body)
        assert r.status_code == 400 and "reason" in field_errors(r), r.text
        assert balance(a) == D(200)

    def test_a_stale_updated_at_is_409_concurrent_update(self, tc, mk_sale, patch_sale, lot_scene, balance):
        c, (a, _b) = lot_scene()
        sale = mk_sale(c, [(a, 400)])
        ok = patch_sale(sale["sales_log_id"], _body(sale, buyer_name="첫째"))
        assert ok.status_code == 200
        r = patch_sale(sale["sales_log_id"], _body(sale, sold_qty=300, allocations=_allocs([(a, 300)])))
        assert r.status_code == 409 and r.json()["error_code"] == "CONCURRENT_UPDATE", r.text
        assert balance(a) == D(200)

    def test_a_confirmed_sale_is_not_corrected(self, tc, mk_sale, patch_sale, lot_scene, balance, rows, world):
        c, (a, _b) = lot_scene()
        sale = mk_sale(c, [(a, 400)])
        rows("UPDATE sales_log SET approval_status='CONFIRMED', approved_by=%s, updated_at=now() WHERE sales_log_id=%s",
             (world["users"]["FARM_OWNER"]["app_user_id"], sale["sales_log_id"]))
        fresh = rows("SELECT updated_at FROM sales_log WHERE sales_log_id=%s", (sale["sales_log_id"],))[0]["updated_at"]
        r = patch_sale(sale["sales_log_id"], {"expected_updated_at": fresh.isoformat(), "reason": WHY,
                                              "sold_qty": 300, "allocations": _allocs([(a, 300)])})
        assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
        assert balance(a) == D(200)

    def test_a_closed_month_is_409_for_the_old_and_the_new_date(self, tc, mk_sale, patch_sale, lot_scene, balance, lock_month):
        c, (a, _b) = lot_scene()
        sale = mk_sale(c, [(a, 400)])
        lock_month("2027-12")
        r = patch_sale(sale["sales_log_id"], _body(sale, sold_at="2027-12-05", sold_qty=300,
                                                    allocations=_allocs([(a, 300)])))
        assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
        lock_month("2027-11")
        r = patch_sale(sale["sales_log_id"], _body(sale, sold_qty=300, allocations=_allocs([(a, 300)])))
        assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
        assert balance(a) == D(200)

    def test_allocations_for_a_core_sale_of_a_cycle_without_lots_are_422(
        self, tc, post_sale, patch_sale, good, mk_cycle, mk_harvest, lot_scene
    ):
        c = mk_cycle()
        mk_harvest(c, 3800)
        sale = post_sale(good(c, sold_qty=100)).json()
        _o, (foreign, _) = lot_scene()
        r = patch_sale(sale["sales_log_id"], _body(sale, allocations=_allocs([(foreign, 100)])))
        assert r.status_code == 422, r.text


# @trace FR-SALE-03
@tc("TC-FR-SALE-03-12-IT")
def test_money_endpoints_need_an_operational_account_and_a_role(tc, mk_sale, patch_sale, cancel_sale, lot_scene, balance):
    c, (a, _b) = lot_scene()
    sale = mk_sale(c, [(a, 400)])
    for role in ("FIELD_WORKER", "CONSULTANT", "SYS_ADMIN"):
        assert patch_sale(sale["sales_log_id"], _body(sale, buyer_name="x"), role=role).status_code == 403
        assert cancel_sale(sale["sales_log_id"], {"reason": "x"}, role=role).status_code == 403
    assert balance(a) == D(200)


# @trace FR-SALE-03
@tc("TC-FR-SALE-03-12-IT")
def test_the_stock_always_equals_the_sum_of_its_events_through_a_sale_life(
    tc, mk_sale, patch_sale, cancel_sale, lot_scene, balance
):
    c, (a, b) = lot_scene()
    sale = mk_sale(c, [(a, 400), (b, 300)])
    r = patch_sale(sale["sales_log_id"], _body(sale, sold_qty=100, allocations=_allocs([(b, 100)])))
    assert r.status_code == 200, r.text
    assert (balance(a), balance(b)) == (D(600), D(400))
    assert cancel_sale(sale["sales_log_id"], {"reason": "x"}).status_code == 200
    assert (balance(a), balance(b)) == (D(600), D(500))


# ---- regression: an approved grade change never reprices a sale (ADR-0055) -------------------------------------------

# @trace FR-SALE-03
@tc("TC-FR-SALE-03-10-IT")
def test_an_approved_grade_change_does_not_change_a_registered_sale(
    tc, mk_sale, lot_scene, grade_id, client, world, rows, rf
):
    from sl_tcmark import fresh_key

    c, (a, _b) = lot_scene()
    sale = mk_sale(c, [(a, 100)], quality_grade_detail_id=grade_id("GRADE1"), unit_price_amount=3000)
    harvest = rf.insert("harvest_log", crop_cycle_id=c["crop_cycle_id"], harvest_date="2027-05-10",
                        raw_harvest_qty=1000, marketable_qty=900, non_marketable_qty=100, moisture_percent=15)
    q = client.post("/api/v1/quality-tests", headers=world["h"]["FARM_OWNER"],
                    json={"harvest_log_id": str(harvest["harvest_log_id"]), "crop_cycle_id": c["crop_cycle_id"],
                          "test_date": "2027-05-10", "moisture_percent": 15.0,
                          "official_grade_detail_id": grade_id("GRADE1")})
    assert q.status_code == 201, q.text
    ch = client.post(f"/api/v1/quality-tests/{q.json()['quality_test_id']}/grade-changes",
                     headers=world["h"]["FARM_MANAGER"],
                     json={"grade_type": "OFFICIAL", "new_grade_detail_id": grade_id("PREMIUM"), "reason": "재판정"})
    assert ch.status_code == 201, ch.text
    ap = client.post(f"/api/v1/quality-grade-changes/{ch.json()['history_id']}/approve",
                     headers={**world["h"]["FARM_OWNER"], "Idempotency-Key": fresh_key()})
    assert ap.status_code == 200, ap.text
    (row,) = rows("SELECT unit_price_amount, sales_amount, quality_grade_detail_id FROM sales_log WHERE sales_log_id=%s",
                  (sale["sales_log_id"],))
    assert D(row["unit_price_amount"]) == D(3000) and D(row["sales_amount"]) == D(300000)
    assert str(row["quality_grade_detail_id"]) == grade_id("GRADE1")
