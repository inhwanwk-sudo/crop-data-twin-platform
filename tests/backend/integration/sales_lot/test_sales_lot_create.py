"""POST /sales-logs in lot-allocation mode (FR-SALE-03; ADR-0055, ADR-0054, ADR-0014, ADR-0069, ADR-0176, ADR-0178).

@trace FR-SALE-03
"""
from __future__ import annotations

import uuid
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal as D

import pytest
from sl_tcmark import CREATE_ROLES, NOBODY, OVER_BALANCE_STATUS, field_errors, tc


def _outbound(txns):
    return [t for t in txns if t["txn_type"] == "OUTBOUND"]


# @trace FR-SALE-03
@tc("TC-FR-SALE-03-10-IT")
def test_one_sale_takes_quantity_from_several_lots(tc, post_sale, good, lot_scene, balance, alloc_rows, txns_of, audits):
    c, (a, b) = lot_scene(((600, "2027-10-01"), (500, "2027-10-05")))
    r = post_sale(good(c, [(a, 400), (b, 300)]))
    assert r.status_code == 201, r.text
    j = r.json()
    assert j["approval_status"] == "PENDING" and j["sold_qty"] == 700 and j["sales_amount"] == 700 * 2500
    sid = j["sales_log_id"]
    ar = alloc_rows(sid)
    assert sorted((str(x["storage_lot_id"]), D(x["allocated_qty"])) for x in ar) == sorted(
        [(str(a["storage_lot_id"]), D(400)), (str(b["storage_lot_id"]), D(300))])
    out = _outbound(txns_of(sid))
    assert sorted((str(t["storage_lot_id"]), D(t["txn_qty"])) for t in out) == sorted(
        [(str(a["storage_lot_id"]), D(400)), (str(b["storage_lot_id"]), D(300))])
    assert len(txns_of(sid)) == 2
    assert balance(a) == D(200) and balance(b) == D(200)
    # the response names the allocations; the audit row keeps them
    assert sorted(x["allocated_qty"] for x in j["allocations"]) == [300, 400]
    (row,) = [x for x in audits("sales_log", sid) if x["action_type"] == "CREATE"]
    assert len(row["after_value"]["allocations"]) == 2


# @trace FR-SALE-03
@tc("TC-FR-SALE-03-03-IT")
@pytest.mark.parametrize("role", list(CREATE_ROLES))
@pytest.mark.parametrize("named_farm", [False, True])
def test_create_by_permitted_roles(tc, role, named_farm, post_sale, world, good, lot_scene, rows, balance):
    c, (a, _b) = lot_scene()
    r = post_sale(good(c, [(a, 100)], sold_at="2027-05-10T09:00:00+09:00", unit_price_amount=100000), role=role,
                  farm_query=str(world["fid"]) if named_farm else None)
    assert r.status_code == 201, r.text
    j = r.json()
    assert j["sold_at"] == "2027-05-10" and j["sales_amount"] == 100 * 100000 and j["sales_order_id"] is None
    (row,) = rows("SELECT created_by FROM sales_log WHERE sales_log_id=%s", (j["sales_log_id"],))
    assert str(row["created_by"]) == str(world["users"][role]["app_user_id"])
    assert balance(a) == D(500)


