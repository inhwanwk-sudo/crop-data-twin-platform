# RESULT-WO-019 — W0 게이트 (qa-engineer)

## ① 요약: 조건부 PASS
W0 백엔드 전체를 처음부터 재실행해 WO별 통과 주장과 대조했고(불일치 없음), CI 워크플로(작성만)·라우트 린터·권한 매트릭스 골격·trace 연결·매트릭스 갱신을 마쳤다. 이 WO는 FR·TC 완료를 주장하지 않으며 새 테스트 이름에 `TC-` 접두사가 없다(trace_check "정의되지 않은 TC-ID" 0건 확인).
조건부인 이유: ① GitHub Actions는 실행해 보지 못했다(문법 검증만, 원격은 사용자 영역). ② FR-MENU-01은 케이스 15건이 전부 통과했지만 Evidence(커밋)가 없어 Done이 아니라 In Progress다. ③ 아래 결함 2건(QA-D-019·020, 둘 다 Low)과 요청 사항이 열려 있다. 3회 FAIL한 WO는 없다(W1로 넘길 수 있음).
접근 규칙 준수: 운영 `farm_db` public은 건수 집계(`python -m app.db.snapshot`)만 시작·종료에 실행(77개 테이블·행 수 동일, 고아 `test_*` 스키마 0). `.env` 값 기록 없음, git 되돌리기 명령·커밋·푸시·설치 없음, DDL·앱 코드·명세 수정 없음.

## ② 변경 파일 (수정 가능 경로 밖 0건)
- 신규 `.github/workflows/ci.yml`, `.github/scripts/db_bootstrap.sh`
- 신규 `scripts/ci_select_tests.py`(PR 변경 영역 통합 테스트 선택), `scripts/nfr_gate.py`(릴리스 NFR 게이트)
- 신규 `tests/qa/conftest.py`, `route_lint.py`(린터 본체), `test_route_lint.py`, `test_permission_matrix.py`, `test_ci_tools.py` — 24건
- `docs/traceability/test_cases.csv`: TC-DB-01 1행만 정정(아래 ⑤-3). `docs/traceability/matrix.csv`: 상태 열만(`trace_check.py --write`), `docs/TRACEABILITY_MATRIX.md`·`docs/design/…테스트케이스정의서_v1.0.md`는 `trace_render.py` 재생성.
- `docs/orchestration/DEFECTS.md`(QA-D-019·020, 미확인 항목), 이 결과서, WO-019 진행 로그.
- `reports/`(gitignore): `junit-all-be.xml`(최종), `junit-fe-unit.xml`, `junit-fe-e2e.xml`. 이전 JUnit 31개는 삭제하지 않고 세션 임시 폴더로 옮겼다(재현 필요 시 복구 가능).

## ③ 실행 명령과 결과 (최초 실행 기준)
| # | 명령 | 결과 |
|---|---|---|
| 1 | (기존 `reports/junit-*.xml` 전부 치운 뒤) `python -m pytest tests/backend -p no:cacheprovider --junitxml=reports/junit-be-first.xml` | **411 passed, 0 failed, 0 skipped**(154.9 s). 기존 RESULT 주장(unit+integration 372, WO-007b)과 DB 39건(WO-001) 합과 일치 |
| 2 | 같은 트리에서 `tests/backend tests/qa` 첫 실행 | **428 passed, 1 failed**: `test_schema_build[TC-DB-01-IT]`(77≠78). 원인은 실행 도중 메인 세션이 DDL 21을 등록(업무 테이블 78)한 것으로, backend가 같은 시각 테스트를 78로 고치는 중이었다. 실패는 실패로 남기고 JUnit은 `old_reports/junit-all-be-run2-1failed.xml`에 보존(결과표에는 쓰지 않음) |
| 3 | `python -m pytest tests/backend tests/qa -p no:cacheprovider --junitxml=reports/junit-all-be.xml` | **457 passed, 0 failed, 0 skipped**(168.4 s) = backend 433 + qa 24. 이 결과는 재시도의 초록이 아니라, 원인(DDL 21 반영 + 케이스 정정)이 바뀐 상태의 새 실행이다 |
| 4 | `cd frontend && npx vitest run` | **101 passed**(11 files). JUnit 재생성 |
| 5 | `cd frontend && npx playwright test`(모의 API) | **77 passed, 1 skipped, 0 failed**. skip 1건은 WO-010이 기록한 "모바일 전용 44px"(TC-ID 없음, 판정에 영향 없음) |
| 6 | `ruff check backend tests/backend tests/qa scripts/ci_select_tests.py scripts/nfr_gate.py` | 1건: `tests/backend/db/test_db_ddl21.py` import 정렬(WO-020 진행 중인 backend 파일, 읽기만 함). qa·scripts 쪽은 통과 |
| 7 | `cd backend && mypy app` | `Success: no issues found in 48 source files`(WO-019a 반영 후) |
| 8 | `python scripts/trace_check.py` | `defects found: 0`, junit_testcases=41, 정의되지 않은 TC-ID 0, skip 0, exit 0 |
| 9 | `trace_check.py --write` → `trace_render.py` → `trace_render.py --check` | 갱신 완료, `MD가 matrix.csv와 일치` |
| 10 | `python -m app.db.sweep` / `python -m app.db.snapshot` | 고아 스키마 0 / 시작·종료 스냅샷 `diff` 동일, 77개 |

