# RESULT-WO-116 — W1 백엔드 독립 검증 (qa-engineer, 2026-11-19)

## ① 요약
**판정: 조건부 PASS.** W1 BE 275 케이스(WO-101~108) 중 **271 통과·4 실패**, 실패 4건은 전부 케이스↔명세 모순(구현자가 의도적으로 실패로 둔 테스트)이며 이번에 케이스를 정정·재정의해 원인을 제거했다(테스트 재작성은 backend 몫). 구현자 RESULT의 통과 주장은 재실행과 일치(차이 없음). 구현 결함으로 분류된 테스트 실패는 0건. 다만 코드 리뷰·재현으로 **보안·설계 결함 신규 6건**(High 1, Medium 3, Low 2 + Info 2)을 찾았다(`DEFECTS.md` QA-D-021~030). 프런트 계정 화면 WO(111·112·117)는 QA-D-022·024 결정 후 시작을 권고한다. PD-17(SCREEN 골격 재지정)은 준비만 하고 적용하지 못했다(권한 검사 거부, ⑤-3).

## ② 변경 파일 (수정 가능 경로 밖 0건)
- `tests/qa/route_lint.py`, `tests/qa/test_route_lint.py`, `tests/qa/test_permission_matrix.py` — 하네스 갱신(상세 QA-WO-116.md).
- `docs/traceability/test_cases.csv` — 40행 정정/재정의 + 열 밀림 2행 복원(`TC-FR-AUTH-16-04`, `TC-DB-01`), 케이스 수 1,570 불변. 원문 전체는 `results/QA-WO-116.md` 부록.
- `docs/traceability/matrix.csv` — `trace_check.py --write` 결과(상태 열·Test_IDs 파생) + FR-MENU-01 `Evidence` 1셀. `docs/TRACEABILITY_MATRIX.md`, `docs/design/…테스트케이스정의서_v1.0.md`는 `trace_render.py` 재생성물.
- `docs/orchestration/DEFECTS.md`(QA-D-021~030 추가, 004·005 종결), `results/QA-WO-116.md`, `results/QA-WO-116-pd17-retarget.py`(미적용 재지정 스크립트), 이 파일, `wo/WO-116.md` 진행 로그.
- `reports/`(gitignore): `junit-qa116-first.xml` 신규, 구현자 자기 보고 JUnit 17개를 `reports/archive-selfreports/selfreport-*.xml`로 이동(삭제 아님), `junit-fe-unit.xml`·`junit-fe-e2e.xml` 재생성.
- 앱 코드·DDL·명세·PRD·DECISIONS·에이전트 정의 수정 0건, 커밋·푸시·설치 0건, git 되돌리기 명령 0건, `.env` 값 비기록, 임시 프로브 테스트(`test_zz_probe*.py`)는 실행 후 삭제.

## ③ 실행 명령과 최초 실행 결과 (재시도 없음)
| 명령 | 결과 |
|---|---|
| `python -m pytest tests/backend/unit tests/backend/integration tests/backend/db tests/qa -p no:cacheprovider --junitxml=reports/junit-qa116-first.xml -q` | **1507 passed, 20 failed, 0 skipped, 0 xfail**, 1056.84 s (17분 36초). JUnit `reports/junit-qa116-first.xml` |
| `python -m ruff check backend tests` | All checks passed |
| `python -m mypy backend/app` | Success: no issues found in 100 source files |
| `python -m app.db.sweep` | orphan test_* schemas: 0 |
| `npx vitest run` / `npx playwright test` (frontend) | 101 passed / 77 passed, 1 skipped(모바일 44px, W0와 동일) |
| 갱신 후 `python -m pytest tests/qa` | 29 passed (13.5 s) |
| `python scripts/trace_check.py --write` → `trace_render.py` → `trace_render.py --check` | 일치. 결함 3건(AUTH-11·26·27 Failing, 아래) |

실패 20건 분류(최초 실행): 케이스 모순 16(`*_literal_case_text`: 26-03 ×7, 27-05 ×7, 11-05, 11-06) / 하네스 한계 4(tests/qa: 매트릭스 2·린트 2) / 진짜 결함 0. 구현자 보고(1487 통과·16 실패)와 정확히 일치(1507−20 = 1487, 20−4 = 16). public 불변: tests/backend/db의 적용 전후 카탈로그 지문 동일 단언 통과, qa의 public 직접 질의는 없음(시도한 임시 질의는 권한 분류기가 거부해 실행하지 않음).

