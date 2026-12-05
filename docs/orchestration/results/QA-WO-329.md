# QA-WO-329 — W3 게이트: 독립 재실행·스모크 5 시나리오·Core 128 FR 감사 (2026-11-30)

## 판정
**조건부 PASS — W4 시작 가능(조건 5개, 모두 W4 착수를 막지 않음).** 독립 재실행에서 백엔드 4990건·프런트 단위 721건·전체 Playwright(데스크톱+모바일) 2121건이 모두 통과했고(실패 0), 실백엔드 E2E 55건과 스모크 5 시나리오가 통과했으며, 이중 처리는 한 번도 발생하지 않았다. 정지 조건(3회 FAIL·public 불변 위반·고아 스키마·스모크 이중 처리)에는 해당하지 않는다.

조건(담당):
1. 낡은 JUnit `reports/junit-fe-WO-327-matrix.xml` 을 `reports/archive-selfreports/` 로 이동(메인 세션, QA-D-075). 이동 전에는 `trace_check` 가 FR-AUTH-04·12 를 Failing 으로 보고한다. 이 파일을 임시로 제외하면 결함 0.
2. 구현 WO 가 제안한 `NEW-…` 케이스 22건의 테스트 이름을 정식 TC-ID 로 변경(backend·frontend, QA-D-074). 전까지 FR-SETTLE-03·AUTH-06·AUTH-13 은 Test 상태가 Passing 이 아니다(AUTH-06·13 은 Done → In Progress 로 내려왔다 — 테스트는 통과하지만 이름에 TC-ID 가 없어서).
3. `profit.real.ts` 두 곳 수정(frontend, QA-D-073; 제품 정상은 사본으로 확인).
4. 횡단 권한 FR(AUTH-03·04·12·19)의 운영 코드 `@trace`(QA-D-077), 중복 라우트 `GET /equipment/cost-summary` 정리(QA-D-076).
5. 커밋 후 Evidence 기록 → Done 전환(50 FR, `results/w3_done_candidates.json`).

## 1. 독립 재실행 — 최초 실행(재시도 없음)
| 대상 | 명령(요지) | 결과 | JUnit |
|---|---|---|---|
| 백엔드 전체(단일 프로세스) | `python -m pytest tests/backend tests/qa -p no:cacheprovider --tb=short -q` | **4990 통과 · 0 실패 · 0 오류 · 0 skip**(52분 38초; QA-D-072 의 연결 소진 재발 없음) | `reports/junit-first-WO-329-be.xml`(최종 = 같은 내용 `junit-be-final-WO-329.xml`) |
| 프런트 단위 | `npm test` | 69 파일 · **721 통과** | `reports/junit-first-WO-329-fe-unit.xml` |
| typecheck / build | `npm run typecheck`·`npm run build` | 통과 / 통과 | 로그 `reports/first-run-WO-329-{typecheck,build}.log` |
| 전체 Playwright(모의 API, 데스크톱 1280×800 + 모바일 390×844, 포트 5181, axe 포함) | `npx playwright test` | **2121 통과 · 1 skip(기존 `login_smoke` 모바일 전용) · 0 실패**(20분 18초) | `reports/junit-first-WO-329-fe-e2e.xml`(최종 `junit-fe-e2e-WO-329.xml`) |
| 신규 qa 교차 테스트 | `pytest tests/qa/test_w3_final_gate.py` | 9건 통과(아래 §3) | `reports/junit-qa-WO-329-final-gate.xml`(첫 실행은 내 테스트 오류 2건 실패 → `…-first.xml`, §3) |
| `ruff check tests/qa`·`tests/backend/integration/material_stock` | | 0건 | |
| `python -m app.db.sweep` | | 고아 `test_*` 스키마 **0**, 공개 스키마 기본 테이블 77개 불변(메타데이터만 조회, 데이터 읽기·쓰기 없음) | |

