# RESULT-WO-327 — 횡단 권한 FE 완결(민감정보 비노출·분리 승인·별도 권한 UI) + 총괄 보충 6항

## 1. 요약
**자기보고: PASS (qa 미검증, 모의 모드).** 9개 FE 케이스(TC-FR-AUTH-03-02/03, 04-02/03/05, 12-02/03, 19-02/03)를 `tests/frontend/e2e/authz_xcut/`에 구현했고, 총괄 보충 6항을 반영했다. `authz_xcut` 104/104 통과(52건 × 데스크톱·모바일 뷰포트, skip 0, axe serious·critical 0), **전체 e2e 회귀 2089 통과 · 1 skip(기존 `login_smoke` 모바일 전용 케이스, 이 WO와 무관) · 실패 0**, 단위 710 통과(708 + 신규 2), `typecheck`·`build` 통과. 실백엔드 E2E는 이 WO(검증·보강)에서 실행하지 않았다: **모의만 확인 = "실백엔드 미실행"**.

## 2. 변경 파일 (수정 가능 경로 밖은 총괄 보충 1~3·5항에 따른 것)
신규
- `tests/frontend/e2e/authz_xcut/authz_matrix.spec.ts` (역할×화면 전수, 분리 승인, FW 비노출)
- `tests/frontend/e2e/authz_xcut/landing_and_guidance.spec.ts` (랜딩·승인 카드 링크·마감 안내 링크)
- `tests/frontend/unit/authz_xcut/closed_guide_text.test.ts`
- `frontend/src/features/close_period/components/ClosedAwareBanner.vue`
- `frontend/src/features/close_period/guidance.ts` (`isClosedGuideText` 추가)

수정 (보충 항)
- 보충 2: `frontend/src/features/home/routes.ts`(`/` 진입 시 PROFIT_VIEW·WORK_LOG_VIEW 보유자는 `/dashboard`로 replace 이동), 기존 spec 4개 — `tests/frontend/e2e/shell_me.spec.ts`, `profit/dashboard_screen.spec.ts`, `invitation/invitation_screen.spec.ts`, `invitation/real/invitation_real.real.ts`(`shell_global`은 SYS_ADMIN·소속 없음이라 `/`에 남아 단언 변경 없음)
- 보충 3: `frontend/src/features/dashboard/rules.ts`, `pages/HomeDashboardPage.vue`, `tests/frontend/unit/profit/rules.test.ts`(승인 카드 목적지 단언)
- 보충 1: PC 화면 26개 .vue의 위험 배너를 `ClosedAwareBanner`로 교체 — cost(AllocationForm, CostDetailPanel, CostRegisterPage), equipment(UsageCorrectionForm, EquipmentPage), labor(HoursPanel, LaborUsageCorrectForm, LaborRatePage), material(AdjustForm, SafetyForm, StockForm, UsageCorrectForm, UsageForm), harvest(HarvestPage), sales(SaleDetail, SaleRegisterPage), settlement(PaymentPanel, PendingPanel, SettledPanel), work_log_admin(ConflictPanel, PhotoReviewModal, ReasonForm, WorkLogEditForm), work_plan(ReasonForm, WorkPlanFormPage), crop_cycle(CycleActions, CycleCreatePage, CycleDetailPage). 모바일(`work_log_mobile`, `HarvestQuickPage`, `MobileMaterialPage`)은 텍스트 유지.
- `docs/orchestration/wo/WO-327.md` 진행 로그. 보호 파일(matrix.csv, test_cases.csv, DDL, backend, tests/backend, tests/qa) 변경 0건.

