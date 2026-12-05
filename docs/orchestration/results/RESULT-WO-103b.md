# RESULT-WO-103b — 임시 비밀번호 변경 강제(ADR-0165)·표준 오류 코드 3종 (FR-AUTH-28)

## 1. 요약
**PASS(조건부).** TC-FR-AUTH-28-07의 두 번째 절반을 구현해 통과시켰다(임시 비밀번호 로그인 후 변경 전 보호 API 403 `PASSWORD_CHANGE_REQUIRED`, 변경 후 정상). WO-103의 통과 케이스 23개는 유지, 실패는 케이스 모순인 TC-26-03(7)·27-05(7)뿐이다(qa 재정의 대상, 그대로 둠). 28-03·29-02의 부분 단언도 유지. 자기 보고이며 qa 검증 전, 매트릭스 미갱신.

| 완료 조건 | 결과 |
|---|---|
| ① 러너가 DDL 22 포함 | PASS — `ddl_files()`가 번호순으로 022를 자동 포함(러너 수정 없음). TC-DB-01 기대값만 갱신: 적용 파일 `001,004..022`, 테이블 수 78 불변(022는 열 추가) |
| ② 인증 모듈 | PASS — 아래 §2 |
| ③ 오류 코드 3종 + 교체 | PASS — `CONFLICT`(409)·`UNPROCESSABLE`(422)·`PASSWORD_CHANGE_REQUIRED`(403) 등록, 가입·사업자 모듈의 VALIDATION_FAILED+상태 덮어쓰기 제거 |
| ④ `GET /users` 마스킹 유지 | PASS(변경 없음, 기존 테스트 통과) |
| ⑤ TC-28-07 후반 | PASS |

## 2. 변경 파일
- `backend/app/core/errors.py` — 표 `ACCOUNT_ERROR_STATUS`(스펙 8코드 표 불변), `_ALL`에 병합. **허용된 동결 파일 변경**(WO 지시 ③).
- `backend/app/modules/auth/`: `deps.py`(`_authenticate`, `current_user`는 `must_change_password`면 403 `PASSWORD_CHANGE_REQUIRED`, 예외용 `current_user_password_exempt`), `me.py`(user에 `must_change_password`), `schemas.py`(`MeUser`·`TokenResponse` 필드, `PasswordChangeRequest`), `service.py`(로그인·refresh가 플래그 반환, `change_password`), `router.py`(`/auth/me`는 exempt 의존성, `POST /auth/password/change` 204).
- `backend/app/modules/user_admin/service.py` — 임시 비밀번호 발급 시 `must_change_password = TRUE`.
- `backend/app/modules/signup/service.py`, `otp/providers.py` — 새 오류 코드로 교체.
- 테스트: 신규 `tests/backend/integration/user_admin/test_password_change.py`; 수정 `test_password_unlock.py`(28-07 후반 단언 확장), `signup/test_signup.py`·`test_otp_provider.py`(코드 `UNPROCESSABLE`/`CONFLICT`), `user_admin/test_user_search.py`(전화 뒷자리를 7자리로 — 공유 스키마에서 100건 상한에 걸려 4자리가 간헐 실패), 최소 범위 기존 테스트 갱신 2건: `tests/backend/db/test_db_schema_cases.py`(적용 파일 범위 022까지), `tests/backend/integration/auth/test_auth_me.py`(user 기대 dict에 `must_change_password: False`, 비밀 값 검사에서 이 불리언 필드명만 제외).
- `docs/orchestration/PENDING_DECISIONS.md`에 `PD-103b` 추가. DDL·명세·케이스·matrix·DECISIONS 수정 0건. 운영 farm_db public 접근 0건.

## 3. 동작 요약(ADR-0165)
- 발급(`POST /users/{id}/password-reset`) 시 `must_change_password=TRUE`, 모든 refresh 폐기, 응답에 `must_change_on_first_login: true`.
- 로그인·refresh 응답과 `/auth/me`의 `user`에 `must_change_password`.
- 플래그가 TRUE면 `current_user`에 의존하는 모든 보호 API가 403 `PASSWORD_CHANGE_REQUIRED`. `/auth/me`·`/auth/password/change`만 예외(logout·refresh는 access token을 쓰지 않음).
- `POST /auth/password/change {current_password,new_password}` → 204: 새 비밀번호 8자 이상·현재와 달라야 함(400), 현재 비밀번호 오답 400(+로그인과 같은 5회 잠금), 성공 시 플래그 해제·`password_changed_at`·모든 refresh 폐기(현재 세션 포함)·`audit_log`(`PASSWORD_CHANGE`, 비밀번호 정보 없음).

