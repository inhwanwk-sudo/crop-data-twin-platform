# QA-WO-116 — W1 백엔드 독립 검증·케이스 정정 (2026-11-19)

## 판정
**조건부 PASS(BE 구현) / 케이스 정정 40건 완료 / 보안 결함 6건 신규(High 1, Medium 3, Low 2)**. W1 BE 275 케이스(WO-101~108) 중 **271 통과, 4 실패**(모두 케이스↔명세 모순으로 구현자가 의도적으로 실패로 둔 `*_literal_case_text` 테스트 16건=TC-FR-AUTH-26-03, 27-05, 11-05, 11-06). 구현자 RESULT의 통과 주장은 재실행과 일치했다(차이 없음, 구현자 합계 1487 통과·16 실패 = 내 재실행 1507 통과·20 실패에서 tests/qa 24건(통과 20, 실패 4)을 뺀 값). 진짜 결함으로 분류된 테스트 실패는 없다. 단 코드 리뷰·재현으로 **QA-D-022(타 농가 계정 탈취, High)** 등 신규 결함을 찾았다(`DEFECTS.md` QA-D-021~030). 프런트 W1 WO 중 계정 화면(WO-111·112·117)은 QA-D-022·024 결정 후 시작을 권고한다.

## 직접 실행한 명령과 최초 실행 결과 (재시도 없음)
- `python -m pytest tests/backend/unit tests/backend/integration tests/backend/db tests/qa -p no:cacheprovider --junitxml=reports/junit-qa116-first.xml -q` → **1507 passed, 20 failed, 0 skipped, 0 xfail (1056.84 s)**. 시작 전 상태: 구현자 자기 보고 JUnit이 `reports/`에 있었으나 이 실행의 결과와 섞이지 않도록 실행이 끝난 뒤 `reports/archive-selfreports/selfreport-*.xml`로 옮겨 trace 판정에서 제외(삭제 아님; 이 도구의 병합 규칙 문제는 QA-D-028).
- `python -m ruff check backend tests` → All checks passed. `python -m mypy backend/app` → Success: no issues found in 100 source files.
- 프런트 증거 재생성(FR-MENU-01 Evidence용): `npx vitest run` → 101 passed / `npx playwright test` → 77 passed, 1 skipped(모바일 전용 44px, W0와 동일) → `reports/junit-fe-unit.xml`·`junit-fe-e2e.xml` 갱신.
- 임시 스키마 정리: `python -m app.db.sweep` → orphan test_* schemas: 0. public 불변: tests/backend/db의 마이그레이션 적용 전후 public 카탈로그 지문(`PUBLIC_FINGERPRINT_SQL`) 동일 단언이 통과(45건). **qa가 public에 직접 질의한 적은 없다**(시도한 임시 질의는 권한 분류기가 거부해 실행하지 않았다).

## 20건 실패 분류 (최초 실행)
| 분류 | 건수 | 테스트 | 원인·처리 |
|---|---|---|---|
| 케이스 모순 | 16 | `test_signup_by_a_logged_in_role_is_403_literal_case_text` ×7(26-03), `test_send_by_a_logged_in_role_is_403_literal_case_text` ×7(27-05), `test_decline_without_reason_is_400_literal_case_text`(11-05), `test_decline_audit_requires_reason_literal_case_text`(11-06) | 공개 API에 7역할 403 / decline reason 선택(ADR-0071). **케이스를 정정·재정의함(아래)**. 테스트(literal)는 정정된 케이스 기준으로 backend가 재작성(요청 사항 §backend) |
| 하네스 한계 | 4 | `tests/qa/test_permission_matrix.py::test_every_guarded_route_allows_exactly_the_seeded_roles`, `…::test_farm_outsider_is_refused_on_every_guarded_route`, `tests/qa/test_route_lint.py::test_no_lint_violation_on_registered_routes`, `…::test_every_write_route_answers_an_unauthenticated_call_with_the_standard_error` | `{id}`를 임의 UUID로 치환(농가·필지 경로 구조적 실패), 공개·본인 전용·인라인 권한 라우트 9개가 R3 허용 목록에 없음, 공개 라우트에 무토큰 401을 기대. **qa가 갱신(아래)** |
| 진짜 결함 | 0 | — | 실패 테스트 중 없음. 리뷰·재현으로 찾은 결함은 DEFECTS QA-D-022~030 |

## 리뷰 결과 요약 (보안 중심, 상세·재현은 DEFECTS)
- **통과(결함 없음)**: SQL은 전부 바인딩 파라미터이고 동적 SET은 pydantic 모델 키(extra=forbid)에서만 유래; 응답·로그에 평문 OTP·번호·비밀번호 없음(OTP는 키 해시, 로그 마스킹, 임시 비밀번호는 `no-store` 1회 응답); 로그인·OTP 계정 열거 완화(동일 문구·더미 해시 검증, OTP 실패는 동일 400); 비밀번호 변경 강제는 `current_user` 의존성 전체에 적용되어 우회 경로 없음(예외는 `/auth/me`·`/auth/password/change` 둘뿐, 라우트 린터가 모든 보호 라우트를 열거); 초대 만료·본인 수락(확인된 번호 일치) 서버 판정, 만료 시 EXPIRED 기록 후 409; 역할 부여는 body 농가와 게이트 농가 일치 검사, SYS_ADMIN 역할은 SYS_ADMIN만 부여·회수, 대표자·마지막 소유자 회수 409; 필지·구획·계약·배정은 `field_param`으로 객체의 농가를 판정(IDOR 재현 불가, 아래 새 테스트); 자격검증 식별자는 저장 전 마스킹·승인 요청자≠승인자; 물리 삭제 라우트 0(R1); 필지코드 채번은 계정 행 `FOR UPDATE` 직렬화(구현자 동시 8건 테스트 통과).
- **신규 결함**: QA-D-022(High) 타 농가 계정 탈취, QA-D-023 번호 선점, QA-D-024 초대 경유 권한 상승, QA-D-025 OTP 발송 IP 제한 부재, QA-D-026 변경 후 access token 잔존, QA-D-027 가입 감사 미기록, QA-D-021 인라인 권한 가시성, QA-D-028 도구·CSV, QA-D-029·030 Info.
- **확인 못 한 것**: 실제 SMS 어댑터·프록시 뒤 IP 규칙·부하·타이밍 실측, 동의 기록의 DB 수준 불변(트리거 없음, 앱 규칙만 — TC-DB-05 정의와 동일), 실백엔드 E2E(`tests/frontend/e2e-real`)는 이번에 재실행하지 않음.

## 케이스 정정 (PD-07/PD-17/ADR-0155 §2, 자동 승인) — `docs/traceability/test_cases.csv` 해당 **40행만** 수정
수정 방식: 사유를 Spec_Ref 끝에 `[정정|재정의 2026-11-19, 근거]`로 추가, Status는 `Corrected(...)`/`Redefined(...)`, 전체 원문은 아래 부록에 보존. `gen_test_cases.py --force` 미사용, DDL·명세·PRD·DECISIONS 수정 없음, CRLF·BOM 유지. 케이스 수 변동 0(1,570 유지), 약화 방향 삭제 없음(PATCH 단계①을 "생략은 오류 아님"으로 바꾸면서 명시적 null 400을 추가해 강화, 공개 API 케이스는 "역할로 우회 불가·계정 미생성" 단언을 추가).
| 묶음 | 건수 | 케이스 | 정정 내용 |
|---|---|---|---|
| 공개 API 재정의 | 2 | AUTH-26-03, AUTH-27-05 | 7역할 403 → 로그인 상태와 무관하게 2xx(공개), 가입은 membership·역할 0·SYS_ADMIN 불가, OTP는 역할로 제한 우회 불가(429) |
| 거부 역할 목록 정정 | 6 | AUTH-28-03, 29-02, 14-02, 23-03, 07-07, 09-05 | 시드·명세·PD-26/PD-31에 맞춰 허용(FO·SA·AM)과 거부를 바로잡음 |
| 입력 명세 보강 | 1 | AUTH-15-01 | 전환 본문에 `business_type`(정식 4종) 명시 |
| 거절·동의 reason 선택 | 5 | AUTH-11-05, 11-06, CONSENT-02-04, 03-04, 04-03 | reason 선택(ADR-0071·API §14.1), 형식 위반(빈 문자열·비문자)만 400, audit 전후값은 항상 1건 |
| 기준정보 | 21 | MASTER-01-01·05·06·10·12·19·22, 02-01·05·10, 03-01·04·08, 04-03, 05-02, 06-03, 07-03·08, 09-01·12·15 | ADR-0166·0167 반영(GET은 CODE_MASTER_VIEW 7역할, 데이터소스 조회는 DATA_SOURCE_VIEW 6역할·FW 제외, PATCH 부분 수정, 작물 비활성은 `POST /crops/{id}/cancel`, 시드 4작물은 재등록 400) |
| 필지 | 5 | FIELD-02-02, 03-02, 04-03(단계①), 03-07, 05-06 | PATCH 부분 수정, SA 소유자 변경은 시드상 403, 필지코드는 서버 채번(본문 field_code 400) |
| 합계 | **40** | | |
- TC-FR-AUTH-16-04(IT)·TC-DB-01(IT): 이전 정정이 만든 열 밀림(따옴표 없는 쉼표)만 복원, 내용 변경 없음.
- 정정 후 `python scripts/trace_check.py --write` → `trace_render.py` → `trace_render.py --check` 일치(테스트케이스정의서 뷰 포함 재생성).

