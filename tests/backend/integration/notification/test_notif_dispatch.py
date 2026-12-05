"""The ``notification_dispatch`` job: web-push sending, retry 1/5/15 minutes then FAILED, 404/410 deactivation
(FR-PLAN-06; ADR-0083, ADR-0086, ADR-0173, architecture section 6). The sender is a stub: no push service is called.

@trace FR-PLAN-06
"""
from __future__ import annotations

import logging
import re
from datetime import UTC, datetime, timedelta

import pytest
from notif_tcmark import tc

NOW = datetime(2026, 12, 1, 6, 0, tzinfo=UTC)


def _sender(outcomes):
    from app.integrations.webpush import StubWebPushSender

    return StubWebPushSender(outcomes=outcomes)


def run(engine, sender, now=NOW):
    from app.modules.notification import dispatch_pending

    with engine.begin() as conn:
        return dispatch_pending(conn, sender, now)


def row_of(rows, n):
    return rows("SELECT * FROM notification_log WHERE notification_id = %s", (n["notification_id"],))[0]


@pytest.fixture()
def one(admin, mk_notification, mk_sub):
    """one(active_subs=1) -> (recipient, devices, PENDING notification) for a fresh recipient."""
    from factories.users import create_user

    def _mk(active_subs: int = 1):
        u = create_user(admin, role="FIELD_WORKER")
        subs = [mk_sub(u) for _ in range(active_subs)]
        return u, subs, mk_notification(u, "작업 지연 알림")

    return _mk


# @trace FR-PLAN-06
@tc("TC-FR-PLAN-06-10-IT")
def test_success_marks_sent_and_sends_only_business_text(tc, engine, one, rows):
    _, subs, n = one()
    s = _sender({})
    res = run(engine, s)
    assert res.sent >= 1
    db = row_of(rows, n)
    assert db["delivery_status"] == "SENT" and db["sent_at"] is not None and db["attempt_count"] == 1
    assert db["next_attempt_at"] is None and db["last_error"] is None
    assert [str(m.target.subscription_id) for m in s.sent if str(m.notification_id) == str(n["notification_id"])] == [str(subs[0]["subscription_id"])]
    body = next(m.payload for m in s.sent if str(m.notification_id) == str(n["notification_id"]))
    assert body["body"] == "작업 지연 알림" and not re.search(r"원가|금액|단가|가격|비용", str(body))


# @trace FR-PLAN-06
def test_every_active_device_gets_it_and_one_success_is_enough(engine, one, rows):
    _, subs, n = one(active_subs=2)
    s = _sender({subs[0]["endpoint"]: "FAILED"})
    run(engine, s)
    db = row_of(rows, n)
    assert db["delivery_status"] == "SENT" and db["attempt_count"] == 1
    assert len([m for m in s.sent if str(m.notification_id) == str(n["notification_id"])]) == 2


# @trace FR-PLAN-06
@tc("TC-FR-PLAN-06-10-IT")
def test_retry_intervals_are_1_5_15_minutes_then_failed(tc, engine, one, rows):
    _, subs, n = one()
    s = _sender({subs[0]["endpoint"]: "FAILED"})
    t = NOW
    expected = [(1, timedelta(minutes=1)), (2, timedelta(minutes=5)), (3, timedelta(minutes=15))]
    for count, delay in expected:
        run(engine, s, t)
        db = row_of(rows, n)
        assert db["delivery_status"] == "PENDING" and db["attempt_count"] == count
        assert db["next_attempt_at"] == t + delay
        assert db["last_error"] and "https://" not in db["last_error"]
        # not due yet: a run one second early does nothing
        before = len(s.sent)
        run(engine, s, db["next_attempt_at"] - timedelta(seconds=1))
        assert len(s.sent) == before and row_of(rows, n)["attempt_count"] == count
        t = db["next_attempt_at"]
    run(engine, s, t)  # the retry after 15 minutes fails too
    db = row_of(rows, n)
    assert db["delivery_status"] == "FAILED" and db["attempt_count"] == 4 and db["next_attempt_at"] is None
    before = len(s.sent)
    run(engine, s, t + timedelta(days=1))
    assert len(s.sent) == before  # FAILED is final


# @trace FR-PLAN-06
def test_a_retry_that_works_ends_as_sent(engine, one, rows):
    _, subs, n = one()
    s = _sender({subs[0]["endpoint"]: "FAILED"})
    run(engine, s)
    s.outcomes.clear()
    run(engine, s, NOW + timedelta(minutes=1))
    db = row_of(rows, n)
    assert db["delivery_status"] == "SENT" and db["attempt_count"] == 2 and db["next_attempt_at"] is None


