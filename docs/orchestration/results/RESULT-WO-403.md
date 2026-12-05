# RESULT-WO-403 — AI 병해충 조언 (FR-PEST-02, FR-PEST-03)

## ① 요약·판정
**PASS(자기보고, qa 미검증).** 대상 BE 케이스 14건 전부 통과(skip 0). `tests/backend/integration/pest_ai` 237 통과·0 실패·0 skip(`reports/junit-it-pest_ai.xml`), 모든 테스트는 스텁 LLM, 소켓 가드(외부 connect 시 실패) 상시 적용으로 네트워크 호출 0. 회귀: pest 175 + growth 202 + pest_ai 237 = 614 통과(한 프로세스). `ruff check`(integrations/llm·pest_ai·approvals·pest 테스트·pest_ai 테스트) 0, `mypy app/modules/pest_ai app/integrations/llm` 0. `tests/qa/test_route_lint.py`·`test_ci_tools.py`·`tests/backend/db` 통과. `test_permission_matrix` 2건은 이 WO와 무관한 병렬 WO-410의 `source_id` 해석기 부재로 실패(WO-416 몫). 전체 단일 프로세스 pytest·`sweep --drop`은 지시대로 하지 않음(`python -m app.db.sweep` 조회: 첫 조회엔 병렬 WO 실행 중 스키마가 보였고 마지막 조회는 0, 삭제 안 함).

**학습 비허용 옵션: 확인하지 못함 → 실호출 비활성.** 이 환경에서 OpenRouter 공식 문서를 열람할 수단이 없어 옵션 이름·동작·엔드포인트를 확인하지 못했다. 어댑터 코드는 있으나 `openrouter.DATA_COLLECTION_OPT_OUT_VERIFIED = False`(고정)이라 키·모델 3개가 모두 설정돼도 `UnavailableLlmClient`(외부 호출 0)만 만든다(테스트로 증명). 요청 본문의 `provider.data_collection="deny"`와 엔드포인트 URL은 **기억에 의한 미확인 값**이며 Gate 5에서 공식 문서로 확인 후 플래그를 올려야 한다.

## ② 변경 파일
- `backend/app/integrations/llm/` 신규: `base.py`(LlmClient·LlmResult·LlmError·타임아웃 20초)·`stub.py`(StubLlmClient: 받은 본문 기록, UnavailableLlmClient)·`openrouter.py`·`fallback.py`(주 모델 실패 시 폴백 1회)·`factory.py`(설정 3종 모두 있어야 활성, 잠금)·`__init__.py`
- `backend/app/modules/pest_ai/` 신규: `rules.py`·`limits.py`(제한값 한 곳)·`prompts.py`(버전·변경 이력)·`masking.py`(화이트리스트 직렬화+전송 직전 검사기)·`parsing.py`·`detect.py`·`schemas.py`·`gates.py`·`service.py`·`router.py`(5 라우트, 자동 등록)·`__init__.py`(pest 요약 공급자 등록, `pending_for_caller` 공개)
- `tests/backend/integration/pest_ai/` 신규: `conftest.py`·`pest_ai_tcmark.py`·`test_llm_unit.py`·`test_ai_advice_post.py`·`test_ai_responses.py`
- 공유 예외(WO 본문 허용): `backend/app/modules/approvals/sources.py`(import 1단어 + `_pest_disease_approve` 함수 1개 + `_SOURCES` 항목 1개; 수정 직전 재읽기, WO-408 항목 위에 병합), `.env.example`(이름 4개만: `OPENROUTER_API_KEY`·`AI_ADVICE_MODEL`·`AI_ADVICE_FALLBACK_MODEL`·`AI_ADVICE_MONTHLY_BUDGET_USD`, 값·모델명 없음)
- 총괄 보충 2항 허용분(pest 테스트 3건, 단언 약화 없음):
  - `pest/test_pest_photos.py::test_photos_of_a_growth_observation_...`: 시작 시 growth 검사를 `_target_checks`에서 빼 두었다가 종료 시 복원(사유: 대상당 훅 1개, growth가 기동 시 등록).
  - 같은 사유(WO-403의 기동 시 요약 공급자 등록)로 **보충에 명시되지 않은 pest 테스트 2건**도 같은 방식으로 준비/복원만 수정: `pest/test_pest_public.py::test_link_ai_response_...`(공급자 없음 전제 → monkeypatch로 임시 해제), `test_ai_summary_provider_...`(시작 시 공급자를 빼고 끝에서 복원; 기존엔 끝에서 None으로 지워 WO-403 공급자까지 지우게 됨). 모든 단언은 그대로. 총괄이 추인 필요.
