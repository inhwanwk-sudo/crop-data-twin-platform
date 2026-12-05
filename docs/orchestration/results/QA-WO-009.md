# QA-WO-009 — nav_menu API 독립 검증 (FR-MENU-01, 2026-11-19)

## 판정
**조건부 PASS**. 구현 BE 케이스 11건 통과, 명세 §14.2·ADR-0144와 일치. 결함 QA-D-008(Medium: null PATCH 500), QA-D-009(Low). TC-10(재정의)·TC-15(정정) 반영됨. FR-MENU-01은 FE 케이스(11·12·15)·TC-10 테스트·Evidence 미충족이므로 **Done 아님**(matrix.csv 미변경).

## 직접 실행한 명령과 결과
- `python -m pytest tests/backend/integration/nav_menu -p no:cacheprovider --junitxml=reports/junit-qa-wo009.xml` → **31 passed, 0 failed, 0 skipped**.
- `ruff check backend/app/modules/nav_menu tests/backend/integration/nav_menu` → All checks passed. `mypy backend/app/modules/nav_menu` → no issues (2 files).
- 임시 재현 테스트(QA-D-008) 실행 후 삭제(앱·테스트 코드 변경 0). 정정 후 `python scripts/trace_check.py` → 결함 0(rows=164, junit_testcases=37, catalog_cases=1570); `trace_render.py` 재생성 후 `--check` 일치.

## 리뷰 결과
- 권한: 변경 3종은 `require_permission("NAV_MENU_MANAGE")`; FO·SA 허용, FM/FW/SM/AM/CO 403 테스트 통과. GET 은 로그인 필수(무토큰 401), 명세 "전체 공개(로그인 사용자)"와 일치.
- 사유·감사·물리삭제: deactivate 는 `cancel.require_reason`(없음/공백/null 400), `deactivated_at/by/reason`+`is_active=false`, DELETE 라우트 없음, audit 에 actor_role·사유·before/after. 등록·수정 audit 도 기록(ADR-0020, 추가분 양호).
- 상태 전이: 재사용중지·사용중지 항목 수정 409 INVALID_STATE_TRANSITION, 없는 id 404, `FOR UPDATE` 행 잠금 사용.
- 낙관적 잠금: 명세·ADR-0059상 금전·승인 API 전용이므로 미적용이 맞다(결함 아님). 마감 가드: nav_menu 는 기간 데이터가 아니므로 해당 없음(결함 아님).
- 보안: SQL 은 전부 바인딩 파라미터. 동적 SET 컬럼명은 pydantic 모델 필드에서만 유래(`extra=forbid`), 주입 불가. 메뉴는 농가 비종속 전역 데이터라 IDOR 대상 없음.
- 약화 여부: skip/xfail 없음. TC-10 미구현은 케이스 모순을 문서화하고 보고한 것으로 정당. 약화 아님.
- 기본값 A~H(RESULT §5): 모두 합리적이며 결함 아님. A(중복 menu_key 400)는 DDL 부분 유니크 인덱스와 일치(경쟁 시 허점은 QA-D-009). D(permission_code 존재 미검증)는 DDL 12 자유 TEXT에 부합, 다만 오타 코드가 저장될 수 있어 "acceptance criteria undefined"로 둔다. F(CANCEL action_type)는 ADR-0057 헬퍼와 일관. G(빈 PATCH 200)는 TC-02와 일치. H(201)는 TC-13 기대와 일치.
- trace 인식: 테스트 이름 `TC-FR-MENU-01-NN-IT`가 trace_check 정규식(`-?\(?(IT)\)?`)으로 CSV `TC-FR-MENU-01-NN(IT)`와 매핑됨(junit 37건 인식, 미정의 TC-ID 결함 0). 결함 아님.

