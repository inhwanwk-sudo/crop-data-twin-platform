"""NFR-13 (availability), NFR-16 (general log retention) and NFR-17 (audit log kept 3 years, deletion on hold). WO-505.

* ``TC-NFR-17-01(OPS)`` is decided here: there is no job and no SQL anywhere that deletes ``audit_log`` / ``access_log`` rows
  (ADR-0089: three years, physical deletion of older rows is on hold), the time columns needed for the 3-year calculation exist,
  and running every registered worker job leaves a four-year-old audit / access row in place.
* ``TC-NFR-13-01(OPS)`` and ``TC-NFR-16-01(OPS)`` cannot be decided on a development PC: monthly availability is an operations
  metric and log rotation / 3-month retention is deployment configuration. Their cases are SKIPPED with the reason (the NFR gate
  counts a skip as not passing). What can be measured locally is kept as LOCAL-13 / LOCAL-16 auxiliary checks.
"""
from __future__ import annotations

import inspect
import logging
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

import pytest
from live_server import BACKEND, LiveServer

APP = BACKEND / "app"
ARCH_JOBS = {"invitation_expiry_sweep", "idempotency_key_sweep", "overdue_plan_alert", "notification_dispatch"}  # architecture section 6
LOG_TABLES = "audit_log|access_log"


# ---- NFR-17 -----------------------------------------------------------------------------------------------------------

def test_TC_NFR_17_01_OPS_no_code_path_deletes_or_rewrites_audit_or_access_rows():
    pat_delete = re.compile(rf"(DELETE\s+FROM|TRUNCATE(\s+TABLE)?|DROP\s+TABLE(\s+IF\s+EXISTS)?)\s+\"?({LOG_TABLES})\b", re.I)
    pat_update = re.compile(rf"UPDATE\s+\"?({LOG_TABLES})\b", re.I)
    offenders = []
    for py in APP.rglob("*.py"):
        text = py.read_text(encoding="utf-8")
        for pat in (pat_delete, pat_update):
            for m in pat.finditer(text):
                offenders.append(f"{py.relative_to(APP).as_posix()}: {m.group(0)}")
    assert not offenders, offenders
    # a retention job would have to be registered in the scheduler: the registered set is exactly the architecture list
    from app.worker.jobs import build_registry

    names = {j.name for j in build_registry().jobs()}
    assert names == ARCH_JOBS, names ^ ARCH_JOBS
    # none of the registered job names is a retention / purge job
    assert not [n for n in names if re.search(r"purge|retention|prune|audit|access_log", n)], names


def test_TC_NFR_17_01_OPS_time_columns_for_the_three_year_rule_exist_and_are_not_null(admin_conn, qa_schema):
    cur = admin_conn.cursor()
    cur.execute("SELECT table_name, column_name, is_nullable, data_type, column_default FROM information_schema.columns "
                "WHERE table_schema = %s AND ((table_name = 'audit_log' AND column_name = 'performed_at') OR "
                "(table_name = 'access_log' AND column_name = 'occurred_at'))", (qa_schema,))
    got = {r[0]: r[1:] for r in cur.fetchall()}
    cur.close()
    assert got["audit_log"][1:3] == ("NO", "timestamp with time zone") and "now()" in got["audit_log"][3]
    assert got["access_log"][1:3] == ("NO", "timestamp with time zone") and "now()" in got["access_log"][3]


def test_TC_NFR_17_01_OPS_every_registered_job_leaves_old_audit_and_access_rows_in_place(db_engine, admin_conn, nfr_world):
    import uuid

    from app.worker.jobs import build_registry
    from app.worker.runner import run_job

    cur = admin_conn.cursor()
    actor = nfr_world.users["FARM_OWNER"]["app_user_id"]
    old_audit, old_access = str(uuid.uuid4()), str(uuid.uuid4())
    cur.execute("INSERT INTO audit_log (audit_log_id, entity_type, entity_id, action_type, after_value, performed_by, performed_at) "
                "VALUES (%s, 'nfr17', %s, 'PROBE', '{\"k\": 1}', %s, now() - interval '4 years')", (old_audit, str(uuid.uuid4()), str(actor)))
    cur.execute("INSERT INTO access_log (access_log_id, user_id, occurred_at, action_code) "
                "VALUES (%s, %s, now() - interval '4 years', 'LOGIN_SUCCESS')", (old_access, str(actor)))
    for job in build_registry().jobs():
        assert run_job(db_engine, job) is True, job.name
    cur.execute("SELECT count(*) FROM audit_log WHERE audit_log_id = %s", (old_audit,))
    assert cur.fetchone()[0] == 1
    cur.execute("SELECT count(*) FROM access_log WHERE access_log_id = %s", (old_access,))
    assert cur.fetchone()[0] == 1
    # the three-year selection is computable from the stored times (ADR-0089) and finds exactly the old rows
    cur.execute("SELECT count(*) FROM audit_log WHERE performed_at < now() - interval '3 years' AND entity_type = 'nfr17'")
    assert cur.fetchone()[0] == 1
    cur.close()


# ---- NFR-13 ----------------------------------------------------------------------------------------------------------

