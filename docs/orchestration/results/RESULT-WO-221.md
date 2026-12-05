# RESULT-WO-221 — 작형 화면 (SCR-CYCLE-01·02, FR-CYCLE-01~08, 프런트)

## ① 요약
**판정: PASS (자기 보고, qa 재검증 전).** 대상 FE 케이스 17건(TC-ID 기준)이 모의 모드 Playwright로 **데스크톱 1280×800·모바일 390×844 두 프로젝트 모두 통과(40건 중 40, skip 0)**, 접근성 axe(wcag2a/2aa/21a/21aa) serious·critical 위반 0. 단위 3파일 25건 통과(전체 vitest 302건 통과). `npm run typecheck`·`npm run build` 통과. 필지 화면 회귀 없음(W1 field E2E 84건 통과). **실백엔드(임시 스키마 `test_<hex>`, WO-201 API) 스모크 5건 통과**(등록·합성 식별자·0002·목표 수정·전이·이력·기간/면적 409·422·필지 화면 작형 어댑터·FIELD_WORKER·CONSULTANT).
조건부로 밝힐 것(숨기지 않음):
- 케이스 ACCEPT `TC-FR-CYCLE-01-07`의 본문 "SCR-CYCLE-01에서 5개 항목 선택 후 저장"은 명세(목록 → '작형 만들기' → SCR-CYCLE-02에서 등록)에 맞춰 목록 헤더의 '작형 만들기'로 SCR-CYCLE-02로 이동해 등록하는 흐름으로 검증했다(명세 §SCR-CYCLE-01 Action 표 그대로).
- 케이스 파일 `test_cases.csv`는 수정하지 않았다. 설계 공백·불일치는 §5에 적고 메인/qa 처리를 요청한다.
- `TC-FR-CYCLE-07-09`·`08-07`(W3 부분 포함)은 이 WO의 FE 케이스가 아니다(BE 케이스). FE 쪽 07-06/07-07/08-04/08-05는 W2 몫만으로 모두 통과.
- 공유 파일 변경 1건(예외 밖, 최소): `tests/frontend/e2e/menu/support/sidebarRule.ts`에 한 줄(§6).
테스트 먼저: 구현 전 실패 실행 JUnit을 저장했다(`reports/junit-first-fe-WO-221-unit.xml`: 3파일 모두 모듈 없음 import 오류 / `reports/junit-first-fe-WO-221-e2e.xml`: 40건 전부 실패·오류, 라우트 없음).

## ② 변경 파일 (수정 가능 경로 밖은 §6의 1건뿐)
신규(프런트, `frontend/src/features/crop_cycle/`):
- `routes.ts`(SCR-CYCLE `/crop-cycles` CROP_CYCLE_VIEW, `/crop-cycles/new` CROP_CYCLE_CREATE, `/crop-cycles/:cycleId` CROP_CYCLE_VIEW; 모두 `withShell`·`requirePermission`·`meta.screenPrefix`), `types.ts`, `rules.ts`, `errors.ts`, `api.ts`, `lookups.ts`, `crop_cycle.css`
- `components/CycleActions.vue`(다음 단계·작형 중단·더보기·정보 수정, 사유 필수, 409 새로고침·마감 재오픈 안내), `CycleHistory.vue`, `CycleContext.vue`(작형 맥락 헤더), `CycleStatusBadge.vue`
- `pages/CycleListPage.vue`(SCR-CYCLE-01, 좌 목록·우 상세 패널), `CycleCreatePage.vue`(SCR-CYCLE-02 등록), `CycleDetailPage.vue`(SCR-CYCLE-02 상세)
테스트:
- `tests/frontend/unit/crop_cycle/{types,rules,errors}.test.ts`
- `tests/frontend/e2e/crop_cycle/cycle_screen.spec.ts`(17 TC + 보조 3), `support/fakeCycle.ts`(네트워크 경계 모의, 실백엔드 동작 반영), `real/cycle_real.real.ts`(실백엔드 스모크, 기본 `*.spec.ts` 패턴 밖)
필지 화면 예외(WO 본문 허용 범위, **주석만 변경, 로직 변경 0**): `frontend/src/features/field/api.ts`(작형 목록 어댑터의 TODO를 "실제 응답 확인 완료"로 교체), `frontend/src/features/field/types.ts`(`CycleRef` 주석).
기록: `docs/orchestration/wo/WO-221.md` 진행 로그, 이 RESULT. 커밋·푸시·설치·git 되돌리기 0건, 운영 farm_db public 접근 0건(임시 스키마만, 종료 시 DROP), `.env` 값 비기록, DDL·PRD·API·화면·Permission·matrix·test_cases·DECISIONS 수정 0건.

