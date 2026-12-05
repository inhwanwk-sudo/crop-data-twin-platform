# RESULT-WO-411 — 시장위험 기록·판매 의사결정·위험 알림(수동 가격)

## ① 요약
**조건부 PASS (자기보고, qa 미검증).** 대상 BE 케이스 29건(FR-RISK-01·02·04) 전부 통과·skip 0. 시장가는 수동 입력만(자동 수집 코드 없음), `price_source_id` 필수, PROHIBITED 출처 400, 작물 단위 원가는 생산량 가중평균(1,075 예시 통과), HIGH 알림은 총괄 보충(ADR-0180)에 따라 **SALES_MANAGER·FARM_MANAGER·FARM_OWNER**. 조건: ① `tests/qa/test_permission_matrix.py` 2건은 새 경로 파라미터 해석기(`risk_id`·`crop_id`) 미등록으로 실패한다(WO-410의 `source_id`에서 이미 멈춤 — WO-416 qa 몫, 아래 ⑥ 레시피). ② `market_risk_log`에 계정(농가) 열이 없어 사이클 없는 기록의 계정 귀속을 작성자 소속으로 대체(⑤-1, 설계 공백).

## ② 변경 파일 (수정 가능 경로 밖 0건)
- 신규 `backend/app/modules/market_risk/{__init__,rules,schemas,service,gates,router}.py`
- 신규 `tests/backend/integration/market_risk/{conftest,mr_tcmark,test_market_risk_rules,test_market_risk_api,test_market_risk_alert,test_market_risk_unit_cost}.py`
- `docs/orchestration/wo/WO-411.md`(진행 로그), 본 결과서, `reports/junit-first-WO-411.xml`, `reports/first-run-WO-411.log`, `reports/junit-it-market_risk.xml`
- 공유 파일·core·main·DDL·docs/design·matrix·test_cases 변경 **0건**. 라우터는 `register_module_routers`가 자동 포함.

엔드포인트(권한): `GET /crop-cycles/{id}/unit-cost`·`GET /crops/{id}/unit-cost`·`GET /market-risks`·`GET /market-risks/{id}` = MARKET_RISK_VIEW(FO·FM·SM), `POST /market-risks`·`PATCH /market-risks/{id}`·`POST /market-risks/{id}/cancel` = MARKET_RISK_CREATE(FO·SM). 새 테이블·열·권한 코드·상태 값 없음.

## ③ 실행·최초 실행
- **최초 실행(구현 전)**: `reports/junit-first-WO-411.xml`(로그 `reports/first-run-WO-411.log`) — 280건 중 **278 실패**·2 통과(404가 우연히 기대와 같은 가드 2건)·오류 0·skip 0. 실패 사유: 모듈 없음(404 / `ModuleNotFoundError`).
- 구현 후: `python -m pytest tests/backend/integration/market_risk -p no:cacheprovider --junitxml=reports/junit-it-market_risk.xml` → **276 통과**, 실패 0, 오류 0, skip 0(최초 구현 직후 실행은 4건 실패 — 테스트 자체의 오류(타 계정 소유주를 거부 역할 목록에 둠, 문자열 id를 `authorize`에 전달) 2종을 고쳐 통과, 케이스 약화 없음; 기대값은 그대로).
- `ruff check backend/app/modules/market_risk tests/backend/integration/market_risk` 0, `mypy app/modules/market_risk` 0.
- qa 가드: `test_route_lint`·`test_ci_tools` 통과(새 라우트 전부 권한 선언). `test_permission_matrix` 2건은 ⑥의 해석기 미등록으로 실패(WO-410의 `source_id`에서 먼저 중단; 이 WO 단독 원인 아님).
- `python -m app.db.sweep`: 고아 스키마 3개가 보이나 병렬 WO(404·405)의 실행 중 스키마로 판단(내 실행은 종료 시 스스로 정리). `--drop` 미사용.
- 운영 farm_db `public` 접근 0(모든 DB 작업은 임시 스키마).

