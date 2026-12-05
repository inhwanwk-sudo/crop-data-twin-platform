"""POST/GET /materials/stock: purchase, inbound, adjustment, balance, history, cash purchase cost, close lock, scope
(FR-MATERIAL-04; ADR-0054, ADR-0066, ADR-0077, ADR-0097, ADR-0110).

Not a money/approval endpoint of API spec 0.5.3 (the list has sales, settlement, close and cost allocation only), so no
Idempotency-Key is used; a repeated purchase is a real second purchase.

@trace FR-MATERIAL-04
"""
from __future__ import annotations

from decimal import Decimal

import pytest
from stk_tcmark import STOCK, USAGES, field_errors, tc

ALLOWED = ["FARM_OWNER", "FARM_MANAGER"]
DENIED = ["FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]


def _count(rows, farm_id) -> int:
    return rows("SELECT count(*) AS n FROM material_stock_txn WHERE farm_business_id=%s", (farm_id,))[0]["n"]


# @trace FR-MATERIAL-04
@tc("TC-FR-MATERIAL-04-01-IT")
@pytest.mark.parametrize("role", ALLOWED)
def test_get_stock_with_the_permission(tc, role, world, post_stock, get_stock, stock_body):
    name = f"조회용비료{role[5:8].lower()}"
    post_stock(world["h"]["FARM_OWNER"], stock_body(world["fid"], material_name=name))
    r = get_stock(world["h"][role], {"farm_business_id": str(world["fid"])})
    assert r.status_code == 200, r.text
    j = r.json()
    assert isinstance(j["items"], list) and isinstance(j["transactions"], list)
    item = next(i for i in j["items"] if i["material_name_key"] == name)
    assert float(item["balance_qty"]) == 100 and item["unit"] == "kg" and item["material_type"] == "FERTILIZER"
    assert item["safety_status"] == "NO_BASELINE" and item["qty_by_txn_type"]["PURCHASE"] == 100


# @trace FR-MATERIAL-04
@tc("TC-FR-MATERIAL-04-02-IT")
@pytest.mark.parametrize("role", ALLOWED)
@pytest.mark.parametrize("named_farm", [False, True])
def test_post_stock_creates_the_ledger_row_and_an_audit_row(tc, role, named_farm, world, post_stock, stock_body, rows):
    before = _count(rows, world["fid"])
    name = f"등록비료{role[5:8].lower()}{int(named_farm)}"
    r = post_stock(world["h"][role], stock_body(world["fid"], material_name=name),
                   params={"farm_business_id": str(world["fid"])} if named_farm else None)
    assert r.status_code == 201, r.text
    j = r.json()
    assert j["txn_type"] == "PURCHASE" and float(j["txn_qty"]) == 100 and j["material_name_key"] == name
    assert j["material_type"] == "FERTILIZER" and float(j["balance_qty"]) == 100 and j["txn_date"] == "2027-05-10"
    (row,) = rows("SELECT * FROM material_stock_txn WHERE stock_txn_id=%s", (j["stock_txn_id"],))
    assert row["txn_qty"] == Decimal(100) and row["unit"] == "kg" and row["material_type"] == "FERTILIZER"
    assert row["material_name_key"] == name and row["related_input_usage_id"] is None
    assert row["created_by"] == world["users"][role]["app_user_id"]
    assert _count(rows, world["fid"]) == before + 1
    (aud,) = rows("SELECT * FROM audit_log WHERE entity_type='material_stock_txn' AND entity_id=%s",
                  (j["stock_txn_id"],))
    assert aud["action_type"] == "CREATE" and aud["actor_role"] == role and aud["after_value"]["txn_qty"] == 100


# @trace FR-MATERIAL-04
@tc("TC-FR-MATERIAL-04-03-IT")
def test_post_stock_validation_is_400_and_changes_nothing(tc, world, post_stock, stock_body, rows):
    h = world["h"]["FARM_OWNER"]
    before = _count(rows, world["fid"])
    good = stock_body(world["fid"])
    for name in ("farm_business_id", "material_type", "material_name", "txn_type", "txn_qty", "unit"):
        body = {k: v for k, v in good.items() if k != name}
        r = post_stock(h, body)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (name, r.text)
        assert name in field_errors(r), (name, r.text)
    bad = [
        ("farm_business_id", "not-a-uuid"), ("material_type", ""), ("material_type", 7), ("material_name", ""),
        ("material_name", "x" * 201), ("txn_type", "BOGUS"), ("txn_type", ""), ("txn_qty", "abc"), ("txn_qty", True),
        ("txn_qty", 0), ("txn_qty", -1), ("unit", ""), ("unit_price_amount", -1), ("unit_price_amount", "x"),
        ("txn_date", "2027-13-40"), ("txn_date", "yesterday"),
    ]
    for name, value in bad:
        r = post_stock(h, {**good, name: value})
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (name, value, r.text)
        assert name in field_errors(r), (name, value, r.text)
    # a down-adjustment needs a reason; stock-in may not be negative; no unknown fields
    r = post_stock(h, {**good, "txn_type": "ADJUSTMENT", "txn_qty": -5})
    assert r.status_code == 400 and "reason" in field_errors(r), r.text
    r = post_stock(h, {**good, "txn_type": "INBOUND", "txn_qty": -5})
    assert r.status_code == 400 and "txn_qty" in field_errors(r), r.text
    r = post_stock(h, {**good, "txn_type": "ADJUSTMENT", "txn_qty": 0, "reason": "x"})
    assert r.status_code == 400 and "txn_qty" in field_errors(r), r.text
    r = post_stock(h, {**good, "related_input_usage_id": world["fid"]})
    assert r.status_code == 400, r.text
    r = post_stock(h, {**good, "crop_cycle_id": "2027-F1-RICE-V1-TRANSPLANT_GENERAL-0001", "txn_type": "INBOUND"})
    assert r.status_code == 400 and "crop_cycle_id" in field_errors(r), r.text  # only a purchase has a cash cost
    # outside the fixed values: 422 (ADR-0077 / API spec section 0.0.x), DISPOSAL and USAGE_DEDUCTION are refused
    r = post_stock(h, {**good, "material_type": "MACHINE"})
    assert r.status_code == 422 and "material_type" in field_errors(r), r.text
    for refused in ("DISPOSAL", "USAGE_DEDUCTION"):
        r = post_stock(h, {**good, "txn_type": refused, "txn_qty": 1})
        assert r.status_code == 422 and "txn_type" in field_errors(r), (refused, r.text)
    assert _count(rows, world["fid"]) == before


# @trace FR-MATERIAL-04
@tc("TC-FR-MATERIAL-04-04-IT")
def test_stock_permission_matrix_roles_and_other_accounts(tc, client, world, post_stock, get_stock, stock_body, rows):
    fid = str(world["fid"])
    before = _count(rows, world["fid"])
    for role in DENIED:
        h = world["h"][role]
        r = get_stock(h, {"farm_business_id": fid})
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, r.text)
        r = post_stock(h, stock_body(world["fid"]))
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, r.text)
        r = post_stock(h, stock_body(world["fid"]), params={"farm_business_id": fid})
        assert r.status_code == 403, (role, r.text)
    # the owner of another farm, and an account without any membership
    for h in (world["h_b"], world["h_lonely"]):
        assert get_stock(h, {"farm_business_id": fid}).status_code == 403
        assert post_stock(h, stock_body(world["fid"])).status_code == 403
        assert post_stock(h, stock_body(world["fid"]), params={"farm_business_id": fid}).status_code == 403
    # a farm named in the query that differs from the body's farm is refused, even for an owner of both
    r = post_stock(world["h"]["FARM_OWNER"], stock_body(world["fid"]), params={"farm_business_id": str(world["fid_b"])})
    assert r.status_code == 403, r.text
    # no token
    assert client.get(STOCK, params={"farm_business_id": fid}).status_code == 401
    assert client.post(STOCK, json=stock_body(world["fid"])).status_code == 401
    # a farm is required for reading
    r = get_stock(world["h"]["FARM_OWNER"], {})
    assert r.status_code == 400 and "farm_business_id" in field_errors(r), r.text
    assert _count(rows, world["fid"]) == before


