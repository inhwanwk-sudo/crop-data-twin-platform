"""Backup / restore helpers of the local rehearsal (WO-505; NFR-14, NFR-15, NFR-18, architecture section 4).

This is TEST HARNESS code, not a deployment artifact: the nightly schedule, the real backup script and the 14-generation
rotation job are Gate 5 deliverables. The pure functions here (``generations_to_delete``, ``next_run``, ``worst_case_loss``)
state the rule of architecture section 4 so that the rehearsal and the unit checks use one definition; they must be re-pointed
at the real script when it exists.

Rules kept: ``pg_dump`` is always given ``-n <test_xxxxxxxx schema>`` (never public), connection details travel in the child
process environment (PGHOST ... PGPASSWORD), never on the command line, and nothing here prints them.
"""
from __future__ import annotations

import hashlib
import os
import subprocess
import tarfile
import time
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy.engine import make_url

KEEP_GENERATIONS = 14          # architecture section 4: pg_dump daily 02:00, 14 generations
RUN_HOUR, RUN_MINUTE = 2, 0
RPO = timedelta(hours=24)
RTO = timedelta(hours=8)


def pg_env() -> dict[str, str]:
    from app.db.conn import load_env

    load_env()
    url = make_url(os.environ["TEST_DB_ADMIN_URL"])
    env = dict(os.environ)
    env.update({"PGHOST": str(url.host), "PGPORT": str(url.port or 5432), "PGUSER": str(url.username),
                "PGPASSWORD": str(url.password), "PGDATABASE": str(url.database), "PGCLIENTENCODING": "UTF8"})
    return env


def _run(args: list[str]) -> float:
    started = time.perf_counter()
    done = subprocess.run(args, env=pg_env(), capture_output=True, text=True, encoding="utf-8", errors="replace")
    elapsed = time.perf_counter() - started
    if done.returncode != 0:  # stderr may name objects, never the connection secret (passed through the environment)
        raise RuntimeError(f"{args[0]} failed ({done.returncode}): {done.stderr.strip()[:600]}")
    return elapsed


def dump_schema(schema: str, out: Path) -> float:
    from app.db.conn import guard_schema

    return _run(["pg_dump", "-Fc", "--no-owner", "-n", guard_schema(schema), "-f", str(out)])


def restore_dump(dump: Path) -> float:
    return _run(["pg_restore", "--no-owner", "--exit-on-error", "-d", pg_env()["PGDATABASE"], str(dump)])


def archive_dir(root: Path, out: Path) -> float:
    started = time.perf_counter()
    with tarfile.open(out, "w:gz") as tar:
        tar.add(root, arcname="uploads")
    return time.perf_counter() - started


def restore_archive(archive: Path, dest_parent: Path) -> float:
    started = time.perf_counter()
    with tarfile.open(archive, "r:gz") as tar:
        tar.extractall(dest_parent, filter="data")
    return time.perf_counter() - started


def tree_hashes(root: Path) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob("*")) if p.is_file()}


# ---- pure rules (architecture section 4) ------------------------------------------------------------------------------

def generations_to_delete(existing: list[datetime], keep: int = KEEP_GENERATIONS) -> list[datetime]:
    """Newest ``keep`` backups stay; older ones go. Input order does not matter."""
    ordered = sorted(existing, reverse=True)
    return sorted(ordered[keep:])


def next_run(now: datetime, hour: int = RUN_HOUR, minute: int = RUN_MINUTE) -> datetime:
    """The next scheduled run strictly after ``now`` (same timezone as ``now``)."""
    candidate = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return candidate if candidate > now else candidate + timedelta(days=1)


def last_run(now: datetime, hour: int = RUN_HOUR, minute: int = RUN_MINUTE) -> datetime:
    """The most recent scheduled run at or before ``now``."""
    candidate = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return candidate if candidate <= now else candidate - timedelta(days=1)


def worst_case_loss(failure: datetime) -> timedelta:
    """Writes between the last completed backup and the failure instant are lost: that window is the achieved RPO."""
    return failure - last_run(failure)
