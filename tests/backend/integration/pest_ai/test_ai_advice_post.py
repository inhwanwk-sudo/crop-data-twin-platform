"""POST /pest-logs/{id}/ai-advice (FR-PEST-02; ADR-0158, ADR-0103, ADR-0056, BMD-0014; WO-403).

Every test uses the stub LLM and asserts on what the stub received.
"""
from __future__ import annotations

import json
import logging

import pytest
from pest_ai_tcmark import (
    ALLOWED_DATA_KEYS,
    CLEAN_REPLY,
    DOSE_REPLY,
    LOGS,
    NOBODY,
    field_errors,
    string_leaves,
    tc,
)

DISCLAIMER_WORDS = ("참고용", "확정")


def _log_row(rows, pest_log_id):
    return rows("SELECT * FROM pest_disease_log WHERE pest_log_id = %s", (pest_log_id,))[0]


def _responses(rows, cycle_id):
    return rows("SELECT * FROM ai_response_log WHERE crop_cycle_id = %s ORDER BY created_at", (cycle_id,))


# ---- TC-FR-PEST-02-03 (happy path) -----------------------------------------------------------------------------

@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER"])
@tc("TC-FR-PEST-02-03-IT")
def test_post_ai_advice_by_roles_with_pest_disease_create(
    tc, role, llm, mk_cycle, mk_log, ask, assign, world, rows
):
    cycle = mk_cycle()
    assign(cycle, world["users"]["FIELD_WORKER"])
    log = mk_log(cycle, role=role)  # a FIELD_WORKER advises only a record they wrote
    r = ask(log["pest_log_id"], role=role)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["review_status"] == "DRAFT"
    assert body["confidence_level"] in {"A", "B", "C"}
    assert body["pest_log_id"] == log["pest_log_id"]
    row = rows("SELECT * FROM ai_response_log WHERE response_id = %s", (body["response_id"],))[0]
    assert row["feature_code"] == "PEST_ADVICE"
    assert row["crop_cycle_id"] == cycle["crop_cycle_id"]
    assert row["review_status"] == "DRAFT"
    assert row["confidence_level"] == "B"  # the stub says MEDIUM
    assert str(row["user_id"]) == str(world["users"][role]["app_user_id"])
    assert row["response_text"] and row["prompt_text"]
    ref = row["referenced_entities"]
    assert ref["model_id"] and ref["prompt_version"] and ref["pest_log_id"] == log["pest_log_id"]
    assert str(_log_row(rows, log["pest_log_id"])["ai_response_id"]) == body["response_id"]  # linked (WO-402 hook)
    assert len(llm.requests) == 1


@tc("TC-FR-PEST-02-03-IT")
def test_prompt_text_is_exactly_what_was_sent_and_the_request_number_links_back(tc, llm, advice, rows):
    body, _log, _ = advice()
    sent = llm.requests[0]
    row = rows("SELECT * FROM ai_response_log WHERE response_id = %s", (body["response_id"],))[0]
    logged = json.loads(row["prompt_text"])
    assert logged["data"] == sent["data"]
    assert logged["request_no"] == sent["request_no"] == row["referenced_entities"]["request_no"]
    assert "action_taken" not in row["prompt_text"] and "홍길동" not in row["prompt_text"]


@pytest.mark.parametrize("role", ["SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"])
@tc("TC-FR-PEST-02-03-IT")
def test_roles_without_pest_disease_create_are_403_and_nothing_is_sent(tc, role, llm, mk_cycle, mk_log, ask, rows):
    cycle = mk_cycle()
    log = mk_log(cycle)
    r = ask(log["pest_log_id"], role=role)
    assert r.status_code == 403
    assert llm.requests == []
    assert _responses(rows, cycle["crop_cycle_id"]) == []


@tc("TC-FR-PEST-02-03-IT")
def test_other_farm_owner_and_unknown_or_malformed_ids(tc, llm, mk_cycle, mk_log, ask, world):
    log = mk_log(mk_cycle())
    assert ask(log["pest_log_id"], headers=world["h_b"]).status_code == 403
    assert ask(NOBODY).status_code == 403  # unknown id answers like another account's id
    assert ask("not-a-uuid").status_code == 404
    assert llm.requests == []


