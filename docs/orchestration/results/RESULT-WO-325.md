# RESULT-WO-325 — 손익 상세(SCR-PROFIT-01)·관리자 홈 대시보드(SCR-HOME-PC-01)·역할별 홈

## ① 요약·판정
**자기보고: 조건부 PASS(qa 미검증).** SCR-PROFIT-01(작형별 손익 상세)과 SCR-HOME-PC-01(관리자 홈 대시보드, 작업자용 금액 없는 변형 포함)을 구현했다. FE 케이스 21건(+COST-04-05의 SCR-PROFIT-01 몫, 같은 TC-ID)이 모의 모드에서 전부 통과(170건 = 85 × 데스크톱·모바일 뷰포트, skip 0, axe serious·critical 0), 단위 26건 통과, 실백엔드 E2E 4건 통과(임시 스키마, 종료 후 정리). `npm test` 674 통과, `npm run typecheck`·`npm run build` 통과, 메뉴 spec 28/28(사이드바 병합 후). 조건: ① 홈(`/`)은 WO-222 소유 `features/home`이라 바꾸지 않고 링크 1줄만 추가(5-1), ② 대시보드 FIELD_WORKER 경로·명세 불일치(5-2~5-4).

## ② 변경 파일
- 신규 `frontend/src/features/profit/`: `routes.ts`(`/profit`, `screenPrefix: 'SCR-PROFIT'`, PROFIT_VIEW), `api.ts`, `types.ts`, `rules.ts`, `profit.css`, `pages/ProfitPage.vue`
- 신규 `frontend/src/features/dashboard/`: `routes.ts`(`/dashboard`, `screenPrefix: 'SCR-HOME-PC'`, PROFIT_VIEW 또는 WORK_LOG_VIEW), `api.ts`, `types.ts`, `rules.ts`, `dashboard.css`, `pages/HomeDashboardPage.vue`
- 신규 `tests/frontend/e2e/profit/`: `profit_screen.spec.ts`, `dashboard_screen.spec.ts`, `support/fakeProfit.ts`, `real/profit.real.ts`
- 신규 `tests/frontend/unit/profit/`: `rules.test.ts`, `types.test.ts`
- **수정 가능 경로 밖 3건(최소 변경, 요청서 허용 범위)**
  - `frontend/src/features/home/pages/HomePlaceholder.vue`: `PROFIT_VIEW` 또는 `WORK_LOG_VIEW` 보유자에게 "홈 대시보드 열기" 링크 1줄 추가(제목 '로그인되었습니다'·기존 링크 불변, shell_global/shell_me/invitation 스펙 영향 없음).
  - `tests/frontend/e2e/menu/support/sidebarRule.ts`: 수정 직전 재읽기(WO-324가 병합한 값 위) → `'SCR-PROFIT': 'PROFIT_VIEW'` 한 줄 추가, `W1_SNAPSHOT` SYS_ADMIN 14→13, FIELD_WORKER 14→13(FARM_OWNER 25·FARM_MANAGER 21은 PROFIT_VIEW 보유로 불변), 주석 1줄.
  - `tests/frontend/e2e/menu/menu_screen.spec.ts`: 라벨 맵 `names`에 `'SCR-PROFIT': '손익 분석'` 한 항목 추가(규칙 기반 대조가 이름을 필요로 함). 다른 병합값은 건드리지 않음.
- 동결 파일(`shell/**`, `src/api/**`, `core`, `main.py`)·DDL·matrix/test_cases.csv·명세 문서 변경 0. 케이스 약화·skip 없음.
- 보고서: `reports/junit-first-WO-325.xml`(최초 실패), `reports/junit-first-WO-325-unit.xml`, `reports/junit-fe-profit-WO-325.xml`(최종 e2e), `reports/junit-fe-menu-WO-325.xml`, `reports/junit-fe-profit-real-WO-325.xml`(실백엔드), 공유 `reports/junit-fe-unit.xml`(마지막 vitest 실행이 덮어씀).

