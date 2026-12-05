# RESULT-WO-101c — DDL 23(ADR-0167) 반영: FIELD_WORKER × CODE_MASTER_VIEW

## ① 요약
**PASS(담당 범위).** 임시 스키마 빌드가 001·004~023을 적용하고 `role_permission`이 **190행**(189 + FIELD_WORKER×CODE_MASTER_VIEW)임을 확인했다. DDL 파일·`tests/qa`·`core/**`·`main.py` 수정 0, 커밋·푸시·설치 0, 운영 farm_db public 접근 0(임시 스키마만), DDL 23 운영 적용 0, git 되돌리기 명령 0. 앱 코드 변경은 필요 없었다(WO-101b의 VIEW 보호가 시드만 바뀐 것으로 FIELD_WORKER에 자동 확장).

## ② 변경 파일 (테스트만)
- `tests/backend/db/test_db_schema_cases.py` — TC-DB-01: 적용 범위 `range(4, 24)`(023까지), TC-DB-10 시드 건수 `role_permission` 189→190, 신규 `test_ddl23_fieldworker_master_view`(FW는 CODE_MASTER_VIEW 보유, DATA_SOURCE_*·CODE_MASTER_MANAGE 없음, 나머지 6역할은 VIEW 1행씩), TC-DB-08: DDL 23 강제 재적용 = `applied`·스키마 덤프·행 수 불변(`INSERT … ON CONFLICT DO NOTHING`이라 재적용 안전; 020·021은 오류 롤백, 023은 무변화 적용).
- `tests/backend/integration/master_code/{helpers,test_master_code_crops,test_master_code_details,test_master_code_workcodes}.py`, `tests/backend/integration/variety/test_variety_api.py` — FIELD_WORKER: CODE_MASTER_VIEW 목록·단건·품종·이력 GET 200, 쓰기(POST/PATCH/cancel) 403 유지, 거부 기대는 소속 없는 계정만 남김. `data_source` 테스트는 FIELD_WORKER GET 403(DATA_SOURCE_VIEW 미부여)을 유지하고 docstring만 정정.
- 산출물 `reports/junit-all-be-wo101c.xml`.

## ③ 실행 결과
- `python -m pytest tests/backend/db` → **45 passed**(변경 직후 최초 실행, 72 s).
- 전체 `python -m pytest tests/backend/unit tests/backend/integration tests/backend/db -p no:cacheprovider --junitxml=reports/junit-all-be-wo101c.xml` → **1218 passed, 34 failed**(600 s). master_code·variety·data_source·db·authz 단위는 모두 통과.
- `ruff check backend tests/backend` 통과(실행 시점), `mypy backend/app` 앱 코드 무변경(직전 통과 상태).
- 실패 34건은 전부 이 WO가 수정할 수 없는 경로이며 원인만 기록한다:
  1. `integration/signup/*` 14건(TC-FR-AUTH-26-03·27-05 "…_403_literal_case_text") — WO-103b가 케이스 원문 충돌을 의도적으로 실패로 둔 테스트(이전과 동일).
  2. `integration/auth/test_auth_me.py::…seven_roles[FIELD_WORKER]` 1건 — `/auth/me`의 FIELD_WORKER 권한 목록이 DB 시드(190행, CODE_MASTER_VIEW 포함)인데 테스트 기대가 역할권한매트릭스(JSON)에서 만들어져 CODE_MASTER_VIEW가 없다. **DDL 23 보완 행 예외**로 qa가 기대값에 반영해야 한다.
  3. `integration/authz/test_authz_role_apis.py::…matrix[TC-FR-AUTH-18-05-IT]` 1건 — 같은 원인(`GET /role-permissions`가 190건이고 매트릭스·`len==189` 단언과 불일치). qa(WO-116)의 보완 행 예외 대상.
  4. `integration/consent/test_data_policy.py` 18건 — WO-108(동의 라우트) 병행 작업 중으로 확인 가능한 범위에서 `404 NOT_FOUND`(라우트·경로 변경 중). 내 변경과 무관.

## ④ 케이스 충돌 (qa 정정 요청, 약화 없음)
테스트는 ADR-0166/0167 기준으로 작성하고 주석에 사유를 남겼다.
- **TC-FR-MASTER-06-03, 07-08**(GET /code-categories "허용 FO, FM, SM, AM, CO, SA / 거부 FW"), **04-03**(GET history "거부 FW"): ADR-0167로 FIELD_WORKER도 허용 → 거부 기대 충돌. 테스트의 거부 대상은 소속 없는 계정만.
- **TC-FR-MASTER-01-19, 09-12**(GET /crops 거부 FM·FW·SM·AM·CO), **02-10**(GET 품종 거부 FM·FW·SM·AM·CO): 동일.
- **TC-FR-MASTER-03-01·03-04**(GET /data-sources 허용 FO·SA / 거부 FM·SM·AM·CO) 및 **03-08**("FIELD_WORKER GET → 200"): 시드는 DATA_SOURCE_VIEW를 FO·FM·SM·AM·CO·SA에 부여하고 FW는 제외하므로 03-08의 FW 200과 03-04류 거부 기대가 모두 시드와 어긋난다. 테스트는 시드대로(FW 403, FM 등 200).
- 기타(01-01·09-01·01-06 등 사전조건 "MANAGE 보유 FO, SA")는 WO-101b/102 RESULT 참조.

## ⑤ 다음 WO·확인 필요
- qa: `tests/qa`와 `auth_me`·`authz/role_apis`의 기대 행렬에 FIELD_WORKER×CODE_MASTER_VIEW 예외 반영.
- WO-201/202(작형·작업계획): FIELD_WORKER가 작물·작업코드·품종 선택 목록을 읽을 수 있다(쓰기·DATA_SOURCE는 불가).
- 커밋·매트릭스 갱신은 하지 않았다.

## ⑥ 추가(WO-101d): 낡은 기대값 2곳 갱신
- `tests/backend/integration/auth/test_auth_me.py::_expected_by_role` — FIELD_WORKER 기대 집합에 `CODE_MASTER_VIEW` 추가(ADR-0167·DDL 23 보완 행, 매트릭스 v1.11 + 보완 = 시드), 단언 문구 갱신.
- `tests/backend/integration/authz/test_authz_role_apis.py` TC-FR-AUTH-18-05 — 기대 매핑에 `CODE_MASTER_VIEW → FIELD_WORKER` 보완, 건수 189→190(근거 주석). 다른 단언은 그대로. `tests/qa`는 건드리지 않음.
- 실행: `python -m pytest tests/backend/integration/auth tests/backend/integration/authz tests/backend/db -p no:cacheprovider` → **137 passed, 0 failed**. `mypy backend/app` → no issues (92 files). `ruff check backend tests/backend` → 내 경로 오류 0; 남은 6건은 타 WO(invitation·farm_business 등) 파일. consent 404 18건은 WO-108 작업 중이라 무시(재실행 안 함).
