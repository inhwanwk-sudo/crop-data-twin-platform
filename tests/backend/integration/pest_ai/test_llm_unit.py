"""Unit tests of the LLM adapters and the pure pest-advice helpers (WO-403; ADR-0158, ADR-0103, FR-PEST-02/03).

No database and no network: the adapters are exercised with stubs and an ``httpx.MockTransport``.
"""
from __future__ import annotations

import json
import logging
import socket

import pytest
from pest_ai_tcmark import ALLOWED_DATA_KEYS, CLEAN_REPLY, DOSE_REPLY, string_leaves, tc

CONTEXT = {
    "crop_code": "RICE", "growth_stage_code": "RICE-STAGE-HEADING", "pest_code": "BLAST", "severity_level": "MEDIUM",
    "occurred_month": "2027-05", "damaged_area_m2": 500,
}


# ---- socket guard ----------------------------------------------------------------------------------------------

@pytest.mark.trace("FR-PEST-02")
def test_socket_guard_turns_a_connect_into_a_failure(_no_network):
    """The autouse guard is real: a connect attempt raises (and is counted, which we reset for this one test)."""
    s = socket.socket()
    try:
        with pytest.raises(AssertionError, match="network call attempted"):
            s.connect(("203.0.113.1", 443))
    finally:
        s.close()
    _no_network.clear()


# ---- masking: whitelist and payload checker --------------------------------------------------------------------

@pytest.mark.parametrize(("area", "band"), [
    (0, "UNDER_100"), (99.99, "UNDER_100"), (100, "100_TO_500"), (499.9, "100_TO_500"), (500, "500_TO_1000"),
    (999, "500_TO_1000"), (1000, "1000_TO_5000"), (4999, "1000_TO_5000"), (5000, "OVER_5000"), (123456, "OVER_5000"),
    (None, None),
])
@pytest.mark.trace("FR-PEST-02")
def test_damaged_area_is_sent_as_a_band_never_as_the_number(area, band):
    from app.modules.pest_ai import masking

    assert masking.area_band(area) == band


@tc("TC-FR-PEST-02-09-IT")
def test_payload_has_only_the_six_allowed_items_plus_a_request_number(tc):
    from app.modules.pest_ai import masking

    payload = masking.build_payload(CONTEXT, request_no="R0123456789ab")
    assert set(payload["data"]) == ALLOWED_DATA_KEYS
    assert payload["data"]["damaged_area_band"] == "500_TO_1000"
    assert payload["request_no"] == "R0123456789ab"
    flat = "|".join(string_leaves(payload["data"]))
    assert "500" not in flat.replace("500_TO_1000", "")  # the raw number is not sent


@pytest.mark.trace("FR-PEST-02")
def test_context_with_extra_keys_is_not_serialised_whole():
    """A record handed over with more than the six items: the extras never reach the payload (whitelist, not a dump)."""
    from app.modules.pest_ai import masking

    ctx = {**CONTEXT, "field_id": "11111111-2222-4333-8444-555555555555", "crop_cycle_id": "2027-F-RICE-V-D-0001",
           "action_taken": "010-1234-5678", "user_id": "u1", "photos": ["a.jpg"]}
    payload = masking.build_payload(ctx, request_no="R0123456789ab")
    assert set(payload["data"]) == ALLOWED_DATA_KEYS
    blob = json.dumps(payload, ensure_ascii=False)
    for leak in ("11111111-2222", "2027-F-RICE", "010-1234", "a.jpg", "u1\""):
        assert leak not in blob


@pytest.mark.trace("FR-PEST-02")
def test_growth_stage_that_is_unknown_is_left_out():
    from app.modules.pest_ai import masking

    payload = masking.build_payload({**CONTEXT, "growth_stage_code": None}, request_no="R0123456789ab")
    assert "growth_stage_code" not in payload["data"]


@pytest.mark.trace("FR-PEST-02")
def test_checker_accepts_a_clean_payload():
    from app.modules.pest_ai import masking

    masking.check_payload(masking.build_payload(CONTEXT, request_no="R0123456789ab"))


