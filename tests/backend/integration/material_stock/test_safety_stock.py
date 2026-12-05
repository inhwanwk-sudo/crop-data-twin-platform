"""Safety stock: GET/POST/PATCH /materials/safety-stocks, shortage status in the stock view, the one shortage alert
(FR-MATERIAL-08; ADR-0054 pattern C, ADR-0066, ADR-0077).

The API spec has no cancel endpoint for safety stock; a baseline is replaced by PATCH (new row, old row closed).

@trace FR-MATERIAL-08
"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest
from stk_tcmark import SAFETY, field_errors, tc

ALLOWED = ["FARM_OWNER", "FARM_MANAGER"]
DENIED = ["FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]


def _today() -> date:
    """Evaluated at call time (a module constant goes stale when the run crosses midnight)."""
    return date.today()



def _body(fid, **over) -> dict:
    b = {"farm_business_id": str(fid), "material_type": "FERTILIZER", "material_name": "요소비료", "unit": "kg",
         "min_qty": 50, "effective_start_date": "2027-05-10"}
    b.update(over)
    return b


@pytest.fixture()
def post_safety(client):
    return lambda h, body, params=None: client.post(SAFETY, json=body, headers=h, params=params)


@pytest.fixture()
def patch_safety(client):
    return lambda h, sid, body, params=None: client.patch(f"{SAFETY}/{sid}", json=body, headers=h, params=params)


def _rows_of(rows, fid):
    return rows("SELECT * FROM material_safety_stock WHERE farm_business_id=%s ORDER BY effective_start_date, created_at",
                (fid,))


# @trace FR-MATERIAL-08
@tc("TC-FR-MATERIAL-08-01-IT")
@pytest.mark.parametrize("role", ALLOWED)
def test_get_safety_stocks_lists_the_effective_rows(tc, role, farm, client, post_safety, patch_safety):
    h = farm["h"]["FARM_OWNER"]
    a = post_safety(h, _body(farm["fid"], effective_start_date="2026-01-01")).json()
    post_safety(h, _body(farm["fid"], material_name="살충제", material_type="PESTICIDE", min_qty=2, unit="L"))
    patch_safety(h, a["material_safety_stock_id"], {"min_qty": 80, "reason": "기준 상향"})  # closes row a
    r = client.get(SAFETY, params={"farm_business_id": str(farm["fid"])}, headers=farm["h"][role])
    assert r.status_code == 200, r.text
    items = r.json()["items"]
    assert sorted((i["material_type"], i["material_name_key"], float(i["min_qty"])) for i in items) == [
        ("FERTILIZER", "요소비료", 80.0), ("PESTICIDE", "살충제", 2.0)]
    assert all(i["effective_end_date"] is None for i in items)  # the closed row is history, not "effective"
    r = client.get(SAFETY, params={"farm_business_id": str(farm["fid"]), "material_type": "PESTICIDE"},
                   headers=farm["h"][role])
    assert [i["material_name"] for i in r.json()["items"]] == ["살충제"]
    assert client.get(SAFETY, params={"farm_business_id": str(farm["fid"]), "material_type": "X"},
                      headers=farm["h"][role]).status_code == 422
    for key in ("material_safety_stock_id", "material_type", "material_name", "material_name_key", "unit", "min_qty",
                "effective_start_date", "effective_end_date"):
        assert key in items[0]


# @trace FR-MATERIAL-08
@tc("TC-FR-MATERIAL-08-05-IT")
@pytest.mark.parametrize("role", ALLOWED)
@pytest.mark.parametrize("named_farm", [False, True])
def test_post_safety_stock_creates_the_row_with_a_server_made_key(tc, role, named_farm, farm, post_safety, rows):
    r = post_safety(farm["h"][role], _body(farm["fid"], material_name=" 요소 비료 (46%) "),
                    params={"farm_business_id": str(farm["fid"])} if named_farm else None)
    assert r.status_code == 201, r.text
    j = r.json()
    assert j["material_name_key"] == "요소비료(46%)" and j["material_name"] == "요소 비료 (46%)"
    assert float(j["min_qty"]) == 50 and j["effective_start_date"] == "2027-05-10" and j["effective_end_date"] is None
    (row,) = _rows_of(rows, farm["fid"])
    assert row["material_name_key"] == "요소비료(46%)" and row["material_type"] == "FERTILIZER"
    assert row["created_by"] == farm["owner" if role == "FARM_OWNER" else "manager"]["app_user_id"]
    (aud,) = rows("SELECT * FROM audit_log WHERE entity_type='material_safety_stock' AND entity_id=%s",
                  (j["material_safety_stock_id"],))
    assert aud["action_type"] == "CREATE"


# @trace FR-MATERIAL-08
@tc("TC-FR-MATERIAL-08-06-IT")
def test_post_safety_stock_validation_is_400_and_changes_nothing(tc, farm, post_safety, rows):
    h = farm["h"]["FARM_OWNER"]
    good = _body(farm["fid"])
    for name in ("farm_business_id", "material_type", "material_name", "unit", "min_qty"):
        r = post_safety(h, {k: v for k, v in good.items() if k != name})
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (name, r.text)
        assert name in field_errors(r), (name, r.text)
    bad = [("farm_business_id", "not-a-uuid"), ("material_type", ""), ("material_name", ""), ("unit", ""),
           ("min_qty", -1), ("min_qty", "abc"), ("min_qty", True), ("effective_start_date", "2027-02-30"),
           ("effective_start_date", "soon")]
    for name, value in bad:
        r = post_safety(h, {**good, name: value})
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (name, value, r.text)
        assert name in field_errors(r), (name, value, r.text)
    r = post_safety(h, {**good, "material_name_key": "x"})  # the key is server made, never taken from a body
    assert r.status_code == 400, r.text
    r = post_safety(h, {**good, "material_type": "MACHINE"})
    assert r.status_code == 422 and "material_type" in field_errors(r), r.text
    assert _rows_of(rows, farm["fid"]) == []


# @trace FR-MATERIAL-08
@tc("TC-FR-MATERIAL-08-07-IT")
def test_safety_stock_permission_matrix(tc, client, world, post_safety, patch_safety, rf, rows):
    fid = str(world["fid"])
    row = rf.insert("material_safety_stock", farm_business_id=world["fid"], material_name="권한", unit="kg",
                    min_qty=1, effective_start_date=date(2027, 1, 1))
    sid = row["material_safety_stock_id"]
    n = len(_rows_of(rows, world["fid"]))
    for role in DENIED:
        h = world["h"][role]
        r = client.get(SAFETY, params={"farm_business_id": fid}, headers=h)
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, r.text)
        assert post_safety(h, _body(world["fid"])).status_code == 403
        assert patch_safety(h, sid, {"min_qty": 9, "reason": "x"}).status_code == 403
    for h in (world["h_b"], world["h_lonely"]):
        assert client.get(SAFETY, params={"farm_business_id": fid}, headers=h).status_code == 403
        assert post_safety(h, _body(world["fid"])).status_code == 403
        assert patch_safety(h, sid, {"min_qty": 9, "reason": "x"}).status_code == 403
        assert patch_safety(h, sid, {"min_qty": 9, "reason": "x"}, params={"farm_business_id": fid}).status_code == 403
    # an unknown id is the same 403 as another account's id; a non-uuid path is a plain 404
    nobody = "00000000-0000-0000-0000-000000000000"
    assert patch_safety(world["h"]["FARM_OWNER"], nobody, {"min_qty": 9, "reason": "x"}).status_code == 403
    assert patch_safety(world["h"]["FARM_OWNER"], "nope", {"min_qty": 9, "reason": "x"}).status_code == 404
    # a farm named in the query that is not the row's farm
    r = patch_safety(world["h"]["FARM_OWNER"], sid, {"min_qty": 9, "reason": "x"},
                     params={"farm_business_id": str(world["fid_b"])})
    assert r.status_code == 403
    assert client.get(SAFETY, params={"farm_business_id": fid}).status_code == 401
    assert len(_rows_of(rows, world["fid"])) == n


# @trace FR-MATERIAL-08
@tc("TC-FR-MATERIAL-08-02-IT")
@pytest.mark.parametrize("role", ALLOWED)
@pytest.mark.parametrize("named_farm", [False, True])
def test_patch_creates_a_new_row_and_closes_the_old_one(tc, role, named_farm, farm, post_safety, patch_safety, rows):
    created = post_safety(farm["h"]["FARM_OWNER"], _body(farm["fid"], effective_start_date="2026-01-01")).json()
    old_id = created["material_safety_stock_id"]
    r = patch_safety(farm["h"][role], old_id, {"min_qty": 100.5, "reason": "기준 상향"},
                     params={"farm_business_id": str(farm["fid"])} if named_farm else None)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["material_safety_stock_id"] != old_id and j["previous_safety_stock_id"] == old_id
    assert float(j["min_qty"]) == 100.5 and j["material_name_key"] == created["material_name_key"]
    assert j["effective_end_date"] is None and j["effective_start_date"] == _today().isoformat()
    old, new = _rows_of(rows, farm["fid"])
    assert old["min_qty"] == Decimal(50) and old["effective_end_date"] == _today() - timedelta(days=1)  # old row kept
    assert new["min_qty"] == Decimal("100.5") and new["effective_start_date"] == _today()
    assert new["reason"] == "기준 상향" and new["unit"] == "kg" and new["material_type"] == "FERTILIZER"
    # the closed row can no longer be replaced; only the open one can
    r = patch_safety(farm["h"][role], old_id, {"min_qty": 1, "reason": "again"})
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert len(_rows_of(rows, farm["fid"])) == 2


# @trace FR-MATERIAL-08
def test_a_row_started_today_is_replaced_from_tomorrow_and_the_item_key_cannot_change(farm, post_safety,
                                                                                         patch_safety, rows):
    h = farm["h"]["FARM_OWNER"]
    created = post_safety(h, _body(farm["fid"], effective_start_date=_today().isoformat())).json()
    r = patch_safety(h, created["material_safety_stock_id"], {"min_qty": 60, "reason": "당일 변경"})
    assert r.status_code == 200, r.text
    assert r.json()["effective_start_date"] == (_today() + timedelta(days=1)).isoformat()
    old, new = _rows_of(rows, farm["fid"])
    assert old["effective_end_date"] == _today() and new["effective_start_date"] == _today() + timedelta(days=1)
    for forbidden in ({"material_name": "x"}, {"unit": "포대"}, {"material_type": "OTHER"}, {"material_name_key": "x"}):
        r = patch_safety(h, new["material_safety_stock_id"], {"min_qty": 61, "reason": "x", **forbidden})
        assert r.status_code == 400, (forbidden, r.text)


# @trace FR-MATERIAL-08
@tc("TC-FR-MATERIAL-08-03-IT")
def test_patch_validation_is_400_and_changes_nothing(tc, farm, post_safety, patch_safety, rows):
    h = farm["h"]["FARM_OWNER"]
    sid = post_safety(h, _body(farm["fid"])).json()["material_safety_stock_id"]
    for name in ("min_qty", "reason"):
        body = {k: v for k, v in {"min_qty": 100, "reason": "테스트 사유"}.items() if k != name}
        r = patch_safety(h, sid, body)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (name, r.text)
        assert name in field_errors(r), (name, r.text)
    for body in ({"min_qty": -1, "reason": "x"}, {"min_qty": "abc", "reason": "x"}, {"min_qty": 1, "reason": ""},
                 {"min_qty": 1, "reason": "   "}, {"min_qty": None, "reason": "x"}, {"min_qty": 1, "reason": None},
                 {"min_qty": True, "reason": "x"}, {}):
        r = patch_safety(h, sid, body)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (body, r.text)
    assert len(_rows_of(rows, farm["fid"])) == 1


# @trace FR-MATERIAL-08
@tc("TC-FR-MATERIAL-08-04-IT")
def test_patch_needs_a_reason_and_leaves_one_audit_row_with_before_and_after(tc, farm, post_safety, patch_safety,
                                                                             rows):
    h = farm["h"]["FARM_MANAGER"]
    sid = post_safety(h, _body(farm["fid"], effective_start_date="2026-01-01")).json()["material_safety_stock_id"]
    assert patch_safety(h, sid, {"min_qty": 70}).status_code == 400
    assert rows("SELECT 1 FROM audit_log WHERE entity_type='material_safety_stock' AND action_type='UPDATE'"
                " AND entity_id=%s", (sid,)) == []
    r = patch_safety(h, sid, {"min_qty": 70, "reason": "수확기 대비 상향"})
    assert r.status_code == 200, r.text
    (aud,) = rows("SELECT * FROM audit_log WHERE entity_type='material_safety_stock' AND action_type='UPDATE'"
                  " AND entity_id=%s", (sid,))
    assert aud["performed_by"] == farm["manager"]["app_user_id"] and aud["actor_role"] == "FARM_MANAGER"
    assert aud["reason"] == "수확기 대비 상향"
    assert aud["before_value"]["min_qty"] == 50 and aud["before_value"]["effective_end_date"] is None
    assert aud["after_value"]["min_qty"] == 70
    assert aud["after_value"]["material_safety_stock_id"] == r.json()["material_safety_stock_id"]
    assert aud["after_value"]["previous_effective_end_date"] == (_today() - timedelta(days=1)).isoformat()


# @trace FR-MATERIAL-08
@tc("TC-FR-MATERIAL-08-11-IT")
def test_a_baseline_is_set_per_class_item_key_and_unit_and_a_duplicate_is_409(tc, farm, post_safety, rows):
    h = farm["h"]["FARM_OWNER"]
    r = post_safety(h, _body(farm["fid"], material_name="비료 A", min_qty=50, effective_start_date="2027-06-01"))
    assert r.status_code == 201, r.text
    # the same key (spacing and case do not matter), class and unit, same start day: 409
    for name in ("비료A", " 비료  a "):
        r = post_safety(h, _body(farm["fid"], material_name=name, effective_start_date="2027-06-01"))
        assert r.status_code == 409 and r.json()["error_code"] == "CONFLICT", (name, r.text)
    assert len(_rows_of(rows, farm["fid"])) == 1
    # another unit, another class: separate baselines
    assert post_safety(h, _body(farm["fid"], material_name="비료A", unit="포대", min_qty=3,
                                effective_start_date="2027-06-01")).status_code == 201
    assert post_safety(h, _body(farm["fid"], material_name="비료A", material_type="OTHER",
                                effective_start_date="2027-06-01")).status_code == 201
    # a later start replaces the open row: it is closed the day before
    r = post_safety(h, _body(farm["fid"], material_name="비료A", min_qty=70, effective_start_date="2027-07-01"))
    assert r.status_code == 201, r.text
    first = next(x for x in _rows_of(rows, farm["fid"]) if x["material_name"] == "비료 A")
    assert first["effective_end_date"] == date(2027, 6, 30)
    # an earlier start than the open baseline would rewrite history: refused
    r = post_safety(h, _body(farm["fid"], material_name="비료A", min_qty=1, effective_start_date="2027-06-15"))
    assert r.status_code == 409, r.text
    # the same text in another farm is independent
    other = rows("SELECT count(*) AS n FROM material_safety_stock WHERE farm_business_id <> %s AND material_name='비료 A'",
                 (farm["fid"],))
    assert other[0]["n"] == 0


# @trace FR-MATERIAL-08
def test_start_date_defaults_to_today(farm, post_safety):
    body = {k: v for k, v in _body(farm["fid"]).items() if k != "effective_start_date"}
    r = post_safety(farm["h"]["FARM_OWNER"], body)
    assert r.status_code == 201 and r.json()["effective_start_date"] == _today().isoformat(), r.text
    assert post_safety(farm["h"]["FARM_OWNER"], body).status_code == 409  # same key, same start day


# @trace FR-MATERIAL-08
@tc("TC-FR-MATERIAL-08-13-IT")
def test_other_unit_is_not_judged_and_is_shown_as_unit_check_without_an_alert(tc, farm, post_safety, post_stock,
                                                                              get_stock, stock_body, rows):
    h = farm["h"]["FARM_OWNER"]
    post_safety(h, _body(farm["fid"], effective_start_date=_today().isoformat(), min_qty=50, unit="kg"))
    # stock is kept in 포대 (the baseline is in kg): no judgement, UNIT_CHECK
    post_stock(h, stock_body(farm["fid"], material_name="요소비료", unit="포대", txn_qty=100))
    r = post_stock(h, stock_body(farm["fid"], material_name="요소비료", unit="포대", txn_qty=-80,
                                 txn_type="ADJUSTMENT", reason="사용분 반영"))
    assert r.status_code == 201 and r.json()["safety_status"] == "UNIT_CHECK", r.text
    item = get_stock(h, {"farm_business_id": str(farm["fid"])}).json()["items"][0]
    assert item["unit"] == "포대" and item["safety_status"] == "UNIT_CHECK" and item["min_qty"] is None
    assert rows("SELECT 1 FROM notification_log WHERE notification_type='MATERIAL_LOW_STOCK' AND recipient_user_id=%s",
                (farm["owner"]["app_user_id"],)) == []


# @trace FR-MATERIAL-08
def test_stock_view_status_follows_the_effective_baseline(farm, post_safety, post_stock, get_stock, stock_body):
    h = farm["h"]["FARM_OWNER"]
    post_stock(h, stock_body(farm["fid"], material_name="요소비료", txn_qty=60))
    post_stock(h, stock_body(farm["fid"], material_name="살충제", material_type="PESTICIDE", unit="L", txn_qty=1))
    post_safety(h, _body(farm["fid"], effective_start_date="2026-01-01", min_qty=50))  # open since 2027
    q = {"farm_business_id": str(farm["fid"])}
    by = {i["material_name_key"]: i for i in get_stock(h, q).json()["items"]}
    # a baseline that starts after today is not effective yet
    future = (_today() + timedelta(days=30)).isoformat()
    post_safety(h, _body(farm["fid"], material_name="살충제", material_type="PESTICIDE", unit="L", min_qty=5,
                         effective_start_date=future))
    by = {i["material_name_key"]: i for i in get_stock(h, q).json()["items"]}
    assert by["요소비료"]["safety_status"] == "OK" and float(by["요소비료"]["min_qty"]) == 50
    assert by["살충제"]["safety_status"] == "NO_BASELINE"
    post_stock(h, stock_body(farm["fid"], material_name="요소비료", txn_qty=-20, txn_type="ADJUSTMENT", reason="실사"))
    by = {i["material_name_key"]: i for i in get_stock(h, q).json()["items"]}
    assert by["요소비료"]["safety_status"] == "LOW" and float(by["요소비료"]["balance_qty"]) == 40


# @trace FR-MATERIAL-08
@tc("TC-FR-MATERIAL-08-12-IT")
def test_use_that_drops_below_the_baseline_raises_one_shortage_alert(tc, farm, post_safety, post_stock, stock_body,
                                                                     use_material, mk_cycle, rows):
    """60 kg in stock, baseline 50, 20 kg used through the real usage API -> one notification_log row (ADR-0066 #4).

    The usage API is WO-205's router: the alert is raised by ``material_stock.notify_after_decrease`` that must be
    called from there (shared file, see RESULT-WO-206). This test fails until that call is wired.
    """
    h = farm["h"]["FARM_OWNER"]
    post_safety(h, _body(farm["fid"], effective_start_date=_today().isoformat(), min_qty=50, material_name="알림비료"))
    post_stock(h, stock_body(farm["fid"], material_name="알림비료", txn_qty=60, unit_price_amount=None))
    cycle = mk_cycle(farm["fid"])
    q = ("SELECT * FROM notification_log WHERE notification_type='MATERIAL_LOW_STOCK' AND related_entity_id IN "
         "(SELECT material_safety_stock_id FROM material_safety_stock WHERE farm_business_id=%s)")
    assert rows(q, (farm["fid"],)) == []
    assert use_material(h, farm["owner"], cycle, "알림비료", 20).status_code == 201  # 60 -> 40 (< 50)
    sent = rows(q, (farm["fid"],))
    assert len(sent) == 2 and {s["recipient_user_id"] for s in sent} == {
        farm["owner"]["app_user_id"], farm["manager"]["app_user_id"]}, sent  # FARM_OWNER + FARM_MANAGER, one each
    assert all(s["delivery_status"] == "PENDING" and s["trigger_domain"] == "OTHER" for s in sent)
    assert use_material(h, farm["owner"], cycle, "알림비료", 5).status_code == 201  # already short: no new alert
    assert len(rows(q, (farm["fid"],))) == 2


# @trace FR-MATERIAL-08
def test_shortage_alert_hook_fires_once_when_the_balance_crosses_and_never_for_stock_in(
    farm, post_safety, post_stock, stock_body, rows
):
    h = farm["h"]["FARM_OWNER"]
    post_safety(h, _body(farm["fid"], effective_start_date=_today().isoformat(), min_qty=50, material_name="훅비료"))
    q = ("SELECT * FROM notification_log WHERE notification_type='MATERIAL_LOW_STOCK' AND related_entity_id IN "
         "(SELECT material_safety_stock_id FROM material_safety_stock WHERE farm_business_id=%s)")
    post_stock(h, stock_body(farm["fid"], material_name="훅비료", txn_qty=60))  # stock in: never alerts
    assert rows(q, (farm["fid"],)) == []
    r = post_stock(h, stock_body(farm["fid"], material_name="훅비료", txn_qty=-20, txn_type="ADJUSTMENT",
                                 reason="실사"))  # 60 -> 40: crosses (ADR-0066: a decrease by adjustment alerts)
    assert r.status_code == 201, r.text
    assert len(rows(q, (farm["fid"],))) == 2  # owner + manager
    post_stock(h, stock_body(farm["fid"], material_name="훅비료", txn_qty=-5, txn_type="ADJUSTMENT", reason="실사"))
    assert len(rows(q, (farm["fid"],))) == 2  # already short: no flood
    post_stock(h, stock_body(farm["fid"], material_name="훅비료", txn_qty=100))  # back above, then below again
    post_stock(h, stock_body(farm["fid"], material_name="훅비료", txn_qty=-100, txn_type="ADJUSTMENT", reason="실사"))
    assert len(rows(q, (farm["fid"],))) == 4  # a new fall is a new alert
    msgs = {s["message"] for s in rows(q, (farm["fid"],))}
    assert all("원" not in m and "금액" not in m for m in msgs)  # no money in a notification body (FR-AUTH-04)


# @trace FR-MATERIAL-08
def test_a_usage_correction_that_lowers_stock_below_the_baseline_alerts_once(
    client, farm, post_safety, post_stock, stock_body, use_material, mk_cycle, rows
):
    from stk_tcmark import USAGES

    h = farm["h"]["FARM_OWNER"]
    post_safety(h, _body(farm["fid"], effective_start_date=_today().isoformat(), min_qty=50, material_name="정정알림"))
    post_stock(h, stock_body(farm["fid"], material_name="정정알림", txn_qty=60, unit_price_amount=None))
    cycle = mk_cycle(farm["fid"])
    uid = use_material(h, farm["owner"], cycle, "정정알림", 5).json()["input_usage_id"]  # 55: still above
    q = ("SELECT * FROM notification_log WHERE notification_type='MATERIAL_LOW_STOCK' AND related_entity_id IN "
         "(SELECT material_safety_stock_id FROM material_safety_stock WHERE farm_business_id=%s)")
    assert rows(q, (farm["fid"],)) == []
    assert client.patch(f"{USAGES}/{uid}", json={"quantity": 20, "reason": "정정"}, headers=h).status_code == 200
    assert len(rows(q, (farm["fid"],))) == 2  # 55 -> 40
    assert client.patch(f"{USAGES}/{uid}", json={"quantity": 30, "reason": "다시"}, headers=h).status_code == 200
    assert client.patch(f"{USAGES}/{uid}", json={"quantity": 0, "reason": "취소"}, headers=h).status_code == 200
    assert len(rows(q, (farm["fid"],))) == 2  # lowering the usage raises stock: no alert; already short: no flood
