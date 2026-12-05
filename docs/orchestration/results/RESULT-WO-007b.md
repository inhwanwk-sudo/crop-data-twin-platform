# RESULT-WO-007b — QA-WO-006-007-010 후속 (ADR-0163)

## 요약: PASS (자기 보고, qa 재검증 전)
테스트-우선: 수정 전에 재현 테스트를 먼저 작성해 실패를 확인한 뒤 구현했다. 이 WO는 FR·TC 완료를 주장하지 않는다(신규 테스트에 `TC-` 없음, 기존 TC-FR-MENU-01-13/14 이름은 건드리지 않음). matrix·DDL·명세·케이스·DECISIONS 수정 0건, 커밋·푸시·설치 0건, farm_db public 접근 0건(임시 스키마 `test_<hex>`), `.env` 값 비기록, git 되돌리기 명령 사용 0건, frontend 경로 무변경.

| 결함 | 처리 | 근거·테스트 |
|---|---|---|
| QA-D-013 | 수정 | `core/permissions.py`: `SYS_ADMIN_GLOBAL_PERMISSIONS`(NAV_MENU_MANAGE, OTP_PROVIDER_MANAGE, AUTH_ROLE_GRANT, ACCOUNT_UNLOCK). `primary_role_code='SYS_ADMIN'`·활성 사용자가, 농가를 지정하지 않은 호출에서, 시드(role_permission)가 SYS_ADMIN에게 그 코드를 부여한 경우에만 소속 없이 통과. 근거: DDL 18 SYS_ADMIN 부여 + API 명세 Core v1.26 §14.2·§14(OTP·역할 매핑)가 전사 자원. 계정 전역 보기·그 밖 코드는 PENDING_DECISIONS PD-27 |
| QA-D-014 | 수정 | `core/idempotency.py`: 정규화(정렬·디코드) 쿼리를 `request_hash`에 포함(DDL 유일 제약은 그대로이므로 다른 쿼리 = 같은 행 + 해시 불일치 = 409). 쿼리가 비면 해시는 기존과 동일. 재생 시 권한 재평가 없음은 모듈 문서·README에 수용 위험으로 기록 |
| QA-D-010 | 수정 | `core/files.py`: MPO를 JPEG로 취급(첫 프레임, 메타데이터 제거 동일) |
| QA-D-011 | 수정 | `MAX_IMAGE_PIXELS=50_000_000`, 디코드 전 헤더 크기로 413, Pillow 경고를 오류로 승격(413) |
| QA-D-012 | 수정 | JPEG COM 제거(JPEG·MPO) |
| QA-D-016 | 수정 | 테스트 ruff 오류 전부 수정(아래 참고: `ruff check backend tests/backend` 기준 실제로 13건이었음) |
| QA-D-017 | 코드 변경 없음 | W4 DDL 21 예정(ADR-0163 §4) |
| QA-D-015 | 문서화만 | `backend/app/core/README.md`, W3 WO에 "새 키 재시도에도 이중 처리 없음" 케이스 필요 |

## 수정 전 재현(실패 기록)
- `python -m pytest tests/backend/integration/authz/test_authz_sys_admin_global.py tests/backend/integration/nav_menu -k "wo007b or sys_admin or global"` → **3 failed, 6 passed**(소속 없는 SYS_ADMIN 목록·전역 라우트·메뉴 POST 가 403; 거부 테스트 6건은 처음부터 통과 = 기존 거부 동작 보호).
- `... idempotency -k query` → **3 failed**(같은 키 다른 쿼리가 재생됨; 해시가 쿼리를 무시).
- `... unit/files` → **8 failed, 31 passed**(MPO 415, 폭탄 PNG 통과/415, 화소 상한 상수 없음, COM 잔존).
- 구현 후 같은 파일들이 모두 통과.

## 이미지 폭탄 메모리 측정(실행함)
구현 후 프로세스 작업집합 최고치(Windows `GetProcessMemoryInfo`): 257KB PNG 9400x9400 RGB → 413, 164KB PNG 13000x13000 L → 413, 둘 다 최고치 77MB → 77MB(증가 0, 0.02초). 수정 전 QA 측정은 같은 입력에서 +약 700MB. 회귀 테스트는 추가로 `ImageFile.load`를 실패시켜 "디코드 없이 거부"를 단언한다.

## 실행 명령과 실제 출력
- `ruff check backend tests/backend` → `All checks passed!` (수정 전 13건: tests/backend/conftest.py F401, test_db_schema_cases.py FURB167 x3·C408, factories/db_rows.py FURB157·UP017, integration/files/conftest.py F401 x2·RUF100, unit/core/test_core_db_session.py B008 x3. QA-D-016의 3건 외 10건은 루트에서 실행할 때만 적용되는 규칙이었음. 모두 의미 변경 없이 수정)
- `python -m pytest tests/backend/unit tests/backend/integration -p no:cacheprovider --junitxml=reports/junit-be-wo007b.xml` → `372 passed, 1 warning in 176.73s` (실패 0, skip 0; 시작 시점 기준선은 이 WO 전 실행에서 전부 통과)
- `mypy backend/app/core backend/app/modules/authz backend/app/modules/nav_menu` → `Success: no issues found in 20 source files`.
- 전체 `mypy app`(backend 디렉터리에서) → 14건 오류가 있으나 모두 이번에 건드리지 않은 파일(`app/db/conn.py`·`migrate.py`·`introspect.py`·`devschema.py`, `app/modules/auth/service.py:175` 불필요한 type: ignore). 기존 상태이며 이번 WO 범위 밖이라 수정하지 않음(WO-001/003 담당).

## 변경 파일
- 코드: `backend/app/core/permissions.py`, `backend/app/core/idempotency.py`, `backend/app/core/files.py`, `backend/app/core/README.md`
- 신규 테스트: `tests/backend/integration/authz/test_authz_sys_admin_global.py`(6)
- 추가 테스트: `tests/backend/integration/authz/conftest.py`(테스트 전용 라우트 3개), `tests/backend/integration/nav_menu/test_nav_menu_api.py`(2), `tests/backend/integration/core/idempotency/test_idempotency_key.py`(3), `tests/backend/unit/files/test_files_upload_service.py`(10 케이스 함수, 파라미터 포함 11건)
- ruff 정리: `tests/backend/conftest.py`, `tests/backend/db/test_db_schema_cases.py`, `tests/backend/factories/db_rows.py`, `tests/backend/integration/files/conftest.py`, `tests/backend/unit/core/test_core_db_session.py`
- 문서: `docs/orchestration/PENDING_DECISIONS.md`(PD-27), 이 파일. `reports/junit-be-wo007b.xml` 생성.

## 설계 공백·주의
- PD-27: 계정 전역 보기(`ACCOUNT_MANAGE`는 SYS_ADMIN에 시드 없음), CODE_MASTER·DATA_SOURCE 전역 여부, `primary_role_code` 위조 방지(가입 API가 역할을 받지 않음을 W1에서 테스트).
- 재생 시 권한 비재평가·완료 기록 실패 후 48시간 409는 ADR-0163이 수용한 위험이다.
- 심볼릭링크 탈출은 이번에도 Windows 권한 문제로 미검증(리눅스 CI 권장).