## 3. 실행 명령과 최초 실행 결과
- **최초 실행(테스트 선작성, 구현 전)**: `PW_PORT=5197 PW_OUTPUT_DIR=../test-results-wo327 PW_JUNIT_FILE=../reports/junit-first-WO-327.xml npx playwright test authz_xcut` → **104건 중 64 실패 · 40 통과 · skip 0**. 실패 원인은 두 가지다. (a) 구현 대기: 랜딩(`/` → `/dashboard`) 4종·승인 카드 링크·마감 안내 링크(각 데스크톱·모바일). (b) **테스트 자체 결함**: 매트릭스 케이스가 `page.goto`로 이동해 메모리 세션이 끊김(앱 내 이동 `openInApp`으로 수정, 단언 변경 없음). 즉 (b)는 구현 전 실패 증거로 쓰기엔 약하다 — 수정 후 매트릭스 테스트(80건)는 기존 구현에서도 통과한다(검증형 WO의 성격). 보고서 `reports/junit-first-WO-327.xml`, 로그 `reports/wo327-first-run.log`.
- 수정 후 중간 확인: 매트릭스 80 통과 / 랜딩 의존 4 실패 → `reports/junit-fe-WO-327-matrix.xml`.
- 최종: `authz_xcut` **104/104** → `reports/junit-fe-WO-327.xml`. 전체 e2e **2089 통과 · 1 skip** → `reports/junit-fe-WO-327-full.xml`(로그 `wo327-full-run.log`). 단위 `npm test` 708 → `reports/junit-fe-unit-WO-327.xml`, 신규 단위 2 → `reports/junit-fe-unit-authz-WO-327.xml`(공유 `junit-fe-unit.xml`은 실행 직후 복사). `npm run typecheck`·`npm run build` 통과.

## 4. TC 통과표 (현재 `test_cases.csv` 행 기준)
| TC-ID | 유형 | 검증 내용(테스트) | 결과 |
|---|---|---|---|
| TC-FR-AUTH-03-02(E2E) | SCREEN | 대표: Sidebar → 판매 관리·정산 관리·마감 관리 이동 | 통과 |
| TC-FR-AUTH-03-03(E2E) | ROLE | 7역할 × 승인 화면 4개(판매 확정·정산 2·마감): 권한 있으면 열림, 없으면 메뉴 없음·직접 URL 차단·데이터 요청 0 / 판매·정산·마감 실행 권한 분리 | 통과 |
| TC-FR-AUTH-04-02(E2E) | SCREEN | 현장작업자 로그인 → `/dashboard` 금액 없는 작업 현황(`/dashboard/worker` 1회, metrics·승인·손익 요청 0) | 통과 |
| TC-FR-AUTH-04-03(E2E) | ROLE | 7역할 × 금액 화면 8개: FIELD_WORKER는 전부 차단, 권한 없는 화면 요청 0, 금액 메뉴 비노출 | 통과 |
| TC-FR-AUTH-04-05(E2E) | ACCEPT | FIELD_WORKER 대시보드: 금액·손익 텍스트 0, 금액 메뉴 0, 응답 금액 키 0(`moneyKeysOf`); 모바일 홈 금액 0·손익 URL 차단 | 통과 |
| TC-FR-AUTH-12-02(E2E) | SCREEN | 농장 관리자: 로그인 → 홈 → 정산 URL 차단·비용 화면 열림; 5역할 랜딩 `/dashboard`; SYS_ADMIN은 `/`에 남음 | 통과 |
| TC-FR-AUTH-12-03(E2E) | ROLE | 7역할 × W3 화면 10개 직접 URL(교집합대로 열림/차단), 7역할 Sidebar 메뉴 노출·미노출, axe | 통과 |
| TC-FR-AUTH-19-02(E2E) | SCREEN | 회계 담당: 본인이 확정한 판매는 정산 확정 비활성+사유; 홈 승인 카드 링크 실라우트 | 통과 |
| TC-FR-AUTH-19-03(E2E) | ROLE | 7역할 × 정산 확정 버튼: 타인 판매 활성, 본인 판매 비활성+사유, 정산 권한 없는 역할은 접근 차단·요청 0 | 통과 |
추가(보충 항, WO 케이스 ID 차용): 마감 안내 링크 3종(FARM_MANAGER·FARM_OWNER 링크 노출, 재오픈 요청 권한만 뺀 사용자는 링크 없음) — `TC-FR-WORK-09-04-E2E` 이름 사용(기존 WORK-09 케이스 약화 없음).