# @trace FR-SALE-03
@tc("TC-FR-SALE-03-04-IT")
class TestValidation:
    @pytest.mark.parametrize("omit", ["crop_cycle_id", "sold_qty", "unit_price_amount", "buyer_name"])
    def test_a_missing_required_field_is_400(self, tc, omit, post_sale, good, lot_scene, counts):
        c, (a, _) = lot_scene()
        before = counts(c)
        r = post_sale(good(c, [(a, 10)], **{omit: "__omit__"}))
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
        assert omit in field_errors(r)
        assert counts(c) == before

    @pytest.mark.parametrize("bad", [0, -1, "abc", None, True])
    def test_a_bad_allocated_qty_is_400(self, tc, bad, post_sale, good, lot_scene, counts):
        c, (a, _) = lot_scene()
        before = counts(c)
        body = good(c, [(a, 10)])
        body["allocations"][0]["allocated_qty"] = bad
        r = post_sale(body)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
        assert any(f.startswith("allocations") for f in field_errors(r)), r.text
        assert counts(c) == before

    @pytest.mark.parametrize("item", [{"allocated_qty": 5}, {"storage_lot_id": "not-a-uuid", "allocated_qty": 5},
                                      {"storage_lot_id": NOBODY, "allocated_qty": 5, "extra": 1}])
    def test_a_bad_allocation_item_is_400(self, tc, item, post_sale, good, lot_scene, counts):
        c, (a, _) = lot_scene()
        before = counts(c)
        body = good(c, [(a, 5)])
        body["allocations"] = [item]
        r = post_sale(body)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
        assert counts(c) == before

    def test_allocations_must_be_a_list_and_numbers_positive(self, tc, post_sale, good, lot_scene, counts):
        c, (a, _) = lot_scene()
        before = counts(c)
        for patch in ({"allocations": "x"}, {"allocations": {"a": 1}}, {"sold_qty": -1}, {"sold_qty": 0},
                      {"unit_price_amount": -1}, {"crop_cycle_id": "not-a-cycle"}):
            r = post_sale({**good(c, [(a, 5)]), **patch})
            assert r.status_code == 400, (patch, r.text)
        assert counts(c) == before

    def test_a_bad_quality_grade_is_400(self, tc, post_sale, good, lot_scene, counts, rows):
        c, (a, _) = lot_scene()
        before = counts(c)
        for grade in ("not-a-uuid", NOBODY, str(uuid.uuid4())):
            r = post_sale(good(c, [(a, 5)], quality_grade_detail_id=grade))
            assert r.status_code == 400 and "quality_grade_detail_id" in field_errors(r), (grade, r.text)
        other = rows("""SELECT d.detail_id FROM code_detail d JOIN code_category k USING (category_id)
                         WHERE k.category_group <> 'QUALITY_GRADE_SYSTEM' LIMIT 1""")
        assert other, "the seed has other code groups"
        r = post_sale(good(c, [(a, 5)], quality_grade_detail_id=str(other[0]["detail_id"])))
        assert r.status_code == 400 and "quality_grade_detail_id" in field_errors(r), r.text
        assert counts(c) == before


# @trace FR-SALE-03
@tc("TC-FR-SALE-03-05-IT")
class TestIdempotency:
    def test_same_key_replays_the_first_response_and_books_once(self, tc, post_sale, good, lot_scene, counts, balance):
        c, (a, b) = lot_scene()
        body = good(c, [(a, 400), (b, 300)])
        key = "k-lot-same-" + c["crop_cycle_id"]
        r1 = post_sale(body, key=key)
        r2 = post_sale(body, key=key)
        assert r1.status_code == 201 and r2.status_code == 201 and r1.json() == r2.json()
        assert counts(c) == (1, 2, 2) and balance(a) == D(200) and balance(b) == D(200)

    def test_same_key_other_body_is_409_idempotency_conflict(self, tc, post_sale, good, lot_scene, counts):
        c, (a, _b) = lot_scene()
        key = "k-lot-diff-" + c["crop_cycle_id"]
        assert post_sale(good(c, [(a, 100)]), key=key).status_code == 201
        r = post_sale(good(c, [(a, 200)]), key=key)
        assert r.status_code == 409 and r.json()["error_code"] == "IDEMPOTENCY_CONFLICT", r.text
        assert counts(c) == (1, 1, 1)

    def test_no_key_is_400(self, tc, post_sale, good, lot_scene, counts):
        c, (a, _b) = lot_scene()
        r = post_sale(good(c, [(a, 100)]), key=None)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
        assert counts(c) == (0, 0, 0)

    def test_a_4xx_is_not_stored_so_the_corrected_body_can_use_the_same_key(
        self, tc, post_sale, good, lot_scene, counts, balance
    ):
        c, (a, _b) = lot_scene()
        key = "k-lot-fix-" + c["crop_cycle_id"]
        bad = good(c, [(a, 100)], sold_qty=999)  # the sum does not match
        assert post_sale(bad, key=key).status_code == 422
        assert counts(c) == (0, 0, 0)
        assert post_sale(good(c, [(a, 100)]), key=key).status_code == 201
        assert counts(c) == (1, 1, 1) and balance(a) == D(500)

    def test_a_retry_with_a_new_key_does_not_book_twice(self, tc, post_sale, good, lot_scene, counts, balance):
        """A lost response retried with a NEW key: the W3 duplicate guard (same content within 10 minutes) answers 409
        CONFLICT; the stock is taken out once."""
        c, (a, b) = lot_scene()
        body = good(c, [(a, 400), (b, 300)])
        assert post_sale(body).status_code == 201
        r = post_sale(body)
        assert r.status_code == 409 and r.json()["error_code"] == "CONFLICT", r.text
        assert counts(c) == (1, 2, 2) and balance(a) == D(200) and balance(b) == D(200)