def test_field_worker_cannot_ask_advice_for_a_record_somebody_else_wrote(llm, mk_cycle, mk_log, ask, assign, world):
    cycle = mk_cycle()
    assign(cycle, world["users"]["FIELD_WORKER"])
    log = mk_log(cycle, role="FARM_OWNER")
    assert ask(log["pest_log_id"], role="FIELD_WORKER").status_code == 403
    assert llm.requests == []


def test_unassigned_field_worker_is_403(llm, mk_cycle, mk_log, ask, world):
    log = mk_log(mk_cycle())
    assert ask(log["pest_log_id"], headers=world["h_fw2"]).status_code == 403


def test_unauthenticated_is_401(client, llm, mk_cycle, mk_log):
    log = mk_log(mk_cycle())
    assert client.post(f"{LOGS}/{log['pest_log_id']}/ai-advice").status_code == 401


def test_cancelled_pest_log_takes_no_advice(llm, mk_cycle, mk_log, ask, client, world):
    log = mk_log(mk_cycle())
    assert client.post(f"{LOGS}/{log['pest_log_id']}/cancel", json={"reason": "오입력"}, headers=world["h"]["FARM_OWNER"]).status_code == 200
    r = ask(log["pest_log_id"])
    assert r.status_code == 409
    assert llm.requests == []


# ---- TC-FR-PEST-02-09 (data minimisation) -----------------------------------------------------------------------

@tc("TC-FR-PEST-02-09-IT")
def test_the_stub_receives_only_the_allowed_items(tc, llm, mk_cycle, mk_log, ask, world, rows):
    cycle = mk_cycle()
    log = mk_log(cycle, damaged_area_m2=500, action_taken="특수처방 갑을병 010-1234-5678",
                 occurred_date="2027-05-10", severity_level="HIGH")
    r = ask(log["pest_log_id"])
    assert r.status_code == 201, r.text
    assert len(llm.requests) == 1
    sent = llm.requests[0]
    assert set(sent["data"]) <= ALLOWED_DATA_KEYS
    assert set(sent["data"]) >= {"crop_code", "pest_code", "severity_level", "occurred_month", "damaged_area_band"}
    assert sent["data"]["pest_code"] == "BLAST"
    assert sent["data"]["severity_level"] == "HIGH"
    assert sent["data"]["occurred_month"] == "2027-05"
    assert sent["data"]["damaged_area_band"] == "500_TO_1000"
    assert set(sent) <= {"request_no", "prompt_version", "system", "data", "max_tokens"}
    # not one value that identifies a field, cycle, user, farm, record, person or money
    blob = "\n".join(string_leaves(sent))
    forbidden = [cycle["crop_cycle_id"], str(cycle["field_id"]), str(world["fid"]), log["pest_log_id"],
                 "특수처방", "갑을병", "010-1234-5678", "action_taken", "farm", "field_id", "user", "price", "amount",
                 "cost", world["users"]["FARM_OWNER"]["user_id"], str(world["users"]["FARM_OWNER"]["app_user_id"])]
    for value in forbidden:
        assert str(value).lower() not in blob.lower(), value
    assert "2027-05-10" not in blob  # the day is not sent, only the month


@tc("TC-FR-PEST-02-09-IT")
def test_no_area_means_no_area_item_and_a_known_growth_stage_is_sent(tc, llm, mk_cycle, mk_log, ask, rows, rf):
    cycle = mk_cycle()
    stage = rows("""SELECT d.detail_id FROM code_detail d JOIN code_category c USING (category_id)
                     WHERE c.category_group = 'GROWTH_STAGE' AND d.detail_code = 'RICE-STAGE-HEADING'""")[0]["detail_id"]
    rf.insert("growth_observation", crop_cycle_id=cycle["crop_cycle_id"], growth_stage_detail_id=stage,
              observed_date="2027-05-01", plant_height_cm=80)
    log = mk_log(cycle, damaged_area_m2=None)
    assert ask(log["pest_log_id"]).status_code == 201
    data = llm.requests[0]["data"]
    assert data["growth_stage_code"] == "RICE-STAGE-HEADING"  # WO-401 growth_stage_at
    assert "damaged_area_band" not in data