보안 확인: `--tb=short` 로 실행했고 JUnit·로그에 `postgresql://`·`JWT_SECRET`·`DATABASE_URL=` 문자열이 0건(QA-D-072 에서 지적된 비밀번호 기록 재발 없음).

### 구현 전 실패 JUnit(`reports/junit-first-*`) — 모두 존재, 실제로 실패
WO-313 1/1 · 314 28/29(나머지 1건은 구현과 무관한 부정 케이스) · 321 108/108(+단위 3/3) · 322 108/108 · 323 106/106 · 324 128/128(+4/4) · 325 168/168(+2/2) · 326 74/80(+4/4) · 327 64/104(구현 대기분 + 테스트 자체 결함 `page.goto` 세션 끊김이 섞임) · 330 30/158(+13/47). 실패 비율이 낮은 WO-326·327·330 은 일부 선행 구현이 이미 있던 WO 이거나 확장 WO 라서이며 구현 약화가 아니다.

## 2. 실백엔드 E2E(실제 uvicorn + 임시 스키마 `test_<hex>`, 스펙 파일별 분리 실행: 로그인 IP 제한 429 회피)
드라이버는 저장소 밖 스크래치(`w329_real.py` — 사용자·비밀번호는 프로세스 환경변수 `E2E_USERS_JSON` 으로만 전달, 파일·로그에 비기록). 각 실행 후 스키마 삭제.

| 스펙(JUnit `reports/junit-fe-real-WO-329-<종류>.xml`) | 결과 | 비고 |
|---|---|---|
| harvest(WO-322) | 2/2 | 수확 등록→정정→취소, CONSULTANT 차단 |
| menu(WO-322 메뉴·실백엔드 JUnit 누락분) | 8/8 | **사이드바 실측**: FARM_OWNER 25 · SYS_ADMIN 12 · FARM_MANAGER 21 · FIELD_WORKER 12 = `W1_SNAPSHOT` = 규칙값(WO 보충 1항 값과 일치) |
| cost(WO-321) | 3/3 | |
| sales(WO-323 JUnit 누락분) | 2/2 | 마감 월 안내 포함 |
| settlement(WO-324) | 4/4 | 분리 승인·입금·정정, 마감 월 입금 안내 |
| settlement_list(WO-330) | 4/4 | 서버 목록=화면, 준비 계정 사전 비활성 |
| close_period(WO-326) | 6/6 | 월마감→재오픈 요청·승인→시즌마감 |
| profit(WO-325) | **2건 실패**(원본 그대로 실행 시) | 낡은 클릭(QA-D-073). 사본 `smoke_profit.real.ts` 4/4 |
| work_log_mobile(WO-232, W2 모바일 반쪽) | 5/5 | 온라인 저장·오프라인 임시저장→재연결 자동 전송·DUPLICATE·충돌 |
| labor(QA-D-064) | 3/3 | `test.fail` 마커 없이 통과 → QA-D-064 Closed |
| material·equipment(WO-321 이 건드린 W2 화면) | 2/2 · 2/2 | |
| work_log_admin(QA-D-057 FE) | 3/3 | |
| 스모크 S1~S4 `smoke_w3.real.ts` | 4/4 | §4 |
| 스모크 S5 `smoke_roles.real.ts` | 6/6 | §4 |
합계 실백엔드 **55건 통과**(profit 원본 제외). 최초 시도 중 실패는 모두 내 드라이버·스펙 작성 오류였다(판매·정산 스펙의 "오늘" 날짜 불일치, 마감 시드 컬럼명, 정산 목록 경로, 시즌 연도 시드 등)이며 구현 결함이 아니다 — 첫 실행의 실패는 이 문서에 그대로 남긴다(스크래치 `chain.run1~8.log`).

