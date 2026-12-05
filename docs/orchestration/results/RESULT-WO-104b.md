# RESULT-WO-104b — WO-104 공유 파일 변경 승인 처리 (audit 이벤트 도우미, state_check 이전)

## ① 요약: PASS (자기 보고, qa 재검증 전)
승인된 3건을 처리했다. 케이스 정정·`tests/qa` 하네스 갱신은 지시대로 건드리지 않았다(`tests/qa` 수정 0건). DDL·명세·matrix·케이스·DECISIONS 수정 0건, 커밋·푸시·설치 0건, git 되돌리기 0건, public 접근 0건.

1. `core/audit.py`: `record_event(conn, event_type, entity_key, action_type, detail, actor, role)` 추가. `entity_type`은 대문자 이벤트명(`^[A-Z][A-Z0-9_]{0,62}$`, 예 `EXTERNAL_ID_VIEW`), UUID/문자열 키 분기는 `record`와 같고(`entity_id`/`entity_ref`), `detail`→`after_value`, before·reason 없음. `record()`는 그대로 소문자 테이블명만 받는다(대문자는 ValueError — 테스트로 고정). `user_role/service.py`의 직접 INSERT를 `record_event`로 교체.
2. `core/state_check.py` 신설: `require_operational_account`, `PREP_TYPE`, `PREP_BLOCKED_MESSAGE`. `farm_business/guards.py`는 재수출만 남김(호환). `farm_business/conftest`는 core 것을 사용. `core/README.md`에 "W3 판매·정산·회계확정(손익 확정)·마감(close-monthly, close-season, reopen) 엔드포인트는 반드시 이 state_check를 적용, 각 WO에 엔드포인트 단위 케이스 필요" 명시.
3. 가정(RESULT-WO-104 §5 D) 승인 반영: 코드 변경 없음(이미 그렇게 구현). owner-transfer 미구현 유지. 사용자↔자격검증 연결 열 공백은 `PENDING_DECISIONS.md`에 **PD-104**로 기록(권장: `audit_log` CREATE 행의 행위자로 요청자 판정, DDL 무변경 — WO-105가 이 방식으로 확정 구현).

## ② 변경 파일
`backend/app/core/audit.py`, `backend/app/core/state_check.py`(신규), `backend/app/core/README.md`, `backend/app/modules/farm_business/guards.py`, `backend/app/modules/user_role/service.py`, `tests/backend/integration/farm_business/conftest.py`(import 경로), `tests/backend/integration/core/test_core_audit.py`(+3), `tests/backend/integration/core/test_core_state_check.py`(신규 1), `docs/orchestration/PENDING_DECISIONS.md`(PD-104 추가).

## ③ 실행 결과
- 관련 테스트: `test_core_audit.py`·`test_core_state_check.py`·`test_user_role_external_id.py`·`test_farm_business_convert.py` → `46 passed`.
- 전체 `python -m pytest tests/backend/unit tests/backend/integration tests/backend/db -p no:cacheprovider --junitxml=reports/junit-be-wo104b-all.xml` → `1129 passed, 25 failed`(656 s). 실패 25건은 내 변경과 무관:
  - `integration/signup/test_signup.py::…literal_case_text`(7)·`test_otp.py::…literal_case_text`(7): WO-103b 진행 중(로그인 상태 가입이 201/200으로 처리됨, 케이스 문구 403 — 103b가 처리).
  - `integration/auth/test_auth_me.py`(8)·`integration/variety/test_variety_api.py`(2)·`db/test_db_schema_cases.py::test_schema_build`(1): 병렬 WO(103b/102/DDL 22 추가)가 작업 중이던 시점의 일시 실패. 같은 파일들을 같은 환경에서 다시 실행했을 때 db·auth_me·variety는 통과했고 signup 14건만 남았다.
- `ruff check backend tests/backend` → `All checks passed!` · `mypy backend/app` → `Success: no issues found in 86 source files`.
- `reports/junit-it-farm_business.xml`의 WO-104 결과(205 passed)는 변경 전 값이며, WO-104b 이후 farm_business·user_role 포함 전체 실행에서 실패 0.

## ④ 남은 일
qa: 케이스 정정(14-02, 23-03, 07-07/09-05, 15-01), `tests/qa` 하네스 갱신(WO-116). 메인: W3 WO 지시문에 state_check 적용 반영.