## tests/qa 하네스 갱신 (qa 소유 경로)
- `route_lint.py`: `NO_PERMISSION_ROUTES`에 9건(공개 4: signup, otp/send, otp/verify, otp-provider-notice / 본인 전용 3: password/change, invitations accept·decline / 인라인 권한 2: password-reset, GET /users) 사유와 함께 추가, `PUBLIC_ROUTES`(무토큰 허용 8개 정확 목록)와 `SEED_SUPPLEMENT`(DDL 23: FIELD_WORKER×CODE_MASTER_VIEW 1행) 신설.
- `test_route_lint.py`: 무토큰 쓰기 라우트 401 검사에서 공개 라우트 제외 + 신규 `test_public_routes_exist_and_need_no_token_while_every_other_route_needs_one`(공개 목록 밖 모든 라우트는 무토큰 401, 공개 목록은 401 아님 — 새 라우트가 인증을 빠뜨리면 실패).
- `test_permission_matrix.py`: 임의 UUID 치환을 폐기하고 `World`(실제 농가·역할별 구성원·필지·구획·계약·배정·초대·검증·역할 행·마스터 행)로 경로 파라미터를 해석(미등록 파라미터명은 실패해 다음 웨이브가 해석기를 추가하게 함). 기대 = DDL 18 시드 + 정확히 1행 보충(FW×CODE_MASTER_VIEW) − READ_ONLY 쓰기(CO×ACCOUNT_CREATE). 신규: DB 부여 = 시드+보충(190행) 고정, 타 농가 소유자 403(농가 비종속 `POST /farm-businesses`만 예외), **교차 농가 IDOR**(타 농가 객체 id를 자기 농가 쿼리로 호출해도 2xx·5xx 없음, 대상 라우트 ≥15 확인), FW ASSIGNED_FIELDS(미배정 필지 403, 타 농가 FO 겸직도 403 — QA-D-005 회귀), 인라인 권한 2라우트. 음성 대조 2건 수행: 보충 행을 비우면 FW×CODE_MASTER_VIEW 8개 이상 위반으로 실패, 정당한 소유자가 같은 IDOR 호출을 하면 탐지기가 2xx를 잡음.
- 결과: `python -m pytest tests/qa` → 29 passed(최초 실행 후 갱신분 1회 실행, 13.5 s), `ruff` 통과. QA-D-019(domain_code 6건)는 현행 고정 유지.

## 매트릭스·Evidence
- FR-MENU-01: Evidence = 커밋 `330b80b`(+ 재실행 증거 경로)를 `matrix.csv`에 기록 → BE 12·FE 3 전부 통과, `trace_check --write` 결과 **Overall = Done(164 FR 중 유일)**. FR-AUTH-13·16·18은 FE 케이스 미작성이라 제외(In Progress 유지).
- W1 FR BE_Status 자동 계산: AUTH/MASTER/FIELD/CONSENT 48 FR 중 39 Done(= W1 FR 39건 전부 @trace 보유), 9건(AUTH-03·04·05·12·19·20·21·22·25)은 W1 WO 대상이 아닌 횡단·후속 FR이라 Not Started 유지. Test_Status: AUTH-11·26·27 **Failing**(정정된 케이스를 아직 따르지 않은 literal 테스트 때문, backend 재작성 후 해소), 나머지 W1 FR은 FE 케이스 미작성으로 Not Written.
- Overall 분포: Done 1, In Progress 37, Blocked 3(AUTH-11·26·27), Not Started 120, N/A 3.

## PD-17 SCREEN 골격 케이스 재지정 — **준비 완료, 미적용(실행 보류)**
WO-116 본문 3항(PD-17)은 W1 FE FR의 SCREEN 골격 케이스가 폐지 화면(SCR-ACCOUNT-02, ADR-0117)·부적합 화면(예: 마감 FR이 계정 화면)을 가리키는 것을 화면설계명세서 Core v1.33의 실제 화면으로 재지정하라고 한다. 규칙 기반 스크립트와 드라이런 결과는 준비했으나, 이번 호출의 요청 목록(1~6)에 이 작업이 없어 `test_cases.csv`를 추가로 35행 더 고치는 실행이 권한 검사에서 **거부**되어 적용하지 않았다(코드로 우회하지 않음). 메인 세션이 승인하면 아래 한 줄로 적용된다(적용 후 `trace_check --write` → `trace_render` → `--check`).
- 스크립트: `docs/orchestration/results/QA-WO-116-pd17-retarget.py`(`--dry`로 미리보기, 인자 없이 실행하면 해당 35행만 수정하고 원문을 `retarget_log.md`로 남김. 케이스 수·Expected 불변, Title·Spec_Ref·Status만 변경, Status `Redefined(PD-17; 대상 화면 재지정)`).
- 재지정 기준: 화면설계명세서 Core v1.33 §1 화면 목록 표의 "관련 FR" 열 + 화면 상세 표의 FR-ID + 화면 본문 Action(FR-AUTH-24 회수는 SCR-ACCOUNT-03). 케이스 수를 줄이지 않고 기대 결과를 바꾸지 않는다. SCR-ACCOUNT-04-M·SCR-NOTIF-M-02 케이스는 만들지 않음(PD-10).
- 보류 9건(화면설계서에 해당 FR의 화면이 없어 기준이 정해지지 않음 — 보수적으로 보고만): TC-FR-AUTH-02-02(E2E), TC-FR-AUTH-03-02(E2E), TC-FR-AUTH-04-02(E2E), TC-FR-AUTH-05-02(E2E), TC-FR-AUTH-12-02(E2E), TC-FR-AUTH-13-07(E2E), TC-FR-AUTH-16-02(E2E), TC-FR-AUTH-19-02(E2E), TC-FR-AUTH-28-04(E2E). 이 중 W1 FE 대상은 AUTH-02(WO-112)·13·16·28(WO-111)이며 **FE 개발자가 WO 착수 시 대상 화면을 설계 담당(또는 메인 세션)에게 확정받아야 한다**(제안: AUTH-13=SCR-COMMON-01, AUTH-16=SCR-AUTHROLE-01, AUTH-02=SCR-AUTHROLE-01, AUTH-28=SCR-ACCOUNT-01(대표자 임시 비밀번호)·SCR-ACCOUNT-06(잠금 해제는 설계서가 조회전용으로 정의 — 공백)). AUTH-03·04·05·12·19는 W3 이후 FR.

드라이런 결과(변경 전 대상 → 변경 후 대상, 35건):

- TC-FR-MASTER-01-20(E2E) ['SCR-MASTER-01', 'SCR-MASTER-02', 'SCR-MASTER-03'] -> ['SCR-MASTER-01', 'SCR-MASTER-03']
- TC-FR-MASTER-02-11(E2E) ['SCR-MASTER-01', 'SCR-MASTER-02', 'SCR-MASTER-03'] -> ['SCR-MASTER-02']
- TC-FR-MASTER-03-05(E2E) ['SCR-MASTER-01', 'SCR-MASTER-02', 'SCR-MASTER-03'] -> ['SCR-MASTER-04']
- TC-FR-MASTER-04-04(E2E) ['SCR-MASTER-01', 'SCR-MASTER-02', 'SCR-MASTER-03'] -> ['SCR-MASTER-01']
- TC-FR-MASTER-05-04(E2E) ['SCR-MASTER-01', 'SCR-MASTER-02', 'SCR-MASTER-03'] -> ['SCR-MASTER-01']
- TC-FR-MASTER-06-04(E2E) ['SCR-MASTER-01', 'SCR-MASTER-02', 'SCR-MASTER-03'] -> ['SCR-MASTER-01']
- TC-FR-MASTER-07-09(E2E) ['SCR-MASTER-01', 'SCR-MASTER-02', 'SCR-MASTER-03'] -> ['SCR-MASTER-01']
- TC-FR-MASTER-08-04(E2E) ['SCR-MASTER-01', 'SCR-MASTER-02', 'SCR-MASTER-03'] -> ['SCR-MASTER-01']
- TC-FR-MASTER-09-13(E2E) ['SCR-MASTER-01', 'SCR-MASTER-02', 'SCR-MASTER-03'] -> ['SCR-MASTER-02']
- TC-FR-MASTER-10-04(E2E) ['SCR-MASTER-01', 'SCR-MASTER-02', 'SCR-MASTER-03'] -> ['SCR-MASTER-01']
- TC-FR-FIELD-01-05(E2E) ['SCR-FIELD-01', 'SCR-FIELD-02'] -> ['SCR-FIELD-01']
- TC-FR-FIELD-02-08(E2E) ['SCR-FIELD-01', 'SCR-FIELD-02'] -> ['SCR-FIELD-01']
- TC-FR-FIELD-03-04(E2E) ['SCR-FIELD-01', 'SCR-FIELD-02'] -> ['SCR-FIELD-01']
- TC-FR-FIELD-04-11(E2E) ['SCR-FIELD-01', 'SCR-FIELD-02'] -> ['SCR-FIELD-02']
- TC-FR-FIELD-05-04(E2E) ['SCR-FIELD-01', 'SCR-FIELD-02'] -> ['SCR-FIELD-01']
- TC-FR-AUTH-01-07(E2E) ['SCR-ACCOUNT-01', 'SCR-ACCOUNT-02', 'SCR-ACCOUNT-03'] -> ['SCR-AUTHROLE-01']
- TC-FR-AUTH-06-05(E2E) ['SCR-ACCOUNT-01', 'SCR-ACCOUNT-02', 'SCR-ACCOUNT-03'] -> ['SCR-ACCOUNT-01']
- TC-FR-AUTH-07-08(E2E) ['SCR-ACCOUNT-01', 'SCR-ACCOUNT-02', 'SCR-ACCOUNT-03'] -> ['SCR-ACCOUNT-01']
- TC-FR-AUTH-08-10(E2E) ['SCR-ACCOUNT-01', 'SCR-ACCOUNT-02', 'SCR-ACCOUNT-03'] -> ['SCR-ACCOUNT-01']
- TC-FR-AUTH-09-06(E2E) ['SCR-ACCOUNT-01', 'SCR-ACCOUNT-02', 'SCR-ACCOUNT-03'] -> ['SCR-ACCOUNT-01']
- TC-FR-AUTH-10-10(E2E) ['SCR-ACCOUNT-01', 'SCR-ACCOUNT-02', 'SCR-ACCOUNT-03'] -> ['SCR-ACCOUNT-01']
- TC-FR-AUTH-11-08(E2E) ['SCR-ACCOUNT-01', 'SCR-ACCOUNT-02', 'SCR-ACCOUNT-03'] -> ['SCR-ACCOUNT-03', 'SCR-ACCOUNT-04']
- TC-FR-AUTH-14-03(E2E) ['SCR-ACCOUNT-01', 'SCR-ACCOUNT-02', 'SCR-ACCOUNT-03'] -> ['SCR-ACCOUNT-01']
- TC-FR-AUTH-15-04(E2E) ['SCR-ACCOUNT-01', 'SCR-ACCOUNT-02', 'SCR-ACCOUNT-03'] -> ['SCR-ACCOUNT-01']
- TC-FR-AUTH-17-10(E2E) ['SCR-ACCOUNT-01', 'SCR-ACCOUNT-02', 'SCR-ACCOUNT-03'] -> ['SCR-ACCOUNT-01']
- TC-FR-AUTH-18-03(E2E) ['SCR-ACCOUNT-01', 'SCR-ACCOUNT-02', 'SCR-ACCOUNT-03'] -> ['SCR-AUTHROLE-01']
- TC-FR-AUTH-20-06(E2E) ['SCR-ACCOUNT-01', 'SCR-ACCOUNT-02', 'SCR-ACCOUNT-03'] -> ['SCR-CLOSE-01']
- TC-FR-AUTH-21-04(E2E) ['SCR-ACCOUNT-01', 'SCR-ACCOUNT-02', 'SCR-ACCOUNT-03'] -> ['SCR-CLOSE-01']
- TC-FR-AUTH-22-14(E2E) ['SCR-ACCOUNT-01', 'SCR-ACCOUNT-02', 'SCR-ACCOUNT-03'] -> ['SCR-CLOSE-02']
- TC-FR-AUTH-23-04(E2E) ['SCR-ACCOUNT-01', 'SCR-ACCOUNT-02', 'SCR-ACCOUNT-03'] -> ['SCR-ACCOUNT-01']
- TC-FR-AUTH-24-05(E2E) ['SCR-ACCOUNT-01', 'SCR-ACCOUNT-02', 'SCR-ACCOUNT-03'] -> ['SCR-ACCOUNT-03']
- TC-FR-AUTH-25-89(E2E) ['SCR-ACCOUNT-01', 'SCR-ACCOUNT-02', 'SCR-ACCOUNT-03'] -> ['SCR-FIELD-01', 'SCR-FIELD-02', 'SCR-PLAN-01', 'SCR-PLAN-02', 'SCR-WORK-01', 'SCR-COST-01', 'SCR-HARV-01', 'SCR-SALE-02']
- TC-FR-AUTH-26-04(E2E) ['SCR-ACCOUNT-01', 'SCR-ACCOUNT-02', 'SCR-ACCOUNT-03'] -> ['SCR-ACCOUNT-05']
- TC-FR-AUTH-27-06(E2E) ['SCR-ACCOUNT-01', 'SCR-ACCOUNT-02', 'SCR-ACCOUNT-03'] -> ['SCR-ACCOUNT-05', 'SCR-MASTER-05']
- TC-FR-AUTH-29-03(E2E) ['SCR-ACCOUNT-01', 'SCR-ACCOUNT-02', 'SCR-ACCOUNT-03'] -> ['SCR-ACCOUNT-06']

