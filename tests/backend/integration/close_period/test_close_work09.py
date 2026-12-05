"""FR-WORK-09 acceptance: a closed work log is refused to the ordinary right with reopen guidance, and open again after
the reopen approval (ADR-0043). Plus the source guards of the module (public service imports only, no physical delete,
money/approval routes on ``IdempotentRoute``).

@trace FR-WORK-09, FR-AUTH-22
"""
from __future__ import annotations

import re
from pathlib import Path

from confirm_tcmark import tc

MODULE = Path(__file__).resolve().parents[4] / "backend" / "app" / "modules" / "close_period"


def _scene(world, rf, admin_log_date="2027-03-10"):
    field = rf.insert("field", farm_business_id=world["fid"])
    cycle = rf.insert("crop_cycle", farm_business_id=world["fid"], field_id=field["field_id"], status="IN_PROGRESS")
    log = rf.insert("work_log", crop_cycle_id=cycle["crop_cycle_id"],
                    user_id=world["users"]["FARM_MANAGER"]["app_user_id"], log_date=admin_log_date, details="원본")
    return cycle, log


@tc("TC-FR-WORK-09-05-IT")
def test_a_closed_work_log_cannot_be_corrected_and_the_message_names_the_reopen_procedure(
    tc, world, rf, client, close_month, rows
):
    _, log = _scene(world, rf)
    assert close_month("2027-03").status_code == 201
    r = client.patch(f"/api/v1/work-logs/{log['work_log_id']}", headers=world["h"]["FARM_MANAGER"],
                     json={"details": "정정", "reason": "오입력"})
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"
    assert "재오픈" in r.json()["message"] and "승인" in r.json()["message"]
    assert rows("SELECT details FROM work_log WHERE work_log_id = %s", (log["work_log_id"],))[0]["details"] == "원본"
    r = client.patch(f"/api/v1/work-logs/{log['work_log_id']}", headers=world["h"]["FARM_OWNER"],
                     json={"details": "정정", "reason": "오입력"})
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"  # the owner has no bypass either


@tc("TC-FR-WORK-09-06-IT")
def test_after_the_reopen_approval_the_correction_is_possible_and_both_are_audited(
    tc, world, rf, client, close_month, req_reopen, reopen, rows, audits
):
    _, log = _scene(world, rf)
    cp = close_month("2027-03").json()
    h = world["h"]["FARM_MANAGER"]
    assert req_reopen(cp["close_period_id"]).status_code == 201
    r = client.patch(f"/api/v1/work-logs/{log['work_log_id']}", headers=h, json={"details": "정정", "reason": "오입력"})
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"  # a request alone opens nothing
    assert reopen(cp["close_period_id"], role="FARM_OWNER").status_code == 200
    r = client.patch(f"/api/v1/work-logs/{log['work_log_id']}", headers=h, json={"details": "정정", "reason": "오입력"})
    assert r.status_code == 200, r.text
    assert rows("SELECT details FROM work_log WHERE work_log_id = %s", (log["work_log_id"],))[0]["details"] == "정정"
    assert len(audits(cp["close_period_id"], "REOPEN")) == 1
    upd = rows("SELECT * FROM audit_log WHERE entity_type = 'work_log' AND entity_id = %s AND action_type = 'UPDATE'",
               (log["work_log_id"],))
    assert len(upd) == 1 and upd[0]["reason"] == "오입력"


# ---- source guards -------------------------------------------------------------------------------------------------

def _sources() -> dict[str, str]:
    found = {p.name: p.read_text(encoding="utf-8") for p in MODULE.glob("*.py")}
    assert {"router.py", "service.py", "__init__.py"} <= set(found), "the close_period module does not exist yet"
    return found


def test_the_module_imports_only_public_functions_of_other_modules():
    for name, src in _sources().items():
        for m in re.finditer(r"^\s*(?:from|import)\s+app\.modules\.(\w+)(?:\.(\w+))?", src, re.MULTILINE):
            mod, sub = m.group(1), m.group(2)
            if mod == "close_period":
                continue
            assert mod in {"auth", "crop_cycle"} and (mod == "auth" or sub is None), (name, m.group(0))
        assert not re.search(r"modules\.\w+\.(router|repo|service|gates)\b", src.replace("modules.close_period.", "")
                             .replace("modules.auth.deps", "")), name


def test_the_module_never_deletes_rows_and_has_no_money_field():
    for name, src in _sources().items():
        assert ".delete(" not in src and not re.search(r"\bDELETE\s+FROM\b", src, re.IGNORECASE), name
        assert not re.search(r"unit_price_amount|paid_amount|net_profit", src), name


def test_the_four_money_approval_routes_are_idempotent_routes_and_trace_the_frs():
    src = _sources()["router.py"]
    assert "IdempotentRoute" in src
    for fr in ("FR-AUTH-20", "FR-AUTH-21", "FR-AUTH-22"):
        assert f"@trace {fr}" in src or re.search(rf"@trace[^\n]*{fr}", src), fr
