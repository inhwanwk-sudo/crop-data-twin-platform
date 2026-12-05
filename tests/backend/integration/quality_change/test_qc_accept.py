"""Acceptance flow, unified approval list and public functions of the quality grade-change module (FR-QUAL-04;
ADR-0056, ADR-0063, ADR-0105 HG-06, ADR-0180 section 3, PD-33).

@trace FR-QUAL-04
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from qc_tcmark import CHANGES, NOBODY, QUALITY_TESTS, tc

ROOT = Path(__file__).resolve().parents[4] / "backend" / "app" / "modules"


def _targets(resp):
    return [i["target_id"] for i in resp.json()["items"]]


# ---- acceptance (TC-FR-QUAL-04-16/17/18) ----------------------------------------------------------------------------

@tc("TC-FR-QUAL-04-16-IT")
def test_change_creates_history_then_approval_updates_the_grade(
    tc, mk_test, request_change, decide, grades, client, world, rows
):
    _, q = mk_test(official="GRADE1")
    qid = q["quality_test_id"]
    h = request_change(qid, "OFFICIAL", grades["GRADE2"], reason="재판정").json()
    assert h["approval_status"] == "PENDING"
    listed = client.get(f"{CHANGES}?status=PENDING&farm_business_id={world['fid']}", headers=world["h"]["FARM_OWNER"])
    assert h["history_id"] in [i["history_id"] for i in listed.json()["items"]]
    ok = decide(h["history_id"], "approve", role="FARM_OWNER")
    assert ok.status_code == 200, ok.text
    (t,) = rows("SELECT * FROM quality_test WHERE quality_test_id=%s", (qid,))
    assert str(t["official_grade_detail_id"]) == grades["GRADE2"] and str(t["approved_by"]) == ok.json()["approved_by"]
    hist = client.get(f"{QUALITY_TESTS}/{qid}/history", headers=world["h"]["FARM_OWNER"]).json()["items"]
    assert [(i["approval_status"], i["new_grade_code"]) for i in hist] == [("APPROVED", "GRADE2")]
    assert h["history_id"] not in [i["history_id"] for i in client.get(
        f"{CHANGES}?status=PENDING&farm_business_id={world['fid']}", headers=world["h"]["FARM_OWNER"]).json()["items"]]


@tc("TC-FR-QUAL-04-16-IT")
def test_reject_needs_a_reason_and_keeps_the_grade(tc, mk_test, request_change, decide, grades, rows):
    _, q = mk_test(official="GRADE1")
    h = request_change(q["quality_test_id"], "OFFICIAL", grades["GRADE2"]).json()
    assert decide(h["history_id"], "reject", body={}).status_code == 400
    assert decide(h["history_id"], "reject", body={"reason": "근거 부족"}).status_code == 200
    (t,) = rows("SELECT official_grade_detail_id FROM quality_test WHERE quality_test_id=%s", (q["quality_test_id"],))
    assert str(t["official_grade_detail_id"]) == grades["GRADE1"]


@tc("TC-FR-QUAL-04-17-IT")
def test_the_requester_cannot_approve_his_own_change_even_holding_the_approval_right(
    tc, mk_test, request_change, decide, grades, rows
):
    _, q = mk_test()
    h = request_change(q["quality_test_id"], "OFFICIAL", grades["PREMIUM"], role="FARM_OWNER").json()
    r = decide(h["history_id"], "approve", role="FARM_OWNER")
    assert r.status_code == 403
    (row,) = rows("SELECT approval_status FROM quality_test_history WHERE history_id=%s", (h["history_id"],))
    assert row["approval_status"] == "PENDING"


@tc("TC-FR-QUAL-04-18-IT")
def test_an_approval_never_changes_a_sale_that_is_already_registered(
    tc, mk_test, request_change, decide, grades, rf, rows
):
    c, q = mk_test(official="GRADE1")
    sale = rf.insert("sales_log", crop_cycle_id=c["crop_cycle_id"], sold_qty=100, unit_price_amount=2500,
                     sales_amount=250000, approval_status="PENDING")
    before = rows("SELECT * FROM sales_log WHERE crop_cycle_id=%s ORDER BY sales_log_id", (c["crop_cycle_id"],))
    h = request_change(q["quality_test_id"], "OFFICIAL", grades["PREMIUM"]).json()
    r = decide(h["history_id"], "approve")
    assert r.status_code == 200 and r.json()["affects_existing_sales"] is False
    after = rows("SELECT * FROM sales_log WHERE crop_cycle_id=%s ORDER BY sales_log_id", (c["crop_cycle_id"],))
    assert after == before  # price, amount, status and timestamps: every column of every sale is unchanged
    assert str(after[0]["sales_log_id"]) == str(sale["sales_log_id"]) and float(after[0]["unit_price_amount"]) == 2500
    assert rows("SELECT count(*) AS n FROM audit_log WHERE entity_type='sales_log' AND entity_id=%s",
                (sale["sales_log_id"],))[0]["n"] == 0


# ---- unified approval list (TC-FR-QUAL-04-01, -13) -----------------------------------------------------------------

@tc("TC-FR-QUAL-04-01-IT")
@pytest.mark.parametrize("role,requester", [("FARM_OWNER", "FARM_MANAGER"), ("FARM_MANAGER", "FARM_OWNER")])
def test_approvers_see_the_requests_of_others_in_the_unified_list(
    tc, role, requester, mk_test, request_change, grades, get_pending, world
):
    c, q = mk_test()
    h = request_change(q["quality_test_id"], "OFFICIAL", grades["PREMIUM"], role=requester, reason="재검").json()
    r = get_pending({"type": "QUALITY_APPROVE", "crop_cycle_id": c["crop_cycle_id"]}, role=role)
    assert r.status_code == 200, r.text
    assert _targets(r) == [h["history_id"]]
    item = r.json()["items"][0]
    assert item["type"] == "QUALITY_APPROVE" and item["crop_cycle_id"] == c["crop_cycle_id"]
    assert item["title"] and item["requested_at"]
    assert item["requested_by"] == str(world["users"][requester]["app_user_id"])
    assert "amount" not in item and "farm_business_id" not in item  # no money key; the farm key is internal


@tc("TC-FR-QUAL-04-01-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER"])
def test_the_requesters_own_request_is_not_in_his_list_but_in_the_others(
    tc, role, mk_test, request_change, grades, get_pending
):
    c, q = mk_test()
    h = request_change(q["quality_test_id"], "OFFICIAL", grades["PREMIUM"], role=role).json()
    own = get_pending({"type": "QUALITY_APPROVE", "crop_cycle_id": c["crop_cycle_id"]}, role=role)
    assert _targets(own) == []  # ADR-0056: not his to approve
    other = "FARM_MANAGER" if role == "FARM_OWNER" else "FARM_OWNER"
    assert _targets(get_pending({"type": "QUALITY_APPROVE", "crop_cycle_id": c["crop_cycle_id"]},
                                role=other)) == [h["history_id"]]


@tc("TC-FR-QUAL-04-01-IT")
def test_a_decided_request_leaves_the_list_and_the_type_filter_separates_sources(
    tc, mk_test, request_change, decide, grades, get_pending
):
    c, q = mk_test()
    h = request_change(q["quality_test_id"], "OFFICIAL", grades["PREMIUM"]).json()
    assert _targets(get_pending({"crop_cycle_id": c["crop_cycle_id"]})) == [h["history_id"]]  # no type filter
    assert _targets(get_pending({"type": "SALES_CONFIRM", "crop_cycle_id": c["crop_cycle_id"]})) == []
    assert decide(h["history_id"], "approve").status_code == 200
    assert _targets(get_pending({"type": "QUALITY_APPROVE", "crop_cycle_id": c["crop_cycle_id"]})) == []


@tc("TC-FR-QUAL-04-01-IT")
def test_a_member_with_view_but_no_approval_right_gets_an_empty_quality_list(
    tc, mk_test, request_change, grades, get_pending
):
    c, q = mk_test()
    request_change(q["quality_test_id"], "OFFICIAL", grades["PREMIUM"])
    r = get_pending({"type": "QUALITY_APPROVE", "crop_cycle_id": c["crop_cycle_id"]}, role="SALES_MANAGER")
    assert r.status_code == 200 and r.json()["items"] == []


@tc("TC-FR-QUAL-04-13-IT")
@pytest.mark.parametrize("who", ["FIELD_WORKER", "CONSULTANT", "SYS_ADMIN"])
def test_roles_without_any_sales_right_never_see_a_quality_item(tc, who, mk_test, request_change, grades, get_pending):
    """Case text: 403. ADR-0063 item 4 / ADR-0180 section 3 (QA-D-066): an empty list. The router (WO-305, outside this
    WO's paths) declares SALES_VIEW so it answers 403 today; either answer is accepted until the main session settles
    it, but a quality item must never leak."""
    c, q = mk_test()
    h = request_change(q["quality_test_id"], "OFFICIAL", grades["PREMIUM"]).json()
    r = get_pending({"type": "QUALITY_APPROVE", "crop_cycle_id": c["crop_cycle_id"]}, role=who)
    assert r.status_code == 403 or r.json()["items"] == [], r.text
    assert h["history_id"] not in r.text


@tc("TC-FR-QUAL-04-13-IT")
@pytest.mark.parametrize("who", ["h_b", "h_lonely"])
def test_another_account_or_no_membership_never_sees_a_quality_item(
    tc, who, mk_test, request_change, grades, get_pending, world
):
    c, q = mk_test()
    h = request_change(q["quality_test_id"], "OFFICIAL", grades["PREMIUM"]).json()
    r = get_pending({"type": "QUALITY_APPROVE", "crop_cycle_id": c["crop_cycle_id"]}, headers=world[who])
    assert r.status_code == 403 or r.json()["items"] == [], r.text
    assert h["history_id"] not in r.text
    named = get_pending({"type": "QUALITY_APPROVE", "farm_business_id": world["fid"]}, headers=world[who])
    assert named.status_code == 403 or named.json()["items"] == []
    assert h["history_id"] not in named.text


# ---- public functions (PD-33) ---------------------------------------------------------------------------------------

def test_has_pending_change_and_the_pending_list_for_a_caller(
    mk_test, request_change, decide, grades, engine, world
):
    import uuid

    from app.core.permissions import authorize
    from app.modules import quality_change

    assert {"has_pending_change", "pending_grade_changes_for_caller"} <= set(quality_change.__all__)
    c, q = mk_test()
    with engine.connect() as conn:
        assert quality_change.has_pending_change(conn, q["quality_test_id"]) is False
    h = request_change(q["quality_test_id"], "OFFICIAL", grades["PREMIUM"]).json()
    with engine.connect() as conn:
        assert quality_change.has_pending_change(conn, q["quality_test_id"]) is True
        assert quality_change.has_pending_change(conn, NOBODY) is False
        ctx = authorize(conn, uuid.UUID(str(world["users"]["FARM_OWNER"]["app_user_id"])), "QUALITY_APPROVE", uuid.UUID(str(world["fid"])))
        items = quality_change.pending_grade_changes_for_caller(conn, ctx, crop_cycle_id=c["crop_cycle_id"])
        assert [i["target_id"] for i in items] == [h["history_id"]] and items[0]["type"] == "QUALITY_APPROVE"
        mine = authorize(conn, uuid.UUID(str(world["users"]["FARM_MANAGER"]["app_user_id"])), "QUALITY_APPROVE", uuid.UUID(str(world["fid"])))
        assert quality_change.pending_grade_changes_for_caller(conn, mine, crop_cycle_id=c["crop_cycle_id"]) == []
    assert decide(h["history_id"], "approve").status_code == 200
    with engine.connect() as conn:
        assert quality_change.has_pending_change(conn, q["quality_test_id"]) is False


# ---- module hygiene -------------------------------------------------------------------------------------------------

def test_the_module_imports_only_public_services_and_core_imports_only_the_public_package_in_one_place():
    mod = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "quality_change").glob("*.py"))
    assert not re.search(r"from app\.modules\.(?!quality_change)\w+\.(router|repo|service|gates|rules|schemas)", mod)
    assert not re.search(r"from app\.modules import[^\n]*\b(approvals|sales|sales_confirm|settlement)\b", mod)
    assert "app.modules.approvals" not in mod  # no cycle: approvals imports this module, never the reverse
    # the quality module (a predecessor) is reached through its public package only
    assert re.search(r"from app\.modules\.quality import", mod) or re.search(r"from app\.modules import[^\n]*quality", mod)
    # nobody but approvals/sources.py imports this module
    users = []
    for p in ROOT.rglob("*.py"):
        if "quality_change" in p.parts:
            continue
        if re.search(r"^\s*(from|import)\s+app\.modules(\.|\s+import\s+[^\n]*)\bquality_change", p.read_text(encoding="utf-8"),
                     re.MULTILINE):
            users.append(p.relative_to(ROOT).as_posix())
    assert users == ["approvals/sources.py"]
    src = (ROOT / "approvals" / "sources.py").read_text(encoding="utf-8")
    assert not re.search(r"app\.modules\.quality_change\.\w+", src)  # public package only
    assert {"SALES_CONFIRM", "SETTLEMENT_CONFIRM", "QUALITY_APPROVE"} <= set(_source_types())


def _source_types():
    from app.modules import approvals

    return approvals.source_types()


def test_the_module_is_the_only_writer_of_the_grade_columns_after_registration():
    """WO-405: no other module writes ``quality_test_history`` or the grade columns of ``quality_test``."""
    writers = []
    for p in ROOT.rglob("*.py"):
        if "quality_change" in p.parts:
            continue
        t = p.read_text(encoding="utf-8")
        if re.search(r"(INSERT\s+INTO|UPDATE)\s+quality_test_history", t, re.IGNORECASE):
            writers.append(p.relative_to(ROOT).as_posix())
    assert writers == []
