# RESULT-WO-222 — 작업계획 화면(캘린더·재할당) + 계획 대비 실적 + 모바일 홈 (FR-PLAN-01~05)

## ① 요약
**판정: 조건부 PASS (자기 보고, qa 재검증 전). 모의 모드 E2E만 실행 — 실백엔드 E2E 미실행.**
- 대상 FE 케이스 14건(TC-ID 기준) 전부 테스트가 있고 최초 실행(구현 후) **통과 50/50(25건 × 데스크톱 1280×800·모바일 390×844), skip 0**. 단위 23건 통과, `npm test` 302건 통과, `npm run typecheck` 0 오류, `npm run build` 성공, axe(serious/critical) 위반 0(목록·캘린더·상세·등록·수정·재할당·홈, 두 뷰포트).
- 조건부인 이유(숨기지 않음):
  1. **TC-FR-PLAN-03-04 / 03-06 / 04-06은 부분 증명**이다. 03-04의 현재 대상 화면은 SCR-WORK-M-01(WO-223 소유, 아직 없음)이고, 03-06(OFFLINE)의 "입력 보존·재시도"는 작업일지 입력 화면에서만 완전히 증명된다. 04-06은 qa가 PD-17 보류로 둔 행이다(RESULT-WO-216 §5-5). 이 WO는 **진입 링크와 홈의 네트워크 단절 동작**만 증명했다. 완전 증명은 WO-223의 같은 TC-ID 테스트와 합쳐서 qa가 판정할 것(§⑤ A-1·A-2).
  2. **공유 테스트 파일 갱신 요청 1건**(§⑥): 내 라우트가 Sidebar 항목 수를 바꿔 `TC-FR-MENU-01-15-E2E`(SYS_ADMIN·FIELD_WORKER, 양 뷰포트 4건)가 빨갛다. 이 파일은 수정 가능 경로 밖이라 고치지 않았다.
  3. 실백엔드 미실행(모의 모드, 네트워크 경계 가짜). 응답 형태는 백엔드 소스(WO-202/203/209/211 라우터·서비스)와 RESULT를 읽어 맞췄다.
- 수정 가능 경로 밖 변경 0건(WO 진행 로그·이 RESULT 제외). 커밋·푸시·설치·git 되돌리기 0건, 운영 farm_db 접근 0건, .env 값 비기록, 매트릭스·케이스·DDL·명세 변경 0건. 새 패키지 설치 0건(캘린더는 CSS grid 직접 구현).

## ② 변경 파일
신규 `frontend/src/features/work_plan/`: `routes.ts`, `types.ts`, `rules.ts`, `api.ts`, `lookups.ts`, `errors.ts`, `flash.ts`, `work_plan.css`, `pages/{WorkPlanListPage,WorkPlanFormPage}.vue`, `components/{KpiCards,PlanCalendar,PlanHistory,ReasonForm}.vue`.
`frontend/src/features/home/`(SCR-HOME-M-01 소유 예외): 신규 `api.ts`, `cache.ts`, `home.css`, `pages/MobileHomePage.vue`; **수정 2개(공유 파일 예외, 최소)**: `routes.ts`(`/m/home` 라우트 1개 추가), `pages/HomePlaceholder.vue`(`WORK_PLAN_VIEW` 보유자에게 `/m/home` 링크 1줄 + import 2줄. 기존 `/` 화면과 제목 "로그인되었습니다"는 그대로 — 기존 `shell_me`·`shell_global`·`invitation` 테스트가 이 제목을 모든 역할에 대해 기대한다).
테스트: `tests/frontend/unit/work_plan/{rules,types}.test.ts`, `tests/frontend/e2e/work_plan/plan_screen.spec.ts` + `support/fakePlan.ts`, `tests/frontend/e2e/home/home_mobile.spec.ts`.
기록: `docs/orchestration/wo/WO-222.md` 진행 로그, 이 RESULT, JUnit `reports/junit-first-fe-WO-222-{unit,e2e}.xml`(구현 전 실패), `reports/junit-fe-wo222-e2e.xml`(구현 후).
화면 구성: SCR-PLAN-01 = `/work-plans`(KPI 카드 → 라벨형 필터(작형·담당자·기간 시작/종료·상태, 조회/초기화) → 목록↔캘린더 토글 → 우측 상세 패널(작업 완료 기록·일정 변경·담당 바꾸기·계획 취소, 변경 이력)), SCR-PLAN-02 = `/work-plans/new`(register)·`/work-plans/:id/edit`(edit)·`/work-plans/:id/reassign`(reassign)(`formMode`별 필드 분리, 모달 없음, 변경 이력 패널), SCR-HOME-M-01 = `/m/home`(오늘 예정·지연·내 계획 이행 현황·Extended 비활성·하단 고정 "계획 없이 작업 기록").