# @trace FR-MATERIAL-04
@tc("TC-FR-MATERIAL-04-07-IT")
def test_inbound_100_then_use_30_leaves_70_with_history(tc, farm, post_stock, get_stock, stock_body, use_material,
                                                         mk_cycle, rows):
    h = farm["h"]["FARM_OWNER"]
    assert post_stock(h, stock_body(farm["fid"], txn_type="INBOUND", unit_price_amount=None,
                                    material_name="입고비료")).status_code == 201
    cycle = mk_cycle(farm["fid"])
    r = use_material(h, farm["owner"], cycle, "입고 비료", 30, unit="kg")  # same item: key ignores the space
    assert r.status_code == 201, r.text
    j = get_stock(h, {"farm_business_id": str(farm["fid"]), "material_type": "FERTILIZER",
                      "material_name_key": "입고비료"}).json()
    assert len(j["items"]) == 1, j
    item = j["items"][0]
    assert float(item["balance_qty"]) == 70 and item["qty_by_txn_type"] == {"INBOUND": 100, "USAGE_DEDUCTION": -30}
    kinds = sorted((t["txn_type"], float(t["txn_qty"])) for t in j["transactions"])
    assert kinds == [("INBOUND", 100.0), ("USAGE_DEDUCTION", -30.0)]
    usage = next(t for t in j["transactions"] if t["txn_type"] == "USAGE_DEDUCTION")
    assert usage["related_input_usage_id"] == r.json()["input_usage_id"]
    # key filter normalises its input; other types / other keys / other farms see nothing
    q = {"farm_business_id": str(farm["fid"])}
    assert get_stock(h, {**q, "material_name_key": "입고 비료"}).json()["items"][0]["balance_qty"] == 70
    assert get_stock(h, {**q, "material_type": "PESTICIDE"}).json()["items"] == []
    assert get_stock(h, {**q, "material_name_key": "다른품목"}).json()["items"] == []
    r = get_stock(h, {**q, "material_type": "MACHINE"})
    assert r.status_code == 422, r.text


