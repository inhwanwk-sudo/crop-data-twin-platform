"""POST /work-logs/{id}/materials: registration, detail rows, validation, permissions, cost and stock chain, close lock,
rollback (FR-MATERIAL-01/02/05; ADR-0005/0012/0046/0054/0077/0097/0110).

@trace FR-MATERIAL-01, FR-MATERIAL-02, FR-MATERIAL-05
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from mat_tcmark import LOGS, NOBODY, field_errors, tc

BIG = {"FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER"}


def _counts(rows, log_id) -> tuple[int, int, int]:
    n = lambda sql: rows(sql, (log_id,))[0]["n"]
    return (
        n("SELECT count(*) AS n FROM input_usage WHERE work_log_id=%s"),
        n("""SELECT count(*) AS n FROM cost_log WHERE source_table='input_usage' AND source_id IN
             (SELECT input_usage_id FROM input_usage WHERE work_log_id=%s)"""),
        n("""SELECT count(*) AS n FROM material_stock_txn WHERE related_input_usage_id IN
             (SELECT input_usage_id FROM input_usage WHERE work_log_id=%s)"""),
    )


# @trace FR-MATERIAL-01, FR-MATERIAL-02, FR-MATERIAL-05
@tc("TC-FR-MATERIAL-01-01-IT", "TC-FR-MATERIAL-02-01-IT", "TC-FR-MATERIAL-05-01-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER"])  # WO-209b: a FIELD_WORKER may not send money (ADR-0176 section 2); his flow is in work_log_edit/test_wle_wo209b.py
@pytest.mark.parametrize("named_farm", [False, True])
def test_register_creates_usage_detail_cost_and_stock_in_one_go(tc, role, named_farm, post_mat, world, scene, good,
                                                                  rows):
    c, log = scene()
    r = post_mat(log, good(), role=role, farm_query=str(world["fid"]) if named_farm else None)
    assert r.status_code == 201, r.text
    j = r.json()
    uid = j["input_usage_id"]
    assert j["work_log_id"] == str(log["work_log_id"]) and j["material_type"] == "FERTILIZER"
    assert j["material_name"] == "요소비료 (46%)" and float(j["quantity"]) == 20 and j["unit"] == "kg"
    assert j["unit_price_type"] == "ACTUAL" and j["is_cancelled"] is False
    (u,) = rows("SELECT * FROM input_usage WHERE input_usage_id=%s", (uid,))
    assert u["material_type"] == "FERTILIZER" and u["quantity"] == Decimal(20) and u["unit"] == "kg"
    assert u["unit_price_amount"] == Decimal(1500) and u["total_cost_amount"] == Decimal(30000)
    (d,) = rows("SELECT * FROM material_detail WHERE input_usage_id=%s", (uid,))
    assert d["material_name"] == "요소비료 (46%)" and d["material_detail_code_id"] is None
    (cost,) = rows("SELECT * FROM cost_log WHERE source_table='input_usage' AND source_id=%s", (uid,))
    assert cost["crop_cycle_id"] == c["crop_cycle_id"] and cost["cost_category"] == "MATERIAL"
    assert cost["cost_origin"] == "DIRECT" and cost["recognition_basis"] == "MANAGEMENT"  # ADR-0110: usage = MANAGEMENT
    assert cost["amount"] == Decimal(30000) and cost["incurred_date"] == date(2027, 5, 10)
    assert cost["cancelled_at"] is None and cost["allocation_group_id"] is None and cost["subsidy_type_code"] is None
    (detail_code,) = rows("SELECT detail_code FROM code_detail WHERE detail_id=%s", (cost["cost_detail_code_id"],))
    assert detail_code["detail_code"] == "FERTILIZER_COST"
    (s,) = rows("SELECT * FROM material_stock_txn WHERE related_input_usage_id=%s", (uid,))
    assert s["txn_type"] == "USAGE_DEDUCTION" and s["txn_qty"] == Decimal(-20) and s["unit"] == "kg"
    assert str(s["farm_business_id"]) == str(world["fid"]) and s["txn_date"] == date(2027, 5, 10)
    assert s["material_name"] == "요소비료 (46%)"
    (a,) = rows("SELECT * FROM audit_log WHERE entity_type='input_usage' AND entity_id=%s", (uid,))
    assert a["action_type"] == "CREATE" and a["before_value"] is None and a["actor_role"] == role
    if role == "FIELD_WORKER":  # FR-AUTH-04: no money on a FIELD_WORKER response
        for key in ("unit_price_amount", "total_cost_amount", "cost_amount", "amount"):
            assert key not in j, key
    else:
        assert float(j["unit_price_amount"]) == 1500 and float(j["total_cost_amount"]) == 30000


# @trace FR-MATERIAL-01
@tc("TC-FR-MATERIAL-01-07-IT")
def test_fertilizer_20kg_is_stored_and_quantity_not_above_zero_is_400(tc, post_mat, scene, good, rows):
    _c, log = scene()
    b = {"material_type": "FERTILIZER", "material_name": "복합비료", "quantity": 20, "unit": "kg",
         "unit_price_type": "STANDARD"}
    r = post_mat(log, b)
    assert r.status_code == 201, r.text
    assert float(r.json()["quantity"]) == 20 and r.json()["unit_price_type"] == "STANDARD"
    before = _counts(rows, log["work_log_id"])
    for q in (0, -1, -0.5, "0"):
        r = post_mat(log, good(quantity=q))
        assert r.status_code == 400 and "quantity" in field_errors(r), (q, r.text)
    assert _counts(rows, log["work_log_id"]) == before


# @trace FR-MATERIAL-01, FR-MATERIAL-02, FR-MATERIAL-05
@tc("TC-FR-MATERIAL-01-02-IT", "TC-FR-MATERIAL-02-02-IT", "TC-FR-MATERIAL-05-02-IT")
def test_validation_is_400_and_changes_nothing(tc, post_mat, scene, good, rows):
    _c, log = scene()
    for key in ("material_type", "material_name", "quantity", "unit", "unit_price_type"):
        b = good()
        del b[key]
        r = post_mat(log, b)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED" and key in field_errors(r), (
            key, r.text)
    bad_values = [
        ("material_type", ""), ("material_type", None), ("material_type", 5), ("material_type", ["SEED"]),
        ("material_name", ""), ("material_name", "   "), ("material_name", None), ("material_name", "x" * 201),
        ("quantity", -1), ("quantity", 0), ("quantity", "abc"), ("quantity", True), ("quantity", None),
        ("quantity", 10 ** 13), ("quantity", "NaN"),
        ("unit", ""), ("unit", None), ("unit", 3), ("unit", "x" * 21),
        ("unit_price_type", ""), ("unit_price_type", "FREE"), ("unit_price_type", None), ("unit_price_type", 1),
        ("unit_price_amount", -1), ("unit_price_amount", "abc"), ("unit_price_amount", True),
        ("unit_price_amount", 10 ** 13),
        ("material_detail_code_id", NOBODY), ("input_usage_id", NOBODY), ("work_log_id", NOBODY),
        ("total_cost_amount", 5), ("extra_data", {}), ("surprise", 1),
        ("fertilizer_detail", "text"), ("fertilizer_detail", {"npk_ratio": 5}), ("fertilizer_detail", {"x": 1}),
        ("pesticide_detail", 5),
    ]
    for key, value in bad_values:
        r = post_mat(log, good(**{key: value}))
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (key, value, r.status_code, r.text)
    assert post_mat(log, ["x"]).status_code == 400
    assert _counts(rows, log["work_log_id"]) == (0, 0, 0)


# @trace FR-MATERIAL-01, FR-MATERIAL-02, FR-MATERIAL-05
@tc("TC-FR-MATERIAL-01-03-IT", "TC-FR-MATERIAL-02-03-IT", "TC-FR-MATERIAL-05-03-IT")
def test_roles_without_the_permission_and_other_accounts_get_403(tc, client, world, post_mat, scene, mk_cycle, mk_log,
                                                                  good, rows):
    _c, log = scene()
    for role in ("SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"):
        for q in (None, str(world["fid"])):
            r = post_mat(log, good(), role=role, farm_query=q)
            assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, q, r.text)
    url = f"{LOGS}/{log['work_log_id']}/materials"
    for hdr in (world["h_b"], world["h_lonely"]):
        for q in (None, str(world["fid"]), str(world["fid_b"])):
            r = client.post(url, params={"farm_business_id": q} if q else None, json=good(), headers=hdr)
            assert r.status_code == 403, (q, r.text)
    assert post_mat(log, good(), farm_query=str(world["fid_b"])).status_code == 403  # the log fixes the account
    unknown = client.post(f"{LOGS}/{NOBODY}/materials", json=good(), headers=world["h"]["FARM_OWNER"])
    assert unknown.status_code == 403  # an unknown id looks like another account's id (QA-D-036)
    assert client.post(f"{LOGS}/not-a-uuid/materials", json=good(), headers=world["h"]["FARM_OWNER"]).status_code == 404
    assert client.post(url, json=good()).status_code == 401
    # a field worker with no assignment on the cycle, or a revoked one, or a worker of another account
    other, other_log = mk_cycle(), None
    other_log = mk_log(other, world["users"]["FARM_OWNER"])
    assert post_mat(other_log, good(), role="FIELD_WORKER").status_code == 403
    assert client.post(f"{LOGS}/{other_log['work_log_id']}/materials", json=good(),
                       headers=world["h_fw2"]).status_code == 403
    assert _counts(rows, log["work_log_id"]) == (0, 0, 0) and _counts(rows, other_log["work_log_id"]) == (0, 0, 0)


# @trace FR-MATERIAL-02
@tc("TC-FR-MATERIAL-02-06-IT")
def test_type_specific_detail_rows_are_linked_and_read_back(tc, client, world, post_mat, scene, good, rows):
    _c, log = scene()
    fert = post_mat(log, good(fertilizer_detail={"npk_ratio": "21-17-17", "application_method": "BROADCAST",
                                                 "application_amount_per_area": 4.5}))
    assert fert.status_code == 201, fert.text
    assert fert.json()["fertilizer_detail"] == {"npk_ratio": "21-17-17", "application_method": "BROADCAST",
                                                "application_amount_per_area": 4.5}
    assert fert.json()["pesticide_detail"] is None
    pest = post_mat(log, good(material_type="PESTICIDE", material_name="살충제 A", unit="L",
                              pesticide_detail={"target_pest": "혹명나방", "active_ingredient": "클로란트라닐리프롤",
                                                "phi_days": 14, "dilution_ratio": "1:2000"}))
    assert pest.status_code == 201, pest.text
    assert pest.json()["pesticide_detail"]["dilution_ratio"] == "1:2000" and pest.json()["fertilizer_detail"] is None
    (fd,) = rows("""SELECT f.* FROM fertilizer_detail f JOIN material_detail m USING (material_detail_id)
                     WHERE m.input_usage_id=%s""", (fert.json()["input_usage_id"],))
    assert fd["npk_ratio"] == "21-17-17" and fd["application_amount_per_area"] == Decimal("4.5")
    (pd,) = rows("""SELECT p.* FROM pesticide_detail p JOIN material_detail m USING (material_detail_id)
                     WHERE m.input_usage_id=%s""", (pest.json()["input_usage_id"],))
    assert pd["target_pest"] == "혹명나방" and pd["phi_days"] == 14
    plain = post_mat(log, good(material_type="SEED", material_name="신동진", unit="kg"))
    assert plain.status_code == 201 and plain.json()["fertilizer_detail"] is None
    got = client.get(f"{LOGS}/{log['work_log_id']}/materials", headers=world["h"]["FARM_OWNER"])
    assert got.status_code == 200, got.text
    by_id = {i["input_usage_id"]: i for i in got.json()["items"]}
    assert by_id[fert.json()["input_usage_id"]]["fertilizer_detail"]["npk_ratio"] == "21-17-17"
    assert by_id[pest.json()["input_usage_id"]]["pesticide_detail"]["target_pest"] == "혹명나방"
    # a detail of another type is 400 and nothing is stored
    before = _counts(rows, log["work_log_id"])
    mism = [
        good(material_type="FERTILIZER", pesticide_detail={"target_pest": "x"}),
        good(material_type="PESTICIDE", fertilizer_detail={"npk_ratio": "1-1-1"}),
        good(material_type="SEED", fertilizer_detail={"npk_ratio": "1-1-1"}),
        good(material_type="OTHER", pesticide_detail={"target_pest": "x"}),
        good(material_type="PESTICIDE", fertilizer_detail={"npk_ratio": "1"}, pesticide_detail={"target_pest": "x"}),
    ]
    for b in mism:
        r = post_mat(log, b)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (b, r.text)
        assert field_errors(r) & {"fertilizer_detail", "pesticide_detail"}, r.text
    assert _counts(rows, log["work_log_id"]) == before


# @trace FR-MATERIAL-05
@tc("TC-FR-MATERIAL-05-06-IT")
def test_major_class_is_one_of_four_fixed_values(tc, post_mat, scene, good, rows):
    _c, log = scene()
    for t, detail in (("SEED", "SEED_COST"), ("FERTILIZER", "FERTILIZER_COST"), ("PESTICIDE", "PESTICIDE_COST"),
                      ("OTHER", None)):
        r = post_mat(log, good(material_type=t, material_name=f"품목-{t}"))
        assert r.status_code == 201, (t, r.text)
        (cost,) = rows("SELECT cost_category, cost_detail_code_id FROM cost_log WHERE source_id=%s",
                       (r.json()["input_usage_id"],))
        (code,) = rows("SELECT detail_code, parent_detail_id FROM code_detail WHERE detail_id=%s",
                       (cost["cost_detail_code_id"],))
        assert cost["cost_category"] == "MATERIAL"
        assert code["detail_code"] == (detail or "MATERIAL")  # OTHER: the major class (no detail code in ADR-0029)
    before = _counts(rows, log["work_log_id"])
    for bad in ("MACHINE", "fertilizer", "Seed", "ETC", " SEED"):
        r = post_mat(log, good(material_type=bad))
        # ADR-0077 / API spec section 6: a value outside the four is 422 (the case text says 400, report section 5)
        assert r.status_code == 422 and r.json()["error_code"] == "UNPROCESSABLE", (bad, r.status_code, r.text)
        assert "material_type" in field_errors(r)
    assert _counts(rows, log["work_log_id"]) == before


# @trace FR-MATERIAL-05
@tc("TC-FR-MATERIAL-05-07-IT")
def test_free_text_name_is_kept_with_a_normalized_item_key(tc, client, world, post_mat, scene, good, rows):
    _c, log = scene()
    r = post_mat(log, good(material_name="요소비료 (46%)"))
    assert r.status_code == 201, r.text
    assert r.json()["material_name"] == "요소비료 (46%)" and r.json()["material_name_key"] == "요소비료(46%)"
    (d,) = rows("SELECT material_name, extra_data FROM material_detail WHERE input_usage_id=%s",
                (r.json()["input_usage_id"],))
    assert d["material_name"] == "요소비료 (46%)" and d["extra_data"]["material_name_key"] == "요소비료(46%)"
    keys = set()
    for name in ("비료A", "비료 A", " 비료A ", "비료Ａ", "Ｂ 비료", "b비료"):  # ADR-0077 verification examples
        rr = post_mat(log, good(material_name=name))
        assert rr.status_code == 201, rr.text
        keys.add((name, rr.json()["material_name_key"]))
    assert {k for n, k in keys if n in ("비료A", "비료 A", " 비료A ", "비료Ａ")} == {"비료a"}
    assert {k for n, k in keys if n in ("Ｂ 비료", "b비료")} == {"b비료"}
    assert next(i for i in client.get(f"{LOGS}/{log['work_log_id']}/materials",
                                      headers=world["h"]["FARM_OWNER"]).json()["items"]
                if i["input_usage_id"] == r.json()["input_usage_id"])["material_name_key"] == "요소비료(46%)"


# @trace FR-MATERIAL-01
@tc("TC-FR-MATERIAL-01-07-IT")
def test_unit_price_missing_creates_a_zero_cost_row_with_a_warning(tc, post_mat, scene, good, rows):
    _c, log = scene()
    b = good()
    del b["unit_price_amount"]
    r = post_mat(log, b)
    assert r.status_code == 201, r.text
    assert any(w["code"] == "UNIT_PRICE_MISSING" for w in r.json()["warnings"])
    (u,) = rows("SELECT * FROM input_usage WHERE input_usage_id=%s", (r.json()["input_usage_id"],))
    assert u["unit_price_amount"] is None and u["total_cost_amount"] is None
    (cost,) = rows("SELECT amount FROM cost_log WHERE source_id=%s", (u["input_usage_id"],))
    assert cost["amount"] == Decimal(0)
    r2 = post_mat(log, good())
    assert r2.json()["warnings"] == []


# @trace FR-MATERIAL-01
@tc("TC-FR-MATERIAL-01-01-IT")
def test_money_is_exact_decimal_half_up_two_places(tc, post_mat, scene, good, rows):
    _c, log = scene()
    r = post_mat(log, good(quantity="2.5", unit_price_amount="333.333"))  # 833.3325 -> 833.33
    assert r.status_code == 201, r.text
    (u,) = rows("SELECT total_cost_amount FROM input_usage WHERE input_usage_id=%s", (r.json()["input_usage_id"],))
    assert u["total_cost_amount"] == Decimal("833.33")
    r = post_mat(log, good(quantity="0.5", unit_price_amount="1.01"))  # 0.505 -> 0.51 (half up)
    (u,) = rows("SELECT total_cost_amount FROM input_usage WHERE input_usage_id=%s", (r.json()["input_usage_id"],))
    assert u["total_cost_amount"] == Decimal("0.51")


# @trace FR-MATERIAL-01
@tc("TC-FR-MATERIAL-01-01-IT")
def test_negative_stock_is_allowed_with_a_warning_only_for_a_tracked_item(tc, post_mat, scene, good, rows, world):
    _c, log = scene()
    # item without any stock record: not tracked, no warning
    r = post_mat(log, good(material_name="미관리 비료"))
    assert r.status_code == 201 and r.json()["warnings"] == []
    rows("""INSERT INTO material_stock_txn (farm_business_id, material_name, txn_type, txn_qty, unit, txn_date)
            VALUES (%s, '관리 비료', 'INBOUND', 30, 'kg', '2027-05-01')""", (world["fid"],))
    ok = post_mat(log, good(material_name="관리 비료", quantity=20))
    assert ok.status_code == 201 and ok.json()["warnings"] == []
    over = post_mat(log, good(material_name="관리  비료", quantity=20))  # key matches (spaces removed), 30-20-20 < 0
    assert over.status_code == 201, over.text
    w = [x for x in over.json()["warnings"] if x["code"] == "NEGATIVE_STOCK"]
    assert len(w) == 1 and float(w[0]["balance_qty"]) == -10


# @trace FR-MATERIAL-01
@tc("TC-FR-MATERIAL-01-01-IT")
def test_closed_month_season_and_cancelled_log_reject_with_no_change(tc, post_mat, world, rf, mk_cycle, mk_log, assign,
                                                                       good, rows):
    c = mk_cycle()
    assign(c, world["users"]["FIELD_WORKER"])
    log = mk_log(c, world["users"]["FARM_OWNER"], log_date=date(2027, 8, 31))
    cp = rf.insert("close_period", farm_business_id=world["fid"], close_type="MONTHLY_CLOSE",
                   period_year_month="2027-08")
    for role in BIG:
        r = post_mat(log, {k: v for k, v in good().items() if k not in ("unit_price_amount", "unit_rate_amount")}, role=role)  # no money: a FIELD_WORKER may not send any
        assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", (role, r.text)
        assert "재오픈" in r.json()["message"]
    assert _counts(rows, log["work_log_id"]) == (0, 0, 0)
    other_month = mk_log(c, world["users"]["FARM_OWNER"], log_date=date(2027, 9, 1))
    assert post_mat(other_month, good()).status_code == 201
    rows("UPDATE close_period SET is_active = FALSE WHERE close_period_id = %s", (cp["close_period_id"],))
    assert post_mat(log, good()).status_code == 201  # reopened
    c2 = mk_cycle()
    log2 = mk_log(c2, world["users"]["FARM_OWNER"])
    rf.insert("close_period", farm_business_id=world["fid"], crop_cycle_id=c2["crop_cycle_id"],
              close_type="SEASON_CLOSE")
    r = post_mat(log2, good())
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    c3 = mk_cycle()
    log3 = mk_log(c3, world["users"]["FARM_OWNER"], cancelled=True)
    r = post_mat(log3, good())
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert _counts(rows, log2["work_log_id"]) == (0, 0, 0) and _counts(rows, log3["work_log_id"]) == (0, 0, 0)


# @trace FR-MATERIAL-01
@tc("TC-FR-MATERIAL-01-01-IT")
def test_a_failing_cost_insert_rolls_back_usage_stock_and_audit(tc, post_mat, scene, good, rows, monkeypatch):
    from app.modules.material_usage import service

    _c, log = scene()

    def boom(*a, **k):
        raise RuntimeError("cost insert failed")

    monkeypatch.setattr(service, "_insert_cost_log", boom)
    r = post_mat(log, good())
    assert r.status_code == 500, r.text
    assert _counts(rows, log["work_log_id"]) == (0, 0, 0)
    assert rows("""SELECT count(*) AS n FROM material_detail m LEFT JOIN input_usage u USING (input_usage_id)
                    WHERE u.input_usage_id IS NULL""")[0]["n"] == 0
    assert rows("""SELECT count(*) AS n FROM audit_log WHERE entity_type='input_usage'
                      AND after_value->>'work_log_id' = %s""", (str(log["work_log_id"]),))[0]["n"] == 0
    monkeypatch.undo()
    assert post_mat(log, good()).status_code == 201


# @trace FR-MATERIAL-01
@tc("TC-FR-MATERIAL-01-07-IT")
def test_get_list_permission_order_and_filtering(tc, client, world, post_mat, scene, good):
    _c, log = scene()
    first = post_mat(log, good(material_name="첫째")).json()
    second = post_mat(log, good(material_name="둘째")).json()
    url = f"{LOGS}/{log['work_log_id']}/materials"
    for role in ("FARM_OWNER", "FARM_MANAGER", "ACCOUNT_MANAGER"):  # MATERIAL_VIEW
        r = client.get(url, headers=world["h"][role])
        assert r.status_code == 200, (role, r.text)
        assert [i["input_usage_id"] for i in r.json()["items"]] == [first["input_usage_id"], second["input_usage_id"]]
        assert r.json()["items"][0]["work_log_id"] == str(log["work_log_id"])
    for role in ("FIELD_WORKER", "SALES_MANAGER", "CONSULTANT", "SYS_ADMIN"):
        assert client.get(url, headers=world["h"][role]).status_code == 403, role
    assert client.get(url, headers=world["h_b"]).status_code == 403
    assert client.get(url, params={"farm_business_id": str(world["fid_b"])},
                      headers=world["h"]["FARM_OWNER"]).status_code == 403
    assert client.get(f"{LOGS}/{NOBODY}/materials", headers=world["h"]["FARM_OWNER"]).status_code == 403
    assert client.get(url).status_code == 401
