# QA-WO-416 — W4 백엔드 독립 검증·Core 회귀·NULL-safe 역방향·PD-17 재지정 (2026-12-03)

## 판정
**조건부 PASS — W4 FE 시작 가능(조건 아래).** W4 백엔드(WO-401~411, BE 229 케이스)는 독립 재실행에서 **229/229 통과**했고, 독립 교차 테스트·변이 검증(16/16 탐지)·정적 격리 검사가 통과했다. 정지 조건(W4 BE WO 3회 FAIL·public 불변 위반·고아 스키마·Core 가 Extended 없이 실패·마스킹 위반·이중 처리)에는 해당하지 않는다.

그러나 **최초 단일 프로세스 전체 실행은 7096건 중 8건 실패**했다(재시도로 지우지 않는다 — 첫 실행의 실패가 기록이다). 8건 중 3건은 내 하네스(`tests/qa`, WO-416 에서 수정·통과), **5건은 backend 소유 테스트의 회귀**다(W4 의 자기보고가 놓친 회귀: WO-412 → `TC-FR-MASTER-08-06`, WO-413 → `TC-FR-AUTH-12-01/04`, W4 라우트 해석기 부재 → `TC-FR-AUTH-04-01/04`). 이 5건은 `tests/backend` 라 qa 가 고치지 않고(수정 가능 경로 밖) 결함 QA-D-079·080·081 로 넘긴다. 그 결과 Core FR-AUTH-04·AUTH-12·MASTER-08 의 Test 가 Failing 이다(§10).

조건(담당):
1. **backend 소규모 WO 1건**: 테스트 수정 QA-D-079(`master_code` 단언 14→15 의 의미 갱신)·QA-D-080(`authz_xcut` 교차 테스트의 `approvals/pending` 기대)·QA-D-081(`authz_xcut` 해석기에 W4 라우트 추가), 린트 QA-D-086(3곳), `@trace` QA-D-087(FR-QUAL-05·06 주석 2줄), 성능 QA-D-085(목록 4개 N+1, 시간 영향은 W5 에서 측정). 수정 후 해당 폴더 재실행 → qa 가 `trace_check --write`. W4 FE 시작을 막지 않는다(제품 동작은 모두 명세·ADR 대로).
2. **FE WO-421~427 은 정정된 `test_cases.csv`(41행 정정·18행 재지정·13행 추가)를 읽고 시작**한다. 사전 식별 불일치 4건의 최종 판정은 §7 표.
3. **설계 후속**(메인 세션, 막지 않음): QA-D-078(Core→Extended import 허용 목록)·082(`type` 값)·083(중복 제출)·084(출처 선택 가능 상태 합격 기준) 와 §11 목록.
4. DDL 29 는 임시 스키마에서만 검증했다. **운영 적용은 Gate 5** — 적용 전 `market_risk_log` 0행 확인(백필 가드가 모호한 행이 있으면 중단함을 TC-DB-12 로 증명).

## 1. 최초 실행 — 단일 프로세스 `pytest tests/backend tests/qa` (재시도 없음)
| 실행 | 결과 | 비고 |
|---|---|---|
| **최초** `reports/junit-first-WO-416-be.xml`(로그 `reports/first-run-WO-416-be.log`) | **7096 건: 7088 통과 · 8 실패 · 0 오류 · 0 skip**(41분 08초) | 연결 소진·설정 오류 0(QA-D-072 재발 없음). `--tb=short`, JUnit·로그에 `postgresql://`·`JWT_SECRET`·`DATABASE_URL=` 0건(문자열 검색) |
| 최종 `reports/junit-be-final-WO-416.xml`(로그 `reports/final-run-WO-416-be.log`) | **7138 건: 7133 통과 · 5 실패 · 0 오류 · 0 skip**(41분 45초). 실패 5 = 위 #4~#8(backend 소유 QA-D-079·080·081; 최초와 같은 5건, 내 하네스 3건은 해소) — 재시도·분할 실행 없음. 이 실행에는 N+1·배정 범위 테스트 2건이 아직 없어(실행 도중 추가) 별도 JUnit `reports/junit-qa-WO-416-cross.xml`(qa 5개 파일 70건: 69 통과·1 strict xfail=QA-D-085, 0 실패)로 확인 | 최초 실행 후 내 하네스 3건 수정 + 신규 qa 테스트 추가분을 포함한 전체 재실행(최초 결과를 대체하지 않는다) |

최초 실행 실패 8건 상세
| # | 테스트 | 원인 | 소유 | 처리 |
|---|---|---|---|---|
| 1·2 | `tests/qa/test_permission_matrix.py::test_every_guarded_route_allows_exactly_the_seeded_roles`, `::test_farm_outsider_is_refused_on_every_guarded_route` | `GET /data-sources/{source_id}`(WO-410)의 `World.ids` 해석기 부재(각 W4 WO 가 예고한 대기) | qa | **해결**: W4 해석기 10종 등록(§3) |
| 3 | `tests/qa/test_w3_gate.py::test_field_worker_gets_no_money_key_from_any_w3_route…` | WO-413(QA-D-066 해소)으로 `GET /approvals/pending` 이 FW 에 403 이 아니라 200+빈 목록 | qa | **해결**: 거부 목록에서 빼고 "200·빈 목록·금액 키 0" 단언으로 교체(원문 §부록 D) |
| 4·5 | `authz_xcut/test_xcut_fw_sensitive.py::…returns_a_money_key[TC-FR-AUTH-04-01/04]` | W4 라우트 해석기가 `xcut_fixtures.py` 에 없음 | backend | **QA-D-081** |
| 6·7 | `authz_xcut/test_xcut_intersection.py::…[TC-FR-AUTH-12-01/04]` | `approvals/pending` 이 FW·CO·SA 에 403 이 아니라 200(WO-413 이 `fw_sensitive` 만 고침) | backend | **QA-D-080** |
| 8 | `master_code/test_master_code_details.py::…14_cost_items[TC-FR-MASTER-08-06]` | DDL 29 의 `LAND_RENT_COST` 로 비용 코드 15개(WO-412 가 `test_db_schema_cases` 만 고침) | backend | **QA-D-079** |

### 구현 전 실패 JUnit(`reports/junit-first-WO-4xx.xml`) — 모두 존재, 실제로 실패
WO-401 201/202 · 402 153/175 · 403 239/240 · 404 114/168 · 405 183/227 · 406 117/147 · 407 189/190 · 408 172/176 · 409 126/155 · 410 79/101 · 411 278/280 · 413 20/32 (실패+오류 / 전체; 통과한 나머지는 기존 W3 단언이 우연히 만족하는 부정 케이스). **WO-412 는 test-first JUnit 이 없다**(DDL 29 초안 WO — qa 가 TC-DB-12 로 보강; 정보). 전부 0건 실패가 아니다.

### W4 백엔드 케이스 통과표(독립 재실행, 최초 실행 기준)
| WO | FR | BE 케이스 | 통과 |
|---|---|---|---|
| WO-401 | FR-GROW-01~04 | 25 | 25 |
| WO-402 | FR-PEST-01·04 | 17 | 17 |
| WO-403 | FR-PEST-02·03 | 14 | 14 |
| WO-404 | FR-DISASTER-01·02·04·05 | 32 | 32 |
| WO-405 | FR-QUAL-01·02·03·05·06 | 30 | 30 |
| WO-406 | FR-QUAL-04 | 16 | 16 |
| WO-407 | FR-STORE-01·02·03 | 23 | 23 |
| WO-408 | FR-STORE-04 | 17 | 17 |
| WO-409 | FR-SALE-03·08 | 16 | 16 |
| WO-410 | FR-DATASRC-01·02 | 10 | 10 |
| WO-411 | FR-RISK-01·02·04 | 29 | 29 |
| **합계** | | **229** | **229** |
qa 가 추가한 13건(TC-FR-RISK-01-17~23·RISK-04-12·13·DATASRC-01-11~13·TC-DB-12)은 §9, 최종 실행에서 13/13 통과(최종 JUnit·교차 JUnit 모두).

## 2. 하네스 확장 (작업 순서 2)
- `tests/qa/test_permission_matrix.py`: `World.ids` 에 W4 해석기 10종 — `observation_id`·`pest_log_id`·`disaster_log_id`·`quality_test_id`·`history_id`·`storage_lot_id`·`inventory_txn_id`·`response_id`(= `ai_response_log.response_id`, 행 id `response_log_id` 와 다름)·`source_id`·`risk_id`. 각 RESULT-WO-401~411 §⑥ 레시피대로 만들되 **FW 가 고칠 수 있는 기록(생육·병해충·재해·저장 로트)은 FW 를 `created_by` 로**, 승인 대기(등급 변경·폐기)는 **SM 이 요청자**(승인 역할은 모두 "다른 사람"), 폐기 증빙은 FW 본인 요청 건 `fw_txn` 을 별도로(FW 는 본인 건에만 증빙 추가). 매트릭스는 W4 라우트 전부를 7역할×(허용/거부)로 통과하고(`test_every_guarded_route_allows_exactly_the_seeded_roles`), 타 농가 계정은 전 라우트 403, 교차 농가 객체(IDOR) 프로브에 W4 9개 파라미터를 `FARM_OWNED_PARAMS` 로 편입했다. AI 라우트는 `app.state.llm_client = StubLlmClient()`(네트워크 0).
- `GET /approvals/pending` 은 **`MEMBERSHIP_ONLY` 예외로 등재**(소속 구성원 7역할 200·빈 목록, 타 농가 403) — 린터 R3 는 코드 선언(SALES_VIEW)만 보므로 정적 보완은 "예외 목록 고정"으로 판단했다: 새 membership-only 라우트가 생기면 이 목록에 의도적으로 올리지 않는 한 매트릭스가 실패한다.
- `tests/qa/route_lint.py`: `IDEMPOTENT_ROUTES` 에 `quality-grade-changes/{}/reject`·`inventory-txns/{}/reject` 추가(approve 2건은 이미 있었다) → 4개 승인 라우트 전부. 정적 검사(§3)가 4개의 `IdempotentRoute`·권한 코드(`QUALITY_APPROVE`·`STORAGE_APPROVE`)·게이트의 `require_operational_account` 를 확인.
- TC-DB-06(`.delete(` 가드)·라우트 린터·`trace_check` 가드는 우회·허용 목록 추가 없이 통과(허용 목록 추가는 위 2건뿐, 모두 의도적 등재).

## 3. 독립 교차 테스트 — `tests/qa/test_w4_gate.py`(21건)·`test_w4_cases.py`(13건)·`test_w4_static.py`(11건)
| 테스트(파일) | 증명한 것 | 근거 |
|---|---|---|
| `test_w4_gate::test_quality_to_storage_to_allocated_sale_to_profit_to_close_and_reopen_runs_as_one_api_flow` | 수확 → 품질검사 → 기존 직판 판매(2,500원/kg, 100kg) → 등급 변경 요청(FM) → 요청자 본인 승인 403·승인 권한 없는 SM 403·FO 승인 200(`affects_existing_sales=false`, **기존 판매 단가·금액 불변**) → 로트 1,000+500 → 이동 100(900/600) → 배분 판매 800kg(500+300, 잔량 400/300, 재고=사건 합) → 로트 작형의 배분 없는 판매 422 → 확정(SM)·정산(AM)·입금 → 손익: `loss_factors` 객체, **LOSS 50kg 기록 전후 `net_profit_amount` 동일**(이중 차감 0)·`storage_loss_qty`=50 → 월 마감 → Extended 정정 14종 전부 409 `CLOSED_PERIOD`+"재오픈" 안내·audit/재고 불변 → 재오픈(FM 요청·FO 승인) → 정정 성공·이력 사유 보존 | FR-QUAL-04, FR-STORE-01~03, FR-SALE-03, ADR-0043·0055·0105·0178 |
| `test_a_new_key_retry_never_double_processes_a_grade_approval_a_disposal_approval_or_an_allocated_sale` | 같은 키 재생=같은 응답, **새 키 재시도**: 등급 승인·폐기 승인·배분 판매 모두 1회(409), 반려 시도도 409, 재고·감사·판매 행 불변; 폐기 요청자 본인 승인 403; 배분 판매 취소는 재고를 정확히 1회 복원, 두 번째 취소 409 | ADR-0058·0157·0177, BMD-0017 |
| `test_a_market_risk_raised_to_high_alerts_once_and_a_second_identical_patch_does_not_alert_again` · `test_w4_cases::…[TC-FR-RISK-04-12]` | HIGH 로의 상승만 알림, 같은 값·하락은 알림 없음, FW 에게는 없음 | FR-RISK-04 |
| `test_parallel_approvals_never_double_process_a_disposal_and_never_take_more_stock_than_exists` | 같은 폐기를 4스레드가 새 키로 승인 → [200, 409, 409, 409]·재고 900; 잔량을 넘는 두 폐기를 동시 승인 → [200, 409]·재고 음수 0 | FR-STORE-04, ADR-0055 |
| `test_field_worker_gets_no_money_key_from_any_w4_endpoint_and_is_refused_when_sending_money` | FW 로 W4 읽기 엔드포인트 20개 호출: 응답 본문 재귀 금액 키 0(출수율 `heading_rate_pct` 는 금액이 아님으로 분류), 금액 전송(재해 손실추정액·`storage.MONEY_FIELDS` 전부) 403+저장 0, FO 는 같은 값을 볼 수 있음 | FR-AUTH-04, ADR-0176 §2 |
| `test_stock_equals_the_sum_of_events_after_every_step_of_a_random_event_sequence_and_never_goes_negative` | 무작위 40단계(감모·조정·이동·폐기 요청+승인·배분 판매, 시드 416 고정)마다 **API 가 말하는 재고 = 이벤트 합(독립 오라클)**, 음수 0, **거절은 아무것도 바꾸지 않음**, 거절이 3회 이상 실제로 발생 | FR-STORE-02, ADR-0055 |
| `test_a_lot_is_counted_once_in_the_harvest_committed_quantity` | W3 이중 계산 결함의 수정 증명: 수확 3,800kg·로트 1,000kg 에서 판매가능수량을 900 으로 정정은 409, 1,500 으로 정정은 200(버그가 있으면 하한이 2,000) | RESULT-WO-407 §5-6, WO-409 |
| `test_every_extended_write_is_refused_in_a_closed_month_and_a_closed_season_with_the_close_check_first` | 22개 Extended 쓰기(생육·병해충·AI 조언·재해·품질·등급 승인/반려·로트·폐기 승인/반려·사진 4종·시장위험)가 마감 월에서 409+재오픈 안내, **마감 전에 이미 취소된 기록의 재취소도 `CLOSED_PERIOD`(마감 우선)**, 재오픈 후 성공, 다른 작형의 시즌 마감은 이 작형을 잠그지 않고 이 작형의 시즌 마감은 5개 쓰기를 잠금 | ADR-0178 §1, ADR-0043, FR-WORK-09 |
| `test_the_pending_list_is_membership_only_and_items_follow_each_sources_own_rights` | FO·FM·FW·SM·AM·CO 모두 200; FW·CO 는 빈 목록·금액 키 0; 요청자 본인의 등급 변경은 본인 목록에 없음(ADR-0056); `type=STORAGE_DISPOSAL|DISPOSAL|STORAGE_APPROVE` 모두 같은 폐기 항목, 알 수 없는 type 400; 타 농가 403·무토큰 401 | ADR-0063 항목 4, ADR-0180 §3, QA-D-066 |
| `test_a_prep_account_is_refused_on_the_approval_routes_and_nothing_changes` | 준비 계정(FARM_STARTUP_PREP)의 등급 변경 승인·반려 403, 상태 PENDING 유지 | FR-AUTH-06 |
| `test_the_request_that_would_leave_the_server_holds_only_the_adr_0103_items_and_the_answer_is_marked` | 스텁이 받은 요청 본문의 키 = `{request_no, prompt_version, system, data, max_tokens}` 만, `data` 는 허용 6항목 이내, 전화번호·이름·작형 ID·농가 ID·사용자 ID·피해면적 원값이 **직렬화 문자열에 없음**, 피해면적은 구간 코드(`500_TO_1000`), 응답에 신뢰도·면책 표기, 모델명·토큰·비용·`prompt_text` 키 비노출 | ADR-0103·0158, NFR-PEST-01 |
| `test_without_a_configured_model_the_ai_route_answers_unavailable_and_makes_no_call` | 설정이 비면 스텁 모드 503, `ai_response_log` 행 0 | ADR-0158 |
| `test_the_network_guard_used_by_the_ai_tests_refuses_every_non_loopback_connection` | 소켓 가드(loopback 만 허용 — Windows 이벤트 루프 socketpair) 자체의 작동과 AI 호출 1건의 연결 시도 0 | ADR-0158 |
| `test_photo_limits_pc_limit_and_idempotent_replay_hold_on_every_extended_photo_route` | 4개 사진 라우트(생육·병해충·재해 증빙·폐기 증빙): PC 3장 상한(이미 있는 사진 포함)·합계 5장·6번째 409, 같은 키+같은 파일=같은 `file_id`·1장 저장, 같은 키+다른 파일 409 | ADR-0150·0177 §1 |
| `test_offline_sync_refuses_every_extended_type_and_creates_no_row` | 7개 `sync`/`batch` 경로 4xx, 작업일지 `sync` 에 생육·병해충·재해를 실어도 행 0 | ADR-0065 |
| `test_core_without_the_extended_hooks_behaves_as_in_w3` | 두 훅(`lot_hook`·`profit.register_loss_factors_provider`)을 제거: 일반 작형 판매 201, 로트 작형 판매는 **422**(직판으로 새지 않음)·배분 본문도 422, `loss_factors == []`·`net_profit_amount` 동일, 대시보드 200; 복원 후 정상 | ADR-0180 §1 |
| `test_profit_and_dashboard_of_a_cycle_without_lots_or_disasters_equal_the_w3_shape` | 로트·재해 없음 → `loss_factors == []`; 로트+재해 추가 → 객체(재해 손실 300,000·`disaster_is_estimate=true`)·순이익 불변; 취소하면 W3 형태로 복귀 | ADR-0055, ADR-0180 |
| `test_the_corrected_case_texts_describe_what_the_application_really_does` | 정정한 케이스 문구마다 실제 앱으로 1회씩 증명(GROW-04-07 422, PEST-01-13 `occurred_at` 400, DISASTER-01-05/06 multipart·0장·6장·종료<시작 422, STORE-01-02 선택 생략 201, SALE-03-11 422/409, SALE-03-04 allocations 항목 위반, RISK-02-11 PARTIAL_SALE, DATASRC-01-02 부분 수정) | 케이스를 추측으로 고치지 않기 위한 증거 |
| `test_w4_list_and_rollup_endpoints_do_not_issue_one_query_per_row` | 16개 W4 목록·집계 엔드포인트의 SQL 문 수가 행 40개 증가에도 +1 이내(N+1 없음) | QA 헌장(성능) |
| `test_w4_static` 11건 | Core→Extended import 허용 목록(`approvals/sources.py` 3개만, QA-D-078), sales·profit·dashboard·harvest 는 Extended import 0 + 훅 존재, Core SQL 이 Extended 테이블을 읽는 곳은 2곳(harvest `committed_quantity`·sales `_has_live_lot`)뿐이고 쓰기 0, 승인 소스 단일 import 지점, 승인 라우트 4개 `IdempotentRoute`+권한 코드+운영 계정 게이트, 실호출 잠금(`DATA_COLLECTION_OPT_OUT_VERIFIED=False`), 저장소에 키·모델명 값 0, Extended 모듈·`data_source` 의 HTTP/소켓/스케줄러 import 0(시장가 자동 수집 경로 없음) | ADR-0180 §1, ADR-0158, ADR-0002 |
| `test_w4_cases` 13건 | §9 의 신규 케이스(TC-FR-RISK-01-17~23, RISK-04-12·13, DATASRC-01-11~13, TC-DB-12) | RESULT-WO-410·411·412 의 NEW-* 제안 |

