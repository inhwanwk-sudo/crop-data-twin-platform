"""GET/PATCH /ai-responses, review history, feedback and the approval list source (FR-PEST-02, FR-PEST-03; WO-403)."""
from __future__ import annotations

import pytest
from pest_ai_tcmark import (
    AI,
    DENIED_REVIEW,
    DENIED_VIEW,
    DOSE_REPLY,
    NOBODY,
    REVIEW_ROLES,
    SOURCE_REF,
    VIEW_ROLES,
    field_errors,
    tc,
)

STATUSES = ("DRAFT", "OFFICIAL_SOURCE_REQUIRED", "LOCAL_CENTER_REVIEW_REQUIRED", "REVIEWED")


def _row(rows, response_id):
    return rows("SELECT * FROM ai_response_log WHERE response_id = %s", (response_id,))[0]


def _audit(rows, response_log_id):
    return rows("""SELECT * FROM audit_log WHERE entity_type = 'ai_response_log' AND entity_id = %s
                    ORDER BY performed_at, audit_log_id""", (response_log_id,))


def _ok_review(review, response_id, to="REVIEWED", role="FARM_MANAGER", **extra):
    body = {"review_status": to, "reason": "공식 자료로 확인", **extra}
    if to == "REVIEWED" and "source_ref" not in extra:
        body["source_ref"] = SOURCE_REF
    r = review(response_id, body, role=role)
    assert r.status_code == 200, r.text
    return r.json()


# ---- GET /ai-responses/{id} (TC-FR-PEST-02-01/04/08, TC-FR-PEST-03-01/05) ---------------------------------------

@pytest.mark.parametrize("role", VIEW_ROLES)
@tc("TC-FR-PEST-02-01-IT", "TC-FR-PEST-03-01-IT")
def test_get_ai_response_by_roles_with_pest_disease_view(tc, role, advice, get_ai, assign, world, mk_cycle, mk_log, ask, llm):
    cycle = mk_cycle()
    assign(cycle, world["users"]["FIELD_WORKER"])
    log = mk_log(cycle)
    made = ask(log["pest_log_id"]).json()
    r = get_ai(made["response_id"], role=role)
    assert r.status_code == 200, r.text
    body = r.json()
    for key in ("response_id", "response_text", "advice", "confidence_level", "review_status", "status_tags",
                "disclaimer", "is_reference_only", "pest_log_id", "crop_cycle_id", "updated_at"):
        assert key in body, key
    assert body["response_id"] == made["response_id"]
    assert body["review_status"] == "DRAFT"
    assert body["is_reference_only"] is True


@pytest.mark.parametrize("role", DENIED_VIEW)
@tc("TC-FR-PEST-02-04-IT", "TC-FR-PEST-03-05-IT")
def test_roles_without_view_are_403(tc, role, advice, get_ai):
    body, _, _ = advice()
    assert get_ai(body["response_id"], role=role).status_code == 403


@tc("TC-FR-PEST-02-04-IT", "TC-FR-PEST-03-05-IT")
def test_other_farm_unassigned_worker_unknown_and_malformed_ids(tc, advice, get_ai, world):
    body, _, _ = advice()
    rid = body["response_id"]
    assert get_ai(rid, headers=world["h_b"]).status_code == 403
    assert get_ai(rid, headers=world["h_fw2"]).status_code == 403  # not assigned to the cycle
    assert get_ai(rid, role="FIELD_WORKER").status_code == 403  # a member, but not assigned either
    assert get_ai(NOBODY).status_code == 403
    assert get_ai("nope").status_code == 404
    assert get_ai(rid, headers={}).status_code == 401


def test_field_worker_has_no_cost_or_token_keys_in_the_response(advice, get_ai, assign, world):
    body, _log, cycle = advice()
    assign(cycle, world["users"]["FIELD_WORKER"])
    r = get_ai(body["response_id"], role="FIELD_WORKER")
    assert r.status_code == 200
    blob = str(r.json()).lower()
    for word in ("cost", "token", "model_id", "prompt_text", "api_key"):
        assert word not in blob


# ---- TC-FR-PEST-02-08 / TC-FR-PEST-03-09: disclaimer, unreviewed values -----------------------------------------

