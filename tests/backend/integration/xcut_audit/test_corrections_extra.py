"""FR-AUTH-25 — gaps the catalogue does not list (WO-501): corrections with no reason, the work-log trail (ADR-0045),
reassignment independence (ADR-0051).

``test_correction_without_reason_is_400`` states what FR-AUTH-25 and API spec Core v1.26 section 0 ("정정 공통 규칙: 요청 본문에
reason(필수)") require. The endpoint rows of the spec for these four routes list no ``reason``, so the written sources disagree
(QA-D-090). ADR-0182 decision 1 (recommended option A) made ``reason`` required for the four routes; WO-436 implemented it and
removed the strict xfail mark (assertions unchanged).
"""
from __future__ import annotations

import pytest
from harness import err, extras, field_names
from targets import REASON
from targets_extra import EXTRA, NO_REASON_CORRECTIONS

XC = extras("FR-AUTH-25")


def _nr_params():
    out = []
    for method, tpl, mk, body, table, pk in NO_REASON_CORRECTIONS:
        tc = XC.get((method, tpl, "NOREASON"))
        if tc:
            out.append(pytest.param(tc, method, tpl, mk, body, table, pk, id=tc))
    return out


@pytest.mark.trace("FR-AUTH-25")
@pytest.mark.parametrize("tc,method,tpl,mk,body,table,pk", _nr_params())
def test_correction_without_reason_is_400(env, tc, method, tpl, mk, body, table, pk):
    m = mk(env, "FARM_OWNER")
    before = env.snapshot(table, pk, m.pk)
    r = env.call(method, m.path, "FARM_OWNER", dict(body))
    assert r.status_code == 400 and err(r) == "VALIDATION_FAILED", f"{r.status_code} {r.text[:200]}"
    assert "reason" in field_names(r)
    assert env.snapshot(table, pk, m.pk) == before


def _id(tpl_method: str, tpl: str, tag: str) -> str:
    return XC[(tpl_method, tpl, tag)]


def _tags(tag: str):
    return [pytest.param(k[2:] and v, id=v) for k, v in XC.items() if k[2] == tag] or [pytest.param("", marks=pytest.mark.skip(reason="cases not added yet"))]


@pytest.mark.trace("FR-AUTH-25")
@pytest.mark.parametrize("tc", [v for (m, p, t), v in XC.items() if t == "TRAIL"] or ["NO-CASE"])
def test_work_log_correction_keeps_before_after_editor_time_and_reason_in_the_history(env, tc):
    """ADR-0045: a correction before month close writes one ``work_log_history`` row per changed field with before/after,
    editor, timestamp and reason; a correction without a reason writes nothing."""
    x = next(t for t in EXTRA if t.tpl == "/work-logs/{id}")
    for role in ("FARM_OWNER", "FARM_MANAGER"):
        m = x.make(env, role)
        base = {"details": "새 내용", "category": "OTHER"}
        bad = env.call("PATCH", m.path, role, dict(base))
        assert bad.status_code == 400
        assert env.count("work_log_history", "work_log_id = %s", (m.pk,)) == 0
        r = env.call("PATCH", m.path, role, {**base, "change_reason": REASON})
        assert r.status_code == 200, r.text[:300]
        hist = env.rows("SELECT * FROM work_log_history WHERE work_log_id = %s ORDER BY changed_field", (m.pk,))
        assert hist, f"{role}: no work_log_history row"
        fields = {h["changed_field"] for h in hist}
        assert "details" in fields, fields
        for h in hist:
            assert h["change_reason"] == REASON, h
            assert h["changed_by"] is not None and h["changed_at"] is not None, h
            assert h["before_value"] is not None or h["after_value"] is not None
        d = next(h for h in hist if h["changed_field"] == "details")
        assert d["before_value"] == "기존 내용" and d["after_value"] == "새 내용", d
        assert str(d["changed_by"]) == str(env.uid(role))


@pytest.mark.trace("FR-AUTH-25")
@pytest.mark.parametrize("tc", [v for (m, p, t), v in XC.items() if t == "AUTHORSHIP"] or ["NO-CASE"])
def test_reassigning_a_plan_never_changes_the_author_of_logged_work(env, tc):
    """ADR-0051: reassignment touches ``work_plan.assignee_id`` only; a work_log keeps its author either way."""
    x = next(t for t in EXTRA if t.tpl == "/work-plans/{id}/reassign")
    new = str(env.uid("FIELD_WORKER"))
    # a plan WITHOUT logs: reassignment applies
    m = x.make(env, "FARM_OWNER")
    r = env.call("POST", m.path + "/reassign", "FARM_OWNER", {"new_assignee_id": new, "reason": REASON})
    assert r.status_code == 200, r.text[:300]
    assert str(env.one("SELECT assignee_id FROM work_plan WHERE work_plan_id = %s", (m.pk,))["assignee_id"]) == new
    # a plan WITH a logged work_log: the log's author is untouched whatever the answer is
    m2 = x.make(env, "FARM_OWNER")
    log = env.rf.insert("work_log", crop_cycle_id=m2.cycle, work_plan_id=m2.pk, log_date=__import__("datetime").date(2027, 5, 10),
                        created_by=env.uid("FARM_MANAGER"), user_id=env.uid("FARM_MANAGER"))
    before = env.snapshot("work_log", "work_log_id", log["work_log_id"])
    r2 = env.call("POST", m2.path + "/reassign", "FARM_OWNER", {"new_assignee_id": new, "reason": REASON})
    assert r2.status_code in (200, 409), r2.text[:300]
    after = env.snapshot("work_log", "work_log_id", log["work_log_id"])
    assert after["created_by"] == before["created_by"] and after["user_id"] == before["user_id"]
    assert after == before, "reassigning a plan changed a logged work_log"
    assert env.count("work_plan_history", "work_plan_id = %s AND changed_field = 'assignee_id'", (m.pk,)) == 1


@pytest.mark.trace("FR-AUTH-25")
@pytest.mark.parametrize("tc", [v for (m, p, t), v in XC.items() if t == "ADR0056"] or ["NO-CASE"])
def test_first_loss_estimate_needs_no_reason_but_a_later_change_does(env, tc):
    """ADR-0056 (the documented exception to 'reason required'): the manager's FIRST estimate is reason-free and still audited;
    changing an existing amount is a correction and needs the reason."""
    from targets import mk_disaster

    for role in ("FARM_OWNER", "FARM_MANAGER"):
        m = mk_disaster(env, role)
        first = env.call("PATCH", m.path, role, {"estimated_loss_amount": 750000})
        assert first.status_code == 200, first.text[:200]
        a = env.audits("disaster_log", m.pk)
        assert len(a) == 1 and a[0]["before_value"] is not None and a[0]["after_value"] is not None and a[0]["actor_role"] == role
        assert float(a[0]["after_value"]["estimated_loss_amount"]) == 750000.0 and a[0]["before_value"]["estimated_loss_amount"] is None
        no_reason = env.call("PATCH", m.path, role, {"estimated_loss_amount": 800000})
        assert no_reason.status_code == 400 and "reason" in field_names(no_reason), no_reason.text[:200]
        assert len(env.audits("disaster_log", m.pk)) == 1
        ok = env.call("PATCH", m.path, role, {"estimated_loss_amount": 800000, "reason": REASON})
        assert ok.status_code == 200
        last = env.audits("disaster_log", m.pk)[-1]
        assert last["reason"] == REASON and float(last["before_value"]["estimated_loss_amount"]) == 750000.0
