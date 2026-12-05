"""POST/GET /work-logs/{id}/equipment: registration, code rules, validation, permissions, cost chain, close lock,
rollback (FR-EQUIP-01/05/06; ADR-0053, ADR-0076, ADR-0110).

@trace FR-EQUIP-01, FR-EQUIP-05, FR-EQUIP-06
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from eq_tcmark import LOGS, NOBODY, field_errors, tc

BIG = ("FARM_OWNER", "FARM_MANAGER")  # WO-209b: a FIELD_WORKER may not send money (ADR-0176 section 2)


def _counts(rows, log_id) -> tuple[int, int]:
    n = lambda sql: rows(sql, (log_id,))[0]["n"]
    return (
        n("SELECT count(*) AS n FROM equipment_usage WHERE work_log_id=%s"),
        n("""SELECT count(*) AS n FROM cost_log WHERE source_table='equipment_usage' AND source_id IN
             (SELECT equipment_usage_id FROM equipment_usage WHERE work_log_id=%s)"""),
    )


# @trace FR-EQUIP-01, FR-EQUIP-05, FR-EQUIP-06
@tc("TC-FR-EQUIP-01-01-IT", "TC-FR-EQUIP-05-01-IT", "TC-FR-EQUIP-06-01-IT")
@pytest.mark.parametrize("role", BIG)
@pytest.mark.parametrize("named_farm", [False, True])
def test_register_creates_usage_and_direct_cost_row_in_one_go(tc, role, named_farm, post_eq, world, scene, good, rows,
                                                               eq_ids):
    c, log = scene()
    r = post_eq(log, good(), role=role, farm_query=str(world["fid"]) if named_farm else None)
    assert r.status_code == 201, r.text
    j = r.json()
    uid = j["equipment_usage_id"]
    assert j["work_log_id"] == str(log["work_log_id"]) and j["equipment_name"] == "트랙터"
    assert j["equipment_code_id"] == eq_ids["TRACTOR"] and j["equipment_class"] == "COMMON"
    assert j["ownership_type"] == "RENTED" and j["rate_basis"] == "HOUR" and j["is_cancelled"] is False
    (u,) = rows("SELECT * FROM equipment_usage WHERE equipment_usage_id=%s", (uid,))
    assert u["equipment_name"] == "트랙터" and str(u["equipment_code_id"]) == eq_ids["TRACTOR"]
    assert u["usage_hours"] == Decimal(3) and u["usage_area_m2"] == Decimal(1000)
    assert u["unit_rate_amount"] == Decimal(30000) and u["total_cost_amount"] == Decimal(90000)  # hours x rate only
    (cost,) = rows("SELECT * FROM cost_log WHERE source_table='equipment_usage' AND source_id=%s", (uid,))
    assert cost["crop_cycle_id"] == c["crop_cycle_id"] and cost["cost_category"] == "EQUIPMENT"
    assert cost["cost_origin"] == "DIRECT" and cost["recognition_basis"] == "MANAGEMENT"
    assert cost["amount"] == Decimal(90000) and cost["incurred_date"] == date(2027, 5, 10)
    assert cost["cancelled_at"] is None and cost["allocation_group_id"] is None and cost["subsidy_type_code"] is None
    (dc,) = rows("SELECT detail_code FROM code_detail WHERE detail_id=%s", (cost["cost_detail_code_id"],))
    assert dc["detail_code"] == "EQUIPMENT_RENTAL_COST"  # ADR-0053: rented -> the rental child code
    (a,) = rows("SELECT * FROM audit_log WHERE entity_type='equipment_usage' AND entity_id=%s", (uid,))
    assert a["action_type"] == "CREATE" and a["before_value"] is None and a["actor_role"] == role
    if role == "FIELD_WORKER":  # FR-AUTH-04: no money on a FIELD_WORKER response
        for key in ("unit_rate_amount", "total_cost_amount", "cost_amount", "amount"):
            assert key not in j, key
    else:
        assert float(j["unit_rate_amount"]) == 30000 and float(j["total_cost_amount"]) == 90000
        assert float(j["cost_amount"]) == 90000 and j["cost_log_id"] == str(cost["cost_log_id"])


# @trace FR-EQUIP-01
@tc("TC-FR-EQUIP-01-07-IT")
def test_owned_or_rented_with_hours_or_area_and_neither_is_400(tc, post_eq, scene, good, rows, eq_ids):
    _c, log = scene()
    owned = post_eq(log, {"equipment_code_id": eq_ids["TRACTOR"], "ownership_type": "OWNED", "usage_hours": 3})
    assert owned.status_code == 201, owned.text
    assert owned.json()["ownership_type"] == "OWNED" and owned.json()["total_cost_amount"] is None
    (cost,) = rows("SELECT cost_log.* FROM cost_log WHERE source_id=%s", (owned.json()["equipment_usage_id"],))
    (dc,) = rows("SELECT detail_code FROM code_detail WHERE detail_id=%s", (cost["cost_detail_code_id"],))
    assert dc["detail_code"] == "EQUIPMENT_COST" and cost["amount"] == Decimal(0)  # no rate: warned, not guessed
    assert [w["code"] for w in owned.json()["warnings"]] == ["UNIT_RATE_MISSING"]
    area = post_eq(log, {"equipment_code_id": eq_ids["DRONE"], "ownership_type": "RENTED", "usage_area_m2": 5000,
                         "rate_basis": "AREA", "unit_rate_amount": 12})
    assert area.status_code == 201 and float(area.json()["total_cost_amount"]) == 60000, area.text
    flat = post_eq(log, {"equipment_code_id": eq_ids["COMBINE"], "ownership_type": "RENTED", "usage_hours": 1,
                         "rate_basis": "FLAT", "unit_rate_amount": 150000})
    assert flat.status_code == 201 and float(flat.json()["total_cost_amount"]) == 150000, flat.text
    before = _counts(rows, log["work_log_id"])
    for body in (
        {"equipment_code_id": eq_ids["TRACTOR"], "ownership_type": "OWNED"},
        {"equipment_code_id": eq_ids["TRACTOR"], "ownership_type": "OWNED", "usage_hours": 0, "usage_area_m2": 0},
    ):
        r = post_eq(log, body)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
        assert "usage_hours" in field_errors(r)
    # a basis needs its own quantity; a rate needs a basis
    r = post_eq(log, good(rate_basis="AREA", usage_area_m2=None))
    assert r.status_code == 400 and "usage_area_m2" in field_errors(r), r.text
    r = post_eq(log, good(rate_basis=None))
    assert r.status_code == 400 and "rate_basis" in field_errors(r), r.text
    assert _counts(rows, log["work_log_id"]) == before


# @trace FR-EQUIP-01, FR-EQUIP-05
@tc("TC-FR-EQUIP-01-08-IT", "TC-FR-EQUIP-05-06-IT")
def test_code_is_required_name_comes_from_the_code_and_must_be_an_equipment_detail(tc, post_eq, scene, good, rows,
                                                                                     eq_ids):
    _c, log = scene()
    for body in (
        {k: v for k, v in good().items() if k != "equipment_code_id"},
        good(equipment_code_id=None),
        good(equipment_code_id=None, equipment_name="내가 지은 이름"),
        good(equipment_code_id=NOBODY),  # a well-formed id that is no code
        good(equipment_code_id=eq_ids["COMMON"]),  # a class, not an individual-equipment detail
    ):
        r = post_eq(log, body)
        assert r.status_code == 422 and r.json()["error_code"] == "UNPROCESSABLE", (body, r.text)
        assert "equipment_code_id" in field_errors(r)
    other = rows(
        """SELECT cd.detail_id FROM code_detail cd JOIN code_category cc ON cc.category_id=cd.category_id
            WHERE cc.category_group <> 'EQUIPMENT_TYPE' LIMIT 1"""
    )[0]["detail_id"]
    assert post_eq(log, good(equipment_code_id=str(other))).status_code == 422  # a code of another category
    assert _counts(rows, log["work_log_id"]) == (0, 0)
    # a typed name is not used: the code's name wins
    r = post_eq(log, good(equipment_code_id=eq_ids["TRANSPLANTER"], equipment_name="내가 지은 이름"))
    assert r.status_code == 201 and r.json()["equipment_name"] == "이앙기", r.text
    assert r.json()["equipment_class"] == "RICE_SPECIFIC"
    (u,) = rows("SELECT equipment_name FROM equipment_usage WHERE equipment_usage_id=%s",
                (r.json()["equipment_usage_id"],))
    assert u["equipment_name"] == "이앙기"
    # each of the seven detail codes registers (FR-EQUIP-06)
    for code in ("TRACTOR", "DRONE", "CULTIVATOR", "TRUCK", "TRANSPLANTER", "COMBINE", "DRYER"):
        assert post_eq(log, good(equipment_code_id=eq_ids[code])).status_code == 201, code
    # the optional unit label is accepted (kept only in the audit image, RESULT section 5 B-7); other keys are 400
    assert post_eq(log, good(extra_data={"unit_label": "1호기"})).status_code == 201
    assert post_eq(log, good(extra_data={"other": 1})).status_code == 400


# @trace FR-EQUIP-01, FR-EQUIP-05, FR-EQUIP-06
@tc("TC-FR-EQUIP-01-02-IT", "TC-FR-EQUIP-05-02-IT", "TC-FR-EQUIP-06-02-IT")
def test_validation_is_400_and_changes_nothing(tc, post_eq, scene, good, rows):
    _c, log = scene()
    # ownership_type is always required; a missing code is a 422 (ADR-0076, RESULT section 5 A-1); the quantities
    # are alternatives (hours OR area), so removing one of them while the other stays is valid
    b = good()
    del b["ownership_type"]
    r = post_eq(log, b)
    assert r.status_code == 400 and "ownership_type" in field_errors(r), r.text
    r = post_eq(log, good(rate_basis=None, unit_rate_amount=None, usage_hours=None, usage_area_m2=None))
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    bad_values = [
        ("equipment_code_id", "not-a-uuid"), ("equipment_code_id", 5), ("equipment_code_id", ["x"]),
        ("ownership_type", ""), ("ownership_type", None), ("ownership_type", "LEASED"), ("ownership_type", 1),
        ("usage_hours", -1), ("usage_hours", "abc"), ("usage_hours", True), ("usage_hours", 10 ** 13),
        ("usage_hours", "NaN"), ("usage_area_m2", -1), ("usage_area_m2", "abc"), ("usage_area_m2", True),
        ("usage_area_m2", 10 ** 13), ("rate_basis", ""), ("rate_basis", "WEEK"), ("rate_basis", 1),
        ("unit_rate_amount", -1), ("unit_rate_amount", "abc"), ("unit_rate_amount", True),
        ("unit_rate_amount", 10 ** 13), ("equipment_name", 5), ("extra_data", "x"), ("extra_data", {"unit_label": ""}),
        ("equipment_usage_id", NOBODY), ("work_log_id", NOBODY), ("total_cost_amount", 5), ("cost_log_id", NOBODY),
        ("surprise", 1),
    ]
    for key, value in bad_values:
        r = post_eq(log, good(**{key: value}))
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (key, value, r.status_code, r.text)
    assert post_eq(log, ["x"]).status_code == 400
    assert _counts(rows, log["work_log_id"]) == (0, 0)


# @trace FR-EQUIP-01, FR-EQUIP-05, FR-EQUIP-06
@tc("TC-FR-EQUIP-01-03-IT", "TC-FR-EQUIP-05-03-IT", "TC-FR-EQUIP-06-03-IT")
def test_roles_without_the_permission_and_other_accounts_get_403(tc, client, world, post_eq, scene, mk_cycle, mk_log,
                                                                  good, rows):
    _c, log = scene()
    for role in ("SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"):
        for q in (None, str(world["fid"])):
            r = post_eq(log, good(), role=role, farm_query=q)
            assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, q, r.text)
    url = f"{LOGS}/{log['work_log_id']}/equipment"
    for hdr in (world["h_b"], world["h_lonely"]):
        for q in (None, str(world["fid"]), str(world["fid_b"])):
            r = client.post(url, params={"farm_business_id": q} if q else None, json=good(), headers=hdr)
            assert r.status_code == 403, (q, r.text)
    assert post_eq(log, good(), farm_query=str(world["fid_b"])).status_code == 403  # the log fixes the account
    assert client.post(f"{LOGS}/{NOBODY}/equipment", json=good(), headers=world["h"]["FARM_OWNER"]).status_code == 403
    assert client.post(f"{LOGS}/not-a-uuid/equipment", json=good(), headers=world["h"]["FARM_OWNER"]).status_code == 404
    assert client.post(url, json=good()).status_code == 401
    other = mk_cycle()
    other_log = mk_log(other, world["users"]["FARM_OWNER"])  # FIELD_WORKER has no assignment on this cycle
    assert post_eq(other_log, good(), role="FIELD_WORKER").status_code == 403
    assert client.post(f"{LOGS}/{other_log['work_log_id']}/equipment", json=good(),
                       headers=world["h_fw2"]).status_code == 403
    assert _counts(rows, log["work_log_id"]) == (0, 0) and _counts(rows, other_log["work_log_id"]) == (0, 0)


# @trace FR-EQUIP-01
@tc("TC-FR-EQUIP-01-01-IT")
def test_get_lists_the_log_rows_for_equipment_view_roles_only(tc, client, world, post_eq, scene, good):
    _c, log = scene()
    ids = [post_eq(log, good(usage_hours=h)).json()["equipment_usage_id"] for h in (1, 2)]
    url = f"{LOGS}/{log['work_log_id']}/equipment"
    for role in ("FARM_OWNER", "FARM_MANAGER", "ACCOUNT_MANAGER"):
        r = client.get(url, headers=world["h"][role])
        assert r.status_code == 200, (role, r.text)
        assert [i["equipment_usage_id"] for i in r.json()["items"]] == ids
        assert all("unit_rate_amount" in i for i in r.json()["items"])
    for role in ("FIELD_WORKER", "SALES_MANAGER", "CONSULTANT", "SYS_ADMIN"):
        assert client.get(url, headers=world["h"][role]).status_code == 403, role
    assert client.get(url, headers=world["h_b"]).status_code == 403
    assert client.get(url, params={"farm_business_id": str(world["fid_b"])}, headers=world["h"]["FARM_OWNER"]
                      ).status_code == 403
    assert client.get(f"{LOGS}/not-a-uuid/equipment", headers=world["h"]["FARM_OWNER"]).status_code == 404
    assert client.get(url).status_code == 401


# @trace FR-EQUIP-01
@tc("TC-FR-EQUIP-01-07-IT")
def test_closed_month_season_and_cancelled_log_reject_with_no_change(tc, post_eq, world, rf, mk_cycle, mk_log, assign,
                                                                      good, rows):
    c = mk_cycle()
    assign(c, world["users"]["FIELD_WORKER"])
    log = mk_log(c, world["users"]["FARM_OWNER"], log_date=date(2027, 6, 15))
    cp = rf.insert("close_period", farm_business_id=world["fid"], close_type="MONTHLY_CLOSE",
                   period_year_month="2027-06")
    for role in ("FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER"):
        r = post_eq(log, {k: v for k, v in good().items() if k not in ("unit_price_amount", "unit_rate_amount")}, role=role)  # no money: a FIELD_WORKER may not send any
        assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD" and "재오픈" in r.json()["message"]
    other_month = mk_log(c, world["users"]["FARM_OWNER"], log_date=date(2027, 8, 1))
    assert post_eq(other_month, good()).status_code == 201  # only the closed month is locked
    assert _counts(rows, log["work_log_id"]) == (0, 0)
    rows("UPDATE close_period SET is_active = FALSE WHERE close_period_id = %s", (cp["close_period_id"],))
    assert post_eq(log, good()).status_code == 201  # reopened
    c2 = mk_cycle()
    log2 = mk_log(c2, world["users"]["FARM_OWNER"])
    rf.insert("close_period", farm_business_id=world["fid"], crop_cycle_id=c2["crop_cycle_id"],
              close_type="SEASON_CLOSE")
    r = post_eq(log2, good())
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    c3 = mk_cycle()
    log3 = mk_log(c3, world["users"]["FARM_OWNER"], cancelled=True)
    r = post_eq(log3, good())
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
    assert _counts(rows, log2["work_log_id"]) == (0, 0) and _counts(rows, log3["work_log_id"]) == (0, 0)


# @trace FR-EQUIP-01
@tc("TC-FR-EQUIP-01-01-IT")
def test_a_failing_cost_insert_rolls_back_usage_and_audit(tc, post_eq, scene, good, rows, monkeypatch):
    from app.modules.equipment import service

    _c, log = scene()

    def boom(*_a, **_k):
        raise RuntimeError("cost insert failed")

    monkeypatch.setattr(service, "_insert_cost_log", boom)
    r = post_eq(log, good())
    assert r.status_code == 500, r.text
    assert _counts(rows, log["work_log_id"]) == (0, 0)
    assert rows("SELECT count(*) AS n FROM audit_log WHERE entity_type='equipment_usage' "
                "AND after_value->>'work_log_id'=%s", (str(log["work_log_id"]),))[0]["n"] == 0
    monkeypatch.undo()
    assert post_eq(log, good()).status_code == 201
