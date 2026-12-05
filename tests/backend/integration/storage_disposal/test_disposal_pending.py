"""Unified approval list (``GET /approvals/pending``, source ``STORAGE_APPROVE``), public functions and module guards of
the disposal module (FR-STORE-04; ADR-0056, ADR-0063, ADR-0180 sections 1 and 3, PD-33).

The ``type`` value of the list is the existing ``STORAGE_APPROVE`` of ``approvals.sources.KNOWN_TYPES`` (the spec says
``STORAGE_DISPOSAL``; RESULT-WO-408 records the difference, ``KNOWN_TYPES`` is not changed).

@trace FR-STORE-04
"""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import pytest
from sd_tcmark import tc

ROOT = Path(__file__).resolve().parents[4] / "backend" / "app" / "modules"
STORAGE = {"type": "STORAGE_APPROVE"}


def _targets(resp) -> list[str]:
    return [i["target_id"] for i in resp.json()["items"]]


# ---- TC-FR-STORE-04-01 / 04-20 ---------------------------------------------------------------------------------------

@tc("TC-FR-STORE-04-01-IT", "TC-FR-STORE-04-20-IT")
@pytest.mark.parametrize("role,requester", [("FARM_OWNER", "FIELD_WORKER"), ("FARM_MANAGER", "FIELD_WORKER"),
                                            ("FARM_OWNER", "FARM_MANAGER"), ("FARM_MANAGER", "FARM_OWNER")])
def test_approvers_see_the_pending_disposals_of_others(
    tc, role, requester, scene, mk_lot, mk_disposal, get_pending, world
):
    cycle = scene()
    lot = mk_lot(cycle, 1000)
    d = mk_disposal(lot, 100, role=requester)
    r = get_pending({**STORAGE, "crop_cycle_id": cycle["crop_cycle_id"]}, role=role)
    assert r.status_code == 200, r.text
    assert _targets(r) == [d["inventory_txn_id"]]
    item = r.json()["items"][0]
    # QA-D-082 (WO-414): was ``== "STORAGE_APPROVE"``; the response shows the spec value STORAGE_DISPOSAL (the filter
    # ``type=STORAGE_APPROVE`` below still selects the source)
    assert item["type"] == "STORAGE_DISPOSAL" and item["crop_cycle_id"] == cycle["crop_cycle_id"]
    assert item["title"] and "폐기" in item["title"] and item["requested_at"]
    assert item["requested_by"] == str(world["users"][requester]["app_user_id"])
    assert "amount" not in item and "farm_business_id" not in item  # a quantity, not money


@tc("TC-FR-STORE-04-01-IT", "TC-FR-STORE-04-20-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER"])
def test_the_requesters_own_disposal_is_not_in_his_list_but_in_the_others(
    tc, role, scene, mk_lot, mk_disposal, get_pending
):
    cycle = scene()
    lot = mk_lot(cycle, 1000)
    d = mk_disposal(lot, 100, role=role)
    q = {**STORAGE, "crop_cycle_id": cycle["crop_cycle_id"]}
    assert _targets(get_pending(q, role=role)) == []  # ADR-0056: not his to approve
    other = "FARM_MANAGER" if role == "FARM_OWNER" else "FARM_OWNER"
    assert _targets(get_pending(q, role=other)) == [d["inventory_txn_id"]]


@tc("TC-FR-STORE-04-20-IT")
def test_only_pending_disposals_are_listed_and_decided_ones_leave(
    tc, scene, mk_lot, mk_disposal, decide, get_pending, rf
):
    cycle = scene()
    lot = mk_lot(cycle, 1000)
    a, b, c = (mk_disposal(lot, 10), mk_disposal(lot, 20), mk_disposal(lot, 30))
    # other stock events are never in the list
    rf.insert("inventory_txn", storage_lot_id=lot["storage_lot_id"], txn_type="LOSS", txn_qty=5, txn_date=date(2027, 5, 11))
    q = {**STORAGE, "crop_cycle_id": cycle["crop_cycle_id"]}
    assert sorted(_targets(get_pending(q))) == sorted([a["inventory_txn_id"], b["inventory_txn_id"], c["inventory_txn_id"]])
    assert decide(a["inventory_txn_id"], "approve").status_code == 200
    assert decide(b["inventory_txn_id"], "reject", body={"reason": "x"}).status_code == 200
    assert _targets(get_pending(q)) == [c["inventory_txn_id"]]


