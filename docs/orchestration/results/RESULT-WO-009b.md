# RESULT-WO-009b — nav_menu QA 후속 (FR-MENU-01, FR-AUTH-13)

## 요약
조건 4건 모두 PASS. 사용자 자동 승인(권장안) 범위 내 수행. DDL·명세·케이스·matrix·DECISIONS 수정 0, 커밋·푸시·설치 0, farm_db public 접근 0(임시 스키마 `test_<hex>`만), `.env` 값 비기록, files 경로 미접촉.

## 조건별 판정
| # | 조건 | 판정 | 근거 |
|---|---|---|---|
| 1 | TC-FR-MENU-01-10 구현 + docstring 정정 | PASS | `test_anonymous_get_401_and_roles_without_manage_get_403_on_changes`(`@tc TC-FR-MENU-01-10-IT`): 무토큰 GET 401 AUTH_REQUIRED, FM·FW·SM·AM·CO 의 POST·PATCH·deactivate 403 PERMISSION_DENIED, nav_menu 전 행 값(`SELECT *` 스냅샷)·audit_log 건수 불변, 무토큰 변경 API 401. 파일 상단 docstring 의 "미구현" 문구를 "재정의 케이스 구현"으로 정정. 기존 번호 없던 `test_get_requires_login` 은 이 테스트로 승격(대체). 케이스 문구 약화 없음 |
| 2 | QA-D-008·009 수정 + 회귀 | PASS | 아래 |
| 3 | TC-FR-AUTH-13-06 실제 라우트 전환 | PASS | 아래 |
| 4 | 전체 테스트·ruff·mypy | PASS | 아래 |

## 2. 결함 수정 (테스트 우선)
- 수정 전 재현(실패 기록): 새 테스트 추가 후 `pytest tests/backend/integration/nav_menu` → **4 failed, 32 passed**. 실패: `test_patch_null_on_not_null_fields_is_400_not_500`(3 파라미터: `menu_key:null`, `sort_order:null`, 둘 다 → 500), `test_unique_violation_race_is_400_duplicate_not_500`(500). TC-10 테스트는 코드 변경 없이 처음부터 통과.
- QA-D-008: `NavMenuUpdate` 에 `menu_key`·`sort_order` 용 `field_validator`(명시된 null 거부) → 400 VALIDATION_FAILED, field_errors 에 해당 필드, 데이터 불변. (`icon`/`screen_prefix`/`permission_code` 는 DDL 상 nullable 이라 null 허용 유지.)
- QA-D-009: POST INSERT·PATCH UPDATE 의 `IntegrityError` 중 `uq_nav_menu_active_label` 위반을 `rollback` 후 400 `field_errors[menu_key].code=duplicate` 로 변환(그 외 IntegrityError 는 재발생). 회귀: `_check_unique` 선검사를 monkeypatch 로 무력화해 경쟁 패배를 결정적으로 재현(POST·PATCH 모두 400, 행 불변) + 스레드 6개 동시 등록 테스트(201 정확히 1건, 나머지 400, 500 없음, 활성 행 1개).
- 수정 후: `nav_menu` 36 passed.

## 3. TC-FR-AUTH-13-06 전환
- 대상 파일은 지시문의 `auth/` 가 아니라 실제 위치인 `tests/backend/integration/authz/test_authz_middleware.py`(`auth/test_auth_login.py` 는 13-06 이 이관되었다는 주석만 있음). 같은 TC-ID 를 쓰는 두 테스트 모두 수정.
- ② FIELD_WORKER·③ FARM_OWNER·⑤ 무토큰은 `/_test/nav-menu-items/{id}` 대신 실제 `PATCH /api/v1/nav-menu-items/{seed id}` 로 호출. ③ 은 `{}`(무변경 no-op)로 200 확인, 시드 불변 유지.
- 추가 단언: 소속 없음 사용자(a)와 타 농가(B)에만 소속된 FIELD_WORKER 가 실제 PATCH 에서 403 PERMISSION_DENIED. 마지막에 nav_menu 전 행·audit_log 건수 불변 확인.
- ①·④(농가 데이터 API)는 필지 API 가 아직 없어 `/_test` 라우트 유지(재정의 ①~⑤ 모두 유지). QA-D-004 의 필지 API(WO-107) 재확인 항목은 계속 Open.

## 4. 실행 명령과 결과
- `python -m pytest tests/backend/integration/nav_menu tests/backend/integration/auth tests/backend/integration/authz -p no:cacheprovider --junitxml=reports/junit-it-wo009b.xml` → **104 passed, 0 failed, 0 skipped**. (이후 ruff 정렬 수정 뒤 nav_menu 재실행 36 passed.)
- `ruff check backend/app/modules/nav_menu tests/backend/integration/{nav_menu,authz,auth}` → import 정렬 1건을 `--fix` 후 오류 0. `mypy backend/app/modules/nav_menu` → no issues (2 files).
- `python scripts/trace_check.py`(dry-run) → 결함 0 (junit_testcases=38, catalog_cases=1570).

## 5. 후속 메모
- FR-MENU-01 은 여전히 Done 아님: FE 케이스(11·12·15)와 Evidence(커밋) 미충족. matrix.csv 미변경.
- 갱신 필요(메인/qa 몫, 내 수정 범위 밖): DEFECTS.md 의 QA-D-008·009 를 Fixed 로, QA-D-004 를 "13-06 전환 완료, 필지 API 재확인만 Open" 으로.
- 기본값 D(permission_code 존재 미검증)는 변경하지 않음.

## 수정 파일
- `backend/app/modules/nav_menu/router.py`
- `tests/backend/integration/nav_menu/test_nav_menu_api.py`
- `tests/backend/integration/authz/test_authz_middleware.py`
- `reports/junit-it-wo009b.xml`(산출물), 이 RESULT 파일