## ③ 실행 명령과 최초 실행 결과
- **구현 전 최초 실행(테스트 우선)**: 구현 폴더를 치운 상태에서 `PW_PORT=5195 PW_OUTPUT_DIR=../test-results-wo325 PLAYWRIGHT_JUNIT_OUTPUT_FILE=<절대경로>/reports/junit-first-WO-325.xml npx playwright test ../tests/frontend/e2e/profit --timeout=5000 --reporter=junit` → **168건 중 통과 0 · 실패 0 · 오류 168 · skip 0**(`/profit`·`/dashboard` 라우트 없음). 단위 최초 실행(`junit-first-WO-325-unit.xml`): 2파일 모두 import 실패, "no tests". (첫 시도의 JUnit은 CLI 출력 절단으로 저장되지 않아 구현 파일을 잠시 치우고 다시 실행해 저장했다.)
- 구현 후 첫 실행: 168건 중 150 통과·18 실패(테스트가 아니라 구현 쪽: 템플릿에서 `URLSearchParams` 사용으로 렌더 예외). 수정 후 165 통과·3 실패(테스트 쪽 오류: 새로고침하면 모의 로그인 세션이 사라져 로그인 화면으로 가는 시나리오, 승인 목록 실패 시나리오를 새로고침 없이 로그인 직전 실패 주입으로 바꿈 / 구현 쪽: 모바일 폭에서 표 가로 스크롤 영역 axe `scrollable-region-focusable` → `tabindex="0"`+`role="group"` 부여). 케이스 약화 아님.
- 최종: `PW_PORT=5195 npx playwright test ../tests/frontend/e2e/profit` → **170 통과 · 0 실패 · 0 skip**(`junit-fe-profit-WO-325.xml`). `npx vitest run tests/frontend/unit/profit` → 26 통과. `npm test` → 674 통과. `npm run typecheck`·`npm run build` 통과. 메뉴 e2e(`junit-fe-menu-WO-325.xml`) 28 통과. 첫 메뉴 실행의 6 실패는 라벨 맵 누락(위 수정)이었다.
- **실백엔드 E2E**(드라이버는 저장소 밖, `PW_PORT=5195`, API 8000): 임시 스키마 `test_<hex>` 생성 → 사용자 5(대표·관리자·회계·작업자)·농가·필지·작형·수확(판매가능 5,000)·비용(현금 600,000/관리 800,000)·목표를 행 팩토리로, 판매 3건 등록·2건 확정·1건 정산을 **실제 API**로 시드 → `profit.real.ts` 4건 **통과**(`junit-fe-profit-real-WO-325.xml`: tests=4 failures=0 errors=0) → 스키마 삭제. `python -m app.db.sweep`이 나열하는 `test_*`(afdbf353 등)는 병렬 WO의 활성 스키마이며 내 스키마(31e4feca·42c54689·5469720a·32751cbb·1792a3c3)는 모두 삭제됨을 확인했다. 운영 `farm_db` public 접근 없음.