## ④ TC 통과표 (BE 29건 전부 PASS)
| TC | 결과 | 검증 내용 |
|---|---|---|
| RISK-01-01 | PASS | 작형 원가 = profit 총비용 ÷ Σ상품수량(FO·FM·SM), 보조금(경영 상쇄) 반영, 취소 비용·취소 수확 제외 |
| RISK-01-02 | PASS | 목록 FO·FM·SM, 필터 crop_cycle_id·crop_id·risk_level, `source` 4키 객체, 페이지(limit·offset·total) |
| RISK-01-03 | PASS | FO·SM 등록 201, `source`·`reference_gap`·audit CREATE, 선택 필드 생략 가능 |
| RISK-01-04 | PASS | 필수 5종 제거·형식 25종 위반 400 + field_errors, 행 수 불변 |
| RISK-01-05 | PASS | 취소 200, cancelled_at/by/reason + audit CANCEL |
| RISK-01-06 | PASS | reason 없음·빈값·공백·null·비문자 400 |
| RISK-01-07 | PASS | 재취소·취소 뒤 PATCH 409 INVALID_STATE_TRANSITION, 상태 불변 |
| RISK-01-08 | PASS | reason 없으면 400·audit 0, 있으면 audit 1건(행위자·역할·사유·before/after) |
| RISK-01-09 | PASS | 원가 조회 FW·AM·CO·SA·무소속·타 농가 403, FO·FM·SM 허용 |
| RISK-01-10 | PASS(UT) | 경계 0·소수점·큰 값·음수·수량 0 → null, 취소 작형 제외, 반올림 half-up |
| RISK-01-14 | PASS | crop_cycle_id로 작물 유도, 원가 조회 값 사용, 가격 출처 필수, 작물·작형 불일치 400 |
| RISK-01-15 | PASS(UT·IT) | (1,000×3,000+1,300×1,000)/4,000 = 1,075(단순 평균 1,150 아님), 수량 0 작형 제외·`excluded_cycle_count`, 타 계정·취소 작형 제외 |
| RISK-01-16 | PASS | PROHIBITED 400(field price_source_id), 없는 출처 404, 나머지 3상태 허용·표시 |
| RISK-02-01 | PASS | 목록(취소 제외, 최신 관측일 순, 페이지 400/422 경계) |
| RISK-02-02 | PASS | PATCH 5필드 + reason, 미지정 열 불변, 응답 `reference_gap` 재계산 |
| RISK-02-03 | PASS | 빈 문자열·음수·null(필수 3종)·형식·허용 안 된 필드 400, 변경 없음 400, 생략=무변경 |
| RISK-02-04 | PASS | reason 필수, audit before/after·역할 |
| RISK-02-05·06 | PASS | POST 정상·위반(01-03·04와 동일 본문) |
| RISK-02-07 | PASS(시드 기준) | 목록 FW·AM·CO·SA·무소속 403, 타 계정 지정 403 (⑤-2 참조) |
| RISK-02-11 | PASS(DDL 값) | 4값 허용 + 이력(audit), 외 값 400 (⑤-3 참조) |
| RISK-04-01 | PASS | 상세 FO·FM·SM, `source`+`reference_gap`, 취소 기록도 조회 |
| RISK-04-02 | PASS | `GET /me/notifications`에 DOM-22 알림이 본인 것만 혼합 조회, 푸시에서 상세 바로 열림 |
| RISK-04-03·11 | PASS | 읽음 처리(READ·read_at, 재호출 시 최초 시각 유지), 타인 알림 403/404 |
| RISK-04-04·05 | PASS | POST 정상·위반(01-03·04와 동일 본문) |
| RISK-04-06 | PASS | 상세 FW·AM·CO·SA·무소속·타 계정 403, 없는 id 403(타 계정과 동일), 형식 오류 id 404 |
| RISK-04-10 | PASS(명세 기준) | HIGH 등록 시 FO·FM·SM(+소속 계정의 해당 역할 전원) 각 1건, FW·AM·CO·타 계정 없음, LOW·MEDIUM·미지정 없음, 취소 후 알림 유지 (⑤-4) |

추가(케이스 외) 테스트: PATCH로 HIGH가 될 때만 알림(HIGH→HIGH 없음, 재상승은 새 알림), 마감·검증 실패 PATCH는 알림 0, 철회·비활성 구성원 제외·두 역할 보유자 1건, 마감 월·시즌 쓰기 3종 409 CLOSED_PERIOD(재오픈 안내), **마감 판정이 상태 전이 검사보다 먼저**(취소 행 재취소가 CLOSED_PERIOD), 금액 가드(FW 합성 컨텍스트 403 `money_not_allowed`·키 제거), `/work-logs/sync` 거부(오프라인 불가), 공개 함수 4종 호출, 알림 본문에 금액어 없음.

