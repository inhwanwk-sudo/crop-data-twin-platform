# MASTER_PLAN — 구현 단계(Gate 4) 계획

작성: product-planning-manager · 2026-11-18 · 상태: **초안 — 사용자 승인 대기. Gate 4 시작 승인 문구 없음. WO는 아직 발행되지 않았다.**
함께 읽을 문서: `PENDING_DECISIONS.md`(사용자 결정 21건), `STATE.md`(현재 상태·재개 방법), `ADR-0158_draft.md`(OpenRouter ADR 초안)

표기: **[사실]** 파일·건수로 확인 · **[추정]** 계획자의 가정(근거 병기) · **[결정]** 이미 승인된 결정(ADR/BMD 번호). 모든 건수는 `docs/traceability/matrix.csv`·`test_cases.csv`를 python으로 집계한 값이다(2026-11-18).

## 1. 개요

### 1.1 목표와 범위

- MVP 범위 FR **157건**(Core 128 + Extended 29)을 구현·테스트·검증한다. 구현하지 않는 Out of MVP 7건: FR-MATERIAL-06, FR-EQUIP-04, FR-DISASTER-03, FR-DATASRC-03, FR-CONSENT-05, FR-CONSENT-06, FR-RISK-03. [사실]
- 정의된 케이스 **1,570건**: BE 1,157(IT 1,097 + UT 60), FE 383(E2E), DB 11, NFR 19. [사실] 이 계획은 BE 1157·FE 383·DB 11·NFR 19 전부를 WO에 배정했고, 각 FR의 BE·FE 케이스가 정확히 한 WO에 속함(중복·누락 0)을 스크립트로 확인했다.
- 구현 순서는 BMD-0018(Core 먼저 구현·검증 후 Extended)을 따른다. [결정]
- 현재 저장소에 `backend/`·`frontend/` 소스는 없다(이전 시도의 backend는 git 기록에만 있고 복원하지 않는다). [사실, 메인 세션 확인]

### 1.2 완료 정의 (ADR-0155) [결정]

FR 1건이 Done인 조건은 다음이 **모두** 참일 때뿐이다. 예외 없음.

1. 그 FR의 N/A가 아닌 모든 계층(BE·FE·DB·Test)이 Done이다. BE는 `backend/` 앱 코드에 `@trace FR-xxx`, FE는 `frontend/`에 `@trace`.
2. `test_cases.csv`에 정의된 그 FR의 **모든** 케이스(UT·IT·E2E)가 최신 JUnit 보고서에서 통과(skip·xfail·삭제·약화 불가, 재시도로 만든 초록은 인정하지 않고 최초 실행 실패가 기록된다).
3. 테스트 이름에 TC-ID, Evidence(커밋 해시 또는 PR)가 있다.
4. NFR 케이스 19건은 FR 완료 조건이 아니라 **릴리스 게이트**(Gate 6 전 전부 통과)다. DB 케이스 TC-DB-01~11도 릴리스 전 필수다(테스트 전략 §2).

### 1.3 매트릭스 상태 갱신 권한

- `docs/traceability/matrix.csv`의 상태 열(BE_Status·FE_Status·DB_Status·Test_Status·Overall·Evidence)은 **qa-engineer만** 갱신한다(`python scripts/trace_check.py --write` → `python scripts/trace_render.py`). 구조 열(MVP_Scope, FR_ID, FR_Title, Priority, Domain, Decision_Ref, BE_Service, API, FE_Screen, DB_Tables, Cross_Cutting, Applies_To, Test_IDs, Design_Status, Source, Notes)은 구현 중 바뀌지 않는다.
- 다른 에이전트와 메인 세션은 매트릭스·`test_cases.csv`·`TRACEABILITY_MATRIX.md`를 직접 고치지 않는다. 구조 열 변경이 필요하면(예: API 열 보완) 설계 담당 절차(ADR → 문서)로 사용자 승인 후 처리한다.
- 갱신 직후 `trace_render.py`로 `TRACEABILITY_MATRIX.md`를 재생성하고 `--check`로 차이가 없음을 확인한다.
- 케이스 변경: 추가·강화는 자유, 삭제·약화·skip은 사유를 남기고 사용자 승인(ADR-0155 §2, PD-07·PD-17).

### 1.4 규모 요약

| 웨이브 | 이름 | 완료 FR(Core/Ext) | WO 수(BE/FE/QA/AI) | BE 케이스 | FE 케이스 | WO 추정 합계(에이전트-일) | 임계 경로 기준 완료 시점(일) |
|---|---|---|---|---|---|---|---|
| W0 | W0 기반 | 1 (1/0) | 12 (9/2/1/0) | 26 | 3 | 27 | 19 |
| W1 | W1 계정·기준정보·필지·동의 | 39 (39/0) | 16 (8/6/2/0) | 275 | 85 | 34 | 26 |
| W2 | W2 작형·작업계획·작업일지·자재·인력·장비 | 42 (42/0) | 21 (11/8/2/0) | 257 | 109 | 41 | 38 |
| W3 | W3 비용·수확·판매·정산·손익·마감 (Core 완결) | 44 (44/0) | 20 (11/7/2/0) | 276 | 99 | 40 | 49 |
| W4 | W4 Extended | 29 (0/29) | 20 (10/7/2/1) | 229 | 83 | 33 | 58 |
| W5 | W5 통합·비기능·전수 감사 | 2 (2/0) | 6 (0/1/5/0) | 94 | 4 | 15 | 65 |
| 합계 | | 157 (128/29) | 95 | 1157 | 383 | 190 | 65 |

- "완료 FR"은 그 FR의 BE·FE 마지막 WO가 속한 웨이브다. W0의 BE 작업이 먼저 끝나도 FE 케이스가 W1 화면에 있으면 FR은 W1 완료로 센다(예: FR-AUTH-13·16·18).
- DB 케이스 11건은 WO-001, NFR 케이스 19건은 WO-504(6건)·WO-505(13건)에 배정했다.
- **추정 방법 [추정]**: WO 하나의 에이전트-일 = 백엔드 `ceil(BE 케이스 ÷ 20)`, 프런트 `ceil(FE 케이스 ÷ 8)`(최소 1). 공통 기반·QA 게이트는 개별 판단(표에 표시). 20·8이라는 속도는 실측이 아니라 가정이며, **W0 종료 시 실측해 재보정**한다. 달력 일정으로 환산하지 않는다(사용자 응답 대기·재작업·병렬 수에 좌우됨).
- 합계 190 에이전트-일은 병렬 없이 순서대로 했을 때의 상한, 65는 의존 그래프의 임계 경로(병렬을 충분히 쓸 수 있을 때의 하한, BE→FE 사이 QA 검증 1일 포함)다. 현실은 그 사이다.

## 2. 현황 사실·가정·환경

- **게이트**: 2026-11-14 승인 = 테스트 전략·케이스, 도구·CI(ADR-0157), 아키텍처·운영설계서 v1.2. **Gate 4 시작 승인 문구는 아직 없다.** 이 호출은 계획만 작성한다.
- **DB**: 로컬 PostgreSQL 15.18 + PostGIS. live `farm_db`에는 DDL 009~018 적용, DDL 019(`idempotency_key`)는 미적용. 테스트 전략 §4는 2026-11-14 임시 DB에서 001·004~018 빌드를 확인했다고 기록(업무 테이블 76개). 019 포함 빌드는 이번 계획에서 아직 실행 증거가 없다 → WO-001이 맡는다. [사실]
- **환경(메인 세션 점검)**: 있음 — Python 3.12, FastAPI, SQLAlchemy, psycopg2, pytest, httpx, pydantic, Node 24, npm, 로컬 PostgreSQL+PostGIS. 없음 — argon2, PyJWT, alembic, psycopg3, ruff, mypy, Playwright, Vitest, k6, **Docker**. [사실]
- **작업 트리**: git 상태가 깨끗하지 않다(삭제 104·미추적 51·수정 2, `.gitignore` 없음). 기준선 정리는 사용자 결정(PD-05).
- **설계 문서(현행)**: API Core v1.26 / Extended v1.10, 화면 Core v1.33(42) + Extended v1.15(17) = 59, Permission 매핑표 v1.12(71코드), 역할권한매트릭스 v1.11, 아키텍처·운영설계서 v1.2, 테스트 전략 v1.0. 항상 가장 높은 버전을 쓴다.
- **UI 참조**: `docs/design/ui/component_catalog.md`, `design-tokens.css`, `vue_component_spec.md`. 와이어프레임 Artifact 접근은 PD-20.

## 3. 웨이브 구성과 골격 조정

요청된 골격(W0~W5)을 그대로 쓰되, 케이스를 읽고 다음을 조정했다. 근거는 모두 `test_cases.csv`·`matrix.csv`의 실제 내용이다.

1. **W0는 "기전 구축"과 "FR 완료"를 구분한다.** 권한 교집합(AUTH-02·12)·Data Scope(AUTH-04·18)·감사·취소·마감 잠금(AUTH-20~22, WORK-09)의 *코드 기전*은 W0(WO-004·005)에 만들지만, 이 FR들의 케이스는 판매·정산·마감 대상 엔터티가 있어야 통과한다(예: `TC-FR-AUTH-12-05` "역할 2개 보유자가 한 사건의 양쪽을 단독 승인하지 못함 → 정산 단계 403"). 그래서 FR 완료는 AUTH-16·18·13=W1(FE 화면 때문), AUTH-02=W1, AUTH-03·04·12·19·20·21·22·WORK-09=W3로 둔다. W0에서 FR 완료는 FR-MENU-01 1건뿐이다. [사실: 케이스 조회]
2. **AUTH-13·16·18의 FE 케이스는 계정 화면에 걸려 있다.** 이 FR들의 SCREEN/ROLE 케이스가 `SCR-ACCOUNT-01·02·03`을 가리키므로 W1 계정 화면(WO-111)이 끝나야 FR이 완료된다. 이 케이스 골격 자체의 품질 문제(폐지된 SCR-ACCOUNT-02 인용 등)는 PD-17.
3. **FR-AUTH-05·25는 W5로 미룬다.** AUTH-25는 BE 케이스 92건이 약 23개 엔드포인트(Core·Extended 포함)의 정정·취소 사유·감사를 일괄 확인하는 반복 케이스라 Extended 엔드포인트가 모두 있어야 끝난다. AUTH-05("DELETE 엔드포인트 없음")도 전 라우터가 모인 뒤에야 의미 있다. W0~W4 동안은 라우트 린터(WO-019)로 조기 경보를 낸다.
4. **FR-COST-02(투입→비용 자동 귀속)**: BE는 W2(투입 WO-209), FE 케이스는 비용 화면에 있어 W3 완료.
5. **FR-EQUIP-03**은 `POST /cost-logs`·`GET /equipment-usages`를 쓰므로 비용 WO(WO-301)와 함께 W3으로 이동했다(장비 도메인이지만 W2에 둘 수 없음).
6. **AI(FR-PEST-02·03)**는 W4에서 ADR-0158 승인 후(PD-13). 스텁 LLM으로 케이스 통과, 실연동은 별도.
7. 공통 기반(파일 저장·worker·Idempotency)은 W0에 두되 **FR 완료를 주장하지 않는다**. 이를 쓰는 FR(WORK-10, PLAN-06, SALE·SETTLE·마감 등)의 WO가 완료를 주장한다.