## 3. 신규 독립 교차 테스트 `tests/qa/test_w3_final_gate.py`(9건)
WO-314 가 W3 백엔드 게이트(WO-316) 이후에 추가한 정산 목록(ADR-0179)을 독립 검증했다.
- 정산 목록 수치를 요청 값에서 손으로 재계산: 정산금액 2,350,000 − 입금 1,000,000 − 500,000 → `paid_total` 1,500,000 / 미수금 850,000 → 입금 취소 후 1,000,000 / 1,350,000. 입금이 있는 정산의 취소는 409(사유 문구에 "입금") 후 입금을 먼저 취소해야 하고, 취소된 정산은 기본 목록에서 빠지며 `include_cancelled`·`status=CANCELLED` 에서 돌아온다.
- 읽기 전용: 3회 조회 후 `audit_log`·`settlement_log`·`payment_log`·`sales_log` 행 수 불변, Idempotency-Key 없이 200.
- **N+1 없음**: 정산 2건 → 42건에서 SQL 문 수가 +1 이내.
- 조회 권한 없는 FM·FW·CO·SM 은 403, 응답 본문에 금액 키 0. 준비 계정 403. `limit=501` 은 400/422, 500 은 200.
- 내 테스트 오류 2건(첫 실행 실패): 정산 1건 판매액보다 큰 공제를 쓴 시드 오류, 입금이 있는 정산의 취소 순서 — 모두 테스트 쪽이며 제품은 명세대로 거절(공제 합계 초과 422, 입금 있는 정산 취소 409).

## 4. 스모크 5 시나리오 결과(실백엔드, 임시 스키마; 금전·승인 단계마다 같은 키 재전송과 새 키 재시도 포함)
`tests/frontend/e2e/smoke/smoke_w3.real.ts`(S1~S4), `smoke_roles.real.ts`(S5), 참고 사본 `smoke_profit.real.ts`.
| # | 시나리오 | 결과 | 확인한 내용(요점) |
|---|---|---|---|
| S1 | 작형→작업계획→현장 작업일지(동기화·재연결 재전송)→투입→비용 자동 생성 | 통과 | FW 동기화 응답에 금액 키 0, 재전송 `DUPLICATE`·일지 1건, PC 가 단가 입력한 자재·인력·장비 3건 → 비용 행 정확히 3건·합계 305,000(10×1,500 + 2×100,000 + 3×30,000), FW 의 비용 API 403, 비용 화면 열림. 모바일 오프라인 저장→재연결은 `work_log_mobile.real.ts` 5/5 로 실제 브라우저 확인 |
| S2 | 수확→판매 등록→확정→정산 확정(분리 승인)→입금→손익 | 통과 | 판매가능 초과 3,801kg 거절, 같은 키 재전송은 같은 판매(행 1), 새 키 재시도는 거절(409/422)·행 1, 확정 2회째 409, 같은 사람(SALES)의 정산 403·ACCOUNT 201(7,500,000−500,000=7,000,000), 정산 재시도(같은 키 재생·새 키 409), 확정-미정산 판매 추가 시 손익이 `CONFIRMED` 가 아니고 라벨에 "부분/예상"(FR-PROFIT-07), 입금 4,000,000 재생·새 키 409·3,000,000, 목록 `paid_total` 7,000,000·미수 0, FW 의 판매·정산·손익 403(금액 키 0) |
| S3 | 공동비용 배분·재배분·보조금→손익 반영 | 통과 | 1,000,000 을 600,000/400,000 로 배분(재생 시 행 불변), 재배분 PUT 새 키·낡은 버전은 409 후 합계 1,200,000 유지, 보조금은 대표만(FM 403), `subsidy_breakdown.operating_offset_amount` 100,000, 작형2 비용 ≥ 500,000 |
| S4 | 월마감→엔티티별 정정 거부→재오픈 요청·승인→정정 성공→시즌마감 | 통과 | 마감 후 비용 등록·수정, 수확, 판매 등록·수정, 입금, 배분 PUT, 보조금, 작업일지 정정 9개 모두 409 `CLOSED_PERIOD` + 메시지에 "재오픈", 월마감 2회째 409, 요청 2회째 409, 요청자 본인 승인 403, 다른 대표 승인 200·두 번째 승인 409, 정정 성공과 이력에 사유 보존, 시즌마감은 FM 403·진행 중 작형 거절·정산완료 작형 201·2회째 409·`CLOSED` |
| S5 | 역할별(FO·FM·FW·SM·AM) 화면·직접 URL·금액 비노출 | 통과 | 5역할의 사이드바 항목 수 = 규칙값(FO 25, FM 21, FW 12, SM·AM 규칙 산출), 권한 없는 8개 금전·승인 화면의 직접 URL(앱 안 진입)은 `/forbidden` 이고 해당 데이터 API 요청 0건, FW 로 읽는 7개 응답 본문의 금액 키 0, 금전 라우트 6개는 403·본문 금액 키 0 |
**이중 처리 0**: 같은 키 재생 5종·새 키 재시도 8종(판매·확정·정산·입금·배분 PUT·월마감·재오픈 요청·재오픈 승인·시즌마감) 모두 행/상태 1회. 참고: 판매 새 키 재시도는 물량 한도(3,800kg) 때문에 409 가 아니라 422 로 거절된다(둘 다 이중 판매 아님, 별도 중복 규칙은 WO-316 에서 작은 수량으로 확인).

