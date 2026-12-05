# QA-WO-004 — 권한 미들웨어 독립 검증 (2026-11-19)

## 판정
**조건부 PASS**. 권한 미들웨어 구현(교집합, 매 요청 DB 판정, 401/403 구분, 민감 필드 제거)은 ADR-0031·0040·0041과 일치한다. 남은 FAIL은 TC-FR-AUTH-16-04의 케이스↔시드 불일치였고 케이스를 정정했다(아래). 단 농가 미지정 호출에서 여러 농가 역할·스코프가 합쳐지는 결함 QA-D-005(Medium)를 발견했다. FR-AUTH-16·18 Done 아님(16-04 테스트 미수정, FE 케이스·Evidence 없음).

## 직접 실행한 명령과 결과
- `python -m pytest tests/backend/unit/authz tests/backend/integration/authz tests/backend/integration/auth tests/backend/unit/core -p no:cacheprovider -q --junitxml=reports/junit-qa-wo004.xml` → **125건: 123 passed, 2 failed, 0 skipped**. 실패 2건은 구현자 보고와 동일(`...TC-FR-AUTH-16-04-IT` 두 건: `AUTH_ROLE_GRANT` 합성 불일치, 건수 71≠70).
- `ruff check backend` → All checks passed. `mypy backend/app/core backend/app/modules/authz` → no issues in 12 source files.
- 정정 후 `python scripts/trace_check.py` → 결함 0(rows=164, junit_testcases=26, catalog_cases=1570, dry-run). `python scripts/trace_render.py --check` → 정정 직후 "다름", `trace_render.py` 재생성 후 "일치".
- 순수 판정 재현(QA-D-005): `evaluate()`에 FW(A, ASSIGNED_FIELDS)+FO(B, ALL_FARM), farm=None 투입 → roles에 FO·FW 모두, `assigned_fields_only=False`, 판매단가 키 미제거. farm=A 명시 시 정상.

## 리뷰 결과 (ADR-0031·0040·0041, Permission v1.12, 매트릭스 v1.11)
- 교집합: 계정 범위 → 역할 → 데이터 범위 → 업무 상태 순서, 스코프는 권한을 부여한 역할 것만 사용(타 역할이 스코프를 빌려주지 않음). 농가를 명시한 호출의 다중 역할(FW+SM, FW(A)+FO(B))은 합집합이 아님을 확인.
- 매 요청 DB 계산: 캐시 없음, 토큰에 역할 없음, 소속 REMOVED·역할 회수·농가 비활성이 같은 토큰에서 즉시 반영되는 테스트 통과.
- 401/403: 토큰 없음·변조 401, 소속·역할·범위 부족 403, 상태 위반 409(마지막 평가). `/auth/*`에 권한 의존성 없음 확인(`collect_route_permissions`).
- 민감 필드: 응답 본문에서 키 제거(마스킹 아님), 중첩 포함, 입력 비변이. 목록은 4종(unit_price_amount, paid_amount, net_profit_amount, profit_rate_pct)뿐이라 확장 여부는 설계 공백(RESULT ⑤-5). 옵트인 구조는 QA-D-006.
- 재정의 TC-FR-AUTH-13-06 ①~⑤: ① 소속 없음 403 ② FW가 NAV_MENU_MANAGE 403 ③ FO 허용 ④ 타 농가 403 ⑤ 무토큰 401 + 403 후 데이터 불변 + 로그인 3계정 200, 재정의 내용과 일치. 단 `/_test` 전용 라우트이므로 WO-009 이후 재확인(QA-D-004). 원문 7건 제거는 skip/xfail 없이 사유 주석을 남겼고 7역할 로그인 200 테스트로 대체되어 약화 아님.
- TC-09 보강(같은 토큰으로 소속 추가 직후 200), 18-01·18-02·18-05·18-06, 16-01은 케이스 기대값을 충족하며 약화 없음. 18-06은 테스트 전용 라우트 범위 한정.
- 보안: SQL은 바인딩 파라미터만 사용, 코드 미등록 권한은 fail-closed 예외. 결함: QA-D-005(농가 미지정 호출 혼합·농가 파라미터 생략 시 약화), QA-D-006. SYS_ADMIN 소속 필요(QA-D-007, 설계 공백). 캐시 오염 경로 없음(캐시 자체가 없음).

