# QA-WO-316 — W3 백엔드 게이트: 독립 재실행·교차 검증·NULL-safe·케이스 정정 (2026-11-29)

## 판정
**조건부 PASS.** W3 백엔드(WO-301~312) 케이스 312건(Core 범위, FR-AUTH-25 W5·SALE-03/08 W4 제외)이 독립 재실행에서 모두 통과했고, 독립 교차 테스트 11건이 통과했다(1건은 결함 QA-D-067 의 strict xfail). 정지 조건(3회 FAIL·public 불변 위반·고아 스키마·Core 가 Extended 부재로 실패)에는 해당하지 않는다. 조건은 아래 4가지이며 모두 W3 FE 시작을 막지는 않는다.
1. **QA-D-072(Medium)**: 백엔드 전체를 한 프로세스로 돌리면 PostgreSQL 연결이 100개에 도달해 뒤쪽 폴더가 설정 오류가 된다(최초·재실행 모두). 폴더별로 쪼개 실행하면 전부 통과. CI 구성 전 수정 필요.
2. **QA-D-068(Medium)**: `trace_check` Core 결함 15건 = 낡은 중간 JUnit 3개(5건) + TC-ID 레벨 접미사 불일치 10건. 후자는 케이스 10행 추가로 해소했고, 전자는 메인 세션이 JUnit 3개를 archive 로 옮기면 0 이 된다(그 가정으로 계산: 결함 0).
3. **QA-D-066(Low)**: `GET /approvals/pending` 의 FW·CO·SA 403 은 ADR-0063 항목 4("빈 목록, 403 아님")와 다르다 — 설계 결정 대기.
4. **QA-D-067(Low)**: profit-summary 가 판매 1건당 SQL 2건(N+1).

## 1. 최초 실행 결과 (재시도 없음, 전체 `pytest tests/backend tests/qa`)
| 실행 | 결과 | 비고 |
|---|---|---|
| 최초 `reports/junit-first-WO-316.xml` | 3980 통과 · 3 실패 · **965 오류** · 0 skip (24분 49초) | 오류 965건은 모두 `psycopg2.connect` 의 `UnicodeDecodeError`(서버의 한국어 연결 거절 메시지) — 이 실행 중 내가 다른 DB 작업(변이 검증 10회·ruff·신규 테스트)을 병행했기 때문일 수 있어 격리 재실행으로 확인. 3 실패는 `settlement` 병렬 새 키 테스트(응답 [409,409,500,500]) |
| 격리 재실행 `reports/junit-first-WO-316-run2.xml` | 3981 통과 · 3 실패 · **976 오류** · 1 xfail (23분 26초) | 병렬 DB 작업 없음에도 **같은 폴더에서 같은 방식으로 재현**(나의 신규 11건 포함) → 구현자 자기보고가 폴더별 실행이라 가려졌던 스위트 자체의 연결 소진(QA-D-072). 첫 실행의 실패는 그대로 남긴다 |
| 오류 폴더 분리 실행(폴더 묶음 5개, 각자 별도 프로세스) | settlement 200 · signup+subsidy+user_admin+user_role+variety+verification 392 · work_log+work_log_edit 269 · work_log_photo+work_log_sync+work_plan 264 · tests/qa 83+1 xfail — **모두 통과, 실패 0** | `reports/junit-be-final-w3-1.xml … -5.xml` |
| 합본 `reports/junit-be-final-w3.xml` | 4961건: **4960 통과 · 0 실패 · 0 오류 · 1 xfail(QA-D-067)** | 격리 재실행에서 오류 없던 3752건 + 분리 실행 1209건. 첫 실행의 3 실패 = 연결 소진 상태의 500, 분리 실행에서 200 통과 |
| `ruff check backend tests/qa` / `mypy app` | 0 / 0 (235 파일) | `ruff check .` 는 238건(QA-D-069, 기존 일회성 스크립트·W3 결제/정산 테스트 스타일) |
| 라우트 린터(R1~R4)·TC-DB-06(`.delete(` 가드)·권한 매트릭스 | 모두 통과(`tests/qa` 83, `tests/backend/db` 통과) | 우회·허용 목록 추가 없음 |
| `python -m app.db.sweep` | 고아 0, `--drop` 대상 0 | 공개 스키마 기본 테이블 77개 불변(메타데이터 조회만) |

### 구현 전 실패 JUnit(작업 순서 2) — 모두 존재, 실제로 실패
| WO | 파일 | 실패/전체 |
|---|---|---|
| 301 | `junit-first-WO-301.xml` | 86 실패+1 오류 / 89 |
| 302 | `junit-first-WO-302.xml` | 78+2 오류 / 80 |
| 303 | `junit-first-be-WO-303.xml` | 216+1 / 218 |
| 304 | `…304.xml` | 236+1 / 237 |
| 305 | `…305.xml`·`305-settle.xml` | 74/76 · 4/12(정산 소스 등록) |
| 306 | `…306.xml` | 194/200 |
| 307 | `…307.xml` | 253/253 |
| 308 | `…308.xml`·`308-unit.xml` | 88+2/91 · 수집 오류 1 |
| 309 | `…309.xml`·`309-worker.xml` | 74/75 · 4/4 |
| 310 | `…310.xml` | 87 실패+145 오류 / 235 |
| 311 | `…311.xml` | 10/213 (응용 코드 변경 0인 테스트 전용 WO — 10건은 테스트 작성 오류, 구현 약화 아님) |
| 312 | `…312.xml` | 7/286 (회귀 7건이 수정 대상) |
**없는 것(구현자 보고대로)**: WO-301 추가분(비용 3 라우트 멱등·운영계정)과 WO-312 `reopen_in_pending` 은 선실패 JUnit 이 없다 → §3 변이 검증으로 대체 증명.

## 2. 독립 교차 테스트 — `tests/qa/test_w3_gate.py`(신규 11건), `test_permission_matrix.py`·`test_route_lint.py`(확장)
| # | 내용(근거) | 결과 |
|---|---|---|
| 1 | 수확 → 판매(초과 3,801kg 거절, 3,000kg 등록) → SM 확정 → 같은 SM 정산 403 → AM 정산 201(7,500,000 − 500,000 = 7,000,000) → 입금 4,000,000+3,000,000 → 비용 1,000,000 → 손익(총매출 7,500,000, 순이익 6,500,000, 정산 7,000,000, 받은 7,000,000, 미수 0, CONFIRMED) → 월마감 201 → 비용 등록 409 CLOSED_PERIOD + "재오픈" 안내 → FM 요청 → FM 본인 승인 403 → FO 승인 200 → 비용 등록 201, 감사 ≥ 2 | 통과 |
| 2 | 새 키 재시도 이중 처리 0: 판매(같은 키 재생·새 키 409·행 1), 확정(2회째 409 INVALID_STATE_TRANSITION), 정산(409·유효 정산 1), 입금(409·행 1), 입금 취소 2회 409, 월마감 2회 409(활성 1), 비용(재생·새 키 409·행 1), 비용 취소 2회 409, 배분(합계 1,000,000 보존·재배분 PUT 새 키 낡은 버전 409·합계 1,200,000·취소 2회 409) | 통과 |
| 3 | 노무: HIRED·SELF 각 1행(cost_log), 현금 합계 = `labor_usage.cash_cost_amount` = 200,000, CASH 총비용 200,000, MANAGEMENT ≥ CASH | 통과 |
| 4 | FW: 읽을 수 있는 3 라우트(수확 목록·`/dashboard/worker`·close-status) 응답에 재귀 금액 키 0, 금전 라우트 14개 호출은 모두 403 PERMISSION_DENIED(본문 금액 키 0), 수확 등록에 `unit_price_amount` 를 실으면 400 extra_forbidden·행 불변(수확에는 금액 필드가 없어 W2 의 403 이 아니라 400 — 아래 §5), 정상 수확 201 금액 키 0 | 통과 |
| 5 | 마감 월 20셀(수확 3·비용 3·배분 3·보조금 1·판매 4·정산 2·입금 3·작업일지 1): 모두 409 CLOSED_PERIOD + "재오픈" 안내, 6개 테이블 행 수·판매 상태·감사 불변, 다음 달 쓰기는 201 | 통과 |
| 6 | 분리 승인: 1원짜리 판매를 FO 가 확정 후 같은 FO 가 정산 → 403·정산 행 0, AM 은 201 | 통과 |
| 7 | 준비 계정(FARM_STARTUP_PREP) 대표: 금전·승인 19 라우트 전부 403 PERMISSION_DENIED(판매 등록은 유효 본문으로), 정상 농가 FO 의 같은 비용 등록은 403 아님(대조) | 통과 |
| 8 | FR-PROFIT-07: 정산 1건뿐인 작형 CONFIRMED → 확정 판매 1건(미정산) 추가 시 CONFIRMED 아님·라벨에 "부분/예상"·판매 2/정산 1, 정산 없는 작형도 CONFIRMED 아님 | 통과 |
| 9 | N+1(SQL 문 수, 행 3 → 43): `/cost-logs`·`/cost-logs/summary`·`/sales-logs`·`/harvest-logs`·`/approvals/pending`·`/dashboard/metrics` 는 일정(±1) | 통과 |
| 10 | 위와 같은 측정에서 `/crop-cycles/{id}/profit-summary` 21 → 101문(판매 +40건에 +80) | **xfail(strict) — QA-D-067** |
| 11 | 권한 매트릭스: W3 라우트 39개 × 7역할 + 타 농가 외부인 + 객체 IDOR, 라우트 14개 기대 역할 표를 시드와 독립으로 단언 | 통과 |