# @trace FR-SALE-03
@tc("TC-FR-SALE-03-11-IT")
class TestRejections:
    def test_sum_different_from_the_sold_quantity_is_422(self, tc, post_sale, good, lot_scene, counts, balance):
        c, (a, b) = lot_scene(((600, "2027-10-01"), (500, "2027-10-05")))
        r = post_sale(good(c, [(a, 400), (b, 200)], sold_qty=700))  # 600 != 700
        assert r.status_code == 422 and r.json()["error_code"] == "UNPROCESSABLE", r.text
        assert "allocations" in field_errors(r) or "sold_qty" in field_errors(r)
        assert counts(c) == (0, 0, 0) and balance(a) == D(600) and balance(b) == D(500)

    def test_more_than_a_lot_holds_is_rejected_and_nothing_is_booked_for_the_other_lots(
        self, tc, post_sale, good, lot_scene, counts, balance
    ):
        c, (a, b) = lot_scene(((600, "2027-10-01"), (500, "2027-10-05")))
        r = post_sale(good(c, [(b, 100), (a, 700)]))  # A holds 600
        assert r.status_code == OVER_BALANCE_STATUS, r.text
        assert "allocations" in " ".join(field_errors(r))
        assert "600" in r.json()["message"]  # names the balance
        assert counts(c) == (0, 0, 0) and balance(a) == D(600) and balance(b) == D(500)

    def test_the_balance_is_net_of_earlier_sales(self, tc, post_sale, good, lot_scene, balance):
        c, (a, _b) = lot_scene()
        assert post_sale(good(c, [(a, 500)])).status_code == 201
        r = post_sale(good(c, [(a, 101)], buyer_name="다른 구매자"))
        assert r.status_code == OVER_BALANCE_STATUS, r.text
        assert balance(a) == D(100)
        assert post_sale(good(c, [(a, 100)], buyer_name="다른 구매자")).status_code == 201
        assert balance(a) == D(0)

    def test_the_whole_balance_is_sellable_to_the_last_gram(self, tc, post_sale, good, lot_scene, balance):
        c, (a, _b) = lot_scene(((600.5, "2027-10-01"), (1, "2027-10-02")))
        assert post_sale(good(c, [(a, 600.5)])).status_code == 201
        assert balance(a) == D(0)

    def test_the_same_lot_twice_is_422(self, tc, post_sale, good, lot_scene, counts):
        c, (a, _b) = lot_scene()
        r = post_sale(good(c, [(a, 100), (a, 50)]))
        assert r.status_code == 422, r.text
        assert counts(c) == (0, 0, 0)

    def test_a_cancelled_other_cycle_or_unknown_lot_is_422(self, tc, post_sale, good, lot_scene, mk_lot, counts):
        c, (a, _b) = lot_scene()
        dead = mk_lot(c, 100, cancelled=True)
        _other, (foreign, _x) = lot_scene()
        for bad in (dead, foreign, {"storage_lot_id": NOBODY}):
            r = post_sale(good(c, [(a, 10), (bad, 5)]))
            assert r.status_code == 422, (bad, r.text)
        assert counts(c) == (0, 0, 0)

    def test_the_lot_of_another_farm_is_422_and_leaks_nothing(self, tc, post_sale, good, lot_scene, counts, balance):
        c, (a, _b) = lot_scene()
        _cb, (lot_b, _) = lot_scene(farm="B")
        r = post_sale(good(c, [(a, 10), (lot_b, 5)]))
        assert r.status_code == 422, r.text
        assert counts(c) == (0, 0, 0) and balance(lot_b) == D(600)

    def test_two_parallel_sales_cannot_take_the_same_stock_twice(self, tc, client, world, good, lot_scene, balance, rows):
        c, (a, _b) = lot_scene(((600, "2027-10-01"), (500, "2027-10-05")))

        def go(i):
            return client.post("/api/v1/sales-logs", json=good(c, [(a, 400)], buyer_name=f"구매자{i}"),
                               headers={**world["h"]["FARM_OWNER"], "Idempotency-Key": f"k-par-{i}-{c['crop_cycle_id']}"})

        with ThreadPoolExecutor(4) as ex:
            codes = sorted(r.status_code for r in ex.map(go, range(4)))
        assert codes == sorted([201] + [OVER_BALANCE_STATUS] * 3), codes
        assert balance(a) == D(200)
        n = rows("SELECT count(*) AS n FROM sales_log WHERE crop_cycle_id=%s", (c["crop_cycle_id"],))[0]["n"]
        assert n == 1


