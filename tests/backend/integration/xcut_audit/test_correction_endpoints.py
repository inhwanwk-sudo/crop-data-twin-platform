"""FR-AUTH-25 — every catalogued correction / cancellation endpoint (WO-501): HAPPY, VALID, AUDIT, STATE, CLOSED, PERM.

One test function per case TYPE, parametrised over the TC-IDs that ``docs/traceability/test_cases.csv`` lists for it (the id
is in the test name, ``@pytest.mark.trace`` carries it). The catalogue wording of the preconditions has a placeholder typo
("권한 권한()"), so the allowed / denied roles come from the permission seed (Permission map v1.12), not from the text.

Oracles (never invented here): API spec Core v1.26 section 0 (reason required, ``audit_log`` before/after, 409
INVALID_STATE_TRANSITION, 409 CLOSED_PERIOD with reopen guidance), ADR-0019 (no physical delete), ADR-0054 (correction
patterns), ADR-0057 (D is a cancel), ADR-0178 section 1 (closing is judged before the state), ADR-0058/0059 (idempotency).
"""
from __future__ import annotations

import pytest
from harness import (
    allowed_roles,
    be_case_ids,
    catalog,
    denied_roles,
    err,
    extras,
    field_names,
    jbody,
)
from targets import REASON, TARGETS, Target, full_path
from targets_extra import EXTRA

CAT = catalog("FR-AUTH-25")
XC = extras("FR-AUTH-25")
ALL = TARGETS + EXTRA


def roles_of(env, t: Target) -> list[str]:
    return list(t.roles) if t.roles else allowed_roles(env, t.perm)


# Violations found by this sweep are listed here as strict xfail (defect id + release condition). WO-436 fixed the last two
# (QA-D-093, ADR-0182 decision 2), so the list is empty; the first failing run stays in reports/junit-first-WO-501.xml and
# reports/junit-first-WO-436.xml (``--runxfail``).
KNOWN_DEFECTS: dict[tuple[str, str, str], str] = {}


def _cases(kind: str) -> list[pytest.param]:
    """Catalogue cases of the type, then the WO-501 addition cases of the same tag (other endpoints / other aspects)."""
    out = []
    for t in TARGETS:
        tc = CAT.get((t.method, t.tpl), {}).get(kind)
        if tc:
            out.append(pytest.param(tc, t, id=tc))
    for t in ALL:
        tc = XC.get((t.method, t.tpl, kind))
        if tc and kind in t.tags:
            why = KNOWN_DEFECTS.get((t.method, t.tpl, kind))
            out.append(pytest.param(tc, t, id=tc, marks=pytest.mark.xfail(strict=True, reason=why) if why else ()))
    return out


def _mark(kind: str):
    def deco(fn):
        params = _cases(kind)
        fn = pytest.mark.parametrize("tc,t", params)(fn)
        ids = [p.values[0] for p in params]
        return pytest.mark.trace("FR-AUTH-25", *ids)(fn)

    return deco


def _call(env, t: Target, m, role: str, body, **kw):
    if t.token is not None and isinstance(body, dict):  # the lock value the API itself hands out for money records
        body = {**body, "expected_updated_at": t.token(env, m, "FARM_OWNER")}
    return env.call(t.method, full_path(t, m), role, body, idem=t.idem, **kw)


def _snap(env, t: Target, m):
    if not t.needs_row:
        return env.rows("SELECT to_jsonb(c) AS j FROM cost_log c WHERE allocation_group_id = %s ORDER BY cost_log_id", (m.pk,))
    return env.snapshot(t.table, t.pk_col, m.pk)


def _audit_rows(env, t: Target, m):
    return [a for a in env.audits(t.entity, m.pk)]


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return v


