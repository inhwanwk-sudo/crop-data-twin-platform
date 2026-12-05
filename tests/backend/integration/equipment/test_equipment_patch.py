"""PATCH /equipment-usages/{id}: correction with reason, cost cascade, zero correction, close lock, scope, and the public
service functions (FR-EQUIP-07; ADR-0054 pattern B, ADR-0057, ADR-0110).

@trace FR-EQUIP-07
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from eq_tcmark import NOBODY, USAGES, field_errors, tc


def _make(post_eq, scene, good, author="FARM_OWNER", log_date=date(2027, 5, 10), **over):
    c, log = scene(author=author, log_date=log_date)
    r = post_eq(log, good(**over))
    assert r.status_code == 201, r.text
    return c, log, r.json()


def _chain(rows, uid):
    (u,) = rows("SELECT * FROM equipment_usage WHERE equipment_usage_id=%s", (uid,))
    (cost,) = rows("SELECT * FROM cost_log WHERE source_table='equipment_usage' AND source_id=%s", (uid,))
    return u, cost


# @trace FR-EQUIP-07
@tc("TC-FR-EQUIP-07-01-IT", "TC-FR-EQUIP-07-08-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER"])  # WO-209b: a FIELD_WORKER may not send money (ADR-0176 section 2); his flow is in work_log_edit/test_wle_wo209b.py
@pytest.mark.parametrize("named_farm", [False, True])
def test_correction_recalculates_usage_and_cost_in_one_transaction(tc, role, named_farm, post_eq, patch_eq, world,
                                                                    scene, good, rows):
    _c, _log, usage = _make(post_eq, scene, good, author=role)  # FIELD_WORKER corrects his own log only
    uid = usage["equipment_usage_id"]
    r = patch_eq(uid, {"usage_hours": 4, "reason": "사용시간 오입력 정정"}, role=role,
                 farm_query=str(world["fid"]) if named_farm else None)
    assert r.status_code == 200, r.text
    j = r.json()
    assert float(j["usage_hours"]) == 4 and j["equipment_usage_id"] == uid and j["is_cancelled"] is False
    u, cost = _chain(rows, uid)
    assert u["usage_hours"] == Decimal(4) and u["total_cost_amount"] == Decimal(120000)  # 4 x 30,000
    assert cost["amount"] == Decimal(120000) and cost["cancelled_at"] is None and u["updated_at"] > u["created_at"]
    if role == "FIELD_WORKER":
        assert "total_cost_amount" not in j and "unit_rate_amount" not in j
    else:
        assert float(j["total_cost_amount"]) == 120000
    # rate basis and rate: AREA 1000 m2 x 15 (hours no longer count)
    r = patch_eq(uid, {"rate_basis": "AREA", "unit_rate_amount": 15, "reason": "면적 단가로 변경"}, role=role)
    assert r.status_code == 200, r.text
    u, cost = _chain(rows, uid)
    assert u["rate_basis"] == "AREA" and u["total_cost_amount"] == Decimal(15000) and cost["amount"] == Decimal(15000)
    # ownership flips the cost code (ADR-0053): owned -> the parent code
    r = patch_eq(uid, {"ownership_type": "OWNED", "reason": "자가 장비였음"}, role=role)
    assert r.status_code == 200, r.text
    u, cost = _chain(rows, uid)
    (dc,) = rows("SELECT detail_code FROM code_detail WHERE detail_id=%s", (cost["cost_detail_code_id"],))
    assert u["ownership_type"] == "OWNED" and dc["detail_code"] == "EQUIPMENT_COST"
    # area to 2500 m2 and the flat price basis
    r = patch_eq(uid, {"usage_area_m2": 2500, "reason": "면적 정정"}, role=role)
    assert r.status_code == 200 and _chain(rows, uid)[1]["amount"] == Decimal(37500), r.text
    r = patch_eq(uid, {"rate_basis": "FLAT", "unit_rate_amount": 80000, "reason": "정액"}, role=role)
    assert r.status_code == 200 and _chain(rows, uid)[1]["amount"] == Decimal(80000), r.text
    # clearing the rate is allowed (explicit null): cost 0 with the warning
    r = patch_eq(uid, {"unit_rate_amount": None, "rate_basis": None, "reason": "단가 미확인"}, role=role)
    assert r.status_code == 200 and any(w["code"] == "UNIT_RATE_MISSING" for w in r.json()["warnings"]), r.text
    u, cost = _chain(rows, uid)
    assert u["unit_rate_amount"] is None and u["total_cost_amount"] is None and cost["amount"] == Decimal(0)
    # the equipment code cannot be edited
    for key, value in (("equipment_code_id", NOBODY), ("equipment_name", "다른 장비")):
        assert patch_eq(uid, {key: value, "reason": "x"}, role=role).status_code == 400, key


# @trace FR-EQUIP-07
@tc("TC-FR-EQUIP-07-02-IT")
def test_patch_validation_is_400_and_changes_nothing(tc, post_eq, patch_eq, scene, good, rows):
    _c, _log, usage = _make(post_eq, scene, good)
    uid = usage["equipment_usage_id"]
    before = _chain(rows, uid)
    base = {"ownership_type": "RENTED", "usage_hours": 5, "usage_area_m2": 900, "rate_basis": "HOUR",
            "unit_rate_amount": 20000, "reason": "정정"}
    bad_values = [
        ("ownership_type", ""), ("ownership_type", None), ("ownership_type", "LEASED"), ("ownership_type", 1),
        ("usage_hours", -1), ("usage_hours", "abc"), ("usage_hours", True), ("usage_hours", 10 ** 13),
        ("usage_hours", "NaN"), ("usage_area_m2", -1), ("usage_area_m2", "abc"), ("usage_area_m2", True),
        ("rate_basis", ""), ("rate_basis", "WEEK"), ("rate_basis", 1), ("unit_rate_amount", -5),
        ("unit_rate_amount", "abc"), ("unit_rate_amount", True), ("unit_rate_amount", 10 ** 13),
        ("reason", ""), ("reason", "  "), ("reason", None), ("reason", 5), ("reason", "x" * 501),
        ("expected_updated_at", "yesterday"), ("surprise", 1), ("total_cost_amount", 1),
        ("equipment_usage_id", NOBODY),
    ]
    for key, value in bad_values:
        r = patch_eq(uid, {**base, key: value})
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (key, value, r.status_code, r.text)
    r = patch_eq(uid, {k: v for k, v in base.items() if k != "reason"})
    assert r.status_code == 400 and "reason" in field_errors(r)
    r = patch_eq(uid, {"reason": "변경할 값 없음"})  # nothing to change
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert patch_eq(uid, ["x"]).status_code == 400
    # state rules: the new basis needs its quantity; both quantities cannot be cleared; a rate needs a basis
    for body in (
        {"rate_basis": "AREA", "usage_area_m2": None, "reason": "x"},
        {"usage_hours": None, "usage_area_m2": None, "reason": "x"},
        {"usage_hours": None, "reason": "x"},  # basis HOUR needs hours
        {"usage_hours": 0, "reason": "x"},  # area stays 1000 and basis HOUR: not a cancel, not valid either
        {"rate_basis": None, "reason": "x"},  # the rate stays, so a basis is needed
    ):
        r = patch_eq(uid, body)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (body, r.text)
    assert _chain(rows, uid) == before
    # PATCH is partial: leaving a field out keeps it (the case text 'remove each field -> 400' conflicts, section 5)
    for key in ("ownership_type", "usage_hours", "usage_area_m2", "rate_basis"):
        b = {k: v for k, v in base.items() if k != key}
        assert patch_eq(uid, b).status_code == 200, key
    u, cost = _chain(rows, uid)
    assert u["usage_hours"] == Decimal(5) and u["total_cost_amount"] == Decimal(100000) and cost["amount"] == Decimal(100000)


# @trace FR-EQUIP-07
@tc("TC-FR-EQUIP-07-03-IT")
def test_reason_is_mandatory_and_audit_log_keeps_before_and_after(tc, post_eq, patch_eq, world, scene, good, rows):
    _c, _log, usage = _make(post_eq, scene, good)
    uid = usage["equipment_usage_id"]
    assert patch_eq(uid, {"usage_hours": 10}).status_code == 400
    assert rows("SELECT count(*) AS n FROM audit_log WHERE entity_type='equipment_usage' AND entity_id=%s AND "
                "action_type='UPDATE'", (uid,))[0]["n"] == 0
    r = patch_eq(uid, {"usage_hours": 10, "reason": "  사유 기록  "}, role="FARM_MANAGER")
    assert r.status_code == 200, r.text
    (a,) = rows("SELECT * FROM audit_log WHERE entity_type='equipment_usage' AND entity_id=%s AND action_type='UPDATE'",
                (uid,))
    assert a["reason"] == "사유 기록" and a["actor_role"] == "FARM_MANAGER"
    assert str(a["performed_by"]) == str(world["users"]["FARM_MANAGER"]["app_user_id"])
    assert a["before_value"]["usage_hours"] == 3 and a["after_value"]["usage_hours"] == 10
    assert a["before_value"]["total_cost_amount"] == 90000 and a["after_value"]["total_cost_amount"] == 300000
    assert a["before_value"]["cost_amount"] == 90000 and a["after_value"]["cost_amount"] == 300000


# @trace FR-EQUIP-07
@tc("TC-FR-EQUIP-07-04-IT")
def test_patch_permissions_and_scope(tc, client, world, post_eq, patch_eq, scene, mk_cycle, mk_log, assign, good, rows):
    _c, _log, usage = _make(post_eq, scene, good, author="FARM_OWNER")
    uid = usage["equipment_usage_id"]
    body = {"usage_hours": 2, "reason": "x"}
    for role in ("SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"):
        for q in (None, str(world["fid"])):
            r = patch_eq(uid, body, role=role, farm_query=q)
            assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, q, r.text)
    for hdr in (world["h_b"], world["h_lonely"], world["h_fw2"]):
        assert client.patch(f"{USAGES}/{uid}", json=body, headers=hdr).status_code == 403
    assert patch_eq(uid, body, farm_query=str(world["fid_b"])).status_code == 403
    # a field worker corrects only usage of a work log he wrote (API spec 8, FR-WORK-07 rule)
    assert patch_eq(uid, body, role="FIELD_WORKER").status_code == 403
    assert client.patch(f"{USAGES}/{NOBODY}", json=body, headers=world["h"]["FARM_OWNER"]).status_code == 403
    assert client.patch(f"{USAGES}/not-a-uuid", json=body, headers=world["h"]["FARM_OWNER"]).status_code == 404
    assert client.patch(f"{USAGES}/{uid}", json=body).status_code == 401
    # a revoked assignment takes the worker's access away even for his own log
    other = mk_cycle()
    assign(other, world["users"]["FIELD_WORKER"], revoked=True)
    own_log = mk_log(other, world["users"]["FIELD_WORKER"])
    mine = rows("""INSERT INTO equipment_usage (work_log_id, equipment_name, ownership_type, usage_hours)
                   VALUES (%s,'트랙터','OWNED',1) RETURNING equipment_usage_id""", (own_log["work_log_id"],))[0][
        "equipment_usage_id"]
    assert patch_eq(mine, body, role="FIELD_WORKER").status_code == 403
    u, cost = _chain(rows, uid)
    assert u["usage_hours"] == Decimal(3) and cost["amount"] == Decimal(90000)


# @trace FR-EQUIP-07
@tc("TC-FR-EQUIP-07-01-IT", "TC-FR-EQUIP-07-08-IT")
def test_zero_correction_keeps_the_row_cancels_the_cost_and_a_new_row_can_follow(tc, post_eq, patch_eq, world, scene,
                                                                                  good, rows):
    _c, log, usage = _make(post_eq, scene, good)
    uid = usage["equipment_usage_id"]
    assert post_eq(log, good(usage_hours=2)).status_code == 201
    r = patch_eq(uid, {"usage_hours": 0, "usage_area_m2": 0, "reason": "잘못 추가된 행"})
    assert r.status_code == 200 and r.json()["is_cancelled"] is True and float(r.json()["usage_hours"]) == 0, r.text
    u, cost = _chain(rows, uid)
    assert u["usage_hours"] == Decimal(0) and u["usage_area_m2"] == Decimal(0) and u["total_cost_amount"] == Decimal(0)
    assert cost["amount"] == Decimal(0) and cost["cancelled_at"] is not None and cost["cancel_reason"] == "잘못 추가된 행"
    assert str(cost["cancelled_by"]) == str(world["users"]["FARM_OWNER"]["app_user_id"])
    (a,) = rows("SELECT * FROM audit_log WHERE entity_type='equipment_usage' AND entity_id=%s AND "
                "action_type='UPDATE'", (uid,))
    assert a["reason"] == "잘못 추가된 행" and a["before_value"]["usage_hours"] == 3
    live_cost = rows("""SELECT sum(amount) AS s FROM cost_log WHERE cancelled_at IS NULL AND source_table='equipment_usage'
                           AND source_id IN (SELECT equipment_usage_id FROM equipment_usage WHERE work_log_id=%s)""",
                     (log["work_log_id"],))[0]["s"]
    assert live_cost == Decimal(60000)
    # a zeroed row is final: another correction (zero or not) is 409
    for body in ({"usage_hours": 0, "usage_area_m2": 0}, {"usage_hours": 5}):
        again = patch_eq(uid, {**body, "reason": "되살리기"})
        assert again.status_code == 409 and again.json()["error_code"] == "INVALID_STATE_TRANSITION", again.text
    # a single zero on a row whose other quantity is absent also cancels (hours-only row)
    solo = post_eq(log, good(usage_area_m2=None)).json()["equipment_usage_id"]
    assert patch_eq(solo, {"usage_hours": 0, "reason": "취소"}).json()["is_cancelled"] is True


# @trace FR-EQUIP-07
@tc("TC-FR-EQUIP-07-08-IT")
def test_closed_month_and_season_reject_with_409_and_no_change(tc, post_eq, patch_eq, world, rf, scene, good, rows):
    c, _log, usage = _make(post_eq, scene, good, log_date=date(2027, 7, 15))
    uid = usage["equipment_usage_id"]
    cp = rf.insert("close_period", farm_business_id=world["fid"], close_type="MONTHLY_CLOSE",
                   period_year_month="2027-07")
    for role in ("FARM_OWNER", "FARM_MANAGER"):
        r = patch_eq(uid, {"usage_hours": 5, "reason": "마감 후 정정"}, role=role)
        assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
        assert "재오픈" in r.json()["message"]
    u, cost = _chain(rows, uid)
    assert u["usage_hours"] == Decimal(3) and cost["amount"] == Decimal(90000)
    assert rows("SELECT count(*) AS n FROM audit_log WHERE entity_type='equipment_usage' AND entity_id=%s AND "
                "action_type='UPDATE'", (uid,))[0]["n"] == 0
    rows("UPDATE close_period SET is_active = FALSE WHERE close_period_id = %s", (cp["close_period_id"],))
    assert patch_eq(uid, {"usage_hours": 5, "reason": "재오픈 후"}).status_code == 200
    rf.insert("close_period", farm_business_id=world["fid"], crop_cycle_id=c["crop_cycle_id"],
              close_type="SEASON_CLOSE")
    r = patch_eq(uid, {"usage_hours": 4, "reason": "시즌 마감 후"})
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text


# @trace FR-EQUIP-07
@tc("TC-FR-EQUIP-07-08-IT")
def test_cancelled_work_log_stale_updated_at_and_rollback(tc, post_eq, patch_eq, scene, good, rows, monkeypatch):
    from app.modules.equipment import service

    _c, log, usage = _make(post_eq, scene, good)
    uid = usage["equipment_usage_id"]
    stale = usage["updated_at"]
    ok = patch_eq(uid, {"usage_hours": 5, "reason": "첫 정정", "expected_updated_at": stale})
    assert ok.status_code == 200, ok.text
    r = patch_eq(uid, {"usage_hours": 6, "reason": "낡은 화면", "expected_updated_at": stale})
    assert r.status_code == 409 and r.json()["error_code"] == "CONCURRENT_UPDATE", r.text
    assert patch_eq(uid, {"usage_hours": 6, "reason": "최신", "expected_updated_at": ok.json()["updated_at"]}
                    ).status_code == 200
    # the cost step fails: the usage keeps its value and no audit row is added
    audits = rows("SELECT count(*) AS n FROM audit_log WHERE entity_type='equipment_usage' AND entity_id=%s", (uid,))[0]["n"]

    def boom(*_a, **_k):
        raise RuntimeError("cost update failed")

    monkeypatch.setattr(service, "_sync_cost_log", boom)
    assert patch_eq(uid, {"usage_hours": 7, "reason": "실패 주입"}).status_code == 500
    monkeypatch.undo()
    u, cost = _chain(rows, uid)
    assert u["usage_hours"] == Decimal(6) and cost["amount"] == Decimal(180000)
    assert rows("SELECT count(*) AS n FROM audit_log WHERE entity_type='equipment_usage' AND entity_id=%s",
                (uid,))[0]["n"] == audits
    rows("UPDATE work_log SET cancelled_at = now(), cancel_reason = 't' WHERE work_log_id = %s", (log["work_log_id"],))
    r = patch_eq(uid, {"usage_hours": 1, "reason": "취소된 일지"})
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text


# @trace FR-EQUIP-07
@tc("TC-FR-EQUIP-07-08-IT")
def test_public_service_functions_cancel_equipment_for_a_work_log(tc, engine, world, post_eq, patch_eq, scene, good,
                                                                    rows, eq_ids):
    from app.core.errors import AppError
    from app.modules import equipment as eq

    _c, log = scene()
    ids = [post_eq(log, good(equipment_code_id=eq_ids[code])).json()["equipment_usage_id"]
           for code in ("TRACTOR", "DRONE", "TRUCK")]
    already = post_eq(log, good()).json()["equipment_usage_id"]
    assert patch_eq(already, {"usage_hours": 0, "usage_area_m2": 0, "reason": "미리 정정"}).status_code == 200
    actor = world["users"]["FARM_OWNER"]["app_user_id"]
    with engine.begin() as conn:
        done = eq.cancel_equipment_for_work_log(conn, log["work_log_id"], "작업일지 취소", actor,
                                                actor_role="FARM_OWNER")
        assert len(done) == 3
    for uid in ids:
        u, cost = _chain(rows, uid)
        assert u["usage_hours"] == Decimal(0) and u["usage_area_m2"] == Decimal(0)
        assert u["total_cost_amount"] == Decimal(0) and cost["amount"] == Decimal(0)
        assert cost["cancelled_at"] is not None and cost["cancel_reason"] == "작업일지 취소"
        (a,) = rows("SELECT * FROM audit_log WHERE entity_type='equipment_usage' AND entity_id=%s AND "
                    "action_type='CANCEL'", (uid,))
        assert a["reason"] == "작업일지 취소" and a["before_value"]["usage_hours"] == 3
        assert a["after_value"]["usage_hours"] == 0
    assert rows("SELECT count(*) AS n FROM audit_log WHERE entity_type='equipment_usage' AND entity_id=%s AND "
                "action_type='CANCEL'", (already,))[0]["n"] == 0  # the already zeroed row was left alone
    with engine.begin() as conn:  # second call: nothing live left, no error
        assert eq.cancel_equipment_for_work_log(conn, log["work_log_id"], "다시", actor, actor_role="FARM_OWNER") == []
        listed = eq.list_equipment_of_work_log(conn, log["work_log_id"])
        assert len(listed) == 4 and all(i["is_cancelled"] for i in listed)
        assert eq.get_equipment_usage(conn, ids[0])["equipment_name"] == "트랙터"
        with pytest.raises(AppError) as blank:
            eq.cancel_equipment_for_work_log(conn, log["work_log_id"], "  ", actor)
        assert blank.value.error_code == "VALIDATION_FAILED"
    with engine.begin() as conn, pytest.raises(AppError) as exc:  # an unknown id is a 404 AppError
        eq.get_equipment_usage(conn, NOBODY)
    assert exc.value.error_code == "NOT_FOUND"
