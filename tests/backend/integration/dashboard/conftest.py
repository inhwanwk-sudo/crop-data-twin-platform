"""Fixtures of the dashboard integration tests (WO-309): the worlds of sales-confirm, settlement, payment and profit are
reused (real PostgreSQL in a throwaway schema ``test_<hex>``)."""
import sys
from pathlib import Path

_BASE = Path(__file__).resolve().parents[1]
for _sub in ("profit", "payment", "settlement", "sales_confirm"):
    _p = str(_BASE / _sub)
    if _p not in sys.path:
        sys.path.insert(0, _p)

from confirm_fixtures import *
from dashboard_fixtures import *
from pay_fixtures import *
from profit_fixtures import *
from settle_fixtures import *
