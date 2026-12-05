"""WO-101: SYS_ADMIN global codes for the platform-wide master data (PD-27, ADR-0163 section 1).

CODE_MASTER_* and DATA_SOURCE_* are farm-independent resources (standard codes, data-source registry). The seed
(DDL 18) gives SYS_ADMIN exactly these four; the set must contain them and nothing the seed does not grant.
"""
from __future__ import annotations

from app.core.permissions import SYS_ADMIN_GLOBAL_PERMISSIONS, is_valid_permission_code

MASTER_CODES = {"CODE_MASTER_MANAGE", "CODE_MASTER_VIEW", "DATA_SOURCE_MANAGE", "DATA_SOURCE_VIEW"}
EARLIER = {"NAV_MENU_MANAGE", "OTP_PROVIDER_MANAGE", "AUTH_ROLE_GRANT", "ACCOUNT_UNLOCK"}
STILL_FARM_BOUND = {"CLOSE_PERIOD_REOPEN", "ACCOUNT_PASSWORD_RESET", "ACCOUNT_CREATE"}


# @trace FR-MASTER-01, FR-MASTER-07
def test_master_and_data_source_codes_are_global_for_sys_admin():
    assert MASTER_CODES <= SYS_ADMIN_GLOBAL_PERMISSIONS
    assert all(is_valid_permission_code(c) for c in SYS_ADMIN_GLOBAL_PERMISSIONS)


# @trace FR-MASTER-01
def test_earlier_global_codes_kept_and_farm_bound_codes_not_added():
    assert EARLIER <= SYS_ADMIN_GLOBAL_PERMISSIONS
    assert not (STILL_FARM_BOUND & SYS_ADMIN_GLOBAL_PERMISSIONS)
    assert SYS_ADMIN_GLOBAL_PERMISSIONS == EARLIER | MASTER_CODES
