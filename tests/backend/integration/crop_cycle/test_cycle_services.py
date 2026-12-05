"""Public service functions of the crop-cycle module (``__all__``, PD-33) and the widened ``core.cancel`` keys.

Later WOs (work plans, work logs, inputs ...) import only these names. The cancel tests run against the real database:
the audit row of a string key must land in ``audit_log.entity_ref`` (DDL 21, ADR-0164).

@trace FR-CYCLE-03, FR-CYCLE-06, FR-CYCLE-08
"""
from __future__ import annotations

import uuid

import pytest
from cycle_tcmark import tc


@pytest.fixture()
def conn(engine):
    with engine.connect() as c:
        yield c
        c.rollback()


def _ctx(conn, world, role, farm_key="fid"):
    from app.core.permissions import authorize

    return authorize(conn, uuid.UUID(str(world["users"][role]["app_user_id"])), "CROP_CYCLE_VIEW",
                     uuid.UUID(str(world[farm_key])))


def test_public_surface_is_declared():
    import app.modules.crop_cycle as m

    assert set(m.__all__) >= {"get_crop_cycle", "get_cycle_scope", "assert_cycle_status", "transition_status",
                              "ensure_cycle_access", "visible_cycle_ids", "CycleScope", "STATUSES"}
    for name in m.__all__:
        assert hasattr(m, name), name
    assert not any("router" in n for n in m.__all__)


# @trace FR-CYCLE-08
@tc("TC-FR-CYCLE-08-07-IT")
def test_scope_and_lookup(tc, conn, world, mk_cycle):
    from app.core.errors import AppError
    from app.modules.crop_cycle import get_crop_cycle, get_cycle_scope

    c = mk_cycle()
    s = get_cycle_scope(conn, c["crop_cycle_id"])
    assert s.crop_cycle_id == c["crop_cycle_id"] and str(s.farm_business_id) == str(world["fid"])
    assert str(s.field_id) == c["field_id"] and s.field_plot_id is None and s.status == "PLANNED"
    assert get_crop_cycle(conn, c["crop_cycle_id"])["crop_cycle_id"] == c["crop_cycle_id"]
    with pytest.raises(AppError) as e:
        get_cycle_scope(conn, "2027-NOPE-RICE-X-TRANSPLANT_GENERAL-0001")
    assert e.value.status_code == 404


# @trace FR-CYCLE-03
@tc("TC-FR-CYCLE-03-09-IT")
def test_assert_status(tc, conn, mk_cycle):
    from app.core.errors import AppError
    from app.modules.crop_cycle import assert_cycle_status

    c = mk_cycle()
    assert assert_cycle_status(conn, c["crop_cycle_id"], ("PLANNED", "IN_PROGRESS")) == "PLANNED"
    with pytest.raises(AppError) as e:
        assert_cycle_status(conn, c["crop_cycle_id"], ("HARVESTED",))
    assert e.value.status_code == 409 and e.value.error_code == "INVALID_STATE_TRANSITION"


# @trace FR-CYCLE-03
@tc("TC-FR-CYCLE-03-02-IT")
def test_transition_status_writes_history_and_audit_without_committing(tc, engine, world, mk_cycle, rows):
    from app.core.errors import AppError
    from app.modules.crop_cycle import transition_status

    c = mk_cycle()
    uid = world["users"]["FARM_OWNER"]["app_user_id"]
    with engine.connect() as conn:
        out = transition_status(conn, crop_cycle_id=c["crop_cycle_id"], new_status="IN_PROGRESS",
                                reason="첫 작업일지 등록", actor_user=uid, actor_role="FARM_OWNER")
        assert out["status"] == "IN_PROGRESS"
        with pytest.raises(AppError):
            transition_status(conn, crop_cycle_id=c["crop_cycle_id"], new_status="SETTLED", reason="x", actor_user=uid)
        conn.rollback()  # the service never commits: nothing was persisted
    assert rows("SELECT status FROM crop_cycle WHERE crop_cycle_id=%s", (c["crop_cycle_id"],))[0]["status"] == "PLANNED"
    with engine.connect() as conn:
        transition_status(conn, crop_cycle_id=c["crop_cycle_id"], new_status="IN_PROGRESS", reason="첫 작업일지 등록",
                          actor_user=uid, actor_role="FARM_OWNER")
        conn.commit()
    assert rows("SELECT status FROM crop_cycle WHERE crop_cycle_id=%s", (c["crop_cycle_id"],))[0]["status"] == "IN_PROGRESS"
    assert rows("SELECT count(*) AS n FROM crop_cycle_history WHERE crop_cycle_id=%s", (c["crop_cycle_id"],))[0]["n"] == 1


