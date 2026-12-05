"""WO-007 unit tests: worker job registry, schedule (Asia/Seoul), advisory-lock key, entry point (ADR-0083, arch 6)."""
from __future__ import annotations

import importlib

import pytest


def test_lock_key_is_stable_distinct_and_fits_bigint():
    from app.worker.locking import lock_key

    a, b = lock_key("idempotency_key_sweep"), lock_key("invitation_expiry_sweep")
    assert a == lock_key("idempotency_key_sweep") and a != b
    for k in (a, b):
        assert -(2**63) <= k < 2**63


def test_registry_rejects_duplicates_and_bad_names():
    from app.worker.registry import JobRegistry

    reg = JobRegistry()
    reg.register("job_a", lambda: None, hour=1, minute=2)
    with pytest.raises(ValueError):
        reg.register("job_a", lambda: None, hour=1, minute=2)
    with pytest.raises(ValueError):
        reg.register("Bad Name", lambda: None, hour=1, minute=2)
    assert [j.name for j in reg.jobs()] == ["job_a"]


def test_default_registry_has_the_sweep_at_0330_seoul_and_placeholders():
    from app.worker import jobs

    reg = jobs.build_registry()
    sweep = reg.get("idempotency_key_sweep")
    assert (sweep.hour, sweep.minute) == (3, 30)
    assert jobs.TIMEZONE == "Asia/Seoul"
    # WO-211 registered the two names that were reserved in W0 (overdue_plan_alert, notification_dispatch)
    assert jobs.RESERVED_JOB_NAMES == ()
    for name in ("overdue_plan_alert", "notification_dispatch"):
        assert reg.find(name) is not None


def test_invitation_expiry_sweep_is_registered_at_0300_seoul():
    """WO-106b: ``invitation_expiry_sweep`` daily 03:00 (ADR-0083), a handler that calls the expire function."""
    from app.worker import jobs
    from app.worker.runner import build_scheduler

    calls: list[object] = []
    reg = jobs.build_registry(invitation_expire_fn=lambda conn: calls.append(conn) or 4)
    job = reg.get("invitation_expiry_sweep")
    assert (job.hour, job.minute) == (3, 0)
    assert job.func("CONN") == 4 and calls == ["CONN"]  # type: ignore[arg-type]
    sched = build_scheduler(engine=object(), registry=reg)  # type: ignore[arg-type]
    trig = sched.get_job("invitation_expiry_sweep").trigger  # type: ignore[union-attr]
    fields = {f.name: str(f) for f in trig.fields}
    assert fields["hour"] == "3" and fields["minute"] == "0" and str(sched.timezone) == "Asia/Seoul"


def test_scheduler_uses_seoul_timezone_and_cron_0330():
    from app.worker import jobs
    from app.worker.runner import build_scheduler

    sched = build_scheduler(engine=object(), registry=jobs.build_registry())  # type: ignore[arg-type]
    assert str(sched.timezone) == "Asia/Seoul"
    job = sched.get_job("idempotency_key_sweep")
    assert job is not None
    fields = {f.name: str(f) for f in job.trigger.fields}
    assert fields["hour"] == "3" and fields["minute"] == "30"
    assert job.max_instances == 1 and job.coalesce is True


def test_worker_has_a_module_entry_point():
    mod = importlib.import_module("app.worker.__main__")
    assert callable(mod.main)


def test_sweep_job_calls_the_idempotency_sweep_function_from_wo006():
    """The job resolves ``app.core.idempotency.sweep`` lazily; an injected function proves the call contract."""
    from app.worker import jobs

    calls: list[object] = []
    handler = jobs.make_idempotency_sweep(lambda conn: calls.append(conn) or 3)
    assert handler("CONN") == 3  # type: ignore[arg-type]
    assert calls == ["CONN"]


def test_sweep_job_fails_loudly_when_idempotency_module_is_missing(monkeypatch):
    from app.worker import jobs

    monkeypatch.setattr(jobs, "_load_idempotency_sweep", lambda: (_ for _ in ()).throw(RuntimeError("missing")))
    with pytest.raises(RuntimeError):
        jobs.make_idempotency_sweep(None)("CONN")  # type: ignore[arg-type]