### 3.1 FR별 완료 웨이브

| 웨이브 | FR 수 | FR (도메인-번호, `~`는 연속) |
|---|---|---|
| W0 | 1 | MENU-01 |
| W1 | 39 | MASTER-01~10; FIELD-01~05; AUTH-01,02,06~11,13~18,23,24,26~29; CONSENT-01~04 |
| W2 | 42 | CYCLE-01~08; PLAN-01~06; WORK-01~08,10; MATERIAL-01~05,07,08; LABOR-01~07; EQUIP-01,02,05~07 |
| W3 | 44 | WORK-09; EQUIP-03; COST-01~09; HARV-01~05; SALE-01,02,04~07; SETTLE-01~06; PROFIT-01~09; AUTH-03,04,12,19~22 |
| W4 | 29 | GROW-01~04; PEST-01~04; DISASTER-01,02,04,05; QUAL-01~06; STORE-01~04; SALE-03,08; DATASRC-01,02; RISK-01,02,04 |
| W5 | 2 | AUTH-05,25 |

도메인별 FR 수 [사실]: MASTER 10, FIELD 5, CYCLE 8, PLAN 6, WORK 10, MATERIAL 7, LABOR 7, EQUIP 6, COST 9, HARV 5, SALE 8, SETTLE 6, PROFIT 9, AUTH 29, CONSENT 4, MENU 1, GROW 4, PEST 4, DISASTER 4, QUAL 6, STORE 4, DATASRC 2, RISK 3.

## 4. WO 목록

열 설명: **담당** BE=backend-developer, FE=frontend-developer, AI=ai-integration-specialist, QA=qa-engineer. **TC**는 WO가 책임지는 케이스 수(BE 계층 IT·UT / FE 계층 E2E / DB / NFR). **선행**은 이 WO가 시작되기 전에 RESULT PASS여야 하는 WO(FE WO는 추가로 해당 웨이브 QA 검증 증분 통과가 필요). **병렬**은 같은 웨이브에서 같은 의존 깊이(L)에 있고 수정 경로가 겹치지 않아 동시에 실행할 수 있는 WO. **추정**은 에이전트-일. **막힘**은 `PENDING_DECISIONS.md` 항목.

**공통 완료 조건(모든 WO)**: 대상 FR의 해당 계층 케이스(TC) 전부가 최신 JUnit 보고서에서 통과, 코드에 `@trace`, 테스트 이름에 TC-ID, 수정 가능 경로 밖 변경 없음, RESULT 제출. 기반·QA WO는 표에 적은 산출물과 케이스(있다면)가 완료 조건이다.

### W0. W0 기반

| WO | 제목 | 담당 | 대상 FR | TC | 선행 | 병렬 가능(L) | 추정 | 막힘 |
|---|---|---|---|---|---|---|---|---|
| WO-000 | 환경 구축·저장소 기준선(.gitignore, 잠금 파일, 도구 설치, 환경 점검 스크립트) | BE | — | — | — | L1 | 1 | PD-01,PD-02,PD-03,PD-05 |
| WO-001 | DB 실적용 검증 — `farm_db` 안 임시 스키마 `test_<난수>`에 DDL 001·004~019 적용·롤백·재적용·시드 검증, public 불변 확인, 마이그레이션 러너, 임시 스키마 픽스처 | BE | — | DB 11 | WO-000 | L2 | 2 | PD-04 |
| WO-002 | 백엔드 스캐폴딩 — 앱 팩토리, 설정, DB 세션, 표준 오류 응답, correlation_id, /health, 라우터 자동 등록, pytest·JUnit·@trace 마커 | BE | — | — | WO-001 | L3 | 2 |  |
| WO-003 | 인증 코어 — 로그인·refresh 회전·재사용 감지·로그아웃, JWT, Argon2id, 잠금, 요청 제한, access_log | BE | AUTH-13 (1) | BE 8 | WO-002 | L4: WO-008 | 3 |  |
| WO-004 | 권한 미들웨어 — Permission 의존성, 역할∩계정범위∩데이터범위∩업무상태 교집합, 민감필드 제거 필터, Permission 코드 검증, 역할·데이터 범위 조회 API | BE | AUTH-16,18 (2) | BE 6 | WO-003 | L5 | 3 |  |
| WO-005 | 공통 기반 — audit_log 기록기, 취소·비활성 공통, reason 필수 검증, updated_at 낙관적 잠금, close_period 중앙 잠금 가드(기전만; 마감 FR은 W3) | BE | — | — | WO-004 | L6: WO-009 | 3 |  |
| WO-006 | Idempotency-Key 미들웨어(DDL 19), 같은 키·다른 본문·처리 중 409, 4xx 미저장, 정규화 해시 | BE | — | — | WO-005 | L7: WO-007, WO-010 | 2 | PD-21 |
| WO-007 | 파일 저장·GET /files/{file_id}(사진 3테이블 조회·권한 검사·취소 404), 업로드 서비스(EXIF 제거·형식·크기), worker 골격(APScheduler·권고 잠금·idempotency_key_sweep) | BE | — | — | WO-005 | L7: WO-006, WO-010 | 3 | PD-03,PD-12 |
| WO-008 | 프런트 스캐폴딩 — Vue3·TS·Vite, 라우터 자동 등록, 인증 스토어, API 클라이언트(오류 모델·Idempotency-Key), 공통 컴포넌트, 로그인 화면(SCR-COMMON-01), PWA 셸 골격, Vitest·Playwright·JUnit 설정 | FE | — | — | WO-002 | L4: WO-003 | 3 | PD-03,PD-20 |
| WO-009 | 메뉴 내비게이션 API — nav_menu 조회·수정·비활성·등록 | BE | MENU-01 (1) | BE 12 | WO-004 | L6: WO-005 | 1 |  |
| WO-010 | 프런트 셸·Sidebar(nav_menu 연동)·SCR-MENU-01(메뉴 관리) | FE | MENU-01 (1) | FE 3 | WO-008, WO-009 | L7: WO-006, WO-007 | 2 |  |
| WO-019 | W0 게이트 — GitHub Actions CI, trace_check 연결, 라우트 린터(DELETE 없음·Permission 명명), 권한 매트릭스 자동 테스트 골격, 매트릭스 갱신 | QA | — | — | WO-006, WO-007, WO-010 | L8 | 2 |  |

수정 가능 경로·근거