@pytest.mark.parametrize("bad", [
    ("data", "memo", "연락처 010-1234-5678"),
    ("data", "pest_code", "BLAST 010 1234 5678"),
    ("data", "pest_code", "900101-1234567"),
    ("data", "pest_code", "3f2b8c1e-5d4a-4e6b-9c7d-0a1b2c3d4e5f"),
    ("data", "pest_code", "34.8161, 126.4629"),
    ("data", "pest_code", "2027-FLD01-RICE-V1-DIRECT-0001"),
    ("data", "field_id", "x"),
    ("data", "price", "1000"),
    ("top", "user_id", "u1"),
    ("top", "crop_cycle_id", "x"),
])
@pytest.mark.trace("FR-PEST-02")
def test_checker_rejects_identifiers_patterns_and_unknown_keys(bad):
    from app.modules.pest_ai import masking

    payload = masking.build_payload(CONTEXT, request_no="R0123456789ab")
    where, key, value = bad
    (payload["data"] if where == "data" else payload)[key] = value
    with pytest.raises(masking.PayloadRejected):
        masking.check_payload(payload)


@pytest.mark.trace("FR-PEST-02")
def test_request_number_is_random_per_call_and_not_uuid_shaped():
    from app.modules.pest_ai import masking

    a, b = masking.new_request_no(), masking.new_request_no()
    assert a != b
    assert len(a) <= 16
    assert "-" not in a


# ---- prompt and parsing ----------------------------------------------------------------------------------------

@pytest.mark.trace("FR-PEST-02")
def test_prompt_is_versioned_and_forbids_products_doses_and_final_diagnosis():
    from app.modules.pest_ai import prompts

    assert prompts.PROMPT_VERSION
    text = prompts.SYSTEM_PROMPT
    for needle in ("JSON", "제품명", "용량", "확정"):
        assert needle in text


@pytest.mark.parametrize(("raw", "level"), [("HIGH", "A"), ("MEDIUM", "B"), ("LOW", "C"), ("A", "A"), ("b", "B"),
                                            ("c", "C"), ("high", "A")])
@pytest.mark.trace("FR-PEST-02")
def test_confidence_is_converted_to_the_ddl_values(raw, level):
    from app.modules.pest_ai import parsing

    reply = json.dumps({"summary": "s", "probable_causes": [], "checks": [], "confidence": raw})
    assert parsing.parse_advice(reply).confidence_level == level


@pytest.mark.trace("FR-PEST-02")
def test_fenced_json_is_accepted_and_lists_are_normalised():
    from app.modules.pest_ai import parsing

    parsed = parsing.parse_advice("```json\n" + CLEAN_REPLY + "\n```")
    assert parsed.confidence_level == "B"
    assert parsed.summary.startswith("잎에")
    assert parsed.probable_causes == ["다습한 환경", "질소 과다"]


@pytest.mark.parametrize("raw", [
    "not json", "", "[]", "{}", '{"summary": "s", "probable_causes": [], "checks": []}',
    '{"summary": "s", "probable_causes": [], "checks": [], "confidence": "CERTAIN"}',
    '{"summary": "", "probable_causes": [], "checks": [], "confidence": "A"}',
    '{"summary": "s", "probable_causes": "x", "checks": [], "confidence": "A"}',
    '{"summary": "s", "probable_causes": [1], "checks": [], "confidence": "A"}',
])
@pytest.mark.trace("FR-PEST-02")
def test_unusable_replies_are_a_parse_error(raw):
    from app.modules.pest_ai import parsing

    with pytest.raises(parsing.AdviceParseError):
        parsing.parse_advice(raw)


# ---- agrochemical value detection (FR-PEST-03) -------------------------------------------------------------------

