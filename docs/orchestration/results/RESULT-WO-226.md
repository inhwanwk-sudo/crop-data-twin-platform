# RESULT-WO-226 — 인력 화면(표준단가·하루 환산 시간·일당/도급 안내) (FR-LABOR-01~07)

## ① 요약
**판정: 조건부 PASS (자기 보고, qa 재검증 전). 모의 모드 E2E만 실행 — 실백엔드 E2E 미실행.**
- SCR-LABOR-01(`/labor`, 사이드바 "인력 관리", LABOR_MANAGE) 구현. 최초 실행(구현 후) E2E **36/36 통과(18건 × PC 1280×800·모바일 390×844), skip 0**, 단위 43+2건 통과(`npm test` 391 통과), `npm run typecheck` 0 오류, `npm run build` 성공, axe(serious/critical) 0(목록·상세·단가 추가·종료 입력, 두 뷰포트). 메뉴 회귀 28 통과.
- 조건부인 이유(숨기지 않음):
  1. **대상 케이스의 현재 행 대상 화면이 대부분 다른 WO 소유 화면**이다(01-04→SCR-WORK-M-01, 02-04→SCR-COST-01, 03-04→SCR-COST-01+LABOR-01, 05-06→SCR-WORK-01). SCR-LABOR-01 명세에는 투입 이력·정정·인건비 요약이 없다(표준단가+하루 환산 시간뿐). 따라서 이 화면에서 증명 가능한 부분만 테스트했다(아래 ④ 부분 PASS). 투입 이력·정정·요약은 **재사용 컴포넌트**(`LaborUsageList`·`LaborUsageCorrectForm`·`LaborCostSummary`)와 API 함수로 제공하고 SSR 단위 테스트로 검증했으나 어느 라우트에도 올리지 않았다(임의 화면 금지). 소유 WO(223·224·228)가 가져다 쓴다.
  2. 실백엔드 E2E 미실행(응답 형태는 WO-207 RESULT·백엔드 소스로 맞춤).
- 수정 가능 경로 밖 변경: 허용된 `tests/frontend/e2e/menu/{support/sidebarRule.ts,menu_screen.spec.ts}` 추가만(아래 ⑥). 커밋·푸시·설치·git 되돌리기 0, 운영 farm_db 접근 0, 매트릭스·케이스·DDL·명세 변경 0.

## ② 변경 파일
- 신규 `frontend/src/features/labor/`: `routes.ts`, `types.ts`, `rules.ts`, `api.ts`, `errors.ts`, `labor.css`, `pages/LaborRatePage.vue`, `components/{HoursPanel,LaborGuide,LaborUsageList,LaborUsageCorrectForm,LaborCostSummary}.vue`.
- 테스트: `tests/frontend/unit/labor/{rules,types,components}.test.ts`, `tests/frontend/e2e/labor/labor_screen.spec.ts`, `support/fakeLabor.ts`.
- 공유(추가만): `tests/frontend/e2e/menu/support/sidebarRule.ts`(`'SCR-LABOR': 'LABOR_MANAGE'`, W1_SNAPSHOT SYS_ADMIN −1·FIELD_WORKER −1 → 현재 파일 기준 20·19), `menu_screen.spec.ts`(`names`에 `'SCR-LABOR': '인력 관리'`). 병렬 WO(EQUIP 등)의 기존 항목은 보존.
- 기록: 진행 로그(WO-226.md), 이 RESULT, JUnit `reports/junit-first-fe-WO-226-{unit,e2e}.xml`(구현 전 실패), `reports/junit-fe-wo226-e2e.xml`(구현 후), `reports/junit-fe-wo226-menu.xml`.

