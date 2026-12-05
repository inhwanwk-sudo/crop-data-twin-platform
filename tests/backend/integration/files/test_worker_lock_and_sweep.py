"""WO-007 integration tests: worker advisory lock (single run per job) and the sweep job wiring (ADR-0083, arch 6).

Advisory locks are taken on real PostgreSQL sessions of the temporary-schema engine; no public data is touched.
The real ``sweep()`` is delivered by WO-006; here an injected function proves how the worker calls and commits it.
"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from pathlib import Path

from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[4]


def _unique(prefix: str) -> str:
    return f"{prefix}_{os.getpid()}_{time.time_ns() % 10**9}"


def test_second_run_of_the_same_job_is_skipped_while_the_first_runs(admin_engine):
    from app.worker.locking import run_locked

    name = _unique("job_lock")
    started, release = threading.Event(), threading.Event()
    ran: list[str] = []
    results: dict[str, bool] = {}

    def slow(conn):
        ran.append("first")
        started.set()
        assert release.wait(10)

    t = threading.Thread(target=lambda: results.__setitem__("first", run_locked(admin_engine, name, slow)))
    t.start()
    assert started.wait(10)
    results["second"] = run_locked(admin_engine, name, lambda conn: ran.append("second"))
    release.set()
    t.join(10)
    assert results == {"first": True, "second": False}
    assert ran == ["first"]  # the second never executed its body


def test_lock_is_released_after_the_job_and_after_a_failure(admin_engine):
    import pytest
    from app.worker.locking import run_locked

    name = _unique("job_release")
    assert run_locked(admin_engine, name, lambda conn: None) is True
    assert run_locked(admin_engine, name, lambda conn: None) is True  # released: runs again

    def boom(conn):
        raise RuntimeError("job failed")

    with pytest.raises(RuntimeError):
        run_locked(admin_engine, name, boom)
    assert run_locked(admin_engine, name, lambda conn: None) is True  # a failed run does not wedge the lock


def test_different_jobs_do_not_block_each_other(admin_engine):
    from app.worker.locking import run_locked

    a, b = _unique("job_a"), _unique("job_b")
    started, release = threading.Event(), threading.Event()
    t = threading.Thread(target=lambda: run_locked(admin_engine, a, lambda c: (started.set(), release.wait(10))))
    t.start()
    assert started.wait(10)
    try:
        assert run_locked(admin_engine, b, lambda conn: None) is True
    finally:
        release.set()
        t.join(10)


def test_two_processes_run_only_one(admin_engine, files_schema):
    """A second OS process (a second worker) is skipped while the first holds the job's lock."""
    name = _unique("job_proc")
    code = (
        "import sys,time;sys.path.insert(0,r'%s');"
        "from sqlalchemy import create_engine;"
        "from app.db.conn import load_env,guard_schema;import os;load_env();"
        "from app.worker.locking import run_locked;"
        "eng=create_engine(os.environ['TEST_DB_ADMIN_URL'],connect_args={'options':'-c search_path='+guard_schema(sys.argv[1])+',public'});"
        "print('HELD',flush=True) if run_locked(eng,sys.argv[2],lambda c:(print('LOCKED',flush=True),time.sleep(4))) "
        "else print('SKIPPED',flush=True)"
    ) % (ROOT / "backend")
    from app.worker.locking import run_locked

    child = subprocess.Popen(
        [sys.executable, "-I", "-c", code, files_schema, name],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=str(ROOT),
    )
    try:
        assert child.stdout is not None
        line = child.stdout.readline().strip()
        assert line == "LOCKED", (line, child.stderr.read() if child.poll() is not None else "")
        executed: list[int] = []
        assert run_locked(admin_engine, name, lambda c: executed.append(1)) is False
        assert executed == []
    finally:
        out, _ = child.communicate(timeout=30)
    assert "HELD" in out


def test_job_runs_in_one_transaction_that_commits_on_success(admin_engine, rf, files_schema):
    """run_job hands the handler a connection; its writes commit on success and roll back on error."""
    import pytest
    from app.worker.registry import Job
    from app.worker.runner import run_job

    marker = _unique("tx")

    def writer(conn):
        conn.execute(text("INSERT INTO code_category (category_group, category_code, category_name) VALUES ('TEST', :c, :n)"),
                     {"c": marker[:30], "n": marker})

    job = Job(name=_unique("job_tx"), func=writer, hour=1, minute=1)
    assert run_job(admin_engine, job) is True
    with admin_engine.connect() as c:
        assert c.execute(text("SELECT count(*) FROM code_category WHERE category_code = :c"), {"c": marker[:30]}).scalar() == 1

    def bad(conn):
        conn.execute(text("INSERT INTO code_category (category_group, category_code, category_name) VALUES ('TEST', :c, :n)"),
                     {"c": "rolled_back", "n": "x"})
        raise RuntimeError("fail after write")

    with pytest.raises(RuntimeError):
        run_job(admin_engine, Job(name=_unique("job_bad"), func=bad, hour=1, minute=1))
    with admin_engine.connect() as c:
        assert c.execute(text("SELECT count(*) FROM code_category WHERE category_code = 'rolled_back'")).scalar() == 0


def test_idempotency_sweep_job_deletes_only_expired_rows(admin_engine, rf):
    """The registered job removes expired idempotency_key rows (48 h) and keeps live ones (ADR-0157)."""
    from app.worker import jobs
    from app.worker.runner import run_job

    user = rf.insert("app_user")
    uid = user["app_user_id"]

    def row(key: str, expires: str) -> None:
        with admin_engine.begin() as c:
            c.execute(
                text(
                    "INSERT INTO idempotency_key (key_value, app_user_id, http_method, request_path, request_hash, expires_at)"
                    " VALUES (:k, :u, 'POST', '/x', 'h', now() + CAST(:e AS interval))"
                ),
                {"k": key, "u": str(uid), "e": expires},
            )

    row("expired-1", "-1 hour")
    row("expired-2", "-49 hours")
    row("live-1", "1 hour")

    def fake_sweep(conn) -> int:
        return conn.execute(text("DELETE FROM idempotency_key WHERE expires_at < now()")).rowcount

    job = jobs.build_registry(sweep_fn=fake_sweep).get("idempotency_key_sweep")
    assert run_job(admin_engine, job) is True
    with admin_engine.connect() as c:
        left = sorted(r[0] for r in c.execute(text("SELECT key_value FROM idempotency_key WHERE app_user_id = :u"),
                                              {"u": str(uid)}))
    assert left == ["live-1"]
