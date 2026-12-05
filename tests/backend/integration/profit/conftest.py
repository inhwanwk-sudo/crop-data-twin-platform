"""Fixtures of the profit integration tests (WO-308): the worlds of sales-confirm, settlement and payment are reused."""
import sys
from pathlib import Path

_BASE = Path(__file__).resolve().parents[1]
for _sub in ("payment", "settlement", "sales_confirm"):
    _p = str(_BASE / _sub)
    if _p not in sys.path:
        sys.path.insert(0, _p)

from confirm_fixtures import *
from pay_fixtures import *
from profit_fixtures import *
from settle_fixtures import *
