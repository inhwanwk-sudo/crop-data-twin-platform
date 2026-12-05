"""Public service functions of the labor module for the modules built after it (PD-33: WO-209 cancel cascade, WO-208 /
WO-216 reads) and the route/permission matrix of every labor route (FR-LABOR-01, -05, -06, -07).

@trace FR-LABOR-01, FR-LABOR-05, FR-LABOR-06, FR-LABOR-07
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from lab_tcmark import NOBODY, tc


def _chain(rows, uid):
    (u,) = rows("SELECT * FROM labor_usage WHERE labor_usage_id=%s", (uid,))
    costs = rows(
        "SELECT * FROM cost_log WHERE source_table='labor_usage' AND source_id=%s ORDER BY recognition_basis",
        (uid,),
    )
    return u, costs


# @trace FR-LABOR-05
@tc("TC-FR-LABOR-05-08-IT")
def test_cancel_labor_for_a_work_log_zeroes_every_live_row_and_cost_rows(
    tc, engine, world, post_lab, patch_lab, scene, good, rows
):
    from app.core.errors import AppError
    from app.modules import labor

    _c, log = scene()
    ids = [
        post_lab(log, good(work_days=i + 1)).json()["labor_usage_id"] for i in range(3)
    ]
    own = post_lab(
        log, {"labor_type": "SELF", "paid_yn": False, "work_days": 1}
    ).json()["labor_usage_id"]
    already = post_lab(log, good()).json()["labor_usage_id"]
    assert (
        patch_lab(already, {"work_days": 0, "reason": "미리 정정"}).status_code == 200
    )
    actor = world["users"]["FARM_OWNER"]["app_user_id"]
    with engine.begin() as conn:
        done = labor.cancel_labor_for_work_log(
            conn, log["work_log_id"], "작업일지 취소", actor, actor_role="FARM_OWNER"
        )
        assert len(done) == 4 and all(d["is_cancelled"] for d in done)
    for uid in ids + [own]:
        u, costs = _chain(rows, uid)
        assert (
            u["work_days"] == Decimal(0)
            and u["cash_cost_amount"] == Decimal(0)
            and u["management_cost_amount"] == Decimal(0)
        )
        assert costs and all(
            c["cancelled_at"] is not None
            and c["amount"] == Decimal(0)
            and c["cancel_reason"] == "작업일지 취소"
            for c in costs
        )
        (a,) = rows(
            "SELECT * FROM audit_log WHERE entity_type='labor_usage' AND entity_id=%s AND action_type='CANCEL'",
            (uid,),
        )
        assert (
            a["reason"] == "작업일지 취소"
            and a["before_value"]["work_days"] > 0
            and a["after_value"]["work_days"] == 0
        )
    assert (
        rows(
            "SELECT count(*) AS n FROM audit_log WHERE entity_type='labor_usage' AND entity_id=%s AND action_type='CANCEL'",
            (already,),
        )[0]["n"]
        == 1
    )  # the one cancelled by the earlier PATCH only, not again
    with engine.begin() as conn:  # nothing live left: no error, no new rows
        assert (
            labor.cancel_labor_for_work_log(
                conn, log["work_log_id"], "다시", actor, actor_role="FARM_OWNER"
            )
            == []
        )
    with engine.begin() as conn, pytest.raises(AppError) as exc:
        labor.cancel_labor_for_work_log(
            conn, log["work_log_id"], "  ", actor
        )  # reason is mandatory
    assert exc.value.error_code == "VALIDATION_FAILED"
    with engine.begin() as conn, pytest.raises(AppError) as exc2:
        labor.cancel_labor_for_work_log(conn, NOBODY, "x", actor)
    assert exc2.value.error_code == "NOT_FOUND"


# @trace FR-LABOR-01
@tc("TC-FR-LABOR-01-01-IT")
def test_read_functions_and_the_scope_of_a_usage(
    tc, engine, world, post_lab, scene, good
):
    from app.core.errors import AppError
    from app.modules import labor

    c, log = scene(log_date=date(2027, 5, 10))
    first = post_lab(log, good()).json()
    second = post_lab(
        log, {"labor_type": "SELF", "paid_yn": False, "work_days": 1}
    ).json()
    with engine.begin() as conn:
        listed = labor.list_labor_of_work_log(conn, log["work_log_id"])
        assert [i["labor_usage_id"] for i in listed] == [
            first["labor_usage_id"],
            second["labor_usage_id"],
        ]
        one = labor.get_labor_usage(conn, first["labor_usage_id"])
        assert (
            one["labor_type"] == "HIRED"
            and one["cash_cost_amount"] == 300000
            and len(one["cost_log_ids"]) == 1
        )
        scope = labor.get_labor_usage_scope(conn, second["labor_usage_id"])
        assert (
            str(scope.work_log_id) == str(log["work_log_id"])
            and scope.crop_cycle_id == c["crop_cycle_id"]
        )
        assert scope.log_date == date(2027, 5, 10)
        with pytest.raises(AppError) as exc:
            labor.get_labor_usage(conn, NOBODY)
        assert exc.value.error_code == "NOT_FOUND"
        with pytest.raises(AppError) as exc2:
            labor.get_labor_usage(conn, "nope")
        assert exc2.value.error_code == "NOT_FOUND"


# @trace FR-LABOR-06
@tc("TC-FR-LABOR-06-12-IT")
def test_effective_standard_rate_function(tc, engine, world, rf):
    from app.modules import labor

    rf.insert(
        "labor_rate_standard",
        farm_business_id=world["fid"],
        labor_type="FAMILY",
        standard_daily_rate=111,
        effective_start_date=date(2027, 1, 1),
        effective_end_date=date(2027, 6, 30),
    )
    rf.insert(
        "labor_rate_standard",
        farm_business_id=world["fid"],
        labor_type="FAMILY",
        standard_daily_rate=222,
        effective_start_date=date(2027, 7, 1),
    )
    with engine.begin() as conn:
        assert labor.effective_standard_rate(
            conn, world["fid"], "FAMILY", date(2027, 6, 30)
        ) == Decimal(111)
        assert labor.effective_standard_rate(
            conn, world["fid"], "FAMILY", date(2027, 7, 1)
        ) == Decimal(222)
        assert (
            labor.effective_standard_rate(
                conn, world["fid"], "FAMILY", date(2026, 1, 1)
            )
            is None
        )
        assert (
            labor.effective_standard_rate(conn, world["fid"], "SELF", date(2027, 7, 1))
            is None
        )
        assert (
            labor.effective_standard_rate(
                conn, world["fid_b"], "FAMILY", date(2027, 7, 1)
            )
            is None
        )  # per account
        assert (
            labor.effective_standard_rate(
                conn, world["fid"], "CONTRACTED", date(2027, 7, 1)
            )
            is None
        )  # no standard


# @trace FR-LABOR-01
@tc("TC-FR-LABOR-01-03-IT", "TC-FR-LABOR-04-04-IT", "TC-FR-LABOR-05-04-IT")
def test_permission_matrix_of_every_labor_route(
    tc, client, world, scene, post_lab, rate_rows
):
    """Each route x role (and another account, and no token) against the expected allow / deny; denied calls never
    answer 5xx, allowed ones never answer 401/403."""
    c, log = scene()
    usage = post_lab(
        log, {"labor_type": "SELF", "paid_yn": False, "work_days": 1}
    ).json()["labor_usage_id"]
    rate = client.post(
        "/api/v1/labor/standard-rates",
        json={
            "farm_business_id": str(world["fid"]),
            "labor_type": "SELF",
            "standard_daily_rate": 1,
            "effective_start_date": "2027-01-01",
        },
        headers=world["h"]["FARM_OWNER"],
    ).json()["labor_rate_id"]
    fid = str(world["fid"])
    wl = log["work_log_id"]
    routes = [
        (
            "POST",
            f"/api/v1/work-logs/{wl}/labor",
            {"labor_type": "SELF", "paid_yn": False, "work_days": 1},
            {"FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER"},
        ),
        (
            "GET",
            f"/api/v1/work-logs/{wl}/labor",
            None,
            {"FARM_OWNER", "FARM_MANAGER", "ACCOUNT_MANAGER"},
        ),
        (
            "PATCH",
            f"/api/v1/labor-usages/{usage}",
            {"work_days": 2, "reason": "r"},
            {"FARM_OWNER", "FARM_MANAGER"},
        ),
        (
            "GET",
            f"/api/v1/labor/cost-summary?crop_cycle_id={c['crop_cycle_id']}",
            None,
            {"FARM_OWNER", "FARM_MANAGER", "ACCOUNT_MANAGER"},
        ),
        (
            "GET",
            f"/api/v1/labor/standard-rates?farm_business_id={fid}",
            None,
            {"FARM_OWNER", "FARM_MANAGER"},
        ),
        (
            "POST",
            "/api/v1/labor/standard-rates",
            {
                "farm_business_id": fid,
                "labor_type": "FAMILY",
                "standard_daily_rate": 5,
                "effective_start_date": "2027-02-01",
            },
            {"FARM_OWNER", "FARM_MANAGER"},
        ),
        (
            "POST",
            f"/api/v1/labor/standard-rates/{rate}/end",
            {"reason": "r", "end_date": "2027-12-31"},
            {"FARM_OWNER", "FARM_MANAGER"},
        ),
    ]
    for method, url, body, allowed in routes:
        for role, hdr in world["h"].items():
            r = client.request(method, url, json=body, headers=hdr)
            if role in allowed:
                assert r.status_code not in (401, 403, 404, 500), (
                    method,
                    url,
                    role,
                    r.status_code,
                    r.text,
                )
            else:
                assert r.status_code == 403, (method, url, role, r.status_code, r.text)
        for hdr in (world["h_b"], world["h_lonely"]):
            r = client.request(method, url, json=body, headers=hdr)
            assert r.status_code in (403, 404) and r.status_code != 500, (
                method,
                url,
                r.status_code,
                r.text,
            )
        assert client.request(method, url, json=body).status_code == 401


# @trace FR-LABOR-03
@tc("TC-FR-LABOR-03-07-IT", "TC-FR-LABOR-02-07-IT")
def test_one_cost_row_per_usage_so_cost_sums_count_each_usage_once(
    tc, post_lab, patch_lab, world, scene, good, rows
):
    """ADR-0110 sec. 3 (WO-207b): paid, unpaid and contract usages each leave exactly one MANAGEMENT row; the live
    cost_log total of the cycle equals the management total of its usages (no double count), the cash basis comes from
    the stored cash figure."""
    rows(
        "INSERT INTO labor_rate_standard (farm_business_id, labor_type, standard_daily_rate, effective_start_date)"
        " VALUES (%s, 'SELF', 120000, '2027-01-01')",
        (world["fid"],),
    )
    c, log = scene()
    post_lab(log, good())  # hired paid 300,000
    post_lab(
        log, {"labor_type": "SELF", "paid_yn": False, "work_days": 2}
    )  # own labor 240,000
    post_lab(
        log, good(labor_type="CONTRACTED", work_days=1, unit_rate_amount=500000)
    )  # contract 500,000
    ids = [
        r["labor_usage_id"]
        for r in rows(
            "SELECT labor_usage_id FROM labor_usage WHERE work_log_id=%s",
            (log["work_log_id"],),
        )
    ]
    for uid in ids:
        costs = rows(
            "SELECT recognition_basis FROM cost_log WHERE source_table='labor_usage' AND source_id=%s",
            (uid,),
        )
        assert [x["recognition_basis"] for x in costs] == ["MANAGEMENT"]
    total = rows(
        "SELECT sum(amount) AS s FROM cost_log WHERE crop_cycle_id=%s AND cost_category='LABOR' AND cancelled_at IS NULL",
        (c["crop_cycle_id"],),
    )[0]["s"]
    usage = rows(
        "SELECT sum(management_cost_amount) AS m, sum(cash_cost_amount) AS c FROM labor_usage WHERE work_log_id=%s",
        (log["work_log_id"],),
    )[0]
    assert total == usage["m"] == Decimal(1040000) and usage["c"] == Decimal(800000)
    # a correction keeps one row and the sums stay single
    hired = rows(
        "SELECT labor_usage_id FROM labor_usage WHERE work_log_id=%s AND labor_type='HIRED'",
        (log["work_log_id"],),
    )[0]
    assert (
        patch_lab(
            hired["labor_usage_id"], {"work_days": 3, "reason": "정정"}
        ).status_code
        == 200
    )
    total = rows(
        "SELECT sum(amount) AS s, count(*) AS n FROM cost_log WHERE crop_cycle_id=%s AND cost_category='LABOR' "
        "AND cancelled_at IS NULL",
        (c["crop_cycle_id"],),
    )[0]
    assert total["s"] == Decimal(1190000) and total["n"] == 3
