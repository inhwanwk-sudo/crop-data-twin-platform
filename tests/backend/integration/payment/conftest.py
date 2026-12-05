"""Fixtures of the payment integration tests (WO-307): the worlds of sales-confirm and settlement are reused."""
import sys
from pathlib import Path

_BASE = Path(__file__).resolve().parents[1]
for _sub in ("settlement", "sales_confirm"):
    _p = str(_BASE / _sub)
    if _p not in sys.path:
        sys.path.insert(0, _p)

from confirm_fixtures import *
from pay_fixtures import *
from settle_fixtures import *