# @trace FR-SALE-03
@tc("TC-FR-SALE-03-13-IT")
class TestLotCycleMustAllocate:
    def test_a_cycle_with_a_lot_and_no_allocations_is_422(self, tc, post_sale, good, lot_scene, counts):
        c, _ = lot_scene()
        r = post_sale(good(c))
        assert r.status_code == 422 and r.json()["error_code"] == "UNPROCESSABLE", r.text
        assert "allocations" in field_errors(r)
        assert counts(c) == (0, 0, 0)

    def test_an_empty_allocation_list_is_the_same(self, tc, post_sale, good, lot_scene, counts):
        c, _ = lot_scene()
        r = post_sale(good(c, allocations=[]))
        assert r.status_code == 422, r.text
        assert counts(c) == (0, 0, 0)

    def test_allocations_on_a_cycle_without_a_lot_are_422(self, tc, post_sale, good, mk_cycle, mk_harvest, lot_scene, counts):
        c = mk_cycle()
        mk_harvest(c)
        _other, (foreign, _) = lot_scene()
        r = post_sale(good(c, [(foreign, 5)]))
        assert r.status_code == 422, r.text
        assert counts(c) == (0, 0, 0)

    def test_a_cycle_whose_lots_are_all_cancelled_sells_directly(self, tc, post_sale, good, mk_cycle, mk_harvest, mk_lot):
        c = mk_cycle()
        mk_harvest(c)
        mk_lot(c, 100, cancelled=True)
        assert post_sale(good(c, sold_qty=500)).status_code == 201

    def test_without_the_hook_a_lot_cycle_is_still_422(self, tc, no_lot_hook, post_sale, good, lot_scene, counts):
        c, (a, _b) = lot_scene()
        assert post_sale(good(c)).status_code == 422
        r = post_sale(good(c, [(a, 5)]))
        assert r.status_code == 422, r.text
        assert counts(c) == (0, 0, 0)

    def test_a_cycle_without_lots_keeps_the_core_direct_deduction(self, tc, post_sale, good, mk_cycle, mk_harvest, rows):
        c = mk_cycle()
        mk_harvest(c, 3800)
        r = post_sale(good(c, sold_qty=3801))
        assert r.status_code == 422
        r = post_sale(good(c, sold_qty=3800))
        assert r.status_code == 201 and "allocations" not in r.json()
        assert rows("SELECT count(*) AS n FROM sales_lot_allocation a JOIN sales_log s USING (sales_log_id) "
                    "WHERE s.crop_cycle_id=%s", (c["crop_cycle_id"],))[0]["n"] == 0


