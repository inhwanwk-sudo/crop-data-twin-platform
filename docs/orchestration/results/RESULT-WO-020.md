# RESULT-WO-020 — DDL 21 초안 검증과 audit 분기 (ADR-0164)

판정: **PASS** (운영 farm_db 미접근 — 러너의 public 불변 가드만 사용, DDL 21 운영 적용 없음, DDL·명세·케이스·matrix·DECISIONS 무수정)

## 1. DB 테스트 갱신 (테스트 우선)
- `tests/backend/db/test_db_schema_cases.py`
  - TC-DB-01: 001+004~018 = 76 (그대로), 전체 빌드 001+004~021 = **78**. 구성: 76 + DDL19 `idempotency_key` + DDL21 `phone_otp`; DDL 20은 제약/트리거만, DDL 21의 audit_log·observation_photo는 열 추가뿐이라 테이블 수 불변. 차집합이 정확히 `{idempotency_key, phone_otp}`임을 단언. 적용 이력 번호 = 001, 004~021.
  - TC-DB-08: DDL 21 강제 재적용 -> `error_rolled_back`(phone_otp 중복), `schema_dump`·`row_counts` 불변 단언 추가.
- 신규 `tests/backend/db/test_db_ddl21.py` (TC-ID 미부여: test_cases.csv에 DDL 21 케이스가 아직 없음 -> qa 정정 필요)
  - phone_otp: 열 집합(평문 코드 열 없음), 인덱스 `idx_phone_otp_phone_issued(phone_number, issued_at)`, 기본 유효 3분, `attempt_count>=0`, `expires_at>issued_at`(같음·역전 거부), `consumed_at`은 `verified_at` 필요(INSERT·UPDATE 양쪽).
  - audit_log: 둘 다 채움 거부, 둘 다 비움 거부, entity_id만/entity_ref만 허용, 기존 형태 행(entity_id만) 호환, entity_id NULL 허용·entity_ref text.
  - observation_photo: 3개 열 존재·타입, cancelled_at만 있으면 INSERT/UPDATE 거부, 사유 있으면 허용.
- 러너 도큘/주석 범위 표기만 "001, 004..021"로 변경(`backend/app/db/migrate.py`, `devschema.py`, idempotency conftest). 러너 동작 변경 없음(번호 정렬 자동 포함).

## 2. core/audit.py 분기
- `record(conn, entity_type, entity_key, ...)`: `uuid.UUID` 또는 UUID 형식 문자열 -> `entity_id`; 그 외 비어있지 않은 문자열(crop_cycle_id 등) -> `entity_ref`; None/빈 문자열/기타 타입은 `ValueError`(DB에 도달하지 않음). 기존 호출부(cancel.py, nav_menu/router.py)는 위치 인자라 수정 없음, 회귀 없음.
- 테스트: 단위 `tests/backend/unit/core/test_core_common_mechanisms.py`(split_entity_key), 통합 `tests/backend/integration/core/test_core_audit.py`(문자열 키 -> entity_ref, UUID -> entity_id, UUID 문자열, 잘못된 키 거부·행 0, 롤백 동반).
- `backend/app/core/README.md` 해당 문구 갱신.

## 3. 실행 결과
```
python -m pytest tests/backend/unit tests/backend/integration tests/backend/db -q
433 passed, 1 warning in 164.72s   (db 하위 44 passed, DDL21 신규 5건 포함)
ruff check backend tests/backend   -> All checks passed!
mypy backend/app  (루트)           -> Success: no issues found in 48 source files
cd backend && mypy app             -> Success: no issues found in 48 source files
```
(경고 1건은 기존 starlette TestClient/httpx deprecation.) DB 세션 가드 `public_unchanged` 통과(전후 건수 동일).

## 4. 설계 공백 / 보고 사항
1. **DDL 21 자체 문제는 발견되지 않음**(빌드·제약·재적용 모두 기대대로).
2. `audit_log` 인덱스 `idx_audit_log_entity(entity_type, entity_id)`만 있고 `entity_ref` 조회용 인덱스가 없다. crop_cycle 감사 이력 조회(FR-AUTH-25)가 늘면 `(entity_type, entity_ref)` 부분 인덱스가 필요할 수 있음(성능, 결정 필요 시 ADR/DDL 22 후보). 지금은 영향 작음.
3. `core/cancel.py`는 `pk_value: uuid.UUID`로 타입이 좁다(이번 WO 범위 밖이라 미수정). crop_cycle 취소 구현(W-단계) 시 `uuid.UUID | str`로 넓혀야 `entity_ref` 경로를 탈 수 있음.
4. `test_cases.csv`에 DDL 21 케이스(phone_otp/audit entity_ref/observation_photo 취소)가 없어 신규 테스트는 TC-ID 없이 둠 -> qa 카탈로그 정정 시 매핑 필요. 기존 TC-DB-01 문구의 "77" 등 기대값은 qa가 별도 정정.
5. 운영 `farm_db`에는 DDL 21 미적용 상태이므로 `audit.record`의 entity_ref 경로는 운영 DB에서 Gate 5 적용 전까지 동작하지 않는다(ADR-0164 §4 계획대로).

## 수정 파일
- tests/backend/db/test_db_schema_cases.py, tests/backend/db/test_db_ddl21.py(신규)
- tests/backend/unit/core/test_core_common_mechanisms.py, tests/backend/integration/core/test_core_audit.py, tests/backend/integration/core/idempotency/conftest.py(docstring)
- backend/app/core/audit.py, backend/app/core/README.md, backend/app/db/migrate.py, backend/app/db/devschema.py(docstring)