---
# 부록 — 정정한 케이스 40건의 변경 전(원문)·변경 후 전체 (test_cases.csv)

원문은 `docs/traceability/test_cases.csv`의 변경 전 상태(2026-11-19 WO-116 시작 시점)이며 아래에 전문을 보존한다. 변경하지 않은 열(TC_ID, Req_ID, Scope, Level, Layer, Type, Gate)은 생략.

## TC-FR-MASTER-01-01(IT)  — Corrected(PD-07/ADR-0166·0167; 조회 허용 역할은 VIEW 보유 7역할)

- Title: (변경 없음)

- **Preconditions** 변경 전: CODE_MASTER_MANAGE 권한(CODE_MASTER_MANAGE) 보유 역할 FO, SA, 필요한 선행 데이터 준비
  - 변경 후: CODE_MASTER_VIEW 권한 보유 역할 FO, FM, FW, SM, AM, CO, SA(ADR-0166·ADR-0167, DDL 18 + DDL 23), 필요한 선행 데이터 준비

- **Steps** 변경 전: GET /crops 를 유효한 값으로 호출 — 본문 예: {crop_code: '테스트', category_detail_id: '<uuid>', name: '테스트'}
  - 변경 후: GET /crops 를 7역할 각각으로 호출(본문 없음 — 원문 본문 예는 등록 POST 용)

- Expected: (변경 없음)

- **Spec_Ref** 변경 전: API명세 Core GET /crops
  - 변경 후: API명세 Core GET /crops · [정정 2026-11-19, PD-07/ADR-0166·ADR-0167; 조회는 CODE_MASTER_VIEW]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07/ADR-0166·0167; 조회 허용 역할은 VIEW 보유 7역할)


## TC-FR-MASTER-01-05(IT)  — Corrected(PD-07/ADR-0166; PATCH 는 부분 수정, 생략은 400 아님)

- Title: (변경 없음)

- Preconditions: (변경 없음)

- **Steps** 변경 전: 정상 본문 {crop_code: '테스트', category_detail_id: '<uuid>', name: '테스트'} 에서 ① 필수 필드를 하나씩 제거(crop_code, category_detail_id, name) ② 형식·범위 위반 값 대입(crop_code='' (빈 문자열); category_detail_id='not-a-uuid'; name='' (빈 문자열))
  - 변경 후: 정상 본문 {crop_code: '테스트', category_detail_id: '<uuid>', name: '테스트'} 에서 ① [부분 수정] 필드를 하나씩 생략(crop_code, category_detail_id, name) ② 형식·범위 위반 값 대입(crop_code='' (빈 문자열); category_detail_id='not-a-uuid'; name='' (빈 문자열)) ③ 각 필드를 명시적 null 로 대입

- **Expected** 변경 전: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
  - 변경 후: ① 필드 생략은 오류가 아니다: 2xx, 생략한 필드 값 불변(모든 필드를 생략한 본문도 변경 없이 2xx). ②③ 형식·범위 위반·명시적 null 은 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음

- **Spec_Ref** 변경 전: API명세 Core PATCH /crops
  - 변경 후: API명세 Core PATCH /crops · [정정 2026-11-19, PD-07/ADR-0166]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07/ADR-0166; PATCH 는 부분 수정, 생략은 400 아님)


## TC-FR-MASTER-01-06(IT)  — Corrected(PD-07/ADR-0166·0167; 조회 허용 역할은 VIEW 보유 7역할)

- Title: (변경 없음)

- **Preconditions** 변경 전: CODE_MASTER_MANAGE 권한(CODE_MASTER_MANAGE) 보유 역할 FO, SA, 필요한 선행 데이터 준비
  - 변경 후: CODE_MASTER_VIEW 권한 보유 역할 FO, FM, FW, SM, AM, CO, SA(ADR-0166·ADR-0167, DDL 18 + DDL 23), 필요한 선행 데이터 준비

- **Steps** 변경 전: GET /work-codes 를 유효한 값으로 호출 — 본문 예: {work_code: '테스트', work_area_detail_id: '<uuid>', growth_stage_detail_id: '<uuid>', work_name: '테스트'}
  - 변경 후: GET /work-codes 를 7역할 각각으로 호출(본문 없음 — 원문 본문 예는 등록 POST 용)

- Expected: (변경 없음)

- **Spec_Ref** 변경 전: API명세 Core GET /work-codes
  - 변경 후: API명세 Core GET /work-codes · [정정 2026-11-19, PD-07/ADR-0166·ADR-0167; 조회는 CODE_MASTER_VIEW]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07/ADR-0166·0167; 조회 허용 역할은 VIEW 보유 7역할)


## TC-FR-MASTER-01-10(IT)  — Corrected(PD-07/ADR-0166; PATCH 는 부분 수정, 생략은 400 아님)

- Title: (변경 없음)

- Preconditions: (변경 없음)

- **Steps** 변경 전: 정상 본문 {work_code: '테스트', work_area_detail_id: '<uuid>', growth_stage_detail_id: '<uuid>', work_name: '테스트'} 에서 ① 필수 필드를 하나씩 제거(work_code, work_area_detail_id, growth_stage_detail_id, work_name) ② 형식·범위 위반 값 대입(work_code='' (빈 문자열); work_area_detail_id='not-a-…
  - 변경 후: 정상 본문 {work_code: '테스트', work_area_detail_id: '<uuid>', growth_stage_detail_id: '<uuid>', work_name: '테스트'} 에서 ① [부분 수정] 필드를 하나씩 생략(work_code, work_area_detail_id, growth_stage_detail_id, work_name) ② 형식·범위 위반 값 대입(work_code='' (빈 문자열); work_area_detail_id='not-a-… ③ 각 필드를 명시적 null 로 대입

- **Expected** 변경 전: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
  - 변경 후: ① 필드 생략은 오류가 아니다: 2xx, 생략한 필드 값 불변(모든 필드를 생략한 본문도 변경 없이 2xx). ②③ 형식·범위 위반·명시적 null 은 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음

- **Spec_Ref** 변경 전: API명세 Core PATCH /work-codes
  - 변경 후: API명세 Core PATCH /work-codes · [정정 2026-11-19, PD-07/ADR-0166]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07/ADR-0166; PATCH 는 부분 수정, 생략은 400 아님)


## TC-FR-MASTER-01-12(IT)  — Corrected(PD-07/ADR-0166; PATCH 는 부분 수정, 생략은 400 아님)

- Title: (변경 없음)

- Preconditions: (변경 없음)

- **Steps** 변경 전: 정상 본문 {detail_name: '테스트', review_status: '테스트', is_active: '테스트'} 에서 ① 필수 필드를 하나씩 제거(detail_name, review_status, is_active) ② 형식·범위 위반 값 대입(detail_name='' (빈 문자열); review_status='' (빈 문자열); is_active='' (빈 문자열))
  - 변경 후: 정상 본문 {detail_name: '테스트', review_status: '테스트', is_active: '테스트'} 에서 ① [부분 수정] 필드를 하나씩 생략(detail_name, review_status, is_active) ② 형식·범위 위반 값 대입(detail_name='' (빈 문자열); review_status='' (빈 문자열); is_active='' (빈 문자열)) ③ 각 필드를 명시적 null 로 대입

- **Expected** 변경 전: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
  - 변경 후: ① 필드 생략은 오류가 아니다: 2xx, 생략한 필드 값 불변(모든 필드를 생략한 본문도 변경 없이 2xx). ②③ 형식·범위 위반·명시적 null 은 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음

- **Spec_Ref** 변경 전: API명세 Core PATCH /code-details/{id}
  - 변경 후: API명세 Core PATCH /code-details/{id} · [정정 2026-11-19, PD-07/ADR-0166]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07/ADR-0166; PATCH 는 부분 수정, 생략은 400 아님)