## ④ TC 통과표 (모의 모드, 데스크톱+모바일 뷰포트)
| TC-ID | 유형 | 결과 | 테스트(요지) |
|---|---|---|---|
| TC-FR-PROFIT-01-05(E2E) | SCREEN | PASS | Sidebar '손익 분석' → 작형 선택 → 요약, 기본 기준 CASH, 갱신 시각, 손익 재계산(더블클릭 1건·실패 시 재시도 안내·수치 유지), 채널별 비교 이동, 삭제 버튼 없음, axe 0 |
| TC-FR-PROFIT-01-06(E2E) | ROLE | PASS | 7역할 각 1테스트: FO·FM·SM·AM 조회+재계산, FW·CO·SA 메뉴 없음·직접 URL 차단·손익 요청 0·금액 키 0 |
| TC-FR-PROFIT-01-10(E2E) | ACCEPT | PASS | KPI 카드 정확히 4종(총매출·총비용·순이익·확정도), 수익률·서버 값 그대로 |
| TC-FR-PROFIT-02-04(E2E) | SCREEN | PASS | 현금↔관리 기준 전환(요청 basis 확인, 값 변화), 기준 비교(비용 증가·순이익 감소) |
| TC-FR-PROFIT-02-05(E2E) | ROLE | PASS | 7역할: 허용 4역할 기준 전환, 나머지 차단 |
| TC-FR-PROFIT-03-04(E2E) | SCREEN | PASS | 로그인 후 홈 → 대시보드 → 농장/필지/작물 집계(서버 수치), 재배연도·기준 변경, 손익 차트 → 손익 상세, 집계 실패 재시도, 오프라인이면 마지막 집계 읽기 전용 |
| TC-FR-PROFIT-03-05(E2E) | ROLE | PASS | 허용 4역할 집계(FM은 비용 열만), FW·CO 금액 없는 작업 변형, SA 차단·요청 0 |
| TC-FR-PROFIT-04-04(E2E) | SCREEN | PASS | 손익분기 수량·단가·실현 단가, 계산 불가 사유 표시 |
| TC-FR-PROFIT-04-05(E2E) | ROLE | PASS | 7역할 |
| TC-FR-PROFIT-05-03(E2E) | SCREEN | PASS | 대표(손익·정산·작업·승인 대기 한 화면, 승인 항목 → `/sales?crop_cycle_id=&sales_log_id=`), 관리자(비용·작업만), 판매 담당(판매 승인만)·회계 담당(정산 승인만), 0건 안내, 승인 목록 실패는 그 영역만 재시도 |
| TC-FR-PROFIT-05-04(E2E) | ROLE | PASS | 허용 4역할 위젯 구성, FW·CO 작업 변형(금액·손익·승인 요청 0, 응답 금액 키 0), SA 차단 |
| TC-FR-PROFIT-05-06(E2E) | ACCEPT | PASS | 대표 위젯, 작업자 화면에 금액·손익 위젯 없음 |
| TC-FR-PROFIT-06-03(E2E) | SCREEN | PASS | 데이터 없음/비용만 안내(수익률 '매출 없음'), 조회 실패 재시도 |
| TC-FR-PROFIT-06-04(E2E) | ROLE | PASS | 7역할 |
| TC-FR-PROFIT-06-06(E2E) | ACCEPT | PASS | 데이터 없는 작형은 KPI 영역 없이 안내 문구 |
| TC-FR-PROFIT-07-03(E2E) | SCREEN | PASS | 확정도 배지 3상태(예상손익/예상손익(부분확정)/확정)와 정산 확정 건수 |
| TC-FR-PROFIT-07-04(E2E) | ROLE | PASS | 7역할 |
| TC-FR-PROFIT-08-04(E2E) | SCREEN | PASS | 목표 대비 편차(수확량·수익, 부호·%), 목표 미설정 |
| TC-FR-PROFIT-08-05(E2E) | ROLE | PASS | 7역할 |
| TC-FR-PROFIT-09-04(E2E) | SCREEN | PASS | 기준별 손익분기, "확정된 판매만 사용" 안내, 사유 문구 |
| TC-FR-PROFIT-09-05(E2E) | ROLE | PASS | 7역할 |
| TC-FR-COST-04-05(E2E) (SCR-PROFIT-01 몫) | SCREEN | PASS | `subsidy_breakdown` 3유형: 운영비 보전=비용에서 차감, 소득 보전=기타수익, 자산성 투자=손익 제외·별도 표시(KPI 카드에 합산되지 않음), 보조금 없음 안내. WO-321(SCR-COST-01·02 절반)과 같은 TC-ID |
| 보조(TC-ID 없음) | — | PASS | 손실 요인은 Extended 영역으로 비활성 표시·값이 있으면 표시만·순이익 불변, 딥링크 `?crop_cycle_id=` |