@tc("TC-FR-PEST-02-09-IT")
def test_without_a_growth_record_the_stage_item_is_left_out(tc, llm, mk_cycle, mk_log, ask):
    log = mk_log(mk_cycle())
    assert ask(log["pest_log_id"]).status_code == 201
    assert "growth_stage_code" not in llm.requests[0]["data"]


@tc("TC-FR-PEST-02-09-IT")
def test_a_payload_that_fails_the_final_check_is_never_sent(tc, llm, mk_cycle, mk_log, ask, monkeypatch, rows):
    from app.modules.pest_ai import masking

    real = masking.build_payload

    def leaky(context, *, request_no):
        payload = real(context, request_no=request_no)
        payload["data"]["pest_code"] = "BLAST 010-9999-8888"
        return payload

    monkeypatch.setattr(masking, "build_payload", leaky)
    cycle = mk_cycle()
    log = mk_log(cycle)
    r = ask(log["pest_log_id"])
    assert r.status_code >= 500
    assert llm.requests == []
    assert _responses(rows, cycle["crop_cycle_id"]) == []
    assert _log_row(rows, log["pest_log_id"])["ai_response_id"] is None
    assert "010-9999-8888" not in r.text


# ---- TC-FR-PEST-02-08 (reference-only, confidence, review status, disclaimer) -----------------------------------

@pytest.mark.parametrize(("confidence", "level"), [("HIGH", "A"), ("MEDIUM", "B"), ("LOW", "C")])
@tc("TC-FR-PEST-02-08-IT")
def test_every_response_carries_confidence_review_status_and_the_disclaimer(tc, confidence, level, llm, advice):
    reply = json.loads(CLEAN_REPLY)
    reply["confidence"] = confidence
    body, _, _ = advice(reply=json.dumps(reply, ensure_ascii=False))
    assert body["confidence_level"] == level
    assert body["review_status"] == "DRAFT"
    assert body["is_reference_only"] is True
    for word in DISCLAIMER_WORDS:
        assert word in body["disclaimer"]
    assert body["advice"]["summary"] and isinstance(body["advice"]["probable_causes"], list)
    assert "diagnosis" not in body and "prescription" not in body


# ---- TC-FR-PEST-03-09 (unreviewed agrochemical values) ----------------------------------------------------------

@tc("TC-FR-PEST-03-09-IT")
def test_a_reply_naming_product_and_dose_is_routed_to_the_unreviewed_path(tc, llm, advice, rows):
    body, _, _ = advice(reply=DOSE_REPLY)
    assert body["review_status"] == "OFFICIAL_SOURCE_REQUIRED"
    assert body["status_tags"]
    for tag in body["status_tags"]:
        assert tag["is_confirmed_value"] is False
        assert tag["path"].startswith("checks[")
    assert body["confidence_level"] == "C"  # a confident-sounding product/dose claim is never shown as high confidence
    row = rows("SELECT * FROM ai_response_log WHERE response_id = %s", (body["response_id"],))[0]
    assert row["review_status"] == "OFFICIAL_SOURCE_REQUIRED"
    assert row["status_tags"]


@tc("TC-FR-PEST-03-09-IT")
def test_a_plain_reply_has_no_tags_and_stays_draft(tc, advice):
    body, _, _ = advice()
    assert body["status_tags"] == []
    assert body["review_status"] == "DRAFT"


# ---- failure paths: fallback, double failure, parse failure, stub mode ------------------------------------------

def test_primary_failure_falls_back_once_and_the_advice_is_created(app, mk_cycle, mk_log, ask, rows):
    from app.integrations.llm import FallbackLlmClient, LlmError, StubLlmClient

    primary, second = StubLlmClient([LlmError("TIMEOUT", "slow")]), StubLlmClient([CLEAN_REPLY], model_id="second")
    app.state.llm_client = FallbackLlmClient(primary, second)
    try:
        cycle = mk_cycle()
        log = mk_log(cycle)
        r = ask(log["pest_log_id"])
    finally:
        app.state.llm_client = None
    assert r.status_code == 201, r.text
    assert (primary.calls, second.calls) == (1, 1)
    assert _responses(rows, cycle["crop_cycle_id"])[0]["referenced_entities"]["model_id"] == "second"