## ③ 실행 명령과 최초 실행 결과
1. 구현 전(최초): `npx vitest run tests/frontend/unit/crop_cycle` → 3파일 실패(`@/features/crop_cycle/*` 없음), JUnit 복사본 `reports/junit-first-fe-WO-221-unit.xml`. `PW_PORT=5191 PW_OUTPUT_DIR=../test-results-wo221 PW_JUNIT_FILE=../reports/junit-first-fe-WO-221-e2e.xml npx playwright test ../tests/frontend/e2e/crop_cycle --workers=4` → **40건 전부 실패/오류(18 failures + 22 errors), 통과 0**.
2. 구현 후 첫 실행: **38 통과·2 실패**. 실패 2건(`TC-FR-CYCLE-02-05`, `03-07`)은 앱 결함이 아니라 한 케이스 안에서 역할마다 브라우저 컨텍스트를 여러 개 여는 케이스가 병렬 4 워커에서 30초 제한을 넘긴 시간 초과(axe 대기 중). 구현 코드는 바꾸지 않고 역할 루프가 있는 7개 케이스에 `test.slow()`를 추가한 뒤 재실행(재시도 초록이므로 이 사실을 밝힘). (TC 단언은 약화하지 않았다.)
3. 최종: `cd frontend && PW_PORT=5191 PW_OUTPUT_DIR=../test-results-wo221 PW_JUNIT_FILE=../reports/junit-fe-WO-221-e2e.xml npx playwright test ../tests/frontend/e2e/crop_cycle --workers=3` → **40 passed, 0 failed, 0 skipped**(2.3분; JUnit `reports/junit-fe-WO-221-e2e.xml`).
4. 단위·타입·빌드: `npx vitest run` → **302 passed**(WO-221 단위 25; JUnit 복사본 `reports/junit-fe-WO-221-unit.xml`), `npm run typecheck`(앱+테스트 tsconfig) 오류 0, `npm run build` 성공.
5. 필지 화면 회귀: `PW_PORT=5191 PW_OUTPUT_DIR=../test-results-wo221-field PW_JUNIT_FILE=../reports/junit-fe-WO-221-field-regression.xml npx playwright test ../tests/frontend/e2e/field --workers=3` → **84 passed**.
6. 실백엔드 스모크(임시 스키마 생성 → 일회용 사용자·농가·필지·작형 시드(비밀번호는 프로세스 환경변수 `E2E_USERS_JSON`로만) → uvicorn(`DEV_SCHEMA`는 프로세스 환경변수, 대문자 `D:\` 경로) → Playwright `*.real.ts` → 서버 종료 → 스키마 DROP): `reports/junit-fe-WO-221-real.xml` **5 passed, 0 failed**. 구동 스크립트는 저장소 밖(scratchpad)에 두었다(저장소에 넣지 않음). `python -m app.db.sweep`: 내 스키마 잔존 0(목록에 보이는 `test_f…` 3개는 다른 병렬 세션 소유로 건드리지 않음).
7. menu E2E `TC-FR-MENU-01-15`(Sidebar 항목 수 규칙): 공유 규칙 파일에 내 한 줄을 넣고 WO-222 줄이 들어온 뒤 `-g 01-15` 실행 → **10 passed**(§6).

## ④ TC 통과표 (모의 모드 E2E, 데스크톱+모바일 각 1건, 모두 PASS)
| FR | TC-ID | 유형 | 데스크톱 | 모바일 | 비고(검증 내용) |
|---|---|---|---|---|---|
| FR-CYCLE-01 | 01-04 | SCREEN | PASS | PASS | Sidebar 영농관리 > 작형 관리 → 목록(계정 지정 호출·실패/취소 작형 포함·목록 행에 식별자 없음) → 패널 → 전이 실패 500 표준 오류 → 상세 보기 → 맥락 헤더 → 목록으로, axe |
| | 01-05 | ROLE | PASS | PASS | FO·FM 만들기 링크, CONSULTANT 비활성+사유, 등록 URL 직접 진입 /forbidden, axe |
| | 01-07 | ACCEPT | PASS | PASS | 5개 항목(필수 누락은 항목별 오류·요청 없음) 선택 후 저장 → 서버 식별자 읽기 전용 표시 → 목록에 계획 단계로 표시 |
| FR-CYCLE-02 | 02-04 | SCREEN | PASS | PASS | 식별자 입력란 없음, 같은 조합 2회 = 0001·0002, 본문에 id·seq 없음, 목록 2행 |
| | 02-05 | ROLE | PASS | PASS | FW·SM·AM·CONSULTANT·SYS_ADMIN은 등록 URL 차단(요청 0), FO는 진입 |
| FR-CYCLE-03 | 03-06 | SCREEN | PASS | PASS | 계획→진행(사유 필수·효과 설명)→409 "상태가 바뀌었습니다. 새로고침 후 다시 시도"+새로고침→수확완료·정산 대기, 이력 표 |
| | 03-07 | ROLE | PASS | PASS | FW·SM·AM은 전이 버튼 비노출(상세 보기만), CONSULTANT 비활성+사유, 더보기 항목 비활성 |
| FR-CYCLE-04 | 04-04 | SCREEN | PASS | PASS | `/crop-cycles/new?field_id=`(SCR-FIELD-01 진입, 필지 미리 선택), 한 필지에 구획 A·B 별 작형 2건, 필지 필터 목록, SCR-FIELD-01 '사용 종료' 비활성(진행 작형, 어댑터가 실 응답 형태로 동작) |
| | 04-05 | ROLE | PASS | PASS | FW는 배정된 작형만(1행), 등록·전이 버튼 없음, 목표수익 미노출, 가격·손익 호출 0 |
| FR-CYCLE-05 | 05-04 | SCREEN | PASS | PASS | 겹침+면적 합 초과 409(시작일·면적 필드 아래+배너, 입력 유지), 종료일=시작일 허용, 구획 초과 422 |
| | 05-05 | ROLE | PASS | PASS | FW·CONSULTANT는 등록 화면(중복 검증 화면) 차단, FM 진입 |
| FR-CYCLE-06 | 06-03 | SCREEN | PASS | PASS | 상태 필터(FAILED·CANCELLED), 읽기 전용+마지막 변경 사유 표시, 중단 비활성+사유, 잠정 배지, 초기화 |
| | 06-04 | ROLE | PASS | PASS | CONSULTANT·SM·AM은 실패 작형 조회 가능, FW는 배정 안 된 작형 비노출 |
| FR-CYCLE-07 | 07-06 | SCREEN | PASS | PASS | 목표값 선택 입력(0은 클라이언트 오류), 더보기>정보 수정은 변경분+사유만 PATCH, 비우면 명시적 null, 진행 후 "계획 확정 후 수정 불가" |
| | 07-07 | ROLE | PASS | PASS | FW 상세에 목표수익 필드·값·응답 키 없음, AM(조회 전용 아님)은 값만 보고 수정 버튼 없음 |
| FR-CYCLE-08 | 08-04 | SCREEN | PASS | PASS | 형식·하이픈 금지 안내, 하이픈 코드 400 필드 오류, 합성 id 읽기 전용, 핵심 속성 읽기 전용+"새 작형을 만드세요" |
| | 08-05 | ROLE | PASS | PASS | 6개 역할 모두 식별자 읽기 전용, SYS_ADMIN(작형 권한 없음)은 URL 직접 진입 차단 |
추가(비 TC) 보조 3건 통과: 시즌 마감 작형 변경 = 재오픈 요청 절차 안내(ADR-0043), 작형 중단(중단/실패 선택·사유 필수·수확완료 비활성), 빈 목록·취소 필지·퇴출 품종 비노출·잠정 표시.

## ⑤ 설계 공백·불일치 (가정 포함) — 메인 세션이 PENDING_DECISIONS에 올릴 것
케이스와 명세의 충돌로 코드를 맞춘 곳은 없다. 아래는 보수적 기본값으로 진행한 항목이다.
1. **명세 내부 충돌 — FIELD_WORKER의 SCR-CYCLE-01 접근**: 같은 절에 "FIELD_WORKER: 접근 없음(등록부 B-19)"과 설계항목 2 "보조: FIELD_WORKER(담당 필지의 작형만)"·v1.18 변경(D8 정정)이 함께 있다. Permission seed(FW×CROP_CYCLE_VIEW)·API(배정 작형만)·WO 본문·ROLE 케이스는 후자를 따른다. **구현: FW는 목록·상세를 읽기 전용으로 본다(배정된 작형, 등록·전이 버튼 없음, 목표수익 없음).** 명세 문구 정정 필요(planner).
2. **화면 필드표에 없는 입력 3종**: 계획 시작일(`planned_start_date`)·종료 예정일(`end_date`)·재배면적(`cultivation_area_m2`)을 선택 입력으로 넣었다. 백엔드 `POST /crop-cycles`가 받는 필드이고(RESULT-WO-201 §5 B-2), 이것이 없으면 FR-CYCLE-05(기간·면적 중복)가 화면에서 절대 발생하지 않는다. API 명세 v1.26 §3·화면설계 필드표에는 이 3개가 없다. 명세 보강(planner) 또는 제거 지시가 필요하다.
3. **품종은 필수**: 화면 필드표는 "선택"이나 API(`variety_id` 필수, 식별자에 품종코드 포함)와 등록부 B-20 기본안은 필수다. 필수로 구현했다. "미지정 코드" 선택지는 마스터에 없어 만들지 않았다.
4. **같은 조합 중복 처리**: 명세 "중복(같은 연도·필지·작물·품종·재배방식): 409 '같은 조건의 작형이 이미 있습니다'" ↔ 백엔드·FR-CYCLE-02는 중복을 거부하지 않고 순번(0002…)을 부여한다. **구현: 거부하지 않고 "같은 조합은 작형 순번으로 구분됩니다" 안내.** 명세 문구 정정 필요.
5. **작형 중단 가능 상태**: 명세 Action 표 "계획·진행·수확" ↔ 백엔드 전이표는 HARVESTED에서 중단·실패 불가(→SETTLED만). **구현: 수확완료 이후는 비활성+사유("수확 완료된 작형은 중단할 수 없습니다. 정산 단계로 진행합니다.").** 불가 전이는 비활성+사유 원칙(ADR-0061)에 따름.
6. **모든 전이에 사유 필수**: 명세는 중단에만 사유 필수라 했으나 API는 모든 `transitions`에 `reason`을 요구(400)한다. 작업 시작·수확 완료 확인 상자에도 사유 입력을 둔다.
7. **수확 이후 다음 단계 없음**: SETTLED→CLOSED는 시즌 마감(SCR-CLOSE-01, W3)이 한다. 이 화면은 수확완료에서 "정산 대기 중입니다. 시즌 마감은 마감 관리에서 진행합니다" 안내만(링크 없음, 화면 미구현).
8. **맥락 헤더 생략 항목**: 생육단계(데이터 출처가 Extended GROW 도메인)와 이력의 처리자(`changed_by` UUID를 사용자명으로 바꾸는 API가 W2에 없음)는 표시하지 않았다.
9. **확인 창 = 인라인 확인 상자**: 명세의 "확인 창"을 모달 대신 필지 화면(W1)과 같은 패널 안 인라인 상자로 구현(접근성·모바일 안전).
10. **저장 후 이동**: 명세 "저장 완료 → 목록 또는 SCR-PLAN-01"에서 등록 직후 상세(식별자 확인) 화면으로 보내고 '목록으로' 링크를 둔다. SCR-PLAN-01로 잇는 링크는 WO-222 라우트가 정해진 뒤 추가(이 WO는 `features/plan*`을 건드리지 않음).
11. **SCR-FIELD-01의 '작형 만들기'**: 명세(필지 상세 패널, 현재 연도 작형이 없을 때) 항목은 필지 화면에 아직 없다. `/crop-cycles/new?field_id=`는 준비돼 있다(04-04가 이 URL로 검증). 필지 화면에 링크를 추가하는 것은 이 WO의 수정 범위 밖이므로 **요청**한다(§6).
12. **재배방식·품종 잠정 표시(PD-15)**: 실제 시드의 재배방식 4종이 모두 DRAFT라 등록 선택지는 "일반이앙(잠정)"처럼 표시한다. 목록 행에는 표시하지 않고(전 행이 같아 잡음) 패널·상세·선택지에만 둔다.
13. **목록 정렬·필터**: 서버가 id 오름차순을 주므로 재배연도 내림차순으로 클라이언트에서 다시 정렬한다. 필터는 명세대로 상태·필지·작물(서버 쿼리). FW·SM·AM처럼 FIELD_VIEW 또는 CODE_MASTER_VIEW가 없는 역할은 해당 필터와 이름 조회를 생략하고 코드·"-"로 표시한다(오류 화면 아님).
14. 등록 응답 `target_revenue_amount`·상세 응답 구조는 백엔드와 동일(숫자는 float로 옴 → 숫자·숫자 문자열 모두 수용, 그 밖은 오류).

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- **공유 파일 변경 1건(수행함, 최소 한 줄)**: `tests/frontend/e2e/menu/support/sidebarRule.ts`의 `ROUTE_PERMISSION_BY_NAV_PREFIX`에 `'SCR-CYCLE': 'CROP_CYCLE_VIEW'` 추가. 이 파일의 머리 주석이 "화면 WO가 라우트를 더하면 한 줄을 갱신하라"고 지시한다. 이것 없이는 `TC-FR-MENU-01-15`(SYS_ADMIN의 Sidebar 항목 수)가 깨진다(작형 라우트가 생기면 SYS_ADMIN에게 항목이 숨겨져야 함).
  - 재확인(최종): WO-222가 같은 파일에 `'SCR-PLAN': 'WORK_PLAN_CREATE'` 줄을 넣은 뒤 `TC-FR-MENU-01-15`를 두 프로젝트 모두 실행해 **10 passed**(내 줄 + 222 줄). 한 줄만 있던 중간 시점에는 SYS_ADMIN·FW가 한 칸 차이로 실패했었다(각 화면 WO가 자기 줄을 넣어야 하는 구조).
- **필지 화면 담당(요청)**: SCR-FIELD-01 상세 패널에 '작형 만들기'(현재 연도 작형 없을 때, CROP_CYCLE_CREATE) → `/crop-cycles/new?field_id=<id>` 링크 추가. `frontend/src/features/field/pages/FieldListPage.vue`의 주석 "crop-cycle API is a W2 backend WO"(116행 근처)도 낡았다(동작은 그대로 맞음).
- **필지 화면 작형 목록 어댑터**: `GET /crop-cycles?field_id=` 실응답 `{items:[{crop_cycle_id, field_id, field_plot_id, status, …}]}`이 `parseCycles`·`CycleRef`와 일치함을 모의 E2E(04-04)와 실백엔드(스모크 3번째)로 확인했다. 형태 차이 없음, 로직 변경 없음. W1의 모의 fake(`tests/frontend/e2e/field/support/fakeField.ts`)는 상태 값 `COMPLETED`(실제에는 없는 값)를 쓴다 — 수정 범위 밖이므로 놔두었고, 실백엔드 스모크가 대신 실응답을 확인한다(qa 참고).
- **WO-222(작업계획)**: 작형 선택이 필요하면 공개 라우트 `/crop-cycles/:id`, API 함수 `features/crop_cycle/api.ts`(`listCycles`, `getCycle`)를 읽기용으로 재사용 가능(수정 금지). 첫 작업일지 등록 시 IN_PROGRESS 자동 전환은 백엔드 `transition_status`가 처리(이 화면은 수동 전이만).
- **WO-229(게이트 qa)**: 실백엔드 스모크는 `real/cycle_real.real.ts`(5건, 데스크톱). 시드는 사용자 4(OWNER·MANAGER·WORKER·CONSULT)+농가 1+필지 2+구획 1+작형 2(WORKER는 1건 배정). 게이트 드라이버가 `E2E_USERS_JSON`의 `{users, ids{field_a01, field_a01_name, plot_a, seed_cycle, other_cycle, crop_rice, variety}}` 형식을 시드해야 한다(내 구동 스크립트는 저장소 밖). 전체 기본 구성 Playwright는 qa가 마지막에 실행(이 WO는 격리 환경변수로 본인 E2E만).
- 접근성: WCAG 목표 수준(2.1 AA 등)이 NFR로 정해지지 않아 axe 태그(wcag2a/2aa/21a/21aa)의 serious·critical 0을 기준으로 삼았다(W1과 동일).

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션이 수행. 이 WO 시점 워크트리 기준 JUnit(`reports/`, gitignore): `junit-first-fe-WO-221-unit.xml`·`junit-first-fe-WO-221-e2e.xml`(구현 전), `junit-fe-WO-221-e2e.xml`(40 통과), `junit-fe-WO-221-unit.xml`(302 통과), `junit-fe-WO-221-real.xml`(실백엔드 5 통과), `junit-fe-WO-221-field-regression.xml`(필지 회귀 84 통과). 코드 `@trace FR-CYCLE-01~08`(FE) 기재 완료.

## ⑧ 남은 일
- qa 독립 검증(WO-229): 17 FE 케이스 + 실백엔드 E2E 드라이버 시드 + menu `TC-FR-MENU-01-15` 재확인(WO-222 줄 반영 후).
- 결정/정정 요청: §5의 1(FW 접근 문구)·2(입력 3종 명세 반영)·4(중복 409 문구)·5(HARVESTED 중단)·6(전이 사유).
- 필지 화면 '작형 만들기' 링크(필지 담당), SCR-PLAN-01 연결(WO-222 이후).

## §WO-221b — 필지 화면 '작형 만들기' 링크 (승인된 공유 파일 변경)
- 변경: `frontend/src/features/field/pages/FieldListPage.vue`(상세 패널 '작형 만들기' 링크: 작형 목록 응답이 확인되고 올해(`season_year`=현재 연도) 작성중/진행 작형이 없고 `CROP_CYCLE_CREATE`가 있을 때만 → `/crop-cycles/new?field_id=<id>`; 낡은 주석 정리), `frontend/src/features/field/types.ts`(`CycleRef.season_year: number | null` 추가·파싱, 실응답 필드). 취소·실패한 올해 작형은 "없는 것"으로 본다(점유하지 않음). 로직 변경은 이 링크 표시 조건뿐.
- 추가 테스트: `tests/frontend/e2e/field/field_cycle_link.spec.ts`(2건×2 프로젝트; 올해 작형 있음=숨김/없음=표시·이동, 실패 작형만=표시, CONSULTANT·FIELD_WORKER=비노출). TC-ID 비주장(TC-FR-CYCLE-04-04 보조 증거).
- 결과: `PW_PORT=5191 PW_OUTPUT_DIR=../test-results-wo221b PW_JUNIT_FILE=../reports/junit-fe-wo221b-e2e.xml npx playwright test ../tests/frontend/e2e/field --workers=3` → **88 passed**(기존 84 회귀 0 + 신규 4). 단위 302 통과, typecheck·build 통과.
- 승인된 설계 공백 8건(§5의 1~8)은 §5 그대로 유지(PD 등재 불필요). FW 접근 문구·입력 3종·품종 필수·중복 순번·중단 전이표는 qa가 케이스·명세 정정 요청으로 처리.
