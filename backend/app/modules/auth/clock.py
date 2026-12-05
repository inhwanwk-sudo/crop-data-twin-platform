"""Injectable clock. Production uses the system clock; tests set ``app.state.auth_clock`` to a controllable one."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Protocol


class Clock(Protocol):
    def now(self) -> datetime: ...


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)