## 케이스 정정 (PD-07/ADR-0155 §2, 자동 승인) — test_cases.csv 해당 2행만 수정
수정 시 CRLF·BOM 형식 유지, `gen_test_cases.py --force` 미사용, DDL·명세 수정 없음.
### TC-FR-MENU-01-10(IT) — 재정의(폐기 아님)
변경 전 원문(보존):
- Title: `GET /nav-menu-items — 권한 없는 역할·범위 밖 계정은 403`
- Preconditions: `허용 역할 - / 거부 역할 FO, FM, FW, SM, AM, CO, SA`
- Steps: `거부 역할과 다른 농가 소속 사용자로 호출`
- Expected: `403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음`
- Spec_Ref: `Permission매핑표 v1.11 · NFR-20` / Status: `Defined`
변경 후: Title `GET /nav-menu-items 비로그인은 401, 변경 API(POST·PATCH·deactivate)는 NAV_MENU_MANAGE 없는 역할 403`; Steps ① 토큰 없이 GET ② 거부 5역할(FM·FW·SM·AM·CO)로 POST·PATCH·deactivate; Expected ① 401 AUTH_REQUIRED ② 403 PERMISSION_DENIED + 데이터·audit 불변(로그인 GET 200은 TC-14); Spec_Ref에 `API명세 Core v1.26 §14.2 · [재정의 2026-11-19, PD-07/ADR-0155 §2]`; Status `Redefined(PD-07; 원문 GET 7역할 403은 명세 §14.2·TC-14와 모순)`.
근거: 명세 §14.2 GET "전체 공개(로그인 사용자 누구나)", TC-14(로그인 전원 200). 원문대로 구현하면 Sidebar 전체가 깨짐.
### TC-FR-MENU-01-15(E2E) — 정정
- 변경 전 Expected 구절: `(그룹 7개·하위 25개 시드 기준)`, Spec_Ref `PRD v1.23 FR-MENU-01`, Status `Defined`.
- 변경 후: `(그룹 7개·하위 26개 시드 기준)`, Spec_Ref에 `DDL 017/ADR-0156 · [정정 2026-11-19, PD-07/ADR-0155 §2]`, Status `Corrected(PD-07; 시드 25→26, DDL 12 25개 + DDL 17 SCR-MASTER-05)`. 근거: 라이브 시드 26(WO-009 테스트가 DB로 확인).

## backend-developer 요청 사항
1. TC-FR-MENU-01-10 구현(`@tc("TC-FR-MENU-01-10-IT")`): ① 무토큰 GET 401 AUTH_REQUIRED(기존 `test_get_requires_login` 을 이 ID로 승격 가능) ② FM·FW·SM·AM·CO 로 POST/PATCH/deactivate 403 PERMISSION_DENIED이며 행 수·값·audit_log 건수 불변. 테스트 파일 상단 docstring 의 "미구현" 문구 정정.
2. QA-D-008 수정(menu_key·sort_order 의 null → 400)과 회귀 테스트 추가. QA-D-009(IntegrityError→400 duplicate) 권장.
3. TC-FR-MENU-01-15 는 FE(WO-010) 케이스이며 기대 건수가 26으로 정정됐음을 FE 에 전달.
4. QA-D-004: TC-FR-AUTH-13-06 테스트를 `/_test` 라우트에서 실제 nav-menu PATCH 로 전환(소속 없음·타 농가 사용자 403 단언 추가).

## 매트릭스 갱신 여부
`matrix.csv` 미갱신(`--write` 미사용). BE 12건 중 TC-10 미구현, FE 3건 미작성, Evidence 없음.

## 변경한 파일
- `docs/traceability/test_cases.csv`(TC-10, TC-15 두 행), 생성 뷰(`trace_render.py` 재생성: `docs/TRACEABILITY_MATRIX.md`, 테스트케이스정의서 뷰)
- `docs/orchestration/DEFECTS.md`(QA-D-008·009, QA-D-004 갱신), `docs/orchestration/results/QA-WO-009.md`, `reports/junit-qa-wo009.xml`
- 앱·테스트 코드·DDL·명세 수정 0건. 커밋·푸시 없음, farm_db public 접근 없음, .env 값 비기록.