## TC-FR-MASTER-01-19(IT)  — Corrected(PD-07/ADR-0166·0167; 조회는 7역할 허용, 거부는 소속 없는 사용자·변경 API)

- Title: (변경 없음)

- **Preconditions** 변경 전: 허용 역할 FO, SA / 거부 역할 FM, FW, SM, AM, CO
  - 변경 후: 조회 허용 FO, FM, FW, SM, AM, CO, SA(CODE_MASTER_VIEW) / 조회 거부 농가 소속이 없는 일반 사용자 / 변경(POST·PATCH·cancel) 허용 FO, SA(CODE_MASTER_MANAGE), 거부 FM, FW, SM, AM, CO

- **Steps** 변경 전: 거부 역할과 다른 농가 소속 사용자로 호출
  - 변경 후: 소속 없는 일반 사용자·비로그인으로 GET /crops 호출 / FM, FW, SM, AM, CO 로 같은 자원의 변경 API 호출

- **Expected** 변경 전: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
  - 변경 후: GET: 소속 없는 일반 사용자 403 PERMISSION_DENIED, 비로그인 401, 7역할 200. 변경 API: 거부 5역할 403 PERMISSION_DENIED, 데이터 변경 없음

- **Spec_Ref** 변경 전: Permission매핑표 v1.11 · NFR-20
  - 변경 후: Permission매핑표 v1.11 · NFR-20 · [정정 2026-11-19, PD-07/ADR-0166·ADR-0167; 조회는 전 역할 CODE_MASTER_VIEW, 변경은 CODE_MASTER_MANAGE(FO·SA)]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07/ADR-0166·0167; 조회는 7역할 허용, 거부는 소속 없는 사용자·변경 API)


## TC-FR-MASTER-01-22(IT)  — Corrected(PD-07/ADR-0166; 비활성은 cancel 엔드포인트)

- Title: (변경 없음)

- Preconditions: (변경 없음)

- **Steps** 변경 전: SYS_ADMIN: POST /crops {crop_code:'RICE'} → PATCH /crops/{id} {name 수정} → 비활성화(is_active=false)
  - 변경 후: SYS_ADMIN: POST /crops {crop_code:'<시드에 없는 신규 코드>'} → PATCH /crops/{id} {name 수정} → POST /crops/{id}/cancel {reason}(PATCH 본문의 is_active 는 400)

- **Expected** 변경 전: 각각 2xx. 비활성화 후 신규 작작형 선택 목록에서 제외, 기존 데이터는 그대로 조회
  - 변경 후: 각각 2xx(등록 201). 비활성화 후 선택 목록(?selectable=true)에서 제외, 기본 목록·단건 조회에는 기존 데이터 그대로, 사유·감사 기록, 물리 삭제 없음

- **Spec_Ref** 변경 전: PRD v1.23 FR-MASTER-01
  - 변경 후: PRD v1.23 FR-MASTER-01 · [정정 2026-11-19, PD-07/ADR-0166 결정(작물 비활성은 POST /crops/{id}/cancel), crop_master 에 is_active 없음]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07/ADR-0166; 비활성은 cancel 엔드포인트)


## TC-FR-MASTER-02-01(IT)  — Corrected(PD-07/ADR-0166·0167; 조회 허용 역할은 VIEW 보유 7역할)

- Title: (변경 없음)

- **Preconditions** 변경 전: CODE_MASTER_MANAGE 권한(CODE_MASTER_MANAGE) 보유 역할 FO, SA, 필요한 선행 데이터 준비
  - 변경 후: CODE_MASTER_VIEW 권한 보유 역할 FO, FM, FW, SM, AM, CO, SA(ADR-0166·ADR-0167, DDL 18 + DDL 23), 필요한 선행 데이터 준비

- **Steps** 변경 전: GET /crops/{crop_id}/varieties 를 유효한 값으로 호출 — 본문 예: {variety_code: '테스트', confidence_level: '테스트', review_status: '테스트', attributes: '테스트'}
  - 변경 후: GET /crops/{crop_id}/varieties 를 7역할 각각으로 호출(본문 없음 — 원문 본문 예는 등록 POST 용)

- Expected: (변경 없음)

- **Spec_Ref** 변경 전: API명세 Core GET /crops/{crop_id}/varieties
  - 변경 후: API명세 Core GET /crops/{crop_id}/varieties · [정정 2026-11-19, PD-07/ADR-0166·ADR-0167; 조회는 CODE_MASTER_VIEW]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07/ADR-0166·0167; 조회 허용 역할은 VIEW 보유 7역할)


## TC-FR-MASTER-02-05(IT)  — Corrected(PD-07/ADR-0166; PATCH 는 부분 수정, 생략은 400 아님)

- **Title** 변경 전: PATCH /crops/{crop_id}/varieties — 필수·형식 위반은 400
  - 변경 후: PATCH /varieties/{id} — 필수·형식 위반은 400

- Preconditions: (변경 없음)

- **Steps** 변경 전: 정상 본문 {variety_code: '테스트', confidence_level: '테스트', review_status: '테스트', attributes: '테스트'} 에서 ① 필수 필드를 하나씩 제거(variety_code, confidence_level, review_status, attributes) ② 형식·범위 위반 값 대입(variety_code='' (빈 문자열); confidence_level='' (빈 문자열); review_status='' …
  - 변경 후: 정상 본문 {variety_code: '테스트', confidence_level: '테스트', review_status: '테스트', attributes: '테스트'} 에서 ① [부분 수정] 필드를 하나씩 생략(variety_code, confidence_level, review_status, attributes) ② 형식·범위 위반 값 대입(variety_code='' (빈 문자열); confidence_level='' (빈 문자열); review_status='' … ③ 각 필드를 명시적 null 로 대입

- **Expected** 변경 전: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
  - 변경 후: ① 필드 생략은 오류가 아니다: 2xx, 생략한 필드 값 불변(모든 필드를 생략한 본문도 변경 없이 2xx). ②③ 형식·범위 위반·명시적 null 은 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음

- **Spec_Ref** 변경 전: API명세 Core PATCH /crops/{crop_id}/varieties
  - 변경 후: API명세 Core PATCH /crops/{crop_id}/varieties · [정정 2026-11-19, PD-07/ADR-0166; 명세 PATCH /varieties/{id}]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07/ADR-0166; PATCH 는 부분 수정, 생략은 400 아님)


## TC-FR-MASTER-02-10(IT)  — Corrected(PD-07/ADR-0166·0167; 조회는 7역할 허용, 거부는 소속 없는 사용자·변경 API)

- Title: (변경 없음)

- **Preconditions** 변경 전: 허용 역할 FO, SA / 거부 역할 FM, FW, SM, AM, CO
  - 변경 후: 조회 허용 FO, FM, FW, SM, AM, CO, SA(CODE_MASTER_VIEW) / 조회 거부 농가 소속이 없는 일반 사용자 / 변경(POST·PATCH·cancel) 허용 FO, SA(CODE_MASTER_MANAGE), 거부 FM, FW, SM, AM, CO

- **Steps** 변경 전: 거부 역할과 다른 농가 소속 사용자로 호출
  - 변경 후: 소속 없는 일반 사용자·비로그인으로 GET /crops/{crop_id}/varieties 호출 / FM, FW, SM, AM, CO 로 같은 자원의 변경 API 호출

- **Expected** 변경 전: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
  - 변경 후: GET: 소속 없는 일반 사용자 403 PERMISSION_DENIED, 비로그인 401, 7역할 200. 변경 API: 거부 5역할 403 PERMISSION_DENIED, 데이터 변경 없음

- **Spec_Ref** 변경 전: Permission매핑표 v1.11 · NFR-20
  - 변경 후: Permission매핑표 v1.11 · NFR-20 · [정정 2026-11-19, PD-07/ADR-0166·ADR-0167; 조회는 전 역할 CODE_MASTER_VIEW, 변경은 CODE_MASTER_MANAGE(FO·SA)]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07/ADR-0166·0167; 조회는 7역할 허용, 거부는 소속 없는 사용자·변경 API)


## TC-FR-MASTER-03-01(IT)  — Corrected(PD-07/ADR-0167; 조회 허용은 VIEW 보유 6역할)

- Title: (변경 없음)

- **Preconditions** 변경 전: DATA_SOURCE_MANAGE 권한(DATA_SOURCE_MANAGE) 보유 역할 FO, SA, 필요한 선행 데이터 준비
  - 변경 후: DATA_SOURCE_VIEW 권한 보유 역할 FO, FM, SM, AM, CO, SA(FIELD_WORKER 제외), 필요한 선행 데이터 준비

- Steps: (변경 없음)

- Expected: (변경 없음)

- **Spec_Ref** 변경 전: API명세 Core GET /data-sources
  - 변경 후: API명세 Core GET /data-sources · [정정 2026-11-19, PD-07/ADR-0167; 조회는 DATA_SOURCE_VIEW(DDL 18: FO·FM·SM·AM·CO·SA, FW 제외)]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07/ADR-0167; 조회 허용은 VIEW 보유 6역할)


## TC-FR-MASTER-03-04(IT)  — Corrected(PD-07/ADR-0167; 조회 허용 6역할, 등록은 FO·SA)

- Title: (변경 없음)

- **Preconditions** 변경 전: 허용 역할 FO, SA / 거부 역할 FM, FW, SM, AM, CO
  - 변경 후: 조회 허용 FO, FM, SM, AM, CO, SA(DATA_SOURCE_VIEW) / 조회 거부 FW, 소속 없는 일반 사용자 / 등록 허용 FO, SA(DATA_SOURCE_MANAGE), 거부 FM, SM, AM, CO, FW

- **Steps** 변경 전: 거부 역할과 다른 농가 소속 사용자로 호출
  - 변경 후: FW·소속 없는 일반 사용자·비로그인으로 GET /data-sources 호출 / FM, SM, AM, CO, FW 로 POST /data-sources 호출

- **Expected** 변경 전: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
  - 변경 후: GET: FW·소속 없는 사용자 403 PERMISSION_DENIED, 비로그인 401. POST: 거부 5역할 403, 데이터 변경 없음

