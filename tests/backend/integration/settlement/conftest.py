"""Fixtures of the settlement integration tests (WO-306): the world of the sales-confirm tests is reused."""
import sys
from pathlib import Path

_SHARED = str(Path(__file__).resolve().parents[1] / "sales_confirm")
if _SHARED not in sys.path:
    sys.path.insert(0, _SHARED)

from confirm_fixtures import *
from settle_fixtures import *