@pytest.mark.skip(reason="Gate 5/6: monthly availability 99.0% is decided from operations monitoring over a month; "
                  "a development PC run cannot show it (LOCAL-13 records restart time and the health-check procedure)")
def test_TC_NFR_13_01_OPS_monthly_availability_99_percent_from_monitoring():
    raise AssertionError("not executable before deployment")


@pytest.fixture(scope="module")
def live(qa_schema, jwt_key, tmp_path_factory):
    root = tmp_path_factory.mktemp("live")
    server = LiveServer(qa_schema, jwt_key, root / "uploads", root / "server.log")
    (root / "uploads").mkdir()
    yield server
    server.stop()


def test_LOCAL_13_health_answers_and_a_hard_killed_server_is_back_after_a_restart(live):
    first = live.start()
    assert live.healthy()
    live.kill()
    assert not live.healthy(), "server still answers after kill"
    again = live.start()
    assert live.healthy()
    print(f"LOCAL-13 start_seconds={first:.2f} restart_after_kill_seconds={again:.2f}")
    assert again < 60
    # health is a liveness probe: it answers without a token and without touching the database
    with urllib.request.urlopen(live.base + "/api/v1/health", timeout=3) as r:  # noqa: S310
        assert r.status == 200
    live.kill()


def test_LOCAL_13_worker_job_registry_comes_back_and_a_job_runs_once(qa_schema, jwt_key):
    from app.db.conn import load_env

    load_env()
    env = dict(os.environ)
    env.update({"DEV_SCHEMA": qa_schema, "JWT_SECRET_KEY": jwt_key, "PYTHONUTF8": "1"})
    listed = subprocess.run([sys.executable, "-m", "app.worker", "--list"], cwd=str(BACKEND), env=env, capture_output=True,
                            text=True, encoding="utf-8", timeout=120)
    assert listed.returncode == 0
    assert {ln.split()[0] for ln in listed.stdout.splitlines() if ln.strip()} == ARCH_JOBS
    ran = subprocess.run([sys.executable, "-m", "app.worker", "--run-once", "idempotency_key_sweep"], cwd=str(BACKEND), env=env,
                         capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert ran.returncode == 0, ran.stderr[-300:]


# ---- NFR-16 ----------------------------------------------------------------------------------------------------------

@pytest.mark.skip(reason="Gate 5: daily rotation and 3-month retention of general logs are deployment configuration "
                  "(container log driver / log rotation); the application only writes to standard output and has no rotation setting")
def test_TC_NFR_16_01_OPS_general_logs_rotate_daily_and_are_kept_three_months():
    raise AssertionError("not executable before the Gate 5 deployment configuration exists")


def test_LOCAL_16_request_log_is_one_line_per_request_without_query_or_body(db_settings, db_engine, caplog):
    from fastapi.testclient import TestClient

    from app.main import create_app

    caplog.set_level(logging.INFO)
    app = create_app(settings=db_settings, engine=db_engine)
    c = TestClient(app, raise_server_exceptions=False)
    secret_query, secret_body = "q-" + "z" * 24, "Pw-" + "y" * 20
    c.get("/api/v1/health")
    c.get(f"/api/v1/no-such-route?token={secret_query}")
    c.post(f"/api/v1/auth/login?x={secret_query}", json={"user_id": "nobody1", "password": secret_body})
    lines = [r.getMessage() for r in caplog.records if r.name == "app.access"]
    assert len(lines) == 3
    pat = re.compile(r"^(GET|POST) (/\S*) -> (\d{3}) [\d.]+ms correlation_id=[0-9a-f]{8,64}$")
    assert all(pat.match(ln) for ln in lines), lines
    assert any(" -> 404 " in ln for ln in lines) and any(" -> 401 " in ln for ln in lines)  # request errors are recorded
    joined = " | ".join(r.getMessage() for r in caplog.records if r.name.startswith("app"))  # the HTTP test client logs its own URL
    assert secret_query not in joined and secret_body not in joined
    # one timestamp per line comes from the logging handler of the deployment (basicConfig / container driver), so the format is
    # rotatable per day; the application sets no handler of its own (nothing to configure in code for NFR-16)
    assert not (APP / "core" / "logging.py").exists()


@pytest.mark.parametrize("job_name", [
    "idempotency_key_sweep", "invitation_expiry_sweep",
    "overdue_plan_alert", "notification_dispatch",
])
def test_LOCAL_16_a_worker_job_run_leaves_a_log_record(db_engine, caplog, job_name):
    from app.worker.jobs import build_registry
    from app.worker.runner import run_job

    caplog.set_level(logging.INFO)
    assert run_job(db_engine, build_registry().get(job_name)) is True
    assert any(job_name in r.getMessage() for r in caplog.records if r.name.startswith("app"))


def test_LOCAL_16_worker_failure_is_logged_with_the_job_name(db_engine, caplog):
    from app.worker.registry import Job
    from app.worker.runner import _execute

    def boom(conn):  # noqa: ANN001
        raise RuntimeError("probe failure")

    caplog.set_level(logging.INFO)
    _execute(db_engine, Job("nfr16_probe", boom, 3, 0))
    assert any("nfr16_probe" in r.getMessage() and r.levelno >= logging.ERROR for r in caplog.records)

