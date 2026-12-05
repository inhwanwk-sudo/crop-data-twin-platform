# RESULT-WO-101 — 기준정보(코드 대분류·상세·작물·표준작업코드) (FR-MASTER-01/05/06/07/08/10)

## ① 요약
**조건부 PASS.** 대상 BE 케이스 52건(TC-FR-MASTER-01/05/06/07/08/10, 전부 `(IT)`) 구현·통과(skip 0). `ruff`(내 경로)·`mypy backend/app`(루트) 오류 0. **단 하나의 미충족**: 권한 회귀 0 조건 — `core/permissions.py` 전역 집합을 WO가 지시한 대로 확장하자 **수정 가능 경로 밖** 테스트 1건(`tests/backend/integration/authz/test_authz_sys_admin_global.py::test_global_code_set_is_explicit_and_granted_to_sys_admin_by_the_seed`)이 "집합 == 정확히 4개"를 단언하고 있어 실패한다(§⑥ 공유 파일 변경 요청, 한 줄 정정). 그 외 authz 62건은 통과. 이 테스트는 경로 제한 때문에 수정하지 않았다.

DDL·PRD·API·화면·Permission·matrix·test_cases·DECISIONS 수정 0, 커밋·푸시·설치 0, farm_db public 접근 0(임시 스키마 `test_<hex>`만), `.env` 값 비기록, git 되돌리기 명령 0, `main.py`·`core/**`(permissions.py 제외) 변경 0.

## ② 변경 파일 (수정 가능 경로 밖 0건)
- `backend/app/core/permissions.py` — `SYS_ADMIN_GLOBAL_PERMISSIONS`에 `CODE_MASTER_MANAGE`·`CODE_MASTER_VIEW`·`DATA_SOURCE_MANAGE`·`DATA_SOURCE_VIEW` 추가(주석 갱신). DDL 18 `role_permission`이 SYS_ADMIN에게 4개 모두 부여함을 확인(409~442행대)했으므로 4개 전부 추가, 부여 안 된 코드는 추가하지 않음. (WO 지시 순서대로 가장 먼저 수행.)
- `backend/app/modules/master_code/{__init__,schemas,router}.py` — 신규.
- `tests/backend/unit/authz/test_authz_unit_master_global_codes.py` — 신규(집합 단위 테스트 2건).
- `tests/backend/integration/master_code/{conftest,helpers,mc_tcmark,test_master_code_crops,test_master_code_workcodes,test_master_code_details}.py` — 신규.
- 산출물: `reports/junit-it-master_code.xml`, `reports/junit-it-master_code_with_authz.xml`, `reports/first-run-wo101-unit-before-impl.xml`, `reports/first-run-wo101-before-impl.xml`.
- 이 RESULT와 `wo/WO-101.md`의 진행 로그.