# @trace FR-SALE-03
@tc("TC-FR-SALE-03-10-IT")
class TestCoreRulesStillApply:
    def test_closed_month_is_409_before_any_allocation_check(self, tc, post_sale, good, lot_scene, lock_month, counts):
        c, (a, _b) = lot_scene()
        lock_month("2027-11")
        r = post_sale(good(c, [(a, 10)], allocations=[{"storage_lot_id": str(a["storage_lot_id"]),
                                                         "allocated_qty": 99999}], sold_qty=99999))
        assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
        assert "재오픈" in r.json()["message"]
        assert counts(c) == (0, 0, 0)

    def test_season_closed_cycle_is_409(self, tc, post_sale, good, lot_scene, lock_season, counts):
        c, (a, _b) = lot_scene()
        lock_season(c)
        r = post_sale(good(c, [(a, 10)]))
        assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
        assert counts(c) == (0, 0, 0)

    @pytest.mark.parametrize("status", ["PLANNED", "CLOSED", "CANCELLED", "FAILED"])
    def test_cycle_state_that_takes_no_sale_is_409(self, tc, status, post_sale, good, lot_scene, counts):
        c, (a, _b) = lot_scene(status=status)
        r = post_sale(good(c, [(a, 10)]))
        assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
        assert counts(c) == (0, 0, 0)

    def test_the_channel_and_buyer_rules_are_the_core_ones(self, tc, post_sale, good, lot_scene, counts):
        c, (a, _b) = lot_scene()
        assert post_sale(good(c, [(a, 10)], sales_channel="NOPE")).status_code == 422
        assert post_sale(good(c, [(a, 10)], sales_channel="OTHER")).status_code == 400  # name required
        assert post_sale(good(c, [(a, 10)], buyer_name="__omit__")).status_code == 400
        assert counts(c) == (0, 0, 0)

    def test_a_linked_order_of_the_cycle_is_kept(self, tc, post_sale, good, order_of, lot_scene):
        c, (a, _b) = lot_scene()
        oid = order_of(c)
        r = post_sale(good(c, [(a, 10)], sales_order_id=oid))
        assert r.status_code == 201 and r.json()["sales_order_id"] == oid


# @trace FR-SALE-03
@tc("TC-FR-SALE-03-03-IT")
class TestPermissions:
    @pytest.mark.parametrize("role", ["FIELD_WORKER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"])
    def test_roles_without_sales_create_are_403(self, tc, role, post_sale, good, lot_scene, counts):
        c, (a, _b) = lot_scene()
        r = post_sale(good(c, [(a, 10)]), role=role)
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
        assert counts(c) == (0, 0, 0)

    def test_field_worker_response_never_shows_money(self, tc, post_sale, good, lot_scene):
        c, (a, _b) = lot_scene()
        r = post_sale(good(c, [(a, 10)]), role="FIELD_WORKER")
        assert r.status_code == 403
        assert "unit_price_amount" not in r.json() and "sales_amount" not in r.json()

    def test_other_farm_and_unaffiliated_users_are_403(self, tc, post_sale, good, lot_scene, world, counts):
        c, (a, _b) = lot_scene()
        for h in (world["h_b"], world["h_lonely"]):
            r = post_sale(good(c, [(a, 10)]), headers=h)
            assert r.status_code == 403, r.text
        assert counts(c) == (0, 0, 0)

    def test_a_farm_query_naming_another_farm_is_403(self, tc, post_sale, good, lot_scene, world, counts):
        c, (a, _b) = lot_scene()
        r = post_sale(good(c, [(a, 10)]), farm_query=str(world["fid_b"]))
        assert r.status_code == 403, r.text
        assert counts(c) == (0, 0, 0)

    def test_a_prep_account_is_403_and_books_nothing(self, tc, post_sale, good, lot_scene, world, counts):
        c, (a, _b) = lot_scene(farm="PREP")
        r = post_sale(good(c, [(a, 10)]), headers=world["h_prep"])
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
        assert counts(c) == (0, 0, 0)


# @trace FR-SALE-03
@tc("TC-FR-SALE-03-10-IT")
def test_the_grade_of_a_sale_is_kept_with_the_sellers_unit_price(tc, post_sale, good, lot_scene, grade_id, rows):
    c, (a, _b) = lot_scene()
    r = post_sale(good(c, [(a, 10)], quality_grade_detail_id=grade_id("GRADE1"), unit_price_amount=3333))
    assert r.status_code == 201, r.text
    assert r.json()["quality_grade_detail_id"] == grade_id("GRADE1") and r.json()["unit_price_amount"] == 3333
    (row,) = rows("SELECT quality_grade_detail_id FROM sales_log WHERE sales_log_id=%s", (r.json()["sales_log_id"],))
    assert str(row["quality_grade_detail_id"]) == grade_id("GRADE1")


# @trace FR-SALE-03
@tc("TC-FR-SALE-03-10-IT")
def test_the_grade_is_optional_in_core_mode_too(tc, post_sale, good, mk_cycle, mk_harvest, grade_id):
    c = mk_cycle()
    mk_harvest(c, 3800)
    r = post_sale(good(c, sold_qty=100, quality_grade_detail_id=grade_id("GRADE1")))
    assert r.status_code == 201 and r.json()["quality_grade_detail_id"] == grade_id("GRADE1"), r.text
