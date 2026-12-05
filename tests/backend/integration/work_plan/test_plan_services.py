"""Public service functions of the work-plan module (``__all__``, PD-33): read, complete / revert transitions, per-cycle
list, candidate check. WO-203 (work logs) calls these; they never commit (ADR-0004, ADR-0064).

@trace FR-PLAN-02, FR-PLAN-05
"""
from __future__ import annotations

import uuid

import pytest
from plan_tcmark import NOBODY, tc


@pytest.fixture()
def conn(engine):
    with engine.connect() as c:
        yield c
        c.rollback()


def _u(user: dict) -> uuid.UUID:
    return uuid.UUID(str(user["app_user_id"]))


def test_public_surface_is_declared():
    import app.modules.work_plan as m

    assert set(m.__all__) >= {"get_work_plan", "complete_plan", "revert_plan_completion", "list_cycle_plans",
                              "is_assignee_candidate", "STATUSES"}
    for name in m.__all__:
        assert hasattr(m, name), name
    assert not any("router" in n for n in m.__all__)


# @trace FR-PLAN-02
@tc("TC-FR-PLAN-02-11-IT")
def test_get_work_plan(tc, conn, mk_plan):
    from app.core.errors import AppError
    from app.modules.work_plan import get_work_plan

    p = mk_plan()
    got = get_work_plan(conn, p["work_plan_id"])
    assert got["work_plan_id"] == str(p["work_plan_id"]) and got["crop_cycle_id"] == p["crop_cycle_id"]
    assert got["status"] == "PLANNED"
    with pytest.raises(AppError) as e:
        get_work_plan(conn, uuid.UUID(NOBODY))
    assert e.value.status_code == 404


# @trace FR-PLAN-02
@tc("TC-FR-PLAN-02-11-IT")
@pytest.mark.parametrize("start", ["PLANNED", "DELAYED"])
def test_complete_and_revert(tc, start, conn, world, mk_plan):
    from app.modules.work_plan import complete_plan, revert_plan_completion

    fw = world["users"]["FIELD_WORKER"]
    p = mk_plan(status=start)
    log_id = uuid.uuid4()
    after = complete_plan(conn, work_plan_id=p["work_plan_id"], work_log_id=log_id, actor_user=_u(fw),
                          actor_role="FIELD_WORKER")
    assert after["status"] == "COMPLETED"
    hist = conn.exec_driver_sql("SELECT changed_field, before_value, after_value, reason, changed_by FROM "
                                "work_plan_history WHERE work_plan_id = %s", (str(p["work_plan_id"]),)).all()
    assert [(h[0], h[1], h[2]) for h in hist] == [("status", start, "COMPLETED")]
    assert str(log_id) in hist[0][3] and str(hist[0][4]) == str(fw["app_user_id"])
    audit = conn.exec_driver_sql("SELECT action_type, actor_role, reason, before_value, after_value FROM audit_log "
                                 "WHERE entity_type='work_plan' AND entity_id = %s", (str(p["work_plan_id"]),)).all()
    assert len(audit) == 1 and audit[0][0] == "UPDATE" and audit[0][1] == "FIELD_WORKER"
    assert audit[0][3]["status"] == start and audit[0][4]["status"] == "COMPLETED"
    back = revert_plan_completion(conn, work_plan_id=p["work_plan_id"], work_log_id=log_id, actor_user=_u(fw),
                                  actor_role="FIELD_WORKER")
    assert back["status"] == "PLANNED"
    n = conn.exec_driver_sql("SELECT count(*) FROM work_plan_history WHERE work_plan_id = %s",
                             (str(p["work_plan_id"]),)).scalar()
    assert n == 2


# @trace FR-PLAN-02
@tc("TC-FR-PLAN-02-11-IT")
@pytest.mark.parametrize("status", ["COMPLETED", "CANCELLED"])
def test_complete_from_other_states_is_409(tc, status, conn, world, mk_plan):
    from app.core.errors import AppError
    from app.modules.work_plan import complete_plan

    p = mk_plan(status=status)
    with pytest.raises(AppError) as e:
        complete_plan(conn, work_plan_id=p["work_plan_id"], work_log_id=uuid.uuid4(),
                      actor_user=_u(world["users"]["FIELD_WORKER"]))
    assert e.value.status_code == 409 and e.value.error_code == "INVALID_STATE_TRANSITION"