## 5. trace_check · 매트릭스(qa 만 갱신, 상태 열)
- `python scripts/trace_check.py`(원 상태): 결함 2건(FR-AUTH-04·12 Failing = 낡은 JUnit `junit-fe-WO-327-matrix.xml`, QA-D-075). 그 파일을 임시로 스크래치로 옮기고 재실행하면 **결함 0**(`--write` 도 그 상태에서 수행하고 파일은 원위치에 복원했다).
- `matrix.csv` 변경: `Test_Status` 45행, `FE_Status` 39행(프런트 `@trace` 반영), `Overall` 5행, `Test_IDs` 3행(카탈로그 파생). 구조 열 변경 0. `trace_render.py`로 뷰 재생성 후 `--check` 일치.
- `test_cases.csv`: 1,585 → **1,607**(22행 추가, 4행 재지정 — §7). `gen_test_cases --force` 미사용, CRLF·BOM 유지, 원문은 Spec_Ref 에 보존.

## 6. Core 128 FR 상태 감사표
기준: ADR-0155(전 계층 Done + 정의된 케이스 전부 최신 JUnit 통과 + `@trace` + TC-ID + 커밋 Evidence). 스크립트 `results/QA-WO-329-audit.py`(읽기 전용, trace_check 와 같은 집계). 현재 matrix 상태: **Done 69 · In Progress 58 · Not Started 1**.
| 구분 | FR 수 | 목록 | 비고 |
|---|---|---|---|
| Done(Evidence 있음) | 69 | W1·W2 로 Done 처리된 FR 중 상태 유지분 | AUTH-06·13 은 내려감(아래) |
| **Done 후보 — 모든 케이스 통과·전 계층 Done, 커밋 Evidence 만 없음** | **50** | CYCLE-07·08, WORK-07·09·10, MATERIAL-03, LABOR-02·03, EQUIP-02·03, COST-01~09, HARV-01~05, SALE-01·02·04~07, SETTLE-01·02·04~06, PROFIT-01~09, AUTH-02·20·21·22·27·28 | `results/w3_done_candidates.json`. 메인 세션이 커밋 후 Evidence 와 함께 Done 으로 전환 |
| 케이스는 통과하나 이름 때문에 Passing 아님 | 3 | SETTLE-03(7/22), AUTH-06(8/12), AUTH-13(10/13) | QA-D-074: 신규 22케이스 테스트 이름 변경 후 Done 후보로 합류 |
| 케이스 전부 통과, 운영 코드 `@trace` 없음 | 4 | AUTH-03(BE·FE), AUTH-04(BE), AUTH-12(BE·FE), AUTH-19(BE·FE) | QA-D-077 |
| W5 예정 | 2 | AUTH-05(0/4), AUTH-25(0/94) | MASTER_PLAN §W5(WO-501·502), W3 범위 아님 |
**W2 Done 보류 8 FR(CYCLE-07·08, MATERIAL-03, LABOR-02·03, EQUIP-02, WORK-07, WORK-10) 해소 확인**: 8건 모두 전 계층 Done·케이스 100% 통과(CYCLE-07 9/9·08 8/8, MATERIAL-03 8/8, LABOR-02 7/7·03 7/7, EQUIP-02 7/7, WORK-07 14/14, WORK-10 20/20) — FE 반쪽 증명 4건(MATERIAL-03-04·LABOR-02-04·LABOR-03-04·EQUIP-02-04) 통과. Done 후보에 포함, 커밋 Evidence 대기.