# @trace FR-PLAN-06
@tc("TC-FR-PLAN-06-10-IT")
@pytest.mark.parametrize("status", ["GONE"])
def test_gone_subscription_is_deactivated(tc, status, engine, one, rows):
    """A push service answering 404/410 means the device is gone (ADR-0086 #3): is_active = false, row kept."""
    _, subs, n = one()
    s = _sender({subs[0]["endpoint"]: status})
    run(engine, s)
    sub = rows("SELECT is_active FROM push_subscription WHERE subscription_id = %s", (subs[0]["subscription_id"],))
    assert sub and sub[0]["is_active"] is False
    db = row_of(rows, n)
    assert db["delivery_status"] == "PENDING" and db["attempt_count"] == 1  # nothing was delivered: retry ladder
    assert db["last_error"]


# @trace FR-PLAN-06
def test_gone_device_does_not_stop_delivery_to_the_other_device(engine, one, rows):
    u, subs, n = one(active_subs=2)
    s = _sender({subs[0]["endpoint"]: "GONE"})
    run(engine, s)
    assert row_of(rows, n)["delivery_status"] == "SENT"
    states = {r["subscription_id"]: r["is_active"] for r in rows(
        "SELECT subscription_id, is_active FROM push_subscription WHERE user_id = %s", (u["app_user_id"],))}
    assert states == {subs[0]["subscription_id"]: False, subs[1]["subscription_id"]: True}


# @trace FR-PLAN-06
def test_no_active_device_follows_the_retry_ladder_then_fails(engine, one, rows):
    _, _, n = one(active_subs=0)
    s = _sender({})
    t = NOW
    for step in (1, 5, 15):
        run(engine, s, t)
        db = row_of(rows, n)
        assert db["delivery_status"] == "PENDING" and db["last_error"] == "NO_ACTIVE_SUBSCRIPTION"
        t = db["next_attempt_at"]
        assert t is not None
    run(engine, s, t)
    assert row_of(rows, n)["delivery_status"] == "FAILED"
    assert s.sent == []


# @trace FR-PLAN-06
def test_read_notifications_and_other_statuses_are_not_sent(engine, one, rows, mk_notification):
    u, _, n = one()
    read = mk_notification(u, "읽음", delivery_status="READ")
    sent = mk_notification(u, "발송됨", delivery_status="SENT")
    failed = mk_notification(u, "실패", delivery_status="FAILED")
    s = _sender({})
    run(engine, s)
    sent_ids = {str(m.notification_id) for m in s.sent}
    assert str(n["notification_id"]) in sent_ids
    assert not ({str(read["notification_id"]), str(sent["notification_id"]), str(failed["notification_id"])} & sent_ids)


# @trace FR-PLAN-06
def test_unexpected_sender_error_is_recorded_without_details(engine, one, rows, caplog):
    _, subs, n = one()

    class Boom:
        def send(self, target, payload):
            raise RuntimeError(f"failed for {target.endpoint} key {target.p256dh_key}")

    with caplog.at_level(logging.DEBUG):
        run(engine, Boom())
    db = row_of(rows, n)
    assert db["delivery_status"] == "PENDING" and db["last_error"] == "SEND_ERROR"
    assert subs[0]["endpoint"] not in caplog.text and subs[0]["p256dh_key"] not in caplog.text


# @trace FR-PLAN-06
def test_dispatch_job_is_registered_every_60_seconds_and_runs_locked(engine, one, rows, monkeypatch):
    from app.integrations.webpush import StubWebPushSender
    from app.worker import jobs
    from app.worker.locking import run_locked

    _, _, n = one()
    stub = StubWebPushSender(outcomes={})
    reg = jobs.build_registry(webpush_sender_factory=lambda: stub)
    job = reg.get("notification_dispatch")
    assert job.interval_seconds == 60
    assert run_locked(engine, job.name, job.func) is True
    assert row_of(rows, n)["delivery_status"] == "SENT"


# @trace FR-PLAN-06
def test_dispatch_job_without_push_configuration_leaves_rows_pending(engine, one, rows, monkeypatch):
    """Fail closed (PD-12): no VAPID configuration and no explicit stub means nothing is sent or changed."""
    from app.worker import jobs
    from app.worker.locking import run_locked

    for var in ("VAPID_PRIVATE_KEY", "VAPID_PUBLIC_KEY", "VAPID_SUBJECT", "WEBPUSH_SENDER"):
        monkeypatch.delenv(var, raising=False)
    _, _, n = one()
    job = jobs.build_registry().get("notification_dispatch")
    assert run_locked(engine, job.name, job.func) is True
    db = row_of(rows, n)
    assert db["delivery_status"] == "PENDING" and db["attempt_count"] == 0 and db["last_error"] is None
