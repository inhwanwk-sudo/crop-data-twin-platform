"""Pure unit tests of the permission intersection (WO-004; FR-AUTH-16, FR-AUTH-18, ADR-0031/0041, BMD-0017).

No database. The decision function receives the facts loaded for one request and must apply
account scope -> role permission -> data scope -> business state as an INTERSECTION (never a union).
"""
from __future__ import annotations

import uuid

import pytest
from app.core.errors import INVALID_STATE_TRANSITION, PERMISSION_DENIED, AppError
from app.core.permissions import (
    RoleGrant,
    evaluate,
    is_valid_permission_code,
    require_distinct_actors,
)

FARM = uuid.uuid4()
USER = uuid.uuid4()


def grant(role, perm=True, scopes=("ALL_FARM",), farm=FARM):
    return RoleGrant(role_code=role, farm_business_id=farm, grants_permission=perm, data_scopes=frozenset(scopes))


def run(grants, action="VIEW", state_check=None, farm=FARM):
    return evaluate(
        grants, user_id=USER, permission_code="X_" + action, action_code=action, farm_business_id=farm,
        state_check=state_check,
    )


# @trace FR-AUTH-16
@pytest.mark.parametrize(
    "code,ok",
    [
        ("WORK_LOG_VIEW", True), ("AUTH_ROLE_GRANT", True), ("A1_B2", True),
        ("VIEW", False), ("work_log_view", False), ("WORK__LOG", False), ("_WORK_VIEW", False),
        ("WORK_VIEW_", False), ("WORK-LOG_VIEW", False), ("", False), ("WORK_LOG_VIEW\n", False),
    ],
)
def test_permission_code_naming_rule(code, ok):
    assert is_valid_permission_code(code) is ok


# @trace FR-AUTH-18
def test_no_membership_is_denied_before_anything_else():
    called = []
    with pytest.raises(AppError) as e:
        run([], state_check=lambda: called.append(1))
    assert e.value.error_code == PERMISSION_DENIED and e.value.status_code == 403
    assert called == []


# @trace FR-AUTH-18
def test_role_without_permission_is_denied():
    with pytest.raises(AppError) as e:
        run([grant("FIELD_WORKER", perm=False, scopes=("ASSIGNED_FIELDS",))])
    assert e.value.status_code == 403


# @trace FR-AUTH-18
def test_role_matches_but_read_only_scope_blocks_write_403():
    with pytest.raises(AppError) as e:
        run([grant("CONSULTANT", scopes=("READ_ONLY",))], action="UPDATE")
    assert e.value.error_code == PERMISSION_DENIED
    ctx = run([grant("CONSULTANT", scopes=("READ_ONLY",))], action="VIEW")
    assert ctx.roles == frozenset({"CONSULTANT"})


# @trace FR-AUTH-18
def test_role_matches_but_state_blocks_409_and_state_runs_last():
    def closed():
        raise AppError(INVALID_STATE_TRANSITION, "state does not allow this")

    with pytest.raises(AppError) as e:
        run([grant("FARM_OWNER")], action="UPDATE", state_check=closed)
    assert e.value.status_code == 409
    # state is not evaluated (and cannot leak a 409) when an earlier step already denied
    seen = []
    with pytest.raises(AppError) as e2:
        run([grant("FIELD_WORKER", perm=False)], state_check=lambda: seen.append(1))
    assert e2.value.status_code == 403 and seen == []


# @trace FR-AUTH-18
def test_not_a_union_permission_of_one_role_and_scope_of_another_do_not_combine():
    # CONSULTANT has the permission but only READ_ONLY scope; FARM_MANAGER (ALL_FARM) lacks the permission.
    # A union would let the write through; the intersection must deny.
    with pytest.raises(AppError) as e:
        run([grant("CONSULTANT", perm=True, scopes=("READ_ONLY",)), grant("FARM_MANAGER", perm=False)],
            action="CREATE")
    assert e.value.status_code == 403


# @trace FR-AUTH-18
def test_effective_scopes_come_only_from_roles_that_grant_the_permission():
    ctx = run([grant("FARM_OWNER"), grant("FIELD_WORKER", perm=False, scopes=("ASSIGNED_FIELDS",))])
    assert ctx.roles == frozenset({"FARM_OWNER"})
    assert ctx.data_scopes == frozenset({"ALL_FARM"})
    assert ctx.assigned_fields_only is False
    only_fw = run([grant("FIELD_WORKER", scopes=("ASSIGNED_FIELDS",))])
    assert only_fw.assigned_fields_only is True


# @trace FR-AUTH-18
def test_farm_scope_filters_out_other_farm_grants():
    other = uuid.uuid4()
    with pytest.raises(AppError):
        run([grant("FARM_OWNER", farm=other)])  # holds the role, but in a farm that is not the requested one


# @trace FR-AUTH-18
def test_separated_approval_requires_two_different_identities():
    a, b = uuid.uuid4(), uuid.uuid4()
    require_distinct_actors(a, b)
    with pytest.raises(AppError) as e:
        require_distinct_actors(a, a)  # one person holding both roles cannot clear both sides (BMD-0017)
    assert e.value.error_code == PERMISSION_DENIED