@pytest.mark.parametrize("kinds", [("TIMEOUT", "TIMEOUT"), ("PROVIDER", "PROVIDER"), ("TIMEOUT", "PROVIDER")])
def test_both_models_failing_fails_only_the_advice_request(kinds, app, mk_cycle, mk_log, ask, get_ai, client, world, rows):
    from app.integrations.llm import FallbackLlmClient, LlmError, StubLlmClient

    a, b = StubLlmClient([LlmError(kinds[0], "x")]), StubLlmClient([LlmError(kinds[1], "y")])
    app.state.llm_client = FallbackLlmClient(a, b)
    try:
        cycle = mk_cycle()
        log = mk_log(cycle)
        r = ask(log["pest_log_id"])
    finally:
        app.state.llm_client = None
    assert r.status_code == 503
    assert "AI 조언을 받을 수 없습니다" in r.json()["message"]
    assert (a.calls, b.calls) == (1, 1)
    assert _responses(rows, cycle["crop_cycle_id"]) == []
    # the pest record itself is untouched and still readable
    got = client.get(f"{LOGS}/{log['pest_log_id']}", headers=world["h"]["FARM_OWNER"])
    assert got.status_code == 200 and got.json()["ai_response_id"] is None


def test_parse_failure_is_retried_once_then_the_request_fails(llm, mk_cycle, mk_log, ask, rows):
    llm.set_replies(["this is not json"])
    cycle = mk_cycle()
    log = mk_log(cycle)
    r = ask(log["pest_log_id"])
    assert r.status_code == 503
    assert llm.calls == 2
    assert _responses(rows, cycle["crop_cycle_id"]) == []


def test_parse_failure_then_a_good_second_answer_is_accepted(llm, mk_cycle, mk_log, ask):
    llm.set_replies(["garbage", CLEAN_REPLY])
    log = mk_log(mk_cycle())
    r = ask(log["pest_log_id"])
    assert r.status_code == 201
    assert llm.calls == 2


def test_stub_mode_without_configuration_answers_unavailable_and_calls_nothing(no_llm_config, mk_cycle, mk_log, ask, rows, client, world):
    cycle = mk_cycle()
    log = mk_log(cycle)  # the pest record is saved without any AI
    r = ask(log["pest_log_id"])
    assert r.status_code == 503
    assert "AI 조언을 받을 수 없습니다" in r.json()["message"]
    assert _responses(rows, cycle["crop_cycle_id"]) == []
    assert client.get(f"{LOGS}/{log['pest_log_id']}", headers=world["h"]["FARM_OWNER"]).status_code == 200


def test_complete_settings_are_still_stub_mode_while_real_calls_are_locked(no_llm_config, monkeypatch, mk_cycle, mk_log, ask):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key-not-real")
    monkeypatch.setenv("AI_ADVICE_MODEL", "model-a")
    monkeypatch.setenv("AI_ADVICE_FALLBACK_MODEL", "model-b")
    r = ask(mk_log(mk_cycle())["pest_log_id"])
    assert r.status_code == 503  # and the network guard would have failed this test on any connect


def test_the_key_never_reaches_the_logs_or_the_response(llm, no_llm_config, monkeypatch, caplog, mk_cycle, mk_log, ask):
    monkeypatch.setenv("OPENROUTER_API_KEY", "key-should-stay-secret")
    with caplog.at_level(logging.DEBUG):
        r = ask(mk_log(mk_cycle())["pest_log_id"])
    assert "key-should-stay-secret" not in caplog.text + r.text


# ---- limits (ADR-0158 #6), duplicate protection, budget ---------------------------------------------------------

def test_sixth_request_within_a_minute_by_one_user_is_429(llm, mk_cycle, mk_log, ask):
    cycle = mk_cycle()
    logs = [mk_log(cycle, occurred_date=f"2027-05-{d:02d}") for d in range(1, 7)]
    codes = [ask(item["pest_log_id"]).status_code for item in logs]
    assert codes == [201] * 5 + [429]
    assert llm.calls == 5


def test_a_different_user_has_their_own_minute_budget(llm, mk_cycle, mk_log, ask):
    cycle = mk_cycle()
    logs = [mk_log(cycle, occurred_date=f"2027-05-{d:02d}") for d in range(1, 7)]
    assert [ask(i["pest_log_id"]).status_code for i in logs[:5]] == [201] * 5
    assert ask(logs[5]["pest_log_id"], role="FARM_MANAGER").status_code == 201


