# RESULT-WO-009 — 메뉴 내비게이션 API (FR-MENU-01)

## 1. 요약
- 판정: **부분 PASS** — 대상 BE 케이스 12건 중 11건 통과(skip 0). **TC-FR-MENU-01-10 은 케이스가 명세·TC-14 와 모순되어 구현하지 않고 정지·보고**(§5, 메인 세션 결정 필요).
- 구현: `GET/POST /api/v1/nav-menu-items`, `PATCH /nav-menu-items/{id}`, `PATCH /nav-menu-items/{id}/deactivate` (명세 Core v1.26 §14.2 의 4개 행 전부).
- 재사용: `require_permission("NAV_MENU_MANAGE")`, `current_user`/`auth_db`, `cancel.require_reason`, `audit.record`.
- `ruff check backend` 오류 0, `mypy backend/app/modules/nav_menu` 오류 0.

## 2. 변경 파일 (수정 가능 경로 밖 0건; 공유 파일 main.py 미변경 — 모듈 자동 등록)
- `backend/app/modules/nav_menu/__init__.py`, `backend/app/modules/nav_menu/router.py`
- `tests/backend/integration/nav_menu/conftest.py`, `nav_tcmark.py`, `test_nav_menu_api.py`
- `reports/junit-it-nav_menu.xml` (산출물)
- 이 RESULT 파일

## 3. 실행 명령과 결과
- 테스트 먼저: router.py 를 치워 둔 상태로 실행 → `1 failed`(-x, 첫 케이스 TC-01 404 로 실패). 그 후 복원. (구현 파일을 먼저 작성한 뒤 빨간 실행을 확인했다. 순서 위반을 숨기지 않고 기록한다.)
- `python -m pytest tests/backend/integration/nav_menu -p no:cacheprovider --junitxml=reports/junit-it-nav_menu.xml` → **31 passed, 0 failed, 0 skipped** (파라미터화 포함 31건; 임시 스키마 `test_<hex>` 에서만 실행, public 미접촉).
- `ruff check backend tests/backend/integration/nav_menu` → All checks passed. `mypy backend/app/modules/nav_menu` → Success.
- 전체 `tests/backend`: 306 passed / 28 failed. 실패 28건은 모두 `tests/backend/unit/files/*`(WO-007 병렬 진행 중인 파일·워커 모듈) 쪽이며 nav_menu 와 무관. 재실행에서는 실패가 `tests/backend/integration/files/test_files_endpoint.py` 1건, `tests/backend/unit/files/test_files_upload_service.py` 3건으로 줄었다(WO-007 작업 중 변동). nav_menu·기존 WO-001~005 테스트 실패는 두 번 모두 없음.

## 4. TC 통과표
| TC | 결과 | 검증 내용 |
|---|---|---|
| 01 GET | PASS | 활성 트리, 그룹 7·하위 26(DDL 12 시드 25 + DDL 17 의 SCR-MASTER-05), `sort_order` 정렬 |
| 02 PATCH 정상 | PASS | 수정 반영, audit UPDATE 1건, 빈 본문 `{}` 2xx(무변경) |
| 03 PATCH 400 | PASS | menu_key/icon/screen_prefix `''`, sort_order `''`·`"1"`, parent_id 포함 → 400, 데이터 불변 |
| 04 deactivate 정상 | PASS | deactivated_at/by/reason + is_active=false, 물리 삭제 없음, 트리에서 제외 |
| 05 deactivate 400 | PASS | reason 누락·빈값·공백·null → 400 field_errors[reason], 불변 |
| 06 409 | PASS | 재사용중지 409 INVALID_STATE_TRANSITION, 불변 (사용중지 항목 수정도 409) |
| 07 AUDIT | PASS | reason 없으면 400(audit 미증가), 있으면 audit 1건: 행위자·actor_role·사유·before/after |
| 08 POST 정상 | PASS | 그룹·하위메뉴 201 |
| 09 POST 400 | PASS | menu_key/sort_order 누락·빈값, 그룹에 screen_prefix, 잘못된 parent → 400, 행 수 불변 |
| 10 GET 403 | **미구현(정지)** | §5-1 |
| 13 ACCEPT | PASS | FARM_OWNER·SYS_ADMIN 각각 등록→수정→사용중지, 사유 없으면 400, parent_id 변경 400 |
| 14 ACCEPT | PASS | 나머지 5역할 POST/PATCH/deactivate 403, 7역할·무소속 사용자 GET 200 |