**역할×화면 전수표(SEED 권한 기준, 열림=O / 차단=-)**
| 화면(권한) | OWNER | MANAGER | WORKER | SALES | ACCOUNT | SYS_ADMIN | CONSULTANT |
|---|---|---|---|---|---|---|---|
| 비용 현황 `/cost`(COST_VIEW) | O | O | - | - | O | - | - |
| 비용 등록 `/cost/new`(COST_CREATE) | O | O | - | - | - | - | - |
| 수확 `/harvest`(HARVEST_VIEW) | O | O | O | - | - | - | - |
| 판매 목록 `/sales`, 채널 비교(SALES_VIEW) | O | O | - | O | O | - | - |
| 판매 등록 `/sales/new`(SALES_CREATE) | O | O | - | O | - | - | - |
| 정산·입금 `/settlements*`(SETTLEMENT_VIEW) | O | - | - | - | O | - | - |
| 손익 `/profit`(PROFIT_VIEW) | O | O | - | O | O | - | - |
| 마감 `/close`(CLOSE_PERIOD_REOPEN_REQUEST) | O | O | - | - | - | - | - |
(표는 `seedPermissions.ts`에서 읽은 값이며, 테스트가 `heldCodes(role)` 기대값대로 실제 열림·차단을 단언해 모두 통과했다.)

## 5. 설계 공백·불일치(가정 포함)
1. **SCREEN 케이스 4건이 아직 SCR-ACCOUNT-01·02·03을 가리킨다.** WO 본문은 "WO-316이 재지정한 대상 화면 기준"이라 했으나 현재 `test_cases.csv`의 4개 SCREEN 행(03-02, 04-02, 12-02, 19-02) 제목은 여전히 "화면 흐름 — SCR-ACCOUNT-01, 02, 03"이다(PD-17 재지정이 이 행들에 반영되지 않았거나 보류). 정지 조건에 해당할 수 있으나 총괄 지시(질문 없이 권장안 진행)에 따라 **WO 목표(W3 횡단 권한 흐름)에 맞는 흐름으로 구현하고 케이스 ID만 사용**했다. 계정 화면(SCR-ACCOUNT-01·03) 자체의 권한 흐름은 W1 spec(`farm_business/account_roles.spec.ts`, `invitation/…`)이 이미 검증한다. qa(WO-329)가 4행의 대상 화면을 W3 화면으로 재정의하거나, 이 구현이 부적합하면 지적해 주기 바란다.
2. **SALES_MANAGER의 SETTLEMENT_VIEW 부재(보충 4항, 점검만)**: SALES_MANAGER는 `SETTLEMENT_CONFIRM`만 있고 `SETTLEMENT_VIEW`가 없어 정산 화면(`/settlements`) 접근이 차단된다(Sidebar에도 없음). 결과적으로 SALES_MANAGER는 홈의 승인 카드에서 "정산 확정 대기" 항목을 받지만 링크가 forbidden으로 간다(`GET /approvals/pending` 자체는 서버가 SETTLEMENT_CONFIRM 보유자에게 SETTLEMENT_CONFIRM 항목을 준다 — 서버·화면 불일치). 시드·권한 변경 금지 지침에 따라 변경하지 않았고 테스트 `TC-FR-AUTH-03-03-E2E`가 현재 사실을 단언한다. **설계 후속 필요**(SETTLEMENT_VIEW 부여 또는 카드에서 제외 — 총괄 결정).
3. **마감 안내 교체 방식(보충 1항)**: 지시는 텍스트형 `CLOSED_PERIOD_GUIDE`를 `CloseGuidance`로 교체였으나, 화면별 안내 문구(예: "정산은 판매일이 속한 월 기준")는 정보량이 많고 기존 케이스 다수가 그 문구를 단언한다. 그래서 문구를 유지하고 **재오픈 요청 작성 링크를 같은 배너에 붙이는 `ClosedAwareBanner`**를 만들어 PC 화면 26곳에 적용했다(권한 보유자 FARM_MANAGER·FARM_OWNER에게만 링크, 그 외는 문구만). 기존 단언은 하나도 바꾸지 않았다. 마감 텍스트 판별은 문구에 '마감'·'재오픈'이 모두 들어 있는지로 하는 `isClosedGuideText`(단위 테스트 있음) — 화면별 `closed` 플래그 통일이 더 깔끔하므로 후속 정리 권장. 링크는 월·작형 정보를 싣지 않고 `/close/reopen`으로 가며 화면이 직접 선택하게 한다(모든 오류 지점이 기록 월을 아는 것은 아님).
4. **재오픈 승인 카드 링크**: 지시는 `/close/reopen?month=`였으나 승인 항목의 `target_id`는 `close_period_id`(백엔드 `close_period.pending_reopen_for_caller`)라서 `/close/reopen?close_period_id=<target_id>`로 연결했다(WO-326 ReopenPage가 지원하는 쿼리). 정산 카드는 `/settlements`(WO-324 화면은 `settlement_id`만 읽으므로 쿼리 없음), 판매 카드는 기존대로 `/sales?crop_cycle_id=&sales_log_id=`. 단위 테스트 단언을 이에 맞게 갱신(`profit/rules.test.ts`).
5. **자동 랜딩 범위**: `/dashboard` 권한(PROFIT_VIEW 또는 WORK_LOG_VIEW) 보유자만 이동. 현장작업자는 지시의 "`/dashboard/worker` 뷰"를 같은 `/dashboard` 화면의 금액 없는 작업 현황(`GET /dashboard/worker`)으로 해석했다(별도 `/dashboard/worker` 라우트는 만들지 않음). SYS_ADMIN·소속 없음 사용자는 안내가 있는 `/`(플레이스홀더)에 남는다.
6. **사이드바 스냅샷 재대조(보충 5항)**: 현재 `sidebarRule.ts`의 `W1_SNAPSHOT`은 FARM_OWNER 25 · SYS_ADMIN 12 · FARM_MANAGER 21 · FIELD_WORKER 12이고 규칙 계산값과 일치(메뉴 스펙 `menu_screen.spec.ts`가 전체 e2e 회귀에서 통과). 이 WO는 사이드바 항목을 추가하지 않아 수정하지 않았다. 최종 값 대조는 WO-329.
7. 테스트 기술 메모: 접근 토큰이 메모리에만 있어 `page.goto`는 세션을 끊는다. 직접 URL 진입은 `history.pushState` + `popstate`로 vue-router 가드를 앱 안에서 실행하는 방식(`openInApp`)으로 검증했다. 실제 주소창 입력(전체 새로고침)은 로그인 화면으로 가는 별도 동작이다.

