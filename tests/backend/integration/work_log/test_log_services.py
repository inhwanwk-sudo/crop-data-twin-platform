"""Public service functions of the work-log module (PD-33; WO-203): later WOs (usage, photos, corrections) call these.

@trace FR-WORK-01, FR-WORK-05
"""
from __future__ import annotations

import uuid
from datetime import date

import pytest
from app.core.errors import NOT_FOUND, AppError
from app.modules import work_log as wl
from log_tcmark import NOBODY, tc


@pytest.fixture()
def conn(engine):
    with engine.connect() as c:
        yield c
        c.rollback()


# @trace FR-WORK-01
@tc("TC-FR-WORK-01-07-IT")
def test_public_names_are_declared(tc):
    assert {"get_work_log", "get_work_log_scope", "get_log_date", "ensure_log_access", "count_live_logs_of_plan"} <= set(
        wl.__all__)
    for name in wl.__all__:
        assert hasattr(wl, name), name


# @trace FR-WORK-01
@tc("TC-FR-WORK-01-07-IT")
def test_get_work_log_and_scope_resolve_cycle_and_account(tc, conn, world, mk_cycle, mk_plan, mk_log):
    c = mk_cycle()
    fo = world["users"]["FARM_OWNER"]
    p = mk_plan(c)
    lg = mk_log(c, fo, plan=p, log_date=date(2027, 6, 2))
    got = wl.get_work_log(conn, lg["work_log_id"])
    assert got["work_log_id"] == str(lg["work_log_id"]) and got["crop_cycle_id"] == c["crop_cycle_id"]
    scope = wl.get_work_log_scope(conn, str(lg["work_log_id"]))
    assert str(scope.work_log_id) == str(lg["work_log_id"]) and scope.crop_cycle_id == c["crop_cycle_id"]
    assert str(scope.farm_business_id) == str(world["fid"]) and str(scope.field_id) == str(c["field_id"])
    assert scope.log_date == date(2027, 6, 2) and str(scope.work_plan_id) == str(p["work_plan_id"])
    assert str(scope.user_id) == str(fo["app_user_id"]) and scope.is_cancelled is False
    assert wl.get_log_date(conn, lg["work_log_id"]) == date(2027, 6, 2)


# @trace FR-WORK-01
@tc("TC-FR-WORK-01-07-IT")
def test_cancelled_flag_and_unknown_ids(tc, conn, world, mk_cycle, mk_log):
    c = mk_cycle()
    gone = mk_log(c, world["users"]["FARM_OWNER"], cancelled=True)
    assert wl.get_work_log_scope(conn, gone["work_log_id"]).is_cancelled is True
    for bad in (NOBODY, str(uuid.uuid4()), "not-a-uuid"):
        with pytest.raises(AppError) as exc:
            wl.get_work_log(conn, bad)
        assert exc.value.error_code == NOT_FOUND
        with pytest.raises(AppError):
            wl.get_work_log_scope(conn, bad)
        with pytest.raises(AppError):
            wl.get_log_date(conn, bad)


# @trace FR-WORK-05
@tc("TC-FR-WORK-05-06-IT")
def test_count_live_logs_of_plan_leaves_out_cancelled_logs(tc, conn, world, mk_cycle, mk_plan, mk_log):
    c = mk_cycle()
    fo = world["users"]["FARM_OWNER"]
    p = mk_plan(c)
    assert wl.count_live_logs_of_plan(conn, p["work_plan_id"]) == 0
    mk_log(c, fo, plan=p)
    mk_log(c, fo, plan=p, cancelled=True)
    assert wl.count_live_logs_of_plan(conn, str(p["work_plan_id"])) == 1
    assert wl.count_live_logs_of_plan(conn, p["work_plan_id"], exclude_work_log_id=uuid.UUID(NOBODY)) == 1


# @trace FR-WORK-01
@tc("TC-FR-WORK-01-09-IT")
def test_ensure_log_access_follows_account_and_assignment(tc, conn, world, mk_cycle, assign, mk_log):
    from app.core.permissions import authorize

    c = mk_cycle()
    fw, fw2 = world["users"]["FIELD_WORKER"], world["fw2"]
    assign(c, fw)
    lg = mk_log(c, world["users"]["FARM_OWNER"])
    fid = uuid.UUID(str(world["fid"]))
    ctx = authorize(conn, uuid.UUID(str(fw["app_user_id"])), "WORK_LOG_VIEW", fid)
    assert str(wl.ensure_log_access(conn, ctx, lg["work_log_id"]).work_log_id) == str(lg["work_log_id"])
    ctx2 = authorize(conn, uuid.UUID(str(fw2["app_user_id"])), "WORK_LOG_VIEW", fid)
    with pytest.raises(AppError) as exc:
        wl.ensure_log_access(conn, ctx2, lg["work_log_id"])
    assert exc.value.error_code == "PERMISSION_DENIED"
    with pytest.raises(AppError) as exc:
        wl.ensure_log_access(conn, ctx, NOBODY)
    assert exc.value.error_code == "PERMISSION_DENIED"
    ctx_fo = authorize(conn, uuid.UUID(str(world["users"]["FARM_OWNER"]["app_user_id"])), "WORK_LOG_VIEW", fid)
    assert wl.ensure_log_access(conn, ctx_fo, lg["work_log_id"]).crop_cycle_id == c["crop_cycle_id"]
