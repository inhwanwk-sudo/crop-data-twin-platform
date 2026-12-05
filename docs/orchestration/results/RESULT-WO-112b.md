# RESULT-WO-112b — 계정 화면 지원 API(ADR-0170) + SYS_ADMIN 전역 접근 보완(ADR-0171)

## ① 요약
자기 보고, qa 독립 검증 전. ADR-0170의 조회 3종과 `/auth/me.user.primary_role_code`, ADR-0171의 `/auth/me.global_permissions`와 임시 비밀번호 발급 경로 정정을 구현했다. 테스트를 먼저 작성해 실패를 저장한 뒤 구현했다.

## ② 변경 파일
- `backend/app/core/permissions.py`: `require_permission(..., platform_admin_read=True)` 옵트인 추가(GET 전용, 이름이 지정된 농가 1개를 소속 없이 읽는 플랫폼 SYS_ADMIN). 기본값 꺼짐이라 기존 라우트 동작은 불변.
- `backend/app/modules/farm_business/{router,service}.py`: `GET /farm-businesses/{id}/members`.
- `backend/app/modules/verification/{router,service}.py`: `GET /farm-businesses/{id}/verifications`, `GET /verifications`.
- `backend/app/modules/auth/{me,schemas}.py`: `user.primary_role_code`, `global_permissions`.
- `backend/app/modules/user_admin/service.py`: `_reset_scope`가 primary_role_code SYS_ADMIN 호출자를 소속과 무관하게 SYS_ADMIN 경로로 판정.
- 테스트: `tests/backend/integration/farm_business/test_farm_business_members.py`(신규), `tests/backend/integration/verification/test_verification_list.py`(신규), `tests/backend/integration/auth/test_auth_me.py`(기대 갱신 + 신규 2), `tests/backend/integration/user_admin/test_password_unlock.py`(회귀 2 추가).
- 수정하지 않음: DDL, 명세, 케이스, matrix, DECISIONS, `tests/qa`, frontend.

## ③ 권한 근거(시드 확인)
시드(DDL 18)에 `ACCOUNT_VIEW`는 없다. ACCOUNT 도메인 코드는 CONVERT, CREATE, INVITE, MANAGE, VERIFY, PASSWORD_RESET, UNLOCK뿐이다.
- **구성원 목록**: `AUTH_ROLE_GRANT`(시드 보유: FARM_OWNER, SYS_ADMIN, 역할 부여 화면의 데이터이며 ADR-0163 전역 집합에 이미 포함). `ACCOUNT_MANAGE`(FO, ACCOUNT_MANAGER)를 쓰면 SYS_ADMIN 전역 경로가 `tests/qa` 권한 매트릭스(코드 보유자만 통과)와 충돌하고, 매트릭스는 수정 금지라 이 코드를 택했다. **결과적으로 ACCOUNT_MANAGER는 구성원 목록을 못 본다.** ACCOUNT_MANAGER에게도 열려면 별도 조회 코드(예: ACCOUNT_VIEW) 신설 결정이 필요하다(결정 사항, 구현자가 임의로 만들지 않음).
- **농가 검증 목록**: `ACCOUNT_VERIFY`(FO, ACCOUNT_MANAGER).
- **전역 대기 목록**: 플랫폼 SYS_ADMIN(`primary_role_code`)만. 라우트 린터 규칙(R3)용으로 게이트에 `permission_code = ACCOUNT_VERIFY` 속성을 부여했다(`GET /farm-businesses` 목록 게이트와 같은 패턴: `farm_business_id` 쿼리를 지정하면 그 계정의 ACCOUNT_VERIFY 판정으로 바뀌고 SYS_ADMIN 지름길 없음).
- `core/permissions.py` 변경은 ADR-0163 집합 확장이 아니라 "농가 지정 GET의 SYS_ADMIN 읽기" 옵트인이다. 기존 집합은 농가를 지정하지 않은 호출에만 적용돼 구성원 목록(경로에 농가 id)에 쓸 수 없었다.

