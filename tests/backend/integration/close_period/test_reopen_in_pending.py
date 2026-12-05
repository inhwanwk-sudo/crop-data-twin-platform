"""A waiting reopen request is a source of the unified approval list (ADR-0063, ADR-0178; WO-312).

GET /approvals/pending?type=CLOSE_PERIOD_REOPEN lists requests the caller may approve (CLOSE_PERIOD_REOPEN, not his own).

@trace FR-AUTH-22
"""
from __future__ import annotations

from confirm_tcmark import tc

YM = "2020-01"  # earlier than any month other tests close, so the ordering rule never blocks it


@tc("TC-FR-AUTH-22-01-IT")
def test_a_waiting_reopen_request_is_listed_for_the_owner_but_not_for_the_requester(
    tc, closed_month, req_reopen, get_pending
):
    cp = closed_month(YM)
    assert req_reopen(cp["close_period_id"], role="FARM_MANAGER").status_code == 201
    owner = get_pending({"type": "CLOSE_PERIOD_REOPEN"}, role="FARM_OWNER")
    assert owner.status_code == 200, owner.text
    hit = [i for i in owner.json()["items"] if i["target_id"] == cp["close_period_id"]]
    assert len(hit) == 1 and hit[0]["type"] == "CLOSE_PERIOD_REOPEN"
    # the requester (FARM_MANAGER lacks CLOSE_PERIOD_REOPEN) sees none
    mgr = get_pending({"type": "CLOSE_PERIOD_REOPEN"}, role="FARM_MANAGER")
    assert all(i["target_id"] != cp["close_period_id"] for i in mgr.json()["items"])