## ④ TC 통과표 (W1 BE, 최초 실행 = 최종)
| WO | 대상 FR | BE 케이스 | 통과 | 실패 |
|---|---|---|---|---|
| WO-101 | MASTER-01·05·06·07·08·10 | 52 | 52 | 0 |
| WO-102 | MASTER-02·03·04·09 | 38 | 38 | 0 |
| WO-103 | AUTH-26~29 | 26 | 24 | 2 (26-03, 27-05 → 케이스 재정의 완료, 테스트 재작성 대기) |
| WO-104 | AUTH-01·06·07·09·14·15·23 | 41 | 41 | 0 (06-07은 W3 엔드포인트 연결 전 기전 검증 — 부분) |
| WO-105 | AUTH-08·10·17 | 31 | 31 | 0 |
| WO-106 | AUTH-11·24 | 16 | 14 | 2 (11-05, 11-06 → 정정 완료, 테스트 재작성 대기) |
| WO-107 | FIELD-01~05, AUTH-02 | 44 | 44 | 0 |
| WO-108 | CONSENT-01~04 | 27 | 27 | 0 |
| **계** | | **275** | **271** | **4** |
추가(W0): FR-MENU-01 BE 12/12, AUTH-13 8/8, AUTH-16 2/2, AUTH-18 4/4 통과. BE 미작성 132건은 W1 대상이 아닌 FR(AUTH-03·04·05·12·19·20·21·22·25의 횡단·후속 골격)이다. FE 케이스는 W1 104건 중 FR-MENU-01 3건만 작성·통과, 나머지 FE는 FE WO(111~117) 몫.
케이스 정정 40건(공개 API 2, 거부 목록 6, 입력 보강 1, reason 선택 5, 기준정보 21, 필지 5) 목록·원문·변경 후 전문은 `results/QA-WO-116.md`.