## ③ 실행 명령과 최초 실행 결과
1. 구현 전(테스트만 있는 상태): `cd frontend && npx vitest run tests/frontend/unit/work_plan` → **2 파일 실패(모듈 없음)**, 사본 `reports/junit-first-fe-WO-222-unit.xml`(vitest가 `--outputFile`을 무시하고 `junit-fe-unit.xml`에 써서 복사 저장). `PW_PORT=5192 PW_OUTPUT_DIR=../test-results-wo222 PLAYWRIGHT_JUNIT_OUTPUT_FILE=../reports/junit-first-fe-WO-222-e2e.xml npx playwright test ../tests/frontend/e2e/work_plan ../tests/frontend/e2e/home --timeout=6000 --reporter=dot,junit` → **50건 전부 실패/오류(tests=50 failures=13 errors=37, 라우트 없음)**, `reports/junit-first-fe-WO-222-e2e.xml`.
2. 구현 후 첫 E2E: 50건 중 **40 통과 / 10 실패(5개 테스트 × 2 뷰포트)**. 원인은 **테스트 쪽 4가지와 구현 1가지**였고 재시도 초록이 아니다 — ① 01-05: 접힘 버튼 목록을 미리 잡아 클릭하는 테스트 코드 오류(공용 `expandAllGroups`로 교체) ② 01-04: `columnheader` 이름 부분 일치(작업↔목표작업량)로 strict 위반, `exact` 추가 ③ 04-04 홈: 헤더·본문 두 곳에 같은 농가명이 있어 strict 위반, `#main-content`로 한정 ④ **구현 결함**: 홈의 단절 판정이 `ApiError` 가 아닌 오류만 단절로 보았는데 실제 클라이언트는 네트워크 실패를 `ApiError(status 0, NETWORK_ERROR)` 로 던짐 → `status === 0` 을 단절로 판정하도록 수정(03-06·04-06 4건이 이 결함이 원인).
3. 수정 후: `cd frontend && PW_PORT=5192 PW_OUTPUT_DIR=../test-results-wo222 PW_JUNIT_FILE=../reports/junit-fe-wo222-e2e.xml npx playwright test ../tests/frontend/e2e/work_plan ../tests/frontend/e2e/home --workers=4` → **50 passed (54.7s), failures 0, errors 0, skipped 0**, `reports/junit-fe-wo222-e2e.xml`.
4. `cd frontend && npm test` → **31 파일 302 통과**(내 23 포함). `npm run typecheck` → 오류 0(처음에는 WO-221의 작성 중 테스트 모듈 4건이 보였으나 그쪽이 파일을 만든 뒤 사라짐). `npm run build` → 성공.
5. 회귀: 공유 영역을 건드렸으므로 `shell_me`·`shell_global`·`login_smoke`·`menu` 를 실행 → 104 통과 / 5 실패 / 1 skip. 실패 4건 = 위 공유 테스트 파일 사유(§⑥ S-1). 1건(`login_smoke` "successful login … not persisted", 뷰포트가 실행마다 바뀜)은 부하에서만 나는 간헐 실패이고 `--repeat-each=4` 단독 재실행은 전부 통과 — 내 변경과 무관(로그인 직후 `page.evaluate` 경쟁으로 보임, 확정 못함). 전체 E2E(864건)는 다른 에이전트와 같은 머신에서 580초 제한에 걸려 완주하지 못했다(501건 시점 중단) — 전체 회귀는 W2 게이트(WO-229)에서 필요.

