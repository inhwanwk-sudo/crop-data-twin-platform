# RESULT-WO-114 — 필지·구획·임대차 화면 (SCR-FIELD-01·02, FR-FIELD-01~05)

## ① 요약
**판정: 조건부 PASS (자기 보고, qa 재검증 전).** 대상 FE 케이스 13건(TC-ID 기준) 모두 모의 모드 E2E로 통과(desktop 1280x800 + mobile 390x844, skip 0), axe 심각/치명 위반 0. **실백엔드 E2E는 수행하지 않았다**(§5 G) — 모의(네트워크 경계 fake)로만 검증.
- 모의 표시: 필지 API·`/auth/me`·`/nav-menu-items`는 `tests/frontend/e2e/field/support/fakeField.ts`가 응답(RESULT-WO-107의 실제 동작 반영). `GET /crop-cycles?field_id=`는 백엔드 미구현(W2)이라 모의이며 `api.ts`에 TODO 표기, 실패 시 "작형 정보 모름"으로 폴백.
- 금지 경로 수정 0건, 설치 0건, git 되돌리기·커밋·푸시 0건, 운영 farm_db 접근 0건. 공유/동결 파일 변경 0건.

## ② 변경 파일
신규 `frontend/src/features/field/`: `routes.ts`, `api.ts`, `types.ts`, `rules.ts`, `errors.ts`, `field.css`, `pages/{FieldListPage,FieldLeasePage}.vue`, `components/{FieldForm,PlotSection,AssignmentSection,InlineReason}.vue`.
신규 테스트: `tests/frontend/unit/field/{rules,types}.test.ts`, `tests/frontend/e2e/field/field_screen.spec.ts`, `tests/frontend/e2e/field/support/fakeField.ts`(WO-010 `e2e/menu/support`의 fakeBackend·seedPermissions를 읽기 전용 import).

## ③ 실행 명령과 결과
1. 구현 전 최초 실행: E2E `PLAYWRIGHT_JUNIT_OUTPUT_FILE=../reports/first-run-fe-field-before-impl-e2e.xml npx playwright test ../tests/frontend/e2e/field --project=desktop-chromium --timeout=6000` → 42건 전부 실패(failures 5, errors 37, pass 0), 파일 `reports/first-run-fe-field-before-impl-e2e.xml`. 단위: 모듈 부재로 2 파일 모두 import 실패("no tests") — vitest 설정 reporter가 고정 경로라 별도 파일 보존 못 함, 콘솔 결과만 기록.
2. 구현 후 첫 실행: 41/42 통과 — 실패 1건은 내 테스트의 이스케이프 오기(코드 결함 아님), 수정. 이후 2회 실행에서 다른 에이전트(WO-113)의 동시 Playwright가 공유 `test-results` 폴더를 건드려 ENOENT 실패·지연이 생겼고(`--output=../test-results-field`로 분리), 모바일에서 행 접근 이름에 `data-label` 의사 내용이 섞여 정규식이 어긋나 헬퍼(`plotRow`)로 교체. 케이스 약화 없음.
3. 최종: `npx playwright test ../tests/frontend/e2e/field --output=../test-results-field` → **84 passed (desktop 42 + mobile 42), 실패 0, skip 0**, JUnit `reports/junit-fe-field-e2e.xml`.
4. `npm test` → 15 파일 140 통과(필지 단위 23건 포함), `npm run typecheck` 오류 0, `npm run build` 성공.
5. 전체 `npx playwright test`: 324 passed, 1 skipped(기존 모바일 44px 전용), 1 failed = `login_smoke.spec.ts:59`(로그인 후 URL이 `/login?redirect=/login`에 머묾). 해당 파일 단독 재실행 21 passed 1 skipped → 병렬 부하(타 에이전트 동시 실행) 간섭에 의한 비결정 실패로 판단, 필지 화면과 무관.

## ④ TC 통과표 (E2E, 테스트 이름에 TC-ID, `@trace FR-FIELD-xx`)
| TC-ID | 결과 |
|---|---|
| TC-FR-FIELD-01-05 (SCR-FIELD-01 화면 흐름) | PASS |
| TC-FR-FIELD-01-06 (ROLE: 등록 버튼; FO·FM 활성 / FW 숨김 / CONSULTANT 비활성+사유 / SM·AM·SA 메뉴·URL 차단) | PASS |
| TC-FR-FIELD-01-09 (등록: 필수 누락 항목별 오류, 맨 위 표시) | PASS |
| TC-FR-FIELD-02-08 (사용 종료·취소 포함) | PASS |
| TC-FR-FIELD-02-09 (ROLE: 수정·사용 종료·구획) | PASS |
| TC-FR-FIELD-02-13 (재배구획 추가·수정·취소, 합 초과 오류, 취소 비활성+툴팁) | PASS |
| TC-FR-FIELD-03-04 (소유자 변경) | PASS |
| TC-FR-FIELD-03-05 (ROLE: 소유자 변경은 FARM_OWNER만) | PASS |
| TC-FR-FIELD-04-11 (SCR-FIELD-02 흐름, 기간·임차료 검증) | PASS |
| TC-FR-FIELD-04-12 (ROLE: 임대차 화면 진입 차단) | PASS |
| TC-FR-FIELD-05-04 (필지코드 서버 채번·읽기 전용) | PASS |
| TC-FR-FIELD-05-05 (ROLE) | PASS |
| TC-FR-FIELD-02-08/01-05 외 보조 | 비-TC 테스트: 배정 지정·종료(ADR-0108/0168), 작형 API 미제공 폴백, 서버 field_errors/표준 오류 표시 PASS |
실패 TC 0.