## TC-FR-AUTH-16-04 정정 (PD-07 승인 + 신규 불일치, ADR-0155 §2, 자동 승인)
`docs/traceability/test_cases.csv`의 해당 1행만 수정. DDL 18 시드·DDL·명세는 수정 없음. `gen_test_cases.py --force` 미사용.
- 모순 확인: Permission매핑표 v1.12·DDL 18 시드는 71개. 70은 v1.11 시점 값. 시드의 `AUTH_ROLE_GRANT`만 domain_code=AUTH_ROLE_GRANT, action_code=MANAGE로 코드≠domain_action, 나머지 70개는 일치.
- 변경 전 원문(보존):
  - Expected: `모든 코드가 정규식 ^[A-Z0-9]+(_[A-Z0-9]+)+$ 와 도메인_동작 규칙에 맞음, 목록은 Permission매핑표 v1.11(70개)과 일치`
  - Spec_Ref: `PRD v1.23 FR-AUTH-16` / Status: `Defined`
- 변경 후: Expected에 "코드 = domain_code + '_' + action_code, 유일한 명시 예외 AUTH_ROLE_GRANT(domain_code=AUTH_ROLE_GRANT, action_code=MANAGE), 예외는 이 1건뿐이고 다른 코드가 어긋나면 FAIL, 목록은 Permission매핑표 v1.12(71개, 시드 permission 71행)와 일치". Spec_Ref에 `Permission매핑표 v1.12 · [정정 2026-11-19, PD-07/ADR-0155 §2]`, Status `Corrected(PD-07; AUTH_ROLE_GRANT 예외)`(QA-WO-003의 `Redefined(...)` 방식과 동일하게 Spec_Ref+Status에 사유 기록). 정규식 단언은 약화 없이 유지, 건수 단언은 71로, 예외는 정확히 1건 명시.
- 정합: trace_check 결함 0, trace_render `--check` 일치, matrix.csv 변경 없음(TC-ID 불변).

## backend-developer 요청 사항
1. `tests/backend/integration/authz/test_authz_scope_and_codes.py`의 TC-FR-AUTH-16-04 테스트 2건 수정(삭제·skip 금지): (a) 건수 단언 70→71, 테스트명/독스트링의 "seventy" 문구 정정. (b) 도메인_동작 합성 단언에서 `AUTH_ROLE_GRANT`만 예외로 두되, 예외 집합이 정확히 `{'AUTH_ROLE_GRANT'}`이고 그 행의 domain_code/action_code가 `AUTH_ROLE_GRANT`/`MANAGE`임을 단언(다른 코드 어긋나면 FAIL). 수정 후 재실행해 JUnit 갱신.
2. QA-D-005 수정: 필드 기반 접근에서 필드의 농가로 역할·스코프를 재계산하고, 농가 미지정 호출에서 FW(A)+FO(B)의 행 제한·민감 필드 제거가 풀리지 않게 하며, 농가 파라미터 누락 시 거부 옵션 추가. 회귀 테스트(field_param만 있는 라우트)를 포함.
3. WO-005에서 `main.py`에 `validate_jwt_key()` 배선(QA-D-003). WO-009·107 완료 후 TC-06·18-06 단언을 실제 API로 재확인(QA-D-004).

## 매트릭스 갱신 여부
`matrix.csv`는 갱신하지 않았다(`--write` 미사용). FR-AUTH-13·16·18은 FE 케이스 미구현·16-04 테스트 미수정·Evidence 없음으로 Done 불가.

## 변경한 파일
- `docs/traceability/test_cases.csv`(TC-FR-AUTH-16-04 1행)
- 생성 뷰(`trace_render.py` 재생성): `docs/TRACEABILITY_MATRIX.md` 및 테스트케이스정의서 뷰(해당 행)
- `docs/orchestration/DEFECTS.md`(QA-D-005~007, QA-D-003·004 갱신), `docs/orchestration/results/QA-WO-004.md`, `reports/junit-qa-wo004.xml`
- 앱·테스트 코드·DDL·명세 수정 0건. 커밋·푸시 없음, farm_db public 접근 없음, .env 값 출력·기록 없음.