실행하지 않은 것: GitHub Actions 실행, 실백엔드 Playwright(`e2e-real`, `menu/real`), PostGIS 컨테이너 부팅, 부하·NFR 측정. 이전 실백엔드 E2E 자기 보고(MENU-01 11·12·15 real)는 증거로 쓰지 않았다.

## ④ TC 통과표 (W0 BE·FE·DB, 최종 JUnit 기준)
| 대상 | 케이스 | 통과 | 비고 |
|---|---|---|---|
| TC-DB-01~11 | 11 | **11** | 실행 환경: 임시 스키마(001+004~021) |
| FR-AUTH-13 BE | 8 | **8** | 01~06·09·10 |
| FR-AUTH-13 FE(E2E 07·08) | 2 | 0 | W1 FE(WO-111) 범위. 미작성 = 실패 아님 |
| FR-AUTH-16 BE | 2 | **2** | 01·04. FE 02·03은 W1 |
| FR-AUTH-18 BE | 4 | **4** | FE 03·04는 W1 |
| FR-MENU-01 BE | 12 | **12** | |
| FR-MENU-01 FE | 3 | **3** | 11·12·15 (모의 API 기준) |
| **FR-MENU-01 합계** | **15** | **15** | Evidence 없음 → Overall=In Progress |
W0 BE 26건 전부 통과. FE 3건 통과(+W1 FE 6건 미작성).

## 라우트 린터·워크플로 요약
**린터**(`tests/qa/route_lint.py` + `test_route_lint.py`, 매 웨이브 실행, 앱의 등록 라우트 12개 순회):
- R1 업무 경로 DELETE 금지(예외: 본인 푸시 구독 해제 2경로, 현재 미존재). `idempotency_key` 만료 sweep은 worker의 DB 작업이라 라우트가 아님(ADR-0157, 문서화).
- R2 선언된 Permission 코드: 정규식·DDL 18 시드 존재·`code == domain_action`(예외 `AUTH_ROLE_GRANT` 1건, 시드에서 계산한 예외 집합이 정확히 이 1건이어야 통과).
- R3 권한 선언이 없는 라우트는 허용 목록(7건, 사유 기재)에 있어야 한다 — 새 무방비 라우트는 빌드 실패. 허용 목록의 낡은 항목도 실패.
- R4 API 명세 §0.5.3 금전·승인 16개 경로는 `IdempotentRoute` 필수(W3 이전엔 등록 라우트가 없어 공집합). 린터 자체 검사로 합성 앱에서 R1·R2·R3·R4 위반이 실제로 잡히는지 확인(공허한 통과 방지).
- 쓰기 라우트의 무토큰 호출은 전부 401 + 표준 오류 본문(error_code·message·field_errors·correlation_id).
**권한 매트릭스 골격**(`test_permission_matrix.py`): (a) 시드가 Permission매핑표 v1.12(71개, 동작)·역할권한매트릭스 v1.11(역할×코드 189쌍)·ADR-0041 범위 7쌍과 일치(docx 직접 파싱), (b) 앱의 권한 선언 라우트 전부에 7역할을 실제 로그인해 호출: 시드 허용(+READ_ONLY 쓰기 제외) 역할은 401/403이 아니고 나머지는 403 PERMISSION_DENIED + 표준 본문, 타 농가 FARM_OWNER는 403. 라우트가 늘면 자동 확장. CONSULTANT×ACCOUNT_CREATE는 시드 부여·서버 거부(PD-26)로 기대 모델에서 계산하며, 그 집합이 정확히 이 1건임을 별도 단언.
**ci.yml**(작성만): PR=ruff·mypy·UT 전부·QA 게이트·DB 스키마·변경 영역 IT(`ci_select_tests.py`)·FE 타입·단위·빌드·스모크 E2E(login·shell)·trace_check dry-run·`trace_render --check`; push main=전체 IT·전체 E2E(axe 포함)·trace dry-run·`--write` 미리보기(커밋 안 함); 야간(cron)=전체; 릴리스(태그 v*/수동 stage=release)=`nfr_gate.py`(NFR 케이스 19건 전부 통과해야 함 — 지금은 의도적으로 실패). PostGIS 서비스 컨테이너 `postgis/postgis:15-3.4`(Docker Hub에서 태그·amd64 확인, 2026-11-19). DB 비밀: 저장소 시크릿 미사용, 러너 안에서 난수 비밀번호 생성·마스킹, 운영 `farm_db` 접속 불가. YAML은 `yaml.safe_load` + 구조 테스트(`test_ci_tools.py`)로 검증.