@tc("TC-FR-STORE-04-20-IT")
def test_the_oldest_request_comes_first_and_the_list_is_paged(tc, scene, mk_lot, mk_disposal, get_pending):
    cycle = scene()
    lot = mk_lot(cycle, 1000)
    ids = [mk_disposal(lot, 10 + i)["inventory_txn_id"] for i in range(3)]
    q = {**STORAGE, "crop_cycle_id": cycle["crop_cycle_id"]}
    full = get_pending(q).json()
    assert [i["target_id"] for i in full["items"]] == ids and full["total"] == 3
    page = get_pending({**q, "limit": 2, "offset": 1}).json()
    assert [i["target_id"] for i in page["items"]] == ids[1:3] and page["total"] == 3
    assert page["limit"] == 2 and page["offset"] == 1


@tc("TC-FR-STORE-04-20-IT")
def test_the_type_filter_separates_the_sources(tc, scene, mk_lot, mk_disposal, get_pending):
    cycle = scene()
    d = mk_disposal(mk_lot(cycle, 100), 10)
    q = {"crop_cycle_id": cycle["crop_cycle_id"]}
    assert _targets(get_pending({**q, "type": "QUALITY_APPROVE"})) == []
    assert _targets(get_pending({**q, "type": "SALES_CONFIRM"})) == []
    assert _targets(get_pending(q)) == [d["inventory_txn_id"]]  # no filter: every source


@tc("TC-FR-STORE-04-01-IT")
def test_a_disposal_of_a_cancelled_lot_or_of_another_farm_is_not_listed(
    tc, scene, mk_lot, mk_disposal, get_pending, rows, world
):
    cycle = scene()
    lot = mk_lot(cycle, 100)
    mk_disposal(lot, 10)
    rows("UPDATE storage_lot SET cancelled_at = now(), cancel_reason = 't' WHERE storage_lot_id = %s",
         (lot["storage_lot_id"],))
    q = {**STORAGE, "crop_cycle_id": cycle["crop_cycle_id"]}
    assert _targets(get_pending(q)) == []
    other = scene()
    mk_disposal(mk_lot(other, 100), 10)
    assert _targets(get_pending(STORAGE, headers=world["h_b"])) == []  # the owner of farm B sees nothing of farm A


# ---- TC-FR-STORE-04-14 permission ----------------------------------------------------------------------------------

@tc("TC-FR-STORE-04-14-IT")
@pytest.mark.parametrize("role", ["FIELD_WORKER", "CONSULTANT", "SYS_ADMIN"])
def test_roles_without_any_sales_right_get_an_empty_list(tc, role, pending_case, get_pending):
    # WO-413 (ADR-0063 item 4, ADR-0180 section 3, QA-D-066): was ``403 PERMISSION_DENIED`` (+ the same no-leak check)
    _, _, d = pending_case
    r = get_pending(STORAGE, role=role)
    assert r.status_code == 200 and r.json()["items"] == []
    assert d["inventory_txn_id"] not in r.text


@tc("TC-FR-STORE-04-14-IT")
@pytest.mark.parametrize("role", ["SALES_MANAGER", "ACCOUNT_MANAGER"])
def test_roles_with_a_sales_view_but_no_storage_approve_never_see_a_disposal(tc, role, pending_case, get_pending):
    _, _, d = pending_case
    r = get_pending(STORAGE, role=role)
    assert r.status_code == 200 and _targets(r) == []  # an empty list, not another account's or role's item
    assert d["inventory_txn_id"] not in get_pending({}, role=role).text


@tc("TC-FR-STORE-04-14-IT")
def test_another_account_or_no_membership_never_sees_a_disposal(tc, pending_case, get_pending, world):
    _, _, d = pending_case
    for headers in (world["h_b"], world["h_lonely"]):
        r = get_pending(STORAGE, headers=headers)
        assert (r.status_code == 403) or (r.status_code == 200 and d["inventory_txn_id"] not in r.text)
    assert get_pending({**STORAGE, "farm_business_id": str(world["fid_b"])}).status_code == 403


# ---- public functions (PD-33) --------------------------------------------------------------------------------------

