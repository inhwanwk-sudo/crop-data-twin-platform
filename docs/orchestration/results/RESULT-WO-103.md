# RESULT-WO-103 — 가입·휴대폰 OTP·위탁 고지·OTP 사업자 관리·임시 비밀번호·잠금 해제·사용자 검색 (FR-AUTH-26~29)

## 1. 요약
**부분 완료 — 26개 BE 케이스 중 23개 통과, 3개 FAIL(TC-FR-AUTH-26-03, 27-05, 28-07).** 자기 보고이며 qa 독립 검증 전이다. 케이스를 코드에 맞추지 않았고 skip·xfail은 0건이다. 실패 3건은 모두 케이스↔명세 모순 또는 설계 공백이라 코드로 우회하지 않고 원문 그대로의 테스트를 실패 상태로 남겼다(RESULT-WO-003의 TC-13-06과 같은 방식). 매트릭스는 건드리지 않았다.

| 완료 조건 | 결과 | 근거 |
|---|---|---|
| BE 케이스 전부 통과(skip 0) | **FAIL (23/26)** | 114건 중 99 통과·15 실패·skip 0. 15건 = 26-03(7) + 27-05(7) + 28-07(1) |
| OTP 시간 규칙·소비·마스킹 테스트 | PASS | 3분 만료(179s 통과/180s·181s 거부), 1분 간격, 24시간 5회, 오답 5회 무효화, 확인 1회 소비, 30분 창, 응답·access_log·로그에 평문 코드·번호 없음 |
| 가입이 SYS_ADMIN 역할을 설정 못 함(PD-27 #4) | PASS | 본문의 `primary_role_code`·`role`·`role_code` 등 미등록 필드는 400, 서버 상수 `FARM_OWNER`(DDL 기본값)만 저장, 가입 3회 후 SYS_ADMIN 0 |
| `ruff`·`mypy` 오류 0 | PASS(내 경로) | 아래 ③. 전체 `ruff check backend tests/backend`·`mypy backend/app`의 잔여 오류는 병렬 WO-101의 파일(master_code·farm_business) 때문이며 내 파일은 0 |
| 수정 가능 경로 밖 변경 | 예외 1건(허용된 새 파일) | `tests/backend/factories/wo103_fixtures.py` 신규(공통 사항: 팩토리는 자기 WO 이름의 새 파일). 공유·동결 파일 수정 0 |

## 2. 변경 파일
신규(전부 허용 경로 + 팩토리 새 파일):
- `backend/app/integrations/sms/__init__.py` — `SmsSender` 프로토콜, `StubSmsSender`(메모리 outbox, 코드 로그 안 함), `build_sms_sender`(`APP_ENV`가 production/prod면 스텁 거부 → `SmsConfigError`; 실 어댑터 없음, PD-12). 환경변수 **이름**만 정의: `SMS_API_KEY`, `SMS_SENDER_NUMBER`, `APP_ENV`.
- `backend/app/modules/otp/` — `phone.py`(정규화·마스킹), `service.py`(발송·확인), `providers.py`(사업자 등록·수정·종료), `schemas.py`, `router.py`(`POST /auth/otp/send`, `POST /auth/otp/verify`, `GET /auth/otp-provider-notice`, `GET·POST /admin/otp-providers`, `PATCH /admin/otp-providers/{id}`)
- `backend/app/modules/signup/` — `schemas.py`, `service.py`, `router.py`(`POST /auth/signup`)
- `backend/app/modules/user_admin/` — `service.py`, `router.py`(`POST /users/{id}/password-reset`, `POST /admin/users/{id}/unlock`, `GET /users`)
- 테스트: `tests/backend/integration/signup/`(`conftest.py`, `signup_support.py`, `test_signup.py`, `test_otp.py`, `test_otp_provider.py`), `tests/backend/integration/user_admin/`(`conftest.py`, `test_password_unlock.py`, `test_user_search.py`), `tests/backend/factories/wo103_fixtures.py`
- 보조: `docs/orchestration/wo/WO-103.md` 진행 로그, 이 RESULT
- 생성물(gitignore `reports/`): `junit-it-signup.xml`(최종), `first-run-wo103-before-impl.xml`(최초 실행)
- DDL·PRD·API·화면·Permission·matrix·test_cases·DECISIONS·core·main.py 수정 0건. `.env`·비밀 값 기록 0건. 운영 farm_db public 접근 0건(임시 스키마 `test_<난수>`만, 세션 종료 시 정리). git 되돌림 명령 0건.

## 3. 실행 명령과 결과
- **최초 실행(구현 전, 테스트 먼저)**: `python -m pytest tests/backend/integration/signup tests/backend/integration/user_admin -p no:cacheprovider -q --junitxml=reports/first-run-wo103-before-impl.xml` → `1 failed, 113 errors`(`app.integrations.sms` 없음), 통과 0.
- **구현 후 첫 실행**: `98 passed, 16 failed`. 16건 중 15건은 아래 실패 3케이스, 1건은 내 테스트의 경로 오류(`/users/me/password-reset`은 같은 엔드포인트라 401 — 목록에서 다른 경로로 교체). 기대값·케이스는 바꾸지 않았다.
- **최종**: `python -m pytest tests/backend/integration/signup tests/backend/integration/user_admin -p no:cacheprovider --junitxml=reports/junit-it-signup.xml` → **114 tests: 99 passed, 15 failed, 0 skipped**(약 90초). 실패 15건은 `test_signup_by_a_logged_in_role_is_403_literal_case_text`(7역할), `test_send_by_a_logged_in_role_is_403_literal_case_text`(7역할), `test_first_login_with_a_temporary_password_forces_a_change_before_other_apis`(1).
- 회귀: `pytest tests/backend/integration/auth tests/backend/integration/authz tests/backend/unit` → 219 passed, 1 failed. 실패 1건은 `test_authz_sys_admin_global.py::test_global_code_set_is_explicit_...`로, 병렬 WO-101이 `core/permissions.py`의 `SYS_ADMIN_GLOBAL_PERMISSIONS`를 확장해 기존 테스트의 고정 기대 집합과 달라진 것이다(내 변경 아님; 메인/qa가 WO-101 완료 후 기대 집합 정리 필요).
- `ruff check backend tests/backend`: 내 파일 0건. 전체 잔여는 WO-101 파일(`modules/master_code/router.py` E501·I001, `modules/farm_business/*` E501, `tests/backend/integration/master_code/...` I001). `mypy backend/app/modules/signup backend/app/modules/otp backend/app/modules/user_admin backend/app/integrations/sms` → `Success: no issues found in 14 source files`. `mypy backend/app` 전체는 3건 오류(`master_code/router.py:271·457` `_deactivate_with` 인자 — WO-101 진행 중 파일).
- 종료 시 내 임시 스키마는 세션 픽스처가 DROP(오류 단언 통과). `app.db.sweep`이 `test_*` 고아 2개를 보였으나 병렬 WO의 실행 중 스키마일 수 있어 건드리지 않았다.

## 4. TC 통과표
| TC-ID | 결과 | 검증한 것 |
|---|---|---|
| TC-FR-AUTH-26-01(IT) | PASS | 비로그인 가입 201, 응답에 번호·비밀번호·해시 없음 |
| TC-FR-AUTH-26-02(IT) | PASS | 필수 6개 각각 누락·형식 위반 13종(user_id/username/phone/password/email/동의 문자열) → 400 `VALIDATION_FAILED` + field_errors, 변경 없음, 입력 값 미반사 |
| TC-FR-AUTH-26-03(IT) | **FAIL(7역할)** | 케이스 원문(로그인한 7역할 가입 → 403)은 명세 `(비로그인)`과 모순 — ⑤-1 |
| TC-FR-AUTH-26-06(IT) | PASS | 201, `app_user`만 생성(`user_farm_role`·`user_farm_business`·`farm_business` 건수 불변), Argon2id, `phone_verified_at`, OTP 소비·재사용 불가, `SIGNUP_COMPLETED`, 신규 계정 로그인·`/auth/me` memberships 빈 목록, 미확인 422, 30분 창, 중복 user_id/번호 409(OTP 미소비), 역할·농가 등 미등록 필드 400(PD-27 #4), SYS_ADMIN 생성 0 |
| TC-FR-AUTH-26-07(IT) | PASS | 약관·개인정보(+마케팅) 동의 행에 약관 버전·시각 |
| TC-FR-AUTH-26-08(IT) | PASS | terms/privacy false → 400(생성 없음, 같은 인증으로 재가입 가능), marketing false → 201 + 거부 행, 생략 → 201 + 행 없음 |
| TC-FR-AUTH-27-01(IT) | PASS | 비로그인 200, 6자리, 응답·`access_log`에 코드·번호 없음, `code_hash`만 저장, 유효 180초 |
| TC-FR-AUTH-27-02(IT) | PASS | 필드 누락·빈 값·형식 위반·정수·null → 400, 발송·행 없음 |
| TC-FR-AUTH-27-03(IT) | PASS | 확인 200, `phone_otp.verified_at` 기록, 같은 번호 기존 계정의 `phone_verified_at` 기록 |
| TC-FR-AUTH-27-04(IT) | PASS | 필드 누락·빈 값·5자리·문자·정수 → 400 |
| TC-FR-AUTH-27-05(IT) | **FAIL(7역할)** | 케이스 원문(`/auth/otp/send`에 로그인한 7역할 → 403)은 명세 `(비로그인)`과 모순 — ⑤-1 |
| TC-FR-AUTH-27-08(IT) | PASS | 179초 통과, 181초·정확히 180초 400 |
| TC-FR-AUTH-27-09(IT) | PASS | 59초 429(미발송)/60초 200, 24시간 5회 후 6번째 429·24시간 뒤 허용, 오답 5회 무효화(올바른 코드도 400, `OTP_FAILED` 5건·코드·번호 미기록), 오답 4회는 안 막힘, 재발급 시 이전 코드 무효 |
| TC-FR-AUTH-27-10(IT) | PASS | SYS_ADMIN 등록 201·수정 200(감사 CREATE/UPDATE+사유)·종료·목록(이력 유지), `provider_name` 수정 400, 사유 없음/공백 400, 필수 필드 누락 400, FO·FM·FW·SM·AM·CO는 소속이 있어도 403, 비로그인 401 |
| TC-FR-AUTH-27-11(IT) | PASS | 새 행 등록 시 직전 행 `effective_end_date`(= 새 시작일 −1일)·`is_active=false`·감사, 활성 정확히 1개, 시작일이 직전보다 빠르면 422, 종료 행 수정 409, 없는 id 404 |
| TC-FR-AUTH-27-12(IT) | PASS | 비로그인 200 `{provider_name, entrusted_task, entrustment_notice, notice_version}` / 활성 없음·종료·시작 전 404 |
| TC-FR-AUTH-28-01(IT) | PASS | FO가 같은 농가 구성원에게 200 + 임시 비밀번호, `Cache-Control: no-store`, 해시만 저장, 새 비밀번호로 로그인·옛 비밀번호 401 |
| TC-FR-AUTH-28-02(IT) | PASS | 소속 없는 SYS_ADMIN이 잠금 해제 200, `locked_until`·실패 횟수 초기화, 즉시 로그인 |
| TC-FR-AUTH-28-03(IT) | PASS(부분 입력만) | FM·FW·SM·AM·CO와 타 농가 FO → 403·변경 없음·감사 없음, 비로그인 401, 없는 대상 404. **FO·SA는 케이스 거부 목록에 있으나 단언하지 않음**(⑤-2) |
| TC-FR-AUTH-28-06(IT) | PASS | 구성원 200(호출마다 다른 임시 비밀번호), 타 농가·본인·SYS_ADMIN 계정·제거된 구성원 403, 자가 재설정 경로 4종 404/405, SYS_ADMIN은 대표자만(ADR-0091 #3) |
| TC-FR-AUTH-28-07(IT) | **FAIL(후반부)** | 전반부(발급 시 같은 사용자 refresh 전부 폐기 → 401, `PASSWORD_TEMP_ISSUED`·감사 `PASSWORD_RESET`에 비밀번호·해시 없음)는 통과. 후반부 "임시 비밀번호 로그인 후 변경 전 다른 API 403"은 설계 공백 — ⑤-3 |
| TC-FR-AUTH-28-08(IT) | PASS | SYS_ADMIN만 해제, 6개 일반 역할·같은 농가 FO 403(변경 없음), `ACCOUNT_UNLOCKED`·감사 `UNLOCK`, 없는 대상 404, 비로그인 401 |
| TC-FR-AUTH-29-01(IT) | PASS | SYS_ADMIN `GET /users` 200, 이름·번호 검색 |
| TC-FR-AUTH-29-02(IT) | PASS(부분 입력만) | FO·FM·FW·SM·AM·CO → 403, 본문에 대상 정보 없음. **SA는 케이스 거부 목록에 있으나 단언하지 않음**(⑤-2) |
| TC-FR-AUTH-29-05(IT) | PASS | 농가가 다른 계정까지 사용자ID·이름·번호 뒷자리·하이픈 입력·`q`로 검색, 번호 마스킹(`010-****-1234`), 비밀번호·해시 열 없음, 조건 없음/공백/와일드카드(`%`·`_`)는 빈 결과, 100건 상한 |
| TC-FR-AUTH-29-06(IT) | PASS | FARM_OWNER 403(조건 유무 무관), 본문에 타인 정보 없음, 비활성 SYS_ADMIN 401 |

통과 23, 실패 3(26-03, 27-05, 28-07), 미실행 0. FE 케이스(26-04·05·09, 27-06·07·13, 28-04·05, 29-03·04)는 이 WO 범위 밖.

## 5. 설계 공백·불일치 (정지·보고 대상은 코드로 우회하지 않았다)

### 정지·보고(케이스↔명세 또는 설계 공백, qa/메인 처리 필요)
1. **TC-26-03·27-05 모순**: 두 케이스는 거부 역할 7종이 호출하면 403이라고 하나 API 명세 §14는 `POST /auth/signup`·`/auth/otp/send`를 `(비로그인)`으로 정의한다. 공개 엔드포인트가 로그인한 역할을 403으로 막는 것은 명세 위반이라 구현하지 않았다(TC-13-06/PD-24와 같은 유형). 케이스 재정의 또는 N/A(비로그인 전용이라 PERM 없음) 처리가 필요하다.
2. **TC-28-03·29-02 거부 목록의 역할 템플릿**: 28-03은 거부 역할에 FO·SA를 포함하지만 같은 FR의 28-01·28-06은 FO가 허용, `ACCOUNT_PASSWORD_RESET` 시드 부여도 FARM_OWNER·SYS_ADMIN이다. 29-02는 SA를 거부 목록에 두지만 29-01·29-05는 SA가 허용이다. 모순되는 입력은 단언하지 않았다(28-03: 시드에 코드가 없는 5역할 + 타 농가 FO, 29-02: SA 제외 6역할). 케이스 정정 필요.
3. **TC-28-07 후반부 — "최초 로그인 시 변경 강제"를 저장·강제할 설계가 없음**: `app_user`에 변경 필요 표시 열이 없고(DDL 001·009·010·016·017·021 확인), API 명세에 비밀번호 변경 엔드포인트가 없으며, 모든 API에 403을 거는 가드는 `auth.deps.current_user`(WO-003 소유)에 들어가야 한다. 구현자가 열·엔드포인트를 만들 수 없어 정지했다. 필요한 결정: ADR(예: `app_user.password_change_required` 열 + `POST /auth/password/change` + 변경 전 허용 API 목록) → DDL 22 후보 → `current_user` 가드 변경 요청. 임시 비밀번호 응답에는 `must_change_on_first_login: true`를 이미 실었다. 임시 비밀번호의 발급·1회 표시·토큰 폐기·감사는 구현·통과했다. 보안 영향: 변경 강제 전까지 임시 비밀번호는 발급자(대표자)가 아는 채로 계속 유효하다.

### 명세와 다른 선택(케이스 문구 기준, 보수적)
4. **`GET /users` 마스킹**: API 명세는 "`app_user.*` 목록(마스킹 없음)", TC-29-05·이 WO·ADR-0093(번호 마스킹)·사용자 지시는 마스킹이다. 마스킹으로 구현했다(비밀번호 해시 열은 어떤 경우에도 반환하지 않음). 명세 정정 또는 SCR-ACCOUNT-06 요구 확인 필요. 또 명세에 없는 `q` 쿼리 파라미터(세 열에 OR 적용)를 TC-29-05의 `?q=farm01` 때문에 추가했다.
5. **422/409 오류 코드**: 가입 422(OTP 미확인)·409(중복 user_id·번호), 사업자 시작일 422는 `core/errors.py`에 전용 코드가 없어 `VALIDATION_FAILED` + HTTP 상태 덮어쓰기 + `field_errors` 코드(`phone_not_verified`, `duplicate_user_id`, `duplicate_phone`, `before_previous_start` 등)로 처리했다. 코드 레지스트리 결정 필요(core 동결).

### 가정(PENDING_DECISIONS 등록 요청)
6. OTP 확인 후 가입 가능 시간 = **30분**(ADR-0164 제안값, `otp/service.py`의 상수 1곳). "하루 5회"는 달력일이 아니라 **직전 24시간**(더 엄격). 재발송 간격은 직전 발급 시각 기준(발송 실패 건 포함).
7. 약관 버전 라벨은 정의된 곳이 없어 `v1.0` 상수(`signup/service.py` `TERM_VERSIONS`). 마케팅 동의는 요청에 값이 있을 때만 행을 남긴다(false도 거부 기록).
8. 가입 시 `primary_role_code`는 서버 상수 `FARM_OWNER`(DDL 기본값, 표시용). 미등록 필드(역할 등)는 무시가 아니라 **400 거부**. `user_id`는 로그인과 같이 소문자·숫자 4~20자만 허용(대문자는 400, ADR-0090의 "저장 시 소문자 정규화"는 적용하지 않음 — 로그인이 대문자를 400으로 거부하는 ADR-0161 계약과 일관). 사용자 이름 1~20자(ADR-0092 제안), 비밀번호 8~256자, 이메일은 단순 형식 검사.
9. 휴대폰은 `010-XXXX-XXXX`(하이픈 선택)만 받아 **숫자만 저장**(기존 팩토리 형태와 동일). 응답·로그의 번호는 `010-****-5678`.
10. 응답 필드명(명세에 없음): 발송 `{expires_in_seconds, resend_interval_seconds}`, 확인 `{verified, signup_window_seconds}`, 임시 비밀번호 `{temporary_password, must_change_on_first_login}`, 잠금 해제 `{app_user_id, failed_login_count, locked_until}`, 목록 `{items:[...]}`(PD-26 형식), 가입 201 `{app_user_id, user_id, username}`(토큰 없음, 가입 후 로그인).
11. OTP 동작: 재발급은 미확인 이전 코드를 무효화, 확인된 행은 유지. 이미 확인된 행에 틀린 코드를 보내도 횟수를 세지 않고 확인도 파괴하지 않음(타인의 가입 진행을 막는 공격 방지). 만료·코드 없음·무효·소비는 모두 같은 400(사유 비노출), 발송기 실패는 코드 무효화 + 503. 확인 성공 시 같은 번호의 활성 `app_user.phone_verified_at`도 기록(FR-AUTH-27 "user.phone_verified_at").
12. 사업자 관리: 직전 행 종료일 = max(직전 시작일, 새 시작일 −1일)(같은 시작일 허용, 직전 시작일 이전만 422 — 명세 문구 그대로), 비교 기준은 전체 행의 최신 시작일. 종료된 행은 이력이라 수정 409. 종료일 입력 시 `is_active=false`. 공개 고지는 활성이며 시작일이 오늘(KST) 이전·종료일이 오늘 이후인 행만, `Cache-Control: public, max-age=60`. 목록은 적용시작일순 `{items}`. 직전 행의 자동 종료도 감사(UPDATE)한다. 새 행의 시작일이 미래면 그 전까지 활성 사업자가 없어 공고가 404가 될 수 있다(명세 문구 "같은 트랜잭션에서 종료"를 따른 결과).
13. 임시 비밀번호 발급 권한: `ACCOUNT_PASSWORD_RESET`은 PD-27 #3대로 전역 집합이 아니어서 SYS_ADMIN이 소속 없이는 통과하지 못한다. ADR-0091 #3(대표자가 비밀번호를 잊으면 SYS_ADMIN이 재설정)을 위해 모듈 안에서 `primary_role_code=SYS_ADMIN`(활성)+시드 부여 확인 후 **농가 대표자(`farm_business.representative_user_id`)에게만** 허용했다. 대상이 본인·SYS_ADMIN 계정·비활성(409)이면 거부. 잠금 해제는 본문·사유 없음(명세 "본문 없음"), 감사 사유는 고정 문구. 발급·해제는 `IdempotentRoute` 대상이 아님(§0.5.3 목록 밖).
14. 같은 번호에 이미 계정이 있어도 `POST /auth/otp/send`는 동일하게 성공한다(번호 존재 비노출). 가입 시점의 409로만 드러난다. FE 케이스 26-09(포커스 아웃 시 사용자 ID 중복 확인)에는 가입 전 중복 확인 엔드포인트가 명세에 없다 — WO-111에서 설계 공백으로 다뤄야 한다.

## 6. 공유 파일 변경 요청 / 다음 WO 메모
- 공유·동결 파일 변경 요청: (a) ⑤-3 해결 시 `backend/app/modules/auth/deps.py::current_user`에 비밀번호 변경 필요 가드(결정 후), (b) ⑤-5 오류 코드 레지스트리(`core/errors.py`) 결정. 지금은 없음.
- WO-111(FE): 가입 흐름은 `send → verify → signup` 순서, 발송 한도(429 `RATE_LIMITED`), 확인 실패는 400 `VALIDATION_FAILED`(field `code`), 미확인 가입 422(field `phone_number`), 중복 409(field `user_id`/`phone_number`). 사용자 목록의 휴대폰은 마스킹 그대로 표시.
- 운영 사전 조건(Gate 5): DDL 21 운영 적용, 실 SMS 어댑터(현재 production에서는 스텁을 거부하므로 OTP 발송이 500으로 실패 — 의도된 fail-closed), `SMS_API_KEY`·`SMS_SENDER_NUMBER`·`APP_ENV` 환경변수(값은 저장소 밖).
- 병렬 WO-101의 `SYS_ADMIN_GLOBAL_PERMISSIONS` 확장으로 `test_authz_sys_admin_global.py`의 고정 기대 집합이 깨졌다(위 ③). 메인/qa가 정리.
- 재사용: `tests/backend/factories/wo103_fixtures.py`의 `sms`(StubSmsSender)·FakeClock 픽스처, `signup_support.py`의 `verified_phone`.

## 7. Evidence
커밋 없음(PD-05: 웨이브 종료 시 메인 세션이 커밋·해시 기재). JUnit: `reports/junit-it-signup.xml`(최초 실행 `reports/first-run-wo103-before-impl.xml`).

## 8. 남은 일
- qa: 26-03·27-05 재정의(⑤-1), 28-03·29-02 역할 목록 정정(⑤-2), 독립 검증.
- 메인 세션: ⑤-3(변경 강제 ADR·DDL·API 명세·current_user 가드)·⑤-4(GET /users 마스킹)·⑤-5(오류 코드)·⑤-6~14 가정을 PENDING_DECISIONS에 등록. ⑤-3 해결 후 TC-28-07 완료.