## ④ TC 통과표 (현재 `test_cases.csv` 행 기준, 모의 모드)
| TC-ID | 유형 | 대상 화면(현재 행) | 결과 | 비고 |
|---|---|---|---|---|
| TC-FR-PLAN-01-04-E2E | SCREEN | SCR-PLAN-01, 02 | PASS ×2 뷰포트(+a11y·등록 오류 3건 중 해당 이름 6건) | Sidebar → 목록 → 캘린더(월 이동·오늘·from/to) → 필터(담당자·상태) → 계획 등록 → 복귀. 422·마감 409 안내 |
| TC-FR-PLAN-01-05-E2E | ROLE | 〃 | PASS ×2 | FO·FM 노출. FW·SM·AM·CO 메뉴 비노출·직접 URL 차단 |
| TC-FR-PLAN-01-07-E2E | ACCEPT | SCR-PLAN-02 | PASS ×2 | 작업코드·예정일·담당자 입력 → POST 본문 단언 → 목록·캘린더 표시 |
| TC-FR-PLAN-02-09-E2E | SCREEN | SCR-PLAN-01, 02 | PASS ×2(+이력·마감 안내 등 6건) | 수정 모드 필드 분리, 사유 필수, DELAYED→예정 복귀, 이력, 취소(사유·409) |
| TC-FR-PLAN-02-10-E2E | ROLE | 〃 | PASS ×2 | UPDATE 없으면 일정 변경·취소 비노출·URL 차단, 완료 계획 비활성+사유 |
| TC-FR-PLAN-03-04-E2E | SCREEN | **SCR-WORK-M-01(재지정)** | **부분 PASS ×2** | PLAN-01 상세·홈 카드의 "작업 완료 기록"이 `/m/work/new?plan_id=` 로, "계획 없이 작업 기록"이 `/m/work/new` 로 연결됨까지. 화면 자체는 WO-223 |
| TC-FR-PLAN-03-05-E2E | ROLE | 〃 | PASS ×2 | WORK_LOG_CREATE 없으면 작업 기록 버튼 비노출 |
| TC-FR-PLAN-03-06-E2E | OFFLINE | 모바일 | **부분 PASS ×2** | 단절에도 받아 둔 계획 유지·진입 버튼 동작·복구 후 중복 없음. "입력 보존"은 WO-223 화면 |
| TC-FR-PLAN-04-04-E2E | SCREEN | SCR-PLAN-01, SCR-HOME-M-01 | PASS ×2(홈·KPI·빈 KPI·터치 44px 등 12건 중) | KPI 3종·강조·홈 오늘/지연/KPI/Extended |
| TC-FR-PLAN-04-05-E2E | ROLE | 〃 | PASS ×2 | FW 본인 계획만, 비용·판매단가·손익 비요청·비표시, SM·AM·CO 차단 |
| TC-FR-PLAN-04-06-E2E | OFFLINE | 모바일 | **부분 PASS ×2(PD-17 보류 행)** | 계획·KPI 단절 시 유실 없음·재시도 갱신 |
| TC-FR-PLAN-05-06-E2E | SCREEN | SCR-PLAN-01, 02 | PASS ×2(+거절 케이스 포함 4건) | 재할당 모드: 새 담당자·사유만 입력, 현재 담당자 후보 제외, 모달 없음, 목록·이력 갱신, 409·422 안내 |
| TC-FR-PLAN-05-07-E2E | ROLE | 〃 | PASS ×2 | REASSIGN 없으면 비노출·URL 차단, FO·FM 노출 |
추가(TC 무관): 단위 23건(`formMode` 필드 분리 `EDITABLE_FIELDS`, 검증, 본문 생성, 액션 가용성, 달력 격자, KPI 텍스트, 응답 파서), 범위 확인(판매단가·입금액·손익 비요청·비표시), 터치 44px·본문 16px. **통과 TC 14/14 중 11건 완전, 3건 부분(03-04·03-06·04-06). 실패 TC 0.**

