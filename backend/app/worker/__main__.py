"""``python -m app.worker`` starts the scheduler. ``--list`` prints the jobs, ``--run-once NAME`` runs one job now."""
from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Sequence

from app.core.config import Settings
from app.core.db import build_engine
from app.worker.jobs import build_registry
from app.worker.runner import build_scheduler, run_job


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.worker")
    parser.add_argument("--list", action="store_true", help="print the registered jobs and exit")
    parser.add_argument("--run-once", metavar="NAME", help="run one job now (under its lock) and exit")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    registry = build_registry()
    if args.list:
        for j in registry.jobs():
            daily = f"{j.hour:02d}:{j.minute:02d} Asia/Seoul" if j.hour is not None and j.minute is not None else ""
            when = f"every {j.interval_seconds}s" if j.interval_seconds is not None else daily
            print(f"{j.name} {when}")
        return 0
    engine = build_engine(Settings.from_env())
    if args.run_once:
        job = registry.find(args.run_once)
        if job is None:
            print(f"unknown job: {args.run_once}", file=sys.stderr)
            return 2
        return 0 if run_job(engine, job) else 1
    build_scheduler(engine, registry).start()  # blocks until interrupted
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