## 6. 공유 파일 변경 요청·다음 WO 메모
- 동결 파일(`src/shell/**`, `src/api/**`, `backend/app/core/**`, `main.py`) 변경 없음. 요청 없음.
- 모바일 마감 안내(work_log_mobile 등)는 지시대로 텍스트 유지.
- 후속(소규모): 화면별 `closed` 플래그 통일 후 `isClosedGuideText` 제거; 마감 안내 링크에 기록 월·작형 전달; SALES_MANAGER 정산 카드 처리(위 5-2).
- WO-329 메모: `junit-first` 보고서의 64 실패에는 구현 대기분 외에 테스트 자체 결함(`page.goto`로 세션 끊김, 위 3항·5-7)이 섞여 있다.

## 7. Evidence
커밋은 웨이브 종료 시 메인 세션(커밋·푸시 금지 준수). 보고서: `reports/junit-first-WO-327.xml`, `reports/junit-fe-WO-327.xml`(104/104), `reports/junit-fe-WO-327-full.xml`(2089 통과·1 skip), `reports/junit-fe-WO-327-matrix.xml`, `reports/junit-fe-unit-WO-327.xml`, `reports/junit-fe-unit-authz-WO-327.xml`, 로그 `reports/wo327-*.log`.

## 8. 남은 일
- qa(WO-329): FR-AUTH-03·04·12·19의 FE 케이스 상태 반영(matrix 상태는 qa만), SCREEN 4행 대상 화면 정정 여부 결정(5-1), SALES_MANAGER 정산 조회 권한(5-2)을 PENDING_DECISIONS에 등록.
- 실백엔드 E2E는 이 WO 범위 밖(모의만 확인).