def test_the_thirty_first_request_of_a_farm_in_a_day_is_429(llm, mk_cycle, mk_log, ask, rows, world):
    log = mk_log(mk_cycle())
    other = mk_log(mk_cycle())
    for _ in range(30):  # attempts of the farm over the last day, spread so the per-minute limit is not what trips
        rows("""INSERT INTO audit_log (entity_type, entity_id, action_type, performed_by, performed_at)
                VALUES ('pest_disease_log', %s, 'AI_ADVICE_REQUEST', %s, now() - interval '3 hours')""",
             (other["pest_log_id"], world["users"]["FARM_MANAGER"]["app_user_id"]))
    r = ask(log["pest_log_id"])
    assert r.status_code == 429
    assert llm.requests == []


def test_attempts_older_than_a_day_do_not_count(llm, mk_cycle, mk_log, ask, rows, world):
    log = mk_log(mk_cycle())
    other = mk_log(mk_cycle())
    for _ in range(40):
        rows("""INSERT INTO audit_log (entity_type, entity_id, action_type, performed_by, performed_at)
                VALUES ('pest_disease_log', %s, 'AI_ADVICE_REQUEST', %s, now() - interval '25 hours')""",
             (other["pest_log_id"], world["users"]["FARM_MANAGER"]["app_user_id"]))
    assert ask(log["pest_log_id"]).status_code == 201


def test_failed_attempts_count_towards_the_limit_too(app, mk_cycle, mk_log, ask):
    from app.integrations.llm import LlmError, StubLlmClient

    app.state.llm_client = StubLlmClient([LlmError("PROVIDER", "x")])
    try:
        cycle = mk_cycle()
        logs = [mk_log(cycle, occurred_date=f"2027-05-{d:02d}") for d in range(1, 7)]
        codes = [ask(i["pest_log_id"]).status_code for i in logs]
    finally:
        app.state.llm_client = None
    assert codes == [503] * 5 + [429]


def test_asking_again_right_away_reuses_the_advice_without_a_new_call(llm, advice, ask, rows):
    first, log, cycle = advice()
    again = ask(log["pest_log_id"])
    assert again.status_code == 200
    assert again.json()["response_id"] == first["response_id"]
    assert again.json()["reused"] is True
    assert llm.calls == 1
    assert len(_responses(rows, cycle["crop_cycle_id"])) == 1


def test_after_the_window_a_new_advice_replaces_the_link_and_keeps_the_old_row(llm, advice, ask, rows):
    first, log, cycle = advice()
    rows("UPDATE ai_response_log SET created_at = now() - interval '5 minutes' WHERE response_id = %s",
         (first["response_id"],))
    again = ask(log["pest_log_id"])
    assert again.status_code == 201
    assert again.json()["response_id"] != first["response_id"]
    assert str(_log_row(rows, log["pest_log_id"])["ai_response_id"]) == again.json()["response_id"]
    assert len(_responses(rows, cycle["crop_cycle_id"])) == 2
    assert llm.calls == 2


def test_a_request_still_in_flight_for_the_same_record_is_409(llm, mk_cycle, mk_log, ask, rows, world):
    log = mk_log(mk_cycle())
    rows("""INSERT INTO audit_log (entity_type, entity_id, action_type, performed_by)
            VALUES ('pest_disease_log', %s, 'AI_ADVICE_REQUEST', %s)""",
         (log["pest_log_id"], world["users"]["FARM_MANAGER"]["app_user_id"]))
    r = ask(log["pest_log_id"])
    assert r.status_code == 409
    assert llm.requests == []


def test_a_stale_in_flight_marker_does_not_block_forever(llm, mk_cycle, mk_log, ask, rows, world):
    log = mk_log(mk_cycle())
    rows("""INSERT INTO audit_log (entity_type, entity_id, action_type, performed_by, performed_at)
            VALUES ('pest_disease_log', %s, 'AI_ADVICE_REQUEST', %s, now() - interval '10 minutes')""",
         (log["pest_log_id"], world["users"]["FARM_MANAGER"]["app_user_id"]))
    assert ask(log["pest_log_id"]).status_code == 201