### 하네스 확장 (2건 실패 해소)
`World.ids`: `cost_log_id`·`allocation_group_id`·`harvest_log_id`·`sales_log_id`·`settlement_log_id`·`payment_log_id`·`close_period_id`(상태를 바꾸지 않는 프로브 행: 취소된 판매·정산, 입금, 일반·배분 비용, 수확, 2031-07 월마감 행). 모든 요청에 새 `Idempotency-Key`, `close-monthly` 본문 `{period_year_month}`. 라우트 린터: 비용 5 라우트를 `IDEMPOTENT_ROUTES` 에 추가하고 W3 금전 19 라우트가 등록되어 있고 `IdempotentRoute` 인지 고정(R4 가 "미등록이면 통과"하는 구멍을 막음). 단 `require_operational_account` 는 정적 속성이 없어 정적 린트가 불가능해(게이트 함수마다 클로저) **행동 테스트(7번)** 로 대체했다.

## 3. 변이 검증 (구현을 복사본에서 임시 무력화 → 해당 테스트가 실패해야 함; 작업 트리 불변, 스크래치패드 복사본)
| 변이(복사본 1줄) | 실패한 테스트 |
|---|---|
| 비용 라우터의 `state_check=require_operational_account` → `None` | `test_prep_account_is_refused_on_every_cost_write[TC-FR-COST-05-01-IT]` |
| 비용 생성 중복 방지 `if dup is not None:` → `if False:` | `test_idempotency_key_replay_conflict_missing_and_new_key_retry[TC-FR-COST-05-01-IT]` |
| 비용 라우터의 `route_class=IdempotentRoute` 제거 | 같은 테스트 + `test_patch_and_cancel_idempotency[COST-08-01·08-04]` |
| 판매 `_duplicate` → 항상 False | `test_new_key_retry_after_a_lost_response_does_not_sell_twice[SALE-01-03·06-03]` |
| 입금 `is_duplicate` → 항상 False | `…does_not_record_the_payment_twice[SETTLE-06-12]`·병렬 새 키 1회 기록·중복 창 10분 단위 시험 5건 |
| 배분 라우터 운영계정 검사 제거 / `IdempotentRoute` 제거 | `test_prep_account_is_refused[COST-03-04]`·`…refused_on_cancel_and_on_put[COST-09-12]` / 멱등 5종·2회 취소 4건 |
| 보조금 라우터 운영계정 검사 제거 / `IdempotentRoute` 제거 | `test_prep_account_is_refused[COST-04-03]` / `test_idempotency_replay…[COST-04-01]` |
| approvals 소스에서 `CLOSE_PERIOD_REOPEN` 제거 | `test_reopen_in_pending`(WO-312 신규, AUTH-22-01) |
→ 선실패 JUnit 이 없던 WO-301 추가분과 WO-312 재오픈 대기 테스트가 **모두 구현을 무력화하면 실패**함을 확인(10/10).

## 4. Core 교차 의존 NULL-safe 점검 (작업 순서 5)
- **grep**: Core 모듈의 Extended 테이블 접근은 `harvest/service.py::committed_quantity`(`sales_lot_allocation`·`storage_lot`·`inventory_txn` 합계 SELECT)와 `sales/service.py`(판매 등록 시 `storage_lot` 존재 SELECT) 뿐. 쓰기·FK·JOIN 필수 의존은 없다. `data_source` 라우터는 Extended 모듈 자체. 알림의 `MARKET_RISK` 는 문자열 구분이다.
- **실행**: 전체 W3 테스트가 Extended 테이블 **행 0** 상태에서 통과(Extended 시나리오 없음). 합계는 0, "로트 없음"으로 정상 처리.
- **테이블 부재 시**: 임시 스키마에서 Extended 22개 테이블을 DROP 하고 교차 테스트 8건을 돌렸으나 검증 불가였다 — `search_path=<schema>,public`(core/db.py) 때문에 쿼리가 **public 의 같은 이름 테이블로 폴백**해 통과해 버린다. **이 실험은 `public.storage_lot`·`sales_lot_allocation`·`inventory_txn` 을 읽었다**(읽기 전용 SELECT, 임시 스키마 작형 ID 를 조건으로 한 것이라 반환 행 0, 쓰기·DDL 없음). 의도하지 않은 규칙 위반(public 데이터를 읽지 않는다)이므로 여기에 기록한다. 이후 같은 실험은 하지 않았다. 부재 상황은 결함 QA-D-070(Info/수용: DDL 001 이 77개를 한 번에 만들어 "Extended 만 없는 배포"는 없음)으로 정적 분석 결과만 남겼다.

## 5. W3 BE 명세 모순·가정 요약 (자기보고 이월 항목 검증)
- FW 금액 전송: 수확 등록에는 금액 필드가 없어 `unit_price_amount` 는 400 `extra_forbidden`(W2 usage 의 403 규칙과 다름). 금전 라우트는 FW 가 전부 403. WO 문구의 "금액 전송 403"은 usage 라우트에만 해당 — 수용.
- 승인 대기 목록의 요청자 본인 건: ADR-0099(본인 확정 허용)에 따라 포함(ADR-0056 의 요청자 제외는 다른 승인에만). 케이스 3행 정정.
- 순이익은 정산 공제를 빼지 않는다(QA-D-071, 설계 결정 대기).
- 손익확정 엔드포인트·권한 코드 없음(WO-311 공백)·'정지' 상태 DDL 없음: 설계 후속.
- 본문 기반 라우트는 본문 오류 시 400 이 준비 계정 403 보다 먼저(WO-311 수용): 정보 노출 없음, 수용.

## 6. 케이스 정정·재지정·추가 (`test_cases.csv`, CRLF·BOM 유지, `gen_test_cases --force` 미사용)
스크립트 `results/QA-WO-316-case-corrections.py`(정정·재지정 39행), `results/QA-WO-316-pd17-retarget.py`(대상 화면 재지정 25행), `results/QA-WO-316-case-additions.py`(추가 10행, 1,575 → 1,585). 사유는 각 행 Spec_Ref 끝에 `[정정|재지정|추가 2026-11-29, WO-316; …]`, Status 는 `Corrected(…)`/`Redefined(…)`/`Defined`. 모든 정정은 약화가 아니라 **명세·자기모순에 맞춘 것**이며, 원문은 부록 A·B 에 보존.
| 대상 | 정정 요지 |
|---|---|
| HARV-05-01·05-02 | 본문 예를 단계 일관성(03-08)에 맞춤, raw≤0 은 400(§0.5.2; 명세 표의 422 는 설계 후속 정정), PATCH 필수 필드 제거 → reason·변경 0건·형식 위반 400 + 필드 하나만 보내면 200 |
| SALE-01-01·07-02 | `sales_channel` 코드 DIRECT, PATCH 부분 수정 규칙 |
| SALE-04-01·AUTH-22-01·SETTLE-01-01 | 본인 건 제외 문구 → ADR-0099(본인 확정 허용) |
| SALE-04-05·AUTH-22-13·SETTLE-01-05 | "허용 -/거부 7종" 자기모순 → SALES_VIEW 보유자 200(비승인자 빈 목록), FW·CO·SA·범위 밖 403; ADR-0063 항목 4 충돌은 QA-D-066 |
| SALE-05-05 | 정렬 방향 미정의 → 순수익 내림차순(동률 코드 오름차순), 보수적 기본값 |
| SETTLE-01-03·04-02 | `settlement_amount` 서버 계산(필수 목록에서 제외), 공제 초과 422 |
| SETTLE-02-04·06-13 | 입금 POST 의 reason 은 선택, 필수는 PATCH·취소 |
| SETTLE-06-02 | PATCH 부분 수정(reason·잠금 값 필수) |
| SETTLE-06-18 | **정정 불필요**(케이스=명세=구현: 초과 허용+경고+감사 확인) |
| COST-04-01·03, 07-01·03 | 보조금 등록은 FARM_OWNER 만(FM 403, 07-07 과 일치) |
| COST-03-01·03-02·03-09, 09-16, 08-02 | 자리표시 본문 → 유효값·작형 2개·재배면적, PUT 필수 reason·잠금, PATCH 부분 수정 |
| PROFIT-01-03·02-02·04-02·06-02·07-02·08-02·09-02 | 허용 FO·FM·SM·AM(Permission 맵 v1.12), 거부 FW·CO·SA |
| PROFIT-03-02·05-02·05-05 | FW 대시보드는 `GET /dashboard/worker`, `/dashboard/metrics` 는 FW 403 |
| AUTH-22-10 | 마감 기간만 요청 가능(201), 열린 기간·중복 요청 409 INVALID_STATE_TRANSITION |
| AUTH-19-05 | 정산 등록 응답 201 |
| LABOR-04-06·07-04 | ADR-0177 §5 에 따라 하루 환산 시간 FO·FM 읽기·저장 가능, 비허용 역할 차단 유지. **정당성 확인**: ADR-0177 은 Accepted, 케이스 ID 유지, 약화 아님(허용 범위가 명세대로 넓어짐) |
| 추가 10행 | PROFIT-01-04·01-07·01-09·04-06·08-06·09-06(IT)와 06-05·07-05·08-07·09-08(UT) — WO-308 의 실제 테스트가 정의 행과 다른 레벨 접미사를 써 "정의되지 않은 TC-ID" 가 난 것(QA-D-068 B) |
| PD-17 재지정 25행 | 화면설계명세서 Core v1.33 §1 "관련 FR" 열 + 화면 절의 FR 표기 기준(COST 7·HARV 4·SALE 7·SETTLE 5·PROFIT 2). 보류: COST-02·09, SETTLE-05, PROFIT-01·02·04·06·07·08·09(이미 유효 또는 명세 미기재), AUTH-19-02(SCR-ACCOUNT 대상이 어색하나 명세가 SCR-SETTLE 을 명시하지 않음), HARV-02-06·05-11 OFFLINE(PC 화면 FR 의 OFFLINE 골격: 수확은 온라인 전용 API명세 0.5.5) |