# @trace FR-MATERIAL-04
@tc("TC-FR-MATERIAL-04-08-IT")
def test_history_changes_only_by_correction_or_cancel_never_by_delete(tc, client, farm, post_stock, get_stock,
                                                                       stock_body, use_material, mk_cycle, rows):
    h = farm["h"]["FARM_OWNER"]
    post_stock(h, stock_body(farm["fid"], txn_type="INBOUND", unit_price_amount=None, material_name="정정비료"))
    cycle = mk_cycle(farm["fid"])
    usage = use_material(h, farm["owner"], cycle, "정정비료", 30).json()
    uid = usage["input_usage_id"]
    q = {"farm_business_id": str(farm["fid"]), "material_name_key": "정정비료"}
    assert float(get_stock(h, q).json()["items"][0]["balance_qty"]) == 70
    # quantity correction (FR-MATERIAL-07) re-computes the balance, the deduction row is updated in place
    r = client.patch(f"{USAGES}/{uid}", json={"quantity": 10, "reason": "수량 정정"}, headers=h)
    assert r.status_code == 200, r.text
    assert float(get_stock(h, q).json()["items"][0]["balance_qty"]) == 90
    # cancel correction (quantity 0): the row stays, the balance is back to the stock-in
    r = client.patch(f"{USAGES}/{uid}", json={"quantity": 0, "reason": "품목 오류"}, headers=h)
    assert r.status_code == 200, r.text
    j = get_stock(h, q).json()
    assert float(j["items"][0]["balance_qty"]) == 100
    assert len(j["transactions"]) == 2  # nothing was deleted: the zeroed deduction is still in the history
    # a stock error is corrected with a signed ADJUSTMENT row, which is added, never an edit or a delete
    r = post_stock(h, stock_body(farm["fid"], txn_type="ADJUSTMENT", txn_qty=-4, unit_price_amount=None,
                                 material_name="정정비료", reason="실사 차이"))
    assert r.status_code == 201, r.text
    j = get_stock(h, q).json()
    assert float(j["items"][0]["balance_qty"]) == 96 and len(j["transactions"]) == 3
    # no edit / delete endpoint exists on the ledger
    some = j["transactions"][0]["stock_txn_id"]
    for method in ("delete", "patch", "put"):
        assert getattr(client, method)(f"{STOCK}/{some}", headers=h).status_code in (404, 405)
    assert client.delete(STOCK, headers=h).status_code in (404, 405)
    assert len(rows("SELECT 1 FROM material_stock_txn WHERE farm_business_id=%s", (farm["fid"],))) == 3


