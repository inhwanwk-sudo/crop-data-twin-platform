"""Unit tests of the notification jobs and the web-push adapter (WO-211; FR-PLAN-06; ADR-0083, ADR-0086, PD-12).

No database and no network: the push call is replaced by a fake function.

@trace FR-PLAN-06
"""
from __future__ import annotations

import logging
import uuid
from datetime import timedelta

import pytest

PRIVATE = "PRIVATE-unit-test-key"
PUBLIC = "PUBLIC-unit-test-key"
SECRET_ENDPOINT = "https://push.example.test/send/secret-endpoint-value"


def test_retry_ladder_is_1_5_15_minutes_then_failed():
    from app.modules.notification.rules import MAX_ATTEMPTS, retry_delay

    assert retry_delay(1) == timedelta(minutes=1)
    assert retry_delay(2) == timedelta(minutes=5)
    assert retry_delay(3) == timedelta(minutes=15)
    assert retry_delay(4) is None and MAX_ATTEMPTS == 4
    with pytest.raises(ValueError):
        retry_delay(0)


@pytest.mark.parametrize("text", ["원가 상승", "금액 확인", "단가 변경", "시장 가격 하락", "비용 발생", "손익 확인", "매출", "3000원"])
def test_money_words_are_rejected_in_a_notification_body(text):
    from app.modules.notification.rules import contains_financial_term

    assert contains_financial_term(text)


@pytest.mark.parametrize("text", ["2번 필지 방제 작업이 지연되었습니다", "예정일(2026-11-18)이 지났으나 작업일지가 없습니다"])
def test_business_text_is_accepted(text):
    from app.modules.notification.rules import contains_financial_term

    assert not contains_financial_term(text)


def test_overdue_message_has_no_money_even_for_a_money_like_work_name():
    from datetime import date

    from app.modules.notification.rules import contains_financial_term, overdue_message

    msg = overdue_message("방제", date(2026, 11, 18), 2)
    assert "방제" in msg and "2026-11-18" in msg and not contains_financial_term(msg)
    generic = overdue_message("비용 정산 작업", date(2026, 11, 18), 2)  # the name would trip the guard
    assert "비용" not in generic and not contains_financial_term(generic)


def test_registry_has_the_two_notification_jobs():
    from app.worker import jobs

    reg = jobs.build_registry()
    alert, disp = reg.get("overdue_plan_alert"), reg.get("notification_dispatch")
    assert (alert.hour, alert.minute, alert.interval_seconds) == (6, 0, None)
    assert disp.interval_seconds == 60 and disp.hour is None and disp.minute is None
    names = {j.name for j in reg.jobs()}
    assert {"idempotency_key_sweep", "invitation_expiry_sweep"} <= names  # existing jobs unchanged
    assert (reg.get("idempotency_key_sweep").hour, reg.get("idempotency_key_sweep").minute) == (3, 30)
    assert (reg.get("invitation_expiry_sweep").hour, reg.get("invitation_expiry_sweep").minute) == (3, 0)


def test_scheduler_gets_a_cron_trigger_at_0600_and_an_interval_trigger_of_60_seconds():
    from app.worker import jobs
    from app.worker.runner import build_scheduler

    sched = build_scheduler(engine=object(), registry=jobs.build_registry())  # type: ignore[arg-type]
    cron = {f.name: str(f) for f in sched.get_job("overdue_plan_alert").trigger.fields}  # type: ignore[union-attr]
    assert cron["hour"] == "6" and cron["minute"] == "0" and str(sched.timezone) == "Asia/Seoul"
    trig = sched.get_job("notification_dispatch").trigger  # type: ignore[union-attr]
    assert trig.interval == timedelta(seconds=60)
    assert sched.get_job("notification_dispatch").max_instances == 1  # type: ignore[union-attr]


def test_registry_interval_job_validation():
    from app.worker.registry import JobRegistry

    reg = JobRegistry()
    reg.register_interval("tick_job", lambda c: None, seconds=30)
    assert reg.get("tick_job").interval_seconds == 30
    with pytest.raises(ValueError):
        reg.register_interval("tick_zero", lambda c: None, seconds=0)
    with pytest.raises(ValueError):
        reg.register_interval("tick_job", lambda c: None, seconds=30)


def test_job_names_have_distinct_lock_keys():
    from app.worker.locking import lock_key

    keys = {lock_key(n) for n in ("overdue_plan_alert", "notification_dispatch", "idempotency_key_sweep")}
    assert len(keys) == 3


# ---- sender selection (fail closed) ---------------------------------------------------------------------------------

def test_no_configuration_and_no_stub_is_refused():
    from app.integrations.webpush import WebPushConfigError, build_webpush_sender

    with pytest.raises(WebPushConfigError):
        build_webpush_sender({})
    with pytest.raises(WebPushConfigError):
        build_webpush_sender({"VAPID_PRIVATE_KEY": PRIVATE, "VAPID_PUBLIC_KEY": PUBLIC})  # subject missing