## ⑤ 설계 공백·불일치 (가정 포함) — 메인 세션이 PENDING_DECISIONS에 올릴 것
### A. 케이스 ↔ 명세 (qa 확인 요청, 원문 보존)
1. **03-04 대상 화면**: 현재 행은 SCR-WORK-M-01 하나뿐이지만 WO 표는 PLAN-01·02를 함께 적었다. 이 WO는 진입 링크만 증명. 완료 판정은 WO-223이 같은 TC-ID로 화면을 증명한 뒤.
2. **03-06·04-06 OFFLINE**: "입력 중 네트워크 차단 → 저장 → 복구"는 입력 화면이 있어야 한다. PLAN-03의 입력은 SCR-WORK-M-01(WO-223), PLAN-04는 조회뿐이라 입력 화면이 없다. 홈의 단절 동작으로 대체 증명했고 qa가 인정할지 정해야 한다(RESULT-WO-216 §5-5와 같은 쟁점).
3. **화면 명세 ↔ 권한 시드**: 명세는 FIELD_WORKER가 SCR-PLAN-01·02에 접근하지 않는다고 하지만 FW는 `WORK_PLAN_VIEW`(본인 계획)를 가진다. → SCR-PLAN-01은 "VIEW + (CREATE|UPDATE|REASSIGN 중 하나)"일 때만 진입, Sidebar 항목은 `meta.permission=WORK_PLAN_CREATE`로 FW·SYS_ADMIN에게 숨김. 명세는 CONSULTANT "조회만"이라 하나 시드의 CONSULTANT는 `WORK_PLAN_VIEW`가 없어 접근 불가(시드 기준).
4. **명세 "재할당 모달"(SCR-PLAN-02 설계 항목 6·9)** ↔ ADR-0142(모달 없음, `formMode=reassign`): ADR 기준으로 구현.
### B. 설계 공백 (보수적 기본값)
1. **필수 표시**: 명세는 목표작업량 "선택"·담당자 "필수", API는 목표작업량 필수(RESULT-WO-202 A-6)·담당자 선택. → 목표작업량·담당자 모두 UI에서 필수(더 엄격한 쪽). 명세 정정 또는 결정 필요.
2. **수정(PATCH) 사유**: API는 선택, 명세는 "사유 입력". UI는 필수로 했다(이력에 항상 사유가 남음). 수정 모드는 ADR-0142대로 예정일·목표작업량·사유만 — API가 받는 예상비용·단위는 이 화면에서 바꿀 수 없다.
3. **담당자 후보**: 후보 조회 엔드포인트가 없어(RESULT-WO-202 B-1) 해당 작형의 현재 배정(`GET /fields/{id}/assignments`, FIELD_ASSIGN: FO·FM 보유)을 보여 주고 서버가 저장 시 422로 최종 판정한다. 배정돼 있어도 후보가 아닌 역할(회계담당자 등)은 목록에 나올 수 있다. 후보 전용 조회 API(역할 포함)가 필요하면 설계 결정.
4. **담당자 이름**: 계획 응답에는 `assignee_id`(UUID)뿐이라 이름은 배정 목록으로 찾는다. FIELD_ASSIGN이 없으면 "담당자(이름 확인 불가)".
5. **"실적이 있는 계획 취소는 비활성+사유"**: 이 화면에는 작업일지 조회가 없어 사전에 알 수 없다. 버튼은 활성으로 두고 서버 409를 그대로 안내한다. 재할당의 "실행된 계획 409"도 같다.
6. **"계획 대비 실적(비교 표)"**: SCR-PLAN-01의 API는 KPI뿐이고 계획별 실적은 `GET /work-logs`의 `plan_comparison`(다른 화면·권한)에 있다. 임의로 호출을 늘리지 않고 KPI 3종 + 건수(취소 제외·완료·지연·적기·취소 제외 건수)를 "계획 대비 실적" 영역에 표시했다. 계획별 비교 표가 필요하면 명세 결정.
7. **지연 표시**: 서버가 DELAYED로 바꾼 계획은 "지연", 예정일이 지났지만 아직 PLANNED인 계획은 "예정 (기한 경과)"로 강조(KPI가 지연으로 센다). 날짜 기준은 Asia/Seoul.
8. **캘린더 조회**: 기간 필터가 없으면 보이는 격자(6주 최대) 범위를 `from`·`to`로 요청(G4), 월을 넘기면 다시 조회. 작형을 고르지 않으면 KPI는 숫자 대신 안내(API가 `crop_cycle_id` 필수).
9. **등록 작형 선택지**: PLANNED·IN_PROGRESS·HARVESTED만(CG-08: 마감·중단·실패 작형은 등록 불가). 서버가 최종 판정(409).
10. **마감 안내**: `409 CLOSED_PERIOD` → "마감 관리에서 재오픈을 요청한 뒤 다시 시도" 문구(마감 화면 링크는 해당 라우트가 없어 문구만).
11. **모바일 홈**: 라우트 `/m/home`(PD-35 규약의 `/m/...`). FW 로그인 후 자동 진입은 라우터·로그인 리다이렉트(공유 파일) 변경이 필요해 하지 않았다(`/` 플레이스홀더에 링크만). 하단 탭 5개(오늘|농장|+기록|알림|더보기)와 알림 아이콘(SCR-NOTIF-01 라우트는 WO-227)·'임시 저장' 배지(WO-223 아웃박스 필요)는 만들지 않았다. "마지막으로 받은 계획"은 메모리 보관(토큰이 메모리뿐이라 새로고침은 어차피 재로그인). KPI 요약은 화면의 계획이 속한 작형 최대 3개(계획이 없으면 진행·계획 중 작형 최대 3개).
12. **`/m/work/new`**: WO-223 라우트가 아직 없어 링크 클릭 시 라우터 경고(No match)만 난다. 테스트는 href·URL만 검증. WO-223 구현과 규약이 다르면 이 두 링크(`logLink` 상수·홈 하단 링크)를 맞춰야 한다.

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- **S-1 (필수, qa/메인)** `tests/frontend/e2e/menu/support/sidebarRule.ts`·`menu_screen.spec.ts`: 파일 머리말대로 `ROUTE_PERMISSION_BY_NAV_PREFIX`에 `'SCR-PLAN': 'WORK_PLAN_CREATE'`(features/work_plan/routes.ts) 한 줄을 추가하고, 이름표(`names`)에 `'SCR-PLAN': '영농계획'`, `W1_SNAPSHOT`을 새 규칙값으로(현재 시드 기준 SYS_ADMIN 24→23, FIELD_WORKER 22→21, FARM_OWNER·FARM_MANAGER 불변; WO-221의 `SCR-CYCLE`도 같은 방식으로 더해짐). 갱신 전까지 `TC-FR-MENU-01-15-E2E`(SYS_ADMIN·FIELD_WORKER × 2 뷰포트)는 빨강이다. 내 구현 오류가 아니라 "화면 WO가 라우트를 더하면 갱신" 규칙의 대상이다.
- S-2 (선택, 셸·라우터) FIELD_WORKER 로그인 후 `/m/home` 자동 진입(명세 SCR-HOME-M-01 진입점). 현재는 `/` 플레이스홀더의 링크.
- **WO-223**: 링크 규약 `/m/work/new[?plan_id=]` 확인. 계획 완료 후 홈 복귀 시 카드 갱신은 홈이 진입할 때 다시 조회하므로 별도 연동 불필요(작업일지 저장 → `/m/home` 복귀를 권장). 오프라인 아웃박스에 항목이 있을 때 '임시 저장' 배지가 필요하면 홈에 슬롯을 추가해야 한다(이 WO는 import 금지라 비워 둠).
- **WO-227**: 홈의 알림 아이콘/하단 알림 탭 라우트를 정하면 `MobileHomePage.vue` 헤더에 링크 1개를 추가하면 된다(홈 소유는 이 WO, 수정 요청 환영).
- **WO-229(게이트)**: 실백엔드 E2E 필요. 필요한 시드: 농가 1(FO·FM·FW 2명), 필지·작형(IN_PROGRESS), 담당자 배정(FW 2명), 작업코드, 계획(오늘·지연·완료·취소·실행됨). 확인 대상 응답 형태: `GET /work-plans`(FW는 `expected_cost_amount` 키 없음), `/work-plans/kpi`·`/overdue`, 422 `field_errors[new_assignee_id|assignee_id].code=not_a_candidate`, 409 `INVALID_STATE_TRANSITION`/`CLOSED_PERIOD`.

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션이 수행. JUnit: `reports/junit-first-fe-WO-222-unit.xml`·`junit-first-fe-WO-222-e2e.xml`(구현 전 실패), `reports/junit-fe-wo222-e2e.xml`(구현 후 50/50), `reports/junit-fe-unit.xml`(전체 단위 302). `@trace FR-PLAN-01~05`(+FR-AUTH-04, FR-WORK-01)가 모든 소스·테스트 파일 머리에 있다.