# @trace FR-MATERIAL-04
def test_adjustment_is_audited_with_its_reason_and_may_not_hide_in_a_closed_month(world, post_stock, stock_body, rows,
                                                                                  rf):
    h = world["h"]["FARM_OWNER"]
    r = post_stock(h, stock_body(world["fid"], txn_type="ADJUSTMENT", txn_qty=-1, unit_price_amount=None,
                                 material_name="감사비료", reason="실사 차이"))
    assert r.status_code == 201, r.text
    (aud,) = rows("SELECT * FROM audit_log WHERE entity_type='material_stock_txn' AND entity_id=%s",
                  (r.json()["stock_txn_id"],))
    assert aud["reason"] == "실사 차이"
    (row,) = rows("SELECT note FROM material_stock_txn WHERE stock_txn_id=%s", (r.json()["stock_txn_id"],))
    assert row["note"] == "실사 차이"
    # closed month (by txn_date): 409 CLOSED_PERIOD with the reopen guidance, nothing written
    cp = rf.insert("close_period", farm_business_id=world["fid"], close_type="MONTHLY_CLOSE",
                   period_year_month="2027-11")
    n = _count(rows, world["fid"])
    r = post_stock(h, stock_body(world["fid"], txn_date="2027-11-15"))
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD" and "재오픈" in r.json()["message"], r.text
    assert _count(rows, world["fid"]) == n
    assert post_stock(h, stock_body(world["fid"], txn_date="2027-12-01")).status_code == 201  # another month
    rows("UPDATE close_period SET is_active = FALSE WHERE close_period_id=%s", (cp["close_period_id"],))
    assert post_stock(h, stock_body(world["fid"], txn_date="2027-11-15")).status_code == 201  # reopened


# @trace FR-MATERIAL-04
def test_item_key_unit_and_farm_decide_which_rows_add_up(farm, world, post_stock, get_stock, stock_body):
    h = farm["h"]["FARM_OWNER"]
    for name, qty in (("비료A", 10), ("비료 A", 5), (" 비료A ", 1), ("ＦＥＲＴ", 7), ("fert", 3)):
        assert post_stock(h, stock_body(farm["fid"], material_name=name, txn_qty=qty)).status_code == 201
    post_stock(h, stock_body(farm["fid"], material_name="비료A", txn_qty=2, unit="포대"))
    post_stock(h, stock_body(farm["fid"], material_name="비료A", txn_qty=9, material_type="OTHER"))
    items = get_stock(h, {"farm_business_id": str(farm["fid"])}).json()["items"]
    by = {(i["material_type"], i["material_name_key"], i["unit"]): float(i["balance_qty"]) for i in items}
    assert by == {("FERTILIZER", "비료a", "kg"): 16.0, ("FERTILIZER", "비료a", "포대"): 2.0,
                  ("OTHER", "비료a", "kg"): 9.0, ("FERTILIZER", "fert", "kg"): 10.0}, by
    # another farm sees none of it
    assert get_stock(world["h_b"], {"farm_business_id": str(world["fid_b"])}).json()["items"] == []


# @trace FR-MATERIAL-04
def test_going_below_zero_is_allowed_with_a_warning(farm, post_stock, stock_body):
    h = farm["h"]["FARM_OWNER"]
    post_stock(h, stock_body(farm["fid"], txn_qty=5, material_name="부족비료"))
    r = post_stock(h, stock_body(farm["fid"], txn_type="ADJUSTMENT", txn_qty=-8, material_name="부족비료",
                                 reason="실사"))
    assert r.status_code == 201, r.text
    j = r.json()
    assert float(j["balance_qty"]) == -3 and any(w["code"] == "NEGATIVE_STOCK" for w in j["warnings"])


