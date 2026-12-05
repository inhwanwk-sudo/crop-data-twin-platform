"""Per-job single-run guarantee with a PostgreSQL session-level advisory lock (ADR-0083, arch section 6).

The lock lives on a DEDICATED connection for the whole run, so it works across threads, processes and hosts that
share the database. ``pg_try_advisory_lock`` never waits: a second worker simply skips the run.
"""
from __future__ import annotations

import hashlib
import logging
from collections.abc import Callable
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine

log = logging.getLogger(__name__)

JobFunc = Callable[[Connection], Any]
_NAMESPACE = "crop-data-twin:worker:"


def lock_key(job_name: str) -> int:
    """Stable signed 64-bit key for *job_name* (same on every process/host)."""
    digest = hashlib.sha256((_NAMESPACE + job_name).encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big", signed=True)


def run_locked(engine: Engine, job_name: str, func: JobFunc) -> bool:
    """Run ``func(conn)`` only if no other session holds the job's lock. Returns False when skipped.

    ``conn`` is a separate transaction connection: it commits when ``func`` returns and rolls back when it raises
    (the exception propagates). The lock is released in all cases.
    """
    key = lock_key(job_name)
    lock_conn = engine.connect().execution_options(isolation_level="AUTOCOMMIT")
    try:
        got = lock_conn.execute(text("SELECT pg_try_advisory_lock(:k)"), {"k": key}).scalar()
        if not got:
            log.info("job %s skipped: another worker holds the lock", job_name)
            return False
        try:
            with engine.begin() as conn:
                func(conn)
        finally:
            try:
                lock_conn.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": key})
            except Exception:  # noqa: BLE001 - never leave a pooled connection that still holds the lock
                lock_conn.invalidate()
        return True
    finally:
        lock_conn.close()
