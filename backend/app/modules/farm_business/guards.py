"""Kept for compatibility: the prep-account state check moved to ``app.core.state_check`` (WO-104b)."""
from __future__ import annotations

from app.core.state_check import PREP_BLOCKED_MESSAGE, require_operational_account

__all__ = ["PREP_BLOCKED_MESSAGE", "require_operational_account"]