# @trace FR-MATERIAL-04, FR-MATERIAL-03
@tc("TC-FR-MATERIAL-03-07-UT")
def test_purchase_with_a_cycle_writes_the_cash_cost_on_the_purchase_day_and_stock_use_none(
    tc, farm, post_stock, stock_body, use_material, mk_cycle, rows
):
    h = farm["h"]["FARM_OWNER"]
    cycle = mk_cycle(farm["fid"])
    r = post_stock(h, stock_body(farm["fid"], txn_qty=100, unit_price_amount=1000, txn_date="2027-04-01",
                                 crop_cycle_id=cycle["crop_cycle_id"], material_name="현금비료"))
    assert r.status_code == 201, r.text
    j = r.json()
    assert j["crop_cycle_id"] == cycle["crop_cycle_id"] and float(j["cost_amount"]) == 100000
    (cost,) = rows("SELECT * FROM cost_log WHERE cost_log_id=%s", (j["cost_log_id"],))
    assert cost["recognition_basis"] == "CASH" and cost["cost_origin"] == "DIRECT" and cost["amount"] == Decimal(100000)
    assert str(cost["incurred_date"]) == "2027-04-01" and cost["cost_category"] == "MATERIAL"
    assert cost["source_table"] == "material_stock_txn" and str(cost["source_id"]) == j["stock_txn_id"]
    assert cost["crop_cycle_id"] == cycle["crop_cycle_id"] and cost["cancelled_at"] is None
    # the usage of the same stock is management cost only: still exactly one CASH row for this purchase
    use_material(h, farm["owner"], cycle, "현금비료", 40, price=1000)
    cash = rows("SELECT amount FROM cost_log WHERE crop_cycle_id=%s AND recognition_basis='CASH'",
                (cycle["crop_cycle_id"],))
    mgmt = rows("SELECT amount FROM cost_log WHERE crop_cycle_id=%s AND recognition_basis='MANAGEMENT'",
                (cycle["crop_cycle_id"],))
    assert [c["amount"] for c in cash] == [Decimal(100000)] and [m["amount"] for m in mgmt] == [Decimal(40000)]
    # a purchase without price still books the row at 0 and says so
    r = post_stock(h, stock_body(farm["fid"], unit_price_amount=None, crop_cycle_id=cycle["crop_cycle_id"]))
    assert r.status_code == 201 and float(r.json()["cost_amount"]) == 0
    assert any(w["code"] == "UNIT_PRICE_MISSING" for w in r.json()["warnings"])


# @trace FR-MATERIAL-04, FR-MATERIAL-03
def test_purchase_without_a_cycle_has_no_cost_row_and_a_foreign_cycle_is_refused(
    farm, world, post_stock, stock_body, mk_cycle, rows, rf
):
    h = farm["h"]["FARM_OWNER"]
    r = post_stock(h, stock_body(farm["fid"]))
    assert r.status_code == 201 and r.json()["cost_log_id"] is None
    assert any(w["code"] == "COST_NOT_ATTRIBUTED" for w in r.json()["warnings"])
    assert rows("SELECT 1 FROM cost_log WHERE source_table='material_stock_txn' AND source_id=%s",
                (r.json()["stock_txn_id"],)) == []
    other = mk_cycle(world["fid_b"])
    n = _count(rows, farm["fid"])
    r = post_stock(h, stock_body(farm["fid"], crop_cycle_id=other["crop_cycle_id"]))
    assert r.status_code == 403, r.text  # same answer as for an unknown id: no hint across accounts
    r = post_stock(h, stock_body(farm["fid"], crop_cycle_id="2027-NOPE-RICE-V1-TRANSPLANT_GENERAL-0001"))
    assert r.status_code == 403, r.text
    mine = mk_cycle(farm["fid"])
    rf.insert("close_period", farm_business_id=farm["fid"], crop_cycle_id=mine["crop_cycle_id"],
              close_type="SEASON_CLOSE")
    r = post_stock(h, stock_body(farm["fid"], crop_cycle_id=mine["crop_cycle_id"]))
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    assert _count(rows, farm["fid"]) == n + 0


# @trace FR-MATERIAL-04
def test_a_failing_cost_insert_rolls_back_the_ledger_row_and_audit(farm, post_stock, stock_body, mk_cycle, rows,
                                                                   monkeypatch):
    from app.modules.material_stock import service

    def boom(*a, **k):
        raise RuntimeError("cost insert failed")

    monkeypatch.setattr(service, "_insert_cash_cost", boom)
    h = farm["h"]["FARM_OWNER"]
    cycle = mk_cycle(farm["fid"])
    r = post_stock(h, stock_body(farm["fid"], crop_cycle_id=cycle["crop_cycle_id"], material_name="롤백비료"))
    assert r.status_code == 500
    assert _count(rows, farm["fid"]) == 0
    assert rows("SELECT 1 FROM audit_log WHERE entity_type='material_stock_txn' AND after_value->>'farm_business_id'=%s",
                (str(farm["fid"]),)) == []