def test_public_functions_request_then_decide_in_the_callers_transaction(
    scene, mk_lot, engine, ctx_of, balance, rows, txn_rows
):
    from decimal import Decimal

    from app.modules.storage_disposal import (
        apply_disposal_decision,
        record_disposal_request,
    )

    lot = mk_lot(scene(), 100)
    n = len(txn_rows(lot["storage_lot_id"]))
    with engine.connect() as conn:
        row = record_disposal_request(conn, ctx_of("FARM_MANAGER"), lot["storage_lot_id"], Decimal("25.5"),
                                      date(2027, 5, 11), "공개 함수 점검")
        assert row["txn_type"] == "DISPOSAL" and row["approval_status"] == "PENDING" and row["txn_qty"] == 25.5
        assert balance(lot["storage_lot_id"]) == 100  # nothing is visible (and nothing committed) outside the transaction
        done = apply_disposal_decision(conn, ctx_of("FARM_OWNER"), row["inventory_txn_id"], True, None)
        assert done["approval_status"] == "APPROVED" and done["balance_qty"] == 74.5
        with pytest.raises(Exception) as own:  # the requester decides his own request: 403
            second = record_disposal_request(conn, ctx_of("FARM_OWNER"), lot["storage_lot_id"], 1, date(2027, 5, 12), "x")
            apply_disposal_decision(conn, ctx_of("FARM_OWNER"), second["inventory_txn_id"], True, None)
        assert getattr(own.value, "error_code", "") == "PERMISSION_DENIED"
        conn.rollback()
    assert len(txn_rows(lot["storage_lot_id"])) == n  # rolled back with the caller's transaction


def test_public_pending_function_leaves_out_the_callers_own_requests(scene, mk_lot, mk_disposal, engine, ctx_of):
    from app.modules.storage_disposal import pending_disposals_for_caller

    cycle = scene()
    lot = mk_lot(cycle, 1000)
    mine = mk_disposal(lot, 10, role="FARM_MANAGER")
    theirs = mk_disposal(lot, 20, role="FIELD_WORKER")
    with engine.connect() as conn:
        got = [i["target_id"] for i in pending_disposals_for_caller(conn, ctx_of("FARM_MANAGER"),
                                                                    crop_cycle_id=cycle["crop_cycle_id"])]
    assert got == [theirs["inventory_txn_id"]] and mine["inventory_txn_id"] not in got


# ---- guards ----------------------------------------------------------------------------------------------------------

def test_approvals_source_is_registered_and_only_sources_py_imports_the_package():
    from app.modules import approvals

    assert "STORAGE_APPROVE" in approvals.source_types()
    root = ROOT / "approvals"
    hits = [p.name for p in root.glob("*.py")
            if re.search(r"^\s*(from|import)\s+app\.modules[.\s][^\n]*\bstorage_disposal", p.read_text(encoding="utf-8"),
                         re.MULTILINE)]
    assert hits == ["sources.py"]
    sources = (root / "sources.py").read_text(encoding="utf-8")
    assert not re.search(r"app\.modules\.storage_disposal\.\w+", sources)  # public package only (PD-33)


def test_the_module_imports_only_public_packages_of_other_modules():
    own = ROOT / "storage_disposal"
    text = "\n".join(p.read_text(encoding="utf-8") for p in own.glob("*.py"))
    # never a router / service / gates / rules / schemas / repo of ANOTHER module (PD-33)
    assert not re.search(
        r"from app\.modules\.(?!storage_disposal)\w+\.(router|repo|service|gates|rules|schemas|ledger|owner_check|photos)",
        text,
    )
    # predecessors only; no later module
    assert not re.search(r"app\.modules\.(sales_lot|lot_sales|ai_advice|pest|growth)\b", text)


def test_the_disposal_module_is_the_only_one_writing_the_disposal_approval():
    """``approval_status`` of ``inventory_txn`` is written only here (the storage module of WO-407 never updates a row)."""
    for p in (ROOT / "storage").glob("*.py"):
        assert not re.search(r"UPDATE\s+inventory_txn", p.read_text(encoding="utf-8"), re.IGNORECASE), p.name


def test_importing_the_module_registers_the_stock_evidence_owner_check():
    import importlib

    import app.modules.storage_disposal as sd
    from app.modules.disaster import owner_check as oc

    oc._target_checks.pop("inventory_txn", None)
    importlib.reload(sd)
    assert "inventory_txn" in oc._target_checks  # a second reload is a no-op, not a ValueError
    importlib.reload(sd)
    assert "inventory_txn" in oc._target_checks