@pytest.mark.parametrize("sentence", [
    "트리사이클라졸 수화제를 1000배로 희석하세요",
    "10a당 100L 살포",
    "약제 20 mL를 물 20L에 섞습니다",
    "유효성분 함량을 확인",
    "500배액 살포",
    "비료는 10a당 3kg 시비",
    "입제를 살포하세요",
    "30 g 사용",
])
@pytest.mark.trace("FR-PEST-03")
def test_product_dose_and_dilution_claims_are_found(sentence):
    from app.modules.pest_ai import detect

    found = detect.find_agrochemical_values({"summary": "s", "probable_causes": [], "checks": [sentence]})
    assert found, sentence
    assert found[0]["path"] == "checks[0]"
    assert found[0]["text"]


@pytest.mark.parametrize("sentence", [
    "습도가 높은 환경에서 잘 발생합니다", "5~7일 간격으로 관찰하세요", "잎 병반의 모양을 확인하세요",
    "가까운 농업기술센터에 문의하세요", "기온 20도 안팎에서 증가",
])
@pytest.mark.trace("FR-PEST-03")
def test_plain_observations_are_not_flagged(sentence):
    from app.modules.pest_ai import detect

    assert detect.find_agrochemical_values({"summary": sentence, "probable_causes": [sentence], "checks": [sentence]}) == []


@pytest.mark.trace("FR-PEST-03")
def test_a_confident_dose_reply_is_found_in_the_real_sample():
    from app.modules.pest_ai import detect, parsing

    parsed = parsing.parse_advice(DOSE_REPLY)
    assert detect.find_agrochemical_values(parsed.as_dict())


# ---- adapters --------------------------------------------------------------------------------------------------

@pytest.mark.trace("FR-PEST-02")
def test_stub_records_the_request_bodies_it_received_and_never_the_network():
    from app.integrations.llm import StubLlmClient

    stub = StubLlmClient([CLEAN_REPLY])
    result = stub.complete({"request_no": "R1", "data": {"crop_code": "RICE"}})
    assert result.text == CLEAN_REPLY
    assert stub.requests == [{"request_no": "R1", "data": {"crop_code": "RICE"}}]
    stub.requests[0]["data"]["crop_code"] = "X"  # a copy: tampering with the record does not matter to the next call
    assert stub.calls == 1


@pytest.mark.trace("FR-PEST-02")
def test_stub_replays_replies_in_order_and_raises_the_errors_it_was_given():
    from app.integrations.llm import LlmError, StubLlmClient

    stub = StubLlmClient([LlmError("TIMEOUT", "slow"), CLEAN_REPLY])
    with pytest.raises(LlmError) as exc:
        stub.complete({})
    assert exc.value.kind == "TIMEOUT"
    assert stub.complete({}).text == CLEAN_REPLY
    assert stub.complete({}).text == CLEAN_REPLY  # the last reply repeats


@pytest.mark.trace("FR-PEST-02")
def test_fallback_client_retries_once_on_the_second_model_after_a_provider_error_or_timeout():
    from app.integrations.llm import FallbackLlmClient, LlmError, StubLlmClient

    for kind in ("TIMEOUT", "PROVIDER"):
        primary, second = StubLlmClient([LlmError(kind, "x")]), StubLlmClient([CLEAN_REPLY])
        out = FallbackLlmClient(primary, second).complete({"a": 1})
        assert out.text == CLEAN_REPLY
        assert (primary.calls, second.calls) == (1, 1)


@pytest.mark.trace("FR-PEST-02")
def test_fallback_client_gives_up_after_exactly_one_more_call():
    from app.integrations.llm import FallbackLlmClient, LlmError, StubLlmClient

    primary, second = StubLlmClient([LlmError("PROVIDER", "a")]), StubLlmClient([LlmError("TIMEOUT", "b")])
    with pytest.raises(LlmError) as exc:
        FallbackLlmClient(primary, second).complete({})
    assert exc.value.kind == "UNAVAILABLE"
    assert (primary.calls, second.calls) == (1, 1)