## 4. 변이 검증 (구현을 **복사본**에서 임시 무력화 → 해당 테스트가 실패해야 함; 작업 트리 불변, scratchpad `mutrepo/`)
| # | 주입한 결함(복사본) | 결과 | 처음 실패한 테스트 |
|---|---|---|---|
| M01 | growth: stage-required items no longer checked (ADR-0078) | **탐지** | `test_stage_required_items_missing_is_422_required_by_stage[TILLERING-partial0-missing0-TC-` |
| M02 | quality_change: requester may approve own change (ADR-0056) | **탐지** | `test_the_requester_cannot_approve_his_own_change_even_holding_the_approval_right[TC-FR-QUA` |
| M03 | storage: a PENDING disposal is counted in the stock (ADR-0104/0155) | **탐지** | `test_the_lot_view_shows_the_deduction_after_the_approval[TC-FR-STORE-04-02-IT]` |
| M04 | storage: stock-in limit removed (ADR-0055) | **탐지** | `test_entry_limit_is_marketable_minus_core_sales_minus_existing_lots` |
| M05 | sales_lot: allocation sum check removed (FR-SALE-03) | **탐지** | `test_a_4xx_is_not_stored_so_the_corrected_body_can_use_the_same_key[TC-FR-` |
| M06 | profit: loss_factors subtracted from the net profit (ADR-0055 double deduction) | **탐지** | `test_loss_and_approved_disposal_reduce_the_stock_and_show_as_loss_factors_without_a_second` |
| M07 | pest_ai: the raw damaged area leaves the server (ADR-0103 whitelist loosened) | **탐지** | `test_the_stub_receives_only_the_allowed_items[TC-FR-PEST-02-09-IT]` |
| M08 | market_risk: HIGH alert no longer goes to the SALES_MANAGER | **탐지** | `test_high_notifies_sales_manager_farm_manager_and_owner_once[TC-FR-RISK-04-10-IT]` |
| M09 | disaster: close check removed (ADR-0043) | **탐지** | `test_create_in_a_closed_period_is_409_with_reopen_guidance 외 2건(재실행, 아래 주)` |
| M10 | quality_change: approve/reject routes lose IdempotentRoute (ADR-0058) | **탐지** | `test_the_four_w4_approval_routes_are_idempotent_routes_in_the_linter_list` |
| M11 | growth: photo limit raised to 50 (ADR-0150) | **탐지** | `test_total_of_five_and_the_sixth_is_409` |
| M12 | disaster: FIELD_WORKER money fields no longer recognised (ADR-0176) | **탐지** | `test_field_worker_sending_the_loss_estimate_is_403_and_never_sees_it[TC-FR-DISASTER-01-18-` |
| M13 | approvals: non-approvers get 403 again (QA-D-066 regression) | **탐지** | `test_roles_without_any_sales_right_get_an_empty_list[TC-FR-SALE-04-05-IT-FIELD_WORKER]` |
| M14 | harvest: committed quantity counts a lot twice again (WO-409 fix reverted) | **탐지** | `test_a_registered_lot_counts_once_in_the_harvest_floor[TC-FR-HARV-05-13-IT]` |
| M15 | storage_disposal: requester may approve own disposal (ADR-0056) | **탐지** | `test_the_requester_cannot_approve_or_reject_his_own_disposal[FARM_MANAGER-TC-FR-STORE` |
| M16 | sales: a cycle with a live lot may be sold without allocation (ADR-0055) | **탐지** | `test_two_lots_and_a_lot_sale_are_counted_once_each[TC-FR-HARV-05-13-IT]` |

**탐지율 16/16.** 필수 항목 제거(GROW 단계별 필수)·등급 승인 요청자 검사 제거·DISPOSAL 승인 전 잔량 반영·입고 한도 제거·배분 합계 검사 제거·`loss_factors` 순이익 차감·마스킹 화이트리스트 완화·HIGH 알림 수신자 변경에 더해 마감 검사 제거·승인 라우트 멱등 제거·사진 상한 완화·FW 금액 필드 인식 제거·승인 대기 403 회귀·수확 이중 계산 복귀·폐기 요청자 본인 승인·로트 작형 직판 허용까지 16종. **러너 결함 1건**: M09 의 첫 주입이 파일을 비워 버려(내 `open(p,"w")` 가 읽기보다 먼저 파일을 잘랐다) 테스트가 ImportError 로 실패 — 이유가 틀린 탐지이므로 폐기하고 러너를 고쳐 다시 실행했다(`disaster/test_disaster_log_write.py` 의 마감 2건과 내 마감 매트릭스가 실패). 모든 주입은 `scratchpad/mutrepo/`(복사본) 에서만 이루어졌고 실행마다 `backend/app` 을 원본에서 다시 복사해 복원했다. 작업 트리는 변경 0.

## 5. Core 비의존·NULL-safe 역방향 점검 (공통 점검 1~3)
- **정적(코드 import)**: Core 모듈이 Extended 모듈을 import 하는 곳은 `approvals/sources.py` 한 곳(`pest_ai`·`quality_change`·`storage_disposal`)뿐이다. ADR-0180 §1 의 허용 예외(① `sales` 로트 훅 ② `profit`·`dashboard` loss_factors)는 **훅으로 구현되어 import 0** 이다(`sales/lot_hook.py`, `profit.register_loss_factors_provider`) — 예외 2건은 허용 범위 안이고, `approvals` 의 3개 import 는 W4_ORDER 공유 파일 예외이지만 ADR 허용 목록에는 없다 → **QA-D-078**(Low, 설계 후속). 허용 목록을 테스트에 명시(`ALLOWED_CORE_TO_EXTENDED_IMPORTS`)했고 그 밖은 실패한다.
- **정적(SQL)**: Core 모듈의 Extended 테이블 읽기는 `harvest/service.py::committed_quantity`(`sales_lot_allocation`·`storage_lot`·`inventory_txn`)와 `sales/service.py::_has_live_lot`(`storage_lot`) 두 곳, 모두 읽기 전용 SELECT(QA-D-070 수용 유지). 쓰기·FK·JOIN 필수 의존 0.
- **훅 미등록 환경**(`test_core_without_the_extended_hooks_behaves_as_in_w3`): 일반 작형 판매 정상, 로트 작형 판매 422(직판으로 새지 않음), `loss_factors == []`·순이익 동일. WO-409 가 적은 한계 — 훅이 없으면 배분된 판매의 PATCH/취소를 식별할 수 없어 Core 방식으로 진행 — 는 **앱이 항상 훅을 등록**하므로 실사용 불가이고 훅 제거 테스트 환경에서만 해당(수용).
- **Extended 행 0 에서 W3 전 케이스 통과**: 전체 실행에서 W3 폴더(harvest·sales·settlement·payment·cost·profit·dashboard·close_period·approvals…)는 각자 임시 스키마에서 Extended 테이블이 비어 있는 채로 통과했다(최초 실행 7088 통과의 일부). 테이블 DROP 실험은 하지 않았다(WO-316 §4: `search_path` 가 public 으로 폴백해 운영 `public` 을 읽게 됨 — **하지 않음, public 접근 0**).
- **`harvest.committed_quantity` 이중 계산 수정 증명**: `test_a_lot_is_counted_once_in_the_harvest_committed_quantity`(수확 3,800 / 로트 1,000: 900 정정 409·1,500 정정 200) + `sales_lot/test_harvest_committed_once.py` 2건, 변이 M14(복귀)를 두 곳 모두 탐지.

## 6. W4 필수 점검 9개 요약
| # | 점검 | 결과 | 증거 |
|---|---|---|---|
| 1 | Core 비의존(NULL-safe 역방향) | 통과(QA-D-078 Low) | §5 |
| 2 | WO-409 판매 훅 | 통과 — 훅 미등록 시 로트 작형 422, 등록 시 배분 판매·수정·취소가 재고(잔량=사건 합)와 일치(무작위 40단계), W3 `sales` 테스트 변경분 = **1건**(로트 작형 409→422, `test_sales_create.py`; `git diff` 대조) | 흐름·불변식 테스트, 변이 M05·M16 |
| 3 | WO-407 손익 배선 | 통과 — 로트·재해 없으면 W3 응답과 동일(`[]`), 있으면 `loss_factors` 객체 + `net_profit_amount` 불변, 취소하면 복귀 | 흐름·parity 테스트, 변이 M06 |
| 4 | 승인 API 규약 | 통과 — 4개 라우트 `IdempotentRoute`+권한 코드+`require_operational_account`, 새 키 재시도 이중 처리 0, 요청자≠승인자 403(양쪽 모듈), 준비 계정 403, 병렬 승인 안전. 린터 목록에 reject 2건 추가 | 정적·흐름·병렬 테스트, 변이 M02·M10·M15 |
| 5 | AI(WO-403) | 통과 — 모든 테스트가 스텁 LLM, 소켓 가드, 요청 본문 키 집합이 ADR-0103 허용 6항목 이내(+request_no 등 고정 키), 값 마스킹(전화·이름·ID·원값 면적), 저장소에 키·모델명 값 0, 설정이 비면 스텁 모드 503, 응답에 신뢰도·면책 표기, 실호출 잠금 | `test_w4_static`·`test_w4_gate` AI 3건, 변이 M07 |
| 6 | FIELD_WORKER | 통과 — W4 엔드포인트 응답 재귀 금액 키 0, 금액 전송 403(ADR-0176; 명세 422 와 케이스 "무시/403" 중 403), 단 **`authz_xcut` 횡단 케이스는 W4 해석기 부재로 빨강**(QA-D-081) | `test_w4_gate` FW 테스트, 변이 M12 |
| 7 | 마감 잠금 | 통과 — 22개 쓰기가 월 마감에서 409 `CLOSED_PERIOD`+"재오픈", 마감 우선(재취소도), 재오픈 후 성공. **판정 기준일(업무일)은 RESULT 가정과 일치**: 생육 `observed_date`, 병해충 `occurred_date`(AI 조언 포함), 재해 `start_date`(정정은 기존·새 월), 품질 `test_date`(등급 변경·승인·반려 포함), 로트 `stored_at`·사건 `txn_date`, 폐기 `txn_date`, 시장위험 `observed_date` — `close_guard.assert_open` 호출 인자를 코드에서 전수 대조 | 흐름·마감 매트릭스, 변이 M09 |
| 8 | 사진 규약 | 통과 — 5장 상한·PC 3장 409·같은 키 재생(같은 `file_id`)·다른 파일 409, 오프라인 `sync` 로 Extended 거부 | `test_w4_gate` 사진·sync 테스트, 변이 M11 |
| 9 | 케이스 불일치 4건 | 아래 §7 | |

## 7. 사전 식별 케이스·명세 불일치 최종 판정 (공통 점검 9)
| # | 대상 | 케이스(원문) | 명세·ADR | 구현 | **최종 판정·근거** |
|---|---|---|---|---|---|
| (a) | `TC-FR-RISK-04-10` 알림 수신자 | SM·FM 에게만 | 명세 v1.10 HG-19: FARM_OWNER 추가, ADR-0180 §3 | `ALERT_ROLES = (SM, FM, FO)` | **케이스 정정**: SM·FM·FO 각 1건(계정 구성원만), FW 없음·기준 미만 없음. 수신자는 `rules.ALERT_ROLES` 한 곳; `TC-FR-RISK-04-13` 이 계정 구성원 집합을 독립 SQL 로 검증, 변이 M08 탐지 |
| (b) | `TC-FR-SALE-03-11`(422)·`SALE-03-13`(422) vs 명세 §6 '로트 잔량 초과 409' | 합계≠판매수량 / 로트 A 700kg → 422 | 명세 §6·ADR-0180 §3: 잔량 초과 409, 합계 불일치·중복·무효 로트 422 | 잔량 초과 409 `CONFLICT`, 나머지 422 | **SALE-03-11 정정**(합계 불일치·중복·무효=422, 잔량 초과=409). **SALE-03-13 는 변경 없음**(로트 작형 배분 없는 판매 422 — 구현과 일치). 증거 `test_the_corrected_case_texts…` |
| (c) | `TC-FR-DISASTER-01-18` 'FW 손실추정액 무시/403' vs 명세 §0.0.9 422 vs ADR-0176 §2 403 | 무시/403 | ADR-0176 §2(후행): 403 | 403 `PERMISSION_DENIED` + `field_errors[estimated_loss_amount].code=money_not_allowed`, 저장 0 | **케이스 정정**: 403(무시·422 아님). API 명세 Extended §0.0.9 의 "422" 문구는 설계 후속(§11). POST·PATCH 모두 증명(`test_w4_gate` FW 테스트, 변이 M12) |
| (d) | `GET /approvals/pending` `type` 값(`STORAGE_DISPOSAL` vs `STORAGE_APPROVE`)과 QA-D-066 비권한자(403 vs 빈 목록)가 `QUAL-04-13`·`STORE-04-14` 에 미치는 영향 | QUAL-04-13·STORE-04-14: "허용 -/거부 7종 전부"(자기모순) | ADR-0063 항목 4·ADR-0180 §3: 빈 목록, type 은 명세 값 | 소속 구성원 200+빈 목록, 타 농가 403; 쿼리 type 별칭 허용·**응답 type 은 `STORAGE_APPROVE`** | **QA-D-066 종결(비권한 구성원 = 200+빈 목록)**. 케이스 5행(SALE-04-05·AUTH-22-13·SETTLE-01-05·QUAL-04-13·STORE-04-14)을 같은 문구로 통일 정정. type 응답 값 불일치는 **QA-D-082(Low, 설계 후속)** — 쿼리 별칭은 증명, 응답 값은 명세 개정 필요 |