def test_catalog_binding():
    """Both ways: every BE case of FR-AUTH-05 / FR-AUTH-25 (the 94 of the catalogue + the WO-501 additions) is owned by a test
    of this WO, and every catalogue endpoint row of ``targets.py`` exists in the catalogue (and the other way round)."""
    import re
    from pathlib import Path

    here = Path(__file__).parent
    qa = here.parents[2] / "qa"
    text = "".join(p.read_text(encoding="utf-8") for p in [*here.glob("*.py"), qa / "test_w5_calc_unit.py"])
    literal = set(re.findall(r"TC-FR-AUTH-(?:05|25)-\d+\([A-Z]+\)", text))
    bound = {tc for t in TARGETS for tc in CAT.get((t.method, t.tpl), {}).values()} | set(XC.values())
    ids = be_case_ids("FR-AUTH-25", "FR-AUTH-05")
    assert {(t.method, t.tpl) for t in TARGETS} == {k for k in CAT if k[0]}, "targets.py and the catalogue differ"
    assert len(TARGETS) == 23
    orphans = [i for i in ids if i not in bound and i not in literal]
    assert not orphans, f"cases without a test: {orphans[:10]} ({len(orphans)})"
    last_original = {"05": 4, "25": 94}  # the catalogue of 2026-12-04 ended at AUTH-05-04 and AUTH-25-94
    original = [i for i in ids if int(re.search(r"AUTH-(\d\d)-(\d+)\(", i).group(2)) <= last_original[
        re.search(r"AUTH-(\d\d)-", i).group(1)]]
    assert len(original) == 94, len(original)


# ---- HAPPY -----------------------------------------------------------------------------------------------------------

@_mark("HAPPY")
def test_happy_every_permitted_role_corrects_or_cancels_and_the_row_stays(env, tc, t: Target):
    roles = roles_of(env, t)
    assert roles, f"seed grants {t.perm} to nobody"
    before_rows = env.count(t.table)
    for role in roles:
        m = t.make(env, role)
        r = _call(env, t, m, role, t.body(m))
        assert r.status_code in (200, 201), f"{role}: {r.status_code} {r.text[:300]}"
        if t.kind == "PATCH":
            col, _old, new = t.changed
            got = env.one(f"SELECT {col} AS v FROM {t.table} WHERE {t.pk_col} = %s", (m.pk,))["v"]
            assert str(got) == str(new) or _num(got) == _num(new), f"{role}: {col} {got!r} != {new!r}"
        else:
            assert t.terminal(env, m), f"{role}: row is not in its end state"
        assert _snap(env, t, m), f"{role}: the row is gone (physical delete)"
    # rows are never deleted: the table kept every row it had plus the ones created above (cost groups add 2 rows each)
    assert env.count(t.table) >= before_rows + len(roles)


# ---- VALID -----------------------------------------------------------------------------------------------------------

BAD_REASONS = [("missing", None), ("empty", ""), ("blank", "   "), ("number", 123), ("null", "__null__")]


@_mark("VALID")
def test_valid_missing_or_malformed_reason_is_400_with_field_errors_and_nothing_changes(env, tc, t: Target):
    m = t.make(env, "FARM_OWNER")
    base = dict(t.body(m))
    before = _snap(env, t, m)
    audits = len(_audit_rows(env, t, m))
    allowed = roles_of(env, t)
    role = "FARM_OWNER" if "FARM_OWNER" in allowed else allowed[0]
    for label, bad in BAD_REASONS:
        body = dict(base)
        if bad is None:
            body.pop(t.reason_field, None)
        else:
            body[t.reason_field] = None if bad == "__null__" else bad
        r = _call(env, t, m, role, body)
        assert r.status_code == 400, f"reason {label}: {r.status_code} {r.text[:200]}"
        assert err(r) == "VALIDATION_FAILED", f"reason {label}: {err(r)}"
        assert t.reason_field in field_names(r) or "reason" in field_names(r), f"reason {label}: field_errors {jbody(r)}"
    if t.kind == "PATCH":  # a format violation of the corrected field (never reaches the data)
        for body in (t.format_violations or PATCH_FORMAT_VIOLATIONS[t.n]):
            r = _call(env, t, m, role, {**body, t.reason_field: REASON})
            assert r.status_code == 400 and err(r) == "VALIDATION_FAILED", f"{body}: {r.status_code} {r.text[:200]}"
            assert field_names(r), f"{body}: no field_errors"
    assert _snap(env, t, m) == before, "data changed by a rejected request"
    assert len(_audit_rows(env, t, m)) == audits, "audit rows written by a rejected request"