## ⑤ 설계 공백·불일치·가정 (메인 세션이 PENDING_DECISIONS에 올릴 것)
1. **결정 필요(보안)**: QA-D-022(타 농가 계정 탈취, ADR-0091 #2 개정), QA-D-024(초대 경유 권한 상승, 초대 가능 역할의 발송자 상한), QA-D-023(OTP 확인 세션 결속 `signup_token`, ADR-0164 보완), QA-D-025(OTP 발송 IP 제한, QA-D-001 프록시 규칙과 함께), QA-D-027(가입 감사 기록 범위). 재현 코드는 `scratchpad/wo116_probes.py`.
2. **케이스 정정의 가정**: PATCH 단계①을 "생략은 오류 아님"으로 바꾸는 대신 "명시적 null 400"을 추가(강화). 공개 API 케이스(26-03·27-05)는 "역할로 우회 불가·계정 미생성"을 추가. 기준정보 GET/DATA_SOURCE 허용 목록은 ADR-0166·0167·DDL 18+23 시드를 근거로 함.
3. **PD-17 미적용**: SCREEN 골격 35건 재지정은 규칙·드라이런을 준비했으나 `test_cases.csv`를 요청 목록 밖으로 추가 수정하는 실행이 권한 검사에서 거부되어 적용하지 않았다. 메인 세션 승인 후 `python docs/orchestration/results/QA-WO-116-pd17-retarget.py`(미리보기는 `--dry`)로 적용. 화면설계서에 화면이 없는 9건(AUTH-02·03·04·05·12·13·16·19·28)은 보류 — 이 중 W1 FE 대상 AUTH-02·13·16·28은 FE WO 착수 시 대상 화면을 확정해야 한다(제안은 QA-WO-116.md).
4. **tests/qa 하네스 규칙**: 새 웨이브가 `{...}` 경로 파라미터를 추가하면 `World.ids`에 해석기를 추가해야 테스트가 통과한다(임의 UUID 대체 금지). 새 공개·본인 전용 라우트는 `NO_PERMISSION_ROUTES`+`PUBLIC_ROUTES`에 사유와 함께 등록해야 한다(미등록 시 R3·무토큰 401 검사가 실패).
5. 시드 보완 행 예외는 정확히 2건으로 고정: FW×CODE_MASTER_VIEW(DDL 23, 서버 허용, `SEED_SUPPLEMENT`), CO×ACCOUNT_CREATE(서버 거부, READ_ONLY 규칙으로 도출). QA-D-019(domain_code 6건) 현행 고정 유지. DDL 23은 운영 미적용(Gate 5)이라 운영 DB와 임시 스키마의 `role_permission`이 1행 다르다는 점을 W1 게이트 전에 인지할 것.

## ⑥ 요청 사항·다음 WO 메모
**backend-developer**
1. 정정된 케이스에 맞춰 테스트 재작성: `integration/signup/test_signup.py::test_signup_by_a_logged_in_role_is_403_literal_case_text`(26-03: 7역할 모두 201·membership/역할 0·본문 미정의 필드 400), `integration/signup/test_otp.py::test_send_by_a_logged_in_role_is_403_literal_case_text`(27-05: 7역할 200, 같은 번호 1분 제한이 역할과 무관하게 429), `integration/invitation/test_invitation_respond.py::test_decline_without_reason_is_400_literal_case_text`(11-05: reason 생략 200, 빈 문자열·공백·비문자·500자 초과·여분 필드 400)와 `…_decline_audit_requires_reason_literal_case_text`(11-06: reason 없이 200+audit 1건). 함수명에서 `literal_case_text`·"403/400" 문구를 정정 의미에 맞게 바꾸고 TC-ID 마크는 유지(JUnit이 통과하면 AUTH-11·26·27 Test_Status가 Failing → 해소).
2. 강화된 단언 확인·추가: PATCH 케이스 9건(MASTER-01-05·10·12, 02-05, 05-02, 07-03, FIELD-02-02, 03-02, 04-03)에 "필드별 생략은 2xx·값 불변, 명시적 null 400"; AUTH-14-02 "거부된 호출은 조회 감사 기록 없음"; CONSENT 3건 "reason 비문자 400"; FIELD-03-07 "reason 없이 400·SA 계정 내 역할 403"; MASTER-01-22 "cancel 후 `?selectable=true` 제외·기본 목록 유지"; AUTH-15-01 "business_type 누락·FARM_STARTUP_PREP 400, 이미 정식 409".
3. 결함 수정(결정 후): QA-D-022·023·024·025·026, QA-D-021 권고(인라인 권한에도 `permission_code` 속성 부여), QA-D-027.
4. `@trace` 누락 FR: W1 대상 39 FR 전부 보유(누락 0). AUTH-04는 BE `@trace` 없음(W3 FR, 후속).
5. DDL/ADR 참고: 동의 철회자·사유를 `audit_log`에서 조회하는 구현(RESULT-WO-108 §5-2)은 영구 보존이 필요하면 `consent_log` 열 보강 검토(설계 담당).
**frontend-developer**: WO-111 착수 전 — PASSWORD_CHANGE_REQUIRED 403 처리·변경 후 재로그인(204 후 모든 refresh 폐기), 가입 `send → verify → signup` 순서와 오류 코드(429 RATE_LIMITED, 400 field `code`, 422 phone_not_verified, 409 duplicate_*), QA-D-023 수정 시 `signup_token` 추가 가능성, 26-09의 사용자 ID 중복 확인 엔드포인트 부재(명세 공백). WO-112/117은 QA-D-022(임시 비밀번호 UI 노출 조건)·QA-D-024(초대 역할 선택지 제한) 결정 반영. WO-113: 현장 작업자(FW)는 CODE_MASTER_VIEW는 있으나 DATA_SOURCE_VIEW는 없음(SCR-MASTER-04 진입 403). WO-114: `GET /fields/{id}` 단건 없음, 면적·토양·관개 수정 경로 없음, 필지 배정은 작형 단위. 각 FE WO는 위 PD-17 보류 화면 확정을 먼저 받을 것.
**메인 세션**: PD-17 재지정 스크립트 실행 승인, DEFECTS 결정 항목의 PD 등록, 운영 DDL(19·21·22·23·20) 적용은 Gate 5 유지.

**프런트 WO(111~117) 시작 전 걸림돌**: (1) QA-D-022·024 결정(계정·초대 화면 UX에 직결), (2) literal 테스트 4개 재작성(해소 전 AUTH-11·26·27이 Blocked), (3) PD-17 적용 및 보류 4개 FR의 대상 화면 확정, (4) 26-09 중복 확인 엔드포인트 결정, (5) DDL 22·23 운영 미적용이라 실백엔드 E2E는 임시 스키마 기준(Gate 5 재확인).

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션이 수행(PD-05). FR-MENU-01만 W0 커밋 `330b80b`로 Evidence 기록 → Overall **Done**(164 FR 중 유일). JUnit: `reports/junit-qa116-first.xml`, `reports/junit-fe-unit.xml`, `reports/junit-fe-e2e.xml`.

## ⑧ 남은 일
backend 테스트 재작성 → AUTH-11·26·27 재통과 확인(qa), 결함 결정·수정 후 qa 재검증, PD-17 적용, W1 FE 완료 후 WO-119(게이트)에서 FE 케이스·Overall 갱신. 이 WO에서 하지 않은 것: 부하·타이밍 실측, 실제 SMS·프록시 환경, 실백엔드 E2E 재실행, 운영 public 직접 질의.
