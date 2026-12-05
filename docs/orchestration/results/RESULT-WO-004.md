# RESULT-WO-004 — 권한 미들웨어 (Permission 의존성, 교집합, 민감필드 제거, 역할·데이터 범위 조회 API)

## ① 요약
**부분 완료.** 권한 미들웨어와 조회 API를 구현했고 authz 테스트 45건 중 43건 통과, 2건 FAIL(둘 다 TC-FR-AUTH-16-04의 케이스↔시드 불일치, 코드로 우회하지 않음). 자기 보고이며 qa 독립 검증 전이다. FR-AUTH-16·18의 BE 케이스 중 16-04 하나가 미통과이므로 FR 완료는 주장하지 않는다. FR-AUTH-02·03·04·12·19 완료도 주장하지 않는다(04-04는 테스트 전용 라우트로 메커니즘만 확인).

| 완료 조건 | 결과 | 근거 |
|---|---|---|
| BE 케이스 통과(PD-07 건 제외, skip 0) | **FAIL(추가 불일치 1건)** | 16-01·18-01·18-02·18-05·18-06 통과. 16-04: 정규식 통과, 건수 70(PD-07)과 AUTH_ROLE_GRANT 도메인_동작 합성 불일치(신규, ⑤-2)는 실패 그대로 기록 |
| 교집합 단위 테스트(역할 맞고 범위·상태 불일치 → 403/409) | PASS | unit 27건 + IT `test_multi_role_is_intersection_not_union`, `test_business_state_is_checked_last_and_gives_409` |
| 토큰에 역할 없음, 역할 회수 후 같은 토큰 403 | PASS | `test_token_carries_no_role_and_every_request_is_re_evaluated_in_db`(클레임 sub/exp/iat/jti만). 소속 REMOVED·농가 비활성도 즉시 403, 사용자 비활성은 401 |
| 추가 지시 1: TC-06 원문 7건 제거 + 재정의 ①~⑤ 구현 | PASS(테스트 전용 라우트) | ③ 참고 |
| 추가 지시 2: TC-09 보강 | PASS(범위 한정) | ③ 참고 |
| 추가 지시 3: 다중 역할·FW 민감필드·/auth/* 무의존성·401/403 구분 | PASS | ③ 참고 |
| 추가 지시 4: QA-D-003 | PASS(기동부 배선은 공유 파일, ⑥ 요청) | ② 참고 |
| `ruff check backend`, `mypy backend/app/core backend/app/modules/authz` | PASS | All checks passed / no issues in 12 source files |

## ② 변경 파일 (수정 가능 경로 밖은 지시에 따른 3건)
- 신규 `backend/app/core/permissions.py`: `require_permission(code, farm_param, field_param, state_check)`, 순수 판정 `evaluate`(계정 범위 → 역할 → 데이터 범위 → 업무 상태, 교집합), `authorize`(서비스에서 농가를 행으로 알 때), `accessible_field_ids`/`ensure_field_access`(ASSIGNED_FIELDS), `require_distinct_actors`(BMD-0017 헬퍼, WO-311용), `collect_route_permissions`, 명명 정규식.
- 신규 `backend/app/core/sensitive.py`: `strip_fields`, `filter_sensitive`, `must_hide_sensitive`, 필드 집합 3종.
- 신규 `backend/app/modules/authz/{__init__,router}.py`: `GET /role-permissions`, `GET /role-data-scopes`(AUTH_ROLE_GRANT, 선택 `farm_business_id`).
- 신규 테스트: `tests/backend/unit/authz/`(교집합·민감필드·JWT 키 3파일), `tests/backend/integration/authz/`(conftest, authz_tcmark, 3파일), `tests/backend/factories/memberships.py`.
- **경로 밖(추가 지시로 허용)**: (a) `tests/backend/integration/auth/test_auth_login.py` — TC-06 원문 7건을 skip·xfail 없이 제거하고 PD-24 사유 주석을 남김. 대신 "7역할 모두 로그인 200" 테스트(TC-01 이름)로 교체. (b) `backend/app/core/config.py` — QA-D-003: `JWT_MIN_KEY_LENGTH=32`, `Settings.validate_jwt_key()`, `Settings.from_env(..., require_jwt_key=False)`. 기본 동작은 그대로(WO-002 core 테스트가 키 없음·14자 키를 단언). (c) `docs/orchestration/wo/WO-004.md` 진행 로그.
- DDL·PRD·API·화면·Permission·matrix·test_cases·DECISIONS 수정 0건. 비밀 기록 0건(.env 미접근, JWT 키는 테스트 세션 난수).

## ③ 실행 명령과 결과
- 최초 실행(구현 전): `python -m pytest tests/backend/integration/authz tests/backend/unit/authz -p no:cacheprovider -q --junitxml=reports/first-run-authz-before-impl.xml` → 수집 오류 3건(`app.core.permissions` 등 모듈 없음), 통과 0.
- 최종: 같은 명령, `--junitxml=reports/junit-it-authz.xml` → **45건: 43 passed, 2 failed, 0 skipped**. 실패 2건 = `test_permission_codes_follow_naming_regex_and_split_into_domain_action[TC-FR-AUTH-16-04-IT]`, `test_permission_list_has_seventy_codes_literal_case_text[TC-FR-AUTH-16-04-IT]`.
- 회귀: `pytest tests/backend/integration/auth tests/backend/unit/core` → **80 passed**(TC-06 원문 7건 제거, 로그인 7역할 200 테스트 7건 추가).
- `ruff check backend`(및 새 테스트 경로) 0, `mypy backend/app/core backend/app/modules/authz` 0, `trace_check`(dry-run) 결함 0, `python -m app.db.sweep` orphan 0. farm_db public 접속·조회 0건(모든 DB는 `test_<hex>` 임시 스키마).
- 추가 지시 상세
  - TC-06 ①~⑤(`test_login_is_not_access_redefined_steps_1_to_5`): 로그인 3계정 모두 200 → ① 소속 없음 403 PERMISSION_DENIED ② FW가 NAV_MENU_MANAGE 라우트 403 ③ FO 허용(농가·NAV_MENU_MANAGE 둘 다) ④ 타 농가 403 ⑤ 토큰 없음 401 AUTH_REQUIRED, 403 후 nav_menu 행 수 불변. **실제 `PATCH /nav-menu-items/{id}`와 필지 API는 아직 없어(WO-009·W1) 테스트 전용 라우트**(실제 `require_permission`, 코드 NAV_MENU_MANAGE·FIELD_VIEW)로 검증했다. 실제 API가 생기면 같은 단언으로 재확인해야 한다.
  - TC-09 보강: 소속 없는 사용자 403 → 같은 토큰으로 소속 추가 직후 200(요청마다 DB 판정).
  - 다중 역할: FW+SM은 SALES_VIEW를 SM만 부여(ctx.roles=[SALES_MANAGER]); FW(A)+FO(B)는 A의 SALES_VIEW 403·B 200(합집합 아님); 스코프는 부여 역할의 것만.
  - FW 비노출: 응답 본문에서 unit_price_amount·paid_amount·net_profit_amount·profit_rate_pct 제거(중첩 포함), FO·FW+FO는 유지(테스트 전용 라우트).
  - `/auth/*`에 권한 의존성 없음(`collect_route_permissions`), 401(토큰 없음·변조)과 403(CONSULTANT가 NAV_MENU_MANAGE) 구분.

## ④ TC 통과표
| TC-ID | 결과 | 비고 |
|---|---|---|
| TC-FR-AUTH-16-01(IT) | PASS | API 명세 Core v1.26·Extended v1.10 Permission 열의 코드(역할명 제외, 50종 이상) 전부 정규식·시드 일치 + 라우트 선언 코드 검증 |
| TC-FR-AUTH-16-04(IT) | **FAIL** | 정규식 PASS, v1.11 매트릭스 추출본(71)과 시드 일치 PASS, **건수 70 FAIL(PD-07)**, **도메인_동작 합성 FAIL(신규 ⑤-2)** |
| TC-FR-AUTH-18-01(IT) | PASS | FO·SA 200 |
| TC-FR-AUTH-18-02(IT) | PASS | FM·FW·SM·AM·CO 403, 타 농가 FO 403, 소속 없음 403, 무인증 401, DB 불변 |
| TC-FR-AUTH-18-05(IT) | PASS | 5종 스코프, 역할 매핑(ADR-0041+SYS_ADMIN=ALL_FARM), role_permission 189건이 매트릭스 추출본과 일치 |
| TC-FR-AUTH-18-06(IT) | PASS(테스트 전용 라우트) | field·crop_cycle·field_assignment를 팩토리로 삽입. 배정 필지만 목록·조회, 해제된 배정·타 농가 필지는 제외/403 |
| TC-FR-AUTH-13-06(IT) | PASS(재정의판, 테스트 전용 라우트) | ③ 참고 |
| TC-FR-AUTH-13-09(IT) | PASS(보강) | ③ 참고 |
| TC-FR-AUTH-04-04(IT) | 메커니즘만 확인 | 실제 GET /dashboard/metrics 등은 W3. FR-AUTH-04 완료 주장 안 함 |

## ⑤ 설계 공백·불일치 (메인 세션이 PENDING_DECISIONS에 PD-25 이후로 등록 요청)
1. **PD-07 확인**: 16-04의 "70개"는 시드 71과 불일치. 케이스 원문(70)대로 실패시켰다. v1.11 매트릭스 추출본은 이미 71개이며 시드와 일치.
2. **신규: AUTH_ROLE_GRANT의 domain_code/action_code**: 시드는 domain `AUTH_ROLE_GRANT`, action `MANAGE`이고, 나머지 70개는 코드 = domain_action이다. 케이스 "도메인_동작 규칙" 합성 단언이 이 1건에서 실패. 코드 값은 명세·매트릭스와 같으므로 시드 행 domain/action 정정(DDL 18, 별도 결정) 또는 케이스 완화 중 택일 필요. 임의 수정 안 함.
3. **SYS_ADMIN 소속 모델**: user_farm_role.farm_business_id가 NOT NULL이라 SYS_ADMIN도 어떤 농가에 소속되어야 하며, 농가 범위 호출에서 계정 범위 우회는 두지 않았다(교집합 보수 적용). SYS_ADMIN이 다른 농가 자원을 다룰 때의 규칙은 설계에 없음. 농가 미지정 호출은 활성 소속이 하나라도 있으면 판정.
4. **데이터 범위 의미**: ADR-0041은 5종 값과 매핑만 정의. 구현은 ASSIGNED_FIELDS=배정 필지 행 제한, READ_ONLY=VIEW 동작만, ALL_FARM·SALES_DATA·FINANCIAL_DATA=추가 제한 없음(권한 코드가 이미 역할별로 갈림). SALES_DATA·FINANCIAL_DATA에 별도 행/필드 제한이 필요한지 설계에 없음. READ_ONLY는 항상 적용되어 CONSULTANT의 ACCOUNT_CREATE는 이 의존성으로는 거부된다(가입은 비로그인 흐름이라 영향 없음).
5. **민감 필드 목록**: FR-AUTH-04·DDL이 이름 붙인 최소 집합만(unit_price_amount, paid_amount, net_profit_amount, profit_rate_pct). sales_amount·total_sales_amount·subsidy_breakdown 등 확장 여부, unit_price_amount 이름 충돌(자재 단가 동명)은 엔드포인트 WO·설계 확정 필요. 헬퍼는 `fields` 인자로 엔드포인트별 지정 가능.
6. **응답 형식 가정**: 두 조회 API는 `{"items": [...]}`(role_permission: role_permission_id·role_code·permission_id·permission_code, role_data_scope: role_data_scope_id·role_code·data_scope_code). 명세는 `→ role_permission.*`만 기재. 쓰기(SYS_ADMIN)는 이 WO 범위 밖.
7. FIELD_WORKER 필지 제한은 배정이 작형 단위(ADR-0108, DDL 11)라 작형→필지로 환산했다.

## ⑥ 공유 파일 변경 요청 / 다음 WO 메모
- **요청**: QA-D-003의 "기동 시 즉시 실패"를 완결하려면 운영 진입점(`backend/app/main.py` `create_app` 또는 uvicorn 기동부)에서 `Settings.from_env(require_jwt_key=True)` 또는 `settings.validate_jwt_key()`를 호출해야 한다. main.py는 core 동결이라 건드리지 않았다. 현재 키 누락은 요청 시점 500(fail-closed)이며 기동은 막지 않는다. 개발 `.env`에 `JWT_SECRET_KEY`(32자 이상)가 없으므로 배선 전에 키 설정이 필요하다.
- WO-005·009 사용법: `Depends(require_permission("CODE"))` → `AuthzContext`(roles, data_scopes, farm_business_id). 농가는 경로·쿼리의 `farm_business_id`에서 읽고, 본문·행에서 알게 되면 `authorize(conn, user_id, code, farm_id)`를 호출. FW 행 제한은 `field_param=` 또는 `accessible_field_ids`. 응답은 `filter_sensitive(ctx.roles, body, fields)`. 마감 잠금(409)·상태 전이는 `state_check`로 연결.
- 라우터는 `modules/authz/router.py`가 `register_module_routers`로 자동 등록된다.
- 걸림돌: 실제 nav-menu·필지 API 부재로 TC-06·18-06·04-04는 테스트 전용 라우트 검증이다(WO-009·W1 이후 재확인). 16-04는 PD-07·⑤-2 결정 전까지 미통과. FastAPI 0.139의 지연 라우터 구조 때문에 `collect_route_permissions`가 `effective_route_contexts`를 사용(버전 의존).

## ⑦ Evidence
커밋 없음(PD-05). JUnit: `reports/junit-it-authz.xml`(최초 `reports/first-run-authz-before-impl.xml`), `reports/junit-it-auth.xml`(회귀).

## ⑧ 남은 일
16-04 두 건의 결정(PD-07, ⑤-2) 후 케이스/시드 정정, qa 독립 검증, QA-D-003 기동부 배선, 실제 API 생성 후 TC-06·09·18-06 재확인.