- **Spec_Ref** 변경 전: Permission매핑표 v1.11 · NFR-20
  - 변경 후: Permission매핑표 v1.11 · NFR-20 · [정정 2026-11-19, PD-07/ADR-0167; 조회 DATA_SOURCE_VIEW, 등록 DATA_SOURCE_MANAGE(FO·SA)]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07/ADR-0167; 조회 허용 6역할, 등록은 FO·SA)


## TC-FR-MASTER-03-08(IT)  — Corrected(PD-07/ADR-0167; FW GET 은 403)

- Title: (변경 없음)

- Preconditions: (변경 없음)

- **Steps** 변경 전: FIELD_WORKER 로 POST / GET
  - 변경 후: FIELD_WORKER 로 POST / GET, DATA_SOURCE_VIEW 보유 FM 으로 POST / GET

- **Expected** 변경 전: POST 403, GET 200
  - 변경 후: FIELD_WORKER: POST 403, GET 403(DATA_SOURCE_VIEW 미부여). FM: POST 403, GET 200

- **Spec_Ref** 변경 전: PRD v1.23 FR-MASTER-03
  - 변경 후: PRD v1.23 FR-MASTER-03 · [정정 2026-11-19, PD-07/ADR-0167; FIELD_WORKER 에 DATA_SOURCE_VIEW 미부여(DDL 18·23)]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07/ADR-0167; FW GET 은 403)


## TC-FR-MASTER-04-03(IT)  — Corrected(PD-07/ADR-0167; FW 도 허용)

- Title: (변경 없음)

- **Preconditions** 변경 전: 허용 역할 FO, FM, SM, AM, CO, SA / 거부 역할 FW
  - 변경 후: 조회 허용 FO, FM, FW, SM, AM, CO, SA(CODE_MASTER_VIEW) / 조회 거부 농가 소속이 없는 일반 사용자

- **Steps** 변경 전: 거부 역할과 다른 농가 소속 사용자로 호출
  - 변경 후: 소속 없는 일반 사용자·비로그인으로 GET /code-details/{id}/history 호출 / 7역할로 호출

- **Expected** 변경 전: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
  - 변경 후: 소속 없는 일반 사용자 403 PERMISSION_DENIED, 비로그인 401, 7역할 200(감사 이력 오래된 순), 없는 id 404, 데이터 변경 없음

- **Spec_Ref** 변경 전: Permission매핑표 v1.11 · NFR-20
  - 변경 후: Permission매핑표 v1.11 · NFR-20 · [정정 2026-11-19, PD-07/ADR-0166·ADR-0167; 이력 조회는 CODE_MASTER_VIEW(FW 포함)]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07/ADR-0167; FW 도 허용)


## TC-FR-MASTER-05-02(IT)  — Corrected(PD-07/ADR-0166; PATCH 는 부분 수정, 생략은 400 아님)

- Title: (변경 없음)

- Preconditions: (변경 없음)

- **Steps** 변경 전: 정상 본문 {detail_name: '테스트', review_status: '테스트', is_active: '테스트'} 에서 ① 필수 필드를 하나씩 제거(detail_name, review_status, is_active) ② 형식·범위 위반 값 대입(detail_name='' (빈 문자열); review_status='' (빈 문자열); is_active='' (빈 문자열))
  - 변경 후: 정상 본문 {detail_name: '테스트', review_status: '테스트', is_active: '테스트'} 에서 ① [부분 수정] 필드를 하나씩 생략(detail_name, review_status, is_active) ② 형식·범위 위반 값 대입(detail_name='' (빈 문자열); review_status='' (빈 문자열); is_active='' (빈 문자열)) ③ 각 필드를 명시적 null 로 대입

- **Expected** 변경 전: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
  - 변경 후: ① 필드 생략은 오류가 아니다: 2xx, 생략한 필드 값 불변(모든 필드를 생략한 본문도 변경 없이 2xx). ②③ 형식·범위 위반·명시적 null 은 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음

- **Spec_Ref** 변경 전: API명세 Core PATCH /code-details/{id}
  - 변경 후: API명세 Core PATCH /code-details/{id} · [정정 2026-11-19, PD-07/ADR-0166]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07/ADR-0166; PATCH 는 부분 수정, 생략은 400 아님)


## TC-FR-MASTER-06-03(IT)  — Corrected(PD-07/ADR-0166·0167; 조회는 7역할 허용, 거부는 소속 없는 사용자·변경 API)

- Title: (변경 없음)

- **Preconditions** 변경 전: 허용 역할 FO, FM, SM, AM, CO, SA / 거부 역할 FW
  - 변경 후: 조회 허용 FO, FM, FW, SM, AM, CO, SA(CODE_MASTER_VIEW) / 조회 거부 농가 소속이 없는 일반 사용자 / 변경(POST·PATCH·cancel) 허용 FO, SA(CODE_MASTER_MANAGE), 거부 FM, FW, SM, AM, CO

- **Steps** 변경 전: 거부 역할과 다른 농가 소속 사용자로 호출
  - 변경 후: 소속 없는 일반 사용자·비로그인으로 GET /code-categories 호출 / FM, FW, SM, AM, CO 로 같은 자원의 변경 API 호출

- **Expected** 변경 전: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
  - 변경 후: GET: 소속 없는 일반 사용자 403 PERMISSION_DENIED, 비로그인 401, 7역할 200. 변경 API: 거부 5역할 403 PERMISSION_DENIED, 데이터 변경 없음

- **Spec_Ref** 변경 전: Permission매핑표 v1.11 · NFR-20
  - 변경 후: Permission매핑표 v1.11 · NFR-20 · [정정 2026-11-19, PD-07/ADR-0166·ADR-0167; 조회는 전 역할 CODE_MASTER_VIEW, 변경은 CODE_MASTER_MANAGE(FO·SA)]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07/ADR-0166·0167; 조회는 7역할 허용, 거부는 소속 없는 사용자·변경 API)


## TC-FR-MASTER-07-03(IT)  — Corrected(PD-07/ADR-0166; PATCH 는 부분 수정, 생략은 400 아님)

- Title: (변경 없음)

- Preconditions: (변경 없음)

- **Steps** 변경 전: 정상 본문 {category_name: '테스트'} 에서 ① 필수 필드를 하나씩 제거(category_name) ② 형식·범위 위반 값 대입(category_name='' (빈 문자열))
  - 변경 후: 정상 본문 {category_name: '테스트'} 에서 ① [부분 수정] 필드를 하나씩 생략(category_name) ② 형식·범위 위반 값 대입(category_name='' (빈 문자열)) ③ 각 필드를 명시적 null 로 대입

- **Expected** 변경 전: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
  - 변경 후: ① 필드 생략은 오류가 아니다: 2xx, 생략한 필드 값 불변(모든 필드를 생략한 본문도 변경 없이 2xx). ②③ 형식·범위 위반·명시적 null 은 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음

- **Spec_Ref** 변경 전: API명세 Core PATCH /code-categories/{id}
  - 변경 후: API명세 Core PATCH /code-categories/{id} · [정정 2026-11-19, PD-07/ADR-0166]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07/ADR-0166; PATCH 는 부분 수정, 생략은 400 아님)


## TC-FR-MASTER-07-08(IT)  — Corrected(PD-07/ADR-0166·0167; 조회는 7역할 허용, 거부는 소속 없는 사용자·변경 API)

- Title: (변경 없음)

- **Preconditions** 변경 전: 허용 역할 FO, FM, SM, AM, CO, SA / 거부 역할 FW
  - 변경 후: 조회 허용 FO, FM, FW, SM, AM, CO, SA(CODE_MASTER_VIEW) / 조회 거부 농가 소속이 없는 일반 사용자 / 변경(POST·PATCH·cancel) 허용 FO, SA(CODE_MASTER_MANAGE), 거부 FM, FW, SM, AM, CO

- **Steps** 변경 전: 거부 역할과 다른 농가 소속 사용자로 호출
  - 변경 후: 소속 없는 일반 사용자·비로그인으로 GET /code-categories 호출 / FM, FW, SM, AM, CO 로 같은 자원의 변경 API 호출

- **Expected** 변경 전: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
  - 변경 후: GET: 소속 없는 일반 사용자 403 PERMISSION_DENIED, 비로그인 401, 7역할 200. 변경 API: 거부 5역할 403 PERMISSION_DENIED, 데이터 변경 없음

- **Spec_Ref** 변경 전: Permission매핑표 v1.11 · NFR-20
  - 변경 후: Permission매핑표 v1.11 · NFR-20 · [정정 2026-11-19, PD-07/ADR-0166·ADR-0167; 조회는 전 역할 CODE_MASTER_VIEW, 변경은 CODE_MASTER_MANAGE(FO·SA)]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07/ADR-0166·0167; 조회는 7역할 허용, 거부는 소속 없는 사용자·변경 API)


## TC-FR-MASTER-09-01(IT)  — Corrected(PD-07/ADR-0166·0167; 조회 허용 역할은 VIEW 보유 7역할)

- Title: (변경 없음)

- **Preconditions** 변경 전: CODE_MASTER_MANAGE 권한(CODE_MASTER_MANAGE) 보유 역할 FO, SA, 필요한 선행 데이터 준비
  - 변경 후: CODE_MASTER_VIEW 권한 보유 역할 FO, FM, FW, SM, AM, CO, SA(ADR-0166·ADR-0167, DDL 18 + DDL 23), 필요한 선행 데이터 준비

- **Steps** 변경 전: GET /crops 를 유효한 값으로 호출 — 본문 예: {crop_code: '테스트', category_detail_id: '<uuid>', name: '테스트'}
  - 변경 후: GET /crops 를 7역할 각각으로 호출(본문 없음 — 원문 본문 예는 등록 POST 용)

- Expected: (변경 없음)

- **Spec_Ref** 변경 전: API명세 Core GET /crops
  - 변경 후: API명세 Core GET /crops · [정정 2026-11-19, PD-07/ADR-0166·ADR-0167; 조회는 CODE_MASTER_VIEW]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07/ADR-0166·0167; 조회 허용 역할은 VIEW 보유 7역할)


## TC-FR-MASTER-09-12(IT)  — Corrected(PD-07/ADR-0166·0167; 조회는 7역할 허용, 거부는 소속 없는 사용자·변경 API)

- Title: (변경 없음)