def test_monthly_budget_blocks_the_call_and_tells_the_system_administrator_once(app, monkeypatch, mk_cycle, mk_log, ask, rows, world):
    from app.integrations.llm import StubLlmClient

    stub = StubLlmClient([CLEAN_REPLY], cost_usd=0.6)
    app.state.llm_client = stub
    monkeypatch.setenv("AI_ADVICE_MONTHLY_BUDGET_USD", "1.0")
    try:
        cycle = mk_cycle()
        logs = [mk_log(cycle, occurred_date=f"2027-05-{d:02d}") for d in range(1, 5)]
        codes = [ask(i["pest_log_id"]).status_code for i in logs]
    finally:
        app.state.llm_client = None
    assert codes == [201, 201, 503, 503]  # 0.6 + 0.6 reaches the limit; the next calls are refused
    assert stub.calls == 2
    notes = rows("SELECT * FROM notification_log WHERE notification_type = 'AI_BUDGET_REACHED'")
    admins = {str(r["app_user_id"]) for r in rows("SELECT app_user_id FROM app_user WHERE primary_role_code = 'SYS_ADMIN' AND is_active")}
    assert world["sa"]["app_user_id"] is not None
    assert {str(n["recipient_user_id"]) for n in notes} == admins
    assert len(notes) == len(admins)  # one notice per administrator and month, not one per refused call
    assert not any(w in (n["message"] or "") for n in notes for w in ("원", "금액", "비용", "단가"))


def test_without_a_budget_setting_the_budget_check_is_off(app, monkeypatch, mk_cycle, mk_log, ask):
    from app.integrations.llm import StubLlmClient

    monkeypatch.delenv("AI_ADVICE_MONTHLY_BUDGET_USD", raising=False)
    app.state.llm_client = StubLlmClient([CLEAN_REPLY], cost_usd=999.0)
    try:
        cycle = mk_cycle()
        codes = [ask(mk_log(cycle, occurred_date=f"2027-05-{d:02d}")["pest_log_id"]).status_code for d in (1, 2)]
    finally:
        app.state.llm_client = None
    assert codes == [201, 201]


# ---- close period (ADR-0178 section 1) --------------------------------------------------------------------------

def test_closed_month_is_409_before_anything_is_sent(llm, mk_cycle, mk_log, ask, lock_month):
    log = mk_log(mk_cycle(), occurred_date="2027-05-10")
    lock_month("2027-05")
    r = ask(log["pest_log_id"])
    assert r.status_code == 409
    assert r.json()["error_code"] == "CLOSED_PERIOD"
    assert llm.requests == []


@pytest.fixture()
def lock_month(rf, world):
    return lambda ym: rf.insert("close_period", farm_business_id=world["fid"], close_type="MONTHLY_CLOSE",
                                period_year_month=ym, is_active=True)


# ---- the advice shows in the pest log detail (WO-402 hook) --------------------------------------------------------

def test_pest_log_detail_shows_the_advice_summary_with_the_disclaimer(advice, client, world):
    body, log, _ = advice()
    got = client.get(f"{LOGS}/{log['pest_log_id']}", headers=world["h"]["FARM_OWNER"]).json()
    summary = got["ai_advice"]
    assert summary["response_id"] == body["response_id"]
    assert summary["review_status"] == "DRAFT"
    assert summary["confidence_level"] == "B"
    assert "참고용" in summary["disclaimer"]
    assert summary["summary"]


# ---- online only -------------------------------------------------------------------------------------------------

def test_offline_sync_does_not_take_ai_advice(client, world):
    r = client.post("/api/v1/work-logs/sync", json={"ai_advice": [{"pest_log_id": NOBODY}]},
                    headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 400
    assert field_errors(r) is not None


def test_no_other_route_reaches_the_llm(llm, mk_cycle, mk_log, client, world):
    log = mk_log(mk_cycle())
    client.get(f"{LOGS}/{log['pest_log_id']}", headers=world["h"]["FARM_OWNER"])
    client.get(LOGS, params={"crop_cycle_id": log["crop_cycle_id"]}, headers=world["h"]["FARM_OWNER"])
    assert llm.requests == []
