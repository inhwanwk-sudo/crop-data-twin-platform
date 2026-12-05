"""PATCH /material-usages/{id}: correction with reason, cost and stock cascade, zero correction, close lock, scope, and
the public service functions (FR-MATERIAL-07; ADR-0054 pattern B, ADR-0057, ADR-0110).

@trace FR-MATERIAL-07
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from mat_tcmark import NOBODY, USAGES, field_errors, tc


def _make(post_mat, scene, good, author="FARM_OWNER", log_date=date(2027, 5, 10), **over):
    c, log = scene(author=author, log_date=log_date)
    r = post_mat(log, good(**over))
    assert r.status_code == 201, r.text
    return c, log, r.json()


def _chain(rows, uid):
    (u,) = rows("SELECT * FROM input_usage WHERE input_usage_id=%s", (uid,))
    (cost,) = rows("SELECT * FROM cost_log WHERE source_table='input_usage' AND source_id=%s", (uid,))
    (stock,) = rows("SELECT * FROM material_stock_txn WHERE related_input_usage_id=%s", (uid,))
    return u, cost, stock


# @trace FR-MATERIAL-07
@tc("TC-FR-MATERIAL-07-01-IT", "TC-FR-MATERIAL-07-08-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER"])  # WO-209b: a FIELD_WORKER may not send money (ADR-0176 section 2); his flow is in work_log_edit/test_wle_wo209b.py
@pytest.mark.parametrize("named_farm", [False, True])
def test_correction_recalculates_usage_cost_and_stock_in_one_transaction(tc, role, named_farm, post_mat, patch_mat,
                                                                          world, scene, good, rows):
    _c, _log, usage = _make(post_mat, scene, good, author=role)  # FIELD_WORKER corrects his own log only
    uid = usage["input_usage_id"]
    r = patch_mat(uid, {"quantity": 15, "reason": "수량 오입력 정정"}, role=role,
                  farm_query=str(world["fid"]) if named_farm else None)
    assert r.status_code == 200, r.text
    j = r.json()
    assert float(j["quantity"]) == 15 and j["input_usage_id"] == uid and j["is_cancelled"] is False
    u, cost, stock = _chain(rows, uid)
    assert u["quantity"] == Decimal(15) and u["total_cost_amount"] == Decimal(22500)  # 15 x 1500
    assert cost["amount"] == Decimal(22500) and cost["cancelled_at"] is None
    assert stock["txn_qty"] == Decimal(-15) and stock["txn_type"] == "USAGE_DEDUCTION"
    assert u["updated_at"] > u["created_at"]
    if role == "FIELD_WORKER":
        assert "total_cost_amount" not in j and "unit_price_amount" not in j
    else:
        assert float(j["total_cost_amount"]) == 22500
    # price, unit and price type
    r = patch_mat(uid, {"unit_price_amount": 2000, "unit": "포", "unit_price_type": "STANDARD", "reason": "단가 정정"},
                  role=role)
    assert r.status_code == 200, r.text
    u, cost, stock = _chain(rows, uid)
    assert u["total_cost_amount"] == Decimal(30000) and u["unit"] == "포" and u["unit_price_type"] == "STANDARD"
    assert cost["amount"] == Decimal(30000) and stock["unit"] == "포" and stock["unit_price_amount"] == Decimal(2000)
    # clearing the price is allowed (explicit null), cost goes to 0 with the warning
    r = patch_mat(uid, {"unit_price_amount": None, "reason": "단가 미확인"}, role=role)
    assert r.status_code == 200 and any(w["code"] == "UNIT_PRICE_MISSING" for w in r.json()["warnings"]), r.text
    u, cost, stock = _chain(rows, uid)
    assert u["unit_price_amount"] is None and u["total_cost_amount"] is None and cost["amount"] == Decimal(0)
    # the item and class cannot be edited
    for key, value in (("material_type", "SEED"), ("material_name", "다른 품목"), ("fertilizer_detail", {})):
        r = patch_mat(uid, {key: value, "reason": "x"}, role=role)
        assert r.status_code == 400, (key, r.text)


# @trace FR-MATERIAL-07
@tc("TC-FR-MATERIAL-07-02-IT")
def test_patch_validation_is_400_and_changes_nothing(tc, post_mat, patch_mat, scene, good, rows):
    _c, _log, usage = _make(post_mat, scene, good)
    uid = usage["input_usage_id"]
    snapshot = _chain(rows, uid)
    base = {"quantity": 12, "unit": "kg", "unit_price_type": "ACTUAL", "reason": "정정"}
    bad_values = [
        ("quantity", -1), ("quantity", "abc"), ("quantity", True), ("quantity", None), ("quantity", 10 ** 13),
        ("quantity", "NaN"), ("unit", ""), ("unit", None), ("unit", 3), ("unit", "x" * 21),
        ("unit_price_type", ""), ("unit_price_type", "FREE"), ("unit_price_type", None),
        ("unit_price_amount", -5), ("unit_price_amount", "abc"), ("unit_price_amount", True),
        ("reason", ""), ("reason", "  "), ("reason", None), ("reason", 5), ("reason", "x" * 501),
        ("expected_updated_at", "yesterday"), ("surprise", 1), ("total_cost_amount", 1), ("input_usage_id", NOBODY),
    ]
    for key, value in bad_values:
        r = patch_mat(uid, {**base, key: value})
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (key, value, r.status_code, r.text)
    r = patch_mat(uid, {k: v for k, v in base.items() if k != "reason"})
    assert r.status_code == 400 and "reason" in field_errors(r)
    r = patch_mat(uid, {"reason": "변경할 값 없음"})  # nothing to change
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert patch_mat(uid, ["x"]).status_code == 400
    # PATCH is partial: leaving a field out keeps it (the case text 'remove each field -> 400' conflicts, section 5)
    for key in ("quantity", "unit", "unit_price_type"):
        b = {k: v for k, v in base.items() if k != key}
        assert patch_mat(uid, b).status_code == 200, key
    assert _chain(rows, uid)[0]["quantity"] == Decimal(12)
    assert snapshot[0]["unit"] == "kg"


# @trace FR-MATERIAL-07
@tc("TC-FR-MATERIAL-07-03-IT")
def test_reason_is_mandatory_and_audit_log_keeps_before_and_after(tc, post_mat, patch_mat, world, scene, good, rows):
    _c, _log, usage = _make(post_mat, scene, good)
    uid = usage["input_usage_id"]
    assert patch_mat(uid, {"quantity": 10}).status_code == 400
    assert rows("SELECT count(*) AS n FROM audit_log WHERE entity_type='input_usage' AND entity_id=%s AND "
                "action_type='UPDATE'", (uid,))[0]["n"] == 0
    r = patch_mat(uid, {"quantity": 10, "reason": "  사유 기록  "}, role="FARM_MANAGER")
    assert r.status_code == 200, r.text
    (a,) = rows("SELECT * FROM audit_log WHERE entity_type='input_usage' AND entity_id=%s AND action_type='UPDATE'",
                (uid,))
    assert a["reason"] == "사유 기록" and a["actor_role"] == "FARM_MANAGER"
    assert str(a["performed_by"]) == str(world["users"]["FARM_MANAGER"]["app_user_id"])
    assert a["before_value"]["quantity"] == 20 and a["after_value"]["quantity"] == 10
    assert a["before_value"]["total_cost_amount"] == 30000 and a["after_value"]["total_cost_amount"] == 15000
    assert a["before_value"]["stock_qty"] == -20 and a["after_value"]["stock_qty"] == -10
    assert a["before_value"]["cost_amount"] == 30000 and a["after_value"]["cost_amount"] == 15000


# @trace FR-MATERIAL-07
@tc("TC-FR-MATERIAL-07-04-IT")
def test_patch_permissions_and_scope(tc, client, world, post_mat, patch_mat, scene, mk_cycle, mk_log, assign, good,
                                      rows):
    _c, _log, usage = _make(post_mat, scene, good, author="FARM_OWNER")
    uid = usage["input_usage_id"]
    for role in ("SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"):
        for q in (None, str(world["fid"])):
            r = patch_mat(uid, {"quantity": 5, "reason": "x"}, role=role, farm_query=q)
            assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, q, r.text)
    for hdr in (world["h_b"], world["h_lonely"], world["h_fw2"]):
        r = client.patch(f"{USAGES}/{uid}", json={"quantity": 5, "reason": "x"}, headers=hdr)
        assert r.status_code == 403, r.text
    assert patch_mat(uid, {"quantity": 5, "reason": "x"}, farm_query=str(world["fid_b"])).status_code == 403
    # a field worker corrects only usage of a work log he wrote (API spec 6, FR-WORK-07 rule)
    assert patch_mat(uid, {"quantity": 5, "reason": "x"}, role="FIELD_WORKER").status_code == 403
    assert client.patch(f"{USAGES}/{NOBODY}", json={"quantity": 5, "reason": "x"},
                        headers=world["h"]["FARM_OWNER"]).status_code == 403
    assert client.patch(f"{USAGES}/not-a-uuid", json={"quantity": 5, "reason": "x"},
                        headers=world["h"]["FARM_OWNER"]).status_code == 404
    assert client.patch(f"{USAGES}/{uid}", json={"quantity": 5, "reason": "x"}).status_code == 401
    # an assignment that was revoked takes the worker's access away even for his own log
    other = mk_cycle()
    assign(other, world["users"]["FIELD_WORKER"], revoked=True)
    own_log = mk_log(other, world["users"]["FIELD_WORKER"])
    mine = rows("""INSERT INTO input_usage (work_log_id, material_type, quantity, unit) VALUES (%s,'SEED',1,'kg')
                   RETURNING input_usage_id""", (own_log["work_log_id"],))[0]["input_usage_id"]
    assert patch_mat(mine, {"quantity": 5, "reason": "x"}, role="FIELD_WORKER").status_code == 403
    u, cost, stock = _chain(rows, uid)
    assert u["quantity"] == Decimal(20) and cost["amount"] == Decimal(30000) and stock["txn_qty"] == Decimal(-20)


# @trace FR-MATERIAL-07
@tc("TC-FR-MATERIAL-07-09-IT")
def test_zero_correction_keeps_the_row_zeroes_cost_and_stock_and_a_new_row_can_follow(
        tc, post_mat, patch_mat, world, scene, good, rows):
    _c, log, usage = _make(post_mat, scene, good)
    uid = usage["input_usage_id"]
    keep = post_mat(log, good(material_name="맞는 품목", quantity=10)).json()["input_usage_id"]
    r = patch_mat(uid, {"quantity": 0, "reason": "품목 잘못 선택"})
    assert r.status_code == 200 and r.json()["is_cancelled"] is True and float(r.json()["quantity"]) == 0, r.text
    u, cost, stock = _chain(rows, uid)
    assert u["quantity"] == Decimal(0) and u["total_cost_amount"] == Decimal(0)  # the row stays (ADR-0054)
    assert cost["amount"] == Decimal(0) and cost["cancelled_at"] is not None and cost["cancel_reason"] == "품목 잘못 선택"
    assert str(cost["cancelled_by"]) == str(world["users"]["FARM_OWNER"]["app_user_id"])
    assert stock["txn_qty"] == Decimal(0)
    nxt = post_mat(log, good(material_name="올바른 품목", quantity=7))
    assert nxt.status_code == 201, nxt.text
    live_cost = rows("""SELECT sum(amount) AS s FROM cost_log WHERE cancelled_at IS NULL AND source_table='input_usage'
                           AND source_id IN (SELECT input_usage_id FROM input_usage WHERE work_log_id=%s)""",
                     (log["work_log_id"],))[0]["s"]
    assert live_cost == Decimal(10 * 1500 + 7 * 1500)
    live_stock = rows("""SELECT sum(txn_qty) AS s FROM material_stock_txn WHERE related_input_usage_id IN
                          (SELECT input_usage_id FROM input_usage WHERE work_log_id=%s)""", (log["work_log_id"],))[0]["s"]
    assert live_stock == Decimal(-17)
    assert keep and rows("SELECT count(*) AS n FROM input_usage WHERE work_log_id=%s", (log["work_log_id"],))[0]["n"] == 3
    # a zeroed row is final: another correction (zero or not) is 409
    for q in (0, 5):
        again = patch_mat(uid, {"quantity": q, "reason": "되살리기"})
        assert again.status_code == 409 and again.json()["error_code"] == "INVALID_STATE_TRANSITION", again.text
    assert _chain(rows, uid)[0]["quantity"] == Decimal(0)


# @trace FR-MATERIAL-07
@tc("TC-FR-MATERIAL-07-10-IT")
def test_closed_month_and_season_reject_with_409_and_no_change(tc, post_mat, patch_mat, world, rf, scene, good, rows):
    c, _log, usage = _make(post_mat, scene, good, log_date=date(2027, 7, 15))
    uid = usage["input_usage_id"]
    cp = rf.insert("close_period", farm_business_id=world["fid"], close_type="MONTHLY_CLOSE",
                   period_year_month="2027-07")
    for role in ("FARM_OWNER", "FARM_MANAGER"):
        r = patch_mat(uid, {"quantity": 5, "reason": "마감 후 정정"}, role=role)
        assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
        assert "재오픈" in r.json()["message"]
    u, cost, stock = _chain(rows, uid)
    assert u["quantity"] == Decimal(20) and cost["amount"] == Decimal(30000) and stock["txn_qty"] == Decimal(-20)
    assert rows("SELECT count(*) AS n FROM audit_log WHERE entity_type='input_usage' AND entity_id=%s AND "
                "action_type='UPDATE'", (uid,))[0]["n"] == 0
    rows("UPDATE close_period SET is_active = FALSE WHERE close_period_id = %s", (cp["close_period_id"],))
    assert patch_mat(uid, {"quantity": 5, "reason": "재오픈 후"}).status_code == 200
    rf.insert("close_period", farm_business_id=world["fid"], crop_cycle_id=c["crop_cycle_id"],
              close_type="SEASON_CLOSE")
    r = patch_mat(uid, {"quantity": 3, "reason": "시즌 마감 후"})
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text


# @trace FR-MATERIAL-07
@tc("TC-FR-MATERIAL-07-08-IT")
def test_cancelled_work_log_and_stale_updated_at(tc, post_mat, patch_mat, scene, good, rows):
    _c, log, usage = _make(post_mat, scene, good)
    uid = usage["input_usage_id"]
    stale = usage["updated_at"]
    ok = patch_mat(uid, {"quantity": 18, "reason": "첫 정정", "expected_updated_at": stale})
    assert ok.status_code == 200, ok.text
    r = patch_mat(uid, {"quantity": 17, "reason": "낡은 화면", "expected_updated_at": stale})
    assert r.status_code == 409 and r.json()["error_code"] == "CONCURRENT_UPDATE", r.text
    assert patch_mat(uid, {"quantity": 17, "reason": "최신", "expected_updated_at": ok.json()["updated_at"]}
                     ).status_code == 200
    rows("UPDATE work_log SET cancelled_at = now(), cancel_reason = 't' WHERE work_log_id = %s", (log["work_log_id"],))
    r = patch_mat(uid, {"quantity": 1, "reason": "취소된 일지"})
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert _chain(rows, uid)[0]["quantity"] == Decimal(17)


# @trace FR-MATERIAL-07
@tc("TC-FR-MATERIAL-07-08-IT")
def test_patch_negative_stock_warning(tc, post_mat, patch_mat, world, scene, good, rows):
    _c, log = scene()
    rows("""INSERT INTO material_stock_txn (farm_business_id, material_name, txn_type, txn_qty, unit, txn_date)
            VALUES (%s, '경고 비료', 'PURCHASE', 25, 'kg', '2027-05-01')""", (world["fid"],))
    r = post_mat(log, good(material_name="경고 비료", quantity=10))
    assert r.json()["warnings"] == []
    r2 = patch_mat(r.json()["input_usage_id"], {"quantity": 40, "reason": "많이 썼음"})
    assert r2.status_code == 200 and [w["code"] for w in r2.json()["warnings"]] == ["NEGATIVE_STOCK"], r2.text


# @trace FR-MATERIAL-07
@tc("TC-FR-MATERIAL-07-08-IT")
def test_public_service_functions_cancel_usages_for_a_work_log(tc, engine, world, post_mat, patch_mat, scene, good,
                                                                rows):
    from app.modules import material_usage as mu

    _c, log = scene()
    ids = [post_mat(log, good(material_name=f"품목{i}", quantity=i + 1)).json()["input_usage_id"] for i in range(3)]
    already = post_mat(log, good(material_name="이미 정정")).json()["input_usage_id"]
    assert patch_mat(already, {"quantity": 0, "reason": "미리 정정"}).status_code == 200
    actor = world["users"]["FARM_OWNER"]["app_user_id"]
    with engine.begin() as conn:
        mu.cancel_usages_for_work_log(conn, log["work_log_id"], "작업일지 취소", actor, actor_role="FARM_OWNER")
    for uid in ids:
        u, cost, stock = _chain(rows, uid)
        assert u["quantity"] == Decimal(0) and u["total_cost_amount"] == Decimal(0)
        assert cost["amount"] == Decimal(0) and cost["cancelled_at"] is not None
        assert cost["cancel_reason"] == "작업일지 취소" and stock["txn_qty"] == Decimal(0)
        (a,) = rows("SELECT * FROM audit_log WHERE entity_type='input_usage' AND entity_id=%s AND "
                    "action_type='CANCEL'", (uid,))
        assert a["reason"] == "작업일지 취소" and a["before_value"]["quantity"] > 0 and a["after_value"]["quantity"] == 0
    (still,) = rows("SELECT count(*) AS n FROM audit_log WHERE entity_type='input_usage' AND entity_id=%s AND "
                    "action_type='CANCEL'", (already,))  # the already zeroed row was not cancelled again
    assert still["n"] == 0
    with engine.begin() as conn:  # second call: nothing live left, no error, no new audit rows
        out = mu.cancel_usages_for_work_log(conn, log["work_log_id"], "다시", actor, actor_role="FARM_OWNER")
        assert out == []
    with engine.begin() as conn:
        listed = mu.list_usages_of_work_log(conn, log["work_log_id"])
        assert len(listed) == 4 and all(i["is_cancelled"] for i in listed)
        assert mu.get_usage(conn, ids[0])["material_name"] == "품목0"
    assert mu.material_name_key("  비료 Ａ ") == "비료a"
    from app.core.errors import AppError

    with engine.begin() as conn, pytest.raises(AppError) as exc:  # unknown id is a 404 AppError
        mu.get_usage(conn, NOBODY)
    assert exc.value.error_code == "NOT_FOUND"