## 7. `trace_check` / 매트릭스
- 실제 스캔(`python scripts/trace_check.py`): 결함 15건(낡은 JUnit 3개가 5개 FR 을 Failing 으로 만듦 + 정의 안 된 TC-ID 10).
- 케이스 10행 추가 후, 낡은 JUnit 3개(`reports/junit-it-close_period.xml`, `junit-it-close_period-only.xml`, `junit-it-settlement-run1.xml`)를 제외한 스캔(`QA-D-068`): **결함 0**. 이 계산으로 `matrix.csv` 상태 열을 갱신했고(구조 열 불변), `trace_render.py`·`--check` 일치. Overall `Done` 은 71 FR 그대로(커밋 Evidence 전에는 Done 으로 바꾸지 않음), W3 FR 의 BE_Status 는 `Done`, Test_Status 는 FE 케이스 미작성으로 대부분 Not Written(FE 층은 W3 FE 후).
- 메인 세션이 위 3개 파일을 `reports/archive-selfreports/` 로 옮기기 전에는 실제 `trace_check` 가 5건을 계속 보고한다.

## 8. 실행하지 않은/확인 못 한 항목
uvicorn 별도 프로세스·HTTP 실서버 스모크(임시 스키마 + TestClient 로만 검증), 실제 부하·응답 시간(NFR-04~08), 사람 기준 1분 입력 측정, FE 확인(WO-329), 폴더별 세션 `world` 의 연결 점유 정확한 원인(추정), Extended 테이블 부재 시 실제 동작(위 §4).

## 부록 A. 정정·재지정 전 원문 (39행, 변경 전 Title / Preconditions / Steps / Expected / Spec_Ref / Status)

### TC-FR-HARV-05-01(IT) — 정정
- 사유: RESULT-WO-303 §5(자동 승인: 원물≤0은 400), API명세 §0.5.2 표준 오류(VALIDATION_FAILED 400), TC-FR-HARV-03-08 단계 일관성 규칙(원물≥건조후≥가공후≥상품+비상품), PATCH 부분 수정 규칙; 케이스 본문 예가 네 단계 모두 100이라 03-08 과 모순, 422 표기는 §0.5.2·VALID 케이스(400)와 모순(명세 문구 정정은 설계 후속)
- 변경 전 Title: PATCH /harvest-logs/{id} — 권한 보유 역할이 정상 요청
- 변경 전 Preconditions: HARVEST_CREATE 권한(HARVEST_CREATE) 보유 역할 FO, FM, FW, 필요한 선행 데이터 준비
- 변경 전 Steps: PATCH /harvest-logs/{id} 를 유효한 값으로 호출 — 본문 예: {harvest_date: '2027-05-10', raw_harvest_qty: 100.0, dried_qty: 100.0, processed_qty: 100.0, marketable_qty: 100.0, non_marketable_qty: 100.0}
- 변경 전 Expected: 2xx 응답. harvest_date, raw_harvest_qty, dried_qty, processed_qty, marketable_qty, non_marketable_qty, moisture_percent + reason(필수) → `harvest_log` + `audit_log` / `raw_harvest_qty<=0`이면 `422`(FR-HARV-04). 수정 후 작형의 Σmarketable_qty가 취소되지 않은 Σsales_log.sold_qty보다 작아지면 `409`(FR-SALE-06 한도 역전 방지)
- 변경 전 Spec_Ref: API명세 Core PATCH /harvest-logs/{id}
- 변경 전 Status: Defined

