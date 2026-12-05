"""PATCH /labor-usages/{id}: correction with reason, recalculation of both figures and the cost rows in one unit of
work, zero cancel, close lock, scope and optimistic lock (FR-LABOR-05, FR-LABOR-07; ADR-0054 pattern B, ADR-0057,
ADR-0067, ADR-0110).

@trace FR-LABOR-05, FR-LABOR-07
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from lab_tcmark import NOBODY, USAGES, field_errors, tc


def _make(
    post_lab, scene, good, author="FARM_OWNER", log_date=date(2027, 5, 10), **over
):
    c, log = scene(author=author, log_date=log_date)
    r = post_lab(log, good(**over))
    assert r.status_code == 201, r.text
    return c, log, r.json()


def _usage(rows, uid):
    (u,) = rows("SELECT * FROM labor_usage WHERE labor_usage_id=%s", (uid,))
    return u


def _costs(rows, uid, live_only=False):
    sql = "SELECT * FROM cost_log WHERE source_table='labor_usage' AND source_id=%s"
    if live_only:
        sql += " AND cancelled_at IS NULL"
    return rows(sql + " ORDER BY recognition_basis, created_at", (uid,))


def _std(rf, world, labor_type, rate, start=date(2027, 1, 1), end=None):
    return rf.insert(
        "labor_rate_standard",
        farm_business_id=world["fid"],
        labor_type=labor_type,
        standard_daily_rate=rate,
        effective_start_date=start,
        effective_end_date=end,
    )


# @trace FR-LABOR-05
@tc("TC-FR-LABOR-05-01-IT", "TC-FR-LABOR-05-08-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER"])  # WO-209b: a FIELD_WORKER may not send money (ADR-0176 section 2); his flow is in work_log_edit/test_wle_wo209b.py
@pytest.mark.parametrize("named_farm", [False, True])
def test_correction_recalculates_both_figures_and_the_cost_rows(
    tc, role, named_farm, post_lab, patch_lab, world, scene, good, rows
):
    _c, _log, usage = _make(
        post_lab, scene, good, author=role, work_days=1, unit_rate_amount=100000
    )
    uid = usage["labor_usage_id"]
    r = patch_lab(
        uid,
        {"work_days": 2, "unit_rate_amount": 150000, "reason": "일수·단가 정정"},
        role=role,
        farm_query=str(world["fid"]) if named_farm else None,
    )
    assert r.status_code == 200, r.text
    j = r.json()
    assert (
        j["labor_usage_id"] == uid
        and float(j["work_days"]) == 2
        and j["is_cancelled"] is False
    )
    u = _usage(rows, uid)
    assert u["work_days"] == Decimal(2) and u["unit_rate_amount"] == Decimal(150000)
    assert u["cash_cost_amount"] == Decimal(300000) and u[
        "management_cost_amount"
    ] == Decimal(300000)
    assert u["updated_at"] > u["created_at"]
    assert [(x["recognition_basis"], x["amount"]) for x in _costs(rows, uid)] == [
        ("MANAGEMENT", Decimal(300000)),
    ]
    if role == "FIELD_WORKER":
        assert not {"cash_cost_amount", "unit_rate_amount"} & set(j), sorted(
            set(j) & {"cash_cost_amount", "unit_rate_amount"}
        )
    else:
        assert float(j["cash_cost_amount"]) == 300000


# @trace FR-LABOR-05
@tc("TC-FR-LABOR-05-08-IT")
def test_paid_flag_and_type_changes_move_the_cost_rows(
    tc, post_lab, patch_lab, world, rf, scene, good, rows
):
    _std(rf, world, "SELF", 120000)
    _std(rf, world, "HIRED", 150000)
    _c, _log, usage = _make(post_lab, scene, good, work_days=2, unit_rate_amount=150000)
    uid = usage["labor_usage_id"]
    # paid -> unpaid: the cash figure goes to 0, the CASH cost row leaves every aggregate, management stays
    r = patch_lab(uid, {"paid_yn": False, "reason": "무급으로 정정"})
    assert r.status_code == 200, r.text
    u = _usage(rows, uid)
    assert u["cash_cost_amount"] == Decimal(0) and u[
        "management_cost_amount"
    ] == Decimal(300000)
    live = _costs(rows, uid, live_only=True)
    assert [(x["recognition_basis"], x["amount"]) for x in live] == [
        ("MANAGEMENT", Decimal(300000))
    ]
    assert (
        len(_costs(rows, uid)) == 1
    )  # the single row only follows the amount, nothing is cancelled
    # unpaid -> paid: the same single row, the stored cash figure follows
    r = patch_lab(uid, {"paid_yn": True, "reason": "다시 유급"})
    assert r.status_code == 200, r.text
    live = _costs(rows, uid, live_only=True)
    assert [(x["recognition_basis"], x["amount"]) for x in live] == [
        ("MANAGEMENT", Decimal(300000))
    ]
    assert _usage(rows, uid)["cash_cost_amount"] == Decimal(300000)
    # a type change without a new rate re-reads the standard rate of the new type at the work date
    r = patch_lab(
        uid, {"labor_type": "SELF", "paid_yn": False, "reason": "자가 노동으로 정정"}
    )
    assert r.status_code == 200, r.text
    u = _usage(rows, uid)
    assert u["labor_type"] == "SELF" and u["unit_rate_amount"] == Decimal(120000)
    assert u["cash_cost_amount"] == Decimal(0) and u[
        "management_cost_amount"
    ] == Decimal(240000)
    assert [
        (x["recognition_basis"], x["amount"]) for x in _costs(rows, uid, live_only=True)
    ] == [("MANAGEMENT", Decimal(240000))]
    # a standard rate that changed later is not applied to an old row by a plain correction, and null re-reads it
    _std(rf, world, "SELF", 130000, date(2027, 6, 1))
    assert patch_lab(uid, {"work_days": 3, "reason": "일수만 정정"}).status_code == 200
    u = _usage(rows, uid)
    assert u["unit_rate_amount"] == Decimal(120000) and u[
        "management_cost_amount"
    ] == Decimal(360000)
    assert (
        patch_lab(
            uid, {"unit_rate_amount": None, "reason": "표준 단가로 되돌림"}
        ).status_code
        == 200
    )
    u = _usage(
        rows, uid
    )  # the work date is 2027-05-10: the version of that day is still 120,000
    assert u["unit_rate_amount"] == Decimal(120000) and u[
        "management_cost_amount"
    ] == Decimal(360000)
    # contract basis: pay_basis switch, amount as is
    _c2, _l2, hired = _make(post_lab, scene, good, work_days=2, unit_rate_amount=150000)
    r = patch_lab(
        hired["labor_usage_id"],
        {"pay_basis": "JOB", "unit_rate_amount": 400000, "reason": "도급으로 정정"},
    )
    assert r.status_code == 200 and r.json()["pay_basis"] == "JOB", r.text
    u = _usage(rows, hired["labor_usage_id"])
    assert u["cash_cost_amount"] == u["management_cost_amount"] == Decimal(400000)


# @trace FR-LABOR-05, FR-LABOR-07
@tc("TC-FR-LABOR-07-01-IT", "TC-FR-LABOR-05-08-IT")
def test_patch_hours_use_the_current_farm_setting(
    tc, post_lab, patch_lab, world, scene, good, rows
):
    _c, _log, usage = _make(
        post_lab,
        scene,
        good,
        work_days="__omit__",
        work_hours=8,
        unit_rate_amount=100000,
    )
    uid = usage["labor_usage_id"]
    assert float(usage["work_days"]) == 1
    try:
        rows(
            "UPDATE farm_business SET labor_hours_per_day = 6 WHERE farm_business_id = %s",
            (world["fid"],),
        )
        r = patch_lab(uid, {"work_hours": 3, "reason": "시간 정정"})
        assert r.status_code == 200, r.text
        u = _usage(rows, uid)
        assert u["work_hours"] == Decimal(3) and u["work_days"] == Decimal("0.5")
        assert u["cash_cost_amount"] == Decimal(50000)
        r = patch_lab(
            uid, {"work_hours": 3, "work_days": 1, "reason": "일수 확정"}
        )  # confirmed days win
        assert _usage(rows, uid)["work_days"] == Decimal(1)
        # CONTRACTED with DAY, SELF with JOB stay impossible on a correction too
        r = patch_lab(
            uid, {"labor_type": "CONTRACTED", "pay_basis": "DAY", "reason": "x"}
        )
        assert r.status_code == 400 and "pay_basis" in field_errors(r), r.text
        r = patch_lab(uid, {"labor_type": "SELF", "pay_basis": "JOB", "reason": "x"})
        assert r.status_code == 400 and "pay_basis" in field_errors(r), r.text
    finally:
        rows(
            "UPDATE farm_business SET labor_hours_per_day = 8 WHERE farm_business_id = %s",
            (world["fid"],),
        )


# @trace FR-LABOR-05
@tc("TC-FR-LABOR-05-02-IT")
def test_patch_validation_is_400_and_changes_nothing(
    tc, post_lab, patch_lab, scene, good, rows
):
    _c, _log, usage = _make(post_lab, scene, good)
    uid = usage["labor_usage_id"]
    before = _usage(rows, uid)
    costs_before = _costs(rows, uid)
    base = {
        "labor_type": "HIRED",
        "paid_yn": True,
        "work_hours": 8,
        "work_days": 1,
        "reason": "정정",
    }
    bad_values = [
        ("labor_type", ""),
        ("labor_type", "ALIEN"),
        ("labor_type", 5),
        ("labor_type", None),
        ("paid_yn", ""),
        ("paid_yn", "yes"),
        ("paid_yn", 1),
        ("paid_yn", None),
        ("work_hours", -1),
        ("work_hours", "abc"),
        ("work_hours", True),
        ("work_hours", None),
        ("work_hours", "NaN"),
        ("work_hours", 10**13),
        ("work_days", -1),
        ("work_days", "abc"),
        ("work_days", True),
        ("work_days", None),
        ("work_days", "NaN"),
        ("unit_rate_amount", -5),
        ("unit_rate_amount", "abc"),
        ("unit_rate_amount", True),
        ("pay_basis", ""),
        ("pay_basis", "WEEK"),
        ("pay_basis", None),
        ("reason", ""),
        ("reason", "  "),
        ("reason", None),
        ("reason", 5),
        ("reason", "x" * 501),
        ("expected_updated_at", "yesterday"),
        ("surprise", 1),
        ("worker_id", NOBODY),
        ("cash_cost_amount", 1),
        ("labor_usage_id", NOBODY),
    ]
    for key, value in bad_values:
        r = patch_lab(uid, {**base, key: value})
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (
            key,
            value,
            r.status_code,
            r.text,
        )
    r = patch_lab(uid, {k: v for k, v in base.items() if k != "reason"})
    assert r.status_code == 400 and "reason" in field_errors(r)
    r = patch_lab(uid, {"reason": "변경할 값 없음"})
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (
        r.text
    )
    assert patch_lab(uid, ["x"]).status_code == 400
    after = _usage(rows, uid)
    assert (
        after == before and _costs(rows, uid) == costs_before
    )  # nothing changed by any rejected request
    assert (
        rows(
            "SELECT count(*) AS n FROM audit_log WHERE entity_type='labor_usage' AND entity_id=%s AND "
            "action_type='UPDATE'",
            (uid,),
        )[0]["n"]
        == 0
    )
    # PATCH is partial: a field that is left out stays (the case text 'remove each field -> 400' conflicts, RESULT 5)
    for key in ("labor_type", "paid_yn", "work_hours"):
        b = {k: v for k, v in base.items() if k != key}
        assert patch_lab(uid, b).status_code == 200, key
    assert _usage(rows, uid)["work_days"] == Decimal(1)


# @trace FR-LABOR-05
@tc("TC-FR-LABOR-05-03-IT")
def test_reason_is_mandatory_and_audit_log_keeps_before_and_after(
    tc, post_lab, patch_lab, world, scene, good, rows
):
    _c, _log, usage = _make(post_lab, scene, good)
    uid = usage["labor_usage_id"]
    assert patch_lab(uid, {"work_days": 3}).status_code == 400
    assert (
        rows(
            "SELECT count(*) AS n FROM audit_log WHERE entity_type='labor_usage' AND entity_id=%s AND "
            "action_type='UPDATE'",
            (uid,),
        )[0]["n"]
        == 0
    )
    r = patch_lab(uid, {"work_days": 3, "reason": "  사유 기록  "}, role="FARM_MANAGER")
    assert r.status_code == 200, r.text
    (a,) = rows(
        "SELECT * FROM audit_log WHERE entity_type='labor_usage' AND entity_id=%s AND action_type='UPDATE'",
        (uid,),
    )
    assert a["reason"] == "사유 기록" and a["actor_role"] == "FARM_MANAGER"
    assert str(a["performed_by"]) == str(world["users"]["FARM_MANAGER"]["app_user_id"])
    b, af = a["before_value"], a["after_value"]
    assert b["work_days"] == 2 and af["work_days"] == 3
    assert b["cash_cost_amount"] == 300000 and af["cash_cost_amount"] == 450000
    assert (
        b["management_cost_amount"] == 300000 and af["management_cost_amount"] == 450000
    )
    assert (
        b["cost_management_amount"] == 300000 and af["cost_management_amount"] == 450000
    )


# @trace FR-LABOR-05
@tc("TC-FR-LABOR-05-04-IT")
def test_patch_permissions_and_scope(
    tc, client, world, post_lab, patch_lab, scene, mk_cycle, mk_log, assign, good, rows
):
    _c, _log, usage = _make(post_lab, scene, good, author="FARM_OWNER")
    uid = usage["labor_usage_id"]
    body = {"work_days": 5, "reason": "x"}
    for role in ("SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"):
        for q in (None, str(world["fid"])):
            r = patch_lab(uid, body, role=role, farm_query=q)
            assert (
                r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
            ), (role, q, r.text)
    for hdr in (world["h_b"], world["h_lonely"], world["h_fw2"]):
        assert (
            client.patch(f"{USAGES}/{uid}", json=body, headers=hdr).status_code == 403
        )
    assert patch_lab(uid, body, farm_query=str(world["fid_b"])).status_code == 403
    assert (
        patch_lab(uid, body, role="FIELD_WORKER").status_code == 403
    )  # a worker corrects usage of his own log only
    assert (
        client.patch(
            f"{USAGES}/{NOBODY}", json=body, headers=world["h"]["FARM_OWNER"]
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"{USAGES}/not-a-uuid", json=body, headers=world["h"]["FARM_OWNER"]
        ).status_code
        == 404
    )
    assert client.patch(f"{USAGES}/{uid}", json=body).status_code == 401
    other = mk_cycle()
    assign(other, world["users"]["FIELD_WORKER"], revoked=True)
    own_log = mk_log(other, world["users"]["FIELD_WORKER"])
    mine = rows(
        """INSERT INTO labor_usage (work_log_id, labor_type, paid_yn, work_days) VALUES (%s,'SELF',false,1)
                   RETURNING labor_usage_id""",
        (own_log["work_log_id"],),
    )[0]["labor_usage_id"]
    assert patch_lab(mine, body, role="FIELD_WORKER").status_code == 403
    u = _usage(rows, uid)
    assert u["work_days"] == Decimal(2) and u["cash_cost_amount"] == Decimal(300000)


# @trace FR-LABOR-05
@tc("TC-FR-LABOR-05-08-IT")
def test_zero_correction_cancels_the_row_and_its_cost_rows_and_is_final(
    tc, post_lab, patch_lab, world, scene, good, rows
):
    _c, log, usage = _make(post_lab, scene, good)
    uid = usage["labor_usage_id"]
    keep = post_lab(log, good(work_days=1)).json()["labor_usage_id"]
    r = patch_lab(uid, {"work_days": 0, "reason": "잘못 추가된 행"})
    assert (
        r.status_code == 200
        and r.json()["is_cancelled"] is True
        and float(r.json()["work_days"]) == 0
    ), r.text
    u = _usage(rows, uid)
    assert u["work_days"] == Decimal(0) and u["work_hours"] == Decimal(
        0
    )  # the row stays (ADR-0054)
    assert u["cash_cost_amount"] == Decimal(0) and u[
        "management_cost_amount"
    ] == Decimal(0)
    costs = _costs(rows, uid)
    assert len(costs) == 1 and _costs(rows, uid, live_only=True) == []
    for x in costs:
        assert x["amount"] == Decimal(0) and x["cancel_reason"] == "잘못 추가된 행"
        assert str(x["cancelled_by"]) == str(
            world["users"]["FARM_OWNER"]["app_user_id"]
        )
    (a,) = rows(
        "SELECT * FROM audit_log WHERE entity_type='labor_usage' AND entity_id=%s AND action_type='CANCEL'",
        (uid,),
    )
    assert (
        a["reason"] == "잘못 추가된 행"
        and a["before_value"]["work_days"] == 2
        and a["after_value"]["work_days"] == 0
    )
    nxt = post_lab(log, good(work_days=4))
    assert nxt.status_code == 201, nxt.text
    live = rows(
        """SELECT sum(amount) AS s FROM cost_log WHERE cancelled_at IS NULL AND recognition_basis='MANAGEMENT'
                      AND source_table='labor_usage' AND source_id IN
                      (SELECT labor_usage_id FROM labor_usage WHERE work_log_id=%s)""",
        (log["work_log_id"],),
    )[0]["s"]
    assert live == Decimal(150000 + 600000) and keep
    for body in (
        {"work_days": 0, "reason": "다시"},
        {"work_days": 3, "reason": "되살리기"},
        {"unit_rate_amount": 1, "reason": "단가"},
    ):  # a zeroed row is final: add the right row instead
        again = patch_lab(uid, body)
        assert (
            again.status_code == 409
            and again.json()["error_code"] == "INVALID_STATE_TRANSITION"
        ), again.text
    # work_hours = 0 alone is the same cancel
    h = post_lab(log, good(work_days="__omit__", work_hours=8)).json()["labor_usage_id"]
    r = patch_lab(h, {"work_hours": 0, "reason": "시간 0"})
    assert r.status_code == 200 and r.json()["is_cancelled"] is True
    # hours 0 with days above 0 is not a cancel and not a valid value
    k = post_lab(log, good()).json()["labor_usage_id"]
    assert (
        patch_lab(k, {"work_hours": 0, "work_days": 2, "reason": "모순"}).status_code
        == 400
    )
    assert _usage(rows, k)["work_days"] == Decimal(2)


# @trace FR-LABOR-05
@tc("TC-FR-LABOR-05-08-IT")
def test_closed_month_and_season_reject_with_409_and_no_change(
    tc, post_lab, patch_lab, world, rf, scene, good, rows
):
    c, _log, usage = _make(post_lab, scene, good, log_date=date(2027, 7, 15))
    uid = usage["labor_usage_id"]
    cp = rf.insert(
        "close_period",
        farm_business_id=world["fid"],
        close_type="MONTHLY_CLOSE",
        period_year_month="2027-07",
    )
    for role in ("FARM_OWNER", "FARM_MANAGER"):
        r = patch_lab(uid, {"work_days": 5, "reason": "마감 후 정정"}, role=role)
        assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", (
            r.text
        )
        assert "재오픈" in r.json()["message"]
    r = patch_lab(uid, {"work_days": 0, "reason": "마감 후 취소"})
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    u = _usage(rows, uid)
    assert u["work_days"] == Decimal(2) and u["cash_cost_amount"] == Decimal(300000)
    assert [x["amount"] for x in _costs(rows, uid, live_only=True)] == [Decimal(300000)]
    assert (
        rows(
            "SELECT count(*) AS n FROM audit_log WHERE entity_type='labor_usage' AND entity_id=%s AND "
            "action_type IN ('UPDATE','CANCEL')",
            (uid,),
        )[0]["n"]
        == 0
    )
    rows(
        "UPDATE close_period SET is_active = FALSE WHERE close_period_id = %s",
        (cp["close_period_id"],),
    )
    assert patch_lab(uid, {"work_days": 4, "reason": "재오픈 후"}).status_code == 200
    rf.insert(
        "close_period",
        farm_business_id=world["fid"],
        crop_cycle_id=c["crop_cycle_id"],
        close_type="SEASON_CLOSE",
    )
    r = patch_lab(uid, {"work_days": 3, "reason": "시즌 마감 후"})
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text


# @trace FR-LABOR-05
@tc("TC-FR-LABOR-05-08-IT")
def test_stale_updated_at_and_cancelled_work_log(
    tc, post_lab, patch_lab, scene, good, rows
):
    _c, log, usage = _make(post_lab, scene, good)
    uid = usage["labor_usage_id"]
    stale = usage["updated_at"]
    ok = patch_lab(
        uid, {"work_days": 3, "reason": "첫 정정", "expected_updated_at": stale}
    )
    assert ok.status_code == 200, ok.text
    r = patch_lab(
        uid, {"work_days": 4, "reason": "낡은 화면", "expected_updated_at": stale}
    )
    assert r.status_code == 409 and r.json()["error_code"] == "CONCURRENT_UPDATE", (
        r.text
    )
    assert (
        patch_lab(
            uid,
            {
                "work_days": 4,
                "reason": "최신",
                "expected_updated_at": ok.json()["updated_at"],
            },
        ).status_code
        == 200
    )
    rows(
        "UPDATE work_log SET cancelled_at = now(), cancel_reason = 't' WHERE work_log_id = %s",
        (log["work_log_id"],),
    )
    r = patch_lab(uid, {"work_days": 1, "reason": "취소된 일지"})
    assert (
        r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    ), r.text
    assert _usage(rows, uid)["work_days"] == Decimal(4)