## ⑤ 설계 공백·불일치(가정; 메인이 PENDING_DECISIONS에 올려 주세요)
1. **홈(`/`)과 로그인 후 첫 화면**: 명세는 "로그인 성공 후 자동 진입"이지만 `/`는 WO-222 소유(`features/home`)이고 기존 스펙 3개가 `/`의 '로그인되었습니다'에 의존한다. 그래서 `/dashboard`를 별도 라우트(`SCR-HOME-PC`)로 두고 `/`에는 링크 1줄만 추가했다. 자동 진입(로그인 직후 역할별 리다이렉트)은 `features/home/routes.ts`·로그인 기본 이동 변경이 필요 → **공유 파일 변경 요청**(권장: `/`를 `/dashboard`로 리다이렉트하고 shell_global/shell_me/invitation 기대 제목 갱신).
2. **FIELD_WORKER 홈**: 명세는 "접근하지 않음 → SCR-HOME-M-01 랜딩", WO·QA(316 §5-3)는 `/dashboard/worker`. 지시에 따라 `/dashboard`가 PROFIT_VIEW 없는 WORK_LOG_VIEW 보유자(FW·CO)에게 `/dashboard/worker` 변형(금액 키 없음, 모바일 홈 링크)을 보여 준다. CO(컨설턴트)도 WORK_LOG_VIEW가 있어 이 변형을 본다(작형 배정이 없으면 빈 화면). 명세·KPI 문구 정리 필요.
3. **`period_type`(DAILY/MONTHLY/SEASON/YEARLY) 필드 vs API `period=재배연도`**: API는 연 단위(재배연도)만 받는다. 화면은 "재배연도" 선택(올해·전년·전전년)으로 구현하고 `period_type` 선택은 두지 않았다(API 이름을 따름). 명세 정정 또는 API 확장 필요.
4. **위젯 목록 정의 부재**: 명세에 역할별 위젯 정의가 없고 WO-309 RESULT §5-2의 응답 키를 따랐다(FO=손익·정산·미수금·작업·승인, FM=비용·작업, SM·AM=손익·정산). 명세의 "역할 설명(판매 카드·정산 카드)"과는 응답 단위가 다르다.
5. **기본 손익 기준**: 손익 화면은 명세 "기본값 CASH"를 따랐고, 대시보드는 명세에 기본값이 없어 같은 CASH로 맞췄다(백엔드 기본은 MANAGEMENT; 화면은 항상 `basis`를 명시 전송). 명세에 한 줄 확정 필요.
6. **순이익 정의(QA-D-071)**: 정산 공제(수수료·운송비)를 순이익에서 빼지 않는 서버 값을 그대로 표시한다(채널 비교의 '순수익'과 값이 다를 수 있음). 결정 후 화면 변경 없음(서버 값 표시).
7. **승인 대기 카드**: 판매 승인은 `/sales?crop_cycle_id=&sales_log_id=`로 연결, 정산·재오픈 승인은 `meta.screenPrefix`가 `SCR-SETTLE`/`SCR-CLOSE`인 라우트가 있으면 같은 쿼리로 링크하고 없으면 "…은 아직 제공되지 않습니다"로 비활성 표시한다(WO-324·326과의 쿼리 계약은 `crop_cycle_id`·`sales_log_id` 가정). 금액(`amount`)은 카드에 표시하지 않는다. `/approvals/pending`은 SALES_VIEW라 FW·CO·SA는 호출하지 않는다(QA-D-066: 403 대신 빈 목록 결정 시에도 화면은 동일).
8. **`loss_factors`**: 서버는 `[]`(WO-308 §5-7). 명세 예시는 객체형이라 배열·객체 모두 느슨하게 읽어 표시만 한다. Extended 영역은 "Extended 단계에서 활성화" 안내와 비활성 버튼.
9. **오프라인**: 명세(홈) "마지막 집계 시각과 읽기 전용 안내"를 메모리 상 마지막 응답 유지로만 구현(영구 저장 없음; PC는 오프라인 미지원).
10. **채널 비교의 "손익 상세 보기"(WO-323)**: `meta.screenPrefix === 'SCR-PROFIT'` 라우트가 생겨 자동 링크된다. 사이드바에는 '경영 > 손익'이 아니라 시드 라벨 '손익 분석'(SCR-PROFIT)으로 보인다.
11. **마감 상태·준비 계정**: 손익 화면은 읽기 + 재계산(파생값)만 있어 금전·승인 동작이 없다. Idempotency-Key 없음(WO-308 §5-8과 같은 판단).

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- `features/home/routes.ts`·`HomePlaceholder.vue`(WO-222): 로그인 직후 `/dashboard`(PROFIT_VIEW/WORK_LOG_VIEW 보유자) 자동 진입과 기존 스펙 3개의 제목 기대 갱신(위 5-1).
- WO-324·326·327: 승인 카드 링크 계약(`crop_cycle_id`, `sales_log_id`), 사이드바 병합 결과(이 WO 반영 후 SYS_ADMIN 13, FIELD_WORKER 13, FARM_OWNER 25, FARM_MANAGER 21 — WO-326 등이 같은 방식으로 이어서 병합, 최종 대조 WO-329).
- WO-327(횡단 권한): `/profit`=PROFIT_VIEW, `/dashboard`=PROFIT_VIEW 또는 WORK_LOG_VIEW(경로 `meta.permission` 없음, 전용 가드).
- `ApiClient`에 `/auth/me` 계정 유형이 없어 준비 계정 판별은 손익 화면에 필요 없음(읽기 전용).

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션. 증거 파일: `reports/junit-first-WO-325.xml`(최초 실패 168 오류), `reports/junit-first-WO-325-unit.xml`, `reports/junit-fe-profit-WO-325.xml`(170 통과), `reports/junit-fe-menu-WO-325.xml`(28 통과), `reports/junit-fe-profit-real-WO-325.xml`(실백엔드 4 통과), `reports/junit-fe-unit.xml`(공유, 674 통과 시점).

## ⑧ 남은 일
qa 독립 검증(WO-329 게이트에서 매트릭스 상태·Evidence), 위 5항 가정(특히 1·2·3)의 PENDING_DECISIONS 등록, 홈 자동 진입 후속 소규모 WO, WO-327에서 `/profit`·`/dashboard` 횡단 권한 점검.