- **Preconditions** 변경 전: 허용 역할 FO, SA / 거부 역할 FM, FW, SM, AM, CO
  - 변경 후: 조회 허용 FO, FM, FW, SM, AM, CO, SA(CODE_MASTER_VIEW) / 조회 거부 농가 소속이 없는 일반 사용자 / 변경(POST·PATCH·cancel) 허용 FO, SA(CODE_MASTER_MANAGE), 거부 FM, FW, SM, AM, CO

- **Steps** 변경 전: 거부 역할과 다른 농가 소속 사용자로 호출
  - 변경 후: 소속 없는 일반 사용자·비로그인으로 GET /crops 호출 / FM, FW, SM, AM, CO 로 같은 자원의 변경 API 호출

- **Expected** 변경 전: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
  - 변경 후: GET: 소속 없는 일반 사용자 403 PERMISSION_DENIED, 비로그인 401, 7역할 200. 변경 API: 거부 5역할 403 PERMISSION_DENIED, 데이터 변경 없음

- **Spec_Ref** 변경 전: Permission매핑표 v1.11 · NFR-20
  - 변경 후: Permission매핑표 v1.11 · NFR-20 · [정정 2026-11-19, PD-07/ADR-0166·ADR-0167; 조회는 전 역할 CODE_MASTER_VIEW, 변경은 CODE_MASTER_MANAGE(FO·SA)]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07/ADR-0166·0167; 조회는 7역할 허용, 거부는 소속 없는 사용자·변경 API)


## TC-FR-MASTER-09-15(IT)  — Corrected(PD-07; 시드 4종 존재 확인 + 중복 등록 400 + 신규 코드 201)

- Title: (변경 없음)

- Preconditions: (변경 없음)

- **Steps** 변경 전: POST /crops 로 ONION, GARLIC, SWEETPOTATO, PEPPER
  - 변경 후: GET /crops 로 시드 ONION, GARLIC, SWEETPOTATO, PEPPER 확인 → 같은 코드로 POST /crops 재등록 → 시드에 없는 신규 코드 4건을 POST /crops

- **Expected** 변경 전: 각각 201, 코드 중복 등록은 409/400
  - 변경 후: 시드 4종이 DRAFT 로 존재, 같은 코드 재등록 400(field_errors code=duplicate), 신규 코드는 각각 201, 신규 코드 재등록 400

- **Spec_Ref** 변경 전: PRD v1.23 FR-MASTER-09
  - 변경 후: PRD v1.23 FR-MASTER-09 · [정정 2026-11-19, PD-07/ADR-0155 §2; DDL 18 시드가 4종을 이미 DRAFT 로 등록]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07; 시드 4종 존재 확인 + 중복 등록 400 + 신규 코드 201)


## TC-FR-FIELD-02-02(IT)  — Corrected(PD-07/ADR-0166(PATCH 는 부분 수정 선례); PATCH 는 부분 수정, 생략은 400 아님)

- Title: (변경 없음)

- Preconditions: (변경 없음)

- **Steps** 변경 전: 정상 본문 {name: '테스트', location: '테스트', ownership_type: '테스트'} 에서 ① 필수 필드를 하나씩 제거(name, location, ownership_type) ② 형식·범위 위반 값 대입(name='' (빈 문자열); location='' (빈 문자열); ownership_type='' (빈 문자열))
  - 변경 후: 정상 본문 {name: '테스트', location: '테스트', ownership_type: '테스트'} 에서 ① [부분 수정] 필드를 하나씩 생략(name, location, ownership_type) ② 형식·범위 위반 값 대입(name='' (빈 문자열); location='' (빈 문자열); ownership_type='' (빈 문자열)) ③ 각 필드를 명시적 null 로 대입

- **Expected** 변경 전: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
  - 변경 후: ① 필드 생략은 오류가 아니다: 2xx, 생략한 필드 값 불변(모든 필드를 생략한 본문도 변경 없이 2xx). ②③ 형식·범위 위반·명시적 null 은 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음

- **Spec_Ref** 변경 전: API명세 Core PATCH /fields/{id}
  - 변경 후: API명세 Core PATCH /fields/{id} · [정정 2026-11-19, PD-07/ADR-0166(PATCH 는 부분 수정 선례)]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07/ADR-0166(PATCH 는 부분 수정 선례); PATCH 는 부분 수정, 생략은 400 아님)


## TC-FR-FIELD-03-02(IT)  — Corrected(PD-07/ADR-0166(PATCH 는 부분 수정 선례); PATCH 는 부분 수정, 생략은 400 아님)

- Title: (변경 없음)

- Preconditions: (변경 없음)

- **Steps** 변경 전: 정상 본문 {name: '테스트', location: '테스트', ownership_type: '테스트'} 에서 ① 필수 필드를 하나씩 제거(name, location, ownership_type) ② 형식·범위 위반 값 대입(name='' (빈 문자열); location='' (빈 문자열); ownership_type='' (빈 문자열))
  - 변경 후: 정상 본문 {name: '테스트', location: '테스트', ownership_type: '테스트'} 에서 ① [부분 수정] 필드를 하나씩 생략(name, location, ownership_type) ② 형식·범위 위반 값 대입(name='' (빈 문자열); location='' (빈 문자열); ownership_type='' (빈 문자열)) ③ 각 필드를 명시적 null 로 대입

- **Expected** 변경 전: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
  - 변경 후: ① 필드 생략은 오류가 아니다: 2xx, 생략한 필드 값 불변(모든 필드를 생략한 본문도 변경 없이 2xx). ②③ 형식·범위 위반·명시적 null 은 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음

- **Spec_Ref** 변경 전: API명세 Core PATCH /fields/{id}
  - 변경 후: API명세 Core PATCH /fields/{id} · [정정 2026-11-19, PD-07/ADR-0166(PATCH 는 부분 수정 선례)]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07/ADR-0166(PATCH 는 부분 수정 선례); PATCH 는 부분 수정, 생략은 400 아님)


## TC-FR-FIELD-03-07(IT)  — Redefined(PD-07; 원문 SA 200은 시드·FIELD-03-03과 모순)

- Title: (변경 없음)

- Preconditions: (변경 없음)

- **Steps** 변경 전: PATCH /fields/{id} {owner_id, reason} — FARM_OWNER / SYS_ADMIN / FARM_MANAGER(FIELD_UPDATE 보유) / 다른 계정 사용자를 owner_id로 지정
  - 변경 후: PATCH /fields/{id} {owner_id, reason} — FARM_OWNER / SYS_ADMIN(계정 내 역할) / FARM_MANAGER(FIELD_UPDATE 보유) / 다른 계정 사용자를 owner_id로 지정, reason 없이 호출

- **Expected** 변경 전: FARM_OWNER·SYS_ADMIN 200, FARM_MANAGER 403, 구성원이 아닌 사용자 422, 사유 없으면 400, audit_log 전후값
  - 변경 후: FARM_OWNER 200, 계정 내 SYS_ADMIN 403(시드에 FIELD_UPDATE 없음; 소유자 변경 규칙은 FO·SA 허용으로 구현되어 SA 에 FIELD_UPDATE 가 부여되면 200 — 규칙 함수 단위로 검증), FARM_MANAGER 403, 구성원이 아닌 사용자 422, 사유 없으면 400, audit_log 전후값(owner_id·사유·행위자 역할)

- **Spec_Ref** 변경 전: PRD v1.23 FR-FIELD-03
  - 변경 후: PRD v1.23 FR-FIELD-03 · [재정의 2026-11-19, PD-07/ADR-0155 §2; DDL 18 시드: SYS_ADMIN 에 FIELD_UPDATE 없음, 같은 FR 02-07·03-03 은 SA 거부]

- **Status** 변경 전: Defined
  - 변경 후: Redefined(PD-07; 원문 SA 200은 시드·FIELD-03-03과 모순)


## TC-FR-FIELD-04-03(IT)  — Corrected(PD-07/ADR-0166(PATCH 는 부분 수정 선례); PATCH 는 부분 수정, 생략은 400 아님)

- Title: (변경 없음)

- Preconditions: (변경 없음)

- **Steps** 변경 전: 정상 본문 {is_renewed: '테스트', contract_end_date: '2027-05-10'} 에서 ① 필수 필드를 하나씩 제거(is_renewed, contract_end_date) ② 형식·범위 위반 값 대입(is_renewed='' (빈 문자열); contract_end_date='2027-13-40')
  - 변경 후: 정상 본문 {is_renewed: '테스트', contract_end_date: '2027-05-10'} 에서 ① [부분 수정] 필드를 하나씩 생략(is_renewed, contract_end_date) ② 형식·범위 위반 값 대입(is_renewed='' (빈 문자열); contract_end_date='2027-13-40') ③ 각 필드를 명시적 null 로 대입

- **Expected** 변경 전: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
  - 변경 후: ① 필드 생략은 오류가 아니다: 2xx, 생략한 필드 값 불변(모든 필드를 생략한 본문도 변경 없이 2xx). ②③ 형식·범위 위반·명시적 null 은 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음

- **Spec_Ref** 변경 전: API명세 Core PATCH /lease-contracts/{id}
  - 변경 후: API명세 Core PATCH /lease-contracts/{id} · [정정 2026-11-19, PD-07/ADR-0166(PATCH 는 부분 수정 선례)]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07/ADR-0166(PATCH 는 부분 수정 선례); PATCH 는 부분 수정, 생략은 400 아님)


## TC-FR-FIELD-05-06(IT)  — Redefined(PD-07/PD-30; 서버 채번이므로 중복 등록 시도는 본문 field_code 거부)

- Title: (변경 없음)

- Preconditions: (변경 없음)

- **Steps** 변경 전: 같은 농장에서 field_code 'F01' 2회 등록 / 등록 후 PATCH
  - 변경 후: POST /fields 본문에 field_code 'F01' 을 넣어 호출 / 본문 없이 2회 이상 등록(동시 등록 포함) / 등록 후 PATCH 로 field_code 변경 시도

- **Expected** 변경 전: 두 번째 등록 409(또는 400), 변경은 400
  - 변경 후: 본문의 field_code 는 400(서버 채번), 서버가 부여한 필지코드는 농장 내 유일(A01, A02 순차·동시 등록에도 중복 없음·취소된 필지의 코드도 재사용 안 함, DB UNIQUE), PATCH 로 field_code 변경 400·코드 불변