# @trace FR-PLAN-02
@tc("TC-FR-PLAN-02-11-IT")
@pytest.mark.parametrize("status", ["PLANNED", "CANCELLED", "DELAYED"])
def test_revert_only_from_completed(tc, status, conn, world, mk_plan):
    from app.core.errors import AppError
    from app.modules.work_plan import revert_plan_completion

    p = mk_plan(status=status)
    with pytest.raises(AppError) as e:
        revert_plan_completion(conn, work_plan_id=p["work_plan_id"], work_log_id=uuid.uuid4(),
                               actor_user=_u(world["users"]["FIELD_WORKER"]))
    assert e.value.status_code == 409 and e.value.error_code == "INVALID_STATE_TRANSITION"


# @trace FR-PLAN-02
@tc("TC-FR-PLAN-02-11-IT")
def test_unknown_plan_is_404(tc, conn, world):
    from app.core.errors import AppError
    from app.modules.work_plan import complete_plan

    with pytest.raises(AppError) as e:
        complete_plan(conn, work_plan_id=uuid.UUID(NOBODY), work_log_id=uuid.uuid4(),
                      actor_user=_u(world["users"]["FIELD_WORKER"]))
    assert e.value.status_code == 404


# @trace FR-PLAN-02
@tc("TC-FR-PLAN-02-11-IT")
def test_completion_in_a_season_closed_cycle_is_closed_period(tc, conn, world, mk_cycle, mk_plan, rf):
    from app.core.errors import AppError
    from app.modules.work_plan import complete_plan

    c = mk_cycle()
    p = mk_plan(c)
    rf.insert("close_period", farm_business_id=world["fid"], crop_cycle_id=c["crop_cycle_id"], close_type="SEASON_CLOSE")
    with pytest.raises(AppError) as e:
        complete_plan(conn, work_plan_id=p["work_plan_id"], work_log_id=uuid.uuid4(),
                      actor_user=_u(world["users"]["FIELD_WORKER"]))
    assert e.value.error_code == "CLOSED_PERIOD"


# @trace FR-PLAN-02
@tc("TC-FR-PLAN-02-11-IT")
def test_list_cycle_plans(tc, conn, mk_cycle, mk_plan):
    from app.modules.work_plan import list_cycle_plans

    c = mk_cycle()
    a = mk_plan(c)
    b = mk_plan(c, status="CANCELLED")
    other = mk_plan()
    ids = [x["work_plan_id"] for x in list_cycle_plans(conn, c["crop_cycle_id"])]
    assert ids == [str(a["work_plan_id"])] and str(other["work_plan_id"]) not in ids
    ids = {x["work_plan_id"] for x in list_cycle_plans(conn, c["crop_cycle_id"], include_cancelled=True)}
    assert ids == {str(a["work_plan_id"]), str(b["work_plan_id"])}


# @trace FR-PLAN-02
@tc("TC-FR-PLAN-02-12-IT")
def test_is_assignee_candidate(tc, conn, world, mk_cycle, assign):
    from app.modules.work_plan import is_assignee_candidate

    c = mk_cycle()
    fw, fm, am = world["users"]["FIELD_WORKER"], world["users"]["FARM_MANAGER"], world["users"]["ACCOUNT_MANAGER"]
    assign(c, fw)
    assign(c, fm)
    assign(c, am)
    fid = world["fid"]
    cid = c["crop_cycle_id"]
    assert is_assignee_candidate(conn, cid, fid, _u(fw)) and is_assignee_candidate(conn, cid, fid, _u(fm))
    assert not is_assignee_candidate(conn, cid, fid, _u(am))
    assert not is_assignee_candidate(conn, cid, fid, _u(world["fw2"]))
    assert not is_assignee_candidate(conn, cid, world["fid_b"], _u(fw))
