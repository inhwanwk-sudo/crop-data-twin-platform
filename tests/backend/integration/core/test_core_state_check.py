"""WO-104b: ``state_check.require_operational_account`` (FR-AUTH-06, ADR-0032) as a core mechanism."""
from __future__ import annotations

import uuid

import pytest
from sqlalchemy import text


def _ctx(farm_id, farms=()):
    from app.core.permissions import AuthzContext

    return AuthzContext(user_id=uuid.uuid4(), permission_code="SALES_CREATE", farm_business_id=farm_id,
                        roles=frozenset({"SALES_MANAGER"}), data_scopes=frozenset(), farm_business_ids=frozenset(farms))


def _farm(sconn, btype):
    return sconn.execute(
        text("""INSERT INTO farm_business (business_name, business_type, representative_user_id)
                VALUES ('s', :t, (SELECT user_id FROM app_user LIMIT 1)) RETURNING farm_business_id"""), {"t": btype}
    ).scalar_one()


def test_prep_account_is_blocked_formal_and_empty_are_not(sconn, actor):
    from app.core.errors import AppError
    from app.core.state_check import require_operational_account

    prep, formal = _farm(sconn, "FARM_STARTUP_PREP"), _farm(sconn, "CORPORATE_FARM")
    with pytest.raises(AppError) as e:
        require_operational_account(sconn, _ctx(prep))
    assert e.value.error_code == "PERMISSION_DENIED" and e.value.status_code == 403
    require_operational_account(sconn, _ctx(formal))
    require_operational_account(sconn, _ctx(None))  # nothing to judge
    with pytest.raises(AppError):  # farm-agnostic call: any prep farm among the granting farms blocks
        require_operational_account(sconn, _ctx(None, farms=[formal, prep]))
    require_operational_account(sconn, _ctx(None, farms=[formal]))