## 7. 케이스 카탈로그 변경(스크립트 `results/QA-WO-329-case-additions.py`)
| 제안 ID(구현 WO) | 정식 ID | 건수 |
|---|---|---|
| NEW-SETTLE-LIST-01~11(WO-314) | TC-FR-SETTLE-03-08~18(IT) | 11 |
| NEW-ME-BT-01~03(WO-314) | TC-FR-AUTH-13-11~13(IT) | 3 |
| NEW-SETTLE-LIST-FE-01~04(WO-330) | TC-FR-SETTLE-03-19~22(E2E) | 4 |
| NEW-PREP-FE-01~04(WO-330) | TC-FR-AUTH-06-09~12(E2E) | 4 |
SCREEN 4행 재지정(WO-327 이 W3 횡단 흐름으로 구현): AUTH-03-02 → SCR-SALE-01·SCR-SETTLE-01·SCR-CLOSE-01, AUTH-04-02 → SCR-HOME-PC-01·SCR-HOME-M-01, AUTH-12-02 → SCR-HOME-PC-01·SCR-COST-01·SCR-SETTLE-01, AUTH-19-02 → SCR-SETTLE-01·SCR-SALE-02·SCR-HOME-PC-01. 원문(대상 화면 SCR-ACCOUNT-01·02·03 과 Spec_Ref)은 각 행 Spec_Ref 끝에 보존, 사유: 계정·초대 화면군은 이 FR 의 승인·권한 흐름과 맞지 않음, 케이스 의도(역할별 화면 노출·승인 분리)는 유지(약화 아님). **원문 보존**: 재지정 전 4행의 Title 은 모두 "화면 흐름 — SCR-ACCOUNT-01, SCR-ACCOUNT-02, SCR-ACCOUNT-03", Spec_Ref 는 "화면설계명세서 SCR-ACCOUNT-01, SCR-ACCOUNT-02, SCR-ACCOUNT-03".

## 8. 자정 취약 테스트 수정(WO 지시, 약화 없음)
`tests/backend/integration/material_stock/test_safety_stock.py`: 모듈 상수 `TODAY = date.today()`(모듈 임포트 시 한 번 평가) → `_today()`(호출 시점 평가) 15곳. 단언은 그대로. 같은 패턴의 다른 모듈 상수는 없음(`dashboard/test_dashboard_worker.py` 의 `TODAY` 는 이미 람다). 전체 실행은 이 수정 전에 시작·로딩되어 구 버전으로 통과했고, 수정 후 해당 파일만 다시 실행해 22건 통과(`reports/junit-be-WO-329-safety-stock.xml`), `ruff` 0.

## 9. 성능·사용성·NFR 기록(릴리스 게이트는 W5)
- N+1: 정산 목록(+1 이내), 손익 요약(WO-313 이후 정상 통과), 비용·판매·수확·승인·대시보드(WO-316 확인 유지, 전체 실행에서 통과).
- NFR-WORK-01/02 스크립트 측정(사람 시간 아님): `work_log_mobile.real.ts` 온라인 저장 케이스 1.8초(로그인 포함), 오프라인 저장→재연결→서버 반영 케이스 1.3초(폴링 100ms 단위). 1분 입력 예산(ADR-0009)의 사람 기준 측정과 NFR-04~08 부하 측정은 W5(WO-504).
- 사용성(역할·화면): ① FARM_MANAGER(SCR-CLOSE-01) 월마감 실행 버튼이 숨김+안내인데 화면 명세 표는 실행자를 FARM_MANAGER 로 적어 혼란(설계 후속 §10-4). ② SALES_MANAGER(홈·SCR-SETTLE) 승인 카드에 "정산 확정 대기"가 오는데 링크가 `/forbidden` 이다(§10-3). ③ 모든 PC 목록 화면(비용 등)이 `limit=500` 한 번만 읽고 페이지 이동 UI 가 없다(500건 초과 시 `total` 과 달라짐, W5 부하 점검에서 확인).

