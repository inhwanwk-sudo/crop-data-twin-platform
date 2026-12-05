# QA-WO-003 — 인증 코어 독립 검증 (2026-11-19)

## 판정
**조건부 PASS**: 케이스 -01~-05, -09, -10은 독립 재실행으로 통과. -06은 원문 기준 FAIL이 맞고(케이스 모순), 이번에 재정의했다. 재정의된 -06은 WO-004 이후에만 검증 가능하므로 FR-AUTH-13은 아직 Done이 아니다(FE -07·-08도 미구현). 코드 결함(차단급)은 없고, 설계·배포 관찰 4건을 DEFECTS에 기록했다.

## 직접 실행한 명령과 결과
- `python -m pytest tests/backend/integration/auth -p no:cacheprovider -q` → **46건: 39 passed, 7 failed**(실패 7건 전부 `test_login_denied_for_every_role_literal_case_text[<7역할>-TC-FR-AUTH-13-06-IT]`, 구현자 보고와 동일).
- `ruff check backend` → All checks passed.
- `mypy backend/app/modules/auth` → Success: no issues found in 8 source files.
- `python scripts/trace_check.py` → rows=164, junit_testcases=19, catalog_cases=1570, 결함 1건(FR-AUTH-13 일부 Failing = -06). 정정 전후 동일(JUnit 리포트가 재생성되기 전이라 -06 실패가 남음; 이는 정상이며 backend-developer가 테스트 수정 후 재실행해야 사라진다).
- `python scripts/trace_render.py --check` → 정정 직후 "다름"(생성 뷰 미갱신) → `python scripts/trace_render.py`로 뷰 재생성 → "일치".

## 코드 리뷰 결과 (ADR-0020·0081·0160·0161, API 명세 §0.5.2·§14)
일치 확인: 액세스 토큰 HS256·15분·클레임 sub/exp/iat/jti만(역할·농가 없음), 리프레시 256비트·SHA-256 hex만 저장·14일·회전, 재사용 시 같은 계보 폐기+401 REFRESH_REUSED, 모르는/만료/폐기 토큰 401 AUTH_REQUIRED, 로그아웃 204 멱등, Argon2id m=65536,t=3,p=1, 5회 실패 잠금 15분(5번째 실패 자체는 401, 경계 14:59/15:00 테스트), 없는/비활성 계정 동일 문구 AUTH_INVALID, IP당 분당 20회 429, 비밀번호·토큰 로그 미노출 테스트, 키 누락 시 fail-closed 500, `alg=none`·타 키·필수 클레임 누락 거부.
보안 점검:
- 타이밍: 없는/비활성 계정에 더미 Argon2 검증(`burn_password_check`) 수행 — 설계는 적절. 실측은 안 했다.
- 계정 열거: 로그인 응답 문구·상태는 동일. 단 423 잠금 응답이 존재 오라클(QA-D-002, 명세 준수).
- 토큰 해시: 원문 미저장, 계보 행 잠금(`FOR UPDATE`)으로 회전 경합 처리. 로그아웃 후 이미 사용된 토큰 제시는 REFRESH_REUSED(허용 범위).
- 시크릿: `repr=False`, 오류 메시지에 키 없음, `.env` 값 접근·기록 안 함. 강도 검증 없음(QA-D-003).
- 로그: access_log에 입력 user_id는 형식 검증(`^[a-z0-9]{4,20}$`) 통과분만 저장되므로 비밀번호 혼입 경로 없음.
- 요청 제한: 프록시 뒤 IP 공유 위험(QA-D-001).

## TC 테스트의 약화 여부
-01·-02·-03·-04·-05·-10은 케이스의 기대값(2xx, 400 VALIDATION_FAILED+field_errors+데이터 불변, 로그아웃 후 refresh 401 등)을 모두 확인하고 오히려 더 강하게 단언한다. 약화·skip·xfail 없음(skip 0). -09는 테스트 전용 라우트로 한정(QA-D-004, 범위 한정 통과로 인정). 구현자가 -06을 코드에 맞추지 않고 원문 그대로 FAIL로 둔 것은 올바른 처리다.

## TC-FR-AUTH-13-06 정정 (PD-07·PD-17·PD-24 권장안, ADR-0155 §2)
**모순 확인**: 원문 "FO·FM·FW·SM·AM·CO·SA가 POST /auth/login 호출 시 403". API 명세 Core v1.26 §14 로그인 Permission = "(비로그인)", -01(권한 보유 역할이 로그인하면 2xx)·-09(로그인 200)와 동시에 성립 불가. 템플릿(PERM)이 비로그인 엔드포인트에 기계 적용된 산물이다. 직접 실행으로도 7건 모두 `200 != 403`.