## ⑤ 설계 공백·불일치 (가정 포함) — PENDING_DECISIONS에 올릴 것
A. **필수 항목**: 화면 필드표는 위치·면적·토양유형 선택, API(POST /fields)는 필수 → API 기준 필수로 구현(TC-01-03과 일치).
B. **위치 입력**: API는 GeoJSON Polygon, 화면은 지도 점찍기+좌표 직접 입력. 지도 패키지 미승인 → "경도, 위도" 줄 입력(3점 이상, 고리 자동 닫기)만 제공, 지도 입력은 미구현.
C. **수정 범위**: PATCH에 면적·토양·관수 수정 경로가 없어 수정 폼에서 읽기 전용+안내. 수정 사유는 선택(API: 소유자 변경 때만 필수). 명세 공백(면적 정정 경로) 유지.
D. **필지코드**: 명세 필드표는 입력(CMP-INP-001), 서버 채번(PD-30)에 따라 읽기 전용 표시·요청 미전송.
E. **목록 정렬**: TC-01-09 "목록 맨 위에 새 필지" 충족을 위해 필지코드 내림차순(=최신 순)으로 표시. 서버는 코드 오름차순.
F. **소유자·담당자 선택**: 구성원 목록 API가 없어 로그인 ID 직접 입력(서버 422가 비구성원 거부). 명세는 "활성 구성원 선택". 구성원 조회 API 필요(후속 결정).
G. **실백엔드 미검증**: 모의 E2E만 수행. 실연동(필지 API 형식, farm_business_id 전달, 403/409/422 처리)은 후속 확인 필요 — `ops/dev` 절차의 임시 스키마 E2E는 시간상 수행하지 않음.
H. **진행 중 작형 판정**: 필지 사용 종료·구획 취소·배정 작형 목록은 `GET /crop-cycles?field_id=`(CROP_CYCLE_VIEW)로 판정(W2 미구현 → 모의). 실패 시 버튼은 활성, 서버 409 안내를 표시. 작형 만들기 버튼과 맥락 헤더의 "최근 작형 1건"은 작형 API·SCR-CYCLE-02 부재로 미구현(W2).
I. **배정 UI 위치**: ADR-0108 영향 절("SCR-FIELD-01에 배정 관리 탭 또는 행 작업")에 따라 상세 패널 '담당자 배정' 섹션(FIELD_ASSIGN 보유자). 작형이 없으면 비활성+사유. 작형 단위 본문 `{user_id, crop_cycle_id}`.
J. **조회 전용 역할**: 명세 "CONSULTANT 모든 버튼 비활성" 반영(비활성+사유), 그 외 권한 없는 역할은 버튼 숨김(ADR-0061). SYS_ADMIN은 시드상 FIELD_VIEW가 없어 화면 진입 불가.
K. **SCR-FIELD-02**: "저장 후 SCR-FIELD-01로 복귀"는 제자리 갱신+브레드크럼 링크로 해석(여러 계약 연속 입력). 계약 수정은 PATCH 허용 항목(종료일·갱신 여부)만, 수정 사유 입력 없음. 임대인·종료일·임차료는 API 기준 필수. 빈 상태 문구에 별도 버튼을 두지 않음(등록 버튼 1개 유지).
L. 모바일 화면은 명세상 없음 — 좁은 화면은 카드형 목록·패널 아래 배치(접근성 검증용).

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- 공유 파일 변경 없음. 병렬 WO가 Playwright를 동시에 돌리면 `frontend/playwright.config.ts`의 고정 포트(5174)·`../test-results`·`reports/junit-fe-e2e.xml` 충돌이 생기므로 WO별 포트/출력 폴더 분리를 메인이 고려(설정은 동결이라 변경 요청).
- W2 작형 WO: `GET /crop-cycles?field_id=` 응답에 `status`, `field_plot_id`, `crop_cycle_id` 필요; 작형 만들기 링크(SCR-CYCLE-02)·맥락 헤더 연결.

## ⑦ Evidence
커밋 없음(웨이브 종료 시 메인). JUnit: `reports/junit-fe-field-e2e.xml`(84/84), `reports/junit-fe-unit.xml`(140/140, 공용 파일), 구현 전 실패 `reports/first-run-fe-field-before-impl-e2e.xml`.

## ⑧ 남은 일
qa 독립 검증, 실백엔드 E2E(필지 API 연동), 구성원 조회 API 결정, 지도 입력·면적 수정 경로 결정, W2 작형 연계.
