# ADR-0164 초안 — DDL 21: OTP 발급 이력 테이블, 감사로그 문자열 키 참조, 관찰 사진 취소 열

> 상태: **초안(메인 세션이 DECISIONS.md에 등록 요청)**. 사용자 지시(2026-11-19: 구현 중 승인 사항은 권장안으로 자동 승인)에 따라 권장안 그대로 Accepted 처리 후 `database/ddl/021_draft_adr0164.sql`(임시 스키마 검증, 운영 적용은 Gate 5)을 만들면 된다. 작성: product-planning-manager, 2026-11-19. **기술 승인(스키마 형태) 대상**이며, 계획자는 DDL을 직접 만들지 않는다.
> 근거: W1 계획 중 확인한 설계 공백 3건. W1 WO-103은 ①이 선행, W2 WO-201(작형)은 ②가 선행, W4(WO-401·402)는 ③이 선행이다.

## ADR-0164. DDL 21 — `phone_otp`(OTP 발급 이력), `audit_log.entity_ref`(문자열 키 감사), `observation_photo` 취소 열

- **상태**: Proposed
- **결정일**: 확인 필요
- **결정자**: 확인 필요
- **관련 소스**:
  - `database/ddl/009_draft_adr0081_0087.sql` 120~125행(주석 처리된 `phone_otp` 초안), `database/ddl/001_create_tables.sql` `audit_log`·`observation_photo`
  - `docs/orchestration/results/RESULT-WO-005.md`(audit_log.entity_id UUID 한계), `docs/DECISIONS.md` ADR-0163 결정 4
- **관련 ADR**: ADR-0093(OTP 규칙), ADR-0092, ADR-0081, ADR-0020(감사), ADR-0057(취소 열), ADR-0157 §2, ADR-0163
- **대체 ADR**: 없음

### 문맥

1. ADR-0093은 OTP 6자리·유효 3분·재발송 1분 간격 하루 5회·확인 실패 5회 시 무효화를 정했으나, 발급 이력 테이블은 "발송 사업자 확정 후 추가"로 DDL 9에서 주석 처리되었다. `FR-AUTH-27` 구현(WO-103)에는 발급·확인·재발송 한도·확인 완료 표시를 저장할 곳이 필요하다.
2. `audit_log.entity_id`가 `UUID NOT NULL`이라 문자열 기본키 `crop_cycle.crop_cycle_id`의 정정·취소를 감사할 수 없다(FR-AUTH-25: 모든 정정·취소는 감사 기록).
3. ADR-0163 결정 4: 생육·병해충 사진(`observation_photo`)은 취소 열이 없어 "취소된 사진 404"를 지킬 수 없다. W4 전에 처리하기로 했다.

### 결정 (제안)

1. **`phone_otp`**: 열 `otp_id`(UUID PK), `phone_number`(TEXT NOT NULL), `code_hash`(TEXT NOT NULL, 해시 저장·평문 금지), `issued_at`, `expires_at`(발급+3분), `attempt_count`(INT NOT NULL DEFAULT 0), `invalidated_at`(확인 실패 5회·재발급 시), `verified_at`(확인 성공 시각, NULL 허용), `consumed_at`(가입 요청이 이 확인을 사용한 시각, NULL 허용 — 한 번 쓰면 재사용 불가), `created_at`. 인덱스 `(phone_number, issued_at)`(재발송 간격·일 5회 계산용). 휴대폰번호 마스킹은 로그·응답에서 앱이 한다. 가입(`POST /auth/signup`)은 같은 번호의 `verified_at` NOT NULL·`consumed_at` NULL·확인 후 유효시간 이내(예: 30분 — **값은 제안**)인 행이 있어야 하며 가입 성공 시 `consumed_at`을 채우고 `app_user.phone_verified_at`을 기록한다. 물리 삭제 금지 원칙(ADR-0019)의 예외로 두지 않고, 보관·정리는 ADR-0082 일반 로그 기준에 따른다.
2. **`audit_log.entity_ref`**: `entity_ref TEXT` 열을 추가하고 `entity_id`를 NULL 허용으로 바꾼 뒤 CHECK로 둘 중 정확히 하나만 채우게 한다(`num_nonnulls(entity_id, entity_ref) = 1`). 기존 행은 모두 `entity_id`를 가지므로 영향 없음. 문자열 키 엔터티(`crop_cycle`)는 `entity_ref`에 기록한다. `core/audit.py`는 UUID면 `entity_id`, 문자열이면 `entity_ref`로 분기한다.
3. **`observation_photo` 취소 열**: `cancelled_at`, `cancelled_by`(→ `app_user(app_user_id)`), `cancel_reason` 추가 + CHECK(`cancelled_at IS NULL OR cancel_reason IS NOT NULL`) — `work_log_photo`(DDL 9)와 같은 패턴(ADR-0057).
4. 적용: 임시 스키마(`test_<난수>`)에서 001·004~021 빌드와 TC-DB 케이스(건수 기대값 갱신 필요: 업무 테이블 +1)로 검증하고, 운영 `farm_db` public 적용은 Gate 5 시작 시 별도 승인(ADR-0159와 같은 방식).

### 결정 이유

- 규칙(ADR-0093·ADR-0019)은 이미 정해져 있고 저장 위치만 비어 있어, 구현자가 임의로 만들지 않게 구현 전에 확정한다.
- 정정·취소 감사는 FR-AUTH-25와 NFR-21의 핵심이다. 작형만 감사에서 빠지면 안 된다.

### 영향

- DDL 21 초안 추가. 테이블 수 77→78(임시 스키마 기준), `TC-DB-01`·`TC-DB-09` 계열의 테이블 수 기대값과 `audit_log` 제약 관련 케이스를 qa가 정정(원문 보존·사유 기록)한다.
- API 명세 변경 없음. 위험: 위 확인 후 유효시간(30분)은 제안값이므로 변경 시 1곳(상수).

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 변경 없음
- [x] 데이터 모델·데이터 사전 — DDL 21 초안
- [ ] API·화면 문서 — 변경 없음
- [x] 설정·코드 — `core/audit.py`, WO-103, WO-201, W4 사진 WO
- [x] 테스트 — TC-DB 건수 기대값

### 검증 방법

임시 스키마에서 001·004~021 빌드 오류 0. OTP: 3분 만료·재발송 1분 간격·일 5회·실패 5회 무효화·확인 후 1회 소비. 감사: UUID·문자열 키 각각 기록되고 둘 다 채운 행·둘 다 비운 행은 거부. 사진: 취소 사유 없는 취소는 거부.
