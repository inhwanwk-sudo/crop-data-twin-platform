"""WO-004b unit tests: QA-D-005 (farm-agnostic calls never merge farms) and QA-D-006 (enforced response filter)."""
from __future__ import annotations

import asyncio
import uuid

import pytest
from app.core.permissions import AuthzContext, RoleGrant, evaluate
from app.core.sensitive import sensitive_response

FARM_A, FARM_B, USER = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()


def grant(role, farm, scopes):
    return RoleGrant(role, farm, True, frozenset(scopes))


def agnostic(grants):
    return evaluate(grants, user_id=USER, permission_code="FIELD_VIEW", action_code="VIEW", farm_business_id=None)


# @trace FR-AUTH-18
def test_farm_agnostic_with_fw_in_a_and_fo_in_b_keeps_the_restrictive_side():
    ctx = agnostic([grant("FIELD_WORKER", FARM_A, ("ASSIGNED_FIELDS",)), grant("FARM_OWNER", FARM_B, ("ALL_FARM",))])
    assert ctx.assigned_fields_only is True  # restriction of farm A is not lifted by the owner role of farm B
    assert ctx.restricted_farm_ids == frozenset({FARM_A})
    assert "FIELD_WORKER" in ctx.sensitive_roles and ctx.sensitive_roles <= {"FIELD_WORKER"}


# @trace FR-AUTH-18
def test_farm_specific_call_still_uses_only_that_farm():
    g = [grant("FIELD_WORKER", FARM_A, ("ASSIGNED_FIELDS",)), grant("FARM_OWNER", FARM_B, ("ALL_FARM",))]
    a = evaluate(g, user_id=USER, permission_code="FIELD_VIEW", action_code="VIEW", farm_business_id=FARM_A)
    b = evaluate(g, user_id=USER, permission_code="FIELD_VIEW", action_code="VIEW", farm_business_id=FARM_B)
    assert a.assigned_fields_only and a.sensitive_roles == {"FIELD_WORKER"}
    assert not b.assigned_fields_only and b.sensitive_roles == {"FARM_OWNER"}


# @trace FR-AUTH-18
def test_farm_agnostic_for_unrestricted_roles_stays_unrestricted():
    ctx = agnostic([grant("FARM_OWNER", FARM_A, ("ALL_FARM",)), grant("FARM_MANAGER", FARM_B, ("ALL_FARM",))])
    assert ctx.assigned_fields_only is False and ctx.restricted_farm_ids == frozenset()
    assert "FIELD_WORKER" not in ctx.sensitive_roles


def _ctx(roles):
    g = [grant(r, FARM_A, ("ASSIGNED_FIELDS",) if r == "FIELD_WORKER" else ("ALL_FARM",)) for r in roles]
    return evaluate(g, user_id=USER, permission_code="FIELD_VIEW", action_code="VIEW", farm_business_id=FARM_A)


BODY = {"id": 1, "unit_price_amount": 5, "rows": [{"paid_amount": 2, "qty": 3}]}


# @trace FR-AUTH-04
def test_sensitive_response_strips_for_field_worker_dict_list_and_model():
    from pydantic import BaseModel

    class M(BaseModel):
        id: int
        net_profit_amount: int | None = 4

    @sensitive_response()
    def dict_ep(ctx: AuthzContext):
        return BODY

    @sensitive_response()
    def list_ep(ctx: AuthzContext):
        return [BODY]

    @sensitive_response()
    def model_ep(ctx: AuthzContext):
        return M(id=1)

    fw = _ctx(["FIELD_WORKER"])
    assert dict_ep(ctx=fw) == {"id": 1, "rows": [{"qty": 3}]}
    assert list_ep(ctx=fw) == [{"id": 1, "rows": [{"qty": 3}]}]
    assert model_ep(ctx=fw) == {"id": 1}
    fo = _ctx(["FARM_OWNER"])
    assert dict_ep(ctx=fo) == BODY and model_ep(ctx=fo) == {"id": 1, "net_profit_amount": 4}


# @trace FR-AUTH-04
def test_sensitive_response_custom_fields_and_async_endpoints():
    @sensitive_response(fields=["secret"])
    async def ep(ctx: AuthzContext):
        return {"secret": 1, "ok": 2, "paid_amount": 9}

    assert asyncio.run(ep(ctx=_ctx(["FIELD_WORKER"]))) == {"ok": 2, "paid_amount": 9}


# @trace FR-AUTH-04
def test_sensitive_response_fails_closed_without_context_or_with_unfilterable_result():
    @sensitive_response()
    def no_ctx():
        return BODY

    with pytest.raises(RuntimeError):
        no_ctx()

    @sensitive_response()
    def raw(ctx: AuthzContext):
        return object()

    with pytest.raises(RuntimeError):
        raw(ctx=_ctx(["FIELD_WORKER"]))