- **Spec_Ref** 변경 전: PRD v1.23 FR-FIELD-05
  - 변경 후: PRD v1.23 FR-FIELD-05 · [재정의 2026-11-19, PD-07/PD-30/ADR-0155 §2; 필지코드 서버 채번(A01~Z99), API명세 POST /fields 본문에 field_code 없음]

- **Status** 변경 전: Defined
  - 변경 후: Redefined(PD-07/PD-30; 서버 채번이므로 중복 등록 시도는 본문 field_code 거부)


## TC-FR-AUTH-07-07(IT)  — Corrected(PD-07/PD-31; SA는 계정 미지정 전역 목록만 허용)

- Title: (변경 없음)

- **Preconditions** 변경 전: 허용 역할 FO, AM / 거부 역할 FM, FW, SM, CO, SA
  - 변경 후: 허용 역할 FO, AM(소속 계정 목록, 계정을 지정하면 그 계정의 ACCOUNT_MANAGE 필요), SA(primary_role_code=SYS_ADMIN, farm_business_id 를 지정하지 않은 전역 호출만) / 거부 역할 FM, FW, SM, CO, 소속 없는 일반 사용자, 계정을 지정한 호출의 SA

- **Steps** 변경 전: 거부 역할과 다른 농가 소속 사용자로 호출
  - 변경 후: 거부 역할과 다른 농가 소속 사용자로 호출, 계정을 지정(?farm_business_id=)한 호출에서 SA 로 호출, 비로그인 호출

- Expected: (변경 없음)

- **Spec_Ref** 변경 전: Permission매핑표 v1.11 · NFR-20
  - 변경 후: Permission매핑표 v1.11 · NFR-20 · [정정 2026-11-19, PD-07/PD-31/ADR-0155 §2; API명세 §14 GET /farm-businesses "SYS_ADMIN은 전체"]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07/PD-31; SA는 계정 미지정 전역 목록만 허용)


## TC-FR-AUTH-09-05(IT)  — Corrected(PD-07/PD-31; SA는 계정 미지정 전역 목록만 허용)

- Title: (변경 없음)

- **Preconditions** 변경 전: 허용 역할 FO, AM / 거부 역할 FM, FW, SM, CO, SA
  - 변경 후: 허용 역할 FO, AM(소속 계정 목록, 계정을 지정하면 그 계정의 ACCOUNT_MANAGE 필요), SA(primary_role_code=SYS_ADMIN, farm_business_id 를 지정하지 않은 전역 호출만) / 거부 역할 FM, FW, SM, CO, 소속 없는 일반 사용자, 계정을 지정한 호출의 SA

- **Steps** 변경 전: 거부 역할과 다른 농가 소속 사용자로 호출
  - 변경 후: 거부 역할과 다른 농가 소속 사용자로 호출, 계정을 지정(?farm_business_id=)한 호출에서 SA 로 호출, 비로그인 호출

- Expected: (변경 없음)

- **Spec_Ref** 변경 전: Permission매핑표 v1.11 · NFR-20
  - 변경 후: Permission매핑표 v1.11 · NFR-20 · [정정 2026-11-19, PD-07/PD-31/ADR-0155 §2; API명세 §14 GET /farm-businesses "SYS_ADMIN은 전체"]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07/PD-31; SA는 계정 미지정 전역 목록만 허용)


## TC-FR-AUTH-11-05(IT)  — Corrected(PD-07/ADR-0071; reason 은 선택, 형식 위반만 400)

- Title: (변경 없음)

- Preconditions: (변경 없음)

- **Steps** 변경 전: 정상 본문 {reason: '테스트 사유'} 에서 ① 필수 필드를 하나씩 제거(reason) ② 형식·범위 위반 값 대입(reason='' (빈 문자열))
  - 변경 후: ① 본문 {reason:'테스트 사유'} 에서 reason 을 생략하거나 본문 없이 호출 — 오류가 아님 ② 형식·범위 위반 값 대입(reason='' (빈 문자열), 공백만, 문자열이 아닌 값, 500자 초과) ③ 여분 필드 추가

- **Expected** 변경 전: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
  - 변경 후: ① 200(reason 선택), 상태 DECLINED ②③ 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음

- **Spec_Ref** 변경 전: API명세 Core POST /invitations/{id}/decline
  - 변경 후: API명세 Core POST /invitations/{id}/decline · [정정 2026-11-19, PD-07/ADR-0155 §2; ADR-0071 결정 1(reason 선택), API명세 decline "reason(선택)"]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07/ADR-0071; reason 은 선택, 형식 위반만 400)


## TC-FR-AUTH-11-06(IT)  — Corrected(PD-07/ADR-0071; reason 은 선택, audit 는 항상 1건)

- **Title** 변경 전: POST /invitations/{id}/decline — 사유 필수이고 audit_log 에 전후값이 남는다
  - 변경 후: POST /invitations/{id}/decline — 사유는 선택이고 audit_log 에 전후값이 남는다

- Preconditions: (변경 없음)

- **Steps** 변경 전: reason 없이 / 있이 호출 후 audit_log 조회
  - 변경 후: reason 없이 / 있이 각각 다른 초대에 호출 후 audit_log 조회

- **Expected** 변경 전: reason 없으면 400, 있으면 audit_log(행위자·역할·사유·before/after) 1건 기록
  - 변경 후: reason 없어도 200, audit_log(행위자·역할·reason NULL·before/after) 1건. reason 있으면 audit_log.reason 에 저장되어 1건 기록

- **Spec_Ref** 변경 전: API명세 Core POST /invitations/{id}/decline
  - 변경 후: API명세 Core POST /invitations/{id}/decline · [정정 2026-11-19, PD-07/ADR-0155 §2; ADR-0071 결정 1(reason 선택)]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07/ADR-0071; reason 은 선택, audit 는 항상 1건)


## TC-FR-AUTH-14-02(IT)  — Corrected(PD-07; FO·AM은 허용 역할)

- Title: (변경 없음)

- **Preconditions** 변경 전: 허용 역할 - / 거부 역할 FO, FM, FW, SM, AM, CO, SA
  - 변경 후: 허용 역할 FO, AM(ACCOUNT_VERIFY, 대상이 같은 계정의 활성 구성원) / 거부 역할 FM, FW, SM, CO, 계정 내 SA 역할, 다른 계정의 소유자

- **Steps** 변경 전: 거부 역할과 다른 농가 소속 사용자로 호출
  - 변경 후: 거부 역할과 다른 계정 소속 사용자로 호출(대상이 없거나 범위 밖이면 존재 여부를 드러내지 않는 응답)

- **Expected** 변경 전: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
  - 변경 후: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음, 거부된 호출은 조회 감사 기록을 남기지 않음

- **Spec_Ref** 변경 전: Permission매핑표 v1.11 · NFR-20
  - 변경 후: Permission매핑표 v1.11 · NFR-20 · [정정 2026-11-19, PD-07/ADR-0155 §2; DDL 18 시드 ACCOUNT_VERIFY=FO·AM, 같은 FR 14-05]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07; FO·AM은 허용 역할)


## TC-FR-AUTH-15-01(IT)  — Corrected(PD-07; 전환 대상 business_type 본문 명시)

- Title: (변경 없음)

- Preconditions: (변경 없음)

- **Steps** 변경 전: POST /farm-businesses/{id}/convert 를 유효한 값으로 호출
  - 변경 후: POST /farm-businesses/{id}/convert 를 본문 {business_type: 정식 4종(INDIVIDUAL_FARMER, INDIVIDUAL_BUSINESS_FARMER, CORPORATE_FARM, JOINT_FARMING_ORG) 중 하나, reason?} 로 호출(대상은 FARM_STARTUP_PREP 계정)

- **Expected** 변경 전: 2xx 응답. → `farm_business.business_type` 전환 / 준비계정→정식계정
  - 변경 후: 2xx 응답. → `farm_business.business_type` 전환 / 준비계정→정식계정. business_type 누락·FARM_STARTUP_PREP 지정은 400, 이미 정식인 계정은 409, audit_log 전후값

- **Spec_Ref** 변경 전: API명세 Core POST /farm-businesses/{id}/convert
  - 변경 후: API명세 Core POST /farm-businesses/{id}/convert · [정정 2026-11-19, PD-07/ADR-0155 §2; ADR-0032(정식 유형 중 하나로 전환)]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07; 전환 대상 business_type 본문 명시)


## TC-FR-AUTH-23-03(IT)  — Corrected(PD-07/PD-26; CO 는 서버가 ACCOUNT_CREATE 거부)

- **Title** 변경 전: POST /farm-businesses — 권한 없는 역할·범위 밖 계정은 403
  - 변경 후: POST /farm-businesses — 계정 생성 권한 판정(소속 없는 가입자 허용, CONSULTANT 만 가진 사용자 403)

- **Preconditions** 변경 전: 허용 역할 FO, FM, FW, SM, AM, CO, SA / 거부 역할 -
  - 변경 후: 허용: 역할이 전혀 없는 가입 사용자(최초 계정 생성), FO, FM, FW, SM, AM, SA(역할 보유자는 ACCOUNT_CREATE 교집합 판정) / 거부: CONSULTANT 만 가진 사용자(READ_ONLY 범위, PD-26)

- **Steps** 변경 전: 거부 역할과 다른 농가 소속 사용자로 호출
  - 변경 후: CO 소속 사용자로 호출 / 소속 없는 가입 사용자로 호출 / 비로그인 호출

- **Expected** 변경 전: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
  - 변경 후: CO 403 PERMISSION_DENIED·데이터 변경 없음, 소속 없는 사용자 201(생성자에게 FARM_OWNER 부여), 비로그인 401 AUTH_REQUIRED

- **Spec_Ref** 변경 전: Permission매핑표 v1.11 · NFR-20
  - 변경 후: Permission매핑표 v1.11 · NFR-20 · [정정 2026-11-19, PD-07/PD-26/ADR-0155 §2; tests/qa CONSULTANT×ACCOUNT_CREATE 서버 거부]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07/PD-26; CO 는 서버가 ACCOUNT_CREATE 거부)


## TC-FR-AUTH-26-03(IT)  — Redefined(PD-07; 원문 7역할 403은 공개 API 명세 §14와 모순)