### 그 밖의 케이스 정정(원문 보존·사유는 Spec_Ref, 41행)
| TC | 요지(변경 사유, Spec_Ref 에 전문) |
|---|---|
| TC-FR-SALE-04-05(IT) | ADR-0063 항목 4("승인 권한이 없으면 빈 목록, 403 아님")·ADR-0180 §3(비권한자의 GET /approvals/pending 은 빈 목록)·RESULT-WO-413 §①(소속 구성원 200, 소속 없음·타 농가 403, 무토큰 401, QA-D-066 해소). WO-316 이 구현 현황(SALES_VIEW 선언 → FW·CO·SA 403)에 맞춰 둔 정… |
| TC-FR-AUTH-22-13(IT) | ADR-0063 항목 4("승인 권한이 없으면 빈 목록, 403 아님")·ADR-0180 §3(비권한자의 GET /approvals/pending 은 빈 목록)·RESULT-WO-413 §①(소속 구성원 200, 소속 없음·타 농가 403, 무토큰 401, QA-D-066 해소). WO-316 이 구현 현황(SALES_VIEW 선언 → FW·CO·SA 403)에 맞춰 둔 정… |
| TC-FR-SETTLE-01-05(IT) | ADR-0063 항목 4("승인 권한이 없으면 빈 목록, 403 아님")·ADR-0180 §3(비권한자의 GET /approvals/pending 은 빈 목록)·RESULT-WO-413 §①(소속 구성원 200, 소속 없음·타 농가 403, 무토큰 401, QA-D-066 해소). WO-316 이 구현 현황(SALES_VIEW 선언 → FW·CO·SA 403)에 맞춰 둔 정… |
| TC-FR-QUAL-04-13(IT) | ADR-0063 항목 4("승인 권한이 없으면 빈 목록, 403 아님")·ADR-0180 §3(비권한자의 GET /approvals/pending 은 빈 목록)·RESULT-WO-413 §①(소속 구성원 200, 소속 없음·타 농가 403, 무토큰 401, QA-D-066 해소). WO-316 이 구현 현황(SALES_VIEW 선언 → FW·CO·SA 403)에 맞춰 둔 정… |
| TC-FR-STORE-04-14(IT) | ADR-0063 항목 4("승인 권한이 없으면 빈 목록, 403 아님")·ADR-0180 §3(비권한자의 GET /approvals/pending 은 빈 목록)·RESULT-WO-413 §①(소속 구성원 200, 소속 없음·타 농가 403, 무토큰 401, QA-D-066 해소). WO-316 이 구현 현황(SALES_VIEW 선언 → FW·CO·SA 403)에 맞춰 둔 정… |
| TC-FR-QUAL-03-02(IT) | Permission 매핑표 v1.12·역할권한매트릭스 v1.11·DDL 18 시드(권한 매트릭스 테스트가 라우트×7역할로 검증); 원문 "허용 역할 - / 거부 역할 7종 전부"는 같은 FR 의 HAPPY 케이스(권한 보유 역할 2xx)와 자기모순인 생성 결함; RESULT-WO-405 §5-2 |
| TC-FR-RISK-02-07(IT) | Permission 매핑표 v1.12·역할권한매트릭스 v1.11·DDL 18 시드(권한 매트릭스 테스트가 라우트×7역할로 검증); 원문 "허용 역할 - / 거부 역할 7종 전부"는 같은 FR 의 HAPPY 케이스(권한 보유 역할 2xx)와 자기모순인 생성 결함; RESULT-WO-411 §5-2 |
| TC-FR-STORE-02-09(IT) | Permission 매핑표 v1.12·역할권한매트릭스 v1.11·DDL 18 시드(권한 매트릭스 테스트가 라우트×7역할로 검증); 원문 "허용 역할 - / 거부 역할 7종 전부"는 같은 FR 의 HAPPY 케이스(권한 보유 역할 2xx)와 자기모순인 생성 결함; RESULT-WO-407 §5-4 |
| TC-FR-STORE-03-03(IT) | Permission 매핑표 v1.12·역할권한매트릭스 v1.11·DDL 18 시드(권한 매트릭스 테스트가 라우트×7역할로 검증); 원문 "허용 역할 - / 거부 역할 7종 전부"는 같은 FR 의 HAPPY 케이스(권한 보유 역할 2xx)와 자기모순인 생성 결함; RESULT-WO-407 §5-4(손익 요약은 PROFIT_VIEW) |
| TC-FR-DISASTER-02-03(IT) | Permission 매핑표 v1.12·역할권한매트릭스 v1.11·DDL 18 시드(권한 매트릭스 테스트가 라우트×7역할로 검증); 원문 "허용 역할 - / 거부 역할 7종 전부"는 같은 FR 의 HAPPY 케이스(권한 보유 역할 2xx)와 자기모순인 생성 결함; RESULT-WO-404 §5-2 |
| TC-FR-GROW-01-10(IT) | API명세 Core §15·ADR-0157: GET /files/{file_id} 는 라우트가 Permission 을 선언하지 않고 소유 기록의 조회 권한을 서비스에서 판정(린터 NO_PERMISSION_ROUTES 사유 명시); 허용/거부 역할은 파일이 속한 기록의 조회 권한(생육 GROWTH_VIEW: FO·FM·FW·CO, 재해 DISASTER_VIEW: FO·FM·F… |
| TC-FR-DISASTER-01-13(IT) | API명세 Core §15·ADR-0157: GET /files/{file_id} 는 라우트가 Permission 을 선언하지 않고 소유 기록의 조회 권한을 서비스에서 판정(린터 NO_PERMISSION_ROUTES 사유 명시); 허용/거부 역할은 파일이 속한 기록의 조회 권한(생육 GROWTH_VIEW: FO·FM·FW·CO, 재해 DISASTER_VIEW: FO·FM·F… |
| TC-FR-GROW-04-07(IT) | ADR-0078 §3·API명세 Extended §1(단계별 필수 항목 누락·범위 위반은 422 VALIDATION_FAILED, 코드 REQUIRED_BY_STAGE/OUT_OF_RANGE)·ADR-0056(측정값 최소 1개, 없으면 400)·RESULT-WO-401 §5-1·2; 후행 명세·ADR 우선(ADR-0180 §3) |
| TC-FR-GROW-04-08(UT) | ADR-0078 §3·API명세 Extended §1(단계별 필수 항목 누락·범위 위반은 422 VALIDATION_FAILED, 코드 REQUIRED_BY_STAGE/OUT_OF_RANGE)·ADR-0056(측정값 최소 1개, 없으면 400)·RESULT-WO-401 §5-1·2; 후행 명세·ADR 우선(ADR-0180 §3) |
| TC-FR-GROW-01-02(IT) | ADR-0056(측정값 최소 1개)·ADR-0078; 본문 예가 측정값 없이 작형·단계·조사일만 있어 자기 규칙과 모순; RESULT-WO-401 §5-2 |
| TC-FR-GROW-03-01(IT) | ADR-0056(측정값 최소 1개)·ADR-0078; 본문 예가 측정값 없이 작형·단계·조사일만 있어 자기 규칙과 모순; RESULT-WO-401 §5-2 |
| TC-FR-GROW-04-01(IT) | ADR-0056(측정값 최소 1개)·ADR-0078; 본문 예가 측정값 없이 작형·단계·조사일만 있어 자기 규칙과 모순; RESULT-WO-401 §5-2 |
| TC-FR-PEST-01-13(IT) | API명세 Extended POST /pest-logs·DDL(occurred_date)·RESULT-WO-402 §5-1; 알 수 없는 필드는 400 |
| TC-FR-PEST-01-01(IT) | severity_level ∈ LOW/MEDIUM/HIGH(ADR-0056, DB CHECK)·ADR-0159(작형 ID 는 합성 문자열, UUID 아님); 본문 예 severity_level 자리표시값은 CHECK 위반; RESULT-WO-402 §5-1·2 |
| TC-FR-PEST-01-07(IT) | API명세 Extended POST /pest-logs/{id}/photos(multipart: file 이미지, description, channel MOBILE|PC); 본문 예의 자리표시값은 형식 위반; RESULT-WO-402 §5-2 |
| TC-FR-PEST-01-08(IT) | API명세 Extended POST /pest-logs/{id}/photos(multipart: file 이미지, description, channel MOBILE|PC); 본문 예의 자리표시값은 형식 위반; RESULT-WO-402 §5-2 |
| TC-FR-PEST-04-09(IT) | RESULT-WO-402 §5-3: DDL 18 시드에는 후보코드 RICE-DISEASE-* 가 없다(PEST_TYPE 시드: 대분류 2 + 상세 9); Core 코드 관리 API 재사용(FR-MASTER-03) |
| TC-FR-DISASTER-01-05(IT) | API명세 Extended §0.0.9·ADR-0104(재해 등록 증빙 1~5장은 multipart)·RESULT-WO-404 §5-2 |
| TC-FR-DISASTER-01-06(IT) | API명세 Extended §0.0.9·ADR-0104(재해 등록 증빙 1~5장은 multipart)·RESULT-WO-404 §5-2 |
| TC-FR-DISASTER-01-02(IT) | API명세 Extended §0.0.9·ADR-0104(재해 등록 증빙 1~5장은 multipart)·RESULT-WO-404 §5-2·PATCH 는 crop_cycle_id 제외 부분 수정(명세 "위 필드(crop_cycle_id 제외) + reason"); 증빙은 별도 엔드포인트 |
| TC-FR-DISASTER-01-03(IT) | PATCH 부분 수정 규칙(WO 공통, HARV-05-02 정정 선례)·RESULT-WO-404 §5-2; crop_cycle_id 는 PATCH 불가라 필수 제거 단계는 PATCH 의미와 모순 |
| TC-FR-DISASTER-01-12(IT) | API명세 Extended §0.0.9·ADR-0104(재해 등록 증빙 1~5장은 multipart)·RESULT-WO-404 §5-2(증빙 추가는 multipart: file, description, channel) |
| TC-FR-DISASTER-01-18(IT) | ADR-0176 §2(후행 결정: 현장작업자의 금액 전송은 403)·ADR-0180 §3·RESULT-WO-404 §5-2(명세 §0.0.9 의 422 와 케이스의 "무시/403" 중 403 확정) |
| TC-FR-STORE-01-02(IT) | API명세 Extended §9(lot_code 자동 부여·location·unit·stored_at 선택)·RESULT-WO-407 §5-4 |
| TC-FR-STORE-02-13(IT) | API명세 Extended §9: 재고 사건 생성은 POST /storage-lots/{id}/transactions(INBOUND·LOSS·ADJUSTMENT)·/transfers(TRANSFER), OUTBOUND 는 로트 배분 판매(POST /sales-logs allocations), DISPOSAL 은 POST /storage-lots/{id}/disposals(승… |
| TC-FR-SALE-03-11(IT) | API명세 Extended §6(로트 잔량 초과 409)·ADR-0180 §3(잔량 초과는 명세 기준 409, 합계 불일치·중복·무효 로트는 422)·RESULT-WO-409 §5-2; 후행 결정 우선 |
| TC-FR-SALE-03-03(IT) | ADR-0055·API명세 Extended §6·RESULT-WO-409 §5-6: POST /sales-logs 본문 예는 Core 단순모델(로트 없음) 문구; 로트 작형은 allocations 필수 |
| TC-FR-SALE-03-04(IT) | RESULT-WO-409 §5-6: 로트 모드 본문의 allocations 항목 형식 위반도 검증 대상 |
| TC-FR-RISK-01-03(IT) | API명세 Extended v1.10 §12(POST /market-risks: risk_type CHECK·price_source_id 필수(HG-17)·risk_level 선택)·DDL CHECK·RESULT-WO-411 §5-5 |
| TC-FR-RISK-04-04(IT) | API명세 Extended v1.10 §12(POST /market-risks: risk_type CHECK·price_source_id 필수(HG-17)·risk_level 선택)·DDL CHECK·RESULT-WO-411 §5-5 |
| TC-FR-RISK-02-11(IT) | DDL CHECK(decision_action ∈ SELL_NOW·HOLD_STORAGE·PARTIAL_SALE·REVIEW_CONTRACT)·API명세 Extended §12; 케이스의 SPLIT_SALE 은 DB 값이 아님; RESULT-WO-411 §5-3 |
| TC-FR-RISK-04-10(IT) | API명세 Extended v1.10(HG-19: 알림 수신자에 FARM_OWNER 포함)·ADR-0180 §3·RESULT-WO-411 §5-4(rules.ALERT_ROLES = SALES_MANAGER, FARM_MANAGER, FARM_OWNER); 원문 "SM·FM 에게만"은 명세 v1.10 이전 문구 |
| TC-FR-DATASRC-02-02(IT) | DDL 18 시드(DATA_SOURCE_VIEW: FO·FM·SM·AM·CO·SA)·API명세 Extended §7(조회는 VIEW)·DATASRC-02-06(일반 사용자도 조회 가능)·W1 MASTER 케이스 정정 선례; RESULT-WO-410 §5-1 |
| TC-FR-DATASRC-01-02(IT) | API명세 Extended v1.10 §7·RESULT-WO-410 §5-2·3: PATCH 는 부분 수정(생략=변경 없음, 명시적 null·빈 문자열 400, 변경 0건 400); 본문 예 source_url 자리표시값은 URL 형식 검증(http(s))과 충돌 |
| TC-FR-DATASRC-01-04(IT) | API명세 Extended v1.10 §7·RESULT-WO-410 §5-3: source_url 은 http(s) URL(host 필수), 본문 예 자리표시값(테스트)은 형식 위반 |
| TC-FR-DATASRC-01-05(IT) | API명세 Extended v1.10 §7 POST 필수 강화(source_org·source_name·source_url(http(s))·license_type·usage_scope·checked_at·restriction_note)·RESULT-WO-410 §5-3 |


## 8. PD-17 재지정 (Extended FE SCREEN 골격, 18행)
| TC | FR | 변경 전 대상 화면 | 변경 후 대상 화면 |
|---|---|---|---|
| TC-FR-GROW-01-11(E2E) | FR-GROW-01 | SCR-GROW-01, SCR-GROW-02, SCR-GROW-M-01 | SCR-GROW-M-01, SCR-GROW-01 |
| TC-FR-GROW-02-04(E2E) | FR-GROW-02 | SCR-GROW-01, SCR-GROW-02, SCR-GROW-M-01 | SCR-GROW-02 |
| TC-FR-GROW-03-04(E2E) | FR-GROW-03 | SCR-GROW-01, SCR-GROW-02, SCR-GROW-M-01 | SCR-GROW-M-01 |
| TC-FR-PEST-01-10(E2E) | FR-PEST-01 | SCR-PEST-01, SCR-PEST-02, SCR-PEST-M-01 | SCR-PEST-M-01, SCR-PEST-01 |
| TC-FR-PEST-02-05(E2E) | FR-PEST-02 | SCR-PEST-01, SCR-PEST-02, SCR-PEST-M-01 | SCR-PEST-M-01, SCR-PEST-02 |
| TC-FR-PEST-03-06(E2E) | FR-PEST-03 | SCR-PEST-01, SCR-PEST-02, SCR-PEST-M-01 | SCR-PEST-M-01, SCR-PEST-02 |
| TC-FR-DISASTER-02-04(E2E) | FR-DISASTER-02 | SCR-DISASTER-01, SCR-DISASTER-M-01 | SCR-DISASTER-01 |
| TC-FR-QUAL-01-08(E2E) | FR-QUAL-01 | SCR-QUAL-01, SCR-QUAL-02 | SCR-QUAL-01 |
| TC-FR-QUAL-02-04(E2E) | FR-QUAL-02 | SCR-QUAL-01, SCR-QUAL-02 | SCR-QUAL-01 |
| TC-FR-QUAL-03-04(E2E) | FR-QUAL-03 | SCR-QUAL-01, SCR-QUAL-02 | SCR-QUAL-01 |
| TC-FR-QUAL-04-14(E2E) | FR-QUAL-04 | SCR-QUAL-01, SCR-QUAL-02 | SCR-QUAL-02 |
| TC-FR-STORE-01-08(E2E) | FR-STORE-01 | SCR-STORE-01, SCR-STORE-02, SCR-STORE-03 | SCR-STORE-01 |
| TC-FR-STORE-02-10(E2E) | FR-STORE-02 | SCR-STORE-01, SCR-STORE-02, SCR-STORE-03 | SCR-STORE-02 |
| TC-FR-STORE-03-04(E2E) | FR-STORE-03 | SCR-STORE-01, SCR-STORE-02, SCR-STORE-03 | SCR-STORE-01 |
| TC-FR-STORE-04-15(E2E) | FR-STORE-04 | SCR-STORE-01, SCR-STORE-02, SCR-STORE-03 | SCR-STORE-M-01, SCR-STORE-03 |
| TC-FR-SALE-03-08(E2E) | FR-SALE-03 | SCR-SALE-01, SCR-SALE-02, SCR-SALE-03 | SCR-SALE-01, SCR-SALE-02 |
| TC-FR-RISK-01-11(E2E) | FR-RISK-01 | SCR-RISK-01, SCR-RISK-M-01 | SCR-RISK-01 |
| TC-FR-RISK-02-08(E2E) | FR-RISK-02 | SCR-RISK-01, SCR-RISK-M-01 | SCR-RISK-01 |

근거: 화면설계명세서 Extended v1.15 §1 "관련 FR" 열과 각 화면 절의 FR 표기, Core v1.33 의 SCR-SALE-01/02·SCR-MASTER-04·SCR-NOTIF-01 절(FR-SALE-03 은 SCR-SALE-01·02 두 화면, SCR-SALE-03 은 FR-SALE-05, FR-DATASRC-01 은 SCR-MASTER-04, FR-RISK-04 는 SCR-NOTIF-01 도 포함). 케이스 수 불변, Title·Spec_Ref·Status 만 변경, 원문 Spec_Ref 는 새 Spec_Ref 앞에 보존, 상태 `Redefined(PD-17; 대상 화면 재지정)`.
**보류(화면 설계서가 FR 을 직접 표기하지 않음, 현 대상 화면 유지)**: GROW-04-04, PEST-04-06, DISASTER-04-06, DISASTER-05-06, QUAL-05-06, QUAL-06-06, DATASRC-02-03(현재 SCR-MASTER-04·SCR-RISK-01·SCR-RISK-M-01 로 이미 요청 화면과 일치 확인). **확인(변경 없음)**: FR-SALE-08 → SCR-SALE-01, FR-RISK-04-07 → SCR-RISK-01·M-01·SCR-NOTIF-01, DATASRC·RISK FE 는 SCR-MASTER-04·SCR-RISK-01·M-01 매핑 유효.
**OFFLINE 골격 13행 보류**: 모바일 입력 화면이 없는 FR(GROW-02·04, PEST-04, DISASTER-02·04·05, STORE-01·02·03, RISK-01·02, DATASRC-02, 그 밖 FE 없는 FR)의 "모바일 — 네트워크 불안정 시 입력 보존·재시도"는 ADR-0065(생육·병해충·재해·폐기 등록은 온라인 전용, 오프라인 큐 없음)와 모바일 입력 화면 부재로 의미가 모호하다. 구현 WO(FE)가 "해당 없음" 근거를 RESULT 에 올려야 하며 qa 가 재정의하지 않았다(W3 HELD-OFFLINE 와 같은 처리).

## 9. 신규 케이스 13행
| 제안 ID(구현 WO) | 정식 ID | 형 | 시험 |
|---|---|---|---|
| NEW-RISK-CLOSE-01(WO-411) | TC-FR-RISK-01-17(IT) | CLOSED | `test_w4_cases` |
| NEW-RISK-FWMONEY-01(WO-411) | TC-FR-RISK-01-18(IT) | PERM | `test_w4_cases` |
| NEW-RISK-SYNC-01(WO-411) | TC-FR-RISK-01-19(IT) | ACCEPT | `test_w4_cases` |
| NEW-RISK-SCOPE-01(WO-411) | TC-FR-RISK-01-20(IT) | PERM | `test_w4_cases` |
| NEW-RISK-FARM-01(WO-412) | TC-FR-RISK-01-21(IT) | ACCEPT | `test_w4_cases` |
| NEW-RISK-FARM-02(WO-412) | TC-FR-RISK-01-22(IT) | PERM | `test_w4_cases` |
| NEW-RISK-FARM-03(WO-412) | TC-FR-RISK-01-23(IT) | VALID | `test_w4_cases` |
| NEW-RISK-ALERT-01(WO-411) | TC-FR-RISK-04-12(IT) | ACCEPT | `test_w4_cases` |
| NEW-RISK-FARM-04(WO-412) | TC-FR-RISK-04-13(IT) | ACCEPT | `test_w4_cases` |
| NEW-DB-29-01(WO-412) | TC-DB-12(IT) | SCHEMA | `test_w4_cases` (DDL 1~28 적용 → 모호한 행 → DDL 29 가드가 중단·새 열 없음 → 행 정리 → 재적용·백필·NOT NULL·열·시드 확인, 임시 스키마) |
| NEW-DATASRC-LOCK-01(WO-410) | TC-FR-DATASRC-01-11(IT) | STALE | `test_w4_cases` |
| NEW-DATASRC-ID-01(WO-410) | TC-FR-DATASRC-01-12(IT) | ACCEPT | `test_w4_cases` |
| NEW-DATASRC-SEL-01(WO-410) | TC-FR-DATASRC-01-13(IT) | ACCEPT | `test_w4_cases` |

구현 WO 가 제안한 `NEW-*` 가 **테스트 파일 이름에 남아 있는지 검색**했다(`grep -rn "NEW-" tests/backend tests/qa`): W3 의 낡은 docstring 2건(`test_auth_me_business_type.py`·`test_settlement_list.py`, 이미 정식 ID 로 이름이 바뀐 뒤의 설명)뿐이고 W4 WO 의 테스트 이름에는 `NEW-*` 가 없다(W4 WO 는 추가 테스트를 **기존 TC-ID 에 포함**시켰다). 따라서 QA-D-074 방식의 결함은 없다. 그 대신 제안 중 **테스트가 아예 없던 것**(WO-412 는 임시 스크립트로 확인한 뒤 삭제, WO-410·411 의 NEW-* 는 기존 케이스 이름 아래 묶임)은 qa 가 위 13건의 테스트를 직접 작성했다. 구현 WO 가 제안한 나머지 "케이스 추가 제안"(PATCH 정정 = FR-AUTH-25 W5, 마감·사진·FW 본인 기록 등)은 이미 기존 TC-ID 이름의 테스트로 존재하며(자기보고), 이름 정합 검사(`trace_check`)는 결함 0 이다.

## 10. trace_check · 매트릭스(qa 만 갱신, 상태 열)
- `python scripts/trace_check.py`(dry-run, 최종 JUnit 반영): 결함 **3건 — Core FR-MASTER-08·FR-AUTH-04·FR-AUTH-12 "연결된 테스트 중 일부 Failing"**(= 최종 JUnit 의 backend 소유 실패 5건 TC-FR-MASTER-08-06, AUTH-04-01/04, AUTH-12-01/04; QA-D-079~081). W4 로 생긴 Extended 결함은 0. 내 하네스 3건은 수정으로 해소(첫 실행 JUnit 은 이름에 `first` 가 있어 trace 에서 제외되는 이력).
- `trace_check.py --write`: `matrix.csv` **30행** 변경 — ① Core 3행 Test `Passing→Failing`·Overall `Done→Blocked`(위 3 FR; 빨강은 빨강, backend 수정·재실행 뒤 복구) ② Extended **27 FR** BE `Not Started→Done`(`@trace` 반영)·Overall `Not Started→In Progress`(FE 층 Not Started 이므로 **Done 전환 없음**) ③ `Test_IDs` 3행(DATASRC-01·RISK-01·RISK-04, 추가 13행 카탈로그 파생). 구조 열(`FR_Title`·`API`·`FE_Screen`·`DB_Tables` 등) 변경 0. FR-QUAL-05·06 은 `@trace` 가 없어 BE Not Started 로 남음(QA-D-087).
- Extended 29 FR 의 Test 상태는 FE E2E 케이스가 아직 없어 `Not Written` — W4 FE(WO-421~427)·WO-429 이후 갱신. 이 WO 가 본 것은 BE 층: W4 BE 케이스 **241/241**(229 + qa 추가 12) 통과(최종 JUnit).
- `python scripts/trace_render.py --check`: matrix.csv 변경 후 `--check` 가 차이를 보고해 `trace_render.py` 로 뷰를 **재생성**(생성물 `docs/TRACEABILITY_MATRIX.md`·`docs/design/…테스트케이스정의서_v1.0.md`, 수기 편집 0) → 다시 `--check` **일치**.
- `test_cases.csv`: 1,607 → **1,620**(13행 추가, 41행 정정, 18행 재지정; 원문은 Spec_Ref 앞부분·부록 A·B 에 보존, 정정 전 파일은 git `HEAD`), CRLF·BOM 유지, `gen_test_cases --force` 미사용.

## 11. 설계 후속 목록(취합 — 메인 세션이 PENDING_DECISIONS·ADR/명세 개정으로)
1. **QA-D-078**: ADR-0180 §1 에 approvals 승인 소스 3건(허용 목록·단일 import 지점)을 추가하거나 훅 방식으로 전환.
2. **QA-D-082**: 폐기 승인 대기 항목의 응답 `type`(`STORAGE_APPROVE`) vs 명세·ADR-0180 §3 의 `STORAGE_DISPOSAL` — 한쪽으로 통일(권장: 승인 대기 type 6값 ADR-0063 항목 2 를 유지하고 명세 개정).
3. **QA-D-083**: Extended 등록 POST(생육·병해충·재해·폐기 요청·시장위험)의 중복 제출 — FE 진행 중 비활성(즉시 가능) + 폐기 요청·시장위험에 Idempotency-Key 적용 여부 결정(ADR-0059 §0.5.3 확장).
4. **QA-D-084**: PENDING_REVIEW·RESTRICTED_USE 출처를 시장가 출처로 쓸 수 있는지 합격 기준 정의(FR-DATASRC-02, FR-RISK-03).
5. **API 명세 Extended v1.10 개정 목록**(구현 WO RESULT §5 취합): ① FW 금액 전송 응답 코드 422 → 403(ADR-0176 §2) ② `POST /disaster-logs` 와 `…/evidence-photos`·`/photos` 는 multipart ③ `inspection_org`·`certificate_no`(명세 §0.0.7 C)는 DDL 열이 없어 현재 **400 거부** — DDL+ADR 로 열을 만들거나 명세에서 삭제 ④ `GET /growth-stages` 는 활성 10단계 전부(명세 문구 4개) ⑤ 승인 대기 응답 `type` 값(QA-D-082) ⑥ 면적 구간 코드 값(`UNDER_100`·`100_TO_500`·`500_TO_1000`·`1000_TO_5000`·`OVER_5000`)·AI 피드백 `rating` 값·스텁 모드 응답(503·`AI_UNAVAILABLE`) ⑦ `reference_gap` 식(`(원가−시장가)÷시장가×100`)·반올림 2자리 ⑧ 재고 사건 생성 엔드포인트(`POST /inventory-txns` 는 없음 — transactions/transfers/배분 판매/disposals) ⑨ 로트 잔량 초과 409·합계 불일치 422 ⑩ 마감 판정 기준일(업무일)을 Extended 기록별로 명시(코드는 RESULT 가정과 일치).
6. **DDL/ADR 후속**: ① 반려 사유 열(`quality_test_history`·`inventory_txn` — 현재 `audit_log.reason`) ② `inventory_txn.updated_at` 없음 → 낙관적 잠금이 로트 `updated_at` 기준 ③ `evidence_photo.description`(DDL 29 초안, 서비스 반영은 적용 후) ④ ADR-0078 생육 필수 항목 표는 '잠정'·`최고분얼기` 코드 없음 → 공식 기준서 검증 ⑤ `RICE-DISEASE-*` 후보 코드 시드 없음 ⑥ ADR-0177 §1(사진 멱등)을 Extended 사진 API 로 확장하는 문구 ⑦ AI 월 예산 환경 변수 이름(`AI_ADVICE_MONTHLY_BUDGET_USD`)은 ADR 에 없음.
7. **Gate 5(AI)**: OpenRouter 학습 비허용 옵션·엔드포인트 공식 문서 확인 → `DATA_COLLECTION_OPT_OUT_VERIFIED`, 모델명·키 설정, 수동 점검 1회, 개인정보처리방침 문구 검토(실호출은 잠겨 있고 이 WO 도 하지 않았다).
8. **DDL 29 운영 적용 전**: `market_risk_log` 0행 확인, W3 파생 방식(payment `updated_at`·sales 채널명·cost 장비 연결) 교체 WO, `LAND_RENT_COST` 시드를 쓰는 비용 화면(WO-321 후속).
9. **`ruff check .`(저장소 전체)**: 215건 중 W4 기준 새 위반 0(내 파일 정리 후 `ruff check backend tests` 0). 잔여는 `scripts/`·`docs/**/results/QA-*.py` 등 일회성 스크립트(QA-D-069 Partial 유지: CI 제외 경로 결정 Gate 5). 내가 추가한 `docs/orchestration/results/QA-WO-416-*.py` 도 같은 성격이다.
10. **W4 FE 에 넘기는 서버 계약 메모**: ① 폐기 승인 불가 사유(본인 403·마감 409·이미 처리 409)와 부족 수량 409 `field_errors[insufficient_stock]` 는 서버가 준다 ② 등급 변경 응답 `affects_existing_sales:false` ③ 시장위험은 계정이 둘 이상이면 `farm_business_id` 필수(없으면 400), 작형 지정 시 `crop_id` 생략 가능 ④ 분할판매 값은 `PARTIAL_SALE` ⑤ 승인·반려는 `Idempotency-Key` 필수 ⑥ AI 조언 연타 보호(60초 내 재사용 `reused=true`, 진행 중 409, 429 한도) ⑦ FW 는 `GET /storage-lots`·`/growth-*`·`/pest-*`·`/disaster-logs` 를 읽을 수 있고 응답에 금액 키 없음.

## 12. 성능·사용성·NFR 기록
- **N+1**: 16개 W4 목록·집계 엔드포인트(생육 목록·요약, 병해충, 재해 목록·손실, 품질 목록·비율·등급 변경 목록, 로트 목록·사건·저장 손실, 시장위험 목록·단위 원가, 승인 대기, 손익 요약, 대시보드)의 SQL 문 수는 행이 2→42 건으로 늘어도 +1 이내(`test_w4_list_and_rollup_endpoints_do_not_issue_one_query_per_row`). W3 에서 지적된 profit-summary 의 판매당 SQL 2건(QA-D-067)은 WO-313 이후 정상이며 로트가 있어도 증가 없음.
- **사용성(역할·화면, 의견이 아니라 관찰)**: ① FARM_MANAGER·FARM_OWNER(SCR-STORE-03 폐기 승인·SCR-QUAL-02): 승인 불가 사유가 서버 응답(403 본인 요청·409 마감·409 이미 처리)에 이미 있어 FE 가 "비활성+사유" 로 쓰기 좋다. ② 현장작업자(모바일 SCR-GROW-M-01·SCR-PEST-M-01·SCR-DISASTER-M-01·SCR-STORE-M-01): 온라인 전용이라 망이 불안정할 때 재탭 중복 기록이 가능 — QA-D-083. ③ SALES_MANAGER(SCR-RISK-01): 시장위험 HIGH 알림 수신자이며 `MARKET_RISK_CREATE` 보유 — 같은 알림이 중복 등록 시 두 번 오는 점이 알림 피로 요인(QA-D-083). ④ SYS_ADMIN(SCR-MASTER-04): 검토 상태 선택 가능 목록에 PENDING_REVIEW·RESTRICTED_USE 가 포함되는 것이 맞는지 화면 문구 결정 필요(QA-D-084).
- **NFR-04~08 부하·1분 입력 예산(ADR-0009) 측정은 W5(WO-504)**: 이 WO 에서 새로 측정하지 않았다. 본 실행의 전체 소요 41분 8초(7,096건)는 W3 게이트(4,990건 52분 38초) 대비 건당 시간이 줄었다(참고, 부하 지표 아님).

## 13. 실행하지 않은/확인 못 한 항목
- **실백엔드 E2E·프런트**: W4 FE 는 WO-421~427 이후(이 WO 범위 밖).
- **실 LLM 호출**: 하지 않았다(잠금, Gate 5).
- **public 위의 `DROP TABLE` 류 NULL-safe 실험**: 하지 않았다(WO-316 §4 에서 public 폴백으로 운영 데이터를 읽게 됨 — 같은 실수를 반복하지 않음).
- **운영 `farm_db` 의 DDL 29**: 적용하지 않았다(Gate 5).
- **QA-D-079·080·081 의 수정**: `tests/backend` 는 수정 가능 경로 밖이라 하지 않았다(결함으로 이월).
- **모든 PNG/E2E 성능 지표·NFR**: W5.

## 부록 A. 정정 전 원문 (41행, 변경 전 Title / Preconditions / Steps / Expected / Spec_Ref / Status)
### TC-FR-SALE-04-05(IT) — 정정
- 사유: ADR-0063 항목 4("승인 권한이 없으면 빈 목록, 403 아님")·ADR-0180 §3(비권한자의 GET /approvals/pending 은 빈 목록)·RESULT-WO-413 §①(소속 구성원 200, 소속 없음·타 농가 403, 무토큰 401, QA-D-066 해소). WO-316 이 구현 현황(SALES_VIEW 선언 → FW·CO·SA 403)에 맞춰 둔 정정과 QUAL-04-13·STORE-04-14 의 자기모순 원문("허용 역할 -/거부 7종 전부", HAPPY 04-01 과 모순)을 설계 결정(빈 목록)으로 통일. 린터 R3 의 선언 코드는 SALES_VIEW 로 남지만 실제 요건은 소속 확인(권한 매트릭스에 MEMBERSHIP_ONLY 로 등재)
- 변경 전 Title: GET /approvals/pending — 권한 없는 역할·범위 밖 계정은 403
- 변경 전 Preconditions: 허용 역할 FO, FM, SM, AM(SALES_VIEW; 승인 권한이 없으면 빈 목록) / 거부 역할 FW, CO, SA
- 변경 전 Steps: 거부 역할과 다른 농가 소속 사용자로 호출
- 변경 전 Expected: 403 PERMISSION_DENIED(거부 역할 FW·CO·SA, 타 농가·무소속·무토큰 — 데이터 범위 밖 계정), 데이터 변경 없음. 허용 역할(SALES_VIEW: FO, FM, SM, AM)은 200 이고 응답은 호출자의 승인 권한·Data Scope 로 필터: 승인 권한이 없는 FM·AM 은 빈 목록(403 아님), FO·SM 은 자신이 승인할 수 있는 항목만. FIELD_WORKER·CONSULTANT·SYS_ADMIN 의 403 vs 빈 목록은 ADR-0063 항목 4 와 R3 의 충돌로 설계 결정 대기(QA-D-066)
- 변경 전 Spec_Ref: Permission매핑표 v1.11 · NFR-20 · [정정 2026-11-29, WO-316; ADR-0063 항목 4("승인 권한이 없으면 빈 목록") vs 라우트 린터 R3(모든 라우트는 권한 선언, NFR-20), RESULT-WO-305 §5-1·RESULT-WO-310 §5-4: 구현은 SALES_VIEW 를 선언해 판매 권한 자체가 없는 역할(FW·CO·SA)과 범위 밖 계정은 403, 그 밖의 구성원은 200(승인 권한이 없으면 빈 목록). 원문 "허용 역할 - / 거부 역할 7종 전부"는 HAPPY 케이스(권한 보유 역할 200)와 자기모순. FW·CO·SA 의 403 대 빈 목록은 설계 결정 대기(QA-D-066)]
- 변경 전 Status: Corrected(WO-316; 허용 역할 목록 정정: 승인 대기 목록은 SALES_VIEW 보유자 200, 판매 권한 없는 역할·범위 밖 계정 403)

### TC-FR-AUTH-22-13(IT) — 정정
- 사유: ADR-0063 항목 4("승인 권한이 없으면 빈 목록, 403 아님")·ADR-0180 §3(비권한자의 GET /approvals/pending 은 빈 목록)·RESULT-WO-413 §①(소속 구성원 200, 소속 없음·타 농가 403, 무토큰 401, QA-D-066 해소). WO-316 이 구현 현황(SALES_VIEW 선언 → FW·CO·SA 403)에 맞춰 둔 정정과 QUAL-04-13·STORE-04-14 의 자기모순 원문("허용 역할 -/거부 7종 전부", HAPPY 04-01 과 모순)을 설계 결정(빈 목록)으로 통일. 린터 R3 의 선언 코드는 SALES_VIEW 로 남지만 실제 요건은 소속 확인(권한 매트릭스에 MEMBERSHIP_ONLY 로 등재)
- 변경 전 Title: GET /approvals/pending — 권한 없는 역할·범위 밖 계정은 403
- 변경 전 Preconditions: 허용 역할 FO, FM, SM, AM(SALES_VIEW; 승인 권한이 없으면 빈 목록) / 거부 역할 FW, CO, SA
- 변경 전 Steps: 거부 역할과 다른 농가 소속 사용자로 호출
- 변경 전 Expected: 403 PERMISSION_DENIED(거부 역할 FW·CO·SA, 타 농가·무소속·무토큰 — 데이터 범위 밖 계정), 데이터 변경 없음. 허용 역할(SALES_VIEW: FO, FM, SM, AM)은 200 이고 응답은 호출자의 승인 권한·Data Scope 로 필터: 승인 권한이 없는 FM·AM 은 빈 목록(403 아님), FO·SM 은 자신이 승인할 수 있는 항목만. FIELD_WORKER·CONSULTANT·SYS_ADMIN 의 403 vs 빈 목록은 ADR-0063 항목 4 와 R3 의 충돌로 설계 결정 대기(QA-D-066)
- 변경 전 Spec_Ref: Permission매핑표 v1.11 · NFR-20 · [정정 2026-11-29, WO-316; ADR-0063 항목 4("승인 권한이 없으면 빈 목록") vs 라우트 린터 R3(모든 라우트는 권한 선언, NFR-20), RESULT-WO-305 §5-1·RESULT-WO-310 §5-4: 구현은 SALES_VIEW 를 선언해 판매 권한 자체가 없는 역할(FW·CO·SA)과 범위 밖 계정은 403, 그 밖의 구성원은 200(승인 권한이 없으면 빈 목록). 원문 "허용 역할 - / 거부 역할 7종 전부"는 HAPPY 케이스(권한 보유 역할 200)와 자기모순. FW·CO·SA 의 403 대 빈 목록은 설계 결정 대기(QA-D-066)]
- 변경 전 Status: Corrected(WO-316; 허용 역할 목록 정정: 승인 대기 목록은 SALES_VIEW 보유자 200, 판매 권한 없는 역할·범위 밖 계정 403)

### TC-FR-SETTLE-01-05(IT) — 정정
- 사유: ADR-0063 항목 4("승인 권한이 없으면 빈 목록, 403 아님")·ADR-0180 §3(비권한자의 GET /approvals/pending 은 빈 목록)·RESULT-WO-413 §①(소속 구성원 200, 소속 없음·타 농가 403, 무토큰 401, QA-D-066 해소). WO-316 이 구현 현황(SALES_VIEW 선언 → FW·CO·SA 403)에 맞춰 둔 정정과 QUAL-04-13·STORE-04-14 의 자기모순 원문("허용 역할 -/거부 7종 전부", HAPPY 04-01 과 모순)을 설계 결정(빈 목록)으로 통일. 린터 R3 의 선언 코드는 SALES_VIEW 로 남지만 실제 요건은 소속 확인(권한 매트릭스에 MEMBERSHIP_ONLY 로 등재)
- 변경 전 Title: GET /approvals/pending — 권한 없는 역할·범위 밖 계정은 403
- 변경 전 Preconditions: 허용 역할 FO, FM, SM, AM(SALES_VIEW; 승인 권한이 없으면 빈 목록) / 거부 역할 FW, CO, SA
- 변경 전 Steps: 거부 역할과 다른 농가 소속 사용자로 호출
- 변경 전 Expected: 403 PERMISSION_DENIED(거부 역할 FW·CO·SA, 타 농가·무소속·무토큰 — 데이터 범위 밖 계정), 데이터 변경 없음. 허용 역할(SALES_VIEW: FO, FM, SM, AM)은 200 이고 응답은 호출자의 승인 권한·Data Scope 로 필터: 승인 권한이 없는 FM·AM 은 빈 목록(403 아님), FO·SM 은 자신이 승인할 수 있는 항목만. FIELD_WORKER·CONSULTANT·SYS_ADMIN 의 403 vs 빈 목록은 ADR-0063 항목 4 와 R3 의 충돌로 설계 결정 대기(QA-D-066)
- 변경 전 Spec_Ref: Permission매핑표 v1.11 · NFR-20 · [정정 2026-11-29, WO-316; ADR-0063 항목 4("승인 권한이 없으면 빈 목록") vs 라우트 린터 R3(모든 라우트는 권한 선언, NFR-20), RESULT-WO-305 §5-1·RESULT-WO-310 §5-4: 구현은 SALES_VIEW 를 선언해 판매 권한 자체가 없는 역할(FW·CO·SA)과 범위 밖 계정은 403, 그 밖의 구성원은 200(승인 권한이 없으면 빈 목록). 원문 "허용 역할 - / 거부 역할 7종 전부"는 HAPPY 케이스(권한 보유 역할 200)와 자기모순. FW·CO·SA 의 403 대 빈 목록은 설계 결정 대기(QA-D-066)]
- 변경 전 Status: Corrected(WO-316; 허용 역할 목록 정정: 승인 대기 목록은 SALES_VIEW 보유자 200, 판매 권한 없는 역할·범위 밖 계정 403)

### TC-FR-QUAL-04-13(IT) — 정정
- 사유: ADR-0063 항목 4("승인 권한이 없으면 빈 목록, 403 아님")·ADR-0180 §3(비권한자의 GET /approvals/pending 은 빈 목록)·RESULT-WO-413 §①(소속 구성원 200, 소속 없음·타 농가 403, 무토큰 401, QA-D-066 해소). WO-316 이 구현 현황(SALES_VIEW 선언 → FW·CO·SA 403)에 맞춰 둔 정정과 QUAL-04-13·STORE-04-14 의 자기모순 원문("허용 역할 -/거부 7종 전부", HAPPY 04-01 과 모순)을 설계 결정(빈 목록)으로 통일. 린터 R3 의 선언 코드는 SALES_VIEW 로 남지만 실제 요건은 소속 확인(권한 매트릭스에 MEMBERSHIP_ONLY 로 등재)
- 변경 전 Title: GET /approvals/pending — 권한 없는 역할·범위 밖 계정은 403
- 변경 전 Preconditions: 허용 역할 - / 거부 역할 FO, FM, FW, SM, AM, CO, SA
- 변경 전 Steps: 거부 역할과 다른 농가 소속 사용자로 호출
- 변경 전 Expected: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
- 변경 전 Spec_Ref: Permission매핑표 v1.11 · NFR-20
- 변경 전 Status: Defined

### TC-FR-STORE-04-14(IT) — 정정
- 사유: ADR-0063 항목 4("승인 권한이 없으면 빈 목록, 403 아님")·ADR-0180 §3(비권한자의 GET /approvals/pending 은 빈 목록)·RESULT-WO-413 §①(소속 구성원 200, 소속 없음·타 농가 403, 무토큰 401, QA-D-066 해소). WO-316 이 구현 현황(SALES_VIEW 선언 → FW·CO·SA 403)에 맞춰 둔 정정과 QUAL-04-13·STORE-04-14 의 자기모순 원문("허용 역할 -/거부 7종 전부", HAPPY 04-01 과 모순)을 설계 결정(빈 목록)으로 통일. 린터 R3 의 선언 코드는 SALES_VIEW 로 남지만 실제 요건은 소속 확인(권한 매트릭스에 MEMBERSHIP_ONLY 로 등재)
- 변경 전 Title: GET /approvals/pending — 권한 없는 역할·범위 밖 계정은 403
- 변경 전 Preconditions: 허용 역할 - / 거부 역할 FO, FM, FW, SM, AM, CO, SA
- 변경 전 Steps: 거부 역할과 다른 농가 소속 사용자로 호출
- 변경 전 Expected: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
- 변경 전 Spec_Ref: Permission매핑표 v1.11 · NFR-20
- 변경 전 Status: Defined

### TC-FR-QUAL-03-02(IT) — 정정
- 사유: Permission 매핑표 v1.12·역할권한매트릭스 v1.11·DDL 18 시드(권한 매트릭스 테스트가 라우트×7역할로 검증); 원문 "허용 역할 - / 거부 역할 7종 전부"는 같은 FR 의 HAPPY 케이스(권한 보유 역할 2xx)와 자기모순인 생성 결함; RESULT-WO-405 §5-2
- 변경 전 Title: GET /crop-cycles/{id}/quality-rates — 권한 없는 역할·범위 밖 계정은 403
- 변경 전 Preconditions: 허용 역할 - / 거부 역할 FO, FM, FW, SM, AM, CO, SA
- 변경 전 Steps: 거부 역할과 다른 농가 소속 사용자로 호출
- 변경 전 Expected: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
- 변경 전 Spec_Ref: Permission매핑표 v1.11 · NFR-20
- 변경 전 Status: Defined

### TC-FR-RISK-02-07(IT) — 정정
- 사유: Permission 매핑표 v1.12·역할권한매트릭스 v1.11·DDL 18 시드(권한 매트릭스 테스트가 라우트×7역할로 검증); 원문 "허용 역할 - / 거부 역할 7종 전부"는 같은 FR 의 HAPPY 케이스(권한 보유 역할 2xx)와 자기모순인 생성 결함; RESULT-WO-411 §5-2
- 변경 전 Title: GET /market-risks — 권한 없는 역할·범위 밖 계정은 403
- 변경 전 Preconditions: 허용 역할 - / 거부 역할 FO, FM, FW, SM, AM, CO, SA
- 변경 전 Steps: 거부 역할과 다른 농가 소속 사용자로 호출
- 변경 전 Expected: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
- 변경 전 Spec_Ref: Permission매핑표 v1.11 · NFR-20
- 변경 전 Status: Defined

### TC-FR-STORE-02-09(IT) — 정정
- 사유: Permission 매핑표 v1.12·역할권한매트릭스 v1.11·DDL 18 시드(권한 매트릭스 테스트가 라우트×7역할로 검증); 원문 "허용 역할 - / 거부 역할 7종 전부"는 같은 FR 의 HAPPY 케이스(권한 보유 역할 2xx)와 자기모순인 생성 결함; RESULT-WO-407 §5-4
- 변경 전 Title: GET /storage-lots/{id}/transactions — 권한 없는 역할·범위 밖 계정은 403
- 변경 전 Preconditions: 허용 역할 - / 거부 역할 FO, FM, FW, SM, AM, CO, SA
- 변경 전 Steps: 거부 역할과 다른 농가 소속 사용자로 호출
- 변경 전 Expected: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
- 변경 전 Spec_Ref: Permission매핑표 v1.11 · NFR-20
- 변경 전 Status: Defined

### TC-FR-STORE-03-03(IT) — 정정
- 사유: Permission 매핑표 v1.12·역할권한매트릭스 v1.11·DDL 18 시드(권한 매트릭스 테스트가 라우트×7역할로 검증); 원문 "허용 역할 - / 거부 역할 7종 전부"는 같은 FR 의 HAPPY 케이스(권한 보유 역할 2xx)와 자기모순인 생성 결함; RESULT-WO-407 §5-4(손익 요약은 PROFIT_VIEW)
- 변경 전 Title: GET /crop-cycles/{id}/profit-summary — 권한 없는 역할·범위 밖 계정은 403
- 변경 전 Preconditions: 허용 역할 - / 거부 역할 FO, FM, FW, SM, AM, CO, SA
- 변경 전 Steps: 거부 역할과 다른 농가 소속 사용자로 호출
- 변경 전 Expected: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
- 변경 전 Spec_Ref: Permission매핑표 v1.11 · NFR-20
- 변경 전 Status: Defined

### TC-FR-DISASTER-02-03(IT) — 정정
- 사유: Permission 매핑표 v1.12·역할권한매트릭스 v1.11·DDL 18 시드(권한 매트릭스 테스트가 라우트×7역할로 검증); 원문 "허용 역할 - / 거부 역할 7종 전부"는 같은 FR 의 HAPPY 케이스(권한 보유 역할 2xx)와 자기모순인 생성 결함; RESULT-WO-404 §5-2
- 변경 전 Title: GET /crop-cycles/{id}/disaster-loss — 권한 없는 역할·범위 밖 계정은 403
- 변경 전 Preconditions: 허용 역할 - / 거부 역할 FO, FM, FW, SM, AM, CO, SA
- 변경 전 Steps: 거부 역할과 다른 농가 소속 사용자로 호출
- 변경 전 Expected: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
- 변경 전 Spec_Ref: Permission매핑표 v1.11 · NFR-20
- 변경 전 Status: Defined

### TC-FR-GROW-01-10(IT) — 정정
- 사유: API명세 Core §15·ADR-0157: GET /files/{file_id} 는 라우트가 Permission 을 선언하지 않고 소유 기록의 조회 권한을 서비스에서 판정(린터 NO_PERMISSION_ROUTES 사유 명시); 허용/거부 역할은 파일이 속한 기록의 조회 권한(생육 GROWTH_VIEW: FO·FM·FW·CO, 재해 DISASTER_VIEW: FO·FM·FW)으로 정한다. 원문 "허용 역할 -/거부 7종"은 자기모순; RESULT-WO-401 §5-3
- 변경 전 Title: GET /files/{file_id} — 권한 없는 역할·범위 밖 계정은 403
- 변경 전 Preconditions: 허용 역할 - / 거부 역할 FO, FM, FW, SM, AM, CO, SA
- 변경 전 Steps: 거부 역할과 다른 농가 소속 사용자로 호출
- 변경 전 Expected: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
- 변경 전 Spec_Ref: Permission매핑표 v1.11 · NFR-20
- 변경 전 Status: Defined

### TC-FR-DISASTER-01-13(IT) — 정정
- 사유: API명세 Core §15·ADR-0157: GET /files/{file_id} 는 라우트가 Permission 을 선언하지 않고 소유 기록의 조회 권한을 서비스에서 판정(린터 NO_PERMISSION_ROUTES 사유 명시); 허용/거부 역할은 파일이 속한 기록의 조회 권한(생육 GROWTH_VIEW: FO·FM·FW·CO, 재해 DISASTER_VIEW: FO·FM·FW)으로 정한다. 원문 "허용 역할 -/거부 7종"은 자기모순; RESULT-WO-404 §5-2
- 변경 전 Title: GET /files/{file_id} — 권한 없는 역할·범위 밖 계정은 403
- 변경 전 Preconditions: 허용 역할 - / 거부 역할 FO, FM, FW, SM, AM, CO, SA
- 변경 전 Steps: 거부 역할과 다른 농가 소속 사용자로 호출
- 변경 전 Expected: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
- 변경 전 Spec_Ref: Permission매핑표 v1.11 · NFR-20
- 변경 전 Status: Defined

### TC-FR-GROW-04-07(IT) — 정정
- 사유: ADR-0078 §3·API명세 Extended §1(단계별 필수 항목 누락·범위 위반은 422 VALIDATION_FAILED, 코드 REQUIRED_BY_STAGE/OUT_OF_RANGE)·ADR-0056(측정값 최소 1개, 없으면 400)·RESULT-WO-401 §5-1·2; 후행 명세·ADR 우선(ADR-0180 §3)
- 변경 전 Title: 벼 생육단계별 필수 조사 항목 검증
- 변경 전 Preconditions: 표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가
- 변경 전 Steps: 분기기: 분얼수 없이 / 유수형성기: 초장·엽색 없이 / 출수기: 출수일·출수율 없이 / 등숙기: 등숙상태·도복여부 없이 POST
- 변경 전 Expected: 각각 400 필수 항목 오류, 항목을 채우면 201
- 변경 전 Spec_Ref: PRD v1.23 FR-GROW-04
- 변경 전 Status: Defined

### TC-FR-GROW-04-08(UT) — 정정
- 사유: ADR-0078 §3·API명세 Extended §1(단계별 필수 항목 누락·범위 위반은 422 VALIDATION_FAILED, 코드 REQUIRED_BY_STAGE/OUT_OF_RANGE)·ADR-0056(측정값 최소 1개, 없으면 400)·RESULT-WO-401 §5-1·2; 후행 명세·ADR 우선(ADR-0180 §3)
- 변경 전 Title: 출수율은 0~100 범위
- 변경 전 Preconditions: 표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가
- 변경 전 Steps: -1, 0, 100, 100.1
- 변경 전 Expected: -1·100.1은 400, 0·100은 허용
- 변경 전 Spec_Ref: PRD v1.23 FR-GROW-04
- 변경 전 Status: Defined

### TC-FR-GROW-01-02(IT) — 정정
- 사유: ADR-0056(측정값 최소 1개)·ADR-0078; 본문 예가 측정값 없이 작형·단계·조사일만 있어 자기 규칙과 모순; RESULT-WO-401 §5-2
- 변경 전 Title: POST /growth-observations — 권한 보유 역할이 정상 요청
- 변경 전 Preconditions: GROWTH_CREATE 권한(GROWTH_CREATE) 보유 역할 FO, FM, FW, 필요한 선행 데이터 준비
- 변경 전 Steps: POST /growth-observations 를 유효한 값으로 호출 — 본문 예: {crop_cycle_id: '<uuid>', growth_stage_detail_id: '<uuid>', observed_date: '2027-05-10'}
- 변경 전 Expected: 2xx 응답. crop_cycle_id, work_log_id?, growth_stage_detail_id, observed_date, plant_height_cm?, tiller_count?, leaf_color?, heading_date?, heading_rate_pct?, ripening_status?, lodging_yn?, extra_data? → `growth_observation` / **[v1.7]** 단계별 필수 항목과 범위 검증은 아래 표(ADR-0078)를 따른다. 측정값 최소 1개(ADR-0056)는 그대로 …
- 변경 전 Spec_Ref: API명세 Extended POST /growth-observations
- 변경 전 Status: Defined

### TC-FR-GROW-03-01(IT) — 정정
- 사유: ADR-0056(측정값 최소 1개)·ADR-0078; 본문 예가 측정값 없이 작형·단계·조사일만 있어 자기 규칙과 모순; RESULT-WO-401 §5-2
- 변경 전 Title: POST /growth-observations — 권한 보유 역할이 정상 요청
- 변경 전 Preconditions: GROWTH_CREATE 권한(GROWTH_CREATE) 보유 역할 FO, FM, FW, 필요한 선행 데이터 준비
- 변경 전 Steps: POST /growth-observations 를 유효한 값으로 호출 — 본문 예: {crop_cycle_id: '<uuid>', growth_stage_detail_id: '<uuid>', observed_date: '2027-05-10'}
- 변경 전 Expected: 2xx 응답. crop_cycle_id, work_log_id?, growth_stage_detail_id, observed_date, plant_height_cm?, tiller_count?, leaf_color?, heading_date?, heading_rate_pct?, ripening_status?, lodging_yn?, extra_data? → `growth_observation` / **[v1.7]** 단계별 필수 항목과 범위 검증은 아래 표(ADR-0078)를 따른다. 측정값 최소 1개(ADR-0056)는 그대로 …
- 변경 전 Spec_Ref: API명세 Extended POST /growth-observations
- 변경 전 Status: Defined

### TC-FR-GROW-04-01(IT) — 정정
- 사유: ADR-0056(측정값 최소 1개)·ADR-0078; 본문 예가 측정값 없이 작형·단계·조사일만 있어 자기 규칙과 모순; RESULT-WO-401 §5-2
- 변경 전 Title: POST /growth-observations — 권한 보유 역할이 정상 요청
- 변경 전 Preconditions: GROWTH_CREATE 권한(GROWTH_CREATE) 보유 역할 FO, FM, FW, 필요한 선행 데이터 준비
- 변경 전 Steps: POST /growth-observations 를 유효한 값으로 호출 — 본문 예: {crop_cycle_id: '<uuid>', growth_stage_detail_id: '<uuid>', observed_date: '2027-05-10'}
- 변경 전 Expected: 2xx 응답. crop_cycle_id, work_log_id?, growth_stage_detail_id, observed_date, plant_height_cm?, tiller_count?, leaf_color?, heading_date?, heading_rate_pct?, ripening_status?, lodging_yn?, extra_data? → `growth_observation` / **[v1.7]** 단계별 필수 항목과 범위 검증은 아래 표(ADR-0078)를 따른다. 측정값 최소 1개(ADR-0056)는 그대로 …
- 변경 전 Spec_Ref: API명세 Extended POST /growth-observations
- 변경 전 Status: Defined

### TC-FR-PEST-01-13(IT) — 정정
- 사유: API명세 Extended POST /pest-logs·DDL(occurred_date)·RESULT-WO-402 §5-1; 알 수 없는 필드는 400
- 변경 전 Title: 병해충 발생일·필지·작형·병해충명·발생정도·피해면적·조치내용을 사진과 함께 기록
- 변경 전 Preconditions: 표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가
- 변경 전 Steps: POST /pest-logs {occurred_at, crop_cycle_id, pest_detail_id, severity_level:'MEDIUM', damaged_area_m2:500, action_taken} → POST .../photos
- 변경 전 Expected: 201, severity는 LOW/MEDIUM/HIGH 외 값 400
- 변경 전 Spec_Ref: PRD v1.23 FR-PEST-01
- 변경 전 Status: Defined

### TC-FR-PEST-01-01(IT) — 정정
- 사유: severity_level ∈ LOW/MEDIUM/HIGH(ADR-0056, DB CHECK)·ADR-0159(작형 ID 는 합성 문자열, UUID 아님); 본문 예 severity_level 자리표시값은 CHECK 위반; RESULT-WO-402 §5-1·2
- 변경 전 Title: POST /pest-logs — 권한 보유 역할이 정상 요청
- 변경 전 Preconditions: PEST_DISEASE_CREATE 권한(PEST_DISEASE_CREATE) 보유 역할 FO, FM, FW, 필요한 선행 데이터 준비
- 변경 전 Steps: POST /pest-logs 를 유효한 값으로 호출 — 본문 예: {crop_cycle_id: '<uuid>', pest_detail_id: '<uuid>', occurred_date: '2027-05-10', severity_level: '테스트', damaged_area_m2: 100.0, action_taken: '테스트'}
- 변경 전 Expected: 2xx 응답. crop_cycle_id, field_id?, work_log_id?, pest_detail_id, occurred_date, severity_level, damaged_area_m2, action_taken → `pest_disease_log` / **[v1.1]** severity_level ∈ LOW/MEDIUM/HIGH(ADR-0056, DB CHECK). field_id 생략 시 crop_cycle.field_id로 채움 `[INFERENCE]`
- 변경 전 Spec_Ref: API명세 Extended POST /pest-logs
- 변경 전 Status: Defined

### TC-FR-PEST-01-07(IT) — 정정
- 사유: API명세 Extended POST /pest-logs/{id}/photos(multipart: file 이미지, description, channel MOBILE|PC); 본문 예의 자리표시값은 형식 위반; RESULT-WO-402 §5-2
- 변경 전 Title: POST /pest-logs/{id}/photos — 권한 보유 역할이 정상 요청
- 변경 전 Preconditions: PEST_DISEASE_CREATE 권한(PEST_DISEASE_CREATE) 보유 역할 FO, FM, FW, 필요한 선행 데이터 준비
- 변경 전 Steps: POST /pest-logs/{id}/photos 를 유효한 값으로 호출 — 본문 예: {file: '테스트', description: '테스트', channel: '테스트'}
- 변경 전 Expected: 2xx 응답. file, description, channel(`MOBILE`~~`PC`, **[v1.9]** 필수) → `observation_photo`(pest_log_id, upload_channel) / **[v1.1]** 해소 — ADR-0056. **[v1.9]** 업무당 전체 최대 5장(신규 상한, ADR-0150), PC 채널 3장 이상이면 `409`
- 변경 전 Spec_Ref: API명세 Extended POST /pest-logs/{id}/photos
- 변경 전 Status: Defined

### TC-FR-PEST-01-08(IT) — 정정
- 사유: API명세 Extended POST /pest-logs/{id}/photos(multipart: file 이미지, description, channel MOBILE|PC); 본문 예의 자리표시값은 형식 위반; RESULT-WO-402 §5-2
- 변경 전 Title: POST /pest-logs/{id}/photos — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {file: '테스트', description: '테스트', channel: '테스트'} 에서 ① 필수 필드를 하나씩 제거(file, description, channel) ② 형식·범위 위반 값 대입(file='' (빈 문자열); description='' (빈 문자열); channel='' (빈 문자열))
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Extended POST /pest-logs/{id}/photos
- 변경 전 Status: Defined

### TC-FR-PEST-04-09(IT) — 정정
- 사유: RESULT-WO-402 §5-3: DDL 18 시드에는 후보코드 RICE-DISEASE-* 가 없다(PEST_TYPE 시드: 대분류 2 + 상세 9); Core 코드 관리 API 재사용(FR-MASTER-03)
- 변경 전 Title: 병해충을 대분류(병/충)와 상세코드로 관리, 후보코드를 상세코드로 정식화
- 변경 전 Preconditions: 표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가
- 변경 전 Steps: POST /code-details (PEST_TYPE 병/충 2 + 상세 9) / PATCH 후보코드(RICE-DISEASE-*)
- 변경 전 Expected: 대분류 2·상세 9 조회, 후보코드는 정식 상세코드로 전환(detail_code 유지)
- 변경 전 Spec_Ref: PRD v1.23 FR-PEST-04
- 변경 전 Status: Defined

### TC-FR-DISASTER-01-05(IT) — 정정
- 사유: API명세 Extended §0.0.9·ADR-0104(재해 등록 증빙 1~5장은 multipart)·RESULT-WO-404 §5-2
- 변경 전 Title: POST /disaster-logs — 권한 보유 역할이 정상 요청
- 변경 전 Preconditions: DISASTER_CREATE 권한(DISASTER_CREATE) 보유 역할 FO, FM, FW, 필요한 선행 데이터 준비
- 변경 전 Steps: POST /disaster-logs 를 유효한 값으로 호출 — 본문 예: {crop_cycle_id: '<uuid>', disaster_detail_id: '<uuid>', start_date: '2027-05-10', damaged_area_m2: 100.0, evidence_photos: '테스트'}
- 변경 전 Expected: 2xx 응답. crop_cycle_id, field_id?, disaster_detail_id, start_date, end_date?, damaged_area_m2, estimated_loss_amount?, evidence_photos[](1~5장) → `disaster_log` + `evidence_photo`(DDL 11) / end_date 선택(비우면 진행 중), 입력 시 start_date 이후(위반 422, ADR-0104). **[v1.2]** estimated_loss_amount는 FARM_OWNER·FARM_…
- 변경 전 Spec_Ref: API명세 Extended POST /disaster-logs
- 변경 전 Status: Defined

### TC-FR-DISASTER-01-06(IT) — 정정
- 사유: API명세 Extended §0.0.9·ADR-0104(재해 등록 증빙 1~5장은 multipart)·RESULT-WO-404 §5-2
- 변경 전 Title: POST /disaster-logs — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {crop_cycle_id: '<uuid>', disaster_detail_id: '<uuid>', start_date: '2027-05-10', damaged_area_m2: 100.0} 에서 ① 필수 필드를 하나씩 제거(crop_cycle_id, disaster_detail_id, start_date, damaged_area_m2) ② 형식·범위 위반 값 대입(crop_cycle_id='not-a-uuid'; disaster_detail_id='…
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Extended POST /disaster-logs
- 변경 전 Status: Defined

### TC-FR-DISASTER-01-02(IT) — 정정
- 사유: API명세 Extended §0.0.9·ADR-0104(재해 등록 증빙 1~5장은 multipart)·RESULT-WO-404 §5-2·PATCH 는 crop_cycle_id 제외 부분 수정(명세 "위 필드(crop_cycle_id 제외) + reason"); 증빙은 별도 엔드포인트
- 변경 전 Title: PATCH /disaster-logs/{id} — 권한 보유 역할이 정상 요청
- 변경 전 Preconditions: 권한 권한() 보유 역할 (권한 매핑표 확인), 필요한 선행 데이터 준비
- 변경 전 Steps: PATCH /disaster-logs/{id} 를 유효한 값으로 호출 — 본문 예: {crop_cycle_id: '<uuid>', disaster_detail_id: '<uuid>', start_date: '2027-05-10', damaged_area_m2: 100.0, evidence_photos: '테스트', reason: '테스트 사유'}
- 변경 전 Expected: 2xx 응답. 진행 중 재해에 `end_date` 입력(종료). 사유 필수 / (변경 이력표 기준 — 엔드포인트 표에 행 없음) / [Extended] 위 필드(crop_cycle_id 제외) + reason → `disaster_log` + `audit_log`
- 변경 전 Spec_Ref: API명세 Extended PATCH /disaster-logs/{id}
- 변경 전 Status: Defined

### TC-FR-DISASTER-01-03(IT) — 정정
- 사유: PATCH 부분 수정 규칙(WO 공통, HARV-05-02 정정 선례)·RESULT-WO-404 §5-2; crop_cycle_id 는 PATCH 불가라 필수 제거 단계는 PATCH 의미와 모순
- 변경 전 Title: PATCH /disaster-logs/{id} — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {crop_cycle_id: '<uuid>', disaster_detail_id: '<uuid>', start_date: '2027-05-10', damaged_area_m2: 100.0} 에서 ① 필수 필드를 하나씩 제거(crop_cycle_id, disaster_detail_id, start_date, damaged_area_m2) ② 형식·범위 위반 값 대입(crop_cycle_id='not-a-uuid'; disaster_detail_id='…
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Extended PATCH /disaster-logs/{id}
- 변경 전 Status: Defined

### TC-FR-DISASTER-01-12(IT) — 정정
- 사유: API명세 Extended §0.0.9·ADR-0104(재해 등록 증빙 1~5장은 multipart)·RESULT-WO-404 §5-2(증빙 추가는 multipart: file, description, channel)
- 변경 전 Title: POST /disaster-logs/{id}/evidence-photos — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {file: '테스트', description: '테스트', channel: '테스트'} 에서 ① 필수 필드를 하나씩 제거(file, description, channel) ② 형식·범위 위반 값 대입(file='' (빈 문자열); description='' (빈 문자열); channel='' (빈 문자열))
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Extended POST /disaster-logs/{id}/evidence-photos
- 변경 전 Status: Defined

### TC-FR-DISASTER-01-18(IT) — 정정
- 사유: ADR-0176 §2(후행 결정: 현장작업자의 금액 전송은 403)·ADR-0180 §3·RESULT-WO-404 §5-2(명세 §0.0.9 의 422 와 케이스의 "무시/403" 중 403 확정)
- 변경 전 Title: 손실추정액은 FARM_OWNER·FARM_MANAGER만 기록, 현장 작업자에게는 노출하지 않음
- 변경 전 Preconditions: 표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가
- 변경 전 Steps: FIELD_WORKER가 estimated_loss_amount 포함 POST / FIELD_WORKER GET 응답
- 변경 전 Expected: 손실추정액 필드는 무시/403, GET 응답에서 제외, FARM_MANAGER는 기록 가능
- 변경 전 Spec_Ref: PRD v1.23 FR-DISASTER-01
- 변경 전 Status: Defined

### TC-FR-STORE-01-02(IT) — 정정
- 사유: API명세 Extended §9(lot_code 자동 부여·location·unit·stored_at 선택)·RESULT-WO-407 §5-4
- 변경 전 Title: POST /storage-lots — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {crop_cycle_id: '<uuid>', lot_code: '테스트', location: '테스트', initial_qty: 100.0} 에서 ① 필수 필드를 하나씩 제거(crop_cycle_id, lot_code, location, initial_qty) ② 형식·범위 위반 값 대입(crop_cycle_id='not-a-uuid'; lot_code='' (빈 문자열); location='' (빈 문자열); initial_qty=-1 (또는 0…
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Extended POST /storage-lots
- 변경 전 Status: Defined

### TC-FR-STORE-02-13(IT) — 정정
- 사유: API명세 Extended §9: 재고 사건 생성은 POST /storage-lots/{id}/transactions(INBOUND·LOSS·ADJUSTMENT)·/transfers(TRANSFER), OUTBOUND 는 로트 배분 판매(POST /sales-logs allocations), DISPOSAL 은 POST /storage-lots/{id}/disposals(승인 후 반영); POST /inventory-txns 는 명세에 없음; RESULT-WO-407 §5-4
- 변경 전 Title: 입고·출고·감모·폐기·이동·조정 사건을 각각 구분하여 기록
- 변경 전 Preconditions: 표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가
- 변경 전 Steps: POST /inventory-txns 로 INBOUND/OUTBOUND/LOSS/DISPOSAL/TRANSFER/ADJUSTMENT 각각
- 변경 전 Expected: 6유형(입고·출고·감모(LOSS)·폐기·이동·조정) 모두 기록, GET /storage-lots/{id}/transactions에 유형별 구분, 허용 외 유형 400
- 변경 전 Spec_Ref: PRD v1.23 FR-STORE-02
- 변경 전 Status: Defined

### TC-FR-SALE-03-11(IT) — 정정
- 사유: API명세 Extended §6(로트 잔량 초과 409)·ADR-0180 §3(잔량 초과는 명세 기준 409, 합계 불일치·중복·무효 로트는 422)·RESULT-WO-409 §5-2; 후행 결정 우선
- 변경 전 Title: 배분 합계와 판매수량이 다르면 거부, 로트 재고 초과는 거부
- 변경 전 Preconditions: 표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가
- 변경 전 Steps: 합계 600 ≠ sold_qty 700 / 로트 A 700kg 배분
- 변경 전 Expected: 422
- 변경 전 Spec_Ref: PRD v1.23 FR-SALE-03
- 변경 전 Status: Defined

### TC-FR-SALE-03-03(IT) — 정정
- 사유: ADR-0055·API명세 Extended §6·RESULT-WO-409 §5-6: POST /sales-logs 본문 예는 Core 단순모델(로트 없음) 문구; 로트 작형은 allocations 필수
- 변경 전 Title: POST /sales-logs — 권한 보유 역할이 정상 요청
- 변경 전 Preconditions: SALES_CREATE 권한(SALES_CREATE) 보유 역할 FO, FM, SM, 필요한 선행 데이터 준비
- 변경 전 Steps: POST /sales-logs 를 유효한 값으로 호출 — 본문 예: {crop_cycle_id: '<uuid>', sold_qty: 100.0, unit_price_amount: 100000, buyer_name: '테스트', sales_channel: '테스트', sold_at: '2027-05-10T09:00:00+09:00'}
- 변경 전 Expected: 2xx 응답. crop_cycle_id, sales_order_id?, sold_qty, unit_price_amount, buyer_name, sales_channel, sold_at → `sales_log` / **Core 단순모델(FR-SALE-06)**: `storage_lot`/`sales_lot_allocation` 미사용, `sold_qty` ≤ (Σharvest_log.marketable_qty − Σ기존 sales_log.sold_qty) 검증만 수행. 확정(2026-09-28): 잔여수량은 저장 컬럼을 두지 않고…
- 변경 전 Spec_Ref: API명세 Core POST /sales-logs
- 변경 전 Status: Defined

### TC-FR-SALE-03-04(IT) — 정정
- 사유: RESULT-WO-409 §5-6: 로트 모드 본문의 allocations 항목 형식 위반도 검증 대상
- 변경 전 Title: POST /sales-logs — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {crop_cycle_id: '<uuid>', sold_qty: 100.0, unit_price_amount: 100000, buyer_name: '테스트'} 에서 ① 필수 필드를 하나씩 제거(crop_cycle_id, sold_qty, unit_price_amount, buyer_name) ② 형식·범위 위반 값 대입(crop_cycle_id='not-a-uuid'; sold_qty=-1 (또는 0); unit_price_amount=-1; buy…
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core POST /sales-logs
- 변경 전 Status: Defined

### TC-FR-RISK-01-03(IT) — 정정
- 사유: API명세 Extended v1.10 §12(POST /market-risks: risk_type CHECK·price_source_id 필수(HG-17)·risk_level 선택)·DDL CHECK·RESULT-WO-411 §5-5
- 변경 전 Title: POST /market-risks — 권한 보유 역할이 정상 요청
- 변경 전 Preconditions: MARKET_RISK_CREATE 권한(MARKET_RISK_CREATE) 보유 역할 FO, SM, 필요한 선행 데이터 준비
- 변경 전 Steps: POST /market-risks 를 유효한 값으로 호출 — 본문 예: {crop_id: '<uuid>', observed_date: '2027-05-10', market_price: 100000, price_source: '테스트', internal_cost_per_kg: 100.0, target_price: 100000, risk_type: '테스트'}
- 변경 전 Expected: 2xx 응답. crop_cycle_id?, crop_id, observed_date, market_price, price_source, **price_source_id?**, internal_cost_per_kg, target_price, risk_type, risk_level, decision_action?, note → `market_risk_log` / **[v1.1]** risk_level은 **사용자 선택**(ADR-0056). 응답에 시장가 대비 원가·목표가 차이율을 참고값(`reference_gap`)으로 포함. FR…
- 변경 전 Spec_Ref: API명세 Extended POST /market-risks
- 변경 전 Status: Defined

### TC-FR-RISK-04-04(IT) — 정정
- 사유: API명세 Extended v1.10 §12(POST /market-risks: risk_type CHECK·price_source_id 필수(HG-17)·risk_level 선택)·DDL CHECK·RESULT-WO-411 §5-5
- 변경 전 Title: POST /market-risks — 권한 보유 역할이 정상 요청
- 변경 전 Preconditions: MARKET_RISK_CREATE 권한(MARKET_RISK_CREATE) 보유 역할 FO, SM, 필요한 선행 데이터 준비
- 변경 전 Steps: POST /market-risks 를 유효한 값으로 호출 — 본문 예: {crop_id: '<uuid>', observed_date: '2027-05-10', market_price: 100000, price_source: '테스트', internal_cost_per_kg: 100.0, target_price: 100000, risk_type: '테스트'}
- 변경 전 Expected: 2xx 응답. crop_cycle_id?, crop_id, observed_date, market_price, price_source, **price_source_id?**, internal_cost_per_kg, target_price, risk_type, risk_level, decision_action?, note → `market_risk_log` / **[v1.1]** risk_level은 **사용자 선택**(ADR-0056). 응답에 시장가 대비 원가·목표가 차이율을 참고값(`reference_gap`)으로 포함. FR…
- 변경 전 Spec_Ref: API명세 Extended POST /market-risks
- 변경 전 Status: Defined

### TC-FR-RISK-02-11(IT) — 정정
- 사유: DDL CHECK(decision_action ∈ SELL_NOW·HOLD_STORAGE·PARTIAL_SALE·REVIEW_CONTRACT)·API명세 Extended §12; 케이스의 SPLIT_SALE 은 DB 값이 아님; RESULT-WO-411 §5-3
- 변경 전 Title: 판매 의사결정(즉시판매/저장유지/분할판매/계약검토)을 함께 기록
- 변경 전 Preconditions: 표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가
- 변경 전 Steps: PATCH /market-risks/{id} {decision_action:'SPLIT_SALE'}
- 변경 전 Expected: 4가지 값 허용, 외 값 400, 이력·audit_log 기록
- 변경 전 Spec_Ref: PRD v1.23 FR-RISK-02
- 변경 전 Status: Defined

### TC-FR-RISK-04-10(IT) — 정정
- 사유: API명세 Extended v1.10(HG-19: 알림 수신자에 FARM_OWNER 포함)·ADR-0180 §3·RESULT-WO-411 §5-4(rules.ALERT_ROLES = SALES_MANAGER, FARM_MANAGER, FARM_OWNER); 원문 "SM·FM 에게만"은 명세 v1.10 이전 문구
- 변경 전 Title: risk_level이 기준 이상이면 판매·정산 담당자 또는 농장 관리자에게 푸시 알림
- 변경 전 Preconditions: 표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가
- 변경 전 Steps: risk_level=HIGH 기록 후 GET /me/notifications (SALES_MANAGER·FARM_MANAGER / FIELD_WORKER)
- 변경 전 Expected: SALES_MANAGER·FARM_MANAGER에게만 알림 1건, FIELD_WORKER에게는 없음, 기준 미만은 알림 없음
- 변경 전 Spec_Ref: PRD v1.23 FR-RISK-04
- 변경 전 Status: Defined

### TC-FR-DATASRC-02-02(IT) — 정정
- 사유: DDL 18 시드(DATA_SOURCE_VIEW: FO·FM·SM·AM·CO·SA)·API명세 Extended §7(조회는 VIEW)·DATASRC-02-06(일반 사용자도 조회 가능)·W1 MASTER 케이스 정정 선례; RESULT-WO-410 §5-1
- 변경 전 Title: GET /data-sources — 권한 없는 역할·범위 밖 계정은 403
- 변경 전 Preconditions: 허용 역할 FO, SA / 거부 역할 FM, FW, SM, AM, CO
- 변경 전 Steps: 거부 역할과 다른 농가 소속 사용자로 호출
- 변경 전 Expected: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
- 변경 전 Spec_Ref: Permission매핑표 v1.11 · NFR-20
- 변경 전 Status: Defined

### TC-FR-DATASRC-01-02(IT) — 정정
- 사유: API명세 Extended v1.10 §7·RESULT-WO-410 §5-2·3: PATCH 는 부분 수정(생략=변경 없음, 명시적 null·빈 문자열 400, 변경 0건 400); 본문 예 source_url 자리표시값은 URL 형식 검증(http(s))과 충돌
- 변경 전 Title: PATCH /data-sources/{id} — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {license_type: '테스트', usage_scope: '테스트', checked_at: '2027-05-10T09:00:00+09:00', restriction_note: '테스트'} 에서 ① 필수 필드를 하나씩 제거(license_type, usage_scope, checked_at, restriction_note) ② 형식·범위 위반 값 대입(license_type='' (빈 문자열); usage_scope='' (빈 문자열); chec…
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Extended PATCH /data-sources/{id}
- 변경 전 Status: Defined

### TC-FR-DATASRC-01-04(IT) — 정정
- 사유: API명세 Extended v1.10 §7·RESULT-WO-410 §5-3: source_url 은 http(s) URL(host 필수), 본문 예 자리표시값(테스트)은 형식 위반
- 변경 전 Title: POST /data-sources — 권한 보유 역할이 정상 요청
- 변경 전 Preconditions: DATA_SOURCE_MANAGE 권한(DATA_SOURCE_MANAGE) 보유 역할 FO, SA, 필요한 선행 데이터 준비
- 변경 전 Steps: POST /data-sources 를 유효한 값으로 호출 — 본문 예: {source_org: '테스트', source_name: '테스트', source_url: '테스트', license_type: '테스트', usage_scope: '테스트', checked_at: '2027-05-10T09:00:00+09:00', restriction_note: '테스트'}
- 변경 전 Expected: 2xx 응답. source_org, source_name, source_url, license_type, usage_scope, checked_at, restriction_note, review_status? → `data_source_registry` / **[v1.1]** review_status 기본값 PENDING_REVIEW(ADR-0056). Extended부터 checked_at·usage_scope·restriction_note 필수 `[INFERENCE]`
- 변경 전 Spec_Ref: API명세 Extended POST /data-sources
- 변경 전 Status: Defined

### TC-FR-DATASRC-01-05(IT) — 정정
- 사유: API명세 Extended v1.10 §7 POST 필수 강화(source_org·source_name·source_url(http(s))·license_type·usage_scope·checked_at·restriction_note)·RESULT-WO-410 §5-3
- 변경 전 Title: POST /data-sources — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {source_org: '테스트', source_name: '테스트', source_url: '테스트', license_type: '테스트'} 에서 ① 필수 필드를 하나씩 제거(source_org, source_name, source_url, license_type) ② 형식·범위 위반 값 대입(source_org='' (빈 문자열); source_name='' (빈 문자열); source_url='' (빈 문자열); license_type='' (…
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Extended POST /data-sources
- 변경 전 Status: Defined



## 부록 B. PD-17 재지정 전/후와 원문, 보류 목록
| TC | FR | 변경 전 대상 화면 | 변경 후 대상 화면 |
|---|---|---|---|
| TC-FR-GROW-01-11(E2E) | FR-GROW-01 | SCR-GROW-01, SCR-GROW-02, SCR-GROW-M-01 | SCR-GROW-M-01, SCR-GROW-01 |
| TC-FR-GROW-02-04(E2E) | FR-GROW-02 | SCR-GROW-01, SCR-GROW-02, SCR-GROW-M-01 | SCR-GROW-02 |
| TC-FR-GROW-03-04(E2E) | FR-GROW-03 | SCR-GROW-01, SCR-GROW-02, SCR-GROW-M-01 | SCR-GROW-M-01 |
| TC-FR-PEST-01-10(E2E) | FR-PEST-01 | SCR-PEST-01, SCR-PEST-02, SCR-PEST-M-01 | SCR-PEST-M-01, SCR-PEST-01 |
| TC-FR-PEST-02-05(E2E) | FR-PEST-02 | SCR-PEST-01, SCR-PEST-02, SCR-PEST-M-01 | SCR-PEST-M-01, SCR-PEST-02 |
| TC-FR-PEST-03-06(E2E) | FR-PEST-03 | SCR-PEST-01, SCR-PEST-02, SCR-PEST-M-01 | SCR-PEST-M-01, SCR-PEST-02 |
| TC-FR-DISASTER-02-04(E2E) | FR-DISASTER-02 | SCR-DISASTER-01, SCR-DISASTER-M-01 | SCR-DISASTER-01 |
| TC-FR-QUAL-01-08(E2E) | FR-QUAL-01 | SCR-QUAL-01, SCR-QUAL-02 | SCR-QUAL-01 |
| TC-FR-QUAL-02-04(E2E) | FR-QUAL-02 | SCR-QUAL-01, SCR-QUAL-02 | SCR-QUAL-01 |
| TC-FR-QUAL-03-04(E2E) | FR-QUAL-03 | SCR-QUAL-01, SCR-QUAL-02 | SCR-QUAL-01 |
| TC-FR-QUAL-04-14(E2E) | FR-QUAL-04 | SCR-QUAL-01, SCR-QUAL-02 | SCR-QUAL-02 |
| TC-FR-STORE-01-08(E2E) | FR-STORE-01 | SCR-STORE-01, SCR-STORE-02, SCR-STORE-03 | SCR-STORE-01 |
| TC-FR-STORE-02-10(E2E) | FR-STORE-02 | SCR-STORE-01, SCR-STORE-02, SCR-STORE-03 | SCR-STORE-02 |
| TC-FR-STORE-03-04(E2E) | FR-STORE-03 | SCR-STORE-01, SCR-STORE-02, SCR-STORE-03 | SCR-STORE-01 |
| TC-FR-STORE-04-15(E2E) | FR-STORE-04 | SCR-STORE-01, SCR-STORE-02, SCR-STORE-03 | SCR-STORE-M-01, SCR-STORE-03 |
| TC-FR-SALE-03-08(E2E) | FR-SALE-03 | SCR-SALE-01, SCR-SALE-02, SCR-SALE-03 | SCR-SALE-01, SCR-SALE-02 |
| TC-FR-RISK-01-11(E2E) | FR-RISK-01 | SCR-RISK-01, SCR-RISK-M-01 | SCR-RISK-01 |
| TC-FR-RISK-02-08(E2E) | FR-RISK-02 | SCR-RISK-01, SCR-RISK-M-01 | SCR-RISK-01 |

원문(변경 전 Title / Spec_Ref / Status):

- TC-FR-GROW-01-11(E2E): Title=`화면 흐름 — SCR-GROW-01, SCR-GROW-02, SCR-GROW-M-01` / Spec_Ref=`화면설계명세서 SCR-GROW-01, SCR-GROW-02, SCR-GROW-M-01` / Status=`Defined`
- TC-FR-GROW-02-04(E2E): Title=`화면 흐름 — SCR-GROW-01, SCR-GROW-02, SCR-GROW-M-01` / Spec_Ref=`화면설계명세서 SCR-GROW-01, SCR-GROW-02, SCR-GROW-M-01` / Status=`Defined`
- TC-FR-GROW-03-04(E2E): Title=`화면 흐름 — SCR-GROW-01, SCR-GROW-02, SCR-GROW-M-01` / Spec_Ref=`화면설계명세서 SCR-GROW-01, SCR-GROW-02, SCR-GROW-M-01` / Status=`Defined`
- TC-FR-PEST-01-10(E2E): Title=`화면 흐름 — SCR-PEST-01, SCR-PEST-02, SCR-PEST-M-01` / Spec_Ref=`화면설계명세서 SCR-PEST-01, SCR-PEST-02, SCR-PEST-M-01` / Status=`Defined`
- TC-FR-PEST-02-05(E2E): Title=`화면 흐름 — SCR-PEST-01, SCR-PEST-02, SCR-PEST-M-01` / Spec_Ref=`화면설계명세서 SCR-PEST-01, SCR-PEST-02, SCR-PEST-M-01` / Status=`Defined`
- TC-FR-PEST-03-06(E2E): Title=`화면 흐름 — SCR-PEST-01, SCR-PEST-02, SCR-PEST-M-01` / Spec_Ref=`화면설계명세서 SCR-PEST-01, SCR-PEST-02, SCR-PEST-M-01` / Status=`Defined`
- TC-FR-DISASTER-02-04(E2E): Title=`화면 흐름 — SCR-DISASTER-01, SCR-DISASTER-M-01` / Spec_Ref=`화면설계명세서 SCR-DISASTER-01, SCR-DISASTER-M-01` / Status=`Defined`
- TC-FR-QUAL-01-08(E2E): Title=`화면 흐름 — SCR-QUAL-01, SCR-QUAL-02` / Spec_Ref=`화면설계명세서 SCR-QUAL-01, SCR-QUAL-02` / Status=`Defined`
- TC-FR-QUAL-02-04(E2E): Title=`화면 흐름 — SCR-QUAL-01, SCR-QUAL-02` / Spec_Ref=`화면설계명세서 SCR-QUAL-01, SCR-QUAL-02` / Status=`Defined`
- TC-FR-QUAL-03-04(E2E): Title=`화면 흐름 — SCR-QUAL-01, SCR-QUAL-02` / Spec_Ref=`화면설계명세서 SCR-QUAL-01, SCR-QUAL-02` / Status=`Defined`
- TC-FR-QUAL-04-14(E2E): Title=`화면 흐름 — SCR-QUAL-01, SCR-QUAL-02` / Spec_Ref=`화면설계명세서 SCR-QUAL-01, SCR-QUAL-02` / Status=`Defined`
- TC-FR-STORE-01-08(E2E): Title=`화면 흐름 — SCR-STORE-01, SCR-STORE-02, SCR-STORE-03` / Spec_Ref=`화면설계명세서 SCR-STORE-01, SCR-STORE-02, SCR-STORE-03` / Status=`Defined`
- TC-FR-STORE-02-10(E2E): Title=`화면 흐름 — SCR-STORE-01, SCR-STORE-02, SCR-STORE-03` / Spec_Ref=`화면설계명세서 SCR-STORE-01, SCR-STORE-02, SCR-STORE-03` / Status=`Defined`
- TC-FR-STORE-03-04(E2E): Title=`화면 흐름 — SCR-STORE-01, SCR-STORE-02, SCR-STORE-03` / Spec_Ref=`화면설계명세서 SCR-STORE-01, SCR-STORE-02, SCR-STORE-03` / Status=`Defined`
- TC-FR-STORE-04-15(E2E): Title=`화면 흐름 — SCR-STORE-01, SCR-STORE-02, SCR-STORE-03` / Spec_Ref=`화면설계명세서 SCR-STORE-01, SCR-STORE-02, SCR-STORE-03` / Status=`Defined`
- TC-FR-SALE-03-08(E2E): Title=`화면 흐름 — SCR-SALE-01, SCR-SALE-02, SCR-SALE-03` / Spec_Ref=`화면설계명세서 SCR-SALE-01, SCR-SALE-02, SCR-SALE-03` / Status=`Defined`
- TC-FR-RISK-01-11(E2E): Title=`화면 흐름 — SCR-RISK-01, SCR-RISK-M-01` / Spec_Ref=`화면설계명세서 SCR-RISK-01, SCR-RISK-M-01` / Status=`Defined`
- TC-FR-RISK-02-08(E2E): Title=`화면 흐름 — SCR-RISK-01, SCR-RISK-M-01` / Spec_Ref=`화면설계명세서 SCR-RISK-01, SCR-RISK-M-01` / Status=`Defined`

보류(화면 설계서가 해당 FR 을 직접 표기하지 않음):
- TC-FR-GROW-04-04(E2E) (FR-GROW-04, 현재 SCR-GROW-01, SCR-GROW-02, SCR-GROW-M-01)
- TC-FR-PEST-04-06(E2E) (FR-PEST-04, 현재 SCR-PEST-01, SCR-PEST-02, SCR-PEST-M-01)
- TC-FR-DISASTER-04-06(E2E) (FR-DISASTER-04, 현재 SCR-DISASTER-01, SCR-DISASTER-M-01)
- TC-FR-DISASTER-05-06(E2E) (FR-DISASTER-05, 현재 SCR-DISASTER-01, SCR-DISASTER-M-01)
- TC-FR-QUAL-05-06(E2E) (FR-QUAL-05, 현재 SCR-QUAL-01, SCR-QUAL-02)
- TC-FR-QUAL-06-06(E2E) (FR-QUAL-06, 현재 SCR-QUAL-01, SCR-QUAL-02)
- TC-FR-DATASRC-02-03(E2E) (FR-DATASRC-02, 현재 SCR-MASTER-04, SCR-RISK-01, SCR-RISK-M-01)

보류(OFFLINE 골격: 모바일 입력 화면이 없는 FR):
- TC-FR-GROW-02-06(E2E) (FR-GROW-02)
- TC-FR-GROW-04-06(E2E) (FR-GROW-04)
- TC-FR-PEST-04-08(E2E) (FR-PEST-04)
- TC-FR-DISASTER-02-06(E2E) (FR-DISASTER-02)
- TC-FR-DISASTER-04-08(E2E) (FR-DISASTER-04)
- TC-FR-DISASTER-05-08(E2E) (FR-DISASTER-05)
- TC-FR-STORE-01-10(E2E) (FR-STORE-01)
- TC-FR-STORE-02-12(E2E) (FR-STORE-02)
- TC-FR-STORE-03-06(E2E) (FR-STORE-03)
- TC-FR-DATASRC-02-05(E2E) (FR-DATASRC-02)
- TC-FR-RISK-01-13(E2E) (FR-RISK-01)
- TC-FR-RISK-02-10(E2E) (FR-RISK-02)
- TC-FR-RISK-04-09(E2E) (FR-RISK-04)


## 부록 C. 변이 러너 원 로그(요약)
```
M01 DETECTED growth: stage-required items no longer checked (ADR-0078) 13 s
    FAILED tests/backend/integration/growth/test_growth_create.py::test_stage_required_items_missing_is_422_required_by_stage[TILLERING-partial0-missing0-TC-FR-GROW | !!!!!!!!!!!!!!!!!!!!!!!!!! stopping after 1 failures !!!!!!!!!!!!!!!!!!!!!!!!!! | 1 failed, 65 passed, 1 warning in 11.48s
M02 DETECTED quality_change: requester may approve own change (ADR-0056) 10 s
    FAILED tests/backend/integration/quality_change/test_qc_accept.py::test_the_requester_cannot_approve_his_own_change_even_holding_the_approval_right[TC-FR-QUAL-0 | !!!!!!!!!!!!!!!!!!!!!!!!!! stopping after 1 failures !!!!!!!!!!!!!!!!!!!!!!!!!! | 1 failed, 2 passed, 1 warning in 9.09s
M03 DETECTED storage: a PENDING disposal is counted in the stock (ADR-0104/0155) 11 s
    FAILED tests/backend/integration/storage_disposal/test_disposal_decide.py::test_the_lot_view_shows_the_deduction_after_the_approval[TC-FR-STORE-04-02-IT] | !!!!!!!!!!!!!!!!!!!!!!!!!! stopping after 1 failures !!!!!!!!!!!!!!!!!!!!!!!!!! | 1 failed, 4 passed, 1 warning in 10.12s
M04 DETECTED storage: stock-in limit removed (ADR-0055) 13 s
    FAILED tests/backend/integration/storage/test_storage_lots.py::test_entry_limit_is_marketable_minus_core_sales_minus_existing_lots | !!!!!!!!!!!!!!!!!!!!!!!!!! stopping after 1 failures !!!!!!!!!!!!!!!!!!!!!!!!!! | 1 failed, 52 passed, 1 warning in 12.06s
M05 DETECTED sales_lot: allocation sum check removed (FR-SALE-03) 12 s
    FAILED tests/backend/integration/sales_lot/test_sales_lot_create.py::TestIdempotency::test_a_4xx_is_not_stored_so_the_corrected_body_can_use_the_same_key[TC-FR- | !!!!!!!!!!!!!!!!!!!!!!!!!! stopping after 1 failures !!!!!!!!!!!!!!!!!!!!!!!!!! | 1 failed, 29 passed, 1 warning in 11.02s
M06 DETECTED profit: loss_factors subtracted from the net profit (ADR-0055 double deduction) 12 s
    FAILED tests/backend/integration/storage/test_storage_loss.py::test_loss_and_approved_disposal_reduce_the_stock_and_show_as_loss_factors_without_a_second_deduct | !!!!!!!!!!!!!!!!!!!!!!!!!! stopping after 1 failures !!!!!!!!!!!!!!!!!!!!!!!!!! | 1 failed, 19 passed, 1 warning in 11.00s
M07 DETECTED pest_ai: the raw damaged area leaves the server (ADR-0103 whitelist loosened) 11 s
    FAILED tests/backend/integration/pest_ai/test_ai_advice_post.py::test_the_stub_receives_only_the_allowed_items[TC-FR-PEST-02-09-IT] | !!!!!!!!!!!!!!!!!!!!!!!!!! stopping after 1 failures !!!!!!!!!!!!!!!!!!!!!!!!!! | 1 failed, 13 passed, 1 warning in 10.11s
M08 DETECTED market_risk: HIGH alert no longer goes to the SALES_MANAGER 11 s
    FAILED tests/backend/integration/market_risk/test_market_risk_alert.py::test_high_notifies_sales_manager_farm_manager_and_owner_once[TC-FR-RISK-04-10-IT] | !!!!!!!!!!!!!!!!!!!!!!!!!! stopping after 1 failures !!!!!!!!!!!!!!!!!!!!!!!!!! | 1 failed, 1 warning in 9.33s
M09 DETECTED disaster: close check removed (ADR-0043) 5 s
    ERROR tests/backend/integration/disaster/test_disaster_codes.py::test_seed_has_two_groups_and_five_details[TC-FR-DISASTER-04-09-IT] | !!!!!!!!!!!!!!!!!!!!!!!!!! stopping after 1 failures !!!!!!!!!!!!!!!!!!!!!!!!!! | 1 warning, 1 error in 4.10s
M10 DETECTED quality_change: approve/reject routes lose IdempotentRoute (ADR-0058) 6 s
    FAILED tests/qa/test_w4_static.py::test_the_four_w4_approval_routes_are_idempotent_routes_in_the_linter_list | !!!!!!!!!!!!!!!!!!!!!!!!!! stopping after 1 failures !!!!!!!!!!!!!!!!!!!!!!!!!! | 1 failed, 5 passed, 1 warning in 4.53s
M11 DETECTED growth: photo limit raised to 50 (ADR-0150) 14 s
    FAILED tests/backend/integration/growth/test_growth_photos.py::test_total_of_five_and_the_sixth_is_409 | !!!!!!!!!!!!!!!!!!!!!!!!!! stopping after 1 failures !!!!!!!!!!!!!!!!!!!!!!!!!! | 1 failed, 141 passed, 1 warning in 13.22s
M12 DETECTED disaster: FIELD_WORKER money fields no longer recognised (ADR-0176) 12 s
    FAILED tests/backend/integration/disaster/test_disaster_log_write.py::test_field_worker_sending_the_loss_estimate_is_403_and_never_sees_it[TC-FR-DISASTER-01-18- | !!!!!!!!!!!!!!!!!!!!!!!!!! stopping after 1 failures !!!!!!!!!!!!!!!!!!!!!!!!!! | 1 failed, 77 passed, 1 warning in 10.48s
M13 DETECTED approvals: non-approvers get 403 again (QA-D-066 regression) 11 s
    FAILED tests/backend/integration/approvals/test_pending.py::test_roles_without_any_sales_right_get_an_empty_list[TC-FR-SALE-04-05-IT-FIELD_WORKER] | !!!!!!!!!!!!!!!!!!!!!!!!!! stopping after 1 failures !!!!!!!!!!!!!!!!!!!!!!!!!! | 1 failed, 8 passed, 1 warning in 9.84s
M14 DETECTED harvest: committed quantity counts a lot twice again (WO-409 fix reverted) 10 s
    FAILED tests/backend/integration/sales_lot/test_harvest_committed_once.py::test_a_registered_lot_counts_once_in_the_harvest_floor[TC-FR-HARV-05-13-IT] | !!!!!!!!!!!!!!!!!!!!!!!!!! stopping after 1 failures !!!!!!!!!!!!!!!!!!!!!!!!!! | 1 failed, 1 warning in 9.10s
M15 DETECTED storage_disposal: requester may approve own disposal (ADR-0056) 14 s
    FAILED tests/backend/integration/storage_disposal/test_disposal_decide.py::test_the_requester_cannot_approve_or_reject_his_own_disposal[FARM_MANAGER-TC-FR-STORE | !!!!!!!!!!!!!!!!!!!!!!!!!! stopping after 1 failures !!!!!!!!!!!!!!!!!!!!!!!!!! | 1 failed, 47 passed, 1 warning in 12.69s
M16 DETECTED sales: a cycle with a live lot may be sold without allocation (ADR-0055) 11 s
    FAILED tests/backend/integration/sales_lot/test_harvest_committed_once.py::test_two_lots_and_a_lot_sale_are_counted_once_each[TC-FR-HARV-05-13-IT] | !!!!!!!!!!!!!!!!!!!!!!!!!! stopping after 1 failures !!!!!!!!!!!!!!!!!!!!!!!!!! | 1 failed, 2 passed, 1 warning in 9.35s
```

## 부록 D. 수정한 tests/qa 기존 단언의 원문
- `tests/qa/test_w3_gate.py::test_field_worker_gets_no_money_key_from_any_w3_route_and_cannot_use_the_money_routes`: `denied` 목록에 `("GET", "/approvals/pending", farm)` 가 있었고 모든 항목에 `status_code == 403 and error_code == "PERMISSION_DENIED"` 를 단언했다 → 목록에서 제거하고 같은 위치에 `GET /approvals/pending` 의 FW 호출이 `200`·`items == []`·`money_keys == []` 임을 단언(WO-413, ADR-0063 항목 4, ADR-0180 §3). 단언을 약화한 것이 아니라 승인된 결정으로 계약이 바뀐 것이며 응답에 금액 키가 없음은 그대로 확인한다.
- `tests/qa/test_permission_matrix.py::expected_allowed`: 새 인자 `route` 와 `MEMBERSHIP_ONLY` 분기 추가(그 라우트만 7역할 허용). `test_w3_routes_are_inside_the_matrix…` 는 인자 없이 호출하므로 불변.