## ⑤ 설계 공백·불일치
1. QA-D-019(Low): Permission매핑표 v1.12와 DDL 18 시드의 `domain_code`가 6개 코드에서 다르다. 동작 영향 없음, 기준 미정의(DEFECTS).
2. QA-D-020(Low): FR-AUTH-16에 backend `@trace` 없음 → BE_Status Not Started.
3. **케이스 정정(사유 기록·원문 보존, ADR-0155 §2, 메인 세션 요청)**: `docs/traceability/test_cases.csv` TC-DB-01 1행만. 변경 전 원문 — Steps: `빈 PostgreSQL(PostGIS)에 DDL 001, 004~018 을 순서대로 적용`, Expected: `오류 없이 완료, 업무 테이블 76개(spatial_ref_sys 제외) 존재`, Spec_Ref: `database/ddl · ADR-0019/0057/0089`, Status: `Defined`. 변경 후: DDL 범위 001·004~021, 업무 테이블 78개(001+004~018=76, DDL 19 idempotency_key, DDL 21 phone_otp), Spec_Ref에 `[정정 2026-11-19, ADR-0155 §2: DDL 범위 001·004~018→004~021, 76→78]`, Status `Corrected(DDL 19·21 추가분 반영)`. TC-ID·Layer·Type 불변, 약화 없음(76 확인은 유지). 다른 TC-DB(02~11)에는 테이블 수·DDL 범위 서술이 없어 변경 없음(TC-DB-08의 "DDL 009~016 재적용"은 재실행 안전성 범위 서술이라 그대로). `gen_test_cases.py --force` 미사용.
4. `docs/design/영농경영플랫폼_테스트전략_v1.0.md` §4는 아직 "004~016 … 76"이다(수정 금지 문서 → 요청).
5. 정의되지 않은 것: SYS_ADMIN의 소속 없는 접근은 ADR-0163 4개 코드뿐(린터·매트릭스 테스트는 농가 소속 사용자 기준이라 이 예외를 검증하지 않음, 해당 테스트는 backend `test_authz_sys_admin_global.py`).
6. 심각 이슈로 보지 않은 것: 토큰 없는 `POST /nav-menu-items`가 DB가 닿지 않으면 500이다. 원인은 인증(`current_user`)이 DB로 사용자를 조회하는 것이라 fail-closed 동작이며 결함이 아니다(DB가 있으면 401).

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- backend: `core/permissions.py`(또는 관련 선언)에 `# @trace FR-AUTH-16`(QA-D-020). `tests/backend/db/test_db_ddl21.py` import 정렬(ruff I001, `ruff check --fix`)을 WO-020 안에서 처리. 개발용 요구 파일에 `python-docx==1.2.0`·`PyYAML==6.0.3`을 별도 dev 요구로 추가 권고(지금은 CI가 직접 설치, tests/qa가 사용; PyYAML 없으면 워크플로 검사는 importorskip으로 건너뜀 — **skip이 생기면 의도 아님**, 개발 환경엔 설치돼 있음).
- 설계: 테스트전략 §4 숫자 갱신(위 ⑤-4), QA-D-019 통일 방향 결정.
- 사용자: 원격 저장소 연결·Actions 활성화 후 첫 실행에서 `db_bootstrap.sh`(Linux postgres 슈퍼유저, 확장 생성, farm_db_admin의 스키마 생성 권한)와 심볼릭링크 테스트를 확인해야 한다. 실백엔드 E2E를 CI에 넣으려면 시드 사용자 준비 스크립트가 필요하다(미작성, 요청).
- W1 WO 메모: 새 라우트는 `require_permission`을 선언하고(없으면 R3 실패, 의도된 무권한이면 `NO_PERMISSION_ROUTES`에 사유와 함께 추가), 새 permission 코드는 시드에 있어야 한다. 금전 경로는 `IdempotentRoute` 라우터에 둔다. 농가 범위 라우트는 매트릭스 골격이 `?farm_business_id=`로 호출하므로 해당 쿼리를 받아야 한다(받지 않으면 자동 호출이 403/200 판정을 못 한다 — 이 경우 골격의 호출 방식 확장 필요).