@pytest.mark.trace("FR-PEST-02")
def test_fallback_client_does_not_call_the_second_model_when_the_first_succeeds():
    from app.integrations.llm import FallbackLlmClient, StubLlmClient

    primary, second = StubLlmClient([CLEAN_REPLY]), StubLlmClient([CLEAN_REPLY])
    FallbackLlmClient(primary, second).complete({})
    assert (primary.calls, second.calls) == (1, 0)


# ---- configuration: stub mode, locked real calls ---------------------------------------------------------------

@pytest.mark.parametrize("env", [
    {},
    {"OPENROUTER_API_KEY": "k"},
    {"OPENROUTER_API_KEY": "k", "AI_ADVICE_MODEL": "m"},
    {"OPENROUTER_API_KEY": "k", "AI_ADVICE_FALLBACK_MODEL": "m"},
    {"AI_ADVICE_MODEL": "m", "AI_ADVICE_FALLBACK_MODEL": "m2"},
    {"OPENROUTER_API_KEY": " ", "AI_ADVICE_MODEL": "m", "AI_ADVICE_FALLBACK_MODEL": "m2"},
])
@pytest.mark.trace("FR-PEST-02")
def test_missing_or_blank_settings_mean_stub_mode_without_any_external_call(env):
    from app.integrations.llm import LlmError, UnavailableLlmClient, build_llm_client

    client = build_llm_client(env)
    assert isinstance(client, UnavailableLlmClient)
    with pytest.raises(LlmError) as exc:
        client.complete({})
    assert exc.value.kind == "UNAVAILABLE"


@pytest.mark.trace("FR-PEST-02")
def test_real_calls_stay_locked_while_the_data_collection_opt_out_is_not_verified():
    """ADR-0158 #7 / 보수적 기본값: all three settings present is not enough until the opt-out is confirmed."""
    from app.integrations import llm

    env = {"OPENROUTER_API_KEY": "k", "AI_ADVICE_MODEL": "m", "AI_ADVICE_FALLBACK_MODEL": "m2"}
    assert llm.DATA_COLLECTION_OPT_OUT_VERIFIED is False
    assert isinstance(llm.build_llm_client(env), llm.UnavailableLlmClient)


@pytest.mark.trace("FR-PEST-02")
def test_when_the_lock_is_lifted_complete_settings_build_primary_plus_fallback(monkeypatch):
    from app.integrations import llm
    from app.integrations.llm import openrouter

    monkeypatch.setattr(openrouter, "DATA_COLLECTION_OPT_OUT_VERIFIED", True)
    client = llm.build_llm_client({"OPENROUTER_API_KEY": "k", "AI_ADVICE_MODEL": "m", "AI_ADVICE_FALLBACK_MODEL": "m2"})
    assert isinstance(client, llm.FallbackLlmClient)
    assert isinstance(client.primary, llm.OpenRouterClient)
    assert client.primary.model == "m" and client.fallback.model == "m2"


@pytest.mark.trace("FR-PEST-02")
def test_no_model_name_or_key_is_hardcoded_in_the_integration_and_module_sources():
    import re
    from pathlib import Path

    import app.integrations.llm as llm_pkg
    import app.modules.pest_ai as ai_pkg

    pattern = re.compile(r"(openai/|anthropic/|google/|meta-llama/|mistralai/|deepseek/|gpt-|claude-|gemini|llama-|sk-or-)",
                         re.IGNORECASE)
    for pkg in (llm_pkg, ai_pkg):
        for path in Path(pkg.__file__).parent.rglob("*.py"):
            assert not pattern.search(path.read_text(encoding="utf-8")), f"model name or key in {path.name}"


# ---- OpenRouter adapter (mock transport, still no network) -------------------------------------------------------

def _mock_client(handler, **kw):
    import httpx
    from app.integrations.llm import OpenRouterClient

    return OpenRouterClient("secret-key-value", "model-x", transport=httpx.MockTransport(handler), **kw)


def _ok_body(text=CLEAN_REPLY):
    return {"model": "served-model", "choices": [{"message": {"content": text}}],
            "usage": {"prompt_tokens": 11, "completion_tokens": 22, "cost": 0.0012}}