| WO | 수정 가능 경로 | 근거 ADR/BMD·참조 | 비고 |
|---|---|---|---|
| WO-000 | `.gitignore`<br>`.env.example`<br>`backend/requirements*.txt`<br>`frontend/package*.json`<br>`ops/dev/` | ADR-0157 §3, ADR-0020(시크릿) |  |
| WO-001 | `backend/app/db/`<br>`tests/backend/db/`<br>`tests/backend/conftest.py` | ADR-0088, ADR-0156 §8, ADR-0157 §1, DB 케이스 11건 |  |
| WO-002 | `backend/app/core/`<br>`backend/app/main.py`<br>`backend/pyproject.toml`<br>`tests/backend/unit/core/` | API 명세 §0.5.1·§0.5.2, ADR-0058·0059 |  |
| WO-003 | `backend/app/modules/auth/`<br>`tests/backend/integration/auth/` | ADR-0020, ADR-0081, ADR-0090, ADR-0091; 아키텍처 §3 | 추정일은 케이스 수(8)가 아닌 구현 난이도 기준 개별 판단 |
| WO-004 | `backend/app/modules/authz/`<br>`backend/app/core/permissions.py`<br>`tests/backend/integration/authz/`<br>`tests/backend/unit/authz/` | ADR-0031, ADR-0040, ADR-0041, BMD-0017 | 추정일은 구현 난이도 기준 개별 판단. 이후 모든 WO가 의존하는 핵심 기반 |
| WO-005 | `backend/app/core/audit.py`<br>`backend/app/core/close_guard.py`<br>`backend/app/core/concurrency.py`<br>`tests/backend/unit/core/`<br>`tests/backend/integration/core/` | ADR-0019, ADR-0043, ADR-0054, ADR-0057, ADR-0058 |  |
| WO-006 | `backend/app/core/idempotency.py`<br>`tests/backend/integration/core/idempotency/` | ADR-0057, ADR-0058, ADR-0157 §1 |  |
| WO-007 | `backend/app/core/files.py`<br>`backend/app/worker/`<br>`backend/app/integrations/storage/`<br>`tests/backend/integration/files/` | ADR-0083, ADR-0084, ADR-0150, ADR-0157 §2; 아키텍처 §6·§7 |  |
| WO-008 | `frontend/`<br>`tests/frontend/` | ADR-0009, ADR-0115·0125·0134(UI 규칙), docs/design/ui/* |  |
| WO-009 | `backend/app/modules/nav_menu/`<br>`tests/backend/integration/nav_menu/` | ADR-0144, FR-MENU-01 |  |
| WO-010 | `frontend/src/features/menu/`<br>`frontend/src/shell/`<br>`tests/frontend/e2e/menu/` | ADR-0144 | Sidebar 셸 포함(개별 판단) |
| WO-019 | `.github/workflows/`<br>`tests/qa/`<br>`docs/traceability/matrix.csv(상태 열만)` | ADR-0155, CONVENTION §6·§8, 테스트 전략 §10 |  |

### W1. W1 계정·기준정보·필지·동의

| WO | 제목 | 담당 | 대상 FR | TC | 선행 | 병렬 가능(L) | 추정 | 막힘 |
|---|---|---|---|---|---|---|---|---|
| WO-101 | 기준정보 — 대분류·상세코드·작물·표준작업코드·생육단계·재배방식(잠정값 표시) | BE | MASTER-01,05~08,10 (6) | BE 52 | WO-005 | L7: WO-103, WO-104 | 3 |  |
| WO-102 | 품종(신뢰등급)·외부데이터 소스 등록·기준정보 이력 | BE | MASTER-02~04,09 (4) | BE 38 | WO-101 | L8: WO-105, WO-106, WO-107, WO-108 | 2 |  |
| WO-103 | 가입·휴대폰 OTP·위탁 고지·OTP 사업자 관리·임시 비밀번호·잠금 해제·사용자 검색(OTP 발송은 인터페이스+스텁) | BE | AUTH-26~29 (4) | BE 26 | WO-005 | L7: WO-101, WO-104 | 2 | PD-12 |
| WO-104 | 영농경영계정·구성원·역할 부여/회수·준비계정 전환·외부식별정보 조회(마스킹+접근 기록) | BE | AUTH-01,06,07,09,14,15,23 (7) | BE 41 | WO-005 | L7: WO-101, WO-103 | 3 |  |
| WO-105 | 자격검증 — 개인·법인·공동영농(비법인 자기신고) 검증 요청·승인·반려 | BE | AUTH-08,10,17 (3) | BE 31 | WO-104 | L8: WO-102, WO-106, WO-107, WO-108 | 2 |  |
| WO-106 | 사용자 초대 — 발송·수락·거절·회수·6일 만료(조회 시 판정) | BE | AUTH-11,24 (2) | BE 16 | WO-104 | L8: WO-102, WO-105, WO-107, WO-108 | 1 |  |
| WO-107 | 필지·재배구획·임대차·소유자 변경·필지 배정(field_assignment) — 데이터 범위(ASSIGNED_FIELDS) 검증 포함 | BE | FIELD-01~05; AUTH-02 (6) | BE 44 | WO-104 | L8: WO-102, WO-105, WO-106, WO-108 | 3 | PD-11 |
| WO-108 | 농가 데이터 이용 정책·동의 기록·철회(불변 기록) | BE | CONSENT-01~04 (4) | BE 27 | WO-104 | L8: WO-102, WO-105, WO-106, WO-107 | 2 |  |
| WO-116 | W1 백엔드 독립 검증(qa 증분 재실행·PERM/STATE 보강) | QA | — | — | WO-101, WO-102, WO-103, WO-104, WO-105, WO-106, WO-107, WO-108 | L9 | 2 |  |
| WO-111 | 로그인·가입·OTP·사용자 계정 관리·역할/권한 화면 | FE | AUTH-13,16,18,26~29 (7) | FE 16 | WO-116, WO-019, WO-103 | L10: WO-112, WO-117, WO-113, WO-114, WO-115 | 2 |  |
| WO-112 | 영농경영계정·구성원·역할·자격검증·준비계정 전환 화면 | FE | AUTH-01,02,06~10,14,15,17,23 (11) | FE 22 | WO-116, WO-019, WO-104, WO-105, WO-107 | L10: WO-111, WO-117, WO-113, WO-114, WO-115 | 3 |  |
| WO-117 | 사용자 초대 발송·수락 화면(PC·모바일) | FE | AUTH-11,24 (2) | FE 4 | WO-116, WO-019, WO-106 | L10: WO-111, WO-112, WO-113, WO-114, WO-115 | 1 |  |
| WO-113 | 기준정보 화면(코드·작물/품종·작업코드·외부데이터 소스) | FE | MASTER-01~10 (10) | FE 22 | WO-116, WO-019, WO-101, WO-102 | L10: WO-111, WO-112, WO-117, WO-114, WO-115 | 3 |  |
| WO-114 | 필지·구획·임대차 화면 | FE | FIELD-01~05 (5) | FE 12 | WO-116, WO-019, WO-107 | L10: WO-111, WO-112, WO-117, WO-113, WO-115 | 2 |  |
| WO-115 | 데이터 이용·동의 화면 | FE | CONSENT-01~04 (4) | FE 9 | WO-116, WO-019, WO-108 | L10: WO-111, WO-112, WO-117, WO-113, WO-114 | 2 |  |
| WO-119 | W1 게이트 — 매트릭스 상태 갱신·회귀·결함 보고 | QA | — | — | WO-111, WO-112, WO-113, WO-114, WO-115, WO-117 | L11 | 1 |  |

수정 가능 경로·근거

| WO | 수정 가능 경로 | 근거 ADR/BMD·참조 | 비고 |
|---|---|---|---|
| WO-101 | `backend/app/modules/master_code/`<br>`tests/backend/integration/master_code/` | ADR-0029·0033·0036·0038·0039·0048, ADR-0156 §8 |  |
| WO-102 | `backend/app/modules/variety/`<br>`backend/app/modules/data_source/`<br>`tests/backend/integration/variety/`<br>`tests/backend/integration/data_source/` | ADR-0002, ADR-0056, BMD-0002 |  |
| WO-103 | `backend/app/modules/signup/`<br>`backend/app/modules/otp/`<br>`backend/app/modules/user_admin/`<br>`backend/app/integrations/sms/`<br>`tests/backend/integration/signup/` | ADR-0090~0093, ADR-0156 §4 |  |
| WO-104 | `backend/app/modules/farm_business/`<br>`backend/app/modules/user_role/`<br>`tests/backend/integration/farm_business/` | ADR-0030~0032·0044·0092·0094, ADR-0020 |  |
| WO-105 | `backend/app/modules/verification/`<br>`tests/backend/integration/verification/` | ADR-0030, ADR-0044 |  |
| WO-106 | `backend/app/modules/invitation/`<br>`tests/backend/integration/invitation/` | ADR-0071, ADR-0072, ADR-0054 |  |
| WO-107 | `backend/app/modules/field/`<br>`tests/backend/integration/field/` | ADR-0094, ADR-0108, ADR-0156 §1~3, ADR-0041 |  |
| WO-108 | `backend/app/modules/consent/`<br>`tests/backend/integration/consent/` | ADR-0074, ADR-0154, BMD-0019, BMD-0021 |  |
| WO-116 | `tests/qa/`<br>`docs/traceability/matrix.csv(상태 열만)` | ADR-0155 |  |
| WO-111 | `frontend/src/features/auth/`<br>`frontend/src/features/account/`<br>`frontend/src/features/authrole/`<br>`tests/frontend/e2e/auth/` | SCR-COMMON-01, SCR-ACCOUNT-05·06, SCR-AUTHROLE-01, SCR-MASTER-05 |  |
| WO-112 | `frontend/src/features/farm_business/`<br>`tests/frontend/e2e/farm_business/` | SCR-ACCOUNT-01·06(일부), SCR-AUTHROLE-01(역할 부여) |  |
| WO-117 | `frontend/src/features/invitation/`<br>`tests/frontend/e2e/invitation/` | SCR-ACCOUNT-03·04(·04-M는 PD-10) |  |
| WO-113 | `frontend/src/features/master/`<br>`tests/frontend/e2e/master/` | SCR-MASTER-01~04 |  |
| WO-114 | `frontend/src/features/field/`<br>`tests/frontend/e2e/field/` | SCR-FIELD-01·02 |  |
| WO-115 | `frontend/src/features/consent/`<br>`tests/frontend/e2e/consent/` | SCR-ACCOUNT-01(동의 탭) |  |
| WO-119 | `tests/qa/`<br>`docs/traceability/matrix.csv(상태 열만)` | ADR-0155 |  |

### W2. W2 작형·작업계획·작업일지·자재·인력·장비

| WO | 제목 | 담당 | 대상 FR | TC | 선행 | 병렬 가능(L) | 추정 | 막힘 |
|---|---|---|---|---|---|---|---|---|
| WO-201 | 작형 — 채번(crop_cycle_id)·상태 전이·구획 중복 검증·목표값 | BE | CYCLE-01~08 (8) | BE 42 | WO-107, WO-102, WO-101 | L9 | 3 |  |
| WO-202 | 작업계획 — 등록·변경 이력·재할당(담당자 후보=필지 배정자) | BE | PLAN-01,02,05 (3) | BE 22 | WO-201 | L10 | 2 |  |
| WO-203 | 작업일지 기본 — 등록·계획 연결·완료 전이·계획 외 작업·계획 대비 실적·KPI | BE | WORK-01,02,05; PLAN-03,04 (5) | BE 23 | WO-202 | L11: WO-211 | 2 |  |
| WO-204 | 오프라인 동기화 — POST /work-logs/sync, client_temp_id 멱등, 충돌은 sync_conflict_data로 검토 큐 | BE | WORK-03,04 (2) | BE 10 | WO-203 | L12: WO-205, WO-207, WO-208, WO-210 | 1 |  |
| WO-205 | 자재 투입 — 투입 등록(비료·농약 상세)·분류·수정 시 재고·비용 연쇄 | BE | MATERIAL-01,02,05,07 (4) | BE 21 | WO-203 | L12: WO-204, WO-207, WO-208, WO-210 | 2 |  |
| WO-206 | 자재 재고·안전재고·자재비 요약(실거래/표준단가) | BE | MATERIAL-03,04,08 (3) | BE 23 | WO-205 | L13: WO-209 | 2 |  |
| WO-207 | 인력 투입·표준일당(유효기간 버전)·현금/경영원가 이중 산출·일당/도급 | BE | LABOR-01~07 (7) | BE 42 | WO-203 | L12: WO-204, WO-205, WO-208, WO-210 | 3 | PD-08 |
| WO-208 | 장비 투입·장비비 계산·수정 연쇄(장비 분류 코드 사용) | BE | EQUIP-01,02,05~07 (5) | BE 24 | WO-203 | L12: WO-204, WO-205, WO-207, WO-210 | 2 |  |
| WO-209 | 작업일지 정정·취소·수정이력·충돌 해결 + 투입→비용 자동 귀속(COST-02) | BE | WORK-06~08; COST-02 (4) | BE 29 | WO-205, WO-207, WO-208 | L13: WO-206 | 2 |  |
| WO-210 | 작업일지 사진 — 5장·10MB·채널 한도(PC 3장), 사유 취소 | BE | WORK-10 (1) | BE 14 | WO-203, WO-007 | L12: WO-204, WO-205, WO-207, WO-208 | 1 |  |
| WO-211 | 알림함·웹 푸시 구독·VAPID·지연 작업계획 알림(스케줄러) | BE | PLAN-06 (1) | BE 7 | WO-007, WO-202 | L11: WO-203 | 1 | PD-12 |
| WO-216 | W2 백엔드 독립 검증(증분) | QA | — | — | WO-201, WO-202, WO-203, WO-204, WO-205, WO-206, WO-207, WO-208, WO-209, WO-210, WO-211 | L14 | 2 |  |
| WO-221 | 작형 화면 | FE | CYCLE-01~08 (8) | FE 17 | WO-216, WO-119, WO-201 | L15: WO-222, WO-223, WO-224, WO-225, WO-226, WO-228, WO-227 | 3 |  |
| WO-222 | 작업계획 화면(캘린더·재할당) + 계획 대비 실적 | FE | PLAN-01~05 (5) | FE 13 | WO-216, WO-119, WO-202, WO-203 | L15: WO-221, WO-223, WO-224, WO-225, WO-226, WO-228, WO-227 | 2 |  |
| WO-223 | 모바일 작업일지 빠른입력 + 오프라인 큐(IndexedDB)·충돌 확인 + 모바일 홈 | FE | WORK-01~05 (5) | FE 19 | WO-216, WO-119, WO-203, WO-204, WO-205, WO-207, WO-208 | L15: WO-221, WO-222, WO-224, WO-225, WO-226, WO-228, WO-227 | 3 |  |
| WO-224 | 작업일지 PC 조회·정정·이력·사진 검토 | FE | WORK-06~08,10 (4) | FE 14 | WO-216, WO-119, WO-209, WO-210 | L15: WO-221, WO-222, WO-223, WO-225, WO-226, WO-228, WO-227 | 2 |  |
| WO-225 | 자재 화면(재고·안전재고·투입) | FE | MATERIAL-01~05,07,08 (7) | FE 16 | WO-216, WO-119, WO-205, WO-206, WO-209 | L15: WO-221, WO-222, WO-223, WO-224, WO-226, WO-228, WO-227 | 2 |  |
| WO-226 | 인력 화면(표준일당·투입) | FE | LABOR-01~07 (7) | FE 15 | WO-216, WO-119, WO-207 | L15: WO-221, WO-222, WO-223, WO-224, WO-225, WO-228, WO-227 | 2 |  |
| WO-228 | 장비 화면(사용이력·비용 현황) | FE | EQUIP-01,02,05~07 (5) | FE 11 | WO-216, WO-119, WO-208 | L15: WO-221, WO-222, WO-223, WO-224, WO-225, WO-226, WO-227 | 2 |  |
| WO-227 | 알림함·푸시 구독 UI | FE | PLAN-06 (1) | FE 4 | WO-216, WO-119, WO-211 | L15: WO-221, WO-222, WO-223, WO-224, WO-225, WO-226, WO-228 | 1 |  |
| WO-229 | W2 게이트 — 매트릭스 상태 갱신·회귀 | QA | — | — | WO-221, WO-222, WO-223, WO-224, WO-225, WO-226, WO-227, WO-228 | L16 | 1 |  |

수정 가능 경로·근거

| WO | 수정 가능 경로 | 근거 ADR/BMD·참조 | 비고 |
|---|---|---|---|
| WO-201 | `backend/app/modules/crop_cycle/`<br>`tests/backend/integration/crop_cycle/`<br>`tests/backend/unit/crop_cycle/` | ADR-0006, ADR-0050, ADR-0156 §2 |  |
| WO-202 | `backend/app/modules/work_plan/`<br>`tests/backend/integration/work_plan/` | ADR-0004, ADR-0051, ADR-0064, ADR-0096, ADR-0108 |  |
| WO-203 | `backend/app/modules/work_log/`<br>`tests/backend/integration/work_log/` | ADR-0004, ADR-0045, ADR-0046, ADR-0064, ADR-0147 |  |
| WO-204 | `backend/app/modules/work_log_sync/`<br>`tests/backend/integration/work_log_sync/` | ADR-0018, ADR-0065, ADR-0085, ADR-0148 |  |
| WO-205 | `backend/app/modules/material_usage/`<br>`tests/backend/integration/material_usage/` | ADR-0005, ADR-0046, ADR-0054, ADR-0097 |  |
| WO-206 | `backend/app/modules/material_stock/`<br>`tests/backend/integration/material_stock/` | ADR-0066, ADR-0078, ADR-0098 |  |
| WO-207 | `backend/app/modules/labor/`<br>`tests/backend/integration/labor/`<br>`tests/backend/unit/labor/` | ADR-0012, ADR-0054(패턴 C), ADR-0067, BMD-0013 |  |
| WO-208 | `backend/app/modules/equipment/`<br>`tests/backend/integration/equipment/` | ADR-0053, ADR-0054 |  |
| WO-209 | `backend/app/modules/work_log_edit/`<br>`tests/backend/integration/work_log_edit/` | ADR-0045, ADR-0054, ADR-0147, ADR-0148 |  |
| WO-210 | `backend/app/modules/work_log_photo/`<br>`tests/backend/integration/work_log_photo/` | ADR-0084, ADR-0087, ADR-0149, ADR-0150, NFR-09 |  |
| WO-211 | `backend/app/modules/notification/`<br>`backend/app/integrations/webpush/`<br>`backend/app/worker/jobs/overdue_plan.py`<br>`tests/backend/integration/notification/` | ADR-0052, ADR-0083, ADR-0086 |  |
| WO-216 | `tests/qa/`<br>`docs/traceability/matrix.csv(상태 열만)` | ADR-0155 |  |
| WO-221 | `frontend/src/features/crop_cycle/`<br>`tests/frontend/e2e/crop_cycle/` | SCR-CYCLE-01·02 |  |
| WO-222 | `frontend/src/features/work_plan/`<br>`tests/frontend/e2e/work_plan/` | SCR-PLAN-01·02, SCR-HOME-M-01(오늘 할 일) |  |
| WO-223 | `frontend/src/features/work_log_mobile/`<br>`frontend/src/offline/`<br>`frontend/src/sw/`<br>`tests/frontend/e2e/work_log_mobile/` | SCR-WORK-M-01·M-02, SCR-HOME-M-01, NFR-WORK-01·02 |  |
| WO-224 | `frontend/src/features/work_log_admin/`<br>`tests/frontend/e2e/work_log_admin/` | SCR-WORK-01·02, ADR-0150 |  |
| WO-225 | `frontend/src/features/material/`<br>`tests/frontend/e2e/material/` | SCR-MATERIAL-01 |  |
| WO-226 | `frontend/src/features/labor/`<br>`tests/frontend/e2e/labor/` | SCR-LABOR-01 |  |
| WO-228 | `frontend/src/features/equipment/`<br>`tests/frontend/e2e/equipment/` | SCR-EQUIP-01 |  |
| WO-227 | `frontend/src/features/notification/`<br>`tests/frontend/e2e/notification/` | SCR-NOTIF-01, SCR-NOTIF-M-02(PD-10) |  |
| WO-229 | `tests/qa/`<br>`docs/traceability/matrix.csv(상태 열만)` | ADR-0155 |  |

### W3. W3 비용·수확·판매·정산·손익·마감 (Core 완결)

| WO | 제목 | 담당 | 대상 FR | TC | 선행 | 병렬 가능(L) | 추정 | 막힘 |
|---|---|---|---|---|---|---|---|---|
| WO-301 | 비용 — 조회·수기 등록·정정/취소·총액 기준·임차료·장비 보유비용 | BE | COST-01,05,06,08; EQUIP-03 (5) | BE 33 | WO-209 | L14: WO-305 | 2 |  |
| WO-302 | 공동비용 배분·재배분·보조금 3유형·보조금 유형 분류 | BE | COST-03,04,07,09 (4) | BE 35 | WO-301, WO-006 | L15: WO-306 | 2 |  |
| WO-303 | 수확 — 등록·단계별 수량·0 이하 검증·정정/취소 | BE | HARV-01~05 (5) | BE 27 | WO-203 | L12 | 2 |  |
| WO-304 | 판매 — 등록(Core 직접차감)·주문·정정·취소(저장로트 없을 때 NULL-safe) | BE | SALE-01,02,06,07 (4) | BE 33 | WO-303, WO-006 | L13 | 2 |  |
| WO-305 | 판매 확정(분리 승인 1단계)·승인 대기 통합 조회·채널별 비교 | BE | SALE-04,05 (2) | BE 13 | WO-304 | L14: WO-301 | 1 |  |
| WO-306 | 정산 — 확정·판매확정자≠정산확정자·취소 | BE | SETTLE-01,04,05 (3) | BE 22 | WO-305 | L15: WO-302 | 2 |  |
| WO-307 | 입금 기록·미수금·입금 정정/취소 | BE | SETTLE-02,03,06 (3) | BE 28 | WO-306 | L16 | 2 |  |
| WO-308 | 손익 — profit_summary 자동 재계산·현금/경영원가·수익률·보조금 항목·손익분기·확정 상태(부분확정) | BE | PROFIT-01,02,04,06~09 (7) | BE 35 | WO-302, WO-307, WO-303 | L17: WO-310 | 2 |  |
| WO-309 | 상향 집계·역할별 대시보드(대표/관리자/현장작업자) | BE | PROFIT-03,05 (2) | BE 8 | WO-308 | L18 | 1 |  |
| WO-310 | 월마감·시즌마감·재오픈 요청/승인 + 마감 잠금 전수(작업·투입·비용·판매·정산·입금) | BE | AUTH-20~22; WORK-09 (4) | BE 32 | WO-307, WO-301, WO-006 | L17: WO-308 | 2 |  |
| WO-311 | 횡단 권한 완결 — 별도 승인 권한·FIELD_WORKER 민감정보 비노출·교집합 전수·판매/정산 분리 승인 | BE | AUTH-03,04,12,19 (4) | BE 10 | WO-306, WO-309, WO-310 | L19 | 1 |  |
| WO-316 | W3 백엔드 독립 검증(증분) + Core 교차 의존 NULL-safe 점검(Extended 테이블 없이) | QA | — | — | WO-301, WO-302, WO-303, WO-304, WO-305, WO-306, WO-307, WO-308, WO-309, WO-310, WO-311 | L20 | 2 |  |
| WO-321 | 비용 화면(조회·등록·배분·보조금) | FE | COST-01~09; EQUIP-03 (10) | FE 20 | WO-316, WO-229, WO-301, WO-302 | L21: WO-322, WO-323, WO-324, WO-325, WO-326 | 3 |  |
| WO-322 | 수확 화면(PC·모바일) | FE | HARV-01~05 (5) | FE 16 | WO-316, WO-229, WO-303 | L21: WO-321, WO-323, WO-324, WO-325, WO-326 | 2 |  |
| WO-323 | 판매 화면(등록·목록/확정·채널 비교) | FE | SALE-01,02,04~07 (6) | FE 12 | WO-316, WO-229, WO-304, WO-305 | L21: WO-321, WO-322, WO-324, WO-325, WO-326 | 2 |  |
| WO-324 | 정산·입금 화면 | FE | SETTLE-01~06 (6) | FE 12 | WO-316, WO-229, WO-306, WO-307 | L21: WO-321, WO-322, WO-323, WO-325, WO-326 | 2 |  |
| WO-325 | 손익 상세·관리자 홈 대시보드·역할별 홈 | FE | PROFIT-01~09 (9) | FE 21 | WO-316, WO-229, WO-308, WO-309 | L21: WO-321, WO-322, WO-323, WO-324, WO-326 | 3 |  |
| WO-326 | 월마감·시즌마감·재오픈 화면 + 마감 거부 안내 UX | FE | AUTH-20~22; WORK-09 (4) | FE 9 | WO-316, WO-229, WO-310 | L21: WO-321, WO-322, WO-323, WO-324, WO-325 | 2 |  |
| WO-327 | 횡단 권한 FE 완결(민감정보 비노출·분리 승인·별도 권한 UI) | FE | AUTH-03,04,12,19 (4) | FE 9 | WO-316, WO-229, WO-311, WO-323, WO-324 | L22 | 2 |  |
| WO-329 | W3 게이트 — Core 완결: 스모크 E2E 5 시나리오, Core 128 FR 상태 감사 | QA | — | — | WO-321, WO-322, WO-323, WO-324, WO-325, WO-326, WO-327 | L23 | 3 |  |

수정 가능 경로·근거

| WO | 수정 가능 경로 | 근거 ADR/BMD·참조 | 비고 |
|---|---|---|---|
| WO-301 | `backend/app/modules/cost/`<br>`tests/backend/integration/cost/` | ADR-0012, ADR-0054, ADR-0110, BMD-0013 |  |
| WO-302 | `backend/app/modules/cost_allocation/`<br>`backend/app/modules/subsidy/`<br>`tests/backend/integration/cost_allocation/`<br>`tests/backend/unit/cost_allocation/` | ADR-0012, ADR-0037, ADR-0156 §6 |  |
| WO-303 | `backend/app/modules/harvest/`<br>`tests/backend/integration/harvest/` | ADR-0060, ADR-0054 |  |
| WO-304 | `backend/app/modules/sales/`<br>`tests/backend/integration/sales/` | ADR-0003, ADR-0014, ADR-0055, ADR-0099, ADR-0100 |  |
| WO-305 | `backend/app/modules/sales_confirm/`<br>`backend/app/modules/approvals/`<br>`tests/backend/integration/sales_confirm/` | BMD-0017, ADR-0063 |  |
| WO-306 | `backend/app/modules/settlement/`<br>`tests/backend/integration/settlement/` | BMD-0017, ADR-0073, ADR-0054 |  |
| WO-307 | `backend/app/modules/payment/`<br>`tests/backend/integration/payment/` | ADR-0070, ADR-0054 |  |
| WO-308 | `backend/app/modules/profit/`<br>`tests/backend/integration/profit/`<br>`tests/backend/unit/profit/` | ADR-0015, ADR-0055, ADR-0101, ADR-0156 §5·§6, BMD-0013 |  |
| WO-309 | `backend/app/modules/dashboard/`<br>`tests/backend/integration/dashboard/` | ADR-0015, ADR-0041, FR-PROFIT-05 |  |
| WO-310 | `backend/app/modules/close_period/`<br>`tests/backend/integration/close_period/` | ADR-0043, ADR-0069, ADR-0070, ADR-0073, ADR-0080, ADR-0102, ADR-0109 |  |
| WO-311 | `tests/backend/integration/authz_xcut/` | ADR-0031, ADR-0041, BMD-0017, NFR-20 | 신규 코드는 최소(필요 시 WO-004 모듈 수정 보고). 대부분 검증·보강 |
| WO-316 | `tests/qa/`<br>`docs/traceability/matrix.csv(상태 열만)` | ADR-0055, BMD-0018, ADR-0155 |  |
| WO-321 | `frontend/src/features/cost/`<br>`tests/frontend/e2e/cost/` | SCR-COST-01·02 (FR-COST-02 FE 케이스도 여기서 완결) |  |
| WO-322 | `frontend/src/features/harvest/`<br>`tests/frontend/e2e/harvest/` | SCR-HARV-01, SCR-HARV-M-01 |  |
| WO-323 | `frontend/src/features/sales/`<br>`tests/frontend/e2e/sales/` | SCR-SALE-01~03 |  |
| WO-324 | `frontend/src/features/settlement/`<br>`tests/frontend/e2e/settlement/` | SCR-SETTLE-01·02 |  |
| WO-325 | `frontend/src/features/profit/`<br>`frontend/src/features/dashboard/`<br>`tests/frontend/e2e/profit/` | SCR-PROFIT-01, SCR-HOME-PC-01, SCR-COMMON-01 |  |
| WO-326 | `frontend/src/features/close_period/`<br>`tests/frontend/e2e/close_period/` | SCR-CLOSE-01·02, FR-WORK-09 |  |
| WO-327 | `tests/frontend/e2e/authz_xcut/` | PD-17 결과에 따라 케이스 재지정 |  |
| WO-329 | `tests/qa/`<br>`tests/frontend/e2e/smoke/`<br>`docs/traceability/matrix.csv(상태 열만)` | 테스트 전략 §6, ADR-0155, BMD-0018 |  |

### W4. W4 Extended

| WO | 제목 | 담당 | 대상 FR | TC | 선행 | 병렬 가능(L) | 추정 | 막힘 |
|---|---|---|---|---|---|---|---|---|
| WO-401 | 생육조사 — 등록·필수 항목(잠정)·요약·사진 | BE | GROW-01~04 (4) | BE 25 | WO-329 | L24: WO-402, WO-404, WO-405, WO-407, WO-410 | 2 |  |
| WO-402 | 병해충 발생 기록·분류 코드·사진 | BE | PEST-01,04 (2) | BE 17 | WO-329 | L24: WO-401, WO-404, WO-405, WO-407, WO-410 | 1 |  |
| WO-403 | AI 병해충 조언 — OpenRouter 어댑터(스텁 우선)·데이터 최소화·신뢰도/면책·검토 상태·요청자≠검토자 | AI | PEST-02,03 (2) | BE 14 | WO-402 | L25: WO-406, WO-408, WO-409, WO-411 | 1 | PD-13 |
| WO-404 | 재해 기록·손실 연계·분류 코드·증빙 사진 | BE | DISASTER-01,02,04,05 (4) | BE 32 | WO-329 | L24: WO-401, WO-402, WO-405, WO-407, WO-410 | 2 |  |
| WO-405 | 품질검사·등급 체계·상품화율/불량률·분류 코드 | BE | QUAL-01~03,05,06 (5) | BE 30 | WO-329 | L24: WO-401, WO-402, WO-404, WO-407, WO-410 | 2 |  |
| WO-406 | 품질등급 변경 이력·승인(요청자≠승인자) | BE | QUAL-04 (1) | BE 16 | WO-405 | L25: WO-403, WO-408, WO-409, WO-411 | 1 |  |
| WO-407 | 저장 로트·재고 사건·손실 연계 | BE | STORE-01~03 (3) | BE 23 | WO-329 | L24: WO-401, WO-402, WO-404, WO-405, WO-410 | 2 |  |
| WO-408 | 폐기 증빙·승인 | BE | STORE-04 (1) | BE 17 | WO-407 | L25: WO-403, WO-406, WO-409, WO-411 | 1 |  |
| WO-409 | 로트 배분 판매·FIFO 제안 | BE | SALE-03,08 (2) | BE 16 | WO-407 | L25: WO-403, WO-406, WO-408, WO-411 | 1 |  |
| WO-410 | 외부데이터 출처·라이선스 표시(수동 입력 전제) | BE | DATASRC-01,02 (2) | BE 10 | WO-329 | L24: WO-401, WO-402, WO-404, WO-405, WO-407 | 1 |  |
| WO-411 | 시장위험 기록·판매 의사결정·위험 알림(수동 가격) | BE | RISK-01,02,04 (3) | BE 29 | WO-410 | L25: WO-403, WO-406, WO-408, WO-409 | 2 |  |
| WO-416 | W4 백엔드 독립 검증(증분) | QA | — | — | WO-401, WO-402, WO-403, WO-404, WO-405, WO-406, WO-407, WO-408, WO-409, WO-410, WO-411 | L26 | 2 |  |
| WO-421 | 생육조사 화면(PC·모바일·요약) | FE | GROW-01~04 (4) | FE 13 | WO-416, WO-401 | L27: WO-422, WO-423, WO-424, WO-425, WO-426, WO-427 | 2 |  |
| WO-422 | 병해충·AI 조언 화면(면책·신뢰도 상시 표시) | FE | PEST-01~04 (4) | FE 13 | WO-416, WO-402, WO-403 | L27: WO-421, WO-423, WO-424, WO-425, WO-426, WO-427 | 2 |  |
| WO-423 | 재해 화면 | FE | DISASTER-01,02,04,05 (4) | FE 13 | WO-416, WO-404 | L27: WO-421, WO-422, WO-424, WO-425, WO-426, WO-427 | 2 |  |
| WO-424 | 품질 화면(검사·등급 변경 승인) | FE | QUAL-01~06 (6) | FE 12 | WO-416, WO-405, WO-406 | L27: WO-421, WO-422, WO-423, WO-425, WO-426, WO-427 | 2 |  |
| WO-425 | 저장·폐기 화면(PC·모바일) | FE | STORE-01~04 (4) | FE 12 | WO-416, WO-407, WO-408 | L27: WO-421, WO-422, WO-423, WO-424, WO-426, WO-427 | 2 |  |
| WO-426 | 로트 배분 판매 화면 | FE | SALE-03,08 (2) | FE 4 | WO-416, WO-409 | L27: WO-421, WO-422, WO-423, WO-424, WO-425, WO-427 | 1 |  |
| WO-427 | 외부데이터 출처 표시·시장위험 화면 | FE | DATASRC-01,02; RISK-01,02,04 (5) | FE 16 | WO-416, WO-410, WO-411 | L27: WO-421, WO-422, WO-423, WO-424, WO-425, WO-426 | 2 |  |
| WO-429 | W4 게이트 — Extended 29 FR 상태 갱신·Core 회귀 | QA | — | — | WO-421, WO-422, WO-423, WO-424, WO-425, WO-426, WO-427 | L28 | 2 |  |

수정 가능 경로·근거

| WO | 수정 가능 경로 | 근거 ADR/BMD·참조 | 비고 |
|---|---|---|---|
| WO-401 | `backend/app/modules/growth/`<br>`tests/backend/integration/growth/` | ADR-0077, ADR-0056, ADR-0150 |  |
| WO-402 | `backend/app/modules/pest/`<br>`tests/backend/integration/pest/` | ADR-0048, ADR-0056 |  |
| WO-403 | `backend/app/integrations/llm/`<br>`backend/app/modules/pest_ai/`<br>`tests/backend/integration/pest_ai/` | BMD-0014, ADR-0056, ADR-0103, ADR-0158(초안) |  |
| WO-404 | `backend/app/modules/disaster/`<br>`tests/backend/integration/disaster/` | ADR-0038, ADR-0055, ADR-0104, ADR-0156 §7 |  |
| WO-405 | `backend/app/modules/quality/`<br>`tests/backend/integration/quality/` | ADR-0013, ADR-0055, ADR-0056 |  |
| WO-406 | `backend/app/modules/quality_change/`<br>`tests/backend/integration/quality_change/` | ADR-0013, ADR-0106 |  |
| WO-407 | `backend/app/modules/storage/`<br>`tests/backend/integration/storage/` | ADR-0003, ADR-0014, ADR-0055 |  |
| WO-408 | `backend/app/modules/storage_disposal/`<br>`tests/backend/integration/storage_disposal/` | ADR-0014, ADR-0104, ADR-0106 |  |
| WO-409 | `backend/app/modules/sales_lot/`<br>`tests/backend/integration/sales_lot/` | ADR-0055, ADR-0014 |  |
| WO-410 | `backend/app/modules/data_source_ext/`<br>`tests/backend/integration/data_source_ext/` | ADR-0002, ADR-0056, DATA_SOURCE_LICENSE_POLICY |  |
| WO-411 | `backend/app/modules/market_risk/`<br>`tests/backend/integration/market_risk/` | ADR-0016, ADR-0052, BMD-0002 |  |
| WO-416 | `tests/qa/`<br>`docs/traceability/matrix.csv(상태 열만)` | ADR-0155 |  |
| WO-421 | `frontend/src/features/growth/`<br>`tests/frontend/e2e/growth/` | SCR-GROW-01·02·M-01 |  |
| WO-422 | `frontend/src/features/pest/`<br>`tests/frontend/e2e/pest/` | SCR-PEST-01·02·M-01, NFR-PEST-01 |  |
| WO-423 | `frontend/src/features/disaster/`<br>`tests/frontend/e2e/disaster/` | SCR-DISASTER-01·M-01 |  |
| WO-424 | `frontend/src/features/quality/`<br>`tests/frontend/e2e/quality/` | SCR-QUAL-01·02 |  |
| WO-425 | `frontend/src/features/storage/`<br>`tests/frontend/e2e/storage/` | SCR-STORE-01~03·M-01 |  |
| WO-426 | `frontend/src/features/sales_lot/`<br>`tests/frontend/e2e/sales_lot/` | SCR-SALE-01·02(확장 영역) |  |
| WO-427 | `frontend/src/features/market_risk/`<br>`tests/frontend/e2e/market_risk/` | SCR-MASTER-04, SCR-RISK-01·M-01, NFR-DATASRC-01 |  |
| WO-429 | `tests/qa/`<br>`docs/traceability/matrix.csv(상태 열만)` | ADR-0155 |  |

### W5. W5 통합·비기능·전수 감사

| WO | 제목 | 담당 | 대상 FR | TC | 선행 | 병렬 가능(L) | 추정 | 막힘 |
|---|---|---|---|---|---|---|---|---|
| WO-501 | 삭제 금지 전수·정정/취소 사유 전수(전 엔드포인트 파라미터화 테스트) — 위반 발견 시 수정 WO 발행 | QA | AUTH-05,25 (2) | BE 94 | WO-429 | L29: WO-503, WO-504, WO-505 | 3 |  |
| WO-502 | 삭제 금지·사유 입력 화면 규약 전수(모든 정정/취소 화면) | FE | AUTH-05,25 (2) | FE 4 | WO-501 | L30 | 1 |  |
| WO-503 | 핵심 스모크 E2E 5 시나리오 전수·위험 기반 회귀(마감·분리 승인·멱등·오프라인·권한) | QA | — | — | WO-429 | L29: WO-501, WO-504, WO-505 | 3 |  |
| WO-504 | NFR 성능·부하(PERF 5, LOAD 1) — k6, 시드 규모 전제 | QA | — | NFR 6 | WO-429 | L29: WO-501, WO-503, WO-505 | 3 | PD-18 |
| WO-505 | NFR 보안·운영·UX·E2E(SEC 4, OPS 5, UX 1, E2E 3) | QA | — | NFR 13 | WO-429 | L29: WO-501, WO-503, WO-504 | 3 | PD-18 |
| WO-506 | 매트릭스 전수 감사·최종 보고(157 FR Overall, 결함 목록, 릴리스 게이트 판정) | QA | — | — | WO-501, WO-502, WO-503, WO-504, WO-505 | L31 | 2 |  |

수정 가능 경로·근거

| WO | 수정 가능 경로 | 근거 ADR/BMD·참조 | 비고 |
|---|---|---|---|
| WO-501 | `tests/qa/`<br>`tests/backend/integration/xcut_audit/` | ADR-0019, ADR-0054, ADR-0057, NFR-21 | AUTH-25 BE 92건 중 약 70건이 엔드포인트 23개×HAPPY/VALID/AUDIT/STATE 반복 — 파라미터화로 흡수하는 가정(3일). 가정이 틀리면 4~5일 |
| WO-502 | `tests/frontend/e2e/xcut_audit/` | ADR-0057, ADR-0061 |  |
| WO-503 | `tests/frontend/e2e/smoke/`<br>`tests/qa/` | 테스트 전략 §6 |  |
| WO-504 | `tests/nfr/perf/` | NFR-03·04~08 |  |
| WO-505 | `tests/nfr/`<br>`docs/orchestration/ops_checks/` | NFR-09·13~17·19~21, NFR-WORK-01·02, NFR-DATASRC-01, NFR-PEST-01 |  |
| WO-506 | `docs/traceability/matrix.csv(상태 열만)`<br>`docs/orchestration/` | ADR-0155 |  |

WO 수: W0 12, W1 16, W2 21, W3 20, W4 20, W5 6, 합계 95. 에이전트별: backend-developer 49, frontend-developer 31, qa-engineer 14, ai-integration-specialist 1.

### 4.1 주의가 필요한 WO

- **WO-001(DB 실적용 검증)** 은 W0의 첫 실행 WO다(WO-000은 환경·기준선). §7과 §8 참고.
- **WO-107**: `field_assignment` 구현 여부가 PD-11에 걸려 있다. 승인 전에는 필지·구획·임대차·소유자 변경까지만 진행하고 배정 엔드포인트와 AUTH-02·PLAN-02 후보 규칙은 보류한다.
- **WO-209**(정정·취소·이력·충돌 해결): 자재·인력·장비 투입의 비용·재고 연쇄를 한 트랜잭션에서 처리해야 한다(ADR-0054). 이 계획의 가장 위험한 W2 WO다.
- **WO-310(마감)** 은 월마감이 작업·투입·비용·판매(`sold_at`)·정산(판매의 `sold_at`)·입금(`paid_at`)을 모두 잠그는지 전수 확인한다(ADR-0069·0070·0073). 대상 엔터티가 전부 구현된 뒤에만 시작할 수 있다.
- **WO-311·327**: 신규 코드가 거의 없는 "검증·보강" WO다. 케이스 재지정(PD-17)에 영향을 받는다.
- **WO-501**: AUTH-25 BE 92건을 3일로 잡은 것은 가정이다(반복 케이스를 파라미터화). 위반 발견 시 도메인 WO를 재발행(수정 WO)한다.

## 5. 에이전트 담당 경계

### 5.1 권장 디렉터리 구조 (PD-19로 확정)

```
backend/
  app/
    main.py                 앱 팩토리. modules/*/router.py 자동 등록 (WO-002 이후 수정 금지 → 공유 파일 충돌 방지)
    core/                   설정, DB 세션, 오류, 보안, 권한(permissions), audit, close_guard, concurrency, idempotency, files
    db/                     마이그레이션 러너 (WO-001)
    modules/<도메인>/       router.py · service.py · schemas.py · repo.py  (WO 전용 폴더, 서로 import 금지)
    integrations/{sms,webpush,storage,llm}/   외부 연동 어댑터(인터페이스 + 스텁/로컬 구현)
    worker/                 APScheduler 작업
  pyproject.toml, requirements.lock