**재정의(폐기·삭제 아님, TC-ID 유지)**: `docs/traceability/test_cases.csv`의 `TC-FR-AUTH-13-06(IT)` 한 행만 수정.
- Title: 로그인 성공 ≠ 접근권한 — 소속·역할이 없거나 부족한 계정은 보호된 업무 API에서 403
- Preconditions: 로그인 가능한 활성 계정 3종(소속 없음 / 농가 A의 FIELD_WORKER / 농가 A의 FARM_OWNER), 각자 로그인해 토큰 확보(로그인은 모두 200). **WO-004 권한 미들웨어 이후 검증 가능(선행 WO-003·WO-004)**
- Steps/Expected: ① 소속 없음 → 농가 A 데이터 API 403 PERMISSION_DENIED ② FIELD_WORKER → FO·SA 전용 API(예: PATCH /nav-menu-items/{id}, NAV_MENU_MANAGE) 403 ③ FARM_OWNER 허용 ④ 타 농가 데이터 403/404 ⑤ 토큰 없음 401 AUTH_REQUIRED; 403마다 데이터 불변; 로그인 자체는 7역할 모두 200
- Spec_Ref: PRD FR-AUTH-13, API §14, ADR-0031, NFR-20, [재정의 2026-11-19, PD-24, ADR-0155 §2]
- Status: `Redefined(PD-24; 검증은 WO-004 이후)` (CSV에 별도 사유 열이 없어 Spec_Ref와 Status에 사유·근거를 기록했다. 스크립트는 Status 값을 판정에 쓰지 않음을 확인.)
- 원본 보존: 변경 전 행은 스크래치패드 백업과 git 이력(`docs/traceability`는 현재 untracked이므로 첫 커밋 전까지는 백업에만 있음)에서 확인 가능. 변경 전 문구(원문): "POST /auth/login — 권한 없는 역할·범위 밖 계정은 403 / 허용 역할 - / 거부 역할 FO,FM,FW,SM,AM,CO,SA / 403 PERMISSION_DENIED". 이 원문은 본 문서에 보존한다.
- 정합: matrix.csv의 Test_IDs·Notes는 변경 불필요(TC-ID 불변). `gen_test_cases.py` 실행 안 함(--force 금지 준수). 생성 뷰 `docs/design/영농경영플랫폼_테스트케이스정의서_v1.0.md`는 `trace_render.py`로 재생성(해당 1행만 변경 확인), `TRACEABILITY_MATRIX.md` 변경 없음.
- 주의: gen_test_cases.py를 --force로 돌리면 이 정정이 덮어쓰기 되므로 금지 유지.

## backend-developer 요청 사항
1. `tests/backend/integration/auth/test_auth_login.py`의 `test_login_denied_for_every_role_literal_case_text`(7건)를 **삭제가 아니라** 재정의된 -06에 맞춰 교체하라. 단 ②·③·④·⑤는 WO-004의 권한 미들웨어와 실제 보호 API(또는 WO-004가 제공하는 테스트용 권한 라우트)가 있어야 하므로, WO-004 완료 시점에 구현하고 그 전까지는 현재 테스트 7건을 **제거하되 사유를 남겨**(PD-24 재정의) 허위 FAIL을 없앨 것. skip/xfail로 숨기지 말 것. 케이스가 모순이라는 근거는 이 문서가 기록한다.
2. 과도기(WO-003~004 사이)에는 -06이 JUnit에 없으므로 `trace_check`가 FR-AUTH-13을 "Not Written"으로 보는 것이 정상이다(결함 아님으로 취급, FE 케이스도 미구현이므로 어차피 Done 불가).
3. 재정의 ①(소속 없음 → 403)은 -09와 겹치므로 -09의 테스트 전용 라우트를 WO-004 이후 실제 농가 데이터 API로 교체할 것(QA-D-004).

## 매트릭스 갱신 여부
`matrix.csv`는 **갱신하지 않았다**(`--write` 미사용). 이유: CONVENTION §9상 Test_Status는 FR 전체 케이스(-06 재정의분, -07·-08 FE 포함)가 통과해야 Passing이고, FE·Evidence가 없어 Overall은 Done이 될 수 없다. BE_Status=Done은 `@trace` 존재만으로 `trace_check.py --write`가 자동 계산하는 값이므로 사람이 손으로 고치지 않는다(필요 시 메인 세션이 `--write` 실행).

## 변경한 파일
- `docs/traceability/test_cases.csv`(-06 1행)
- `docs/design/영농경영플랫폼_테스트케이스정의서_v1.0.md`(생성 뷰, 1행, `trace_render.py`로 재생성)
- 신규 `docs/orchestration/DEFECTS.md`, `docs/orchestration/results/QA-WO-003.md`
- 앱 코드·DDL·PRD·설계 문서 수정 0건. 커밋·푸시 없음. farm_db public 접근 없음(임시 스키마 테스트만 실행됨), `.env` 값 출력·기록 없음.

## WO-004 주의사항
- `current_user`는 토큰에서 역할·농가를 읽지 않는다. 권한은 매 요청 DB 조회로 계산(ADR-0041)해야 하며 캐시 시 역할 변경 즉시 반영 케이스에서 실패한다.
- 비로그인·인증만 필요한 엔드포인트와 Permission 필요 엔드포인트를 구분하는 의존성을 만들 것(`/auth/*`는 "(비로그인)"이므로 권한 의존성을 붙이면 안 된다).
- 403 PERMISSION_DENIED는 인증 실패 401(AUTH_REQUIRED/TOKEN_EXPIRED)과 구분. 토큰 없음은 401, 소속·역할 부족은 403.
- 재정의 TC-06의 ①~⑤를 WO-004 테스트에 포함하고, 다중 역할 교집합(ADR-0031)·민감필드 제거(FW에게 판매단가·손익 비노출)도 응답 본문 기준으로 검증할 것.
- 오류 코드 레지스트리: WO-003이 `core/errors.py`에 `AUTH_ERROR_STATUS`를 추가했다(PERMISSION_DENIED는 기존 `SPEC_ERROR_STATUS`).
- QA-D-001(프록시 뒤 IP) 해결 방침을 배포 구성 확정 전에 ADR로 정할 것.