- 기록: `reports/junit-first-WO-403.xml`, `reports/junit-it-pest_ai.xml`, `reports/first-run-WO-403.log`, `docs/orchestration/wo/WO-403.md`(상태·진행 로그만), 이 결과서. 수정 가능 경로 밖 변경은 위 예외뿐. `database/ddl/**`·Core·`main.py`·`tests/qa` 변경 없음.

## ③ 실행 명령과 최초 실행 결과
| 구분 | 명령 | 결과 |
|---|---|---|
| 선실패(구현 전 최초) | `python -m pytest tests/backend/integration/pest_ai -p no:cacheprovider --tb=short -q --junitxml=reports/junit-first-WO-403.xml` | 240건: **실패 95·오류 144(모듈 부재로 픽스처 import 실패)·skip 0·통과 1**(소켓 가드 자체 검증 1건) |
| 구현 후 첫 실행 | 같은 폴더 | 235 통과·2 실패 — 소켓 가드가 Windows `socketpair`(루프백 connect)를 막아 TestClient가 500(가드 수정: 루프백만 허용, 외부 주소는 계속 차단·단언), 승인 목록 테스트 2건은 이전 테스트 잔여 행이 100건 페이지를 채워 작형 필터 추가(단언 불변) |
| 최종 | `python -m pytest tests/backend/integration/pest_ai -p no:cacheprovider --junitxml=reports/junit-it-pest_ai.xml` | **237 통과·0 실패·0 skip** |
| 회귀 | `pytest tests/backend/integration/pest tests/backend/integration/growth tests/backend/integration/pest_ai` | 614 통과 |
| 정적 | `ruff check backend/app/integrations/llm backend/app/modules/pest_ai backend/app/modules/approvals tests/backend/integration/pest_ai tests/backend/integration/pest` / `mypy`(pest_ai·llm) | 0 / 0 |
| QA | `pytest tests/qa/test_route_lint.py tests/qa/test_ci_tools.py tests/qa/test_permission_matrix.py tests/backend/db` | 93 통과·2 실패(WO-410 `source_id` 해석기, 이 WO 무관) |
JUnit·로그에 접속 문자열·키 값 없음(`--tb=short`, 테스트의 키 값은 가짜 문자열이며 로그 비기록을 단언).