PATCH_FORMAT_VIOLATIONS: dict[int, list[dict]] = {
    1: [{"end_date": "not-a-date"}, {"damaged_area_m2": "abc"}, {"crop_cycle_id": "2027-A-B-C-D-0001"}],
    2: [{"plant_height_cm": "abc"}, {"observed_date": "not-a-date"}, {"crop_cycle_id": "2027-A-B-C-D-0001"}],
    3: [{"market_price": -1}, {"risk_level": "EXTREME"}, {"note": ""}],
    4: [{"damaged_area_m2": "abc"}, {"occurred_date": "not-a-date"}, {"crop_cycle_id": "2027-A-B-C-D-0001"}],
    5: [{"moisture_percent": "abc"}, {"test_date": "not-a-date"}, {"crop_cycle_id": "2027-A-B-C-D-0001"}],
    6: [{"location": 123}, {"initial_qty": 5}, {"crop_cycle_id": "2027-A-B-C-D-0001"}],
}


# ---- AUDIT -----------------------------------------------------------------------------------------------------------

@_mark("AUDIT")
def test_audit_row_has_actor_role_reason_and_before_after(env, tc, t: Target):
    for role in roles_of(env, t):
        m = t.make(env, role)
        base = len(_audit_rows(env, t, m))  # a row created through the API may already carry its CREATE audit row
        # without a reason: 400 and no audit row
        body = dict(t.body(m))
        body.pop(t.reason_field)
        assert _call(env, t, m, role, body).status_code == 400
        assert len(_audit_rows(env, t, m)) == base, f"{role}: audit row for a rejected request"
        r = _call(env, t, m, role, t.body(m))
        assert r.status_code in (200, 201), f"{role}: {r.status_code} {r.text[:200]}"
        rows = _audit_rows(env, t, m)
        assert len(rows) > base, f"{role}: no new audit_log row"
        a = rows[-1]
        assert a["action_type"] in t.actions, (role, a["action_type"])
        assert a["entity_type"] == t.entity
        assert str(a["performed_by"]) == str(env.uid(role)), f"{role}: actor"
        assert a["actor_role"] == role, f"{role}: actor_role {a['actor_role']!r}"
        assert a["reason"] == REASON, f"{role}: reason {a['reason']!r}"
        assert a["before_value"] is not None and a["after_value"] is not None, f"{role}: before/after missing"
        assert a["before_value"] != a["after_value"], f"{role}: before == after"
        assert a["performed_at"] is not None
        if t.kind == "PATCH":
            col, old, new = t.changed
            bv, av = a["before_value"].get(col), a["after_value"].get(col)
            assert (_num(bv) == _num(old)) and (_num(av) == _num(new)), f"{role}: {col} before {bv!r} after {av!r}"


# ---- STATE -----------------------------------------------------------------------------------------------------------

@_mark("STATE")
def test_state_second_call_is_409_invalid_transition_and_double_processing_is_zero(env, tc, t: Target):
    role = "FARM_OWNER" if "FARM_OWNER" in roles_of(env, t) else roles_of(env, t)[0]
    m = t.make(env, role)
    k = "w5-replay-" + __import__("uuid").uuid4().hex
    first = _call(env, t, m, role, t.body(m), idem_key=k) if t.idem else _call(env, t, m, role, t.body(m))
    assert first.status_code in (200, 201), first.text[:200]
    after_first = _snap(env, t, m)
    audits = len(_audit_rows(env, t, m))
    assert audits >= 1
    import route_lint as L

    if t.idem and (t.method, L.norm("/api/v1" + t.tpl)) in L.IDEMPOTENT_ROUTES:
        # the SAME key again is a replay of the first answer: no second effect, no second audit row (ADR-0058). Routes the
        # spec does not list in 0.5.3 (e.g. POST /payments/{id}/cancel) ignore the key: the state check answers 409 instead.
        replay = _call(env, t, m, role, t.body(m), idem_key=k)
        assert replay.status_code == first.status_code and replay.json() == first.json(), replay.text[:200]
        assert _snap(env, t, m) == after_first and len(_audit_rows(env, t, m)) == audits
    for _ in range(2):  # a fresh Idempotency-Key each time: the state, not the replay store, must refuse
        again = _call(env, t, m, role, t.body(m))
        assert again.status_code == 409, f"{again.status_code} {again.text[:200]}"
        assert err(again) == "INVALID_STATE_TRANSITION", err(again)
    assert _snap(env, t, m) == after_first, "state/data changed by the repeated call"
    assert len(_audit_rows(env, t, m)) == audits, "the repeated call added audit rows"


# ---- CLOSED (-21 and the sweep over every record that belongs to a month or a season) --------------------------------

def _lock(env, t: Target, m):
    return env.lock_month(m.month) if m.lock == "month" else None