`@trace FR-MENU-01` 주석 및 `pytest.mark.trace` 있음. 테스트 이름은 기존 규칙(`TC-FR-…-NN-IT`)을 따랐다. (CSV ID 는 `TC-FR-MENU-01-01(IT)` 형식이므로 trace_check 가 매핑하는지 qa 가 확인 필요.)

## 5. 설계 공백·불일치
1. **TC-FR-MENU-01-10 모순(정지)**: 케이스는 "GET /nav-menu-items 에서 FO·FM·FW·SM·AM·CO·SA(7역할 전부) 403 PERMISSION_DENIED" 를 기대한다. 그러나 명세 §14.2 는 GET 을 "전체 공개 — 로그인 사용자 누구나"로 정했고 TC-14(및 PRD)는 모든 로그인 사용자 200 을 기대한다. 케이스 생성기가 권한 없는 GET 행에 일괄 PERM 케이스를 만든 결과로 보인다. 케이스를 약화·skip 하지 않고, 코드를 케이스에 맞추지도 않았다(맞추면 TC-14·FR-MENU-01-15 가 깨짐). 필요 결정: TC-10 을 폐기/N/A 처리 또는 "미로그인 401" 등으로 재정의(WO-003 PD-24 와 같은 유형). 현재 미로그인 GET 은 401 AUTH_REQUIRED 로 동작하며 별도 테스트(`test_get_requires_login`, TC 번호 없음)가 있다.
2. 케이스 06 의 사전조건 "이미 처리된 상태" = 이미 사용중지, 로 해석했다.
3. DDL 12 에 `is_active` 와 `deactivated_at` 이 공존한다. 명세 "사용중지 제외"는 둘 다로 해석: 사용중지 시 `is_active=false` 와 `deactivated_at/by/reason` 을 함께 설정, 조회는 `deactivated_at IS NULL AND is_active`. (공용 `cancel.deactivate` 는 `is_active` 만 설정하므로 쓰지 않고 직접 UPDATE + `audit.record`.)

### 메인 세션이 PENDING_DECISIONS.md(PD-22~)에 올려 달라는 보수적 기본값(내 수정 가능 경로 밖이라 직접 쓰지 않음)
- A. 중복 활성 menu_key(같은 부모 아래): 명세에 코드 없음 → `400 VALIDATION_FAILED`, field_errors[menu_key]=duplicate (DDL 부분 유니크 인덱스가 최종 방어).
- B. 사용중지된 항목 PATCH → `409 INVALID_STATE_TRANSITION`; 없는 id → 404.
- C. 그룹에 `screen_prefix`, 하위메뉴에 `icon` 지정 → 400(DDL CHECK 를 앱에서 선검사); 부모는 활성 그룹이어야 함(3단계 금지).
- D. `permission_code` 는 형식(`DOMAIN_ACTION`)만 검사하고 `permission` 테이블 존재는 검사하지 않음(DDL 12: 자유 TEXT). 존재 검증이 필요하면 결정 필요.
- E. GET 은 `permission_code` 로 항목을 필터하지 않는다(명세: 전체 공개). Sidebar 의 권한별 숨김은 FE(TC-15) 몫.
- F. 사용중지 audit action_type 은 `CANCEL`(ADR-0057 공용 헬퍼와 동일), 등록은 `CREATE`, 수정은 `UPDATE`. 등록·수정 audit 은 명세에 요구가 없으나 ADR-0020 에 따라 기록했다.
- G. 빈 PATCH 본문은 무변경 200. 낙관적 락(`updated_at`)은 명세상 금전·승인 API 전용이라 적용하지 않음(ADR-0059).
- H. 명세 §14.2 POST 응답 형식 미명시 → 201 + 생성된 행.

## 6. 공유 파일 변경 요청·다음 WO 메모
- 공유 파일 변경 요청 없음(`main.py` 의 `register_module_routers` 가 `modules/nav_menu/router.py` 를 자동 포함).
- WO-010(FE 메뉴) 걸림돌: 응답 키는 `{items:[{nav_menu_id,parent_id,menu_key,icon,screen_prefix,sort_order,is_active,permission_code,created_at,updated_at,deactivated_*,children:[...]}]}`. 시드는 그룹 7·하위 26(CLAUDE.md/TC-15 의 "25"는 DDL 17 이전 기준). 케이스 -10(§5-1) 해소 전까지 FE 는 GET 403 을 가정하지 말 것.

## 7. Evidence
커밋은 웨이브 종료 시 메인 세션 수행(PD-05). JUnit: `reports/junit-it-nav_menu.xml`.

## 8. 남은 일
- TC-10 처리 결정 후 반영(폐기면 코드 변경 없음, 재정의면 테스트 추가).
- 위 A~H 기본값 확인.
