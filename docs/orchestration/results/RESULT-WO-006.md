# RESULT-WO-006 — Idempotency-Key 미들웨어 (DDL 19)

## 1. 요약
**PASS** (완료 조건 2개 모두 충족). FR/TC 완료 주장 없음(공통 기반). 8개 시나리오 + 보조 케이스 42건 통과.

## 2. 변경 파일 (수정 가능 경로 밖 변경 2건: 아래 표시)
- 신규 `backend/app/core/idempotency.py` — `IdempotentRoute`(route_class), `IdempotencyStore`, `sweep(conn, now)`, `request_hash`, `validate_key`
- 신규 `tests/backend/integration/core/idempotency/conftest.py`, `test_idempotency_key.py`
- 수정 `backend/app/core/README.md` (사용법 절 추가 — WO 5단계가 요구, 수정 가능 경로 목록 밖이라 명시)
- 수정 `docs/orchestration/wo/WO-006.md` (진행 로그 한 줄 — HANDOFF 규약, 경로 밖이라 명시)
- 생성물: `reports/first-run-idemp-before-impl.xml`, `reports/junit-idemp.xml`, `reports/junit-idemp-full.xml`
- DDL·명세·케이스 수정 없음. 새 패키지 설치 없음. 운영 `public` 접근·DDL 19/20 적용 없음(임시 스키마 `test_<hex>`만, 종료 시 DROP).

## 3. 실행 명령과 결과
- 구현 전 최초 실행: `python -m pytest tests/backend/integration/core/idempotency -p no:cacheprovider --junitxml=reports/first-run-idemp-before-impl.xml` → 42 error (모듈 없음).
- 구현 후: `... --junitxml=reports/junit-idemp.xml` → **42 passed, 0 failed, 0 skip**. 재실행 5회 연속 42 passed(경쟁 테스트 20회 × 5 = 100회 모두 통과).
- `ruff check backend tests/backend/integration/core/idempotency` → All checks passed. `mypy backend/app/core/idempotency.py` → Success.
- 전체 `python -m pytest tests/backend` → **364 passed, 4 failed**. 실패 4건은 모두 `tests/backend/unit/files/test_files_upload_service.py`(병렬 WO-007 작업 중인 파일 영역)이며 이 WO와 무관. 미확인: 그 실패의 원인(내 경로 밖이라 조사하지 않음).

## 4. 시나리오 통과표 (TC 아님: 정의된 TC-ID 없음)
| 시나리오 | 테스트 | 결과 |
|---|---|---|
| 1 같은 키·같은 본문 → 최초 응답 | test_same_key_same_body_returns_first_response, ..._key_order_and_whitespace..., ..._request_hash_is_sha256... | PASS |
| 2 같은 키·다른 본문 409 | test_same_key_different_body_is_409 | PASS |
| 3 처리 중 409 (결정적 + 2스레드 경쟁 20회) | test_in_flight_duplicate..., test_concurrent_race_runs_handler_once[0..19] | PASS |
| 4 키 없음/공백 400 (인증 실패는 401 우선) | test_missing_or_blank_key_is_400[3], test_unauthenticated_gets_401_not_400 | PASS |
| 5 2xx·409 CLOSED_PERIOD만 저장, 그 외 400/403/404/422/409(상태)/500 미저장·같은 키 수정 재전송 | test_errors_other_than_closed_period_are_not_stored[6], test_corrected_resend..., test_closed_period_409_is_stored..., test_2xx_is_stored... | PASS |
| 6 범위(사용자·경로·메서드별 별개) | test_scope_is_user_method_and_path | PASS |
| 7 48시간 만료 무효 + sweep(주입 시계) | test_expiry_48h_replaces_row_and_sweep_deletes, test_stuck_in_flight_row_becomes_invalid_at_expiry | PASS |
| 8 키 129자 400 / 128자 허용 | test_key_longer_than_128_is_400_and_128_is_ok | PASS |

## 5. 설계 공백·가정 (PENDING_DECISIONS 기록 권장)
1. **처리 중 행의 장애 복구**: ADR에 규칙 없음 → WO 지침대로 "만료 시각(48h) 도달 시 무효"로 구현·테스트. 단점: 프로세스가 죽으면 같은 키 재시도가 최대 48시간 409. 더 짧은 처리 중 제한 시간이 필요하면 ADR 필요.
2. **`409 CLOSED_PERIOD`를 저장하는 방식**: 핸들러가 `AppError(CLOSED_PERIOD)`를 던지면 래퍼가 표준 오류 본문을 직접 만들어 저장·반환(correlation_id는 최초 요청 것이 재생됨). 그 외 409(INVALID_STATE_TRANSITION, CONCURRENT_UPDATE)는 "그 밖의 4xx"로 보아 미저장.
3. 재생 응답은 최초 응답의 상태·JSON 본문만 재현(헤더 추가 없음, `Idempotent-Replayed` 같은 신규 헤더는 명세에 없어 넣지 않음). JSON이 아닌 응답은 저장 불가(금전·승인 API는 JSON).
4. `request_path`는 쿼리 문자열 제외 실제 경로(리소스 ID 포함). 본문이 JSON이 아니면 원본 바이트를 해시(엔드포인트가 400으로 거부 → 미저장).
5. 키 문자 집합 제한은 명세에 없어 길이(1~128, 공백만 불가)만 검사.
6. 래퍼가 인증을 먼저 수행(401이 400보다 우선)하므로 엔드포인트의 `current_user`가 한 번 더 실행됨(동작 영향 없음, 비용 미미).

## 6. 공유 파일 변경 요청·다음 WO 메모
- **W3 금전·승인 WO**: 해당 라우터를 `APIRouter(route_class=IdempotentRoute)`로 만들고 §0.5.3 목록만 거기에 둔다. 권한·`close_guard`·`assert_unmodified`는 핸들러 안에서 그대로(순서는 README).
- **WO-007(worker)**: 매일 03:30 `with engine.begin() as conn: sweep(conn, clock.now())`. 앱 계정은 `idempotency_key` DELETE 권한이 이미 `grant_app_user`에 있음. worker가 다른 계정이면 DELETE 권한 확인 필요.
- 요청 전에 통합 테스트 DB 연결을 `engine`(앱 계정)으로 쓰므로, 운영 반영(Gate 5) 시 DDL 19 적용과 앱 계정 DELETE 권한 부여가 필요하다(이번에는 적용 안 함).

## 7. Evidence
커밋은 웨이브 종료 시 메인 세션이 수행(PD-05). 커밋 해시: 미기재.

## 8. 남은 일
없음(이 WO 범위). 전체 스위트의 WO-007 `unit/files` 실패 4건은 WO-007 담당 확인 필요.