## ③ 실행 명령과 결과
테스트-우선 기록:
1. 단위 테스트 먼저 작성 → `pytest tests/backend/unit/authz/test_authz_unit_master_global_codes.py` → **2 failed**(`reports/first-run-wo101-unit-before-impl.xml`). 이후 permissions.py 수정.
2. 통합 테스트·구현: 테스트 3파일을 먼저 작성했지만 **구현 없이 돌린 첫 실행은 하지 못했다**(router를 같은 흐름에서 이어서 작성). 대신 완성 후 `router.py`를 잠시 `router.py.disabled`로 바꿔 구현 없이 `-x`로 실행 → **첫 테스트부터 1 failed**(`reports/first-run-wo101-before-impl.xml`), 파일 원복. 즉 "구현 전 실패" 증거는 사후 재구성이다.
3. 구현 있는 **최초 전체 실행**: `python -m pytest tests/backend/integration/master_code -p no:cacheprovider -q --junitxml=reports/junit-it-master_code.xml` → **216 passed, 0 failed, 0 skipped**(845 s; 테스트마다 사용자 9명 로그인으로 느렸음). 이후 로그인 헤더 픽스처를 모듈 단위로 바꾸고(코드 변경 아님) 재실행 216 passed(78 s). 하이픈 DB CHECK 테스트 1건을 추가한 뒤 최종: `python -m pytest tests/backend/integration/master_code tests/backend/unit/authz/test_authz_unit_master_global_codes.py ... --junitxml=reports/junit-it-master_code.xml` → **219 passed, 0 failed, 0 skipped**(JUnit 52개 TC-ID 전부 포함 확인, 누락·초과 0).
4. 권한 회귀: `python -m pytest tests/backend/integration/master_code tests/backend/unit/authz tests/backend/integration/authz -p no:cacheprovider --junitxml=reports/junit-it-master_code_with_authz.xml` → **278 passed, 1 failed**(위 ①의 경로 밖 테스트 1건). W0 authz 단위·통합의 나머지는 모두 통과.
5. `ruff check backend/app/modules/master_code backend/app/core/permissions.py tests/backend/integration/master_code tests/backend/unit/authz` → All checks passed. `ruff check backend tests/backend` 전체는 다른 WO(`modules/farm_business/service.py` E501 4건)의 오류가 남아 있으며 내 경로는 0건. `mypy backend/app`(루트) → **Success: no issues found in 75 source files**(같은 시점).

## ④ TC 통과표 (전부 PASS, JUnit `reports/junit-it-master_code.xml`)
| FR | 통과 TC |
|---|---|
| FR-MASTER-01 | 01-01·02·03·04·05·06·07·08·09·10·11·12·13·14·15·16·17·18·19·22·23·24 (22건) |
| FR-MASTER-05 | 05-01·02·03·06·07·08 |
| FR-MASTER-06 | 06-01·02·03·06 |
| FR-MASTER-07 | 07-01·02·03·04·05·06·07·08·11·12 |
| FR-MASTER-08 | 08-01·02·03·06·07 |
| FR-MASTER-10 | 10-01·02·03·06·07 |
실패 TC 0, skip 0. 추가 테스트(케이스 외): 하이픈(앱·DB CHECK), 불변 코드, 잠정값(DRAFT), 사유 필수 비활성화·감사, 작물/작업코드 값 동결, 중복·잘못된 참조 400, 무토큰 401, DELETE 405.

## 완료 조건별
| 조건 | 판정 |
|---|---|
| 위 BE 케이스 전부 통과(skip 0) | PASS (52/52) |
| 권한 회귀(W0 authz) 0 실패 | **FAIL(경로 밖 테스트 1건 때문, 구현 결함 아님)** — 나머지 PASS |
| ruff·mypy 오류 0 | PASS(내 경로 / `mypy backend/app` 루트). `ruff check backend` 전체는 타 WO 4건 |
| 하이픈·불변 코드·잠정값 표시 테스트 존재 | PASS |