## 매트릭스 갱신 내용(`trace_check.py --write`, 구조 열 변경 0건)
164행 중 상태 열이 바뀐 행 4건: BE_Status Not Started→Done 3(FR-AUTH-13·18, FR-MENU-01), FE_Status→Done 3(FR-AUTH-04·13, FR-MENU-01), Test_Status Not Written→Passing 1(FR-MENU-01), Overall Not Started→In Progress 4(FR-AUTH-04·13·18, FR-MENU-01). 현재 Overall 분포: Not Started 157 / In Progress 4 / N/A 3 / **Done 0**.
- **Done으로 올리지 않은 이유**: FR-MENU-01만 BE·FE·DB·Test 모두 충족하나 Evidence(커밋·PR)가 비어 있다. 커밋은 웨이브 종료 시 메인 세션이 하고(PD-05) 해시를 Evidence 열에 넣은 뒤 `trace_check --write`를 다시 실행하면 Done이 된다(그 시점 FR-MENU-01 케이스 JUnit이 유지돼야 함). FR-AUTH-13·16·18은 FE 케이스(W1 화면) 미작성 → Done 불가.
- DB 검증 11/11 실행 증거 확보(JUnit).

## 속도 재보정 자료 (W0)
- 케이스 수: W0 BE 26 + FE 3 + DB 11 = 40건 + 인프라(도구·스캐폴드·멱등·파일·워커). 새 기반 코드 외에 케이스 단위 속도(BE 20건/일, FE 8건/일 가정)를 이 WO로는 검증할 수 없다 — W0 WO는 케이스 수가 적고 인프라 비중이 커 가정과 직접 비교 불가. 실제 소요 시간 기록이 RESULT에 없어 **측정하지 못했다**(추정으로 채우지 않음).
- 재작업: 기본 WO 11개(000~010) 뒤에 후속 6건(003b·004b·007b·008b·009b·010b)과 mypy 정리 1건(019a)이 붙었다 = 후속 비율 약 55%. 원인은 QA 결함(QA-D-005·006·008~014 등), 인증 계약 변경(ADR-0161·0162)으로 FE 교체, 도구 한도. 3회 FAIL 0건, 막힘(정지) 보고는 케이스↔명세 충돌 3건(AUTH-16-04, MENU-01-10, AUTH-13-06) 모두 자동 승인으로 해소.
- 시사점: W1 일정에 "WO당 qa 결함 → 후속 WO" 1건 이상의 여유를 두는 편이 실제 흐름과 맞다(근거: 위 후속 비율).

## ⑦ Evidence
커밋 없음(PD-05: 웨이브 종료 시 메인 세션). 해시 기입 후 FR-MENU-01 Done 승격 대기.

## ⑧ 남은 일
메인 세션: 웨이브 종료 커밋 → Evidence 기입 → `trace_check.py --write`·`trace_render.py --check` 재실행. backend: QA-D-020, ruff 1건. 설계: QA-D-019, 테스트전략 §4. 사용자: 원격 연결·Actions 첫 실행 확인. W1 시작 전 걸림돌: PD-06·07·10·12·15·17은 자동 승인으로 해소 처리됨(STATE §4-1); 남은 기술적 걸림돌은 위 CI 미검증과 실백엔드 E2E의 CI 편입(필요 시)뿐이다.
