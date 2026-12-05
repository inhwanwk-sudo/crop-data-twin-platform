# RESULT-WO-103c — qa 보안 결함 대응(QA-D-022·023·025·027)과 정정 케이스 재작성 (FR-AUTH-26~28, ADR-0169)

## 1. 요약
**PASS(자기 보고, qa 재검증 전).** 영향 폴더(`integration/signup`·`user_admin`·`auth`, `tests/backend/db`, `tests/qa`) 실행 결과 **265건 중 264 통과**, 1건(`test_db_ddl21.py`의 `phone_otp` 열 집합)은 DDL 24 열 반영으로 수정해 재실행 5 passed. 전체 테스트는 시간상 돌리지 않았다(요청대로 영향 폴더만). `ruff check backend tests/backend` 내 파일 0건(남은 1건은 다른 에이전트의 `integration/variety/test_variety_patch_partial.py` import 정렬), `mypy backend/app` → Success(100 files). 매트릭스·케이스·DDL 기존 파일·명세·DECISIONS 수정 0건, 운영 farm_db public 접근 0건.

| 항목 | 결과 |
|---|---|
| ① QA-D-022 임시 비밀번호 대상 제한 | 완료 — 대상의 활성 소속이 **모두** 호출자(FARM_OWNER로서 가진) 농가에 속할 때만 허용. 재현 시나리오(농가 A 대표가 농가 B 소유자·A 컨설턴트 X 재설정) → 403·해시 불변·감사 없음, X는 기존 비밀번호로 로그인됨. A만 소속·B에서 REMOVED는 200, 두 농가 소유자가 둘 모두 소속 대상 재설정은 200, A만의 소유자는 403. SYS_ADMIN은 대표자에게만(유지) |
| ② QA-D-023 signup_token | 완료 — DDL 24 초안 필요(아래 §3) |
| ③ QA-D-025 OTP 발송 IP 제한 | 완료 — 로그인과 같은 `SlidingWindowLimiter`(`app.state.auth_rate_limiter`), 키 접두사 `otp-send:`, IP당 분당 20회, 21번째 429·61초 뒤 허용 |
| ④ QA-D-027 가입 감사 | 완료 — `audit_log`(`app_user`, `SIGNUP`, 수행자=본인), 번호·이메일·비밀번호·해시 없음 |
| ⑤ 재작성 테스트 | 완료(아래 §4). 약화 없음, TC-ID 마크 유지 |
| ⑥ 린트·타입 | 통과(위) |

## 2. 변경 파일
- `backend/app/modules/otp/service.py`(토큰 발급·해시), `otp/router.py`(verify 응답 `signup_token`, send IP 제한)
- `backend/app/modules/signup/schemas.py`(`signup_token` 필수 20~128자), `signup/service.py`(토큰·번호·용도·30분·미소비로 조회, 가입 감사)
- `backend/app/modules/user_admin/service.py`(대상 제한)
- 신규 `database/ddl/024_draft_adr0169_signup_token.sql`(초안, 운영 미적용)
- 테스트: `integration/signup/signup_support.py`(TOKENS), `test_signup.py`, `test_otp.py`, `integration/user_admin/test_password_unlock.py`; 최소 범위 `tests/backend/db/test_db_schema_cases.py`(적용 파일 범위 024, 테이블 수 78 불변), `tests/backend/db/test_db_ddl21.py`(`phone_otp` 열 집합에 DDL 24의 `token_hash`·`token_purpose`)

