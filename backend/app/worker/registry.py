"""Job registry. Later WOs register their jobs here (``jobs.build_registry`` is the one place that lists them)."""
from __future__ import annotations

import re
from dataclasses import dataclass

from app.worker.locking import JobFunc

_NAME_RE = re.compile(r"^[a-z][a-z0-9_]{2,63}$")


@dataclass(frozen=True)
class Job:
    name: str
    func: JobFunc
    hour: int | None  # daily jobs: Asia/Seoul clock time; None for an interval job
    minute: int | None
    interval_seconds: int | None = None  # interval jobs (WO-211 notification_dispatch); None for a daily job


class JobRegistry:
    def __init__(self) -> None:
        self._jobs: dict[str, Job] = {}

    def register(self, name: str, func: JobFunc, *, hour: int, minute: int) -> Job:
        """Daily job at ``hour:minute`` (Asia/Seoul). Names are unique snake_case ids (also the lock identity)."""
        if not _NAME_RE.fullmatch(name):
            raise ValueError(f"invalid job name: {name!r}")
        if name in self._jobs:
            raise ValueError(f"job already registered: {name}")
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            raise ValueError("hour/minute out of range")
        job = self._jobs[name] = Job(name, func, hour, minute)
        return job

    def register_interval(self, name: str, func: JobFunc, *, seconds: int) -> Job:
        """Job that runs every ``seconds`` seconds (same name rules and lock identity as daily jobs)."""
        if not _NAME_RE.fullmatch(name):
            raise ValueError(f"invalid job name: {name!r}")
        if name in self._jobs:
            raise ValueError(f"job already registered: {name}")
        if seconds < 1:
            raise ValueError("interval must be at least 1 second")
        job = self._jobs[name] = Job(name, func, None, None, seconds)
        return job

    def get(self, name: str) -> Job:
        return self._jobs[name]

    def find(self, name: str) -> Job | None:
        return self._jobs.get(name)

    def jobs(self) -> list[Job]:
        return list(self._jobs.values())