## ④ TC 통과표 (14/14)
| TC-ID | 결과 | 검증 테스트(파일) |
|---|---|---|
| PEST-02-01 / PEST-03-01 | 통과 | test_ai_responses `test_get_ai_response_by_roles_with_pest_disease_view`(FO·FM·FW 배정·CO) |
| PEST-02-02 | 통과 | `test_the_list_shows_unreviewed_advice_to_a_permitted_reviewer_who_did_not_ask`, 요청자 제외·검토 후 제외·타 농가 제외 |
| PEST-02-03 | 통과 | test_ai_advice_post `test_post_ai_advice_by_roles_with_pest_disease_create`(FO·FM·FW 본인 기록), 권한 없는 역할 403·타 농가·미존재·형식 오류 |
| PEST-02-04 / PEST-03-05 | 통과 | `test_roles_without_view_are_403`, `test_other_farm_unassigned_worker_unknown_and_malformed_ids` |
| PEST-02-08 | 통과 | `test_every_response_carries_confidence_review_status_and_the_disclaimer`(A/B/C), `test_get_shows_reference_only_...` |
| PEST-02-09 | 통과 | `test_the_stub_receives_only_the_allowed_items`(스텁이 받은 본문: 허용 6항목 키·필지/작형/사용자/농가/기록 id/조치내용/전화번호/금액어 부재), 성장단계 유무, 검사기 거부 시 미전송, 단위 테스트(화이트리스트·패턴 10종) |
| PEST-02-10 | 통과 | `test_the_requester_cannot_review_the_same_advice_but_another_permitted_user_can`(FO·FM 모두 요청자 403/타인 200), 사용자 기준 검사 |
| PEST-03-02 / 03-10 | 통과 | `test_review_by_roles_with_pest_disease_approve`, 권한 없는 역할 403, 전이 표 |
| PEST-03-03 | 통과 | `test_review_validation_is_400_and_changes_nothing`(21종 변이) |
| PEST-03-04 | 통과 | `test_review_writes_one_audit_row_with_actor_role_reason_before_after`, reason 필수 |
| PEST-03-09 | 통과 | `test_a_reply_naming_product_and_dose_is_routed_to_the_unreviewed_path`, `test_values_are_not_confirmed_until_reviewed`(3상태), REVIEWED 후에만 `is_confirmed_value=true` |

추가 테스트(케이스 없음): 폴백 1회·이중 실패 503(기록 미생성·병해충 기록 그대로 조회)·파싱 실패 1회 재시도·스텁 모드(설정 비어 있음/일부/완전+잠금)·키 비로그, 분당 5회·일 30회·24시간 경과·실패 시도 산입·재요청 재사용(200)·진행 중 409·낡은 표지, 월 예산 차단+SYS_ADMIN 알림 월 1회·예산 미설정 시 비활성, 마감 월 409(검토·요청 모두, 다른 검사보다 먼저), 낙관적 잠금, 검토 이력·페이지네이션, 피드백(역할·검증·미존재), 병해충 상세 요약 노출, sync 거부, 모델명·키 하드코딩 문자열 검사(소스 전체), OpenRouter 어댑터(MockTransport: 키는 헤더에만, 본문 비로깅, 타임아웃·상태 오류·빈 응답).