## 4. 실행 결과
- 최초(구현 전) 실행은 이전 WO-103 구조와 동일하게 변경 전 테스트의 TC-28-07 후반이 403 기대로 실패(200)였다(RESULT-WO-103 ③). 신규 테스트는 구현과 같은 작업 단위에서 작성·실행했다.
- 전체 `python -m pytest tests/backend/unit tests/backend/integration tests/backend/db -p no:cacheprovider --junitxml=reports/junit-wo103b-all.xml`(구현 직후, 병행 WO 포함): **940 passed, 25 failed**(1316초). 실패 25건의 원인: 케이스 모순 14(26-03·27-05) · `auth/test_auth_me.py` 8(새 필드 반영 안 된 기존 기대값 → 위 수정으로 해결) · `test_db_schema_cases.py::TC-DB-01` 1(022 파일 범위 → 수정으로 해결) · `test_user_search`(7자리로 수정) · `authz/test_authz_sys_admin_global.py::test_global_code_set_is_explicit...` 1(WO-101이 `SYS_ADMIN_GLOBAL_PERMISSIONS`를 확장해 기대 집합이 달라짐 — **WO-101 소관, 건드리지 않음**).
- 수정 후 재실행(`tests/backend/db/test_db_schema_cases.py`, `integration/auth`, `integration/user_admin`, `integration/signup`; JUnit `reports/junit-it-wo103b.xml`): 208건 중 193 통과·15 실패. 15건 = 26-03(7)·27-05(7) + auth_me 비밀 검사 1건, 이후 auth_me 파일을 고쳐 `18 passed`. 따라서 남은 실패는 26-03·27-05 14건뿐(+WO-101 소관 authz 1건). 전체 재실행은 22분이 걸려 수정 부분만 다시 돌렸다(수정 파일 한정이므로 영향 범위 밖은 위 전체 실행 결과가 유효).
- `ruff check backend tests/backend` → All checks passed. `mypy backend/app` → Success: no issues found in 86 source files.

## 5. TC 상태
| TC-ID | 결과 |
|---|---|
| TC-FR-AUTH-28-07(IT) | **PASS**(전반: refresh 폐기·감사, 후반: 403 `PASSWORD_CHANGE_REQUIRED` → 변경 204 → 새 비밀번호 로그인·`must_change_password=false`·옛 임시 비밀번호 401) |
| TC-FR-AUTH-26-03·27-05(IT) | FAIL 유지(케이스 모순, qa 재정의) |
| 그 외 WO-103 대상 BE 케이스 | PASS 유지(26-01·02·06~08, 27-01~04·08~12, 28-01~03·06·08, 29-01·02·05·06) |

## 6. 설계 공백·가정
`PENDING_DECISIONS.md`의 PD-103b 참조: ① `access_log` 동작 코드에 비밀번호 변경이 없어 `audit_log`만 기록(DDL 23 후보), ② 현재 비밀번호 오답 처리(400+잠금), ③ 변경 후 모든 세션 재로그인, ④ refresh 응답에도 플래그, ⑤ 새 오류 코드 3종의 명세 0.5.2 반영은 설계 담당 후속.

## 7. 공유 파일 변경 / 다음 WO
- 변경한 동결 파일: `core/errors.py`(오류 코드 표 추가만), `auth/deps.py`·`me.py`·`schemas.py`·`service.py`·`router.py`(지시 허용 범위). 보호 API를 만드는 WO는 `current_user`/`require_permission`만 쓰면 변경 강제가 자동 적용된다.
- WO-111(FE): 로그인·`/auth/me`의 `must_change_password`가 true면 변경 화면으로 보내고, 변경 204 후 재로그인.
- Evidence: 커밋 없음(웨이브 종료 시 메인 세션).