## ⑧ 남은 일
- qa: A-1·A-2 판정(03-04·03-06·04-06), S-1 반영 후 메뉴 케이스 재확인, 실백엔드 E2E(WO-229).
- 메인: B-1(필수 항목 명세/API 불일치)·B-3(후보 API)·B-6(계획별 실적 표)·S-2 결정 기록.
- 이 WO 범위 밖(보류): 홈 하단 탭·알림 링크·임시 저장 배지(WO-223·227 연동 후).

## §WO-222b — 공유 메뉴 테스트 갱신 (S-1 해소)
- 허용에 따라 `tests/frontend/e2e/menu/support/sidebarRule.ts`에 `'SCR-PLAN': 'WORK_PLAN_CREATE'`를 추가(WO-221의 `SCR-CYCLE` 항목은 보존)하고 `W1_SNAPSHOT`을 규칙값으로 갱신(SYS_ADMIN 22, FIELD_WORKER 21, FARM_OWNER 25·FARM_MANAGER 22 불변). `menu_screen.spec.ts`의 `names`에 `'SCR-CYCLE': '작형 관리'`, `'SCR-PLAN': '영농계획'` 추가. 기존 항목·권한 숨김 단언은 약화·삭제 없음(추가만).
- `npx playwright test ../tests/frontend/e2e/menu` → 28 passed(TC-FR-MENU-01-15 4건 포함).
- `shell_me`·`shell_global`·`login_smoke` 재실행 결과는 아래 줄에 기록.
- 재실행: shell_me·shell_global·login_smoke → 81 passed, 1 skipped(기존 모바일 전용 skip), 실패 0.