@pytest.mark.trace("FR-PEST-02")
def test_openrouter_adapter_sends_only_the_checked_payload_with_the_key_in_the_header_only():
    import httpx

    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["auth"] = request.headers.get("authorization")
        seen["body"] = json.loads(request.content)
        seen["timeout"] = request.extensions.get("timeout")
        return httpx.Response(200, json=_ok_body())

    payload = {"request_no": "R1", "prompt_version": "v", "system": "SYS", "max_tokens": 300,
               "data": {"crop_code": "RICE", "pest_code": "BLAST"}}
    result = _mock_client(handler).complete(payload)
    assert result.text == CLEAN_REPLY
    assert (result.model_id, result.prompt_tokens, result.completion_tokens, result.cost_usd) == ("served-model", 11, 22, 0.0012)
    assert seen["auth"] == "Bearer secret-key-value"
    assert "secret-key-value" not in json.dumps(seen["body"])
    assert seen["body"]["model"] == "model-x"
    assert seen["body"]["max_tokens"] == 300
    user_message = next(m for m in seen["body"]["messages"] if m["role"] == "user")["content"]
    assert "RICE" in user_message and "BLAST" in user_message
    assert seen["timeout"]["read"] == 20.0 or seen["timeout"]["connect"] == 20.0


@pytest.mark.parametrize(("status", "kind"), [(500, "PROVIDER"), (429, "PROVIDER"), (401, "PROVIDER"), (400, "PROVIDER")])
@pytest.mark.trace("FR-PEST-02")
def test_openrouter_error_statuses_are_provider_errors_without_the_key_or_body(status, kind):
    import httpx
    from app.integrations.llm import LlmError

    client = _mock_client(lambda r: httpx.Response(status, json={"error": {"message": "secret-key-value leaked?"}}))
    with pytest.raises(LlmError) as exc:
        client.complete({"request_no": "R1", "data": {}, "system": "S"})
    assert exc.value.kind == kind
    assert "secret-key-value" not in str(exc.value)


@pytest.mark.trace("FR-PEST-02")
def test_openrouter_timeout_is_a_timeout_error():
    import httpx
    from app.integrations.llm import LlmError

    def handler(request):
        raise httpx.ReadTimeout("slow", request=request)

    with pytest.raises(LlmError) as exc:
        _mock_client(handler).complete({"request_no": "R1", "data": {}, "system": "S"})
    assert exc.value.kind == "TIMEOUT"


@pytest.mark.parametrize("body", [{}, {"choices": []}, {"choices": [{"message": {}}]}, {"choices": [{"message": {"content": ""}}]}])
@pytest.mark.trace("FR-PEST-02")
def test_openrouter_empty_or_malformed_answer_is_a_provider_error(body):
    import httpx
    from app.integrations.llm import LlmError

    with pytest.raises(LlmError) as exc:
        _mock_client(lambda r: httpx.Response(200, json=body)).complete({"request_no": "R1", "data": {}, "system": "S"})
    assert exc.value.kind == "PROVIDER"


@pytest.mark.trace("FR-PEST-02")
def test_the_key_is_not_in_repr_or_in_logs(caplog):
    import httpx

    client = _mock_client(lambda r: httpx.Response(200, json=_ok_body()))
    with caplog.at_level(logging.DEBUG):
        client.complete({"request_no": "R1", "data": {"crop_code": "RICE"}, "system": "S"})
    assert "secret-key-value" not in repr(client)
    assert "secret-key-value" not in caplog.text
    assert "RICE" not in caplog.text  # the request body is not logged either


@pytest.mark.trace("FR-PEST-02")
def test_timeout_default_is_twenty_seconds():
    from app.integrations import llm

    assert llm.LLM_TIMEOUT_SECONDS == 20.0


@pytest.mark.trace("FR-PEST-02")
def test_limits_are_the_adr_0158_values_in_one_place():
    from app.modules.pest_ai import limits

    assert limits.FARM_DAILY_LIMIT == 30
    assert limits.USER_MINUTE_LIMIT == 5