frontend/
  src/{app,shell,api,stores,components,composables,offline,sw}/
  src/features/<도메인>/    routes.ts · pages/ · components/ · api.ts  (import.meta.glob으로 라우트 자동 등록)
tests/
  backend/{unit,integration,db}/ + conftest.py + factories/
  frontend/{unit,e2e}/
  qa/        교차 도메인 회귀·라우트 린터·권한 매트릭스 자동 생성 테스트
  nfr/       k6·보안·운영 점검
reports/    junit-*.xml (실행 때마다 재생성, .gitignore)
ops/dev/    개발 환경 스크립트
.github/workflows/   CI (WO-019)
docs/orchestration/{MASTER_PLAN.md, STATE.md, PENDING_DECISIONS.md, ADR-0158_draft.md, wo/WO-###.md, results/RESULT-WO-###.md, ops_checks/}
```

### 5.2 경로 × 에이전트 (W=쓰기, R=읽기, —=금지)

| 경로 | backend | frontend | ai | qa | 메인 세션 | 비고 |
|---|---|---|---|---|---|---|
| `backend/app/core`, `db`, `modules/*`, `worker`, `integrations/{sms,webpush,storage}` | W(WO 범위만) | R | R | R | — | `core/` 변경은 WO-002~007 이후 "변경 요청"으로만 |
| `backend/app/integrations/llm`, `modules/pest_ai` | R | R | W | R | — | AI 전용(WO-403) |
| `frontend/**` | R | W(WO 범위만) | — | R | — | |
| `tests/backend/**` | W(자기 WO) | — | W(자기 WO) | W(강화·교차 도메인만) | — | qa는 삭제·약화 금지 |
| `tests/frontend/**` | — | W(자기 WO) | — | W(`e2e/smoke`, 강화) | — | |
| `tests/qa/**`, `tests/nfr/**`, `.github/workflows/**` | R | R | R | W | — | |
| `reports/**` | W(생성) | W(생성) | W(생성) | W(생성) | — | 커밋 대상 아님 |
| `docs/traceability/matrix.csv` | R | R | R | **W(상태 열만)** | — | 구조 열 변경 금지 |
| `docs/traceability/test_cases.csv`, `TRACEABILITY_MATRIX.md` | R | R | R | W(강화·승인된 정정만, 렌더 도구로) | — | |
| `scripts/trace_*.py` | R | R | R | R(수정은 별도 승인) | — | PD-19 |
| `database/ddl/**` | R | R | R | R | — | **누구도 수정하지 않는다**. 설계 공백은 정지 후 보고 → 새 DDL 번호 + ADR |
| `docs/prd`, `docs/design`, `docs/DECISIONS.md`, `docs/BUSINESS_MODEL_DECISIONS.md` | R | R | R | R | — | 설계·결정 담당 절차로만 변경 |
| `docs/orchestration/wo/**`, `MASTER_PLAN.md`, `PENDING_DECISIONS.md`, `ADR-0158_draft.md` | R | R | R | R | R | planner만 W |
| `docs/orchestration/results/**` | W(자기 WO) | W | W | W | R | |
| `docs/orchestration/STATE.md`, `WORKLOG.md`, `DEFECTS.md`, `HANDOFF.md`(`HANDOFF_PROTOCOL.md` 규약) | R | R | R | W(`DEFECTS.md` 결함 기재) | **W** | WO 상태 변경마다 갱신. 결함은 DEFECTS.md, 설계 공백·결정 필요는 PENDING_DECISIONS.md |
| `.claude/agents/**`, `CLAUDE.md` | — | — | — | — | — | 사용자 승인 필요(PD-16) |
| `.env`, 비밀 | — | — | — | — | — | 저장소에 두지 않는다. `.env.example`만 커밋 |

## 6. 병렬 실행 규칙

1. **병렬 조건**: ① 서로 선행 관계가 없고 ② 수정 가능 경로(§4 표)가 겹치지 않으며 ③ 같은 웨이브이거나 선행이 모두 RESULT PASS인 WO만 동시에 실행한다. 표의 "병렬 가능(L)" 열이 그 목록이다.
2. **동시 실행 수 [추정]**: 백엔드 3 + 프런트 2 이내. 검토·통합 부담의 한계를 가정한 값이며 W0 이후 실측으로 조정한다.
3. **W0 기반 동결**: WO-002~007이 끝나 `backend/app/core/**`와 `main.py`가 안정되면 동결한다. 이후 `core/` 변경은 필요한 WO가 RESULT에 "변경 요청"을 쓰고, planner가 별도 기반 변경 WO로 발행한다(동시에 여러 WO가 `core/`를 건드려 충돌하는 것을 막는다). 도메인 WO는 `modules/<자기 폴더>`만 수정한다.
4. **공유 파일 충돌 방지**: 라우터는 자동 등록, 프런트 라우트는 `features/*/routes.ts` 글롭 등록. 새 도메인이 `main.py`·`router.ts`를 편집할 일이 없게 한다. 공통 오류 코드·상수 추가가 필요하면 변경 요청.
5. **프런트 실연동 규칙**: FE WO는 선행 BE WO가 RESULT PASS이고 qa-engineer의 해당 BE 증분 검증이 통과한 뒤에만 실제 API에 연결한다. 그 전에는 API 명세 기준 모의 응답으로 화면을 만들되 RESULT에 모의 상태임을 밝힌다. API 명세(v1.26/v1.10)가 "최종"이라는 확인은 W0 승인 시 사용자 답변으로 갈음한다(PD-01).
6. **DB는 동결**: 모든 WO는 `database/ddl/`을 수정하지 않는다. 필요한 컬럼·제약이 없으면 정지하고 보고한다(PRD 대비 설계 공백이면 planner가 근거와 함께 사용자에게 보고).
7. **테스트 DB 격리(사용자 결정 2026-11-18)**: 기존 `farm_db`를 쓰되 병렬 WO는 각자 임시 스키마 `test_<난수>`(`TEST_DB_ADMIN_URL`, 슈퍼유저 아님)를 만들고 종료 시 `DROP SCHEMA ... CASCADE`한다. 러너는 스키마 이름이 `^test_[0-9a-f]{8}$`가 아니면 거부한다. `farm_db` public 데이터는 구현 중에도 읽거나 쓰지 않는다. DDL 19는 임시 스키마에서만 적용한다.
8. **QA 게이트**: 웨이브마다 BE 독립 검증(증분) → FE → 웨이브 게이트 순서. qa가 독립 재실행해 JUnit이 다르면 qa 결과가 기준이다. 같은 WO가 qa에서 **3회 FAIL**하면 중단하고 사용자에게 보고한다(§9.4).
9. **W4는 W3 게이트(WO-329, Core 128 FR 완결) 후 시작**한다(BMD-0018). 겹침 시작 여부는 PD-14.

## 7. DB 층 Done의 의미와 W0 첫 WO

- **현재 의미 [사실]**: 매트릭스의 `DB_Status=Done`은 "`DB_Tables`에 적힌 테이블이 `database/ddl/*.sql`에 `CREATE TABLE`로 존재한다"는 정적 확인이다(CONVENTION §4·§8: "스키마 설계 존재를 뜻할 뿐이므로 진척으로 세지 않는다"). 실제 PostgreSQL에서 적용·실행한 증거가 아니다. 매트릭스 164행 기준 DB_Status는 Done 145·N/A 19(MVP 범위 157 FR 중 Done 145·N/A 12).
- **이 계획의 처리**: **WO-001**이 W0의 첫 실행 WO로 다음을 **실행 증거**로 만든다. ① `farm_db` 안 임시 스키마에 DDL 001(CREATE EXTENSION·CREATE ROLE·GRANT·DB 생성·`\connect` 줄 제외)·004~019를 순서대로 적용해 오류 0, 종료 후 **public 불변(테이블 수 77·행 수 변화 없음)** ② 파일 단위 트랜잭션 실패 시 롤백(고의로 깨뜨린 사본으로 증명)과 스키마 DROP 후 재생성·재적용의 스키마 동일성 ③ DDL 18 시드 건수가 ADR-0156 §영향의 값과 일치(코드 분류 12·상세 106·작물 5·작업코드 28·permission 71·role_permission 189·role_data_scope 7·nav_menu 하위 26) ④ DDL 19 `idempotency_key` 제약 ⑤ TC-DB-01~11 통과. "롤백"은 DDL에 down 스크립트가 없으므로 **트랜잭션 롤백과 재생성**을 뜻한다(down 스크립트를 새로 만들지 않는다).
- **판정 규칙**: 매트릭스의 DB_Status 값은 그대로 두고(구조 변경 금지), TC-DB 11건 통과가 "DB 층 실행 검증 완료"의 증거다. 이 증거는 WO-001 RESULT와 STATE.md에 기록하고, 릴리스 전 필수 조건이다. 위반(적용 실패·시드 불일치)은 설계 공백으로 보고하며 DDL을 고치지 않는다.
- 운영 `farm_db`는 읽기 전용 비교(스키마 대조)가 필요할 때만, 사용자가 접속 정보를 제공한 경우에 한한다(PD-21).

## 8. WO 파일 형식 (확정용 초안 2건)

승인 후 planner가 `docs/orchestration/wo/WO-###.md`로 웨이브 단위 발행한다. 모든 WO 파일은 다음 절을 갖는다: 메타 / 목적 / 대상 FR·TC / 근거 / 먼저 읽을 문서 / 수정 가능·금지 경로 / 작업 순서(테스트 먼저) / 완료 조건(명령과 기대 결과) / 정지·보고 조건 / RESULT 요구사항 / **진행 로그**(HANDOFF_PROTOCOL §2: 서브에이전트가 단계마다 한 줄 — 완료한 것·남은 것·변경한 파일 — 을 추가해, 도중에 끊겨도 같은 WO로 재호출해 이어갈 수 있게 한다). 아래 두 예시는 형식 확정용이다. **아직 발행하지 않았다.**

### 8.1 WO-001 초안

````markdown
# WO-001 — DB 실적용 검증·마이그레이션 러너·테스트 DB 픽스처

| 항목 | 값 |
|---|---|
| 웨이브 | W0 |
| 담당 | backend-developer |
| 선행 | WO-000 (PD-02·03·04·05·21 답변 반영) |
| 병렬 | 없음(W0 직렬) |
| 추정 | 2 에이전트-일 [추정] |
| 상태 | planned (Gate 4 승인·PD-04 대기) |
| FR | 없음(스키마 케이스 TC-DB-01~11 11건) |

## 목적
현재 DB_Status=Done은 DDL 파일 존재를 뜻한다. 실제 PostgreSQL 15.18+PostGIS(`farm_db`의 임시 스키마)에서 DDL 전체를 적용·롤백·재적용하고 시드를 검증해 "DB가 실제로 선다"는 실행 증거를 만든다. 이후 모든 통합 테스트가 쓰는 마이그레이션 러너와 임시 스키마 픽스처를 만든다.

## 근거
ADR-0088(PostgreSQL 15.18+PostGIS), ADR-0155, ADR-0156 §8(시드 건수), ADR-0157 §1(DDL 019), 테스트 전략 §4(빈 DB에 001 DB 생성·접속 제외 + 004~ 순서 적용)·§2(DB 케이스 11건), PD-04(러너 방식).

## 먼저 읽을 문서
`database/ddl/001_create_tables.sql`(1~100행 헤더, 67~90행 ROLE·DATABASE·EXTENSION), `004`~`019`, ADR-0156 §8·§영향, ADR-0157 §1, `docs/traceability/test_cases.csv`에서 Req_ID=DB(TC-DB-01~11) 행 전부.

## 수정 가능 경로
`backend/app/db/`, `tests/backend/db/`, `tests/backend/conftest.py`, `tests/backend/factories/`(DB 픽스처만), `reports/`(생성물)

## 금지
`database/ddl/**` 수정, 운영 `farm_db` 쓰기, `test_<난수>` 스키마 이름 가드에 맞지 않는 스키마에서의 실행, `farm_db` public 데이터 읽기·쓰기, 비밀번호 커밋, 앱 코드(`core/`, `modules/`).

## 작업 순서 (테스트 먼저)
1. TC-DB-01~11 케이스 원문을 읽고 각각을 pytest 테스트로 작성한다(이름에 `TC-DB-NN-IT`, 마커 `@pytest.mark.trace`). 실행해 전부 실패하는 것을 먼저 확인한다.
2. 러너 작성: `database/ddl/`의 `^\d{3}_.*\.sql$` 파일을 번호 순으로(001, 004~019) 적용한다. 001에서는 CREATE ROLE·CREATE DATABASE·`\connect` 줄을 **러너가 제외**한다(원본 파일 수정 금지, 제외 대상 줄은 파일을 직접 확인해 정확히 특정). 적용 이력은 `schema_migrations`(파일명, SHA-256, 적용 시각)에 남긴다.
3. 임시 스키마 픽스처: `TEST_DB_ADMIN_URL`(환경변수, 저장소 제외)로 `test_<난수>` 스키마 생성, 러너 적용(search_path는 임시 스키마 우선, 확장은 public의 것 사용), 테스트 후 `DROP SCHEMA ... CASCADE`. 이름 가드로 public을 보호한다.
4. 검증: 오류 0 적용 → 업무 테이블 수 확인(테스트 전략 §4가 001·004~018에서 76개라고 기록, 019 추가 후 기대값은 77 — **실측해 RESULT에 적는다**) → DDL 18 시드 건수 대조 → `idempotency_key` 제약(유일·CHECK) → 파일 단위 실패 롤백 증명 → 삭제 후 재생성·재적용 스키마 덤프 동일성.
5. DDL 파일과 적용 결과가 어긋나거나 시드 건수가 ADR-0156과 다르면 **수정하지 말고 정지**, 불일치 내용을 RESULT의 "설계 공백"에 쓴다.

## 완료 조건
- `python -m pytest tests/backend/db --junitxml=reports/junit-db.xml` 에서 TC-DB-01~11 11건 전부 통과(skip 0).
- RESULT에 적용 순서·테이블 수·시드 건수 실측값, 롤백·재적용 증거, 사용한 DB 서버 버전(`SELECT version()`)과 PostGIS 버전.
- `python scripts/trace_check.py`(쓰기 없이)가 TC-DB 11건을 정의된 ID로 인식한다.

## 정지·보고 조건
PostGIS 확장 설치 권한 없음(PD-02), DDL 적용 오류, 시드 건수 불일치, 케이스 기대값과 DDL이 다름(PD-07 방식으로 보고, 케이스 수정 금지).

## RESULT 요구
`docs/orchestration/results/RESULT-WO-001.md` — §9.1 형식.

## 진행 로그
(서브에이전트가 단계마다 한 줄 추가: 시각 · 완료한 것 · 남은 것 · 변경한 파일)
````

### 8.2 WO-002 초안

````markdown
# WO-002 — 백엔드 스캐폴딩

| 항목 | 값 |
|---|---|
| 웨이브 | W0 |
| 담당 | backend-developer |
| 선행 | WO-001 |
| 병렬 | WO-008(프런트 스캐폴딩)은 WO-002의 오류 응답 형식·/health 확정 후 시작 |
| 추정 | 2 에이전트-일 [추정] |
| FR | 없음(공통 기반, FR 완료 주장 없음) |

## 목적
모든 도메인 WO가 공유할 FastAPI 골격을 만든다: 앱 팩토리, 설정(.env), DB 세션, 표준 오류 응답(`{error_code, message, field_errors, correlation_id}`), 요청 상관 ID, `/api/v1` 접두사, `GET /health`, 라우터 자동 등록(`modules/*/router.py`), pytest·JUnit·`@trace` 마커 설정, ruff·mypy 설정.

## 근거
API 명세 Core v1.26 §0.5.1(경로 접두사)·§0.5.2(오류 형식과 코드: VALIDATION_FAILED 400, PERMISSION_DENIED 403, NOT_FOUND 404, CLOSED_PERIOD 409, INVALID_STATE_TRANSITION 409, CONCURRENT_UPDATE 409, IDEMPOTENCY_CONFLICT 409, INVALID_QUERY 400), ADR-0058·0059, 아키텍처 §1·§3(시크릿은 .env), CONVENTION §1·§2(@trace, TC-ID).

## 수정 가능 경로
`backend/app/core/`, `backend/app/main.py`, `backend/app/modules/__init__.py`, `backend/pyproject.toml`, `tests/backend/unit/core/`, `tests/backend/conftest.py`(WO-001 픽스처 위에 추가만)

## 금지
도메인 모듈 작성, 인증·권한 구현(WO-003·004), DDL 수정, 모델명 하드코딩 시크릿.

## 작업 순서 (테스트 먼저)
1. 단위 테스트: 오류 응답 직렬화 형식, correlation_id 전파, `/health` 응답, 라우터 자동 등록(더미 모듈 1개로), 설정이 .env 누락 시 명확히 실패.
2. 구현 → 테스트 통과.
3. `@pytest.mark.trace` 마커를 등록하고(미등록 마커 경고 방지), JUnit XML의 `testcase name`에 TC-ID가 남는지 샘플 테스트 1건으로 확인한다.
4. `reports/junit-unit.xml` 위치·재생성 규칙을 README(`backend/README.md`)에 한 줄로 적는다.

## 완료 조건
- `python -m pytest tests/backend/unit/core --junitxml=reports/junit-unit.xml` 전부 통과, `ruff check backend`·`mypy backend/app/core` 오류 0.
- 오류 응답 형식이 API 명세 §0.5.2와 일치함을 테스트로 증명.
- 이 WO는 FR을 완료 주장하지 않는다. `@trace`는 쓰지 않는다.

## 정지·보고 조건
명세 §0.5.2와 다른 오류 코드가 필요해 보일 때(임의 추가 금지), PD-19(경로 구조) 미결정.

## RESULT 요구
§9.1 형식. 추가로 "공유 파일 변경 요청" 절에 다음 WO가 `core/`에서 필요로 하는 것을 적는다.

## 진행 로그
(서브에이전트가 단계마다 한 줄 추가)
````

## 9. 실행·보고 규칙

### 9.1 RESULT 형식 (`docs/orchestration/results/RESULT-WO-###.md`)

1. 요약(한 문단): 무엇을 만들었고 완료 조건 충족 여부 PASS/FAIL.
2. 변경 파일 목록(경로, 추가/수정). 수정 가능 경로 밖 변경은 0건이어야 한다.
3. 실행한 명령과 결과: 명령 전문, JUnit 경로, 통과/실패/skip 건수. **최초 실행 결과**를 적는다(재실행으로 고친 경우 최초 실패와 원인).
4. TC 통과표: 대상 TC-ID별 PASS/FAIL.
5. 설계 공백·불일치(케이스↔명세, 명세↔DDL): 근거 파일·행과 함께. 해결하지 말고 보고.
6. 공유 파일 변경 요청, 다음 WO를 위한 메모.
7. Evidence: 커밋 해시(PD-05).
8. 남은 일과 막힘.

### 9.2 상태 값과 갱신

`STATE.md`의 WO 상태: `planned`(계획됨) → `blocked`(PD 대기) → `ready`(선행 PASS·결정 완료) → `issued`(WO 파일 발행) → `running` → `submitted`(RESULT 제출) → `verified`(qa 독립 검증 통과) → `done`. 실패는 `failed(n)`(n=qa 누적 FAIL 횟수). STATE.md는 메인 세션이 상태 변경마다 갱신하고, 매트릭스는 qa만 갱신한다.

### 9.3 사용자 보고 시점 (이외에는 보고하지 않는다)

1. 웨이브 시작(시작할 WO 목록·예상 결정 필요 사항), 2. 웨이브 종료(완료 FR 수·통과 케이스 수·결함·다음 웨이브 선행 조건), 3. 막힘(PD 항목 또는 설계 공백, 선택지와 권장안 포함), 4. 동일 WO의 qa **3회 FAIL**, 5. 최종 완료(157 FR 감사 결과·릴리스 게이트 판정). 개별 WO의 진행·성공은 STATE.md에만 기록한다.

### 9.4 3회 FAIL 규칙

같은 WO가 qa 독립 검증에서 3번 FAIL하면 자동 재시도를 멈추고 사용자에게 보고한다(원인 요약, 3회의 실패 내용, 설계 공백 가능성, 선택지). 재시도로 만든 초록은 통과로 인정하지 않는다(테스트 전략 §5).

### 9.5 정지 조건(모든 에이전트 공통)

승인된 설계(DDL·API·Permission·화면)에 없는 테이블·엔드포인트·권한 코드가 필요함 / 케이스와 명세가 서로 다름 / PRD 문장을 DDL·API가 만족시키지 못함 / 새 결정(ADR/BMD)이 필요한 외부 동작(상태 값, 반올림 규칙, 권한 코드 등) / 수정 가능 경로 밖 변경이 필요함. → 코드로 우회하지 말고 RESULT에 보고한다. PRD-설계 불일치는 근거와 함께 planner가 사용자에게 올린다.

## 10. 임계 경로

**65 에이전트-일 [추정]** (BE→FE 사이 QA 검증 1일 포함). 경로: WO-000(1) → WO-001(2) → WO-002(2) → WO-003(3) → WO-004(3) → WO-005(3) → WO-104(3) → WO-107(3) → WO-201(3) → WO-202(2) → WO-203(2) → WO-207(3) → WO-209(2) → WO-301(2) → WO-302(2) → WO-308(2) → WO-309(1) → WO-311(1) → WO-316(2) → WO-323(2) → WO-327(2) → WO-329(3) → WO-405(2) → WO-406(1) → WO-416(2) → WO-421(2) → WO-429(2) → WO-501(3) → WO-502(1) → WO-506(2).

- 앞부분(WO-000→005)은 직렬 기반이다. 여기서 지연되면 전체가 밀린다. WO-001(DB 실적용)·WO-003~005가 가장 위험하다.
- 중간 병목은 **작업일지→투입(인력)→정정·비용→공동비용·보조금→손익→대시보드→횡단 완결→W3 게이트**의 직렬 사슬이다. 비용(WO-301·302)과 손익(WO-308)이 금전 규칙(원가 배분, 보조금 3유형, 현금/경영원가)을 담아 재작업 위험도 크다.
- 뒷부분은 W3 게이트(Core 완결) 이후 W4(품질·변경 승인이 가장 긴 사슬) → W5(AUTH-25 전수) 순이다.
- 단축 방법: ① W0에서 프런트 스캐폴딩(WO-008)을 WO-002 직후 병렬 ② W2의 자재·인력·장비를 병렬 ③ PD-14의 W4 겹침(약 7일, 비권장).

## 11. 위험과 가정

### 11.1 가장 큰 위험

1. **환경·도구 공백(W0 지연)**: Docker 없음, 슈퍼유저 없음(확장은 `farm_db` public에 이미 설치돼 있어 임시 스키마 방식으로 우회), 미설치 도구 다수, 실기기 iOS 푸시·PWA는 자동 검증 불가. → PD-02·03·18. WO-000·001이 첫 관문이다.
2. **골격 케이스의 품질과 케이스↔명세 불일치**: FE 케이스 383건 중 82%(314건)가 SCREEN/ROLE 골격이고, 횡단·권한 FR에서 엉뚱한 화면(폐지된 SCR-ACCOUNT-02 포함)을 가리킨다. 계획 중에만 케이스↔명세 값 충돌 2건을 찾았고 전수 조사는 하지 않았다. DoD가 "케이스 전부 통과"라 이 정리가 늦어지면 FR이 Done에 도달하지 못한다. → PD-07·17.
3. **횡단 규칙이 후반에 집중해 드러남**: 마감 잠금 전수(W3)·권한 교집합·분리 승인·삭제 금지/사유 전수(AUTH-25 BE 92건, W5)는 대상 엔드포인트가 모인 뒤에야 검증되어 설계 공백이 늦게 발견될 수 있다. → W0의 라우트 린터(WO-019)와 웨이브마다 qa 회귀로 조기 경보, WO-005의 공통 기전을 W0에서 확정.

### 11.2 그 밖의 위험

- **프런트 근거 접근(PD-20)**: 59화면 구현의 기준인 와이어프레임이 Artifact에만 있다. 접근 방법이 정해지지 않으면 FE WO 30건이 모두 막힌다.
- **오프라인 PWA(WO-223)**: IndexedDB 아웃박스·재시도·충돌 UI·Service Worker가 한 WO에 몰려 있다. 추정 4일 이상이 될 수 있다 [추정].
- **금전 규칙의 계산 정확성(WO-302·308)**: 보조금 3유형·현금/경영원가·수익률·손익분기. UT 케이스(CALC)로 방어하되 반올림 규칙이 ADR에 없는 항목이 나오면 정지·보고한다(임의 선택 금지).
- **BE 상태가 앱 코드 태그에만 의존**: PD-19.
- **외부 연동 스텁과 실연동 간극(PD-12)**: 스텁으로 통과해도 실제 SMS·푸시·LLM 동작은 별도 점검이 필요하다.
- **Git 상태(PD-05)**: Evidence(커밋)가 없으면 FR이 Done이 될 수 없다.
- **현장 검증 전 잠정값(PD-15)**: 재배방식·생육 필수 항목·품질등급 기준은 확정값처럼 쓰지 않는다.

### 11.3 가정

- 승인된 설계 문서(DDL 001~019, API v1.26/v1.10, 화면 v1.33/v1.15, Permission v1.12)는 구현 중 변경되지 않는다. 변경이 필요하면 정지·보고 후 ADR 절차.
- 케이스 1,570건은 유지되고 구현 중 구체화(강화)된다. 삭제·약화는 사용자 승인 사항.
- 사용자는 사용자 결정 21건 중 W0 필수 항목(PD-01~05, 19~21)에 Gate 4 승인과 함께 답한다.
- 속도 가정(BE 20 케이스/일, FE 8 케이스/일)은 W0 실측으로 재보정한다.

## 12. 환경 구축 항목

| 항목 | 현재 | 계획 | 사용자 승인 | WO |
|---|---|---|---|---|
| Docker | 없음 | 개발은 로컬 PostgreSQL, 배포 리허설 전 설치 여부 결정 | **필요(PD-02)** | WO-000 |
| 임시 스키마 생성 권한(`farm_db_admin`, 슈퍼유저 아님) | `.env`에 `TEST_DB_ADMIN_URL`·`DATABASE_URL` 설정됨(메인 세션) | 임시 스키마 `test_<난수>` 방식(PD-21 결정) | 승인됨(2026-11-18) | WO-001 |
| argon2-cffi, PyJWT, APScheduler, python-multipart, Pillow, ruff, mypy | 없음 | 버전 고정 설치 | **필요(PD-03)** | WO-000·003·007 |
| pillow-heif, pywebpush | 없음 | 해당 WO 직전 설치 | **필요(PD-03)** | WO-007·211 |
| alembic, psycopg3 | 없음 | 쓰지 않는 쪽이 권장(PD-04: DDL 러너, 기존 psycopg2 유지) | PD-04 | WO-001 |
| Vue·Vite·Vitest·Playwright(+Chromium)·axe | 없음 | 버전 고정(`package-lock.json`) | **필요(PD-03)** | WO-008 |
| k6 | 없음 | W5 직전 설치 | **필요(PD-03)** | WO-504 |
| GitHub Actions | 없음 | PR: UT + 변경 FR IT + 스모크 E2E, 야간 전체, 병합 후 `trace_check --write`(CONVENTION §6) | 저장소 원격·권한 필요 [추정] | WO-019 |
| `.gitignore`, `.env.example` | 없음 | 생성 | PD-05 | WO-000 |
| 와이어프레임 참조본 | Artifact만 | 로컬 참조 폴더로 내보내기 | **필요(PD-20)** | WO-008 전 |

설치는 모두 사용자 승인 후 **메인 세션**이 수행한다. 서브에이전트는 설치하지 않고 필요를 RESULT에 보고한다.

## 13. 승인 후 첫 행동

1. 사용자: Gate 4 승인 문구 + PD-01~05, 19~21 답변.
2. 메인 세션 → planner: "W0 WO 발행 요청". planner가 `wo/WO-000.md`~`WO-019.md`(12건)를 발행한다.
3. 메인 세션: PD-03 승인된 도구 설치 → WO-000 → WO-001 실행. 이후 STATE.md 갱신.
4. W0 종료 시 속도 재보정, W1 WO 발행.

