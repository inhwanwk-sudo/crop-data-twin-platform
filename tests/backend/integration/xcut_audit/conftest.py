"""Fixtures of the correction / cancellation sweep (WO-501; FR-AUTH-05, FR-AUTH-25; ADR-0019, 0054, 0057, 0178).

Real PostgreSQL in a throwaway schema ``test_<hex>``; farm_db ``public`` is never read or written. The world of the
sales-confirm tests (farm A with one member per role, farm B, a prep account) is reused; rows of every module are put
in place with the row factory so one fixture serves all 23 catalogued endpoints plus the routes outside the catalogue.
"""
import sys
from pathlib import Path

import pytest

_BASE = Path(__file__).resolve().parents[1]
_QA = Path(__file__).resolve().parents[3] / "qa"
for _p in [_BASE / s for s in ("close_period", "payment", "settlement", "sales_confirm", "authz_xcut", "xcut_audit")] + [_QA]:
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from close_fixtures import *
from confirm_fixtures import *
from harness import *
from pay_fixtures import *
from settle_fixtures import *


@pytest.fixture(scope="session", autouse=True)
def _upload_root(client, tmp_path_factory):
    """Uploads of this folder go to a pytest temp folder, never to the configured upload root."""
    from app.integrations.storage import LocalStorage

    client.app.state.file_storage = LocalStorage(tmp_path_factory.mktemp("uploads"))