- **Title** 변경 전: POST /auth/signup — 권한 없는 역할·범위 밖 계정은 403
  - 변경 후: POST /auth/signup — 공개 API: 로그인 상태(7역할)와 무관하게 동일하게 동작(403 아님)

- **Preconditions** 변경 전: 허용 역할 - / 거부 역할 FO, FM, FW, SM, AM, CO, SA
  - 변경 후: 공개 엔드포인트(Permission 코드 없음, 허용=비로그인 포함 모든 호출자, 거부 역할 없음). OTP 확인이 끝난 새 번호·새 user_id, 로그인 세션을 가진 FO, FM, FW, SM, AM, CO, SA

- **Steps** 변경 전: 거부 역할과 다른 농가 소속 사용자로 호출
  - 변경 후: ① 토큰 없이 ② 유효한 access token 을 가진 FO, FM, FW, SM, AM, CO, SA 각각(다른 농가 소속 포함)으로 POST /auth/signup 호출 ③ 본문에 role·primary_role_code·farm_business_id 등 미정의 필드 포함

- **Expected** 변경 전: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
  - 변경 후: ①② 호출자 역할과 무관하게 모두 201(403 PERMISSION_DENIED 아님), 새 계정은 membership·역할 0건이고 primary_role_code 는 서버 상수(SYS_ADMIN 불가), 호출자의 계정·세션·역할 불변 ③ 400 VALIDATION_FAILED(계정 미생성)

- **Spec_Ref** 변경 전: Permission매핑표 v1.11 · NFR-20
  - 변경 후: Permission매핑표 v1.11 · NFR-20 · [재정의 2026-11-19, PD-07/ADR-0155 §2; API명세 §14 /auth/signup Permission "(비로그인)"]

- **Status** 변경 전: Defined
  - 변경 후: Redefined(PD-07; 원문 7역할 403은 공개 API 명세 §14와 모순)


## TC-FR-AUTH-27-05(IT)  — Redefined(PD-07; 원문 7역할 403은 공개 API 명세 §14와 모순)

- **Title** 변경 전: POST /auth/otp/send — 권한 없는 역할·범위 밖 계정은 403
  - 변경 후: POST /auth/otp/send — 공개 API: 로그인 상태(7역할)와 무관하게 동일하게 동작(403 아님)

- **Preconditions** 변경 전: 허용 역할 - / 거부 역할 FO, FM, FW, SM, AM, CO, SA
  - 변경 후: 공개 엔드포인트(Permission 코드 없음, 허용=비로그인 포함 모든 호출자, 거부 역할 없음). 로그인 세션을 가진 FO, FM, FW, SM, AM, CO, SA

- **Steps** 변경 전: 거부 역할과 다른 농가 소속 사용자로 호출
  - 변경 후: ① 토큰 없이 ② 유효한 access token 을 가진 FO, FM, FW, SM, AM, CO, SA 각각으로 서로 다른 번호에 POST /auth/otp/send 호출 ③ 같은 번호로 1분 안에 역할을 바꿔 재호출

- **Expected** 변경 전: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
  - 변경 후: ①② 모두 200(403 아님), 응답에 인증번호·평문 번호 없음 ③ 호출자 역할과 무관하게 같은 번호 1분 간격·24시간 5회 제한이 동일하게 적용되어 429 RATE_LIMITED(역할로 우회 불가)

- **Spec_Ref** 변경 전: Permission매핑표 v1.11 · NFR-20
  - 변경 후: Permission매핑표 v1.11 · NFR-20 · [재정의 2026-11-19, PD-07/ADR-0155 §2; API명세 §14 /auth/otp/send Permission "(비로그인)"]

- **Status** 변경 전: Defined
  - 변경 후: Redefined(PD-07; 원문 7역할 403은 공개 API 명세 §14와 모순)


## TC-FR-AUTH-28-03(IT)  — Corrected(PD-07; 허용·거부 역할 목록 정정, FO·SA는 허용)

- Title: (변경 없음)

- **Preconditions** 변경 전: 허용 역할 - / 거부 역할 FO, FM, FW, SM, AM, CO, SA
  - 변경 후: 허용 역할 FO(자기 농가 구성원 대상), SA(primary_role_code=SYS_ADMIN, 농가 대표자 대상) / 거부 역할 FM, FW, SM, AM, CO(ACCOUNT_PASSWORD_RESET 미부여)와 다른 농가의 FO

- **Steps** 변경 전: 거부 역할과 다른 농가 소속 사용자로 호출
  - 변경 후: 거부 역할과 다른 농가 소속 FO 로 호출, 비로그인 호출, 존재하지 않는 대상 호출

- Expected: (변경 없음)

- **Spec_Ref** 변경 전: Permission매핑표 v1.11 · NFR-20
  - 변경 후: Permission매핑표 v1.11 · NFR-20 · [정정 2026-11-19, PD-07/ADR-0155 §2; DDL 18 시드 ACCOUNT_PASSWORD_RESET=FO·SA, 같은 FR 28-01·28-06]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07; 허용·거부 역할 목록 정정, FO·SA는 허용)


## TC-FR-AUTH-29-02(IT)  — Corrected(PD-07; SA는 허용, 거부는 나머지 6역할)

- Title: (변경 없음)

- **Preconditions** 변경 전: 허용 역할 - / 거부 역할 FO, FM, FW, SM, AM, CO, SA
  - 변경 후: 허용 역할 SA(primary_role_code=SYS_ADMIN, 농가 소속 불필요) / 거부 역할 FO, FM, FW, SM, AM, CO

- **Steps** 변경 전: 거부 역할과 다른 농가 소속 사용자로 호출
  - 변경 후: 거부 역할로 GET /users 를 조건 있이·없이 호출, 비로그인 호출

- Expected: (변경 없음)

- **Spec_Ref** 변경 전: Permission매핑표 v1.11 · NFR-20
  - 변경 후: Permission매핑표 v1.11 · NFR-20 · [정정 2026-11-19, PD-07/ADR-0155 §2; API명세 GET /users = SYS_ADMIN 전용(PD-31), 같은 FR 29-01·29-05]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07; SA는 허용, 거부는 나머지 6역할)


## TC-FR-CONSENT-02-04(IT)  — Corrected(PD-07; reason 은 선택, 감사 전후값은 항상)

- **Title** 변경 전: POST /farm-businesses/{id}/consents — 사유 필수이고 audit_log 에 전후값이 남는다
  - 변경 후: POST /farm-businesses/{id}/consents — 사유는 선택이고 audit_log 에 전후값이 남는다

- Preconditions: (변경 없음)

- **Steps** 변경 전: reason 없이 / 있이 호출 후 audit_log 조회
  - 변경 후: reason 없이 / 있이 호출 후 audit_log 조회, reason 에 문자열이 아닌 값 대입

- **Expected** 변경 전: reason 없으면 400, 있으면 audit_log(행위자·역할·사유·before/after) 1건 기록
  - 변경 후: reason 없어도 2xx, audit_log(행위자·역할·before/after) 1건 기록. reason 이 있으면 audit_log.reason 에 저장. reason 이 문자열이 아니면 400, 데이터 변경 없음

- **Spec_Ref** 변경 전: API명세 Core POST /farm-businesses/{id}/consents
  - 변경 후: API명세 Core POST /farm-businesses/{id}/consents · [정정 2026-11-19, PD-07/ADR-0155 §2; API명세 Core §14.1 consents·revoke 본문 reason 선택]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07; reason 은 선택, 감사 전후값은 항상)


## TC-FR-CONSENT-03-04(IT)  — Corrected(PD-07; reason 은 선택, 감사 전후값은 항상)

- **Title** 변경 전: POST /farm-businesses/{id}/consents/revoke — 사유 필수이고 audit_log 에 전후값이 남는다
  - 변경 후: POST /farm-businesses/{id}/consents/revoke — 사유는 선택이고 audit_log 에 전후값이 남는다

- Preconditions: (변경 없음)

- **Steps** 변경 전: reason 없이 / 있이 호출 후 audit_log 조회
  - 변경 후: reason 없이 / 있이 호출 후 audit_log 조회, reason 에 문자열이 아닌 값 대입

- **Expected** 변경 전: reason 없으면 400, 있으면 audit_log(행위자·역할·사유·before/after) 1건 기록
  - 변경 후: reason 없어도 2xx, audit_log(행위자·역할·before/after) 1건 기록. reason 이 있으면 audit_log.reason 에 저장. reason 이 문자열이 아니면 400, 데이터 변경 없음

- **Spec_Ref** 변경 전: API명세 Core POST /farm-businesses/{id}/consents/revoke
  - 변경 후: API명세 Core POST /farm-businesses/{id}/consents/revoke · [정정 2026-11-19, PD-07/ADR-0155 §2; API명세 Core §14.1 consents·revoke 본문 reason 선택]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07; reason 은 선택, 감사 전후값은 항상)


## TC-FR-CONSENT-04-03(IT)  — Corrected(PD-07; reason 은 선택, 감사 전후값은 항상)

- **Title** 변경 전: POST /farm-businesses/{id}/consents — 사유 필수이고 audit_log 에 전후값이 남는다
  - 변경 후: POST /farm-businesses/{id}/consents — 사유는 선택이고 audit_log 에 전후값이 남는다

- Preconditions: (변경 없음)

- **Steps** 변경 전: reason 없이 / 있이 호출 후 audit_log 조회
  - 변경 후: reason 없이 / 있이 호출 후 audit_log 조회, reason 에 문자열이 아닌 값 대입

- **Expected** 변경 전: reason 없으면 400, 있으면 audit_log(행위자·역할·사유·before/after) 1건 기록
  - 변경 후: reason 없어도 2xx, audit_log(행위자·역할·before/after) 1건 기록. reason 이 있으면 audit_log.reason 에 저장. reason 이 문자열이 아니면 400, 데이터 변경 없음

- **Spec_Ref** 변경 전: API명세 Core POST /farm-businesses/{id}/consents
  - 변경 후: API명세 Core POST /farm-businesses/{id}/consents · [정정 2026-11-19, PD-07/ADR-0155 §2; API명세 Core §14.1 consents·revoke 본문 reason 선택]

- **Status** 변경 전: Defined
  - 변경 후: Corrected(PD-07; reason 은 선택, 감사 전후값은 항상)