## ⑤ 설계 공백·불일치·가정
- **A1 FR-MASTER-07 권한 범위(WO 작업 순서 5)**: 근거 = DDL 18 시드(`CODE_MASTER_MANAGE`: FARM_OWNER·SYS_ADMIN, `CODE_MASTER_VIEW`: FO·FM·SM·AM·CO·SA), 케이스 01-19/07-08(허용 FO·SA, 거부 5역할+타 농가), 명세 §1(농가 파라미터 없음). 기준정보는 **플랫폼 전역** 자원이므로 라우트는 farm-agnostic(`farm_required` 없음)이고 SYS_ADMIN은 소속 없이 통과, FARM_OWNER는 **어느 농가든 소속된 FO면** 전역 표준코드를 수정할 수 있다. 시드·케이스가 그렇게 정의하지만 "한 농가의 대표가 전 농가 공용 표준코드를 바꿀 수 있다"는 설계 관찰로 남긴다(결정 필요 시 PD로).
- **A2 PATCH의 "필수 필드 제거 → 400" 케이스 문구(케이스↔명세 불일치, qa 정정 요청)**: TC-FR-MASTER-01-05/-10/-12, 05-02, 07-03은 PATCH에서도 "필수 필드를 하나씩 제거하면 400"이라 쓰지만 PATCH는 부분 수정이라 필드 생략은 정상(빈 본문 200 — nav_menu TC-FR-MENU-01-03 선례와 동일). 케이스 후반부(형식·범위 위반 → 400, 데이터 불변)와 불변 필드 변경 시도 400은 구현·검증했다. 생략 단계는 구현하지 않고(코드를 억지로 맞추지 않음) 보고한다. POST 쪽 필수 제거 케이스(01-03·08, 07-05·07, 08-02, 10-02, 01-14)는 모두 구현.
- **A3 crop_code·work_code 값 동결(새 규칙 아님, 보수적 가드)**: 명세 PATCH 필드에 `crop_code`/`work_code`가 있으나 `crop_code`는 모든 `crop_cycle_id`에 박히고(ADR-0006/0050/0159) work_code는 계획·일지가 참조한다. 그래서 **참조하는 행이 없을 때만** 값 변경 허용, 있으면 `409 INVALID_STATE_TRANSITION`. 상세코드 `detail_code`·대분류 `category_group/category_code`는 항상 불변(400, 필드명 포함).
- **A4 케이스 01-22 "비활성화(is_active=false)" 대 DDL**: `crop_master`에는 `is_active`가 없고(DDL·명세 `POST /crops/{id}/cancel`), 비활성화는 cancel 엔드포인트다. 케이스의 "is_active=false" 표현은 cancel(사유 필수)로 해석해 검증했다. `PATCH /crops`의 `is_active`는 400(알 수 없는 필드). 케이스 문구 정정 요청.
- **A5 비활성화 = PATCH `is_active=false` + `reason`(필수)**: 명세 변경 이력 B-02(PATCH로 비활성)와 WO(사유 필수·감사)를 합친 해석. 감사는 `cancel.deactivate`(action `CANCEL`), 다른 필드 변경이 같이 오면 `UPDATE` 감사 1건 + `CANCEL` 1건. 재활성화(`true`)는 사유 없이 허용(추가 규칙 없음).
- **A6 "신규 입력 제외"(FR-MASTER-05, 05-08, 01-22)**: 명세에 없는 쿼리 `?selectable=true`를 3개 목록(`/code-details`, `/crops`, `/work-codes`)에 추가(기본은 이력 보존을 위해 전부 반환). 또한 작업코드·작물 등록·수정 시 참조하는 상세코드가 비활성/DEPRECATED면 `400 not_selectable`(기존 행의 이름 수정은 막지 않음). 명세 보강이 필요하면 설계 측이 정리.
- **A7 POST 필수 항목**: DDL상 `work_code.growth_stage_detail_id`·`crop_master.category_detail_id`는 NULL 허용이나, 케이스(필수 필드 제거 → 400)에 따라 POST에서 필수로 했다(시드 4개 작업코드는 생육단계 NULL이지만 PATCH로는 그대로 두면 된다). 작물·작업코드의 `description`·`crop_id`는 명세 요청 필드에 없어 받지 않는다.
- **A8 중복 값은 400**(`field_errors[].code=duplicate`): 명세에 중복 코드 응답이 정의돼 있지 않아 nav_menu 선례를 따랐다.
- **A9 하이픈 규칙 적용 범위**: `crop_master.crop_code`와 `CULTIVATION_TYPE` 대분류의 상세코드 등록 시(앱 400 `hyphen_not_allowed`). 그 외 코드(생육단계 `RICE-STAGE-*`, 작업코드 `RICE-PLAN-001`)는 하이픈 허용(시드가 이미 그렇다). DDL 20 CHECK는 임시 스키마에 있으며(`app.db.migrate`가 001+004~021 적용) 우회 SQL 테스트로 DB 제약도 확인했다. 단, **`CULTIVATION_TYPE` 상세코드에는 DB CHECK가 없다**(`crop_cycle.cultivation_type`에만 있음) — 앱 검증이 유일한 방어선이다. 작형 생성 WO(201)에서 `cultivation_type`을 이 상세코드에서 가져온다면 그 쪽에서도 하이픈 검증이 필요.
- **A10 08-06 "비용항목 14개" 해석**: COST_CATEGORY의 대분류(부모 없음) 6개 아래 상세 14개(장비비 하위 5개는 ADR-0053 서브코드로 제외). 07-11 "3·6·7종"은 CROP_CATEGORY·COST_CATEGORY·UNIT_TYPE의 최상위 값 개수로 검증(시드 확인 + FO/SA가 새 대분류 POST/PATCH/상세 추가 가능).
- **A11 10-06**: 시드에 이미 4종이 있어(DRAFT) 중복 등록은 400, 신규 등록 201은 같은 그룹명의 별도 대분류에서 4종으로 검증했다.
- **A12 05-07**: 작업일지 API가 아직 없어 `work_log`를 행 팩토리로 만들고 SQL 조인 + `GET /code-details`로 "코드값 유지·최신 표시명" 검증. 작업일지 조회 API가 생기면 W2에서 재확인 권고.

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- **(필수) 경로 밖 테스트 1건 정정 요청**: `tests/backend/integration/authz/test_authz_sys_admin_global.py` 상단의 `GLOBAL_CODES = {"NAV_MENU_MANAGE", "OTP_PROVIDER_MANAGE", "AUTH_ROLE_GRANT", "ACCOUNT_UNLOCK"}`에 `"CODE_MASTER_MANAGE", "CODE_MASTER_VIEW", "DATA_SOURCE_MANAGE", "DATA_SOURCE_VIEW"` 4개를 추가하면 통과한다(테스트 의도 = "전역 코드는 시드가 SYS_ADMIN에 실제 부여한 코드여야 한다"는 그대로). 나는 수정 가능 경로 밖이라 건드리지 않았다. 메인 세션/qa가 반영한 뒤 `tests/backend/unit/authz tests/backend/integration/authz`를 재실행해 0 실패를 확인해야 한다.
- 다음 WO 걸림돌:
  - **GET /crops·/work-codes는 `CODE_MASTER_MANAGE`(FO·SA 전용)**(명세·케이스 01-19). FARM_MANAGER 등이 작형·작업계획 화면에서 작물·작업코드 선택 목록이 필요하면 쓸 수 없다. W2(WO-201/202) 전에 선택용 조회 권한(예: `CODE_MASTER_VIEW`로 읽기 허용)을 설계 측이 정해야 한다. 현재는 명세 그대로 구현.
  - WO-102(품종·데이터 소스): `DATA_SOURCE_*`가 이미 전역 집합에 있어 소속 없는 SYS_ADMIN이 통과한다. `crop_variety.variety_code` 하이픈도 같은 방식(앱 검증 + DDL 20 CHECK) 필요. 이 모듈의 `_ref_detail`·`hyphen` 헬퍼는 다른 모듈 import 금지 규칙상 공용화 요청 대상.
  - 코드 이력(`GET /code-details/{id}/history`, FR-MASTER-04)은 이 WO 범위 밖(WO-102). 감사 행(`audit_log`, entity_type `code_detail`)은 이 WO가 이미 남긴다.
  - 라우트가 `?farm_business_id=`를 선택으로 받는다(`require_permission` 기본). SYS_ADMIN이 농가를 지정하면 소속이 필요해 403(ADR-0163, 의도).

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션(PD-05). 현재 작업 트리 변경만 존재. 매트릭스 상태 미갱신(qa 전용).

## ⑧ 남은 일
- authz 경로 밖 테스트 1건 정정(위) 후 권한 회귀 재확인.
- A2·A4 케이스 문구 정정(qa), A1·A6·A7 승인 기록(메인 세션 PENDING_DECISIONS).
- 확인 못 한 것: 실서버(uvicorn) 기동·프런트 연동·부하/응답 시간. 운영 farm_db public 대상 검증은 하지 않음(Gate 5).