@tc("TC-FR-PEST-02-08-IT")
def test_get_shows_reference_only_confidence_status_and_disclaimer(tc, advice, get_ai):
    body, _, _ = advice()
    got = get_ai(body["response_id"]).json()
    assert got["confidence_level"] == "B"
    assert got["review_status"] == "DRAFT"
    assert "참고용" in got["disclaimer"] and "확정" in got["disclaimer"]
    assert got["is_reference_only"] is True
    assert got["disclaimer"] == body["disclaimer"]


@pytest.mark.parametrize("status", ["DRAFT", "OFFICIAL_SOURCE_REQUIRED", "LOCAL_CENTER_REVIEW_REQUIRED"])
@tc("TC-FR-PEST-03-09-IT")
def test_values_are_not_confirmed_until_reviewed(tc, status, advice, get_ai, rows):
    body, _, _ = advice(reply=DOSE_REPLY)
    rows("UPDATE ai_response_log SET review_status = %s WHERE response_id = %s", (status, body["response_id"]))
    got = get_ai(body["response_id"]).json()
    assert got["review_status"] == status
    assert got["status_tags"] and all(t["is_confirmed_value"] is False for t in got["status_tags"])
    assert all("미검토" in t["label"] for t in got["status_tags"])


@tc("TC-FR-PEST-03-09-IT", "TC-FR-PEST-03-10-IT")
def test_values_become_confirmed_only_after_a_review_with_a_source(tc, advice, get_ai, review):
    body, _, _ = advice(reply=DOSE_REPLY)
    assert body["review_status"] == "OFFICIAL_SOURCE_REQUIRED"
    _ok_review(review, body["response_id"])
    got = get_ai(body["response_id"]).json()
    assert got["review_status"] == "REVIEWED"
    assert got["status_tags"] and all(t["is_confirmed_value"] is True for t in got["status_tags"])
    assert got["review_source"]["institution"] == SOURCE_REF["institution"]


@tc("TC-FR-PEST-03-09-IT")
def test_leaving_reviewed_makes_the_values_unconfirmed_again_and_clears_the_source(tc, advice, get_ai, review, rows):
    body, _, _ = advice(reply=DOSE_REPLY)
    _ok_review(review, body["response_id"])
    _ok_review(review, body["response_id"], to="LOCAL_CENTER_REVIEW_REQUIRED", reason="재확인 필요")
    got = get_ai(body["response_id"]).json()
    assert all(t["is_confirmed_value"] is False for t in got["status_tags"])
    assert got.get("review_source") is None
    assert "review_source" not in (_row(rows, body["response_id"])["referenced_entities"] or {})


# ---- PATCH /ai-responses/{id}/review ----------------------------------------------------------------------------

@pytest.mark.parametrize("role", REVIEW_ROLES)
@tc("TC-FR-PEST-03-02-IT", "TC-FR-PEST-03-10-IT")
def test_review_by_roles_with_pest_disease_approve(tc, role, advice, review, rows, world):
    body, _, _ = advice(role="FARM_OWNER" if role == "FARM_MANAGER" else "FARM_MANAGER")
    out = _ok_review(review, body["response_id"], role=role)
    assert out["review_status"] == "REVIEWED"
    row = _row(rows, body["response_id"])
    assert row["review_status"] == "REVIEWED"
    assert row["referenced_entities"]["review_source"] == SOURCE_REF
    assert str(row["updated_by"]) == str(world["users"][role]["app_user_id"])


@pytest.mark.parametrize("role", DENIED_REVIEW)
@tc("TC-FR-PEST-03-10-IT")
def test_roles_without_pest_disease_approve_are_403_and_nothing_changes(tc, role, advice, review, rows):
    body, _, _ = advice()
    r = review(body["response_id"], {"review_status": "REVIEWED", "reason": "x", "source_ref": SOURCE_REF}, role=role)
    assert r.status_code == 403
    assert _row(rows, body["response_id"])["review_status"] == "DRAFT"
    assert [a for a in _audit(rows, _row(rows, body["response_id"])["response_log_id"]) if a["action_type"] == "REVIEW"] == []


def test_other_farm_owner_and_unknown_ids_are_403_or_404(advice, review, world):
    body, _, _ = advice()
    ok = {"review_status": "REVIEWED", "reason": "x", "source_ref": SOURCE_REF}
    assert review(body["response_id"], ok, headers=world["h_b"]).status_code == 403
    assert review(NOBODY, ok).status_code == 403
    assert review("nope", ok).status_code == 404


# ---- TC-FR-PEST-02-10: the requester cannot review ----------------------------------------------------------------