## ⑤ 설계 공백·불일치(가정 포함)
1. **[설계 공백 — ADR/DDL 필요] `market_risk_log`에 계정(`farm_business_id`) 열이 없다.** 작형이 있는 기록은 작형의 계정에 귀속되지만 `crop_cycle_id`가 선택(케이스 본문도 `crop_id`만)이라 작형 없는 기록은 저장 위치가 없다. 보수적 기본값(A-1): 작형 없는 기록은 **작성자(`created_by`)가 소속(과거 포함)인 모든 계정**에 귀속 — 계정이 여럿인 작성자는 등록 시 `farm_business_id`를 지정해야 하지만(미지정 400) 저장되지 않으므로 같은 작성자의 다른 계정에서도 보인다(테스트에서 관찰). 알림 수신 계정은 등록 시점의 지정 계정으로 정확하다. 권장: `market_risk_log.farm_business_id` 추가 DDL + ADR(총괄 판단). 그 전까지 위 동작이 유효.
2. **RISK-02-07(GET /market-risks 거부 역할)**: 케이스는 "허용 역할 -, 거부 FO·FM·FW·SM·AM·CO·SA"(생성된 자리표시 문구 `권한 권한()`)로 RISK-02-01·04-01(허용 FO·FM·SM)과 모순. **시드·명세를 따랐다**(VIEW = FO·FM·SM; FW·AM·CO·SA·무소속 403). qa 정정 요청.
3. **RISK-02-11**: 케이스는 분할판매를 `SPLIT_SALE`로 쓰나 DDL CHECK·명세 값은 `PARTIAL_SALE`. **DDL 값 4종**(SELL_NOW·HOLD_STORAGE·PARTIAL_SALE·REVIEW_CONTRACT)을 허용하고 `SPLIT_SALE`은 400으로 단언. qa 정정 요청(케이스 값 → `PARTIAL_SALE`).
4. **RISK-04-10 수신자(사전 식별 불일치 3, 총괄 보충)**: 케이스 'SM·FM에게만' vs 명세 v1.10(HG-19)·ADR-0180 '+FARM_OWNER'. **명세를 따라** `rules.ALERT_ROLES = (SALES_MANAGER, FARM_MANAGER, FARM_OWNER)` 한 곳에 상수화(케이스 정정 시 상수 한 줄 변경, 테스트의 `RECIPIENTS` 목록 한 줄). 본 구현은 케이스 문구의 "FIELD_WORKER 무알림·기준 미만 무알림"을 모두 충족.
5. **케이스 본문 vs 명세(POST)**: 01-03·04-04 본문 예(`risk_type:'테스트'`, `price_source_id` 없음, `price_source:'테스트'`)는 명세 v1.10(HG-17: `price_source_id` 필수)·DDL(risk_type CHECK)과 충돌하는 자리표시. 테스트는 유효 값을 사용. 01-14는 `crop_id`·`observed_date`·`price_source` 생략 표기를 쓰나 01-04가 필수로 규정하므로 **필수 = observed_date·market_price·price_source·price_source_id, crop_id는 crop_cycle_id가 있으면 생략 가능(작형 작물로 유도, 불일치 400)**.
6. **A-2 마감 기준일**: `observed_date`(+작형 시즌 마감)를 `close_guard.assert_open`으로 가장 먼저 판정(ADR-0178 §1, 보충 2항). PATCH는 `observed_date`를 바꾸지 않으므로 이월 월 검사 없음.
7. **A-3 `reference_gap`**(명세에 식 없음): `cost_gap_pct = (원가 − 시장가) ÷ 시장가 × 100`(양수 = 원가가 시장가보다 높음), `target_gap_pct`는 같은 식의 목표가, 부가로 `market_below_cost`·`market_below_target`. 시장가 ≤ 0 또는 입력 누락이면 null. 조회 시 계산(저장 안 함).
8. **A-4 반올림**: 원가·차이율 소수 2자리 half-up(명세·ADR에 반올림 규칙 없음 — PENDING 등록 대상). `market_price`는 > 0, 원가·목표가는 ≥ 0(상한 10^12, 메모 ≤ 2000자)도 같은 성격의 가정.
9. **A-5 PATCH**: 부분 수정. null: `risk_level`·`market_price`·`price_source_id` 400, `note`·`decision_action`은 비우기 허용. 변경 없음 400. `assert_selectable`은 출처를 **바꿀 때만** 적용(나중에 PROHIBITED가 된 기존 출처가 무관한 정정을 막지 않음). `market_risk_log`에 `updated_at`이 없고 금전·승인 API(§0.5.3)가 아니라서 낙관적 잠금·`IdempotentRoute` 없음(행 잠금 `FOR UPDATE`).
10. **FIELD_WORKER 금액(ADR-0176 §2)**: 시드상 FW는 MARKET_RISK_VIEW·CREATE가 없어 7개 엔드포인트 전부 403(응답에 금액 없음). 시드가 바뀔 경우를 대비해 서비스에 `reject_money_input`(금액 전송 403 `money_not_allowed`)·`hide_money`(키 제거: market_price·internal_cost_per_kg·target_price·reference_gap·total_cost_amount)를 두고 합성 컨텍스트로 단위 검증. 명세 '422' 대신 ADR-0176(나중 결정)의 403.
11. **FW 본인 기록만 정정(명세 §0)**: FW에 권한이 없어 해당 없음(시드 변경 시 재검토).
12. **푸시 발송**: 등록·상승 시 `notification_log`(DOM-22·MARKET_RISK_ALERT·related_entity_type `market_risk_log`·PENDING)를 W2 `create_notification`으로 만든다. 실제 푸시는 W2 `notification_dispatch` 잡이 보낸다(구독 없으면 재시도 후 FAILED, 인박스에는 남음). 본문은 금액·원가 용어 없는 고정 문구(`rules.ALERT_MESSAGE`).
13. **`unit-cost` GET의 profit read-through**: `get_profit_summary`는 `profit_summary`를 upsert하는 읽기 통과 함수라 GET 안에서 쓰기가 일어나지만 **커밋하지 않는다**(요청 종료 시 롤백). 부작용 없음.
14. 작형 상태 제한: 시장위험 기록은 판단 보조 자료라 작형 상태(CANCELLED 등)와 무관하게 허용(명세에 제한 없음).
15. 알림 수신자에서 작성자 본인도 제외하지 않음(역할 보유자 전원, 명세 문구).

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- **공개 함수(`market_risk.__all__`)**: `get_market_risk(conn, ctx, id)`, `list_market_risks(conn, ctx, *, crop_cycle_id, crop_id, risk_level, limit, offset)`, `unit_cost_of_cycle(conn, ctx, crop_cycle_id)`, `unit_cost_of_crop(conn, ctx, crop_id)`. 다른 모듈의 사용은 이들만. 이 WO가 import한 타 모듈 공개 함수: `crop_cycle`(get_cycle_scope·ensure_cycle_access·visible_cycle_ids), `harvest.marketable_qty_total`, `profit.list_profit_summaries`, `data_source_ext`(source_object·assert_selectable), `notification.create_notification`.
- **World.ids 해석기 목록(WO-416 등록)**:

