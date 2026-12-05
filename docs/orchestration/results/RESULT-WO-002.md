# RESULT-WO-002 — 백엔드 스캐폴딩

## ① 요약
전 완료 조건 PASS (자기 보고; qa 독립 검증 전). FR·TC 완료는 주장하지 않는다(공통 기반 WO, 테스트 이름에 TC- 접두사·`@trace` 미사용).

**선행 상태 기록**: WO-001은 TC-DB-04만 실패(PD-22, DDL 한계, 사용자 결정 대기)한 채로 이 WO를 시작했다. WO-002는 TC-DB-04와 무관하다(DDL·crop_cycle을 쓰지 않음). 메인 세션 지시에 따른 진행이며 WO-001은 아직 "완료 조건 미충족"이다.

| 완료 조건 | 결과 | 근거 |
|---|---|---|
| `pytest tests/backend/unit/core --junitxml=reports/junit-unit.xml` 전부 통과 | PASS | 34 passed, 0 failed, 0 skipped |
| `ruff check backend` 오류 0 | PASS | All checks passed! |
| `mypy backend/app/core` 오류 0 | PASS | Success: no issues found in 8 source files |
| 오류 응답 형식이 API 명세 §0.5.2와 일치함을 테스트로 증명 | PASS | `test_core_errors.py`(키 집합 4개, field_errors 3키, 코드·상태 8쌍, 422→400) |
| FR 완료를 주장하지 않음(`@trace` 미사용) | PASS | `trace_check`: be_tagged_FRs=0, defects 0 |

## ② 변경 파일 (수정 가능 경로 밖 0건)
- 신규 `backend/app/__init__.py`(WO-001 RESULT 요청대로 이 WO에서 생성; git에는 이전 삭제 파일이 ` M`로 보임)
- 신규 `backend/app/core/`: `__init__.py`, `config.py`, `errors.py`, `handlers.py`, `middleware.py`, `db.py`, `dbtools.py`, `health.py`
- 신규 `backend/app/main.py`(기존 삭제분 대체), `backend/app/modules/__init__.py`, `backend/pyproject.toml`, `backend/README.md`
- 신규 `tests/backend/unit/core/`: `conftest.py`, `test_core_errors.py`, `test_core_middleware.py`, `test_core_app.py`, `test_core_db_session.py`, `test_core_marker.py`
- `tests/backend/conftest.py`: 변경 없음(WO-001이 이미 `trace` 마커 등록)
- 수정 `docs/orchestration/wo/WO-002.md`(진행 로그만). DDL·PRD·API·matrix·test_cases·DECISIONS 수정 0건. 값·접속 문자열 기록 0건(.env는 변수 이름만 확인).
- 생성물(gitignore `reports/`): `junit-unit.xml`

## ③ 실행 명령과 결과
- **최초 실행(구현 전, 테스트 먼저)**: `python -m pytest tests/backend/unit/core -p no:cacheprovider -q` → conftest 수집 오류 `ModuleNotFoundError: No module named 'app.core'`(테스트 0건 실행).
- **구현 후 첫 실행**: 34건 중 32 통과·2 실패. 실패 원인은 테스트 쪽 가정 오류 2건(`app.routes`에서 포함 라우터 경로를 못 읽음, SQLAlchemy `create_connect_args`가 `connect_args`를 반영하지 않음) → 테스트 검증 방식을 정정(OpenAPI 경로 조회, `create_engine` 호출 인자 감시). 기대 동작은 바꾸지 않았다. 같은 시점 `ruff` 8건(3건 core, 5건 WO-001 `app/db`의 긴 줄)·`mypy` 2건(psycopg2 스텁 없음, scope 타입)이었고 아래처럼 해결.
- **최종**: `python -m pytest tests/backend/unit/core -p no:cacheprovider --junitxml=reports/junit-unit.xml` → **34 passed, 0 failed, 0 skipped**(0.23 s). `ruff check backend` → All checks passed. `mypy backend/app/core` → no issues in 8 source files.
- **실DB 스모크(커밋하지 않는 임시 스크립트)**: `app.db.devschema.create_dev_schema()`로 임시 스키마 생성 → `build_engine`(DATABASE_URL, search_path=`<임시>,public`)로 `current_schema()`가 임시 스키마, `code_category` 12행 조회, 사용자 `farm_app_user` 확인 → `drop_schema`. 종료 후 `python -m app.db.sweep` → `orphan test_* schemas: 0`. public 접근 없음. `create_app()`(설정을 `.env`에서 로드)로 `/api/v1/health` → `{'status': 'ok'}` 확인. uvicorn 실제 기동은 하지 않았다(README 명령은 미검증).
- `python scripts/trace_check.py`(dry-run) → defects found: 0, 미정의 TC-ID 경고 없음.
- 기본 로그 확인(테스트): 접근 로그에 메서드·경로·상태·소요·correlation_id만, 쿼리 문자열·본문 미기록.

## ④ TC 통과표
해당 없음(대상 TC 없음). 아래는 기반 테스트(TC-ID 없음) 34건: errors 14(파라미터화 7 포함), middleware 5, app/settings/engine 13, db session 1, marker 1 (합계 34 — JUnit `reports/junit-unit.xml` 기준).

