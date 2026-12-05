"""POST/GET /work-logs/{id}/labor: registration, validation, permissions, the dual cash / management figures, DAY / JOB,
hours -> days with the farm setting, standard-rate application and the automatic cost rows (FR-LABOR-01, -03, -07;
ADR-0005, ADR-0012, ADR-0054, ADR-0067, ADR-0098, ADR-0110, BMD-0013).

@trace FR-LABOR-01, FR-LABOR-03, FR-LABOR-07
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from lab_tcmark import LOGS, NOBODY, field_errors, tc


def _usage_rows(rows, wid):
    return rows(
        "SELECT * FROM labor_usage WHERE work_log_id=%s ORDER BY created_at", (wid,)
    )


def _costs(rows, uid):
    return rows(
        "SELECT * FROM cost_log WHERE source_table='labor_usage' AND source_id=%s ORDER BY recognition_basis",
        (uid,),
    )


def _std(rf, world, labor_type, rate, start=date(2027, 1, 1), end=None):
    return rf.insert(
        "labor_rate_standard",
        farm_business_id=world["fid"],
        labor_type=labor_type,
        standard_daily_rate=rate,
        effective_start_date=start,
        effective_end_date=end,
    )


# @trace FR-LABOR-01
@tc("TC-FR-LABOR-01-01-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER"])  # WO-209b: a FIELD_WORKER may not send money (ADR-0176 section 2); his flow is in work_log_edit/test_wle_wo209b.py
@pytest.mark.parametrize("named_farm", [False, True])
def test_create_by_permitted_roles_writes_usage_and_both_cost_rows(
    tc, role, named_farm, post_lab, world, scene, good, rows
):
    c, log = scene()
    r = post_lab(
        log, good(), role=role, farm_query=str(world["fid"]) if named_farm else None
    )
    assert r.status_code == 201, r.text
    j = r.json()
    uid = j["labor_usage_id"]
    assert (
        j["work_log_id"] == str(log["work_log_id"])
        and j["labor_type"] == "HIRED"
        and j["pay_basis"] == "DAY"
    )
    assert (
        j["paid_yn"] is True
        and float(j["work_days"]) == 2
        and j["is_cancelled"] is False
        and j["warnings"] == []
    )
    (u,) = _usage_rows(rows, log["work_log_id"])
    assert str(u["labor_usage_id"]) == uid and u["unit_rate_amount"] == Decimal(150000)
    assert u["cash_cost_amount"] == Decimal(300000) and u[
        "management_cost_amount"
    ] == Decimal(300000)
    cost = _costs(rows, uid)
    assert (
        [(x["recognition_basis"], x["amount"]) for x in cost]
        == [
            ("MANAGEMENT", Decimal(300000)),
        ]
    )  # ADR-0110 sec. 3: ONE row, the cash basis is judged by the inclusion table (ADR-0098)
    for x in cost:  # direct cost of the cycle (ADR-0012), labor class, work date as the incurred date
        assert (
            x["cost_origin"] == "DIRECT"
            and x["cost_category"] == "LABOR"
            and x["incurred_date"] == log["log_date"]
        )
        assert x["crop_cycle_id"] == c["crop_cycle_id"] and x["cancelled_at"] is None
    (code,) = rows(
        """SELECT cd.detail_code FROM code_detail cd WHERE cd.detail_id = %s""",
        (cost[0]["cost_detail_code_id"],),
    )
    assert code["detail_code"] == "LABOR_COST"
    (a,) = rows(
        "SELECT * FROM audit_log WHERE entity_type='labor_usage' AND entity_id=%s AND action_type='CREATE'",
        (uid,),
    )
    assert (
        str(a["performed_by"]) == str(world["users"][role]["app_user_id"])
        and a["after_value"]["work_days"] == 2
    )
    if role == "FIELD_WORKER":  # FR-AUTH-04: no money field for a field worker
        for key in ("unit_rate_amount", "cash_cost_amount", "management_cost_amount"):
            assert key not in j, key
    else:
        assert (
            float(j["cash_cost_amount"]) == 300000
            and float(j["management_cost_amount"]) == 300000
        )
        assert float(j["unit_rate_amount"]) == 150000


def uuid_of(text):
    import uuid

    return uuid.UUID(text)


# @trace FR-LABOR-01
@tc("TC-FR-LABOR-01-02-IT")
def test_create_validation_is_400_and_changes_nothing(
    tc, post_lab, world, scene, good, rows
):
    c, log = scene()
    base = {"labor_type": "HIRED", "paid_yn": True, "work_hours": 8, "work_days": 1}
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
        ("work_hours", 0),
        ("work_hours", "abc"),
        ("work_hours", True),
        ("work_hours", "NaN"),
        ("work_hours", 10**13),
        ("work_days", -1),
        ("work_days", 0),
        ("work_days", "abc"),
        ("work_days", True),
        ("work_days", "NaN"),
        ("work_days", 10**13),
        ("unit_rate_amount", -5),
        ("unit_rate_amount", "abc"),
        ("unit_rate_amount", True),
        ("pay_basis", ""),
        ("pay_basis", "WEEK"),
        ("worker_id", "not-a-uuid"),
        ("worker_id", 5),
        ("surprise", 1),
        ("labor_usage_id", NOBODY),
        ("cash_cost_amount", 1),
        ("management_cost_amount", 1),
        ("work_log_id", NOBODY),
    ]
    for key, value in bad_values:
        r = post_lab(log, {**base, key: value})
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (
            key,
            value,
            r.status_code,
            r.text,
        )
    for key in ("labor_type", "paid_yn"):  # required fields
        r = post_lab(log, {k: v for k, v in base.items() if k != key})
        assert r.status_code == 400 and key in field_errors(r), (key, r.text)
    r = post_lab(
        log, {"labor_type": "HIRED", "paid_yn": True}
    )  # neither hours nor days (TC-FR-LABOR-01-07)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (
        r.text
    )
    assert post_lab(log, ["x"]).status_code == 400
    assert post_lab(log, {}).status_code == 400
    # impossible pairs of type and pay basis (ADR-0067: contract = JOB, own and family labor are never a contract)
    for lt, pb in (("CONTRACTED", "DAY"), ("SELF", "JOB"), ("FAMILY", "JOB")):
        r = post_lab(log, good(labor_type=lt, pay_basis=pb))
        assert r.status_code == 400 and "pay_basis" in field_errors(r), (lt, pb, r.text)
    # a worker has to be a member of the same account
    r = post_lab(log, good(worker_id=str(world["owner_b"]["app_user_id"])))
    assert r.status_code == 400 and "worker_id" in field_errors(r), r.text
    r = post_lab(log, good(worker_id=NOBODY))
    assert r.status_code == 400 and "worker_id" in field_errors(r), r.text
    assert _usage_rows(rows, log["work_log_id"]) == []
    assert (
        rows(
            "SELECT count(*) AS n FROM cost_log WHERE crop_cycle_id=%s",
            (c["crop_cycle_id"],),
        )[0]["n"]
        == 0
    )
    ok = post_lab(
        log, good(worker_id=str(world["users"]["FIELD_WORKER"]["app_user_id"]))
    )
    assert ok.status_code == 201, ok.text
    assert ok.json()["worker_id"] == str(world["users"]["FIELD_WORKER"]["app_user_id"])


# @trace FR-LABOR-01
@tc("TC-FR-LABOR-01-03-IT")
def test_create_permissions_and_scope(
    tc, client, world, post_lab, scene, mk_cycle, mk_log, assign, good, rows
):
    c, log = scene()
    for role in ("SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"):
        for q in (None, str(world["fid"])):
            r = post_lab(log, good(), role=role, farm_query=q)
            assert (
                r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
            ), (role, q, r.text)
    for hdr in (
        world["h_b"],
        world["h_lonely"],
        world["h_fw2"],
    ):  # other account / no membership / not assigned
        r = client.post(f"{LOGS}/{log['work_log_id']}/labor", json=good(), headers=hdr)
        assert r.status_code == 403, r.text
    assert post_lab(log, good(), farm_query=str(world["fid_b"])).status_code == 403
    assert (
        client.post(
            f"{LOGS}/{NOBODY}/labor", json=good(), headers=world["h"]["FARM_OWNER"]
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"{LOGS}/not-a-uuid/labor", json=good(), headers=world["h"]["FARM_OWNER"]
        ).status_code
        == 404
    )
    assert (
        client.post(f"{LOGS}/{log['work_log_id']}/labor", json=good()).status_code
        == 401
    )
    other = mk_cycle()  # revoked assignment: the worker lost the cycle
    assign(other, world["users"]["FIELD_WORKER"], revoked=True)
    other_log = mk_log(other, world["users"]["FARM_OWNER"])
    assert post_lab(other_log, good(), role="FIELD_WORKER").status_code == 403
    assert (
        _usage_rows(rows, log["work_log_id"]) == []
        and _usage_rows(rows, other_log["work_log_id"]) == []
    )
    assert (
        rows(
            "SELECT count(*) AS n FROM cost_log WHERE crop_cycle_id=%s",
            (c["crop_cycle_id"],),
        )[0]["n"]
        == 0
    )
    # a field worker may add labor to a log written by someone else on his assigned cycle (ADR-0168)
    assert post_lab(log, {k: v for k, v in good().items() if k not in ("unit_price_amount", "unit_rate_amount")}, role="FIELD_WORKER").status_code == 201


# @trace FR-LABOR-01
@tc("TC-FR-LABOR-01-07-IT")
@pytest.mark.parametrize("labor_type", ["SELF", "FAMILY", "HIRED", "CONTRACTED"])
def test_all_four_types_with_hours_or_days(tc, labor_type, post_lab, scene, good, rows):
    _c, log = scene()
    by_hours = post_lab(
        log, {"labor_type": labor_type, "paid_yn": True, "work_hours": 8}
    )
    assert by_hours.status_code == 201, by_hours.text
    assert (
        float(by_hours.json()["work_hours"]) == 8
        and float(by_hours.json()["work_days"]) == 1
    )  # 8 h = 1 day
    by_days = post_lab(
        log, {"labor_type": labor_type, "paid_yn": False, "work_days": 3}
    )
    assert (
        by_days.status_code == 201
        and float(by_days.json()["work_days"]) == 3
        and by_days.json()["work_hours"] is None
    )
    assert by_days.json()["pay_basis"] == (
        "JOB" if labor_type == "CONTRACTED" else "DAY"
    )
    assert len(_usage_rows(rows, log["work_log_id"])) == 2
    for body in (
        {"labor_type": "OUTSOURCED", "paid_yn": True, "work_days": 1},
        {"labor_type": labor_type, "paid_yn": True},
    ):
        assert post_lab(log, body).status_code == 400
    assert len(_usage_rows(rows, log["work_log_id"])) == 2


# @trace FR-LABOR-03
@tc("TC-FR-LABOR-03-07-IT")
def test_paid_hired_labor_has_equal_cash_and_management_cost(
    tc, post_lab, scene, good, rows
):
    _c, log = scene()
    r = post_lab(log, good(work_days=1))
    assert r.status_code == 201, r.text
    assert (
        float(r.json()["cash_cost_amount"])
        == 150000
        == float(r.json()["management_cost_amount"])
    )
    (u,) = _usage_rows(rows, log["work_log_id"])
    assert u["cash_cost_amount"] == u["management_cost_amount"] == Decimal(150000)


# @trace FR-LABOR-03
@tc("TC-FR-LABOR-03-06-UT", "TC-FR-LABOR-03-01-IT")
@pytest.mark.parametrize("labor_type", ["SELF", "FAMILY"])
def test_unpaid_own_labor_cash_zero_and_management_at_standard_rate(
    tc, labor_type, post_lab, world, rf, scene, good, rows
):
    _std(rf, world, labor_type, 120000)
    _c, log = scene()
    r = post_lab(log, {"labor_type": labor_type, "paid_yn": False, "work_days": 1})
    assert r.status_code == 201, r.text
    j = r.json()
    assert (
        float(j["cash_cost_amount"]) == 0
        and float(j["management_cost_amount"]) == 120000
    )
    assert (
        float(j["unit_rate_amount"]) == 120000 and j["warnings"] == []
    )  # the standard rate is frozen on the row
    (u,) = _usage_rows(rows, log["work_log_id"])
    assert u["cash_cost_amount"] == Decimal(0) and u[
        "management_cost_amount"
    ] == Decimal(120000)
    cost = _costs(
        rows, j["labor_usage_id"]
    )  # ADR-0110/0098: unpaid own labor is a management-basis cost only
    assert [(x["recognition_basis"], x["amount"]) for x in cost] == [
        ("MANAGEMENT", Decimal(120000))
    ]


# @trace FR-LABOR-03
@tc("TC-FR-LABOR-03-01-IT")
def test_paid_own_labor_counts_on_both_bases_and_an_explicit_rate_wins(
    tc, post_lab, world, rf, scene, rows
):
    _std(rf, world, "FAMILY", 120000)
    _c, log = scene()
    r = post_lab(
        log,
        {
            "labor_type": "FAMILY",
            "paid_yn": True,
            "work_days": 2,
            "unit_rate_amount": 100000,
        },
    )
    assert (
        float(r.json()["cash_cost_amount"]) == 200000
        and float(r.json()["management_cost_amount"]) == 200000
    )
    assert [
        x["recognition_basis"] for x in _costs(rows, r.json()["labor_usage_id"])
    ] == ["MANAGEMENT"]
    r2 = post_lab(
        log,
        {
            "labor_type": "FAMILY",
            "paid_yn": False,
            "work_days": 2,
            "unit_rate_amount": 90000,
        },
    )
    assert (
        float(r2.json()["cash_cost_amount"]) == 0
        and float(r2.json()["management_cost_amount"]) == 180000
    )


# @trace FR-LABOR-03
@tc("TC-FR-LABOR-03-06-UT", "TC-FR-LABOR-02-06-UT")
def test_missing_standard_rate_gives_zero_cost_with_a_warning(
    tc, post_lab, scene, rows
):
    c, log = scene()
    r = post_lab(log, {"labor_type": "SELF", "paid_yn": False, "work_days": 2})
    assert r.status_code == 201, r.text
    j = r.json()
    assert [w["code"] for w in j["warnings"]] == ["UNIT_RATE_MISSING"]
    assert (
        float(j["management_cost_amount"]) == 0
        and float(j["cash_cost_amount"]) == 0
        and j["unit_rate_amount"] is None
    )
    (cost,) = _costs(rows, j["labor_usage_id"])
    assert (
        cost["amount"] == Decimal(0)
        and cost["recognition_basis"] == "MANAGEMENT"
        and cost["crop_cycle_id"] == c["crop_cycle_id"]
    )
    # hired labor without a given rate and without a standard rate: same
    h = post_lab(log, {"labor_type": "HIRED", "paid_yn": True, "work_hours": 8})
    assert [w["code"] for w in h.json()["warnings"]] == ["UNIT_RATE_MISSING"] and float(
        h.json()["work_days"]
    ) == 1


# @trace FR-LABOR-06
@tc("TC-FR-LABOR-06-12-IT")
def test_standard_rate_is_taken_from_the_version_of_the_work_date_and_stays_on_the_row(
    tc, post_lab, world, rf, scene, rows
):
    _std(rf, world, "SELF", 120000, date(2027, 1, 1), date(2027, 6, 30))
    _std(rf, world, "SELF", 130000, date(2027, 7, 1))
    _c, may = scene(log_date=date(2027, 5, 20))
    _c2, aug = scene(log_date=date(2027, 8, 20))
    _c3, early = scene(log_date=date(2026, 12, 31))
    body = {"labor_type": "SELF", "paid_yn": False, "work_days": 1}
    a = post_lab(may, body).json()
    b = post_lab(aug, body).json()
    c = post_lab(early, body).json()
    assert (
        float(a["management_cost_amount"]) == 120000
        and float(b["management_cost_amount"]) == 130000
    )
    assert c["unit_rate_amount"] is None and [w["code"] for w in c["warnings"]] == [
        "UNIT_RATE_MISSING"
    ]
    # a later change of the standard rate never touches the rows already written
    _std(rf, world, "SELF", 999999, date(2027, 9, 1))
    (u,) = _usage_rows(rows, may["work_log_id"])
    assert u["unit_rate_amount"] == Decimal(120000) and u[
        "management_cost_amount"
    ] == Decimal(120000)


# @trace FR-LABOR-07
@tc("TC-FR-LABOR-07-01-IT", "TC-FR-LABOR-07-06-UT")
def test_contract_labor_takes_the_amount_as_is_and_ignores_the_standard_rate(
    tc, post_lab, world, rf, scene, good, rows
):
    _std(rf, world, "HIRED", 150000)
    _std(rf, world, "SELF", 120000)
    _c, log = scene()
    r = post_lab(
        log,
        good(
            labor_type="CONTRACTED", work_days=5, unit_rate_amount=500000, paid_yn=False
        ),
    )
    assert r.status_code == 201, r.text
    j = r.json()
    assert j["pay_basis"] == "JOB" and float(j["cash_cost_amount"]) == 500000 == float(
        j["management_cost_amount"]
    )
    assert (
        float(j["unit_rate_amount"]) == 500000
    )  # the contract amount, not days x rate
    assert [
        (x["recognition_basis"], x["amount"]) for x in _costs(rows, j["labor_usage_id"])
    ] == [("MANAGEMENT", Decimal(500000))]
    # a hired person on a job basis: same rule; no standard rate is looked up
    h = post_lab(
        log,
        good(labor_type="HIRED", pay_basis="JOB", work_hours=6, unit_rate_amount=70000),
    )
    assert h.status_code == 201 and float(h.json()["cash_cost_amount"]) == 70000
    # a contract without an amount: zero, with the warning, and the standard rate of HIRED is NOT used
    z = post_lab(log, {"labor_type": "CONTRACTED", "paid_yn": True, "work_hours": 4})
    assert float(z.json()["cash_cost_amount"]) == 0 and [
        w["code"] for w in z.json()["warnings"]
    ] == ["UNIT_RATE_MISSING"]
    # DAY basis in the same request shape uses days x rate
    d = post_lab(log, good(work_days=1.5, unit_rate_amount=100000, pay_basis="DAY"))
    assert float(d.json()["cash_cost_amount"]) == 150000


# @trace FR-LABOR-07
@tc("TC-FR-LABOR-07-07-IT", "TC-FR-LABOR-07-05-UT")
def test_farm_hours_per_day_setting_applies_to_new_input_only(
    tc, post_lab, world, scene, good, rows
):
    fid = world["fid"]
    _c, log = scene()
    try:
        rows(
            "UPDATE farm_business SET labor_hours_per_day = 6 WHERE farm_business_id = %s",
            (fid,),
        )
        old = post_lab(log, good(work_days="__omit__", work_hours=6)).json()
        assert (
            float(old["work_days"]) == 1 and float(old["cash_cost_amount"]) == 150000
        )  # 6 h / 6 h per day
        half = post_lab(log, good(work_days="__omit__", work_hours=3)).json()
        assert (
            float(half["work_days"]) == 0.5 and float(half["cash_cost_amount"]) == 75000
        )
        rows(
            "UPDATE farm_business SET labor_hours_per_day = 8 WHERE farm_business_id = %s",
            (fid,),
        )
        new = post_lab(log, good(work_days="__omit__", work_hours=4)).json()
        assert (
            float(new["work_days"]) == 0.5 and float(new["cash_cost_amount"]) == 75000
        )  # 4 h / 8 h per day
        # rows written before the change are not re-read with the new setting
        (u0,) = rows(
            "SELECT work_hours, work_days, cash_cost_amount FROM labor_usage WHERE labor_usage_id=%s",
            (old["labor_usage_id"],),
        )
        assert (
            u0["work_hours"] == Decimal(6)
            and u0["work_days"] == Decimal(1)
            and u0["cash_cost_amount"] == Decimal(150000)
        )
        # confirmed days win over the converted hours (ADR-0067: hours are a suggestion)
        both = post_lab(log, good(work_days=2, work_hours=4)).json()
        assert (
            float(both["work_days"]) == 2
            and float(both["work_hours"]) == 4
            and float(both["cash_cost_amount"]) == 300000
        )
        # a farm without the setting uses the default 8
        rows(
            "UPDATE farm_business SET labor_hours_per_day = NULL WHERE farm_business_id = %s",
            (fid,),
        )
        dflt = post_lab(log, good(work_days="__omit__", work_hours=4)).json()
        assert float(dflt["work_days"]) == 0.5
        # a non-terminating division is kept unrounded in the row, only money is rounded
        rows(
            "UPDATE farm_business SET labor_hours_per_day = 3 WHERE farm_business_id = %s",
            (fid,),
        )
        third = post_lab(
            log, good(work_days="__omit__", work_hours=1, unit_rate_amount=100)
        ).json()
        assert float(third["cash_cost_amount"]) == 33.33
        (u3,) = rows(
            "SELECT work_days FROM labor_usage WHERE labor_usage_id=%s",
            (third["labor_usage_id"],),
        )
        assert u3["work_days"] > Decimal("0.3333333333") and u3["work_days"] < Decimal(
            "0.3333333334"
        )
    finally:
        rows(
            "UPDATE farm_business SET labor_hours_per_day = 8 WHERE farm_business_id = %s",
            (fid,),
        )


# @trace FR-LABOR-01
@tc("TC-FR-LABOR-01-07-IT")
def test_closed_month_and_season_and_cancelled_log_reject_with_409(
    tc, post_lab, world, rf, scene, good, rows
):
    c, log = scene(log_date=date(2027, 7, 15))
    cp = rf.insert(
        "close_period",
        farm_business_id=world["fid"],
        close_type="MONTHLY_CLOSE",
        period_year_month="2027-07",
    )
    for role in ("FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER"):
        r = post_lab(log, {k: v for k, v in good().items() if k not in ("unit_price_amount", "unit_rate_amount")}, role=role)  # no money: a FIELD_WORKER may not send any
        assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", (
            r.text
        )
        assert "재오픈" in r.json()["message"]
    assert _usage_rows(rows, log["work_log_id"]) == []
    assert (
        rows(
            "SELECT count(*) AS n FROM cost_log WHERE crop_cycle_id=%s",
            (c["crop_cycle_id"],),
        )[0]["n"]
        == 0
    )
    rows(
        "UPDATE close_period SET is_active = FALSE WHERE close_period_id = %s",
        (cp["close_period_id"],),
    )
    assert post_lab(log, good()).status_code == 201
    rf.insert(
        "close_period",
        farm_business_id=world["fid"],
        crop_cycle_id=c["crop_cycle_id"],
        close_type="SEASON_CLOSE",
    )
    r = post_lab(log, good())
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD", r.text
    _c2, dead = scene(cancelled=True)
    r = post_lab(dead, good())
    assert (
        r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    ), r.text
    assert _usage_rows(rows, dead["work_log_id"]) == []


# @trace FR-LABOR-01
@tc("TC-FR-LABOR-01-01-IT")
def test_list_of_a_work_log_is_for_labor_view_roles_and_marks_cancelled_rows(
    tc, client, world, post_lab, patch_lab, scene, good
):
    _c, log = scene()
    first = post_lab(log, good()).json()
    second = post_lab(log, good(work_days=1)).json()
    assert (
        patch_lab(
            second["labor_usage_id"], {"work_days": 0, "reason": "잘못 추가"}
        ).status_code
        == 200
    )
    url = f"{LOGS}/{log['work_log_id']}/labor"
    for role in ("FARM_OWNER", "FARM_MANAGER", "ACCOUNT_MANAGER"):
        r = client.get(url, headers=world["h"][role])
        assert r.status_code == 200, (role, r.text)
        items = r.json()["items"]
        assert [i["labor_usage_id"] for i in items] == [
            first["labor_usage_id"],
            second["labor_usage_id"],
        ]
        assert [i["is_cancelled"] for i in items] == [False, True]
        assert float(items[0]["cash_cost_amount"]) == 300000
    r = client.get(
        url,
        params={"farm_business_id": str(world["fid"])},
        headers=world["h"]["FARM_OWNER"],
    )
    assert r.status_code == 200
    for role in ("FIELD_WORKER", "SALES_MANAGER", "CONSULTANT", "SYS_ADMIN"):
        assert client.get(url, headers=world["h"][role]).status_code == 403, role
    assert (
        client.get(
            url,
            params={"farm_business_id": str(world["fid_b"])},
            headers=world["h"]["FARM_OWNER"],
        ).status_code
        == 403
    )
    assert client.get(url, headers=world["h_b"]).status_code == 403
    assert (
        client.get(
            f"{LOGS}/{NOBODY}/labor", headers=world["h"]["FARM_OWNER"]
        ).status_code
        == 403
    )
    assert (
        client.get(f"{LOGS}/xyz/labor", headers=world["h"]["FARM_OWNER"]).status_code
        == 404
    )