## ④ 응답 형태와 가정(외부 동작)
- 구성원: `{items:[{app_user_id, user_id, display_name, phone_number(마스킹 010-****-1234), status, roles:[{user_farm_role_id, role_code, status, granted_at}]}]}`. ADR 형태에 `phone_number`, `user_farm_role_id`, `granted_at`를 덧붙였다(역할 회수 경로 `/users/{id}/roles/{user_farm_role_id}/revoke`가 이 id를 요구). 구성원 `status`: INVITED/REMOVED 그대로, 비활성 사용자는 INACTIVE, 그 외 ACTIVE. 역할 `status`: ACTIVE 또는 REVOKED(이력 포함, 한 사용자의 두 역할은 합치지 않음).
- 검증 목록: `{items:[{verification_id, farm_business_id, verification_type, external_id_value_masked, verification_status, requested_by(app_user_id), requested_by_user_id, requested_at, processed_by, processed_by_user_id, processed_at}]}`, 최신순. 요청자는 CREATE 감사 행의 행위자(PD-104). 식별번호 원문은 저장도 응답도 없다(자기신고는 마스킹값도 null). 조회 감사 없음(식별정보 조회가 아님, 테스트로 audit_log 불변 확인).
- 전역 대기 목록: SELF_DECLARATION만(SYS_ADMIN이 결정할 수 있는 유형만 노출, 최소 노출), `business_name` 추가, `status` 기본 PENDING, 잘못된 값 400.
- 존재하지 않는 계정: 소속 없는 일반 사용자는 403(존재 힌트 없음), 플랫폼 SYS_ADMIN은 404.
- `/auth/me`: `user.primary_role_code`는 저장값 그대로(판정에 미사용), `global_permissions`는 활성 `primary_role_code=SYS_ADMIN` 사용자에게만 ADR-0163 집합 ∩ 시드의 SYS_ADMIN 부여 코드, 그 외 빈 배열. 토큰에 역할 없음 유지. 역할 행만 SYS_ADMIN이고 계정 속성이 다른 사용자는 빈 배열(테스트).

## ⑤ 실행 결과
- 최초(구현 전) 실행: `reports/first-run-wo112b-before-impl.xml`(43 실패/11 통과), `reports/first-run-wo112b-adr0171-before-impl.xml`(9 실패, 이후 구현).
- 최종: auth + user_admin + `tests/qa`: **131 passed**(`reports/junit-it-wo112b-adr0171.xml`). 앞선 farm_business/verification/auth 실행 340 passed, 실패 8은 `/auth/me` 응답 모델에 필드 누락(수정 후 19 passed). authz + unit: 157 passed. `tests/qa`(라우트 린터·권한 매트릭스): 29 passed(ADR-0170 반영 후), 131 중 포함분도 통과.
- `ruff check backend tests` 통과, `mypy backend/app` 0건.
- DB는 임시 스키마만 사용, 운영 public 접근 없음.

## ⑥ 테스트-TC 연결
해당 엔드포인트의 TC는 카탈로그에 없다(ADR-0170·0171이 카탈로그 승인 뒤 결정). `@trace`로 FR만 연결: 구성원 FR-AUTH-01·09, 검증 목록 FR-AUTH-08·10·17, `/auth/me` FR-AUTH-13, 임시 비밀번호 FR-AUTH-28. TC 신설·재지정은 qa 몫.

## ⑦ 후속
- API 명세 반영은 설계 담당(ADR-0170·0171 주석은 명세에 있음, 응답 필드 상세 갱신 필요).
- ACCOUNT_MANAGER의 구성원 조회 허용 여부(조회 코드 신설) 결정 필요.
- 프런트: WO-112c(구성원·검증 목록 연동, 응답의 `user_farm_role_id` 사용), WO-111b(`global_permissions` 셸 가드).
