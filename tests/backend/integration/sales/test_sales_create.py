"""POST /sales-logs and POST /sales-orders: registration, validation, channel codes, direct deduction (FR-SALE-06),
permissions, idempotency, closing locks, cycle state, prep account, FIELD_WORKER (FR-SALE-01, 02, 06; ADR-0003,
ADR-0014, ADR-0055, ADR-0069, ADR-0100, ADR-0176).

@trace FR-SALE-01, FR-SALE-02, FR-SALE-06
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

import pytest
from sale_tcmark import NOBODY, field_errors, tc


def _count(rows, cycle, status=None):
    sql = "SELECT count(*) AS n FROM sales_log WHERE crop_cycle_id=%s"
    p: tuple = (cycle["crop_cycle_id"],)
    if status:
        sql += " AND approval_status=%s"
        p += (status,)
    return rows(sql, p)[0]["n"]


# @trace FR-SALE-01, FR-SALE-06
@tc("TC-FR-SALE-01-01-IT", "TC-FR-SALE-06-01-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER", "SALES_MANAGER"])
@pytest.mark.parametrize("named_farm", [False, True])
def test_create_by_permitted_roles(tc, role, named_farm, post_sale, world, stocked, good, rows):
    c = stocked()
    r = post_sale(good(c, sold_qty=100.0, unit_price_amount=100000, sold_at="2027-05-10T09:00:00+09:00"), role=role,
                  farm_query=str(world["fid"]) if named_farm else None)
    assert r.status_code == 201, r.text
    j = r.json()
    assert j["crop_cycle_id"] == c["crop_cycle_id"] and j["sold_at"] == "2027-05-10"
    assert j["sold_qty"] == 100.0 and j["unit_price_amount"] == 100000 and j["sales_amount"] == 10000000
    assert j["approval_status"] == "PENDING" and j["sales_order_id"] is None and j["approved_by"] is None
    (row,) = rows("SELECT * FROM sales_log WHERE sales_log_id=%s", (j["sales_log_id"],))
    uid = world["users"][role]["app_user_id"]
    assert row["sales_amount"] == Decimal(10000000) and str(row["created_by"]) == str(uid)
    assert row["quality_grade_detail_id"] is None
    (a,) = rows("SELECT * FROM audit_log WHERE entity_type='sales_log' AND entity_id=%s AND action_type='CREATE'",
                (j["sales_log_id"],))
    assert str(a["performed_by"]) == str(uid) and a["actor_role"] == role


# @trace FR-SALE-01
@tc("TC-FR-SALE-01-07-IT")
def test_registers_buyer_qty_price_date_and_computes_amount(tc, post_sale, stocked, good, rows):
    c = stocked(3800)
    r = post_sale(good(c))
    assert r.status_code == 201, r.text
    j = r.json()
    assert j["buyer_name"] == "무안농협" and j["sales_channel"] == "AUCTION_MARKET" and j["sold_at"] == "2027-11-02"
    assert j["sales_amount"] == 2500000 and j["approval_status"] == "PENDING"
    assert j["updated_at"]


# @trace FR-SALE-01, FR-SALE-06
@tc("TC-FR-SALE-01-02-IT", "TC-FR-SALE-06-02-IT")
@pytest.mark.parametrize("missing", ["crop_cycle_id", "sold_qty", "unit_price_amount", "buyer_name", "sold_at"])
def test_missing_required_field_is_400(tc, missing, post_sale, stocked, good, rows):
    c = stocked()
    r = post_sale(good(c, **{missing: "__omit__"}))
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert missing in field_errors(r)
    assert _count(rows, c) == 0


# @trace FR-SALE-01, FR-SALE-06
@tc("TC-FR-SALE-01-02-IT", "TC-FR-SALE-06-02-IT")
@pytest.mark.parametrize(
    ("over", "bad"),
    [
        ({"crop_cycle_id": "not-a-uuid"}, "crop_cycle_id"),
        ({"crop_cycle_id": 5}, "crop_cycle_id"),
        ({"sold_qty": -1}, "sold_qty"),
        ({"sold_qty": 0}, "sold_qty"),
        ({"sold_qty": "abc"}, "sold_qty"),
        ({"sold_qty": True}, "sold_qty"),
        ({"sold_qty": None}, "sold_qty"),
        ({"unit_price_amount": -1}, "unit_price_amount"),
        ({"unit_price_amount": "x"}, "unit_price_amount"),
        ({"unit_price_amount": None}, "unit_price_amount"),
        ({"buyer_name": ""}, "buyer_name"),
        ({"buyer_name": "   "}, "buyer_name"),
        ({"buyer_name": None}, "buyer_name"),
        ({"buyer_name": "x" * 201}, "buyer_name"),
        ({"sold_at": "2027-13-40"}, "sold_at"),
        ({"sold_at": "tomorrow"}, "sold_at"),
        ({"sold_at": 20271102}, "sold_at"),
        ({"sold_at": "1999-01-01"}, "sold_at"),
        ({"sales_order_id": "not-a-uuid"}, "sales_order_id"),
        ({"approval_status": "CONFIRMED"}, "approval_status"),  # server-owned
        ({"sales_amount": 5}, "sales_amount"),  # server-calculated
        ({"approved_by": NOBODY}, "approved_by"),
    ],
)
def test_format_and_range_violations_are_400(tc, over, bad, post_sale, stocked, good, rows):
    c = stocked()
    r = post_sale(good(c, **over))
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert bad in field_errors(r)
    assert _count(rows, c) == 0


@pytest.mark.parametrize("body", [[], "x", 5, None])
@tc("TC-FR-SALE-01-02-IT")
def test_non_object_body_is_400(tc, body, post_sale):
    r = post_sale(body)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text


# @trace FR-SALE-01
@tc("TC-FR-SALE-01-08-IT")
@pytest.mark.parametrize("code", ["DIRECT", "AUCTION_MARKET", "WHOLESALE_MARKET", "ONLINE"])
def test_the_four_plain_channel_codes_are_accepted(tc, code, post_sale, stocked, good):
    r = post_sale(good(stocked(), sales_channel=code))
    assert r.status_code == 201 and r.json()["sales_channel"] == code, r.text


# @trace FR-SALE-01
@tc("TC-FR-SALE-01-08-IT")
@pytest.mark.parametrize("code", ["AUCTION", "auction_market", "테스트", "", "OTHER2"])
def test_unknown_channel_code_is_422(tc, code, post_sale, stocked, good, rows):
    c = stocked()
    r = post_sale(good(c, sales_channel=code))
    assert r.status_code == 422 and r.json()["error_code"] == "UNPROCESSABLE", r.text
    assert "sales_channel" in field_errors(r)
    assert _count(rows, c) == 0


# @trace FR-SALE-01
@tc("TC-FR-SALE-01-08-IT")
def test_missing_channel_is_400(tc, post_sale, stocked, good, rows):
    c = stocked()
    r = post_sale(good(c, sales_channel="__omit__"))
    assert r.status_code == 400 and "sales_channel" in field_errors(r), r.text
    r = post_sale(good(c, sales_channel=None))
    assert r.status_code == 400 and "sales_channel" in field_errors(r), r.text
    assert _count(rows, c) == 0


# @trace FR-SALE-01
@tc("TC-FR-SALE-01-08-IT")
@pytest.mark.parametrize("name", ["__omit__", None, "", "   "])
def test_other_channel_needs_a_name(tc, name, post_sale, stocked, good, rows):
    c = stocked()
    r = post_sale(good(c, sales_channel="OTHER", sales_channel_name=name))
    assert r.status_code == 400 and "sales_channel_name" in field_errors(r), r.text
    assert _count(rows, c) == 0


# @trace FR-SALE-01
@tc("TC-FR-SALE-01-08-IT")
def test_other_channel_with_name_is_accepted_and_name_is_audited(tc, post_sale, stocked, good, rows):
    c = stocked()
    r = post_sale(good(c, sales_channel="OTHER", sales_channel_name="산지 직거래장"))
    assert r.status_code == 201, r.text
    j = r.json()
    assert j["sales_channel"] == "OTHER" and j["sales_channel_name"] == "산지 직거래장"
    (a,) = rows("SELECT after_value FROM audit_log WHERE entity_type='sales_log' AND entity_id=%s "
                "AND action_type='CREATE'", (j["sales_log_id"],))
    assert a["after_value"]["sales_channel_name"] == "산지 직거래장"  # no column yet: the audit row keeps it


# @trace FR-SALE-01
@tc("TC-FR-SALE-01-08-IT")
def test_channel_name_with_a_plain_channel_is_400(tc, post_sale, stocked, good):
    r = post_sale(good(stocked(), sales_channel="DIRECT", sales_channel_name="x"))
    assert r.status_code == 400 and "sales_channel_name" in field_errors(r), r.text


# @trace FR-SALE-01
@tc("TC-FR-SALE-01-09-IT")
def test_cycle_is_required_and_key_is_required(tc, post_sale, stocked, good, rows):
    c = stocked()
    r = post_sale(good(c, crop_cycle_id="__omit__"))
    assert r.status_code == 400 and "crop_cycle_id" in field_errors(r), r.text
    r = post_sale(good(c), key=None)
    assert r.status_code == 400 and "Idempotency-Key" in field_errors(r), r.text
    assert _count(rows, c) == 0


# @trace FR-SALE-01, FR-SALE-06
@tc("TC-FR-SALE-01-09-IT", "TC-FR-SALE-01-03-IT", "TC-FR-SALE-06-03-IT")
def test_same_key_same_body_replays_the_first_response_and_sells_once(tc, post_sale, stocked, good, rows):
    c = stocked()
    body = good(c)
    r1 = post_sale(body, key="same-key-1-" + c["crop_cycle_id"])
    r2 = post_sale(body, key="same-key-1-" + c["crop_cycle_id"])
    assert r1.status_code == 201 and r2.status_code == 201
    assert r1.json() == r2.json()
    assert _count(rows, c) == 1
    assert len(rows("SELECT 1 FROM audit_log WHERE entity_type='sales_log' AND entity_id=%s",
                    (r1.json()["sales_log_id"],))) == 1


# @trace FR-SALE-01, FR-SALE-06
@tc("TC-FR-SALE-01-03-IT", "TC-FR-SALE-06-03-IT")
def test_same_key_other_body_is_409_idempotency_conflict(tc, post_sale, stocked, good, rows):
    c = stocked()
    assert post_sale(good(c), key="k-conf-" + c["crop_cycle_id"]).status_code == 201
    r = post_sale(good(c, sold_qty=5), key="k-conf-" + c["crop_cycle_id"])
    assert r.status_code == 409 and r.json()["error_code"] == "IDEMPOTENCY_CONFLICT", r.text
    assert _count(rows, c) == 1


# @trace FR-SALE-01, FR-SALE-06
@tc("TC-FR-SALE-01-03-IT", "TC-FR-SALE-06-03-IT")
def test_a_4xx_is_not_stored_so_the_fixed_request_can_reuse_the_key(tc, post_sale, stocked, good, rows):
    c = stocked()
    assert post_sale(good(c, sold_qty=-1), key="k-fix-" + c["crop_cycle_id"]).status_code == 400
    r = post_sale(good(c), key="k-fix-" + c["crop_cycle_id"])
    assert r.status_code == 201, r.text
    assert _count(rows, c) == 1


# @trace FR-SALE-01, FR-SALE-06
@tc("TC-FR-SALE-01-03-IT", "TC-FR-SALE-06-03-IT")
def test_concurrent_duplicate_with_the_same_key_sells_once(tc, client, world, stocked, good, rows):
    c = stocked()
    body = good(c)

    def go(_):
        return client.post("/api/v1/sales-logs", json=body, headers={**world["h"]["FARM_OWNER"],
                                                                     "Idempotency-Key": "k-par-" + c["crop_cycle_id"]})

    with ThreadPoolExecutor(4) as ex:
        codes = sorted(r.status_code for r in ex.map(go, range(4)))
    assert codes.count(201) >= 1 and set(codes) <= {201, 409}, codes
    assert _count(rows, c) == 1


# @trace FR-SALE-01, FR-SALE-06
@tc("TC-FR-SALE-01-03-IT", "TC-FR-SALE-06-03-IT")
def test_new_key_retry_after_a_lost_response_does_not_sell_twice(tc, post_sale, stocked, good, rows):
    """WO-304 step 7: the first response is lost, the client retries with a NEW key. Business duplicate guard: the same
    content again within the guard window is 409 CONFLICT, the stock is deducted once (RESULT assumption)."""
    c = stocked()
    body = good(c)
    assert post_sale(body, key="lost-1-" + c["crop_cycle_id"]).status_code == 201
    r = post_sale(body, key="lost-2-" + c["crop_cycle_id"])
    assert r.status_code == 409 and r.json()["error_code"] == "CONFLICT", r.text
    assert _count(rows, c) == 1
    # a visibly different sale is not a duplicate
    assert post_sale(good(c, sold_qty=1001), key="other-" + c["crop_cycle_id"]).status_code == 201
    assert _count(rows, c) == 2


# @trace FR-SALE-01, FR-SALE-06
@tc("TC-FR-SALE-01-04-IT", "TC-FR-SALE-06-04-IT")
@pytest.mark.parametrize("role", ["FIELD_WORKER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"])
def test_roles_without_the_permission_are_403(tc, role, post_sale, stocked, good, rows):
    c = stocked()
    r = post_sale(good(c), role=role)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    assert _count(rows, c) == 0


# @trace FR-SALE-01, FR-SALE-06
@tc("TC-FR-SALE-01-04-IT", "TC-FR-SALE-06-04-IT")
def test_other_farm_unknown_cycle_and_no_membership_are_403(tc, post_sale, stocked, mk_cycle, good, world, rows):
    c = stocked()
    cb = stocked(farm="B")
    for headers in (world["h_b"], world["h_lonely"]):
        r = post_sale(good(c), headers=headers)
        assert r.status_code == 403, r.text
    r = post_sale(good(cb))  # farm A owner on farm B's cycle
    assert r.status_code == 403, r.text
    r = post_sale(good(c), farm_query=str(world["fid_b"]))  # a farm in the query that is not the cycle's
    assert r.status_code == 403, r.text
    r = post_sale(good(c, crop_cycle_id="2099-X0001-RICE-V0001-TRANSPLANT_GENERAL-0001"))
    assert r.status_code == 403, r.text
    assert _count(rows, c) == 0 and _count(rows, cb) == 0


# @trace FR-SALE-01
@tc("TC-FR-SALE-01-04-IT")
def test_unauthenticated_is_401(tc, client, stocked, good):
    r = client.post("/api/v1/sales-logs", json=good(stocked()), headers={"Idempotency-Key": "k-anon"})
    assert r.status_code == 401


# @trace FR-SALE-01
@tc("TC-FR-SALE-01-04-IT")
def test_prep_account_is_403(tc, post_sale, mk_cycle, mk_harvest, good, world, rows):
    c = mk_cycle(farm="PREP")
    mk_harvest(c)
    r = post_sale(good(c), headers=world["h_prep"])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    assert _count(rows, c) == 0


# @trace FR-SALE-06
@tc("TC-FR-SALE-06-08-IT")
def test_direct_deduction_from_the_cycle_sellable_quantity_without_lots(tc, post_sale, get_sales, stocked, good, rows):
    c = stocked(3800)
    assert rows("SELECT count(*) AS n FROM storage_lot WHERE crop_cycle_id=%s", (c["crop_cycle_id"],))[0]["n"] == 0
    r = post_sale(good(c, sold_qty=1000))
    assert r.status_code == 201, r.text
    assert r.json()["remaining_sellable_qty"] == 2800
    assert rows("SELECT count(*) AS n FROM sales_lot_allocation a JOIN sales_log s USING (sales_log_id) "
                "WHERE s.crop_cycle_id=%s", (c["crop_cycle_id"],))[0]["n"] == 0
    lst = get_sales({"crop_cycle_id": c["crop_cycle_id"]})
    assert lst.status_code == 200 and lst.json()["remaining_sellable_qty"] == 2800


# @trace FR-SALE-06
@tc("TC-FR-SALE-06-09-IT")
def test_more_than_the_remaining_quantity_is_422_and_cancelled_sales_do_not_count(
    tc, post_sale, cancel_sale, stocked, good, rows
):
    c = stocked(3800)
    first = post_sale(good(c, sold_qty=1000))
    assert first.status_code == 201
    r = post_sale(good(c, sold_qty=3000))  # remaining 2,800
    assert r.status_code == 422 and r.json()["error_code"] == "UNPROCESSABLE", r.text
    assert "sold_qty" in field_errors(r)
    assert _count(rows, c) == 1
    assert cancel_sale(first.json()["sales_log_id"], {"reason": "오입력"}).status_code == 200
    r = post_sale(good(c, sold_qty=3000))
    assert r.status_code == 201, r.text


# @trace FR-SALE-06
@tc("TC-FR-SALE-06-09-IT")
def test_selling_exactly_the_remaining_quantity_is_allowed_then_nothing_is_left(tc, post_sale, stocked, good):
    c = stocked("100.5")
    assert post_sale(good(c, sold_qty="100.5")).status_code == 201
    r = post_sale(good(c, sold_qty="0.001", buyer_name="다른곳"))
    assert r.status_code == 422, r.text


# @trace FR-SALE-06
@tc("TC-FR-SALE-06-09-IT")
def test_a_cycle_without_harvest_cannot_sell(tc, post_sale, mk_cycle, good, rows):
    c = mk_cycle()
    r = post_sale(good(c))
    assert r.status_code == 422 and "sold_qty" in field_errors(r), r.text
    assert _count(rows, c) == 0


# @trace FR-SALE-06
@tc("TC-FR-SALE-06-09-IT")
def test_cancelled_harvest_is_not_sellable_stock(tc, post_sale, mk_cycle, mk_harvest, good, rows):
    c = mk_cycle()
    mk_harvest(c, marketable=500)
    mk_harvest(c, marketable=700, cancelled_at="2027-05-11T00:00:00+00:00", cancel_reason="x")
    assert post_sale(good(c, sold_qty=600)).status_code == 422
    assert post_sale(good(c, sold_qty=500)).status_code == 201


# @trace FR-SALE-06
@tc("TC-FR-SALE-06-09-IT")
def test_parallel_sales_cannot_oversell_the_cycle(tc, client, world, stocked, good, rows):
    c = stocked(1000)

    def go(i):
        return client.post("/api/v1/sales-logs", json=good(c, sold_qty=600, buyer_name=f"구매자{i}"),
                           headers={**world["h"]["FARM_OWNER"], "Idempotency-Key": f"k-over-{i}-{c['crop_cycle_id']}"})

    with ThreadPoolExecutor(4) as ex:
        codes = sorted(r.status_code for r in ex.map(go, range(4)))
    assert codes == [201, 422, 422, 422], codes
    assert _count(rows, c) == 1


# @trace FR-SALE-06
@tc("TC-FR-SALE-06-08-IT")
def test_a_cycle_with_a_storage_lot_must_sell_through_lots_not_direct(tc, post_sale, stocked, good, rf, rows):
    """ADR-0055: the direct-deduction model is for cycles without a storage lot; lot sales are W4 (WO-409).
    WO-409: the W3 409 CONFLICT became 422 UNPROCESSABLE (case SALE-03-13, API spec Extended section 6)."""
    c = stocked(3800)
    rf.insert("storage_lot", crop_cycle_id=c["crop_cycle_id"])
    r = post_sale(good(c))
    assert r.status_code == 422 and r.json()["error_code"] == "UNPROCESSABLE", r.text
    assert _count(rows, c) == 0


# @trace FR-SALE-06
@tc("TC-FR-SALE-06-08-IT")
def test_a_cancelled_storage_lot_does_not_block_direct_sales(tc, post_sale, stocked, good, rf):
    c = stocked(3800)
    rf.insert("storage_lot", crop_cycle_id=c["crop_cycle_id"], cancelled_at="2027-05-11T00:00:00+00:00",
              cancel_reason="x")
    assert post_sale(good(c)).status_code == 201


# @trace FR-SALE-01
@tc("TC-FR-SALE-01-01-IT")
@pytest.mark.parametrize("status", ["PLANNED", "CLOSED", "CANCELLED", "FAILED"])
def test_cycle_status_that_takes_no_sale_is_409(tc, status, post_sale, stocked, good, rows):
    c = stocked(status=status)
    r = post_sale(good(c))
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert _count(rows, c) == 0


# @trace FR-SALE-01
@tc("TC-FR-SALE-01-01-IT")
@pytest.mark.parametrize("status", ["IN_PROGRESS", "HARVESTED"])
def test_cycle_status_that_takes_a_sale(tc, status, post_sale, stocked, good):
    assert post_sale(good(stocked(status=status))).status_code == 201


# @trace FR-SALE-01
@tc("TC-FR-SALE-01-01-IT")
def test_closed_month_is_409_closed_period_with_reopen_guidance(tc, post_sale, lock_month, stocked, good, rows):
    c = stocked()
    lock_month("2027-11")
    r = post_sale(good(c, sold_at="2027-11-02"))
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    assert "재오픈" in r.json()["message"]
    assert _count(rows, c) == 0
    assert post_sale(good(c, sold_at="2027-12-02")).status_code == 201  # the month, not the farm, is locked


# @trace FR-SALE-01
@tc("TC-FR-SALE-01-01-IT")
def test_season_closed_cycle_is_409_closed_period(tc, post_sale, lock_season, stocked, good):
    c = stocked()
    lock_season(c)
    r = post_sale(good(c))
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text


# @trace FR-SALE-01
@tc("TC-FR-SALE-01-01-IT")
def test_field_worker_gets_403_with_or_without_money_fields_and_never_a_body_with_prices(
    tc, post_sale, get_sales, stocked, good
):
    """ADR-0176 sec. 2: a FIELD_WORKER holds no SALES permission; sending a price or an amount is 403 too."""
    c = stocked()
    for body in (good(c), good(c, unit_price_amount=1, sales_amount=1)):
        r = post_sale(body, role="FIELD_WORKER")
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", r.text
    r = get_sales({"crop_cycle_id": c["crop_cycle_id"]}, role="FIELD_WORKER")
    assert r.status_code == 403, r.text
    assert "unit_price_amount" not in r.text and "sales_amount" not in r.text


# ---- sales orders (FR-SALE-02) ---------------------------------------------------------------------------------

def _order(c, **over):
    b = {"crop_cycle_id": c["crop_cycle_id"], "buyer_name": "무안농협", "ordered_qty": 2000,
         "order_price_amount": 2400, "order_date": "2027-10-20"}
    b.update(over)
    return {k: v for k, v in b.items() if not (isinstance(v, str) and v == "__omit__")}


# @trace FR-SALE-02
@tc("TC-FR-SALE-02-01-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER", "SALES_MANAGER"])
@pytest.mark.parametrize("named_farm", [False, True])
def test_order_by_permitted_roles(tc, role, named_farm, post_order, world, stocked, rows):
    c = stocked()
    r = post_order(_order(c), role=role, farm_query=str(world["fid"]) if named_farm else None)
    assert r.status_code == 201, r.text
    j = r.json()
    assert j["crop_cycle_id"] == c["crop_cycle_id"] and j["buyer_name"] == "무안농협" and j["status"] == "OPEN"
    assert j["ordered_qty"] == 2000 and j["order_price_amount"] == 2400 and j["order_date"] == "2027-10-20"
    (row,) = rows("SELECT * FROM sales_order WHERE sales_order_id=%s", (j["sales_order_id"],))
    assert str(row["created_by"]) == str(world["users"][role]["app_user_id"])
    (a,) = rows("SELECT * FROM audit_log WHERE entity_type='sales_order' AND entity_id=%s AND action_type='CREATE'",
                (j["sales_order_id"],))
    assert a["actor_role"] == role


# @trace FR-SALE-02
@tc("TC-FR-SALE-02-02-IT")
@pytest.mark.parametrize("missing", ["crop_cycle_id", "buyer_name", "ordered_qty", "order_price_amount"])
def test_order_missing_required_field_is_400(tc, missing, post_order, stocked, rows):
    c = stocked()
    r = post_order(_order(c, **{missing: "__omit__"}))
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert missing in field_errors(r)
    assert rows("SELECT count(*) AS n FROM sales_order WHERE crop_cycle_id=%s", (c["crop_cycle_id"],))[0]["n"] == 0


# @trace FR-SALE-02
@tc("TC-FR-SALE-02-02-IT")
@pytest.mark.parametrize(
    ("over", "bad"),
    [
        ({"crop_cycle_id": "not-a-uuid"}, "crop_cycle_id"),
        ({"buyer_name": ""}, "buyer_name"),
        ({"ordered_qty": -1}, "ordered_qty"),
        ({"ordered_qty": 0}, "ordered_qty"),
        ({"order_price_amount": -1}, "order_price_amount"),
        ({"order_date": "2027-02-30"}, "order_date"),
        ({"status": "FULFILLED"}, "status"),
    ],
)
def test_order_format_violations_are_400(tc, over, bad, post_order, stocked, rows):
    c = stocked()
    r = post_order(_order(c, **over))
    assert r.status_code == 400 and bad in field_errors(r), r.text
    assert rows("SELECT count(*) AS n FROM sales_order WHERE crop_cycle_id=%s", (c["crop_cycle_id"],))[0]["n"] == 0


# @trace FR-SALE-02
@tc("TC-FR-SALE-02-03-IT")
@pytest.mark.parametrize("role", ["FIELD_WORKER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"])
def test_order_roles_without_the_permission_are_403(tc, role, post_order, stocked, rows):
    c = stocked()
    r = post_order(_order(c), role=role)
    assert r.status_code == 403, r.text
    assert rows("SELECT count(*) AS n FROM sales_order WHERE crop_cycle_id=%s", (c["crop_cycle_id"],))[0]["n"] == 0


# @trace FR-SALE-02
@tc("TC-FR-SALE-02-03-IT")
def test_order_other_farm_and_prep_account_are_403(tc, post_order, stocked, mk_cycle, world):
    c = stocked()
    assert post_order(_order(c), headers=world["h_b"]).status_code == 403
    assert post_order(_order(c), headers=world["h_lonely"]).status_code == 403
    assert post_order(_order(c), farm_query=str(world["fid_b"])).status_code == 403
    assert post_order(_order(mk_cycle(farm="PREP")), headers=world["h_prep"]).status_code == 403


# @trace FR-SALE-02
@tc("TC-FR-SALE-02-06-IT")
def test_a_sale_can_be_linked_to_an_order_or_not(tc, post_order, post_sale, get_sales, stocked, good):
    c = stocked()
    o = post_order(_order(c))
    assert o.status_code == 201, o.text
    oid = o.json()["sales_order_id"]
    linked = post_sale(good(c, sales_order_id=oid))
    assert linked.status_code == 201 and linked.json()["sales_order_id"] == oid, linked.text
    plain = post_sale(good(c, sold_qty=10))
    assert plain.status_code == 201 and plain.json()["sales_order_id"] is None
    items = {i["sales_log_id"]: i for i in get_sales({"crop_cycle_id": c["crop_cycle_id"]}).json()["items"]}
    assert items[linked.json()["sales_log_id"]]["sales_order_id"] == oid
    assert items[plain.json()["sales_log_id"]]["sales_order_id"] is None


# @trace FR-SALE-02
@tc("TC-FR-SALE-02-06-IT")
def test_linking_an_order_of_another_cycle_or_unknown_or_cancelled_is_400(
    tc, post_order, post_sale, stocked, good, rf, rows
):
    c, other = stocked(), stocked()
    foreign = post_order(_order(other)).json()["sales_order_id"]
    for oid in (foreign, NOBODY):
        r = post_sale(good(c, sales_order_id=oid))
        assert r.status_code == 400 and "sales_order_id" in field_errors(r), r.text
    cancelled = rf.insert("sales_order", crop_cycle_id=c["crop_cycle_id"], status="CANCELLED")
    r = post_sale(good(c, sales_order_id=str(cancelled["sales_order_id"])))
    assert r.status_code == 400 and "sales_order_id" in field_errors(r), r.text
    assert _count(rows, c) == 0