## ③ 실행 명령과 결과
1. 구현 전: `npx vitest run tests/frontend/unit/labor` → 3 파일 실패(모듈 없음), `junit-first-fe-WO-226-unit.xml`. `PW_PORT=5196 PW_OUTPUT_DIR=../test-results-wo226 PW_JUNIT_FILE=... npx playwright test ../tests/frontend/e2e/labor --timeout=6000` → **36건 전부 실패/오류**(tests=36 failures=1 errors=35), `junit-first-fe-WO-226-e2e.xml`.
2. 구현 후 첫 E2E: 36 중 34 통과 / 2 실패(07-03 × 2 뷰포트). 원인은 **구현 결함**: `type=number` 입력의 v-model이 숫자로 캐스팅되어 `validateHours`의 `trim()`이 예외 → `String()`으로 수정. 재시도 초록 아님.
3. 수정 후: `PW_PORT=5196 PW_OUTPUT_DIR=../test-results-wo226 PW_JUNIT_FILE=../reports/junit-fe-wo226-e2e.xml npx playwright test ../tests/frontend/e2e/labor --workers=4` → **36 passed (46.5s)**.
4. `cd frontend && npm test` → 391 통과(내 단위 45 포함). `npm run typecheck` 0 오류. `npm run build` 성공. 메뉴 E2E 28 통과(`junit-fe-wo226-menu.xml`).

## ④ TC 통과표 (현재 `test_cases.csv` 행 기준, 모의 모드)
| TC-ID | 유형 | 대상 화면(현재 행) | 결과 | 비고 |
|---|---|---|---|---|
| TC-FR-LABOR-01-04-E2E | SCREEN | SCR-WORK-M-01 | **부분 PASS** ×2 | 입력 기준 안내(유형·시간/일수·유급)만. 입력 화면은 WO-223 |
| TC-FR-LABOR-01-05-E2E | ROLE | — | PASS ×2 | FW 메뉴 비노출·URL 차단·단가/요약 요청 0 |
| TC-FR-LABOR-01-06-E2E | OFFLINE | — | **부분 PASS** ×2 | 단가 등록 중 단절: 입력 유지·복구 후 1건만 저장. 작업일지 오프라인 입력은 WO-223 |
| TC-FR-LABOR-02-04-E2E | SCREEN | SCR-COST-01 | **부분 PASS** ×2 | 계산 기준 안내·적용 중 단가 표시. 요약 화면은 WO-228 계열 |
| TC-FR-LABOR-02-05-E2E | ROLE | — | PASS ×2 | AM(LABOR_VIEW)·CO도 표준단가 화면 차단 |
| TC-FR-LABOR-03-04-E2E | SCREEN | SCR-COST-01, SCR-LABOR-01 | **부분 PASS** ×2 | LABOR-01 측(무급 현금 0 안내·표준단가)만 |
| TC-FR-LABOR-03-05-E2E | ROLE | — | PASS ×2 | FW 금액 문구 0 |
| TC-FR-LABOR-04-05-E2E | SCREEN | SCR-LABOR-01 | PASS ×2 (+빈 상태·axe) | 목록·필터·상세 읽기 전용·단가 추가 진입 |
| TC-FR-LABOR-04-06-E2E | ROLE | — | PASS ×2 | FM: 추가·종료 가능, 환산 시간 사유와 함께 비활성; 권한 회수 시 차단 |
| TC-FR-LABOR-05-06-E2E | SCREEN | SCR-WORK-01 | **미증명(E2E 없음)** | 정정 UI는 `LaborUsageCorrectForm`(SSR 단위 테스트)만. 마운트는 WO-223/224 |
| TC-FR-LABOR-05-07-E2E | ROLE | — | PASS ×2 | |
| TC-FR-LABOR-06-09-E2E | SCREEN | SCR-LABOR-01 | PASS ×2 (+서버 응답 2건) | 새 버전 등록·직전 자동 종료·값 보존·중복 거절·종료 사유·종료 행 비활성 |
| TC-FR-LABOR-06-10-E2E | ROLE | — | PASS ×2 | |
| TC-FR-LABOR-07-03-E2E | SCREEN | SCR-LABOR-01 | PASS ×2 (+미설정 기본 8시간) | 1~24 검증, 저장 PATCH 본문, 환산 예시 갱신, 도급 안내, 외주 선택지 없음 |
| TC-FR-LABOR-07-04-E2E | ROLE | — | PASS ×2 | |
통과 TC: 완전 PASS 10(01-05, 02-05, 03-05, 04-05, 04-06, 05-07, 06-09, 06-10, 07-03, 07-04), 부분 PASS 4(01-04·01-06·02-04·03-04), 미증명 1(05-06), 실패 0.