# @trace FR-CYCLE-06
@tc("TC-FR-CYCLE-06-01-IT")
def test_visible_cycle_ids_and_access_follow_the_assignment(tc, conn, world, mk_cycle, assign_fw, new_field,
                                                            new_variety, body, post_cycle):
    from app.core.errors import AppError
    from app.modules.crop_cycle import ensure_cycle_access, visible_cycle_ids

    f = new_field()
    mine, other = mk_cycle(field=f), mk_cycle(field=f)
    assign_fw(mine)
    fw = _ctx(conn, world, "FIELD_WORKER")
    ids = visible_cycle_ids(conn, fw)
    assert ids is not None and mine["crop_cycle_id"] in ids and other["crop_cycle_id"] not in ids
    ensure_cycle_access(conn, fw, mine["crop_cycle_id"])
    with pytest.raises(AppError) as e:
        ensure_cycle_access(conn, fw, other["crop_cycle_id"])
    assert e.value.status_code == 403
    fo = _ctx(conn, world, "FARM_OWNER")
    assert visible_cycle_ids(conn, fo) is None  # ALL_FARM: no row restriction
    ensure_cycle_access(conn, fo, other["crop_cycle_id"])
    foreign = post_cycle(body(new_field(farm="B"), new_variety()), farm="B").json()["crop_cycle_id"]
    with pytest.raises(AppError) as e2:  # a cycle of another account
        ensure_cycle_access(conn, fo, foreign)
    assert e2.value.status_code == 403


# ---- core.cancel with a string key against the real database (WO-201 shared-file exception) --------------------------

# @trace FR-CYCLE-03
@tc("TC-FR-CYCLE-03-04-IT")
def test_core_cancel_with_status_audits_a_string_key_into_entity_ref(tc, engine, world, mk_cycle, rows):
    from app.core import cancel

    c = mk_cycle()
    cid = c["crop_cycle_id"]
    uid = world["users"]["FARM_OWNER"]["app_user_id"]
    with engine.connect() as conn:
        out = cancel.cancel_with_status(conn, "crop_cycle", "crop_cycle_id", cid, status_column="status",
                                        to_status="CANCELLED", allowed_from=("PLANNED",), reason="계획 취소",
                                        actor_user=uid, actor_role="FARM_OWNER")
        conn.commit()
    assert out["status"] == "CANCELLED" and out["crop_cycle_id"] == cid
    (a,) = rows("SELECT * FROM audit_log WHERE entity_type='crop_cycle' AND action_type='CANCEL' AND entity_ref=%s", (cid,))
    assert a["entity_id"] is None and a["reason"] == "계획 취소"
    assert a["before_value"]["status"] == "PLANNED" and a["after_value"]["status"] == "CANCELLED"
    with engine.connect() as conn, pytest.raises(Exception) as e:
        cancel.cancel_with_status(conn, "crop_cycle", "crop_cycle_id", cid, status_column="status",
                                  to_status="CANCELLED", allowed_from=("PLANNED",), reason="again", actor_user=uid)
    assert getattr(e.value, "status_code", None) == 409  # second cancel is a state error, as for UUID tables
    with engine.connect() as conn, pytest.raises(Exception) as e2:
        cancel.cancel_with_status(conn, "crop_cycle", "crop_cycle_id", "2027-NONE-RICE-X-TRANSPLANT_GENERAL-0001",
                                  status_column="status", to_status="CANCELLED", allowed_from=("PLANNED",),
                                  reason="x", actor_user=uid)
    assert getattr(e2.value, "status_code", None) == 404


# @trace FR-CYCLE-03
@tc("TC-FR-CYCLE-03-04-IT")
def test_core_cancel_with_a_uuid_key_is_unchanged(tc, engine, world, rf, rows):
    from app.core import cancel

    uid = world["users"]["FARM_OWNER"]["app_user_id"]
    f = rf.insert("field", farm_business_id=world["fid"], field_code="QX2")
    with engine.connect() as conn:
        cancel.cancel_with_columns(conn, "field", "field_id", f["field_id"], reason="중복", actor_user=uid)
        conn.commit()
    (a,) = rows("SELECT * FROM audit_log WHERE entity_type='field' AND entity_id=%s", (f["field_id"],))
    assert a["entity_ref"] is None and a["action_type"] == "CANCEL"
    assert isinstance(uuid.UUID(str(a["entity_id"])), uuid.UUID)