@pytest.mark.parametrize("requester", ["FARM_OWNER", "FARM_MANAGER"])
@tc("TC-FR-PEST-02-10-IT", "TC-FR-PEST-03-10-IT")
def test_the_requester_cannot_review_the_same_advice_but_another_permitted_user_can(tc, requester, advice, review, rows):
    body, _, _ = advice(role=requester)
    payload = {"review_status": "REVIEWED", "reason": "확인", "source_ref": SOURCE_REF}
    own = review(body["response_id"], payload, role=requester)
    assert own.status_code == 403
    assert _row(rows, body["response_id"])["review_status"] == "DRAFT"  # nothing changed
    other = "FARM_MANAGER" if requester == "FARM_OWNER" else "FARM_OWNER"
    assert review(body["response_id"], payload, role=other).status_code == 200


def test_requester_check_is_by_user_not_by_role(advice, review, world):
    body, _, _ = advice(role="FARM_MANAGER")
    payload = {"review_status": "REVIEWED", "reason": "확인", "source_ref": SOURCE_REF}
    assert review(body["response_id"], payload, headers=world["h_fm2"]).status_code == 200  # another manager


# ---- TC-FR-PEST-03-03: validation -------------------------------------------------------------------------------

@pytest.mark.parametrize("body", [
    {"reason": "x", "source_ref": SOURCE_REF},
    {"review_status": "REVIEWED", "source_ref": SOURCE_REF},
    {"review_status": "REVIEWED", "reason": "", "source_ref": SOURCE_REF},
    {"review_status": "REVIEWED", "reason": "   ", "source_ref": SOURCE_REF},
    {"review_status": "REVIEWED", "reason": 5, "source_ref": SOURCE_REF},
    {"review_status": "DRAFT", "reason": "x"},
    {"review_status": "reviewed", "reason": "x", "source_ref": SOURCE_REF},
    {"review_status": "NOPE", "reason": "x"},
    {"review_status": None, "reason": "x"},
    {"review_status": "REVIEWED", "reason": "x"},
    {"review_status": "REVIEWED", "reason": "x", "source_ref": {}},
    {"review_status": "REVIEWED", "reason": "x", "source_ref": {"institution": "a", "document_name": "b"}},
    {"review_status": "REVIEWED", "reason": "x", "source_ref": {**SOURCE_REF, "institution": ""}},
    {"review_status": "REVIEWED", "reason": "x", "source_ref": {**SOURCE_REF, "document_name": " "}},
    {"review_status": "REVIEWED", "reason": "x", "source_ref": {**SOURCE_REF, "confirmed_date": "13/40/2026"}},
    {"review_status": "REVIEWED", "reason": "x", "source_ref": {**SOURCE_REF, "confirmed_date": "2999-01-01"}},
    {"review_status": "REVIEWED", "reason": "x", "source_ref": {**SOURCE_REF, "extra": "y"}},
    {"review_status": "REVIEWED", "reason": "x", "source_ref": "text"},
    {"review_status": "OFFICIAL_SOURCE_REQUIRED", "reason": "x", "source_ref": SOURCE_REF},
    {"review_status": "REVIEWED", "reason": "x", "source_ref": SOURCE_REF, "unknown_key": 1},
    {"review_status": "REVIEWED", "reason": "x", "source_ref": SOURCE_REF, "expected_updated_at": "yesterday"},
])
@tc("TC-FR-PEST-03-03-IT")
def test_review_validation_is_400_and_changes_nothing(tc, body, advice, review, rows):
    made, _, _ = advice()
    before = _row(rows, made["response_id"])
    r = review(made["response_id"], body)
    assert r.status_code == 400, r.text
    assert r.json()["error_code"] == "VALIDATION_FAILED"
    assert field_errors(r)
    after = _row(rows, made["response_id"])
    assert (after["review_status"], after["updated_at"], after["referenced_entities"]) == (
        before["review_status"], before["updated_at"], before["referenced_entities"])
    assert [a for a in _audit(rows, before["response_log_id"]) if a["action_type"] == "REVIEW"] == []


def test_validation_errors_name_the_source_ref_parts(advice, review):
    made, _, _ = advice()
    r = review(made["response_id"], {"review_status": "REVIEWED", "reason": "x", "source_ref": {"institution": "a"}})
    assert {"source_ref.document_name", "source_ref.confirmed_date"} <= field_errors(r)