## ⑤ 설계 공백·불일치 (가정 포함) — 메인이 PENDING_DECISIONS에 올릴 것
A. 케이스·WO ↔ 명세 (qa 확인 요청)
1. WO 목표(투입 이력·수정·인건비 요약)와 명세 SCR-LABOR-01(표준단가+환산 시간만)이 다르다. 명세 기준으로 구현, 나머지는 컴포넌트로 제공. 05-06은 SCR-WORK-01 마운트 후에야 E2E 가능, 01-04/02-04/03-04/01-06도 소유 화면 테스트와 합산 판정 필요.
2. **하루 환산 시간 권한 불일치**: 명세는 LABOR_MANAGE(FM 포함)로 두지만 API `GET/PATCH /farm-businesses/{id}`는 ACCOUNT_MANAGE(FARM_OWNER·ACCOUNT_MANAGER만). FM은 읽기·저장 모두 403 → 버튼을 사유와 함께 비활성, 요청 안 함(기본 8시간으로 안내). 해결안: 명세 정정 또는 LABOR_MANAGE용 설정 조회·저장 API.
3. API `PATCH /farm-businesses`는 `reason` 필수인데 명세 필드엔 없음 → "변경 사유" 입력 추가.
4. 명세 적용시작일 컴포넌트 `PastOnly` ↔ 미래 날짜 단가 등록 필요성·API 허용: 제한하지 않음(미래 시작일은 "적용 예정").
5. 명세 "적용 종료 = 현재 적용 중만" ↔ API는 종료일이 이미 있는 행 409: 종료일이 있거나 시작 전인 단가도 비활성+사유(상태 5종: 적용 중/종료 예정/적용 예정/종료). 종료일=오늘이면 "종료".
6. 종료일 입력(선택)은 API `end_date` 지원 필드로 추가(기본 오늘). 필터는 명세에 항목이 없어 인력 유형(서버)·상태(클라이언트)로 구성.
B. 가정: 환산 표시 규칙이 명세에 없어 안내 예시는 "하루 환산 시간의 절반 = 0.5일"로 계산, 투입 행의 환산 일수는 백엔드 응답값 그대로 표시. 단가 추가 시 직전/다음 버전 자동 조정 안내는 서버 규칙(RESULT-WO-207 B-6)을 클라이언트에서 미리 계산해 표시(최종 판정은 서버). 투입 정정에서 FW는 단가·금액 필드 비노출·비전송(ADR-0176), 마감 월 판정은 소유 화면이 `closedMonth`로 전달(서버 409 CLOSED_PERIOD는 재오픈 안내 문구).

## ⑥ 공유 파일 변경·다음 WO 메모
- 사이드바 규칙 추가분은 위와 같음(병렬 WO가 동시에 고치므로 최종 병합 시 W1_SNAPSHOT 재확인 필요).
- WO-223/224/228: `@/features/labor/components/*`(`LaborUsageList`, `LaborUsageCorrectForm`, `LaborCostSummary`)와 `api.ts`(`listUsages`·`createUsage`·`correctUsage`·`getCostSummary`)를 사용 가능. FW 화면은 `canSeeAmounts=false`로 마운트하고 summary는 호출하지 않을 것.
- WO-229: 실백엔드 E2E 필요(농가 FO·FM, 표준일당 버전 시드).

## ⑦ Evidence
커밋은 웨이브 종료 시 메인. `@trace FR-LABOR-01~07`이 모든 소스·테스트 머리에 있다.

## ⑧ 남은 일
qa: ⑤A 판정, 실백엔드 E2E(WO-229). 소유 화면 마운트 후 05-06 등 재검증.