def test_stub_is_for_development_only():
    from app.integrations.webpush import (
        StubWebPushSender,
        WebPushConfigError,
        build_webpush_sender,
    )

    assert isinstance(build_webpush_sender({"WEBPUSH_SENDER": "stub"}), StubWebPushSender)
    for env in ("production", "prod", "PRODUCTION"):
        with pytest.raises(WebPushConfigError):
            build_webpush_sender({"WEBPUSH_SENDER": "stub", "APP_ENV": env})


def test_error_message_never_contains_a_key():
    from app.integrations.webpush import WebPushConfigError, build_webpush_sender

    with pytest.raises(WebPushConfigError) as e:
        build_webpush_sender({"VAPID_PRIVATE_KEY": PRIVATE})
    assert PRIVATE not in str(e.value) and "VAPID_PUBLIC_KEY" in str(e.value)  # names only


def test_real_sender_is_built_from_complete_configuration():
    from app.integrations.webpush import PywebpushSender, build_webpush_sender

    s = build_webpush_sender({"VAPID_PRIVATE_KEY": PRIVATE, "VAPID_PUBLIC_KEY": PUBLIC, "VAPID_SUBJECT": "mailto:a@b.test"})
    assert isinstance(s, PywebpushSender)
    assert PRIVATE not in repr(s) and PRIVATE not in str(s.__dict__.get("config", ""))


def test_public_key_helper_returns_only_the_public_key():
    from app.integrations.webpush import vapid_public_key

    assert vapid_public_key({"VAPID_PUBLIC_KEY": PUBLIC, "VAPID_PRIVATE_KEY": PRIVATE}) == PUBLIC
    assert vapid_public_key({"VAPID_PRIVATE_KEY": PRIVATE}) is None
    assert vapid_public_key({"VAPID_PUBLIC_KEY": "  "}) is None


# ---- the real adapter with a fake push call -------------------------------------------------------------------------

def _target():
    from app.integrations.webpush import PushTarget

    return PushTarget(uuid.uuid4(), SECRET_ENDPOINT, "p256dh-secret", "auth-secret")


def _sender(fn):
    from app.integrations.webpush import PywebpushSender, VapidConfig

    return PywebpushSender(VapidConfig(PRIVATE, PUBLIC, "mailto:a@b.test"), webpush_fn=fn)


def test_adapter_passes_subscription_payload_and_claims_and_reports_ok():
    calls = []

    def fake(**kw):
        calls.append(kw)
        return object()

    out = _sender(fake).send(_target(), {"title": "t", "body": "작업 지연"})
    assert out.status == "OK" and len(calls) == 1
    kw = calls[0]
    assert kw["subscription_info"]["endpoint"] == SECRET_ENDPOINT
    assert kw["subscription_info"]["keys"] == {"p256dh": "p256dh-secret", "auth": "auth-secret"}
    assert kw["vapid_private_key"] == PRIVATE and kw["vapid_claims"]["sub"] == "mailto:a@b.test"
    assert "작업 지연" in kw["data"] and kw["timeout"]


@pytest.mark.parametrize("status,expected,code", [(404, "GONE", "HTTP_404"), (410, "GONE", "HTTP_410"),
                                                  (429, "FAILED", "HTTP_429"), (500, "FAILED", "HTTP_500"),
                                                  (400, "FAILED", "HTTP_400")])
def test_adapter_maps_push_service_status(status, expected, code):
    class Resp:
        status_code = status

    class WebPushError(Exception):
        response = Resp()

    def fake(**kw):
        raise WebPushError(f"boom {kw['subscription_info']['endpoint']}")

    out = _sender(fake).send(_target(), {"body": "x"})
    assert out.status == expected and out.error == code
    assert SECRET_ENDPOINT not in repr(out) and PRIVATE not in repr(out)


def test_adapter_treats_other_exceptions_as_a_generic_failure_without_details(caplog):
    def fake(**kw):
        raise ConnectionError(f"cannot reach {kw['subscription_info']['endpoint']}")

    with caplog.at_level(logging.DEBUG):
        out = _sender(fake).send(_target(), {"body": "x"})
    assert out.status == "FAILED" and out.error == "SEND_ERROR"
    assert SECRET_ENDPOINT not in caplog.text and "p256dh-secret" not in caplog.text and PRIVATE not in caplog.text


def test_stub_records_attempts_and_never_touches_the_network():
    from app.integrations.webpush import StubWebPushSender

    t = _target()
    stub = StubWebPushSender(outcomes={t.endpoint: "GONE"})
    out = stub.send(t, {"notification_id": str(uuid.uuid4()), "body": "x"})
    assert out.status == "GONE" and len(stub.sent) == 1 and stub.sent[0].target is t
