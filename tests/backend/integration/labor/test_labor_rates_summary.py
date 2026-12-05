"""Standard daily rates (effective-date versions, ADR-0054 pattern C) and the labor cost summary
(FR-LABOR-02, FR-LABOR-03, FR-LABOR-04, FR-LABOR-06; ADR-0067, ADR-0098, BMD-0013).

@trace FR-LABOR-02, FR-LABOR-03, FR-LABOR-04, FR-LABOR-06
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest
from lab_tcmark import NOBODY, RATES, SUMMARY, field_errors, tc


def _body(**over):
    b = {
        "labor_type": "FAMILY",
        "standard_daily_rate": 120000,
        "effective_start_date": "2027-01-01",
    }
    b.update(over)
    return {k: v for k, v in b.items() if v != "__omit__"}


# @trace FR-LABOR-04, FR-LABOR-06
@tc("TC-FR-LABOR-04-02-IT", "TC-FR-LABOR-06-01-IT", "TC-FR-LABOR-04-07-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER"])
@pytest.mark.parametrize("where", ["body", "query", "both"])
def test_create_and_list_standard_rates(
    tc, role, where, post_rate, rate_rows, client, world
):
    q = str(world["fid"]) if where in ("query", "both") else None
    r = post_rate(
        _body(
            labor_type="SELF",
            standard_daily_rate=20.5,
            effective_start_date="2027-05-10",
        ),
        role=role,
        farm_query=q,
        farm_in_body=where in ("body", "both"),
    )
    assert r.status_code == 201, r.text
    j = r.json()
    assert (
        j["labor_type"] == "SELF"
        and float(j["standard_daily_rate"]) == 20.5
        and j["effective_start_date"] == "2027-05-10"
    )
    assert (
        j["effective_end_date"] is None
        and j["farm_business_id"] == str(world["fid"])
        and j["labor_rate_id"]
    )
    (row,) = rate_rows("SELF")
    assert row["standard_daily_rate"] == Decimal("20.5") and str(
        row["created_by"]
    ) == str(world["users"][role]["app_user_id"])
    g = client.get(
        RATES, params={"farm_business_id": str(world["fid"])}, headers=world["h"][role]
    )
    assert g.status_code == 200, g.text
    assert [i["labor_rate_id"] for i in g.json()["items"]] == [j["labor_rate_id"]]
    f = client.get(
        RATES,
        params={"farm_business_id": str(world["fid"]), "labor_type": "FAMILY"},
        headers=world["h"][role],
    )
    assert f.status_code == 200 and f.json()["items"] == []
    bad = client.get(
        RATES,
        params={"farm_business_id": str(world["fid"]), "labor_type": "CONTRACTED"},
        headers=world["h"][role],
    )
    assert bad.status_code == 400 and "labor_type" in field_errors(bad)


# @trace FR-LABOR-04
@tc("TC-FR-LABOR-04-01-IT")
def test_list_requires_the_account_and_hides_other_accounts(
    tc, client, world, post_rate
):
    post_rate(_body())
    r = client.get(
        RATES, headers=world["h"]["FARM_OWNER"]
    )  # no account named: 400, never a list of every account
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (
        r.text
    )
    r = client.get(
        RATES,
        params={"farm_business_id": str(world["fid"])},
        headers=world["h"]["FARM_MANAGER"],
    )
    assert r.status_code == 200 and len(r.json()["items"]) == 1
    r = client.get(
        RATES,
        params={"farm_business_id": str(world["fid_b"])},
        headers=world["h"]["FARM_OWNER"],
    )
    assert r.status_code == 403
    r = client.get(
        RATES, params={"farm_business_id": str(world["fid_b"])}, headers=world["h_b"]
    )
    assert r.status_code == 200 and r.json()["items"] == []


# @trace FR-LABOR-04
@tc("TC-FR-LABOR-04-03-IT", "TC-FR-LABOR-06-02-IT")
def test_create_validation_is_400_and_changes_nothing(
    tc, post_rate, rate_rows, client, world
):
    bad_values = [
        ("labor_type", ""),
        ("labor_type", "CONTRACTED"),
        ("labor_type", "ALIEN"),
        ("labor_type", 5),
        ("labor_type", None),
        ("standard_daily_rate", -1),
        ("standard_daily_rate", 0),
        ("standard_daily_rate", "abc"),
        ("standard_daily_rate", True),
        ("standard_daily_rate", "NaN"),
        ("standard_daily_rate", 10**13),
        ("standard_daily_rate", None),
        ("effective_start_date", "2027-13-40"),
        ("effective_start_date", ""),
        ("effective_start_date", "yesterday"),
        ("effective_start_date", 20270101),
        ("effective_start_date", None),
        ("effective_end_date", "2027-12-31"),
        ("labor_rate_id", NOBODY),
        ("surprise", 1),
        ("farm_business_id", "not-a-uuid"),
        ("reason", ""),
        ("reason", "x" * 501),
    ]
    for key, value in bad_values:
        r = post_rate(_body(**{key: value}))
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (
            key,
            value,
            r.status_code,
            r.text,
        )
    for key in ("labor_type", "standard_daily_rate", "effective_start_date"):
        r = post_rate({k: v for k, v in _body().items() if k != key})
        assert r.status_code == 400 and key in field_errors(r), (key, r.text)
    assert (
        client.post(RATES, json=["x"], headers=world["h"]["FARM_OWNER"]).status_code
        == 400
    )
    r = post_rate(_body(), farm_in_body=False)  # no account named at all
    assert r.status_code == 400 and "farm_business_id" in field_errors(r), r.text
    assert rate_rows() == []


# @trace FR-LABOR-04
@tc("TC-FR-LABOR-04-04-IT", "TC-FR-LABOR-04-08-IT", "TC-FR-LABOR-06-07-IT")
def test_rate_permissions_and_scope(tc, client, world, post_rate, rate_rows):
    for role in (
        "FIELD_WORKER",
        "SALES_MANAGER",
        "ACCOUNT_MANAGER",
        "CONSULTANT",
        "SYS_ADMIN",
    ):
        for q in (None, str(world["fid"])):
            r = post_rate(_body(), role=role, farm_query=q)
            assert (
                r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
            ), (role, q, r.text)
        g = client.get(
            RATES,
            params={"farm_business_id": str(world["fid"])},
            headers=world["h"][role],
        )
        assert g.status_code == 403, (role, g.text)
    assert (
        client.post(
            RATES, json=_body(farm_business_id=str(world["fid"])), headers=world["h_b"]
        ).status_code
        == 403
    )
    assert (
        client.post(
            RATES,
            json=_body(farm_business_id=str(world["fid"])),
            headers=world["h_lonely"],
        ).status_code
        == 403
    )
    r = post_rate(
        _body(), farm_query=str(world["fid_b"])
    )  # the query names another account than the body
    assert r.status_code == 403
    assert (
        client.post(RATES, json=_body(farm_business_id=str(world["fid"]))).status_code
        == 401
    )
    assert (
        client.get(RATES, params={"farm_business_id": str(world["fid"])}).status_code
        == 401
    )
    assert rate_rows() == []


# @trace FR-LABOR-06
@tc("TC-FR-LABOR-06-11-IT", "TC-FR-LABOR-04-07-IT")
def test_new_version_closes_the_previous_one_and_keeps_its_value(
    tc, post_rate, rate_rows, rows, world
):
    first = post_rate(_body(effective_start_date="2027-01-01")).json()
    second = post_rate(
        _body(
            standard_daily_rate=130000, effective_start_date="2027-07-01", reason="인상"
        )
    )
    assert second.status_code == 201, second.text
    old, new = rate_rows("FAMILY")
    assert str(old["labor_rate_id"]) == first["labor_rate_id"]
    assert old["effective_end_date"] == date(2027, 6, 30) and old[
        "standard_daily_rate"
    ] == Decimal(120000)
    assert new["effective_end_date"] is None and new["standard_daily_rate"] == Decimal(
        130000
    )
    assert second.json()["effective_end_date"] is None
    # the closing of the old version is audited with before and after
    (a,) = rows(
        "SELECT * FROM audit_log WHERE entity_type='labor_rate_standard' AND entity_id=%s AND action_type='UPDATE'",
        (first["labor_rate_id"],),
    )
    assert (
        a["before_value"]["effective_end_date"] is None
        and a["after_value"]["effective_end_date"] == "2027-06-30"
    )
    assert (
        a["before_value"]["standard_daily_rate"]
        == 120000
        == a["after_value"]["standard_daily_rate"]
    )
    (c,) = rows(
        "SELECT * FROM audit_log WHERE entity_type='labor_rate_standard' AND entity_id=%s AND action_type='CREATE'",
        (second.json()["labor_rate_id"],),
    )
    assert c["after_value"]["standard_daily_rate"] == 130000 and c["reason"] == "인상"
    # other types and the other direction (a version in the middle) leave the rest alone
    post_rate(_body(labor_type="SELF", standard_daily_rate=99000))
    assert rate_rows("SELF")[0]["effective_end_date"] is None
    mid = post_rate(
        _body(standard_daily_rate=125000, effective_start_date="2027-04-01")
    )
    assert (
        mid.status_code == 201 and mid.json()["effective_end_date"] == "2027-06-30"
    ), mid.text
    rows_ = rate_rows("FAMILY")
    assert [
        (r["effective_start_date"], r["effective_end_date"], r["standard_daily_rate"])
        for r in rows_
    ] == [
        (date(2027, 1, 1), date(2027, 3, 31), Decimal(120000)),
        (date(2027, 4, 1), date(2027, 6, 30), Decimal(125000)),
        (date(2027, 7, 1), None, Decimal(130000)),
    ]


# @trace FR-LABOR-04
@tc("TC-FR-LABOR-04-07-IT")
def test_a_second_version_with_the_same_start_date_is_409(tc, post_rate, rate_rows):
    assert post_rate(_body()).status_code == 201
    r = post_rate(_body(standard_daily_rate=150000))
    assert r.status_code == 409 and r.json()["error_code"] == "CONFLICT", r.text
    assert len(rate_rows()) == 1 and rate_rows()[0]["standard_daily_rate"] == Decimal(
        120000
    )
    # the same start date of another type is another series
    assert post_rate(_body(labor_type="SELF")).status_code == 201


# @trace FR-LABOR-06
@tc("TC-FR-LABOR-06-03-IT", "TC-FR-LABOR-06-13-IT")
@pytest.mark.parametrize("named_farm", [False, True])
def test_end_a_version(tc, named_farm, client, world, post_rate, rate_rows, rows):
    rid = post_rate(_body()).json()["labor_rate_id"]
    url = f"{RATES}/{rid}/end"
    params = {"farm_business_id": str(world["fid"])} if named_farm else None
    r = client.post(
        url,
        params=params,
        json={"end_date": "2027-09-30", "reason": "단가 폐지"},
        headers=world["h"]["FARM_MANAGER"],
    )
    assert r.status_code == 200, r.text
    assert (
        r.json()["effective_end_date"] == "2027-09-30"
        and r.json()["labor_rate_id"] == rid
    )
    (row,) = rate_rows()
    assert row["effective_end_date"] == date(2027, 9, 30) and row[
        "standard_daily_rate"
    ] == Decimal(120000)
    (a,) = rows(
        "SELECT * FROM audit_log WHERE entity_type='labor_rate_standard' AND entity_id=%s AND action_type='UPDATE'",
        (rid,),
    )
    assert a["reason"] == "단가 폐지" and a["actor_role"] == "FARM_MANAGER"
    assert (
        a["before_value"]["effective_end_date"] is None
        and a["after_value"]["effective_end_date"] == "2027-09-30"
    )
    assert str(a["performed_by"]) == str(world["users"]["FARM_MANAGER"]["app_user_id"])


# @trace FR-LABOR-06
@tc("TC-FR-LABOR-06-03-IT")
def test_end_date_defaults_to_today(tc, client, world, post_rate, rate_rows):
    rid = post_rate(_body(effective_start_date="2020-01-01")).json()["labor_rate_id"]
    r = client.post(
        f"{RATES}/{rid}/end",
        json={"reason": "오늘 종료"},
        headers=world["h"]["FARM_OWNER"],
        params={"farm_business_id": str(world["fid"])},
    )
    assert r.status_code == 200, r.text
    today = date.today()
    assert rate_rows()[0]["effective_end_date"] in (
        today,
        today - timedelta(days=1),
        today + timedelta(days=1),
    )


# @trace FR-LABOR-06
@tc("TC-FR-LABOR-06-04-IT", "TC-FR-LABOR-06-13-IT", "TC-FR-LABOR-06-06-IT")
def test_end_validation_and_mandatory_reason(
    tc, client, world, post_rate, rate_rows, rows
):
    rid = post_rate(_body(effective_start_date="2027-05-01")).json()["labor_rate_id"]
    url = f"{RATES}/{rid}/end"
    hdr = world["h"]["FARM_OWNER"]
    for body in (
        {},
        {"end_date": "2027-12-31"},
        {"reason": ""},
        {"reason": "  "},
        {"reason": None},
        {"reason": 5},
        {"reason": "x" * 501},
        {"reason": "ok", "end_date": "2027-13-40"},
        {"reason": "ok", "end_date": "2027-04-30"},  # before the start date
        {"reason": "ok", "end_date": 5},
        {"reason": "ok", "end_date": ""},
        {"reason": "ok", "surprise": 1},
    ):
        r = client.post(url, json=body, headers=hdr)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (
            body,
            r.status_code,
            r.text,
        )
    assert client.post(url, json=["x"], headers=hdr).status_code == 400
    assert rate_rows()[0]["effective_end_date"] is None
    assert (
        rows(
            "SELECT count(*) AS n FROM audit_log WHERE entity_type='labor_rate_standard' AND entity_id=%s AND "
            "action_type='UPDATE'",
            (rid,),
        )[0]["n"]
        == 0
    )
    ok = client.post(
        url, json={"reason": "첫 종료", "end_date": "2027-05-01"}, headers=hdr
    )  # one day long: fine
    assert ok.status_code == 200, ok.text
    assert (
        rows(
            "SELECT count(*) AS n FROM audit_log WHERE entity_type='labor_rate_standard' AND entity_id=%s AND "
            "action_type='UPDATE'",
            (rid,),
        )[0]["n"]
        == 1
    )


# @trace FR-LABOR-06
@tc("TC-FR-LABOR-06-05-IT")
def test_ending_a_version_twice_or_one_closed_by_a_successor_is_409(
    tc, client, world, post_rate, rate_rows
):
    first = post_rate(_body()).json()["labor_rate_id"]
    hdr = world["h"]["FARM_OWNER"]
    ok = client.post(
        f"{RATES}/{first}/end",
        json={"reason": "종료", "end_date": "2027-03-31"},
        headers=hdr,
    )
    assert ok.status_code == 200
    again = client.post(
        f"{RATES}/{first}/end",
        json={"reason": "또 종료", "end_date": "2027-02-28"},
        headers=hdr,
    )
    assert (
        again.status_code == 409
        and again.json()["error_code"] == "INVALID_STATE_TRANSITION"
    ), again.text
    assert rate_rows()[0]["effective_end_date"] == date(2027, 3, 31)
    a = post_rate(_body(labor_type="SELF", effective_start_date="2027-01-01")).json()[
        "labor_rate_id"
    ]
    post_rate(
        _body(
            labor_type="SELF", effective_start_date="2027-07-01", standard_daily_rate=1
        )
    )
    r = client.post(
        f"{RATES}/{a}/end", json={"reason": "이미 종료됨"}, headers=hdr
    )  # already closed by the successor
    assert (
        r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    ), r.text
    assert rate_rows("SELF")[0]["effective_end_date"] == date(2027, 6, 30)


# @trace FR-LABOR-06
@tc("TC-FR-LABOR-06-07-IT")
def test_end_permissions_and_scope(tc, client, world, post_rate, rate_rows):
    rid = post_rate(_body()).json()["labor_rate_id"]
    url = f"{RATES}/{rid}/end"
    body = {"reason": "x"}
    for role in (
        "FIELD_WORKER",
        "SALES_MANAGER",
        "ACCOUNT_MANAGER",
        "CONSULTANT",
        "SYS_ADMIN",
    ):
        for q in (None, str(world["fid"])):
            r = client.post(
                url,
                params={"farm_business_id": q} if q else None,
                json=body,
                headers=world["h"][role],
            )
            assert (
                r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
            ), (role, q, r.text)
    for hdr in (world["h_b"], world["h_lonely"]):
        assert client.post(url, json=body, headers=hdr).status_code == 403
    assert (
        client.post(
            url,
            params={"farm_business_id": str(world["fid_b"])},
            json=body,
            headers=world["h"]["FARM_OWNER"],
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"{RATES}/{NOBODY}/end", json=body, headers=world["h"]["FARM_OWNER"]
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"{RATES}/not-a-uuid/end", json=body, headers=world["h"]["FARM_OWNER"]
        ).status_code
        == 404
    )
    assert client.post(url, json=body).status_code == 401
    assert rate_rows()[0]["effective_end_date"] is None


# @trace FR-LABOR-06
@tc("TC-FR-LABOR-06-12-IT")
def test_past_labor_cost_keeps_the_old_rate_after_a_new_version(
    tc, post_rate, client, world, scene, rows
):
    post_rate(
        _body(
            labor_type="SELF",
            standard_daily_rate=120000,
            effective_start_date="2027-01-01",
        )
    )
    _c, may = scene(log_date=date(2027, 5, 20))
    body = {"labor_type": "SELF", "paid_yn": False, "work_days": 1}
    first = client.post(
        f"/api/v1/work-logs/{may['work_log_id']}/labor",
        json=body,
        headers=world["h"]["FARM_OWNER"],
    ).json()
    post_rate(
        _body(
            labor_type="SELF",
            standard_daily_rate=130000,
            effective_start_date="2027-07-01",
        )
    )
    _c2, jul = scene(log_date=date(2027, 7, 20))
    second = client.post(
        f"/api/v1/work-logs/{jul['work_log_id']}/labor",
        json=body,
        headers=world["h"]["FARM_OWNER"],
    ).json()
    assert (
        float(first["management_cost_amount"]) == 120000
        and float(second["management_cost_amount"]) == 130000
    )
    (u,) = rows(
        "SELECT management_cost_amount, unit_rate_amount FROM labor_usage WHERE labor_usage_id=%s",
        (first["labor_usage_id"],),
    )
    assert u["management_cost_amount"] == Decimal(120000) and u[
        "unit_rate_amount"
    ] == Decimal(120000)
    (c,) = rows(
        "SELECT amount FROM cost_log WHERE source_table='labor_usage' AND source_id=%s",
        (first["labor_usage_id"],),
    )
    assert c["amount"] == Decimal(120000)


# ---- cost summary -----------------------------------------------------------------------------------------------------


def _fill(client, world, scene, rf):
    """A cycle with: own labor 2+1 days at 120,000 (unpaid), hired 2 days at 150,000, a cancelled hired row, a contract
    of 500,000, and a hired row on a cancelled work log (not counted)."""
    rf.insert(
        "labor_rate_standard",
        farm_business_id=world["fid"],
        labor_type="SELF",
        standard_daily_rate=120000,
        effective_start_date=date(2027, 1, 1),
    )
    c, log = scene()
    h = world["h"]["FARM_OWNER"]
    url = f"/api/v1/work-logs/{log['work_log_id']}/labor"
    ids = []
    for body in (
        {"labor_type": "SELF", "paid_yn": False, "work_days": 2},
        {"labor_type": "SELF", "paid_yn": False, "work_days": 1},
        {
            "labor_type": "HIRED",
            "paid_yn": True,
            "work_days": 2,
            "unit_rate_amount": 150000,
        },
        {
            "labor_type": "HIRED",
            "paid_yn": True,
            "work_days": 9,
            "unit_rate_amount": 150000,
        },
        {
            "labor_type": "CONTRACTED",
            "paid_yn": True,
            "work_days": 5,
            "unit_rate_amount": 500000,
        },
    ):
        r = client.post(url, json=body, headers=h)
        assert r.status_code == 201, r.text
        ids.append(r.json()["labor_usage_id"])
    cancel = client.patch(
        f"/api/v1/labor-usages/{ids[3]}",
        json={"work_days": 0, "reason": "오입력"},
        headers=h,
    )
    assert cancel.status_code == 200, cancel.text
    return c, log


# @trace FR-LABOR-02, FR-LABOR-03
@tc("TC-FR-LABOR-02-01-IT", "TC-FR-LABOR-02-07-IT", "TC-FR-LABOR-03-01-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER", "ACCOUNT_MANAGER"])
def test_cost_summary_by_type_and_basis(tc, role, client, world, scene, rf):
    c, _log = _fill(client, world, scene, rf)
    dead_cycle, dead_log = scene(
        cancelled=True
    )  # a usage on a cancelled work log must not count
    rf.insert(
        "labor_usage",
        work_log_id=dead_log["work_log_id"],
        labor_type="HIRED",
        paid_yn=True,
        work_days=3,
        cash_cost_amount=1,
        management_cost_amount=1,
    )
    r = client.get(
        SUMMARY, params={"crop_cycle_id": c["crop_cycle_id"]}, headers=world["h"][role]
    )
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["crop_cycle_id"] == c["crop_cycle_id"] and j["usage_count"] == 4
    assert (
        float(j["cash_cost_amount"]) == 800000
        and float(j["management_cost_amount"]) == 1160000
    )  # 0+300k+500k / 360k+300k+500k
    assert (
        float(j["difference_amount"]) == 360000
    )  # ADR-0098: management - cash = own labor
    by = {g["labor_type"]: g for g in j["by_labor_type"]}
    assert set(by) == {"SELF", "HIRED", "CONTRACTED"}
    assert by["SELF"]["usage_count"] == 2 and float(by["SELF"]["work_days"]) == 3
    assert (
        float(by["SELF"]["cash_cost_amount"]) == 0
        and float(by["SELF"]["management_cost_amount"]) == 360000
    )
    assert by["HIRED"]["usage_count"] == 1 and float(
        by["HIRED"]["cash_cost_amount"]
    ) == 300000 == float(by["HIRED"]["management_cost_amount"])
    assert float(by["CONTRACTED"]["cash_cost_amount"]) == 500000
    # the same figures with the account named, and a cycle without labor is an empty summary
    r2 = client.get(
        SUMMARY,
        params={
            "crop_cycle_id": c["crop_cycle_id"],
            "farm_business_id": str(world["fid"]),
        },
        headers=world["h"][role],
    )
    assert r2.status_code == 200 and r2.json() == j
    e = client.get(
        SUMMARY,
        params={"crop_cycle_id": dead_cycle["crop_cycle_id"]},
        headers=world["h"][role],
    )
    assert (
        e.status_code == 200
        and e.json()["usage_count"] == 0
        and e.json()["by_labor_type"] == []
    )
    assert float(e.json()["cash_cost_amount"]) == 0


# @trace FR-LABOR-02, FR-LABOR-03
@tc("TC-FR-LABOR-02-02-IT", "TC-FR-LABOR-03-02-IT")
def test_cost_summary_permissions_and_validation(tc, client, world, scene, mk_cycle):
    c = mk_cycle()
    p = {"crop_cycle_id": c["crop_cycle_id"]}
    for role in ("FIELD_WORKER", "SALES_MANAGER", "CONSULTANT", "SYS_ADMIN"):
        for extra in ({}, {"farm_business_id": str(world["fid"])}):
            r = client.get(SUMMARY, params={**p, **extra}, headers=world["h"][role])
            assert (
                r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
            ), (role, extra, r.text)
    for hdr in (world["h_b"], world["h_lonely"]):
        assert client.get(SUMMARY, params=p, headers=hdr).status_code == 403
    assert (
        client.get(
            SUMMARY,
            params={**p, "farm_business_id": str(world["fid_b"])},
            headers=world["h"]["FARM_OWNER"],
        ).status_code
        == 403
    )
    assert (
        client.get(
            SUMMARY,
            params={"crop_cycle_id": "2027-NOPE-NO-NO-NO-0001"},
            headers=world["h"]["FARM_OWNER"],
        ).status_code
        == 403
    )
    assert client.get(SUMMARY, params=p).status_code == 401
    r = client.get(SUMMARY, headers=world["h"]["FARM_OWNER"])  # the cycle is required
    assert r.status_code == 400 and "crop_cycle_id" in field_errors(r), r.text
    r = client.get(
        SUMMARY, params={"crop_cycle_id": ""}, headers=world["h"]["FARM_OWNER"]
    )
    assert r.status_code == 400, r.text