## ⑤ 설계 공백·불일치(가정 포함)
1. **학습 비허용 옵션·엔드포인트 미확인**(위 ①): 실호출 잠금. 확인 후 `DATA_COLLECTION_OPT_OUT_VERIFIED`를 올리는 일은 Gate 5.
2. **스텁 모드 응답**: 별도 상태 코드가 정의돼 있지 않아 `503`, `error_code=HTTP_ERROR`(등록된 오류 코드 변경 불가), `field_errors[0].code=AI_UNAVAILABLE`(예산이면 `AI_BUDGET_REACHED`), 메시지에 "AI 조언을 받을 수 없습니다". 실패 시 `ai_response_log` 행을 만들지 않는다(DDL `review_status`에 UNAVAILABLE 값이 없고 새 값은 도입 금지). 병해충 기록은 영향 없음.
3. **시도 이력**: 별도 테이블 없이 `audit_log`의 병해충 행(`AI_ADVICE_REQUEST`→`DONE`/`FAILED`)을 시도 이력으로 사용해 속도 제한(실패 포함)·진행 중 표지에 쓴다. 호출 전에 REQUEST를 커밋하고(행 잠금 해제) 호출 후 저장. 병해충 행을 `FOR UPDATE`로 잠가 두 요청을 직렬화. 월 예산은 키가 하나라 시스템 전체 합계(`referenced_entities.cost_usd`)이며 값 이름은 `AI_ADVICE_MONTHLY_BUDGET_USD`(ADR의 "월 예산" 환경 변수 이름이 정해져 있지 않아 지정, 잘못된 값은 비활성).
4. **중복 방지**: 같은 기록에 60초 안 재요청은 직전 조언 반환(200, `reused=true`), 진행 중이면 409, 60초 뒤 재요청은 새 행을 만들고 연결을 새 행으로 이동(옛 행 보존). `Idempotency-Key`는 §0.5.3 목록 밖이라 요구하지 않음.
5. **FIELD_WORKER**: 본인이 쓴 기록에만 조언 요청(명세 §0), 타인 기록 403. 준비 계정 차단 없음(§0.5.3 목록 밖). 금액 필드가 없어 금액 403 케이스 해당 없음; 응답에 모델명·토큰·비용·`prompt_text` 키를 노출하지 않는다.
6. **마감**: 조언 요청·검토의 기준일은 병해충 `occurred_date`(+작형 시즌 마감), 다른 검사보다 먼저 409(검토는 요청자 검사·상태 검사 앞).
7. **신뢰도 상한(가정)**: 제품·용량 주장이 감지되면 모델이 HIGH라 해도 `confidence_level`을 C로 표시하고 원래 값은 `referenced_entities.reported_confidence`에 기록("확신 있어 보이는 어조" 완화). 감지는 휴리스틱(용량·희석 수치+단위, 제형·성분 단어)이며 **단서 없는 제품명 단독은 못 잡는다** — 승인된 제품 목록이 없어서이며 상시 면책 문구와 프롬프트 금지 규칙으로 보완. 감지된 값은 제거하지 않고 `status_tags`(`is_confirmed_value=false`, "미검토" 라벨)·`review_status=OFFICIAL_SOURCE_REQUIRED`로 표시.
8. **요청 본문 구성**: 허용 6항목 + 임시 요청 번호(`R`+hex 12자, UUID 형태 아님)만. 피해면적은 구간 코드(`UNDER_100`·`100_TO_500`·`500_TO_1000`·`1000_TO_5000`·`OVER_5000`; ADR-0103은 "구간 코드"만 말하고 값 정의가 없어 지정). 생육단계 기록이 없으면 그 항목은 보내지 않음. `prompt_text`에는 보낸 `request_no`+`data`만 저장, `referenced_entities`에 `model_id`·`prompt_version`·`request_no`·`pest_log_id`·토큰·`cost_usd`·시도 횟수.
9. **검토 규칙**: 목표값은 3종(DRAFT로 되돌리기 400), 같은 상태 409, REVIEWED 전환에만 `source_ref`(기관명·자료명·확인일, 미래 날짜 400) 필수·그 밖에 보내면 400, REVIEWED를 떠나면 `review_source` 제거(이력 `audit_log`에는 남음). 낙관적 잠금 `expected_updated_at`은 선택(§0.5.3 목록 밖). 검토 이력은 `audit_log` `REVIEW` 행에서 재구성(가정, 새 테이블 없음).
10. **피드백**: 명세는 "본인 인증만"이나 비권한자가 타 농가 응답의 존재를 알아내지 못하도록 `PEST_DISEASE_VIEW`와 농가·작형 범위를 적용(더 엄격, 라우트 린터 R3 충족). `rating`은 값 집합이 정의돼 있지 않아 1~40자 문자열, `comment` 2000자 이하. 없는 id는 403(GET과 동일), 형식 오류 404.
11. **pest 테이블 직접 읽기**: 병해충 기록의 (작형·발생일·작성자·취소 여부) 4열을 WO-402가 공개 함수로 주지 않아 `pest_disease_log`를 읽기 전용으로 조회(쓰기는 `link_ai_response` 공개 함수만). 아래 ⑥ 변경 요청 참조.
12. **프롬프트**: `pest-advice-2026-11-30.1`, 변경 이력은 `prompts.py` 머리말. 모델명은 코드·저장소·로그·테스트 어디에도 없음(소스 전체 문자열 검사 테스트).
13. **케이스 표기**: `TC-FR-PEST-02-02` 본문 예(`amount` 등)는 승인 대기 공통 문구이며 이 소스 항목에는 금액 키가 없다. `PEST-02-04`/`03-05`의 거부 역할 SM·AM·SA는 시드와 일치. 불일치로 정지한 건 없음. 사전 식별 불일치 6번(비권한자의 `GET /approvals/pending`)은 건드리지 않았고 기존 동작 그대로.
14. 알림 문구는 금액어 가드(`contains_financial_term`)를 통과하도록 작성("사용 한도…"), `trigger_domain='OTHER'`, `notification_type='AI_BUDGET_REACHED'`.

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- 공유 파일 변경 요청(후속, 총괄 판단): WO-402 `pest` 모듈에 `get_pest_log_scope(conn, id)`류 공개 함수가 있으면 ⑤-11의 직접 읽기를 없앨 수 있다. 또 pest 테스트 3건 수정(②)의 추인.
- **World.ids 해석기 목록(WO-416이 등록)**