## 3. DDL 24 초안(DDL 기존 파일 수정 없음)
`phone_otp`의 기존 열로는 토큰 해시를 둘 곳이 없어 새 파일로 추가했다. 임시 스키마 001·004~024 빌드는 TC-DB 케이스와 모든 통합 테스트가 통과해 검증됨.
- `token_hash TEXT`(SHA-256 해시, 평문 저장 없음), `token_purpose TEXT`(`SIGNUP`/`PASSWORD_RESET`), CHECK 둘은 함께 NULL/NOT NULL, 부분 유일 인덱스 `uq_phone_otp_token_hash`.
- 번호는 행의 `phone_number`, 유효 30분·1회 소비는 기존 `verified_at`·`consumed_at`으로 판정. 같은 코드의 재확인은 새 토큰으로 교체(이전 토큰 무효).
- 동작: `POST /auth/otp/verify` 200 응답에 `signup_token`(256비트 난수 43자). `POST /auth/signup`에 `signup_token` 필수(누락 400, 틀린·타 번호 토큰·만료·소비된 토큰 422 `UNPROCESSABLE`). **본인 비밀번호 재설정(`PASSWORD_RESET` 용도)은 이 서비스에 해당 엔드포인트가 아직 없어 열(용도)만 준비**하고 구현하지 않았다.
- 메인 세션: ADR-0169 명세 반영 후 DDL 24 운영 적용은 Gate 5. FE(WO-111) 가입 흐름은 send → verify(토큰 보관) → signup(토큰 전송).

## 4. 테스트 재작성·추가
- `test_signup.py::test_signup_is_public_and_the_caller_role_changes_nothing`(구 `…403_literal_case_text`, TC-26-03): 7역할(소속 있는 6역할 + SYS_ADMIN) 로그인 상태로 모두 201, 새 계정 membership·역할 0·SYS_ADMIN 아님, 호출자 계정·세션·역할 불변, 미정의 필드(`primary_role_code`·`farm_business_id`) 400·계정 미생성.
- `test_otp.py::test_send_is_public_and_the_caller_role_changes_nothing`(구 `…403_literal_case_text`, TC-27-05): 7역할 200(코드·번호 미노출), 같은 번호 비로그인·다른 역할 재호출 429, 다른 번호 비로그인 200.
- 추가: 토큰 요구·번호 결속·소비·30분 만료(TC-26-06), verify 토큰 재발급·해시만 저장, IP당 20회 제한, 가입 감사, QA-D-022 회귀(TC-28-06).
- 기존 가입 테스트는 헬퍼가 토큰을 보관·전송하도록 갱신(기대값 불변). 가입 422/409 코드는 이전 WO-103b 그대로.

## 5. 이번 범위 밖 항목(다른 에이전트 몫, RESULT-WO-116 §backend 목록만 기록)
- 초대: `integration/invitation/test_invitation_respond.py`의 11-05(reason 생략 200, 빈 값·공백·비문자·500자 초과·여분 필드 400)·11-06 재작성, QA-D-024 초대 역할 상한.
- PATCH 9건(MASTER-01-05·10·12, 02-05, 05-02, 07-03, FIELD-02-02, 03-02, 04-03) 명시적 null 400, MASTER-01-22(cancel 후 `?selectable=true` 제외), FIELD-03-07(reason 없이 400·SA 계정 내 역할 403), CONSENT 3건 reason 비문자 400, AUTH-14-02(거부 호출 조회 감사 없음)·AUTH-15-01(business_type 누락·FARM_STARTUP_PREP 400, 이미 정식 409)은 farm_business·consent·field·master_code 소유 에이전트 몫이라 건드리지 않았다.
- QA-D-026은 ADR-0169로 수용(변경 없음). QA-D-021(인라인 권한 `permission_code` 속성)·QA-D-024는 core/invitation 소관.

## 6. 가정·메모
- send의 IP 제한은 로그인과 같은 프로세스 메모리 저장소(QA-D-001의 프록시 IP 규칙은 그대로 Gate 5 과제). 테스트 클라이언트 IP는 비 IP 값이라 키가 `unknown`으로 합쳐진다.
- verify에는 IP 제한을 두지 않았다(ADR-0169 #4는 send만).
- Evidence: 커밋 없음. JUnit `reports/junit-it-wo103c.xml`(265건 1 실패 → 위 열 집합 수정 후 해당 파일 5 passed).