def test_body_that_is_not_an_object_is_400(client, advice, world):
    made, _, _ = advice()
    r = client.patch(f"{AI}/{made['response_id']}/review", json=["REVIEWED"], headers=world["h"]["FARM_MANAGER"])
    assert r.status_code == 400


# ---- TC-FR-PEST-03-04: reason and audit ------------------------------------------------------------------------

@tc("TC-FR-PEST-03-04-IT")
def test_review_writes_one_audit_row_with_actor_role_reason_before_after(tc, advice, review, rows, world):
    made, _, _ = advice()
    rl = _row(rows, made["response_id"])["response_log_id"]
    n_before = len(_audit(rows, rl))
    _ok_review(review, made["response_id"], role="FARM_MANAGER", reason="농업기술센터 확인")
    new = [a for a in _audit(rows, rl) if a["action_type"] == "REVIEW"]
    assert len(_audit(rows, rl)) == n_before + 1
    assert len(new) == 1
    a = new[0]
    assert str(a["performed_by"]) == str(world["users"]["FARM_MANAGER"]["app_user_id"])
    assert a["actor_role"] == "FARM_MANAGER"
    assert a["reason"] == "농업기술센터 확인"
    assert a["before_value"]["review_status"] == "DRAFT"
    assert a["after_value"]["review_status"] == "REVIEWED"
    assert a["after_value"]["review_source"] == SOURCE_REF


@tc("TC-FR-PEST-03-04-IT")
def test_reason_is_required_and_a_missing_one_leaves_no_audit_row(tc, advice, review, rows):
    made, _, _ = advice()
    r = review(made["response_id"], {"review_status": "LOCAL_CENTER_REVIEW_REQUIRED"})
    assert r.status_code == 400 and "reason" in field_errors(r)
    rl = _row(rows, made["response_id"])["response_log_id"]
    assert [a for a in _audit(rows, rl) if a["action_type"] == "REVIEW"] == []


# ---- transitions, lock, close ----------------------------------------------------------------------------------

@pytest.mark.parametrize("start", ["DRAFT", "OFFICIAL_SOURCE_REQUIRED", "LOCAL_CENTER_REVIEW_REQUIRED"])
@tc("TC-FR-PEST-03-02-IT")
def test_any_unreviewed_status_can_go_to_reviewed(tc, start, advice, review, rows):
    made, _, _ = advice()
    rows("UPDATE ai_response_log SET review_status = %s WHERE response_id = %s", (start, made["response_id"]))
    assert _ok_review(review, made["response_id"])["review_status"] == "REVIEWED"


@pytest.mark.parametrize(("start", "to"), [
    ("DRAFT", "OFFICIAL_SOURCE_REQUIRED"), ("DRAFT", "LOCAL_CENTER_REVIEW_REQUIRED"),
    ("OFFICIAL_SOURCE_REQUIRED", "LOCAL_CENTER_REVIEW_REQUIRED"), ("LOCAL_CENTER_REVIEW_REQUIRED", "OFFICIAL_SOURCE_REQUIRED"),
])
def test_an_unreviewed_status_can_move_between_the_two_requirement_states(start, to, advice, review, rows):
    made, _, _ = advice()
    rows("UPDATE ai_response_log SET review_status = %s WHERE response_id = %s", (start, made["response_id"]))
    assert _ok_review(review, made["response_id"], to=to)["review_status"] == to


@pytest.mark.parametrize("status", ["OFFICIAL_SOURCE_REQUIRED", "LOCAL_CENTER_REVIEW_REQUIRED", "REVIEWED"])
def test_setting_the_status_it_already_has_is_409(status, advice, review, rows):
    made, _, _ = advice()
    rows("UPDATE ai_response_log SET review_status = %s WHERE response_id = %s", (status, made["response_id"]))
    body = {"review_status": status, "reason": "again"}
    if status == "REVIEWED":
        body["source_ref"] = SOURCE_REF
    r = review(made["response_id"], body)
    assert r.status_code == 409
    assert r.json()["error_code"] == "INVALID_STATE_TRANSITION"


def test_leaving_reviewed_needs_a_reason_and_is_written_to_the_history(advice, review, get_ai):
    made, _, _ = advice()
    _ok_review(review, made["response_id"])
    assert review(made["response_id"], {"review_status": "OFFICIAL_SOURCE_REQUIRED"}).status_code == 400
    _ok_review(review, made["response_id"], to="OFFICIAL_SOURCE_REQUIRED", reason="출처 재확인")
    items = get_ai(made["response_id"], path="/review-history").json()["items"]
    assert [(i["previous_status"], i["new_status"]) for i in items] == [
        ("DRAFT", "REVIEWED"), ("REVIEWED", "OFFICIAL_SOURCE_REQUIRED")]
    assert items[1]["reason"] == "출처 재확인"