| 경로 파라미터 | 사용 라우트 | 테스트 데이터 생성 방법 |
|---|---|---|
| `pest_log_id` | `POST /pest-logs/{pest_log_id}/ai-advice` | WO-402 해석기와 동일(`pest_disease_log` 한 행, FW는 `created_by`=FW 본인+작형 배정). 앱에 스텁을 둘 것: `app.state.llm_client = StubLlmClient([...])`(없고 설정이 비면 503). 본문 없음 |
| `response_id` | `GET /ai-responses/{id}`, `GET .../review-history`, `PATCH .../review`, `POST .../feedback` | `rf.insert("ai_response_log", feature_code="PEST_ADVICE", crop_cycle_id=<작형>, user_id=<요청자 app_user_id>, review_status="DRAFT", confidence_level="B", response_text='{"summary":"s","probable_causes":[],"checks":[]}', referenced_entities={"pest_log_id": <기록 id>})`의 `response_id`(행 id `response_log_id`와 다름). PATCH 본문 `{"review_status":"REVIEWED","reason":"x","source_ref":{"institution":"a","document_name":"b","confirmed_date":"2026-11-01"}}`; 검토 호출자는 요청자와 다른 FO/FM이어야 200 |
- 권한 매트릭스(시드, 신규 코드 0): ai-advice `PEST_DISEASE_CREATE` FO·FM·FW, 조회·이력·피드백 `PEST_DISEASE_VIEW` FO·FM·FW·CO, 검토 `PEST_DISEASE_APPROVE` FO·FM.
- **케이스 추가 제안(catalog는 qa)**: ④ 아래 추가 테스트 전부(폴백·스텁 모드·제한 429·재사용·예산·마감·이력·피드백·단위 마스킹).
- 다음: WO-416(해석기·pest 훅 충돌 확정·단일 프로세스 실행), Gate 5(키·모델명 지정, 옵션 확인 후 플래그, 실호출 수동 점검 1회, 개인정보처리방침 문구 검토).

## ⑦ Evidence
`reports/junit-first-WO-403.xml`(선실패: 실패 95·오류 144·통과 1), `reports/junit-it-pest_ai.xml`(최종 237 통과), `reports/first-run-WO-403.log`. 커밋은 웨이브 종료 시 메인 세션(이 WO는 커밋·푸시·되돌리기 git 0).

## ⑧ 남은 일
- Gate 5: OpenRouter 공식 문서로 학습 비허용 옵션 이름·동작·엔드포인트 확인 → `DATA_COLLECTION_OPT_OUT_VERIFIED` 전환, 모델명·키 설정, 수동 점검 1회.
- qa(WO-416): 케이스 추가 반영, `source_id`(WO-410)와 위 해석기 등록, pest 테스트 수정 3건 확인.
- 설계 후속: 면적 구간 코드 값·피드백 `rating` 값 집합·스텁 모드 오류 코드의 명세화.