## ⑤ 설계 공백·불일치 (코드로 우회하지 않고 보고; PD 번호는 메인 세션 부여)
1. **표준 오류 코드의 범위**: 명세 §0.5.2는 "모든 4xx·5xx"가 표준 본문이라면서 주요 코드 8개만 나열하고 500, 405 등에 쓸 코드를 정하지 않았다. 임시로 `INTERNAL_ERROR`(500)와 `HTTP_ERROR`(404 외 프레임워크 HTTP 오류, 상태 유지)를 `core/errors.py`에 **PROVISIONAL**로 표시해 두었다. 확정(또는 다른 이름) 결정이 필요하다. 인증 실패(401) 코드도 명세에 없다(WO-003이 부딪힐 것; 지금은 `AppError`가 미등록 코드를 거부하므로 임의 사용 불가).
2. **`GET /health`**: 명세에 엔드포인트가 없다. `/api/v1/health`(DB 비접속 liveness)로 구현했다. MASTER_PLAN은 "/health", WO 작업 순서는 "/api/v1/health"라 후자를 택했다. 접두사 없는 `/health`는 404.
3. **correlation_id 헤더 이름**: 명세에 없음. `X-Correlation-ID`(응답 항상, 요청의 안전한 값 `[A-Za-z0-9_-]{8,64}`은 수용)로 구현. FE(WO-008)와 맞춰야 한다.
4. **422→400**: WO 지시대로 FastAPI 검증 오류를 `400 VALIDATION_FAILED`로 변환했다. PD-07(TC-FR-PLAN-02-12 ↔ API 422)과 맞닿아 있으므로 그 결정이 바뀌면 `handlers.validation_handler` 한 곳만 바꾸면 된다.
5. `ruff` 규칙 `E501`을 `app/db/*.py`에서 면제했다(WO-001 코드 5줄이 120자 초과; 수정 가능 경로 밖이라 재포맷하지 않음). WO-001 쪽에서 정리하면 면제를 제거할 수 있다.

## ⑥ 공유 파일 변경 요청 / 다음 WO 메모
- 공유 파일 변경 요청 없음. 다음 WO(003~007)가 `core/`에서 필요로 할 것(이 WO 이후 `core/`는 동결되므로 사전 기재):
  - **WO-003**: JWT/Argon2 보조(`core/security.py`)와 `Settings.jwt_secret_key` 필수화(지금은 선택). 401용 오류 코드 결정(⑤-1). 요청 제한·잠금 저장소는 modules/auth 안에 둘 수 있음. 현재 사용자 의존성(`current_user`)은 modules/auth가 제공하되 core가 이를 참조하려면 훅이 필요: `create_app`에 의존성 주입 지점은 아직 없다.
  - **WO-004**: Permission 의존성·민감필드 필터 위치(`core/permissions.py`)는 core 신규 파일로 추가 가능하나 `main.py`는 건드릴 필요 없음. 응답 필터는 라우트 데코레이터 또는 의존성으로 구현.
  - **WO-005**: `core/audit.py`, `close_guard.py`, `concurrency.py`(낙관적 잠금 `CONCURRENT_UPDATE`)가 `db_conn`(요청당 트랜잭션)을 공유한다. 동일 트랜잭션에서 audit_log를 쓰려면 `db_conn` 의존성을 그대로 재사용할 것. 오류는 `AppError(CLOSED_PERIOD, ...)` 사용(재개 절차 안내 문구는 호출 측 message).
  - **WO-006**: Idempotency는 응답 저장을 위해 미들웨어가 아니라 라우트 의존성/데코레이터가 현실적이다(4xx 미저장 규칙은 `AppError` 변환 후 상태로 판정해야 함). `core/idempotency.py`가 `handlers`의 오류 본문 생성(`errors.error_body`)을 재사용할 수 있게 해 두었다.
  - **WO-007**: `UPLOAD_ROOT`는 `Settings.upload_root`(선택)에 있음. worker 골격은 `backend/app/worker/`(별도 프로세스)이며 `app.core.db.build_engine`을 재사용 가능.
- 라우터 자동 등록 규칙: `app/modules/<name>/__init__.py` + `router.py`에 `router = APIRouter()` 정의. 경로 접두사는 `/api/v1`이 자동으로 붙는다(라우터에 붙이지 말 것). 하위 패키지가 아닌 모듈은 무시되고, `router.py`의 import 오류는 그대로 터진다(삼키지 않음). 단위 테스트에서는 `create_app(settings=Settings(...), extra_routers=[...], engine=...)`로 라우터·엔진을 주입할 수 있다.
- 서버 실행은 `python -m uvicorn app.main:create_app --factory`(모듈 수준 `app` 객체 없음 — import 시 환경 변수 요구를 피하기 위함).
- DEV_SCHEMA가 없으면 DB를 쓰는 요청이 `DevSchemaMissing`으로 500이 된다(public 폴백 없음, 의도). `.env`에 현재 `DEV_SCHEMA`는 없다(WO-001 시점 그대로).
- 의존 패키지: 추가 설치 없음(starlette TestClient가 사용하는 httpx는 이미 있음). 테스트 경고 1건: starlette가 `httpx2` 설치를 권고(StarletteDeprecationWarning) — 기능 영향 없음, 패키지 추가는 승인 사안이라 하지 않았다.

## ⑦ Evidence
커밋 없음(PD-05: 웨이브 종료 시 메인 세션이 커밋·해시 기재). JUnit: `reports/junit-unit.xml`(gitignore 대상).

## ⑧ 남은 일
- qa 독립 검증. ⑤-1(오류 코드)·⑤-3(헤더 이름) 결정 요청. WO-001의 PD-22(TC-DB-04)는 계속 대기.