@_mark("CLOSED")
def test_closed_month_is_409_closed_period_with_reopen_guidance_then_allowed_after_reopen(
    env, close_month, req_reopen, reopen, tc, t: Target
):
    m = t.make(env, "FARM_OWNER")
    if m.lock == "season":  # a season lock is a row of close_period; the reopen flow is covered by TC-FR-AUTH-25-92
        env.rf.insert("close_period", farm_business_id=env.fid, close_type="SEASON_CLOSE", crop_cycle_id=m.cycle,
                      is_active=True)
        cp = None
    else:
        r0 = close_month(m.month)
        assert r0.status_code == 201, r0.text[:300]
        cp = r0.json()["close_period_id"]
    before = _snap(env, t, m)
    audits = len(_audit_rows(env, t, m))
    r = _call(env, t, m, "FARM_OWNER", t.body(m))
    assert r.status_code == 409 and err(r) == "CLOSED_PERIOD", f"{r.status_code} {r.text[:300]}"
    assert "재오픈" in jbody(r).get("message", ""), "no reopen guidance"
    assert _snap(env, t, m) == before and len(_audit_rows(env, t, m)) == audits
    if cp is None:
        return
    rq = req_reopen(cp, role="FARM_MANAGER")
    assert rq.status_code in (200, 201), rq.text[:300]
    ok = reopen(cp, role="FARM_OWNER")  # approver is not the requester
    assert ok.status_code in (200, 201), ok.text[:300]
    again = _call(env, t, m, "FARM_OWNER", t.body(m))
    assert again.status_code in (200, 201), f"after reopen: {again.status_code} {again.text[:300]}"


# ---- PERM ------------------------------------------------------------------------------------------------------------

@_mark("PERM")
def test_perm_denied_roles_other_farm_and_no_token_leave_data_untouched(env, tc, t: Target):
    m = t.make(env, "FARM_OWNER")
    before = _snap(env, t, m)
    audits = len(_audit_rows(env, t, m))
    for role in denied_roles(env, t.perm):
        r = _call(env, t, m, role, t.body(m))
        assert r.status_code == 403 and err(r) == "PERMISSION_DENIED", f"{role}: {r.status_code} {r.text[:200]}"
    if not t.global_resource:  # master data (crops, varieties) belongs to no farm: CODE_MASTER_MANAGE is account-agnostic
        other = env.call(t.method, full_path(t, m), None, t.body(m), idem=t.idem, headers=env.world["h_b"])
        assert other.status_code in (403, 404), f"other farm: {other.status_code} {other.text[:200]}"
    none = env.call(t.method, full_path(t, m), None, t.body(m), idem=t.idem, headers={})
    assert none.status_code == 401, f"no token: {none.status_code}"
    assert _snap(env, t, m) == before and len(_audit_rows(env, t, m)) == audits


# ---- PATCH on a cancelled row (WO-501 addition, tag PATCH_CANCELLED) ------------------------------------------------------

@_mark("PATCH_CANCELLED")
def test_patch_of_a_cancelled_record_is_409_and_changes_nothing(env, tc, t: Target):
    m = t.make(env, "FARM_OWNER")
    t.cancelled_state(env, m)
    before = _snap(env, t, m)
    audits = len(_audit_rows(env, t, m))
    r = _call(env, t, m, "FARM_OWNER", t.body(m))
    assert r.status_code == 409 and err(r) == "INVALID_STATE_TRANSITION", f"{r.status_code} {r.text[:300]}"
    assert _snap(env, t, m) == before and len(_audit_rows(env, t, m)) == audits


# ---- FIELD_WORKER: own records only (API spec Core v1.26 section 0, WO-501 addition, tag FW_OWN) --------------------------

@_mark("FW_OWN")
def test_a_field_worker_can_not_correct_or_cancel_someone_elses_record(env, tc, t: Target):
    m = t.make(env, "FARM_OWNER")  # created by the owner, never by the worker
    before = _snap(env, t, m)
    audits = len(_audit_rows(env, t, m))
    r = _call(env, t, m, "FIELD_WORKER", t.body(m))
    assert r.status_code == 403 and err(r) == "PERMISSION_DENIED", f"{r.status_code} {r.text[:200]}"
    assert _snap(env, t, m) == before and len(_audit_rows(env, t, m)) == audits
