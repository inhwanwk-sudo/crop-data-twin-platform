"""Fixtures of the cross-cutting authorization tests (WO-311; FR-AUTH-03, 04, 12, 19).

Real PostgreSQL in a throwaway schema ``test_<hex>``; farm_db ``public`` is never touched. The worlds of sales-confirm,
settlement, payment, profit and close-period are reused (one farm with a member per role, farm B, a prep account); this
directory only adds ``xcut_fixtures`` (resources of every route, FIELD_WORKER scene). Read-only use of ``tests/qa``.
"""
import sys
from pathlib import Path

_BASE = Path(__file__).resolve().parents[1]
_QA = Path(__file__).resolve().parents[3] / "qa"
for _p in [_BASE / s for s in ("close_period", "profit", "payment", "settlement", "sales_confirm", "authz_xcut")] + [_QA]:
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from close_fixtures import *
from confirm_fixtures import *
from pay_fixtures import *
from profit_fixtures import *
from settle_fixtures import *
from xcut_fixtures import *