### TC-FR-HARV-05-02(IT) — 정정
- 사유: RESULT-WO-303 §5(자동 승인: 원물≤0은 400), API명세 §0.5.2 표준 오류(VALIDATION_FAILED 400), TC-FR-HARV-03-08 단계 일관성 규칙(원물≥건조후≥가공후≥상품+비상품), PATCH 부분 수정 규칙; 케이스 본문 예가 네 단계 모두 100이라 03-08 과 모순, 422 표기는 §0.5.2·VALID 케이스(400)와 모순(명세 문구 정정은 설계 후속)
- 변경 전 Title: PATCH /harvest-logs/{id} — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {harvest_date: '2027-05-10', raw_harvest_qty: 100.0, dried_qty: 100.0, processed_qty: 100.0} 에서 ① 필수 필드를 하나씩 제거(harvest_date, raw_harvest_qty, dried_qty, processed_qty) ② 형식·범위 위반 값 대입(harvest_date='2027-13-40'; raw_harvest_qty=-1 (또는 0); dried_qty=-1 (…
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core PATCH /harvest-logs/{id}
- 변경 전 Status: Defined

### TC-FR-SALE-01-01(IT) — 정정
- 사유: API명세 Core v1.26 POST /sales-logs(sales_channel 은 코드 5종), TC-FR-SALE-01-08(코드 외는 422); 본문 예 sales_channel:'테스트' 는 01-08 과 모순
- 변경 전 Title: POST /sales-logs — 권한 보유 역할이 정상 요청
- 변경 전 Preconditions: SALES_CREATE 권한(SALES_CREATE) 보유 역할 FO, FM, SM, 필요한 선행 데이터 준비
- 변경 전 Steps: POST /sales-logs 를 유효한 값으로 호출 — 본문 예: {crop_cycle_id: '<uuid>', sold_qty: 100.0, unit_price_amount: 100000, buyer_name: '테스트', sales_channel: '테스트', sold_at: '2027-05-10T09:00:00+09:00'}
- 변경 전 Expected: 2xx 응답. crop_cycle_id, sales_order_id?, sold_qty, unit_price_amount, buyer_name, sales_channel, sold_at → `sales_log` / **Core 단순모델(FR-SALE-06)**: `storage_lot`/`sales_lot_allocation` 미사용, `sold_qty` ≤ (Σharvest_log.marketable_qty − Σ기존 sales_log.sold_qty) 검증만 수행. 확정(2026-09-28): 잔여수량은 저장 컬럼을 두지 않고…
- 변경 전 Spec_Ref: API명세 Core POST /sales-logs
- 변경 전 Status: Defined

### TC-FR-SALE-07-02(IT) — 정정
- 사유: PATCH 부분 수정 규칙(WO 공통 규칙, API명세 §0.5.3 낙관적 잠금), RESULT-WO-304 §5; 필수 필드 하나씩 제거는 PATCH 와 모순
- 변경 전 Title: PATCH /sales-logs/{id} — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {sold_qty: 100.0, unit_price_amount: 100000, buyer_name: '테스트', sales_channel: '테스트'} 에서 ① 필수 필드를 하나씩 제거(sold_qty, unit_price_amount, buyer_name, sales_channel) ② 형식·범위 위반 값 대입(sold_qty=-1 (또는 0); unit_price_amount=-1; buyer_name='' (빈 문자열); sales_chann…
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core PATCH /sales-logs/{id}
- 변경 전 Status: Defined

### TC-FR-SALE-04-05(IT) — 정정
- 사유: ADR-0063 항목 4("승인 권한이 없으면 빈 목록") vs 라우트 린터 R3(모든 라우트는 권한 선언, NFR-20), RESULT-WO-305 §5-1·RESULT-WO-310 §5-4: 구현은 SALES_VIEW 를 선언해 판매 권한 자체가 없는 역할(FW·CO·SA)과 범위 밖 계정은 403, 그 밖의 구성원은 200(승인 권한이 없으면 빈 목록). 원문 "허용 역할 - / 거부 역할 7종 전부"는 HAPPY 케이스(권한 보유 역할 200)와 자기모순. FW·CO·SA 의 403 대 빈 목록은 설계 결정 대기(QA-D-066)
- 변경 전 Title: GET /approvals/pending — 권한 없는 역할·범위 밖 계정은 403
- 변경 전 Preconditions: 허용 역할 - / 거부 역할 FO, FM, FW, SM, AM, CO, SA
- 변경 전 Steps: 거부 역할과 다른 농가 소속 사용자로 호출
- 변경 전 Expected: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
- 변경 전 Spec_Ref: Permission매핑표 v1.11 · NFR-20
- 변경 전 Status: Defined

### TC-FR-AUTH-22-13(IT) — 정정
- 사유: ADR-0063 항목 4("승인 권한이 없으면 빈 목록") vs 라우트 린터 R3(모든 라우트는 권한 선언, NFR-20), RESULT-WO-305 §5-1·RESULT-WO-310 §5-4: 구현은 SALES_VIEW 를 선언해 판매 권한 자체가 없는 역할(FW·CO·SA)과 범위 밖 계정은 403, 그 밖의 구성원은 200(승인 권한이 없으면 빈 목록). 원문 "허용 역할 - / 거부 역할 7종 전부"는 HAPPY 케이스(권한 보유 역할 200)와 자기모순. FW·CO·SA 의 403 대 빈 목록은 설계 결정 대기(QA-D-066)
- 변경 전 Title: GET /approvals/pending — 권한 없는 역할·범위 밖 계정은 403
- 변경 전 Preconditions: 허용 역할 - / 거부 역할 FO, FM, FW, SM, AM, CO, SA
- 변경 전 Steps: 거부 역할과 다른 농가 소속 사용자로 호출
- 변경 전 Expected: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
- 변경 전 Spec_Ref: Permission매핑표 v1.11 · NFR-20
- 변경 전 Status: Defined

### TC-FR-SETTLE-01-05(IT) — 정정
- 사유: ADR-0063 항목 4("승인 권한이 없으면 빈 목록") vs 라우트 린터 R3(모든 라우트는 권한 선언, NFR-20), RESULT-WO-305 §5-1·RESULT-WO-310 §5-4: 구현은 SALES_VIEW 를 선언해 판매 권한 자체가 없는 역할(FW·CO·SA)과 범위 밖 계정은 403, 그 밖의 구성원은 200(승인 권한이 없으면 빈 목록). 원문 "허용 역할 - / 거부 역할 7종 전부"는 HAPPY 케이스(권한 보유 역할 200)와 자기모순. FW·CO·SA 의 403 대 빈 목록은 설계 결정 대기(QA-D-066)
- 변경 전 Title: GET /approvals/pending — 권한 없는 역할·범위 밖 계정은 403
- 변경 전 Preconditions: 허용 역할 - / 거부 역할 FO, FM, FW, SM, AM, CO, SA
- 변경 전 Steps: 거부 역할과 다른 농가 소속 사용자로 호출
- 변경 전 Expected: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
- 변경 전 Spec_Ref: Permission매핑표 v1.11 · NFR-20
- 변경 전 Status: Defined

### TC-FR-SALE-04-01(IT) — 정정
- 사유: ADR-0099(판매 등록자 본인 확정 허용) — 판매 확정·정산 확정 대기 항목에는 요청자 본인 건도 포함. ADR-0056 의 요청자 제외는 등급 변경·폐기·재오픈 요청에만 적용(RESULT-WO-305 §5, RESULT-WO-310 §6). "승인 권한이 없으면 빈 목록" 도 함께 확인
- 변경 전 Title: GET /approvals/pending — 권한 보유 역할이 정상 요청
- 변경 전 Preconditions: 권한 권한(로그인 사용자(응답은 승인 Permission·Data Scope로 필터) 보유 역할 (권한 매핑표 확인), 필요한 선행 데이터 준비
- 변경 전 Steps: GET /approvals/pending 를 유효한 값으로 호출 — 본문 예: {target_id: '<uuid>', title: '테스트', crop_cycle_id: '<uuid>', amount: 100000, requested_at: '2027-05-10T09:00:00+09:00', requested_by: '테스트'}
- 변경 전 Expected: 2xx 응답. 응답 항목: `type`, `target_id`, `title`, `crop_cycle_id`, `amount`(금액 권한 없으면 생략), `requested_at`, `requested_by` / 조회 전용. 승인·반려는 기존 Action API 사용(ADR-0059). 요청자 본인 건 제외(ADR-0056). 승인 권한이 없으면 빈 목록(403 아님)
- 변경 전 Spec_Ref: API명세 Core GET /approvals/pending
- 변경 전 Status: Defined

### TC-FR-AUTH-22-01(IT) — 정정
- 사유: ADR-0099(판매 등록자 본인 확정 허용) — 판매 확정·정산 확정 대기 항목에는 요청자 본인 건도 포함. ADR-0056 의 요청자 제외는 등급 변경·폐기·재오픈 요청에만 적용(RESULT-WO-305 §5, RESULT-WO-310 §6). "승인 권한이 없으면 빈 목록" 도 함께 확인
- 변경 전 Title: GET /approvals/pending — 권한 보유 역할이 정상 요청
- 변경 전 Preconditions: 권한 권한(로그인 사용자(응답은 승인 Permission·Data Scope로 필터) 보유 역할 (권한 매핑표 확인), 필요한 선행 데이터 준비
- 변경 전 Steps: GET /approvals/pending 를 유효한 값으로 호출 — 본문 예: {target_id: '<uuid>', title: '테스트', crop_cycle_id: '<uuid>', amount: 100000, requested_at: '2027-05-10T09:00:00+09:00', requested_by: '테스트'}
- 변경 전 Expected: 2xx 응답. 응답 항목: `type`, `target_id`, `title`, `crop_cycle_id`, `amount`(금액 권한 없으면 생략), `requested_at`, `requested_by` / 조회 전용. 승인·반려는 기존 Action API 사용(ADR-0059). 요청자 본인 건 제외(ADR-0056). 승인 권한이 없으면 빈 목록(403 아님)
- 변경 전 Spec_Ref: API명세 Core GET /approvals/pending
- 변경 전 Status: Defined

### TC-FR-SETTLE-01-01(IT) — 정정
- 사유: ADR-0099(판매 등록자 본인 확정 허용) — 판매 확정·정산 확정 대기 항목에는 요청자 본인 건도 포함. ADR-0056 의 요청자 제외는 등급 변경·폐기·재오픈 요청에만 적용(RESULT-WO-305 §5, RESULT-WO-310 §6). "승인 권한이 없으면 빈 목록" 도 함께 확인
- 변경 전 Title: GET /approvals/pending — 권한 보유 역할이 정상 요청
- 변경 전 Preconditions: 권한 권한(로그인 사용자(응답은 승인 Permission·Data Scope로 필터) 보유 역할 (권한 매핑표 확인), 필요한 선행 데이터 준비
- 변경 전 Steps: GET /approvals/pending 를 유효한 값으로 호출 — 본문 예: {target_id: '<uuid>', title: '테스트', crop_cycle_id: '<uuid>', amount: 100000, requested_at: '2027-05-10T09:00:00+09:00', requested_by: '테스트'}
- 변경 전 Expected: 2xx 응답. 응답 항목: `type`, `target_id`, `title`, `crop_cycle_id`, `amount`(금액 권한 없으면 생략), `requested_at`, `requested_by` / 조회 전용. 승인·반려는 기존 Action API 사용(ADR-0059). 요청자 본인 건 제외(ADR-0056). 승인 권한이 없으면 빈 목록(403 아님)
- 변경 전 Spec_Ref: API명세 Core GET /approvals/pending
- 변경 전 Status: Defined

### TC-FR-SALE-05-05(UT) — 재지정
- 사유: FR-SALE-05 "채널별 순수익 비교": 정렬 방향 미정의 → 보수적 기본값(순수익 내림차순, 동률은 채널 코드 오름차순), RESULT-WO-305 §5, rules.py channel_summary
- 변경 전 Title: 채널별 순수익 비교
- 변경 전 Preconditions: 표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가
- 변경 전 Steps: 직판 매출 3,000,000(수수료 0), 공판장 매출 4,000,000(수수료 400,000·운송 100,000)
- 변경 전 Expected: 직판 3,000,000 / 공판장 3,500,000, 채널별 순수익 정렬
- 변경 전 Spec_Ref: PRD v1.23 FR-SALE-05
- 변경 전 Status: Defined

### TC-FR-SETTLE-01-03(IT) — 정정
- 사유: API명세 Core v1.26 §12 정정행(EG-17): settlement_amount 는 서버 계산(판매금액−수수료−운송비−기타공제), 요청 본문에서 제거; RESULT-WO-306 §5
- 변경 전 Title: POST /sales-logs/{id}/settlement — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {commission_amount: 100000, transport_cost_amount: 100000, other_deduction_amount: 100000, settlement_amount: 100000} 에서 ① 필수 필드를 하나씩 제거(commission_amount, transport_cost_amount, other_deduction_amount, settlement_amount) ② 형식·범위 위반 값 대입(commission_amou…
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core POST /sales-logs/{id}/settlement
- 변경 전 Status: Defined

### TC-FR-SETTLE-04-02(IT) — 정정
- 사유: API명세 Core v1.26 §12 정정행(EG-17): settlement_amount 는 서버 계산(판매금액−수수료−운송비−기타공제), 요청 본문에서 제거; RESULT-WO-306 §5
- 변경 전 Title: POST /sales-logs/{id}/settlement — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {commission_amount: 100000, transport_cost_amount: 100000, other_deduction_amount: 100000, settlement_amount: 100000} 에서 ① 필수 필드를 하나씩 제거(commission_amount, transport_cost_amount, other_deduction_amount, settlement_amount) ② 형식·범위 위반 값 대입(commission_amou…
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core POST /sales-logs/{id}/settlement
- 변경 전 Status: Defined

### TC-FR-SETTLE-02-04(IT) — 정정
- 사유: API명세 Core v1.26 §12: POST /settlements/{id}/payments 본문은 paid_amount·paid_at·payment_method(reason 없음), reason 필수는 PATCH /payments/{id}·POST /payments/{id}/cancel; RESULT-WO-307 §5-2
- 변경 전 Title: POST /settlements/{id}/payments — 사유 필수이고 audit_log 에 전후값이 남는다
- 변경 전 Preconditions: 권한 보유 역할
- 변경 전 Steps: reason 없이 / 있이 호출 후 audit_log 조회
- 변경 전 Expected: reason 없으면 400, 있으면 audit_log(행위자·역할·사유·before/after) 1건 기록
- 변경 전 Spec_Ref: API명세 Core POST /settlements/{id}/payments
- 변경 전 Status: Defined

### TC-FR-SETTLE-06-13(IT) — 정정
- 사유: API명세 Core v1.26 §12: POST /settlements/{id}/payments 본문은 paid_amount·paid_at·payment_method(reason 없음), reason 필수는 PATCH /payments/{id}·POST /payments/{id}/cancel; RESULT-WO-307 §5-2
- 변경 전 Title: POST /settlements/{id}/payments — 사유 필수이고 audit_log 에 전후값이 남는다
- 변경 전 Preconditions: 권한 보유 역할
- 변경 전 Steps: reason 없이 / 있이 호출 후 audit_log 조회
- 변경 전 Expected: reason 없으면 400, 있으면 audit_log(행위자·역할·사유·before/after) 1건 기록
- 변경 전 Spec_Ref: API명세 Core POST /settlements/{id}/payments
- 변경 전 Status: Defined

### TC-FR-SETTLE-06-02(IT) — 정정
- 사유: PATCH 부분 수정 규칙, API명세 §12 PATCH /payments/{id}(reason 필수·expected_updated_at), RESULT-WO-307 §5-4
- 변경 전 Title: PATCH /payments/{id} — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {paid_amount: 100000, paid_at: '2027-05-10T09:00:00+09:00'} 에서 ① 필수 필드를 하나씩 제거(paid_amount, paid_at) ② 형식·범위 위반 값 대입(paid_amount=-1; paid_at='2027-13-40T99:00')
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core PATCH /payments/{id}
- 변경 전 Status: Defined

### TC-FR-COST-04-01(IT) — 정정
- 사유: FR-COST-07 본문(보조금 등록은 농장 대표 FARM_OWNER), Permission 매핑표 v1.12, TC-FR-COST-07-07(FARM_MANAGER 403); 허용 역할 목록 FO, FM 은 COST_CREATE 보유 역할에서 자동 생성된 값으로 07-07 과 모순; RESULT-WO-302 §5-A-1
- 변경 전 Title: POST /cost-logs/subsidies — 권한 보유 역할이 정상 요청
- 변경 전 Preconditions: COST_CREATE 권한(COST_CREATE) 보유 역할 FO, FM, 필요한 선행 데이터 준비
- 변경 전 Steps: POST /cost-logs/subsidies 를 유효한 값으로 호출 — 본문 예: {subsidy_type_code: '테스트', subsidy_name: '테스트', amount: 100000}
- 변경 전 Expected: 2xx 응답. subsidy_type_code, subsidy_name, amount → `cost_log`(subsidy_type_code 포함)
- 변경 전 Spec_Ref: API명세 Core POST /cost-logs/subsidies
- 변경 전 Status: Defined

### TC-FR-COST-07-01(IT) — 정정
- 사유: FR-COST-07 본문(보조금 등록은 농장 대표 FARM_OWNER), Permission 매핑표 v1.12, TC-FR-COST-07-07(FARM_MANAGER 403); 허용 역할 목록 FO, FM 은 COST_CREATE 보유 역할에서 자동 생성된 값으로 07-07 과 모순; RESULT-WO-302 §5-A-1
- 변경 전 Title: POST /cost-logs/subsidies — 권한 보유 역할이 정상 요청
- 변경 전 Preconditions: COST_CREATE 권한(COST_CREATE) 보유 역할 FO, FM, 필요한 선행 데이터 준비
- 변경 전 Steps: POST /cost-logs/subsidies 를 유효한 값으로 호출 — 본문 예: {subsidy_type_code: '테스트', subsidy_name: '테스트', amount: 100000}
- 변경 전 Expected: 2xx 응답. subsidy_type_code, subsidy_name, amount → `cost_log`(subsidy_type_code 포함)
- 변경 전 Spec_Ref: API명세 Core POST /cost-logs/subsidies
- 변경 전 Status: Defined

### TC-FR-COST-04-03(IT) — 정정
- 사유: FR-COST-07 본문(보조금 등록은 농장 대표 FARM_OWNER), Permission 매핑표 v1.12, TC-FR-COST-07-07(FARM_MANAGER 403); 허용 역할 목록 FO, FM 은 COST_CREATE 보유 역할에서 자동 생성된 값으로 07-07 과 모순; RESULT-WO-302 §5-A-1
- 변경 전 Title: POST /cost-logs/subsidies — 권한 없는 역할·범위 밖 계정은 403
- 변경 전 Preconditions: 허용 역할 FO, FM / 거부 역할 FW, SM, AM, CO, SA
- 변경 전 Steps: 거부 역할과 다른 농가 소속 사용자로 호출
- 변경 전 Expected: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
- 변경 전 Spec_Ref: Permission매핑표 v1.11 · NFR-20
- 변경 전 Status: Defined

### TC-FR-COST-07-03(IT) — 정정
- 사유: FR-COST-07 본문(보조금 등록은 농장 대표 FARM_OWNER), Permission 매핑표 v1.12, TC-FR-COST-07-07(FARM_MANAGER 403); 허용 역할 목록 FO, FM 은 COST_CREATE 보유 역할에서 자동 생성된 값으로 07-07 과 모순; RESULT-WO-302 §5-A-1
- 변경 전 Title: POST /cost-logs/subsidies — 권한 없는 역할·범위 밖 계정은 403
- 변경 전 Preconditions: 허용 역할 FO, FM / 거부 역할 FW, SM, AM, CO, SA
- 변경 전 Steps: 거부 역할과 다른 농가 소속 사용자로 호출
- 변경 전 Expected: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
- 변경 전 Spec_Ref: Permission매핑표 v1.11 · NFR-20
- 변경 전 Status: Defined

### TC-FR-COST-03-01(IT) — 정정
- 사유: API명세 Core v1.26 E절(작형 2개 이상), RESULT-WO-302 §5-A-2·5; 본문 예 자리표시값('테스트')은 유효한 분류·기준이 아님
- 변경 전 Title: POST /cost-logs/allocations — 권한 보유 역할이 정상 요청
- 변경 전 Preconditions: COST_CREATE 권한(COST_CREATE) 보유 역할 FO, FM, 필요한 선행 데이터 준비
- 변경 전 Steps: POST /cost-logs/allocations 를 유효한 값으로 호출 — 본문 예: {cost_category: '테스트', cost_detail_code_id: '<uuid>', amount: 100000, allocation_basis: '테스트', target_crop_cycle_ids: '<uuid>'}
- 변경 전 Expected: 2xx 응답. cost_category, cost_detail_code_id, amount, allocation_basis, target_crop_cycle_ids[] → `cost_log`(cost_origin='ALLOCATED') N행 / 필지·농장·장비 공동비용을 배분기준으로 나눠 여러 작형에 생성 **[v1.4]** 생성된 N행에 같은 `allocation_group_id`를 부여(DDL 2)
- 변경 전 Spec_Ref: API명세 Core POST /cost-logs/allocations
- 변경 전 Status: Defined

### TC-FR-COST-03-02(IT) — 정정
- 사유: RESULT-WO-302 §5-A-2: 자리표시 본문 정정, target_crop_cycle_ids(2개 이상)도 필수
- 변경 전 Title: POST /cost-logs/allocations — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {cost_category: '테스트', cost_detail_code_id: '<uuid>', amount: 100000, allocation_basis: '테스트'} 에서 ① 필수 필드를 하나씩 제거(cost_category, cost_detail_code_id, amount, allocation_basis) ② 형식·범위 위반 값 대입(cost_category='' (빈 문자열); cost_detail_code_id='not-a-uuid'; a…
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core POST /cost-logs/allocations
- 변경 전 Status: Defined

### TC-FR-COST-03-09(IT) — 정정
- 사유: RESULT-WO-302 §5-A-3·5(basis 는 allocation_basis 별칭, AREA 는 대상 작형의 재배면적 필요)
- 변경 전 Title: 배분 등록
- 변경 전 Preconditions: 표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가
- 변경 전 Steps: POST /cost-logs/allocations {amount, basis:'AREA', target_crop_cycle_ids:[A,B]}
- 변경 전 Expected: 201, 대상 작형마다 cost_log 행 + allocation_group_id 동일, Idempotency-Key 필수
- 변경 전 Spec_Ref: PRD v1.23 FR-COST-03
- 변경 전 Status: Defined

### TC-FR-COST-09-16(IT) — 정정
- 사유: RESULT-WO-302 §5-B-9, API명세 §0.5.3(PUT 은 expected_updated_at·reason 필수)
- 변경 전 Title: 공동비용 배분 1건 단위 재배분(총액·기준·대상 작형 변경)
- 변경 전 Preconditions: 표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가
- 변경 전 Steps: PUT /cost-logs/allocations/{allocation_group_id} {amount:1200000, basis, target_crop_cycle_ids:[A]}
- 변경 전 Expected: 같은 배분의 모든 행이 한 트랜잭션으로 재계산, 대상에서 빠진 작형(B) 행은 금액 0으로 남음
- 변경 전 Spec_Ref: PRD v1.23 FR-COST-09
- 변경 전 Status: Defined

### TC-FR-COST-08-02(IT) — 정정
- 사유: PATCH 부분 수정 규칙, RESULT-WO-301 §5-A-1
- 변경 전 Title: PATCH /cost-logs/{id} — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {cost_detail_code_id: '<uuid>', amount: 100000} 에서 ① 필수 필드를 하나씩 제거(cost_detail_code_id, amount) ② 형식·범위 위반 값 대입(cost_detail_code_id='not-a-uuid'; amount=-1)
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core PATCH /cost-logs/{id}
- 변경 전 Status: Defined

### TC-FR-PROFIT-01-03(IT) — 정정
- 사유: Permission 매핑표 v1.12·DDL 18 시드: PROFIT_VIEW 는 FO·FM·SM·AM 에 부여(화면 FR-PROFIT-05 역할별 차별화); 원문 "허용 역할 - / 거부 역할 7종 전부"는 같은 FR 의 HAPPY 케이스와 자기모순; RESULT-WO-308 §5
- 변경 전 Title: GET /crop-cycles/{id}/profit-summary — 권한 없는 역할·범위 밖 계정은 403
- 변경 전 Preconditions: 허용 역할 - / 거부 역할 FO, FM, FW, SM, AM, CO, SA
- 변경 전 Steps: 거부 역할과 다른 농가 소속 사용자로 호출
- 변경 전 Expected: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
- 변경 전 Spec_Ref: Permission매핑표 v1.11 · NFR-20
- 변경 전 Status: Defined

### TC-FR-PROFIT-02-02(IT) — 정정
- 사유: Permission 매핑표 v1.12·DDL 18 시드: PROFIT_VIEW 는 FO·FM·SM·AM 에 부여(화면 FR-PROFIT-05 역할별 차별화); 원문 "허용 역할 - / 거부 역할 7종 전부"는 같은 FR 의 HAPPY 케이스와 자기모순; RESULT-WO-308 §5
- 변경 전 Title: GET /crop-cycles/{id}/profit-summary — 권한 없는 역할·범위 밖 계정은 403
- 변경 전 Preconditions: 허용 역할 - / 거부 역할 FO, FM, FW, SM, AM, CO, SA
- 변경 전 Steps: 거부 역할과 다른 농가 소속 사용자로 호출
- 변경 전 Expected: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
- 변경 전 Spec_Ref: Permission매핑표 v1.11 · NFR-20
- 변경 전 Status: Defined

### TC-FR-PROFIT-04-02(IT) — 정정
- 사유: Permission 매핑표 v1.12·DDL 18 시드: PROFIT_VIEW 는 FO·FM·SM·AM 에 부여(화면 FR-PROFIT-05 역할별 차별화); 원문 "허용 역할 - / 거부 역할 7종 전부"는 같은 FR 의 HAPPY 케이스와 자기모순; RESULT-WO-308 §5
- 변경 전 Title: GET /crop-cycles/{id}/profit-summary — 권한 없는 역할·범위 밖 계정은 403
- 변경 전 Preconditions: 허용 역할 - / 거부 역할 FO, FM, FW, SM, AM, CO, SA
- 변경 전 Steps: 거부 역할과 다른 농가 소속 사용자로 호출
- 변경 전 Expected: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
- 변경 전 Spec_Ref: Permission매핑표 v1.11 · NFR-20
- 변경 전 Status: Defined

### TC-FR-PROFIT-06-02(IT) — 정정
- 사유: Permission 매핑표 v1.12·DDL 18 시드: PROFIT_VIEW 는 FO·FM·SM·AM 에 부여(화면 FR-PROFIT-05 역할별 차별화); 원문 "허용 역할 - / 거부 역할 7종 전부"는 같은 FR 의 HAPPY 케이스와 자기모순; RESULT-WO-308 §5
- 변경 전 Title: GET /crop-cycles/{id}/profit-summary — 권한 없는 역할·범위 밖 계정은 403
- 변경 전 Preconditions: 허용 역할 - / 거부 역할 FO, FM, FW, SM, AM, CO, SA
- 변경 전 Steps: 거부 역할과 다른 농가 소속 사용자로 호출
- 변경 전 Expected: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
- 변경 전 Spec_Ref: Permission매핑표 v1.11 · NFR-20
- 변경 전 Status: Defined

### TC-FR-PROFIT-07-02(IT) — 정정
- 사유: Permission 매핑표 v1.12·DDL 18 시드: PROFIT_VIEW 는 FO·FM·SM·AM 에 부여(화면 FR-PROFIT-05 역할별 차별화); 원문 "허용 역할 - / 거부 역할 7종 전부"는 같은 FR 의 HAPPY 케이스와 자기모순; RESULT-WO-308 §5
- 변경 전 Title: GET /crop-cycles/{id}/profit-summary — 권한 없는 역할·범위 밖 계정은 403
- 변경 전 Preconditions: 허용 역할 - / 거부 역할 FO, FM, FW, SM, AM, CO, SA
- 변경 전 Steps: 거부 역할과 다른 농가 소속 사용자로 호출
- 변경 전 Expected: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
- 변경 전 Spec_Ref: Permission매핑표 v1.11 · NFR-20
- 변경 전 Status: Defined

### TC-FR-PROFIT-08-02(IT) — 정정
- 사유: Permission 매핑표 v1.12·DDL 18 시드: PROFIT_VIEW 는 FO·FM·SM·AM 에 부여(화면 FR-PROFIT-05 역할별 차별화); 원문 "허용 역할 - / 거부 역할 7종 전부"는 같은 FR 의 HAPPY 케이스와 자기모순; RESULT-WO-308 §5
- 변경 전 Title: GET /crop-cycles/{id}/profit-summary — 권한 없는 역할·범위 밖 계정은 403
- 변경 전 Preconditions: 허용 역할 - / 거부 역할 FO, FM, FW, SM, AM, CO, SA
- 변경 전 Steps: 거부 역할과 다른 농가 소속 사용자로 호출
- 변경 전 Expected: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
- 변경 전 Spec_Ref: Permission매핑표 v1.11 · NFR-20
- 변경 전 Status: Defined

### TC-FR-PROFIT-09-02(IT) — 정정
- 사유: Permission 매핑표 v1.12·DDL 18 시드: PROFIT_VIEW 는 FO·FM·SM·AM 에 부여(화면 FR-PROFIT-05 역할별 차별화); 원문 "허용 역할 - / 거부 역할 7종 전부"는 같은 FR 의 HAPPY 케이스와 자기모순; RESULT-WO-308 §5
- 변경 전 Title: GET /crop-cycles/{id}/profit-summary — 권한 없는 역할·범위 밖 계정은 403
- 변경 전 Preconditions: 허용 역할 - / 거부 역할 FO, FM, FW, SM, AM, CO, SA
- 변경 전 Steps: 거부 역할과 다른 농가 소속 사용자로 호출
- 변경 전 Expected: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
- 변경 전 Spec_Ref: Permission매핑표 v1.11 · NFR-20
- 변경 전 Status: Defined

### TC-FR-PROFIT-03-02(IT) — 재지정
- 사유: ADR-0176·FR-AUTH-04: FIELD_WORKER 는 판매단가·입금액·손익이 없는 별도 응답을 받아야 하는데 GET /dashboard/metrics 는 PROFIT_VIEW(FW 403)이므로 FW 대시보드는 GET /dashboard/worker(WORK_LOG_VIEW, 금액 키 없음)로 분리(RESULT-WO-309 §5-1, STATE 메모 91); 03-02·05-02 와 05-05 의 충돌 해소
- 변경 전 Title: GET /dashboard/metrics — 권한 없는 역할·범위 밖 계정은 403
- 변경 전 Preconditions: 허용 역할 FO, FM, SM, AM / 거부 역할 FW, CO, SA
- 변경 전 Steps: 거부 역할과 다른 농가 소속 사용자로 호출
- 변경 전 Expected: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
- 변경 전 Spec_Ref: Permission매핑표 v1.11 · NFR-20
- 변경 전 Status: Defined

### TC-FR-PROFIT-05-02(IT) — 재지정
- 사유: ADR-0176·FR-AUTH-04: FIELD_WORKER 는 판매단가·입금액·손익이 없는 별도 응답을 받아야 하는데 GET /dashboard/metrics 는 PROFIT_VIEW(FW 403)이므로 FW 대시보드는 GET /dashboard/worker(WORK_LOG_VIEW, 금액 키 없음)로 분리(RESULT-WO-309 §5-1, STATE 메모 91); 03-02·05-02 와 05-05 의 충돌 해소
- 변경 전 Title: GET /dashboard/metrics — 권한 없는 역할·범위 밖 계정은 403
- 변경 전 Preconditions: 허용 역할 FO, FM, SM, AM / 거부 역할 FW, CO, SA
- 변경 전 Steps: 거부 역할과 다른 농가 소속 사용자로 호출
- 변경 전 Expected: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
- 변경 전 Spec_Ref: Permission매핑표 v1.11 · NFR-20
- 변경 전 Status: Defined

### TC-FR-PROFIT-05-05(IT) — 재지정
- 사유: ADR-0176·FR-AUTH-04: FIELD_WORKER 는 판매단가·입금액·손익이 없는 별도 응답을 받아야 하는데 GET /dashboard/metrics 는 PROFIT_VIEW(FW 403)이므로 FW 대시보드는 GET /dashboard/worker(WORK_LOG_VIEW, 금액 키 없음)로 분리(RESULT-WO-309 §5-1, STATE 메모 91); 03-02·05-02 와 05-05 의 충돌 해소
- 변경 전 Title: 역할별 차별화된 대시보드 응답
- 변경 전 Preconditions: 표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가
- 변경 전 Steps: GET /dashboard/metrics (FARM_OWNER / FARM_MANAGER / FIELD_WORKER)
- 변경 전 Expected: 대표는 손익·승인 대기, 관리자는 작업·비용 중심, FIELD_WORKER 응답에서는 판매단가·입금액·손익 필드가 아예 없음
- 변경 전 Spec_Ref: PRD v1.23 FR-PROFIT-05
- 변경 전 Status: Defined

### TC-FR-AUTH-22-10(IT) — 정정
- 사유: API명세 Core v1.26 POST /close-periods/{id}/reopen-requests("마감된 기간만 요청 가능, 같은 기간에 대기 요청이 있으면 409"), ADR-0080, RESULT-WO-310 §5-3; 원문 "마감된 기간이면 409 CLOSED_PERIOD" 는 마감 기간이 정상 경로라는 명세와 모순. 마감 기간 쓰기가 409 CLOSED_PERIOD+재오픈 안내인 것은 TC-FR-AUTH-20-xx·WORK-09-01·05 가 증명
- 변경 전 Title: POST /close-periods/{id}/reopen-requests — 마감된 기간이면 409 CLOSED_PERIOD
- 변경 전 Preconditions: 대상 연월/작형이 마감됨
- 변경 전 Steps: 마감 기간에 해당하는 값으로 호출
- 변경 전 Expected: 409 CLOSED_PERIOD + 재오픈 절차 안내, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core POST /close-periods/{id}/reopen-requests
- 변경 전 Status: Defined

### TC-FR-AUTH-19-05(IT) — 정정
- 사유: API명세 Core v1.26 POST /sales-logs/{id}/settlement(생성 201), RESULT-WO-306 §5·RESULT-WO-311 §5
- 변경 전 Title: 다른 사용자는 정산 가능
- 변경 전 Preconditions: 표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가
- 변경 전 Steps: SALES_MANAGER 확정 후 ACCOUNT_MANAGER 정산
- 변경 전 Expected: 200
- 변경 전 Spec_Ref: PRD v1.23 FR-AUTH-19
- 변경 전 Status: Defined

### TC-FR-LABOR-04-06(E2E) — 재지정
- 사유: ADR-0177 결정 5(하루 환산 시간 설정 권한을 LABOR_MANAGE 로 정렬, FARM_MANAGER 포함), QA-D-059·064, RESULT-WO-233 §5(구현 단언 'FM 저장 비활성' → 'FM 읽기·저장 가능'); 약화가 아니라 승인된 결정(ADR-0177 Accepted)에 의한 계약 변경이며 케이스 ID 유지, 비허용 역할 차단 단언은 그대로
- 변경 전 Title: 화면 권한 — 권한 없는 역할은 메뉴·버튼이 숨겨지거나 사유와 함께 비활성
- 변경 전 Preconditions: 허용 역할 / 비허용 역할 각각 로그인
- 변경 전 Steps: 같은 화면 진입 후 Action 확인
- 변경 전 Expected: 비허용 역할: 메뉴 비노출 또는 버튼 비활성+사유(CLAUDE 행 단위 CRUD 규칙), 직접 URL 진입도 차단. 민감정보(판매단가·손익)는 FIELD_WORKER 에 미노출
- 변경 전 Spec_Ref: 화면설계명세서 · ADR-0061
- 변경 전 Status: Defined

### TC-FR-LABOR-07-04(E2E) — 재지정
- 사유: ADR-0177 결정 5(하루 환산 시간 설정 권한을 LABOR_MANAGE 로 정렬, FARM_MANAGER 포함), QA-D-059·064, RESULT-WO-233 §5(구현 단언 'FM 저장 비활성' → 'FM 읽기·저장 가능'); 약화가 아니라 승인된 결정(ADR-0177 Accepted)에 의한 계약 변경이며 케이스 ID 유지, 비허용 역할 차단 단언은 그대로
- 변경 전 Title: 화면 권한 — 권한 없는 역할은 메뉴·버튼이 숨겨지거나 사유와 함께 비활성
- 변경 전 Preconditions: 허용 역할 / 비허용 역할 각각 로그인
- 변경 전 Steps: 같은 화면 진입 후 Action 확인
- 변경 전 Expected: 비허용 역할: 메뉴 비노출 또는 버튼 비활성+사유(CLAUDE 행 단위 CRUD 규칙), 직접 URL 진입도 차단. 민감정보(판매단가·손익)는 FIELD_WORKER 에 미노출
- 변경 전 Spec_Ref: 화면설계명세서 · ADR-0061
- 변경 전 Status: Defined


## 부록 B. PD-17 대상 화면 재지정 (25행) 전/후와 원문, 보류 목록

| TC | FR | 변경 전 대상 화면 | 변경 후 대상 화면 |
|---|---|---|---|
| TC-FR-COST-01-04(E2E) | FR-COST-01 | SCR-COST-01, SCR-COST-02 | SCR-COST-01 |
| TC-FR-COST-03-06(E2E) | FR-COST-03 | SCR-COST-01, SCR-COST-02 | SCR-COST-02 |
| TC-FR-COST-04-05(E2E) | FR-COST-04 | SCR-COST-01, SCR-COST-02 | SCR-COST-02, SCR-PROFIT-01 |
| TC-FR-COST-05-04(E2E) | FR-COST-05 | SCR-COST-01, SCR-COST-02 | SCR-COST-02 |
| TC-FR-COST-06-04(E2E) | FR-COST-06 | SCR-COST-01, SCR-COST-02 | SCR-COST-02 |
| TC-FR-COST-07-04(E2E) | FR-COST-07 | SCR-COST-01, SCR-COST-02 | SCR-COST-02 |
| TC-FR-COST-08-09(E2E) | FR-COST-08 | SCR-COST-01, SCR-COST-02 | SCR-COST-01 |
| TC-FR-HARV-02-04(E2E) | FR-HARV-02 | SCR-HARV-01, SCR-HARV-M-01 | SCR-HARV-01 |
| TC-FR-HARV-03-04(E2E) | FR-HARV-03 | SCR-HARV-01, SCR-HARV-M-01 | SCR-HARV-M-01 |
| TC-FR-HARV-04-02(E2E) | FR-HARV-04 | SCR-HARV-01, SCR-HARV-M-01 | SCR-HARV-M-01 |
| TC-FR-HARV-05-09(E2E) | FR-HARV-05 | SCR-HARV-01, SCR-HARV-M-01 | SCR-HARV-01 |
| TC-FR-SALE-01-05(E2E) | FR-SALE-01 | SCR-SALE-01, SCR-SALE-02, SCR-SALE-03 | SCR-SALE-01 |
| TC-FR-SALE-02-04(E2E) | FR-SALE-02 | SCR-SALE-01, SCR-SALE-02, SCR-SALE-03 | SCR-SALE-01 |
| TC-FR-SALE-04-06(E2E) | FR-SALE-04 | SCR-SALE-01, SCR-SALE-02, SCR-SALE-03 | SCR-SALE-02 |
| TC-FR-SALE-05-03(E2E) | FR-SALE-05 | SCR-SALE-01, SCR-SALE-02, SCR-SALE-03 | SCR-SALE-03 |
| TC-FR-SALE-06-06(E2E) | FR-SALE-06 | SCR-SALE-01, SCR-SALE-02, SCR-SALE-03 | SCR-SALE-01 |
| TC-FR-SALE-07-13(E2E) | FR-SALE-07 | SCR-SALE-01, SCR-SALE-02, SCR-SALE-03 | SCR-SALE-02 |
| TC-FR-SETTLE-01-06(E2E) | FR-SETTLE-01 | SCR-SETTLE-01, SCR-SETTLE-02, SCR-COMMON-01 | SCR-SETTLE-01 |
| TC-FR-SETTLE-02-06(E2E) | FR-SETTLE-02 | SCR-SETTLE-01, SCR-SETTLE-02 | SCR-SETTLE-02 |
| TC-FR-SETTLE-03-04(E2E) | FR-SETTLE-03 | SCR-SETTLE-01, SCR-SETTLE-02 | SCR-SETTLE-02 |
| TC-FR-SETTLE-04-05(E2E) | FR-SETTLE-04 | SCR-SETTLE-01, SCR-SETTLE-02 | SCR-SETTLE-01 |
| TC-FR-SETTLE-06-15(E2E) | FR-SETTLE-06 | SCR-SETTLE-01, SCR-SETTLE-02 | SCR-SETTLE-02 |
| TC-FR-PROFIT-03-04(E2E) | FR-PROFIT-03 | SCR-PROFIT-01, SCR-COMMON-01, SCR-HOME-PC-01 | SCR-HOME-PC-01 |
| TC-FR-PROFIT-05-03(E2E) | FR-PROFIT-05 | SCR-PROFIT-01, SCR-COMMON-01, SCR-HOME-PC-01 | SCR-HOME-PC-01 |
| TC-FR-SALE-08-04(E2E) | FR-SALE-08 | SCR-SALE-01, SCR-SALE-02, SCR-SALE-03 | SCR-SALE-01 |

원문(변경 전 Title / Spec_Ref / Status) 전문:

- TC-FR-COST-01-04(E2E): Title=`화면 흐름 — SCR-COST-01, SCR-COST-02` / Spec_Ref=`화면설계명세서 SCR-COST-01, SCR-COST-02` / Status=`Defined`
- TC-FR-COST-03-06(E2E): Title=`화면 흐름 — SCR-COST-01, SCR-COST-02` / Spec_Ref=`화면설계명세서 SCR-COST-01, SCR-COST-02` / Status=`Defined`
- TC-FR-COST-04-05(E2E): Title=`화면 흐름 — SCR-COST-01, SCR-COST-02` / Spec_Ref=`화면설계명세서 SCR-COST-01, SCR-COST-02` / Status=`Defined`
- TC-FR-COST-05-04(E2E): Title=`화면 흐름 — SCR-COST-01, SCR-COST-02` / Spec_Ref=`화면설계명세서 SCR-COST-01, SCR-COST-02` / Status=`Defined`
- TC-FR-COST-06-04(E2E): Title=`화면 흐름 — SCR-COST-01, SCR-COST-02` / Spec_Ref=`화면설계명세서 SCR-COST-01, SCR-COST-02` / Status=`Defined`
- TC-FR-COST-07-04(E2E): Title=`화면 흐름 — SCR-COST-01, SCR-COST-02` / Spec_Ref=`화면설계명세서 SCR-COST-01, SCR-COST-02` / Status=`Defined`
- TC-FR-COST-08-09(E2E): Title=`화면 흐름 — SCR-COST-01, SCR-COST-02` / Spec_Ref=`화면설계명세서 SCR-COST-01, SCR-COST-02` / Status=`Defined`
- TC-FR-HARV-02-04(E2E): Title=`화면 흐름 — SCR-HARV-01, SCR-HARV-M-01` / Spec_Ref=`화면설계명세서 SCR-HARV-01, SCR-HARV-M-01` / Status=`Defined`
- TC-FR-HARV-03-04(E2E): Title=`화면 흐름 — SCR-HARV-01, SCR-HARV-M-01` / Spec_Ref=`화면설계명세서 SCR-HARV-01, SCR-HARV-M-01` / Status=`Defined`
- TC-FR-HARV-04-02(E2E): Title=`화면 흐름 — SCR-HARV-01, SCR-HARV-M-01` / Spec_Ref=`화면설계명세서 SCR-HARV-01, SCR-HARV-M-01` / Status=`Defined`
- TC-FR-HARV-05-09(E2E): Title=`화면 흐름 — SCR-HARV-01, SCR-HARV-M-01` / Spec_Ref=`화면설계명세서 SCR-HARV-01, SCR-HARV-M-01` / Status=`Defined`
- TC-FR-SALE-01-05(E2E): Title=`화면 흐름 — SCR-SALE-01, SCR-SALE-02, SCR-SALE-03` / Spec_Ref=`화면설계명세서 SCR-SALE-01, SCR-SALE-02, SCR-SALE-03` / Status=`Defined`
- TC-FR-SALE-02-04(E2E): Title=`화면 흐름 — SCR-SALE-01, SCR-SALE-02, SCR-SALE-03` / Spec_Ref=`화면설계명세서 SCR-SALE-01, SCR-SALE-02, SCR-SALE-03` / Status=`Defined`
- TC-FR-SALE-04-06(E2E): Title=`화면 흐름 — SCR-SALE-01, SCR-SALE-02, SCR-SALE-03` / Spec_Ref=`화면설계명세서 SCR-SALE-01, SCR-SALE-02, SCR-SALE-03` / Status=`Defined`
- TC-FR-SALE-05-03(E2E): Title=`화면 흐름 — SCR-SALE-01, SCR-SALE-02, SCR-SALE-03` / Spec_Ref=`화면설계명세서 SCR-SALE-01, SCR-SALE-02, SCR-SALE-03` / Status=`Defined`
- TC-FR-SALE-06-06(E2E): Title=`화면 흐름 — SCR-SALE-01, SCR-SALE-02, SCR-SALE-03` / Spec_Ref=`화면설계명세서 SCR-SALE-01, SCR-SALE-02, SCR-SALE-03` / Status=`Defined`
- TC-FR-SALE-07-13(E2E): Title=`화면 흐름 — SCR-SALE-01, SCR-SALE-02, SCR-SALE-03` / Spec_Ref=`화면설계명세서 SCR-SALE-01, SCR-SALE-02, SCR-SALE-03` / Status=`Defined`
- TC-FR-SETTLE-01-06(E2E): Title=`화면 흐름 — SCR-SETTLE-01, SCR-SETTLE-02, SCR-COMMON-01` / Spec_Ref=`화면설계명세서 SCR-SETTLE-01, SCR-SETTLE-02, SCR-COMMON-01` / Status=`Defined`
- TC-FR-SETTLE-02-06(E2E): Title=`화면 흐름 — SCR-SETTLE-01, SCR-SETTLE-02` / Spec_Ref=`화면설계명세서 SCR-SETTLE-01, SCR-SETTLE-02` / Status=`Defined`
- TC-FR-SETTLE-03-04(E2E): Title=`화면 흐름 — SCR-SETTLE-01, SCR-SETTLE-02` / Spec_Ref=`화면설계명세서 SCR-SETTLE-01, SCR-SETTLE-02` / Status=`Defined`
- TC-FR-SETTLE-04-05(E2E): Title=`화면 흐름 — SCR-SETTLE-01, SCR-SETTLE-02` / Spec_Ref=`화면설계명세서 SCR-SETTLE-01, SCR-SETTLE-02` / Status=`Defined`
- TC-FR-SETTLE-06-15(E2E): Title=`화면 흐름 — SCR-SETTLE-01, SCR-SETTLE-02` / Spec_Ref=`화면설계명세서 SCR-SETTLE-01, SCR-SETTLE-02` / Status=`Defined`
- TC-FR-PROFIT-03-04(E2E): Title=`화면 흐름 — SCR-PROFIT-01, SCR-COMMON-01, SCR-HOME-PC-01` / Spec_Ref=`화면설계명세서 SCR-PROFIT-01, SCR-COMMON-01, SCR-HOME-PC-01` / Status=`Defined`
- TC-FR-PROFIT-05-03(E2E): Title=`화면 흐름 — SCR-PROFIT-01, SCR-COMMON-01, SCR-HOME-PC-01` / Spec_Ref=`화면설계명세서 SCR-PROFIT-01, SCR-COMMON-01, SCR-HOME-PC-01` / Status=`Defined`
- TC-FR-SALE-08-04(E2E): Title=`화면 흐름 — SCR-SALE-01, SCR-SALE-02, SCR-SALE-03` / Spec_Ref=`화면설계명세서 SCR-SALE-01, SCR-SALE-02, SCR-SALE-03` / Status=`Defined`

보류(화면 설계서에 해당 FR 의 화면이 없거나 이미 유효):
- TC-FR-COST-02-02(E2E) (FR-COST-02, 현재 SCR-COST-01, SCR-COST-02)
- TC-FR-COST-09-14(E2E) (FR-COST-09, 현재 SCR-COST-01, SCR-COST-02)
- TC-FR-SETTLE-05-07(E2E) (FR-SETTLE-05, 현재 SCR-SETTLE-01, SCR-SETTLE-02)
- TC-FR-PROFIT-01-05(E2E) (FR-PROFIT-01, 현재 SCR-PROFIT-01)
- TC-FR-PROFIT-02-04(E2E) (FR-PROFIT-02, 현재 SCR-PROFIT-01)
- TC-FR-PROFIT-04-04(E2E) (FR-PROFIT-04, 현재 SCR-PROFIT-01)
- TC-FR-PROFIT-06-03(E2E) (FR-PROFIT-06, 현재 SCR-PROFIT-01)
- TC-FR-PROFIT-07-03(E2E) (FR-PROFIT-07, 현재 SCR-PROFIT-01)
- TC-FR-PROFIT-08-04(E2E) (FR-PROFIT-08, 현재 SCR-PROFIT-01)
- TC-FR-PROFIT-09-04(E2E) (FR-PROFIT-09, 현재 SCR-PROFIT-01)
- TC-FR-AUTH-19-02(E2E) (FR-AUTH-19, 현재 SCR-ACCOUNT-01, SCR-ACCOUNT-02, SCR-ACCOUNT-03)
- TC-FR-SALE-03-08(E2E) (FR-SALE-03, 현재 SCR-SALE-01, SCR-SALE-02, SCR-SALE-03)

보류(OFFLINE 골격: 모바일 입력 화면이 없는 FR):
- TC-FR-HARV-02-06(E2E) (FR-HARV-02)
- TC-FR-HARV-05-11(E2E) (FR-HARV-05)

## 부록 C. 추가 10행 원문 없음(신규 행)
TC-FR-PROFIT-01-04(IT)·01-07(IT)·01-09(IT)·04-06(IT)·06-05(UT)·07-05(UT)·08-06(IT)·08-07(UT)·09-06(IT)·09-08(UT).