def test_stale_expected_updated_at_is_409_concurrent_update(advice, review, rows):
    made, _, _ = advice()
    r = review(made["response_id"], {"review_status": "REVIEWED", "reason": "x", "source_ref": SOURCE_REF,
                                      "expected_updated_at": "2020-01-01T00:00:00+00:00"})
    assert r.status_code == 409
    assert r.json()["error_code"] == "CONCURRENT_UPDATE"
    assert _row(rows, made["response_id"])["review_status"] == "DRAFT"


def test_fresh_expected_updated_at_is_accepted(advice, review, get_ai):
    made, _, _ = advice()
    stamp = get_ai(made["response_id"]).json()["updated_at"]
    r = review(made["response_id"], {"review_status": "REVIEWED", "reason": "x", "source_ref": SOURCE_REF,
                                      "expected_updated_at": stamp})
    assert r.status_code == 200


def test_closed_month_is_409_before_the_state_check(advice, review, rf, world, rows):
    made, _log, _ = advice(occurred_date="2027-05-10")
    rf.insert("close_period", farm_business_id=world["fid"], close_type="MONTHLY_CLOSE", period_year_month="2027-05",
              is_active=True)
    ok_body = {"review_status": "REVIEWED", "reason": "x", "source_ref": SOURCE_REF}
    for body in (ok_body, {**ok_body, "review_status": "OFFICIAL_SOURCE_REQUIRED", "source_ref": None}):
        r = review(made["response_id"], {k: v for k, v in body.items() if v is not None})
        assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"
    assert _row(rows, made["response_id"])["review_status"] == "DRAFT"


# ---- review history -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("role", VIEW_ROLES)
def test_review_history_is_readable_by_view_roles(role, advice, review, get_ai, assign, world):
    made, _, cycle = advice()
    assign(cycle, world["users"]["FIELD_WORKER"])
    _ok_review(review, made["response_id"], to="OFFICIAL_SOURCE_REQUIRED", reason="출처 필요")
    r = get_ai(made["response_id"], role=role, path="/review-history")
    assert r.status_code == 200, r.text
    body = r.json()
    assert (body["total"], body["limit"], body["offset"]) == (1, 100, 0)
    item = body["items"][0]
    assert item["previous_status"] == "DRAFT" and item["new_status"] == "OFFICIAL_SOURCE_REQUIRED"
    assert item["reason"] == "출처 필요"
    assert item["reviewer_user_id"] and item["changed_at"]


@pytest.mark.parametrize("role", DENIED_VIEW)
def test_review_history_is_403_without_view(role, advice, get_ai):
    made, _, _ = advice()
    assert get_ai(made["response_id"], role=role, path="/review-history").status_code == 403


def test_review_history_carries_the_source_for_a_confirmation_and_pages(advice, review, get_ai):
    made, _, _ = advice()
    _ok_review(review, made["response_id"])
    _ok_review(review, made["response_id"], to="LOCAL_CENTER_REVIEW_REQUIRED", reason="다시")
    one = get_ai(made["response_id"], path="/review-history?limit=1&offset=1").json()
    assert one["total"] == 2 and len(one["items"]) == 1
    assert one["items"][0]["new_status"] == "LOCAL_CENTER_REVIEW_REQUIRED"
    first = get_ai(made["response_id"], path="/review-history?limit=1").json()["items"][0]
    assert first["source_ref"] == SOURCE_REF


def test_a_response_without_reviews_has_an_empty_history(advice, get_ai):
    made, _, _ = advice()
    body = get_ai(made["response_id"], path="/review-history").json()
    assert body["items"] == [] and body["total"] == 0


# ---- feedback ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("role", VIEW_ROLES)
def test_feedback_is_stored_for_the_caller(role, advice, client, world, rows, assign):
    made, _, cycle = advice()
    assign(cycle, world["users"]["FIELD_WORKER"])
    r = client.post(f"{AI}/{made['response_id']}/feedback", json={"rating": "HELPFUL", "comment": "도움이 됐어요"},
                    headers=world["h"][role])
    assert r.status_code == 201, r.text
    row = rows("SELECT * FROM ai_feedback WHERE response_id = %s AND user_id = %s",
               (made["response_id"], world["users"][role]["app_user_id"]))[0]
    assert row["rating"] == "HELPFUL" and row["comment"] == "도움이 됐어요"