## 10. 설계 후속 목록(취합 — 메인 세션이 PENDING_DECISIONS·ADR/명세 개정으로)
1. **QA-D-066**: `GET /approvals/pending` 의 FW·CO·SA 403 vs ADR-0063 항목 4("빈 목록, 403 아님") — 결정 대기.
2. **QA-D-071**: 순이익은 정산 공제(수수료·운송비)를 빼지 않는다(채널 비교 "순수익"과 값이 다름) — 설계 결정 필요(서버만 바뀌면 화면은 서버 값 표시).
3. **SALES_MANAGER 의 `SETTLEMENT_VIEW` 부재**: `SETTLEMENT_CONFIRM` 만 있어 정산 화면·목록 API 접근 불가, 승인 카드는 받음 → 결정(조회 권한 부여 vs 카드 비노출). 현재 동작을 테스트가 단언(`test_w3_final_gate`, 권한 매트릭스).
4. **명세 vs 시드·ADR 차이**: SCR-HARV-01 "FIELD_WORKER 접근 없음(EG-07)" vs 시드 FW 가 `HARVEST_VIEW`·`HARVEST_CREATE` 보유(구현은 시드 기준, 사이드바 FW 12 에 수확 포함); SCR-CLOSE-01 월마감 실행자 FARM_MANAGER(명세) vs FARM_OWNER 만(ADR-0178·시드); SCR-HOME 의 FW 홈 `/dashboard`(금액 없는 작업 현황) vs 명세 SCR-HOME-M-01.
5. **계량표 사진 업로드 API 없음**: `harvest_log.weighing_slip_photo_url` 을 URL/키로만 받고 업로드 엔드포인트·화면 필드가 없다(WO-322).
6. **API 명세 Core v1.27 개정**: 정산 목록(`GET /farm-businesses/{id}/settlements`, 필드·`status`·`include_cancelled`·limit 500), `/auth/me` 의 `business_type`, `raw_harvest_qty<=0` 오류 코드(명세 표 422 vs 구현 400), 입금 취소의 멱등 처리, OTHER 판매채널 명칭 저장 열 여부.
7. **마감 화면 `isPrepAccount`**: SCR-CLOSE 화면의 `getFarmType` 을 `/auth/me` `business_type` 기반 `isPrepAccount` 로 전환(WO-330 후속).
8. **정산 목록·비용 목록 500행 상한**: 페이징 UI 또는 상한 초과 안내.
9. 그 밖(구현 WO 보고서의 가정, PENDING 등록 대상): 비용 인식기준(CASH) 입력란 없음(COST-02, ADR-0110); 배분 묶음 조회 API 없음; 임차료 `LAND_RENT_COST` 시드(DDL 29); SYS_ADMIN 이 재오픈 승인 목록을 볼 수 없음(목록 API 가 `CLOSE_PERIOD_REOPEN_REQUEST` 만 허용, WO-326 §5-4); 마감 대상 미리보기 엔드포인트 없음; 채널 비교의 기간 필터·`GET /sales-logs?channel=` 이 API 에 없음; 홈 `period_type` vs API `period=재배연도`; 판매 확정 알림 없음; 입금 정정 낙관적 잠금 `updated_at` 이 감사 시각에서 파생; 같은 정산·금액·입금일·결제수단 10분 중복 방어.
