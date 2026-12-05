"""Scheduler construction and job execution (APScheduler, Asia/Seoul)."""
from __future__ import annotations

import logging
from zoneinfo import ZoneInfo

from apscheduler.schedulers.blocking import BlockingScheduler  # type: ignore[import-untyped]
from apscheduler.triggers.cron import CronTrigger  # type: ignore[import-untyped]
from apscheduler.triggers.interval import IntervalTrigger  # type: ignore[import-untyped]
from sqlalchemy.engine import Engine

from app.worker.jobs import TIMEZONE
from app.worker.locking import run_locked
from app.worker.registry import Job, JobRegistry

log = logging.getLogger(__name__)

MISFIRE_GRACE_SECONDS = 3600


def run_job(engine: Engine, job: Job) -> bool:
    """Run one job under its advisory lock; False when another worker holds it. Errors propagate."""
    return run_locked(engine, job.name, job.func)


def _execute(engine: Engine, job: Job) -> None:
    try:
        run_job(engine, job)
    except Exception:  # noqa: BLE001 - one failing job must not stop the scheduler
        log.exception("job %s failed", job.name)


def build_scheduler(engine: Engine, registry: JobRegistry) -> BlockingScheduler:
    tz = ZoneInfo(TIMEZONE)
    scheduler = BlockingScheduler(timezone=tz)
    for job in registry.jobs():
        trigger = (
            IntervalTrigger(seconds=job.interval_seconds, timezone=tz)
            if job.interval_seconds is not None
            else CronTrigger(hour=job.hour, minute=job.minute, timezone=tz)
        )
        scheduler.add_job(
            _execute,
            trigger,
            args=[engine, job],
            id=job.name,
            max_instances=1,
            coalesce=True,
            misfire_grace_time=MISFIRE_GRACE_SECONDS,
            replace_existing=True,
        )
    return scheduler
