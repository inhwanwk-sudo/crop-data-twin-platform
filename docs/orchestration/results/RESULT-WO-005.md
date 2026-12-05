# RESULT-WO-005 — 공통 기반 (audit_log 기록기, 취소·비활성, reason 검증, 낙관적 잠금, close_period 가드) + QA-D-003 기동 배선

## ① 요약
**PASS(자기 보고, qa 독립 검증 전).** 공통 기전 5종을 만들고 통합·단위 테스트가 통과했다. 이 WO는 FR·TC 완료를 주장하지 않는다(테스트 이름에 `TC-` 없음). 추가 작업 QA-D-003: `create_app`이 기동 단계에서 `settings.validate_jwt_key()`를 호출한다.

| 완료 조건 | 결과 | 근거 |
|---|---|---|
| 사유 누락 400 | PASS | `require_reason`: 누락·공백·비문자열 → 400 VALIDATION_FAILED, field_errors=[reason]. 취소 헬퍼도 사유 없으면 아무것도 바꾸지 않음 |
| 동시 수정 409 | PASS | `assert_unmodified`: FOR UPDATE 후 비교. 두 스레드 시나리오(첫 쓰기 커밋 후 둘째가 409 CONCURRENT_UPDATE) 포함 |
| 마감 월 409 + 재오픈 안내, 재오픈 후 통과 | PASS | 월 마감·시즌 마감·둘 동시·타 농가/타 월 비잠금·`is_active=FALSE` 통과. 메시지에 재오픈·요청·대표자·승인, 권한 오류 문구 없음 |
| audit_log 전후값 JSONB | PASS | before/after/reason/performed_by/actor_role 저장 확인, UUID·Decimal·datetime 직렬화 |
| 같은 트랜잭션 롤백 시 감사도 롤백 | PASS | 롤백 후 다른 연결에서 0건, 커밋 시 1건 |
| 물리 삭제 헬퍼 없음 | PASS | 소스에 DELETE FROM/TRUNCATE 없음, delete 이름 없음 |
| 기동 시 키 검증(QA-D-003) | PASS | 키 없음·짧은 키 → ConfigError(키 값은 메시지에 없음), 강한 키 → 기동 |
| `ruff check backend`, `mypy backend/app/core` | PASS | All checks passed / no issues |

## ② 변경 파일
- 신규 `backend/app/core/audit.py`(`record`, `to_jsonable`), `cancel.py`(`require_reason`, `cancel_with_columns`, `deactivate`, `cancel_with_status`, `tables_with_cancel_columns`), `concurrency.py`(`assert_unmodified`, `check_ident`), `close_guard.py`(`assert_open`, `year_month_of`), `README.md`(사용법).
- 신규 테스트: `tests/backend/unit/core/test_core_common_mechanisms.py`, `tests/backend/integration/core/{conftest,test_core_audit,test_core_cancel,test_core_concurrency_and_close_guard}.py`.
- **수정 가능 경로 밖(지시에 따른 최소 변경)**: `backend/app/main.py`(`create_app`에서 `validate_jwt_key()` 호출 3줄), `tests/backend/unit/core/conftest.py`(WO-002 core 테스트용 `settings`에 실행마다 난수 키 추가), `tests/backend/integration/auth/test_auth_login.py`(`test_missing_signing_key_fails_closed`: 기동은 유효 키로 하고 생성 후 `app.state.settings`의 키를 None으로 바꿔 요청 시점 fail-closed 단언을 유지). 단언은 약화하지 않음.
- DDL·PRD·API·화면·Permission·matrix·test_cases·DECISIONS 수정 0건. `.env` 값 출력·기록 0건, farm_db public 접근 0건(모든 DB 작업은 `test_<hex>` 임시 스키마, 종료 시 DROP, orphan 0).

## ③ 실행 명령과 결과
- 최초 실행(구현 전): `python -m pytest tests/backend/unit/core/test_core_common_mechanisms.py tests/backend/integration/core -p no:cacheprovider -q --junitxml=reports/first-run-core-before-impl.xml` → **55 failed, 1 passed**(모듈 없음 등).
- 최종: `python -m pytest tests/backend/unit/core tests/backend/integration/core -p no:cacheprovider --junitxml=reports/junit-core.xml` → **90 passed, 0 failed, 0 skipped**. auth 회귀 46 passed. 전체 `tests/backend/unit tests/backend/integration`(WO-004b 포함) 191 passed. `ruff check backend` 0, `mypy backend/app/core backend/app/modules/authz` 0, `trace_check`(dry-run) 결함 0, sweep orphan 0.

## ④ TC 통과표
해당 없음(공통 기반, TC 주장 없음).

## ⑤ 설계 공백·불일치 (PENDING_DECISIONS 등록 요청, 보수적 기본값으로 진행)
1. **`audit_log.entity_id`가 UUID**: 문자열 PK 엔터티(`crop_cycle`의 `crop_cycle_id`, ADR-0006/0050)는 기록 불가. 작형 정정·취소·마감 감사(WORK-09, AUTH-20~22)를 어떻게 남길지(예: entity_id를 다른 UUID로 대체 또는 컬럼 확장) 결정 필요. 지금은 UUID만 받는다.
2. **`action_type` 값 집합**: 명세는 `UPDATE|CANCEL`만 명시. 판매확정·정산확정·마감·재오픈(ADR-0007/0020)의 코드값은 미정이라 대문자 코드 형식만 검증하고 값은 막지 않았다. 값 목록 확정 필요.
3. **상태 방식 취소의 감사 action**: 상태·`is_active` 취소는 `CANCEL`로 기록(명세 §0 취소 규칙). 비활성화를 `UPDATE`로 볼지는 설계에 없음.
4. **취소 헬퍼가 `updated_at` 갱신**: 컬럼이 있는 표만 `now()`로 갱신(낙관적 잠금 일관성). 명세에 명시 없음.
5. **마감 연월 판정**: 새 규칙을 만들지 않고 호출 WO가 `year_month`를 넘기도록 했다(작업일·판매일·입금일·정산은 연결 판매의 `sold_at`).

## ⑥ 공유 파일 변경 요청 / 다음 WO 메모
- W0 이후 core 동결. 다음 WO는 `backend/app/core/README.md`의 순서(권한 → assert_open → assert_unmodified → 변경 → audit)를 따른다.
- 통합 테스트 fixture 제약: core 함수는 SQLAlchemy Connection 전용(psycopg2 아님).
- 개발 서버는 `.env`의 JWT 키가 32자 미만이면 기동하지 않는다(의도).

## ⑦ Evidence
커밋 없음(PD-05). JUnit: `reports/junit-core.xml`, 최초 `reports/first-run-core-before-impl.xml`, 전체 `reports/junit-wo005-wo004b-all.xml`.

## ⑧ 남은 일
qa 독립 검증, ⑤의 결정(PD 등록), 실제 쓰기 엔드포인트(W1~)에서 사용 시 재확인.
