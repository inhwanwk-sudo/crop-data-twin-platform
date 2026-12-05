"""Fixtures of the close-period integration tests (WO-310): the worlds of sales-confirm, settlement and payment are
reused (one farm with a member per role, farm B, a membership-less user, a prep account)."""
import sys
from pathlib import Path

_BASE = Path(__file__).resolve().parents[1]
for _sub in ("payment", "settlement", "sales_confirm", "close_period"):
    _p = str(_BASE / _sub)
    if _p not in sys.path:
        sys.path.insert(0, _p)

from close_fixtures import *
from confirm_fixtures import *
from pay_fixtures import *
from settle_fixtures import *