| 경로 파라미터 | 데이터 생성 방법 |
|---|---|
| `risk_id` | 농가 A의 `crop_cycle_id`가 있는 활성 작형 + 승인된 `data_source_registry` 행을 만들고 `POST /market-risks`(FARM_OWNER, 본문 `crop_cycle_id`·`observed_date`·`market_price`·`price_source`·`price_source_id`) → 응답 `risk_id`. 정리는 `notification_log(related_entity_id)`·`audit_log(entity_id)`·`market_risk_log` 삭제 |
| `crop_id`(`/crops/{crop_id}/unit-cost`) | 농가 A 작형의 `crop_id`(작형 행에서 읽음). 이 경로는 쿼리 `farm_business_id`가 계정을 정함 |
| `crop_cycle_id`(`/crop-cycles/{id}/unit-cost`) | 기존 해석기(작형) 그대로 |
| `source_id` | WO-410 레시피 그대로(전제) |

  허용 역할: VIEW 계열 FO·FM·SM, CREATE 계열(POST·PATCH·cancel) FO·SM. 사이클 없는 기록은 해석기에서 쓰지 말 것(⑤-1).
- **케이스 정정 요청(qa, WO-416)**: RISK-02-07(⑤-2), RISK-02-11(`SPLIT_SALE`→`PARTIAL_SALE`, ⑤-3), RISK-04-10(수신자에 FARM_OWNER, ⑤-4), 01-03·04-04 본문 예(⑤-5).
- **케이스 추가 제안(qa)**: `NEW-RISK-CLOSE-01`(마감 월·시즌 409, 마감 우선 판정), `NEW-RISK-ALERT-01`(PATCH 상승만 알림·취소 후 유지), `NEW-RISK-FWMONEY-01`(금액 가드), `NEW-RISK-SYNC-01`(sync 거부), `NEW-RISK-SCOPE-01`(타 계정 403·없는 id 403·형식 오류 404).
- **총괄(PENDING 등록 대상)**: ⑤-1(계정 열 DDL+ADR), ⑤-7·8(차이율 식·반올림·입력 상한).
- **WO-427(FE) 메모**: 응답에 `source`(4키)·`reference_gap`·`risk_id`; 목록은 `{items,total,limit,offset}`; 계정이 여럿인 사용자는 `farm_business_id` 필수; 작형을 고르면 `crop_id`는 생략 가능; 분할판매 값은 `PARTIAL_SALE`; 원가 미리채움은 `GET /crop-cycles/{id}/unit-cost`(수량 없으면 null).

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션. 산출물: `reports/junit-first-WO-411.xml`, `reports/junit-it-market_risk.xml`, `reports/first-run-WO-411.log`.

## ⑧ 남은 일
qa(WO-416): `risk_id`·`crop_id` 해석기 등록, 케이스 정정·추가, matrix 상태 갱신. 총괄: ⑤-1 설계 공백(계정 열) 결정. 매트릭스·test_cases는 이 WO에서 건드리지 않음.