@pytest.mark.parametrize("body", [
    {}, {"rating": ""}, {"rating": "   "}, {"rating": 5}, {"rating": "x" * 41}, {"rating": "UP", "comment": "c" * 2001},
    {"rating": "UP", "comment": 3}, {"rating": "UP", "extra": 1},
])
def test_feedback_validation_is_400(body, advice, client, world, rows):
    made, _, _ = advice()
    r = client.post(f"{AI}/{made['response_id']}/feedback", json=body, headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 400
    assert rows("SELECT 1 FROM ai_feedback WHERE response_id = %s", (made["response_id"],)) == []


def test_feedback_for_an_unknown_response_or_without_access_is_refused(advice, client, world):
    made, _, _ = advice()
    ok = {"rating": "UP"}
    assert client.post(f"{AI}/{NOBODY}/feedback", json=ok, headers=world["h"]["FARM_OWNER"]).status_code == 403
    assert client.post(f"{AI}/nope/feedback", json=ok, headers=world["h"]["FARM_OWNER"]).status_code == 404
    assert client.post(f"{AI}/{made['response_id']}/feedback", json=ok, headers=world["h_b"]).status_code == 403
    assert client.post(f"{AI}/{made['response_id']}/feedback", json=ok, headers=world["h"]["SALES_MANAGER"]).status_code == 403


# ---- TC-FR-PEST-02-02: GET /approvals/pending ---------------------------------------------------------------------

def _pending(client, world, role, **params):
    return client.get("/api/v1/approvals/pending", params={"type": "PEST_DISEASE_APPROVE", **params},
                      headers=world["h"][role])


@tc("TC-FR-PEST-02-02-IT")
def test_the_list_shows_unreviewed_advice_to_a_permitted_reviewer_who_did_not_ask(tc, advice, client, world):
    made, _log, cycle = advice(role="FARM_OWNER")
    r = _pending(client, world, "FARM_MANAGER", crop_cycle_id=cycle["crop_cycle_id"])  # earlier tests left many rows
    assert r.status_code == 200, r.text
    items = [i for i in r.json()["items"] if i["target_id"] == made["response_id"]]
    assert len(items) == 1
    item = items[0]
    assert item["type"] == "PEST_DISEASE_APPROVE"
    assert item["crop_cycle_id"] == cycle["crop_cycle_id"]
    assert item["requested_at"] and item["requested_by"] == str(world["users"]["FARM_OWNER"]["app_user_id"])
    assert item["title"]
    assert "amount" not in item


@tc("TC-FR-PEST-02-02-IT")
def test_the_requester_does_not_see_their_own_advice_in_the_list(tc, advice, client, world):
    made, _, _ = advice(role="FARM_OWNER")
    ids = [i["target_id"] for i in _pending(client, world, "FARM_OWNER").json()["items"]]
    assert made["response_id"] not in ids


@tc("TC-FR-PEST-02-02-IT")
def test_reviewed_advice_leaves_the_list_and_the_filter_by_cycle_works(tc, advice, review, client, world):
    made, _, cycle = advice(role="FARM_OWNER")
    mine = _pending(client, world, "FARM_MANAGER", crop_cycle_id=cycle["crop_cycle_id"]).json()
    assert [i["target_id"] for i in mine["items"]] == [made["response_id"]]
    _ok_review(review, made["response_id"])
    assert _pending(client, world, "FARM_MANAGER", crop_cycle_id=cycle["crop_cycle_id"]).json()["items"] == []


@tc("TC-FR-PEST-02-02-IT")
def test_advice_of_another_farm_is_not_listed(tc, advice, client, world):
    made, _, _ = advice()
    ids = [i["target_id"] for i in client.get("/api/v1/approvals/pending", params={"type": "PEST_DISEASE_APPROVE"},
                                                headers=world["h_b"]).json()["items"]]
    assert made["response_id"] not in ids


def test_the_unfiltered_list_includes_the_pest_source_too(advice, client, world):
    made, _, cycle = advice(role="FARM_OWNER")
    items = client.get("/api/v1/approvals/pending", params={"crop_cycle_id": cycle["crop_cycle_id"]},
                       headers=world["h"]["FARM_MANAGER"]).json()["items"]
    assert made["response_id"] in [i["target_id"] for i in items]
