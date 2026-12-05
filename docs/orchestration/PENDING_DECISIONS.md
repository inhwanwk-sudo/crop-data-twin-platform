# 사용자 결정 필요 사항 (PENDING_DECISIONS)

작성: product-planning-manager · 2026-11-18 · 상태: Gate 4 시작 전 (구현 WO 미발행)
표기: **[사실]** 파일·건수로 확인한 것 / **[추정]** 확인하지 못한 판단 / **[권장]** 계획자의 의견. 선택지에 대한 사용자 응답이 오기 전에는 해당 항목에 걸린 WO를 `blocked`로 둔다.
규칙: 이 문서의 어떤 항목도 PRD·DDL·API 명세·화면·Permission·매트릭스를 직접 바꾸지 않는다. 변경이 필요한 항목은 "설계 담당 후속 조치"로 표기하고 사용자 승인 후 해당 산출물의 개정 절차(ADR → 문서)를 따른다.

## 요약표

| ID | 제목 | 필요 시점 | 막히는 WO | 권장안 |
|---|---|---|---|---|
| PD-01 | Gate 4 시작 승인 문구 + 본 계획 승인 | 즉시 | 전부 | 승인 후 W0부터 |
| PD-02 | 개발·테스트 환경(Docker vs 로컬 PostgreSQL) | **확정(로컬 PostgreSQL, 슈퍼유저 불필요)** | — | 반영 완료 |
| PD-03 | 미설치 도구·패키지 설치 승인 | W0 시작 전 | WO-000·007·008 | 묶음 승인 |
| PD-04 | 마이그레이션 방식(DDL 러너 vs alembic) | WO-001 전 | WO-001 | DDL 파일 러너 |
| PD-05 | Git 운영(기준선 커밋·브랜치·커밋 권한·Evidence 형식) | W0 시작 전 | WO-000 및 모든 완료 판정 | 브랜치 + WO별 커밋 상시 허가 |
| PD-06 | API 명세 표기 정정(FR-AUTH-26 `user`→`app_user`, §0 로그인 문구) | W1 전 | WO-103 | 정정 승인(설계 담당 후속) |
| PD-07 | 케이스 기대값과 명세가 다른 항목(PLAN-02-12, AUTH-16-04 등) | W1 전 | WO-107·004 | 명세 기준, 케이스 정정을 사유와 함께 승인 |
| PD-08 | FR-LABOR-07 대상 엔드포인트 확정 | W2 전 | WO-207 | 3개 엔드포인트 확정 |
| PD-09 | FR 미인용 API 19건 처리 방식 | W2 전 | WO-201~211·301·308·401~404 | 소속 FR WO에 포함, recalculate는 보조로 구현, feedback은 제외 |
| PD-10 | FR 미연결 화면 2건 | W1·W2 전 | WO-117·227 | 매핑 후 구현 |
| PD-11 | `field_assignment` 구현 범위(+ 미연결 테이블 12개 확인) | W1 전 | WO-107, WO-202 | 필지 WO에서 보조 엔드포인트로 구현 |
| PD-12 | 외부 연동 어댑터 정책(OTP 문자, 웹푸시 VAPID, 파일, 공공데이터) | W1 전 | WO-103·007·211 | 인터페이스 + 스텁/로컬 구현, 실연동은 별도 결정 |
| PD-13 | ADR-0158(OpenRouter) 승인 | W4 전 | WO-403·422 | 초안 검토 후 승인 |
| PD-14 | Core→Extended 순서 엄수 vs 겹침 + NULL-safe 규약 | W3 중 | W4 전체 | 엄수(BMD-0018) |
| PD-15 | 현장 검증 전 잠정값(FIELD_VALIDATION_REQUIRED) 표시 규칙 | W1 전 | WO-101·401·405 | 잠정 표시 유지 + 설정 외부화 |
| PD-16 | 에이전트 정의의 낡은 문구 갱신 | W0 시작 전 | (품질) | 갱신 승인 |
| PD-17 | 골격 케이스의 화면·역할 재지정 권한(SCREEN/ROLE) | W1 전 | WO-111~117·327 | qa가 사유 기록하며 재지정, 삭제·약화 금지 |
| PD-18 | NFR 측정 환경·시드 규모·실기기 수동 검증 범위 | W4 전 | WO-504·505 | 로컬 단일 호스트 기준 + 수동 점검표 |
| PD-19 | 소스·테스트 디렉터리 구조와 JUnit 보고서 위치 | W0 시작 전 | WO-002·008 | 테스트는 최상위 `tests/`, 보고서는 `reports/` |
| PD-20 | 프런트엔드 근거 자료(와이어프레임 Artifact) 접근 방법 | W0 시작 전 | WO-008 및 모든 FE WO | Artifact를 로컬 참조 폴더로 내보내기 |
| PD-21 | DB 사용 방식(farm_db + 임시 스키마 test_<난수>)·DDL 19 적용 시점 | **확정(2026-11-18)** | — | 사용자 결정 반영 완료 |

총 21건.

---

## PD-01. Gate 4 시작 승인과 본 계획 승인

- **[사실]** 2026-11-14 승인된 것은 테스트 전략·케이스, 도구·CI(ADR-0157), 아키텍처 설계서 v1.2다. 구현 착수(Gate 4)는 **명시적 승인 문구가 별도로 필요**하다(ADR-0157 §4, 테스트 전략 §12). 현재까지 그 문구는 없다.
- **내용**: (a) Gate 4 시작 승인, (b) `MASTER_PLAN.md`(웨이브·WO 구성)의 승인 여부, (c) 웨이브마다 사용자 확인이 필요한지.
- **선택지**
  1. "구현 단계 승인. W0부터 시작" — 계획 그대로 승인, 웨이브 시작·종료 시에만 보고.
  2. 계획 수정 요청 후 재승인.
  3. 웨이브마다 시작 전 승인을 받는다(더 안전하나 대기 시간이 늘어난다).
- **[권장]** 1. 단, 이 문서의 PD-02~05·19~21은 W0 시작 전에 같이 답해야 WO-000이 막히지 않는다.
- **영향**: 전 WO. 승인 전에는 WO를 발행하지 않는다.

## PD-02. 개발·테스트 환경 — Docker vs 로컬 PostgreSQL, 테스트 DB 권한

- **[사실]** 이 PC에는 Docker가 없다. 로컬 PostgreSQL 15.18(PostGIS 포함)이 `D:\WKS\PostgreSQL\15\bin\psql.exe`에 있다. DDL 001은 `farm_db_admin`을 `NOSUPERUSER`로 만든다(001 67행). 아키텍처 v1.2는 Compose 4서비스를 배포 기준으로 정했다.
- **[사실, 2026-11-18 정정]** 슈퍼유저는 필요하지 않다. 기존 `farm_db` public에 PostGIS·uuid-ossp 확장과 77개 테이블(DDL 18까지)이 이미 있고, 관리 계정 `farm_db_admin`은 `farm_db`에 스키마를 만들 수 있다(슈퍼유저 아님). 따라서 테스트마다 빈 DB를 만들지 않고 임시 스키마를 쓴다(PD-21).
- **사용자 응답**: 로컬 PostgreSQL 사용(Docker 없음) — 승인.
- **선택지**
  1. **로컬 PostgreSQL 15.18 사용**(Docker 설치 없음). 테스트 러너가 `farm_db` 안에 임시 스키마 `test_<난수>`를 만들고 지운다. 관리 접속은 환경변수 `TEST_DB_ADMIN_URL`(저장소 제외, 슈퍼유저 아님)로 받는다.
  2. Docker Desktop 설치 후 PostGIS 컨테이너 사용(CI와 동일 환경). 설치·WSL2·라이선스 확인이 필요하다.
  3. 1로 개발하고, Docker는 CI·배포 리허설용으로 W5 전에 설치.
- **[권장]** 3(= 1을 기본으로, 2는 Gate 5 전). 안전 장치로 러너는 스키마 이름이 `test_<난수>` 형식이 아니면 거부해 public을 건드리지 못하게 한다.
- **영향**: WO-000, WO-001(테스트 DB 픽스처), WO-019(CI는 GitHub Actions 서비스 컨테이너를 쓰므로 로컬과 다를 수 있음). 접속 정보는 `.env` 변수(`DATABASE_URL`, `TEST_DB_ADMIN_URL`)로 메인 세션이 설정 완료했다.

## PD-03. 미설치 도구·패키지 설치 승인(묶음)

- **[사실]** 메인 세션 점검: 있음 — Python 3.12, FastAPI, SQLAlchemy, psycopg2, pytest, httpx, pydantic, Node 24, npm. 없음 — argon2, PyJWT, alembic, psycopg3, ruff, mypy, Playwright, Vitest, k6, Docker.
- **내용**: 아래 패키지를 `backend/requirements.lock`·`frontend/package-lock.json`으로 버전 고정해 설치하는 것에 대한 승인(설치는 네트워크·디스크 사용이 있음).

| 구분 | 패키지 | 용도 | 필수 시점 |
|---|---|---|---|
| 백엔드 | argon2-cffi, PyJWT | 비밀번호 해시·JWT(NFR-19) | WO-003 |
| 백엔드 | APScheduler | worker 예약 작업(ADR-0083) | WO-007 |
| 백엔드 | python-multipart, Pillow, pillow-heif | 사진 업로드·EXIF 제거·HEIC(ADR-0084). **pillow-heif는 아키텍처 문서에 없는 추가 항목** | WO-007 |
| 백엔드 | pywebpush | 웹 푸시(ADR-0086) | WO-211 |
| 백엔드 | ruff, mypy, pytest 보조(시간 고정 라이브러리 등) | 정적 검사·시계 고정 | WO-002 |
| 백엔드 | psycopg 3 또는 기존 psycopg2 | PD-04와 함께 선택(권장: 설치된 psycopg2 유지) | WO-001 |
| 프런트 | vue, vue-router, pinia, typescript, vite, vitest, @vue/test-utils | 앱·단위 테스트(ADR-0009, 0157) | WO-008 |
| 프런트 | @playwright/test + Chromium 브라우저 다운로드 | E2E | WO-008 |
| 프런트 | @axe-core/playwright, idb(또는 동급 IndexedDB 래퍼), workbox(또는 직접 Service Worker) | 접근성·오프라인 | WO-008·223 |
| 비기능 | k6(npm 아님, 별도 바이너리) | 부하·성능(NFR) | WO-504(W5) |

- **선택지**: (1) 전부 승인, (2) W0에 필요한 것만 승인하고 Playwright·k6는 필요 시점에 재요청, (3) 일부 거부(대체안 제시 필요).
- **[권장]** 2 — W0·W1에 필요한 것만 먼저(argon2-cffi, PyJWT, APScheduler, python-multipart, Pillow, ruff, mypy, Vue 계열, Vitest, Playwright). pillow-heif·pywebpush·k6는 해당 WO 시작 전에 묻는다. 모든 설치는 승인 후 메인 세션이 수행한다(서브에이전트가 임의 설치하지 않는다).
- **영향**: WO-000, 007, 008, 211, 504.

## PD-04. 마이그레이션 방식 — DDL 파일 러너 vs alembic

- **[사실]** DDL은 순서 적용되는 SQL 파일이다: 001(CREATE DATABASE·`\connect`·CREATE ROLE 평문 비밀번호 줄 포함) → 004~019. 004~008은 `BEGIN/COMMIT`이 없고 009 이후는 있다. 에이전트 규칙: DDL 파일이 소스 오브 트루스이고 코드와 어긋나면 안 된다. 현재 live `farm_db`에는 009~018이 적용되어 있고 019는 미적용이다.
- **선택지**
  1. **DDL 파일 러너(자체)**: `database/ddl/*.sql`을 파일명 순으로 적용하고 `schema_migrations`(파일명·SHA-256·적용 시각) 테이블로 추적한다. 001은 DB 생성·`\connect`·CREATE ROLE 줄을 러너가 제외하고 적용한다(원본 파일은 수정하지 않는다). ORM 모델은 쓰지 않고 SQLAlchemy Core/SQL 텍스트로 쿼리하며, 컬럼 차이는 DB-01류 케이스와 "스키마 드리프트" 점검 테스트로 막는다.
  2. **alembic**: DDL 001~019를 초기 리비전으로 감싸거나 SQL을 그대로 `op.execute`한다. 이후 변경은 alembic 리비전이 된다. 하지만 DDL 파일과 리비전이 이중 원본이 되어 어긋날 위험이 있다(에이전트 규칙 위반 소지).
  3. 위 1을 기본으로 하되 향후 DDL 20 이후는 alembic으로 전환(전환 시점에 새 ADR).
- **[권장]** 1. 이유: DDL이 이미 SSOT이고 019까지 순서가 확정돼 있으며, 두 번째 스키마 원본을 만들지 않는다. 구현 중 스키마 변경이 필요하면 코드가 아니라 **새 DDL 번호 + ADR**로 처리한다(설계 공백이면 보고 후 정지).
- **영향**: WO-001. psycopg 선택(PD-03)도 함께 정한다.

## PD-05. Git 운영 — 기준선 커밋·브랜치·커밋 권한·Evidence 형식

- **[사실]** 작업 트리가 깨끗하지 않다: 이 호출 시작 시점 `git status`는 삭제(D) 104건, 미추적(??) 51건, 수정(M) 2건(`CLAUDE.md`, `database/ddl/001_create_tables.sql`)이다. `.gitignore`가 삭제된 상태다. 완료 정의(ADR-0155)는 Evidence(커밋/PR)를 요구하고, 에이전트는 사용자가 요청할 때만 커밋한다.
- **선택지**
  1. **기준선 정리 → 구현 브랜치(`impl/gate4`) 생성 → WO 완료마다 메인 세션이 커밋(FR-ID 포함)**, 이를 사용자가 한 번에 상시 허가한다. Evidence = 커밋 해시.
  2. 사용자가 웨이브마다 직접 커밋한다. Evidence는 웨이브 종료 후에야 생긴다(그 사이 Overall=Done 불가).
  3. 커밋 없이 진행하고 RESULT 문서를 Evidence로 쓴다 — ADR-0155(commit/PR)와 맞지 않아 **비권장**.
- **기준선 질문**: 삭제 104건(이전 백엔드 코드, `docs/wiki`, `docs/baseline` 등)과 미추적 51건 중 무엇을 커밋하고 무엇을 버릴지는 사용자만 정할 수 있다. 이 계획은 건드리지 않는다.
- **참고 [사실]**: 메인 세션이 만든 `HANDOFF_PROTOCOL.md`는 "커밋·푸시는 사용자 요청 시에만"이라 하고 인계 문서의 Evidence를 "보고서·JUnit 경로(커밋 아님)"로 적었다. 이는 에이전트의 일반 규칙이며 ADR-0155의 Evidence(커밋/PR)와는 별개다. 사용자가 상시 허가(선택지 1)를 주지 않으면 FR의 Overall=Done에 필요한 커밋이 생기지 않으므로 **FR은 Done이 아니라 `verified`(테스트 통과·qa 검증)까지만** 갈 수 있다고 이 계획은 본다.
- **[권장]** 1. `.gitignore`(`.env`, `node_modules`, `reports/`, `__pycache__`, `/data/uploads`)를 WO-000에서 만든다.
- **영향**: WO-000, 그리고 모든 FR의 Overall=Done 판정(Evidence).

## PD-06. API 명세 표기 정정(명세 본문 ↔ DDL)

- **[사실]** (a) `POST /auth/signup`(API Core v1.26 §14, 512행)의 응답 저장 대상이 `user`로 적혀 있으나 실제 테이블은 `app_user`(DDL 10). (b) 같은 명세 §0 첫 항목(277행)은 로그인을 "휴대폰번호+비밀번호"라고 적었으나 ADR-0090 이후 로그인 식별자는 `user_id`이고 §14 표(511행)와 변경 이력(19·97행)은 `user_id`로 정정되어 있다. 즉 본문 문장 하나가 낡았다.
- **선택지**: (1) 구현은 DDL·§14 표를 따르고, 명세 본문 정정은 설계 담당이 다음 개정(API Core v1.27)에서 한다 — 사용자 승인 필요. (2) 정정 없이 둔다(구현자가 혼동할 수 있음, WO에 주의 문구를 둔다). (3) 즉시 정정 승인.
- **[권장]** 1 + WO 본문에 "명세 표기와 DDL이 다르면 DDL을 따른다"를 명시. 이 계획은 명세를 고치지 않는다.
- **영향**: WO-103, WO-111.

## PD-07. 케이스 기대값과 명세가 서로 다른 항목

- **[사실]** 계획 중 발견한 사례 2건(전수 조사는 하지 않았다 — 구현 중 더 나올 수 있다):
  1. `TC-FR-PLAN-02-12`는 작업계획 담당자가 후보가 아니면 **400**을 기대하지만, API Core v1.26 §0.0.15 C(125행)는 같은 경우를 **422**로 적었다.
  2. `TC-FR-AUTH-16-04`는 Permission 목록이 "Permission매핑표 v1.11(70개)과 일치"를 기대하지만 현행은 v1.12(71개, `OTP_PROVIDER_MANAGE` 추가, ADR-0156)이고 DDL 18 시드도 71개다.
- **규칙**: 구현자가 케이스를 코드에 맞춰 고치는 것은 금지(ADR-0155, 에이전트 규칙). 케이스 정정은 사유를 남긴 검토와 승인이 필요하다.
- **선택지**: (1) 명세·DDL 현행을 정답으로 보고 케이스를 정정(사유 기록, 사용자 승인) — 대상은 위 2건과 이후 발견분. (2) 케이스를 정답으로 보고 명세 개정. (3) 건별 판단.
- **[권장]** 1(+ 건별 보고). 진행 방식: 구현자는 불일치를 발견하면 정지하고 RESULT에 "케이스↔명세 불일치"로 올린다. 승인된 정정만 qa-engineer가 `test_cases.csv`에 반영한다(이 계획서는 CSV를 수정하지 않는다).
- **영향**: WO-004(AUTH-16), WO-107·202(PLAN-02).

## PD-08. FR-LABOR-07 대상 엔드포인트 확정

- **[사실]** API 명세 v1.26·Extended v1.10 어디에도 `FR-LABOR-07` 인용이 없다(grep 확인). 매트릭스는 횡단 규칙(Cross_Cutting=Y)으로 `POST /work-logs/{id}/labor`, `PATCH /labor-usages/{id}`를 적용 대상으로 두고 `[REVIEW_REQUIRED]`를 달았다. 케이스 `TC-FR-LABOR-07-07`은 "농장 설정의 하루 환산 시간 변경 반영"을 확인하는데, 그 설정(`labor_hours_per_day`)은 `PATCH /farm-businesses/{id}`로 바뀐다(ADR-0156 §9, API v1.8 변경 이력).
- **선택지**: (1) 대상을 `POST /work-logs/{id}/labor`, `PATCH /labor-usages/{id}`, `PATCH /farm-businesses/{id}`(`labor_hours_per_day`) 3개로 확정. (2) 앞의 2개만(설정 변경은 FR-AUTH-07 소관). (3) 설계 담당이 명세에 FR 인용을 추가한 뒤 구현.
- **[권장]** 1. 매트릭스 `Applies_To` 보강은 설계 담당 후속 조치.
- **영향**: WO-207(계획에서 `blocked`가 아닌 `planned (가정: 1)`로 둔다. 답이 다르면 재작업은 작다).

## PD-09. FR 미인용 API 19건 처리 방식

- **[사실]** `TRACEABILITY_MATRIX.md` §5.2와 API 명세 v1.25(v1.26로 변동 없음 확인 안 함)에서 FR을 직접 인용하지 않는 엔드포인트가 정확히 19줄이다.

| 분류 | 건수 | 목록 | 귀속 WO(제안) |
|---|---|---|---|
| 푸시 구독 | 3줄 | `GET /me/push-subscriptions`, `POST/DELETE /me/push-subscriptions`, `DELETE /me/push-subscriptions/{id}` | WO-211(FR-PLAN-06·RISK-04의 푸시 경로) |
| 단건·하위·필터 조회 | 14 | `GET /crop-cycles/{id}`, `/work-plans?crop_cycle_id=`, `/work-logs/{id}`, `/work-logs/{id}/materials`·`/labor`·`/equipment`, `/sales-logs?crop_cycle_id=`, `/growth-observations/{id}`, `/pest-logs/{id}`, `/pest-logs?…`, `/disaster-logs/{id}`, `/disaster-logs?…`, `/quality-tests/{id}`, `/quality-tests?…` | 소속 도메인 WO(201·202·203·205·207·208·304·401·402·404·405) |
| 보조 쓰기 | 2 | `POST /crop-cycles/{id}/profit-summary/recalculate`, `POST /ai-responses/{response_id}/feedback` | 아래 |

- **선택지(일반 14+3)**: (1) 소속 FR의 WO에 포함해 구현하고 qa가 "보조 엔드포인트 목록"(`docs/orchestration/` 내)으로 추적한다. 매트릭스는 그대로. (2) 설계 담당이 명세·매트릭스에 FR을 채운 뒤 구현. (3) 화면에 필요 없는 것은 제외.
- **recalculate**: 명세 502행에 "기본 동작은 자동 트리거(비용·판매·정산·입금 쓰기마다 재계산), 이 엔드포인트는 관리자 수동 강제 갱신"이라고 확정(2026-09-28)되어 있다. 선택지: (a) FR-PROFIT-01 보조로 구현(권한 `PROFIT_VIEW`), (b) 별도 FR 등록(PRD·ADR 필요), (c) MVP 제외. **[권장]** (a). 자동 재계산이 본체이고 이 엔드포인트는 같은 서비스 함수를 호출하는 얇은 래퍼다.
- **feedback**: 대응 FR이 없고(`[INFERENCE]`), 쓰는 테이블 `ai_feedback`은 2026-11-10에 "의도된 미사용 훅, 구현 금지"로 확정됐다. 선택지: (a) 제외, (b) 별도 FR 등록 후 구현. **[권장]** (a). 이 결정에는 사용자 확인이 필요하다([REVIEW_REQUIRED]).
- **영향**: 위 표의 WO. 답이 늦어지면 조회 API는 (1)로 가정하고 진행하되 recalculate·feedback은 구현하지 않는다.

## PD-10. FR 미연결 화면 2건

- **[사실]** 매트릭스 §4.2: `SCR-NOTIF-M-02`(푸시 알림 설정, 모바일), `SCR-ACCOUNT-04-M`은 어떤 FR에도 연결되지 않았다. 화면 설계서 Core v1.33에서 확인한 것: `SCR-ACCOUNT-04-M`은 SCR-ACCOUNT-04(초대 수락)의 모바일 버전("변경 없음 — 초대받은 사용자 본인의 수락/거절 그대로"). `SCR-NOTIF-M-02`는 푸시 알림 설정 화면으로, 푸시 구독(`/me/push-subscriptions`, `/me/push-config`)을 켜는 유일한 UI로 보인다 **[추정]**.
- **지시**: FR 매핑 확인 전 구현 금지(이 계획은 두 화면을 어떤 WO에도 "구현 대상"으로 넣지 않고 WO-117·WO-227에 "PD-10 결과 대기"로만 표기한다).
- **선택지**: (1) 설계 담당이 `SCR-ACCOUNT-04-M`→FR-AUTH-11, `SCR-NOTIF-M-02`→FR-PLAN-06(및 FR-RISK-04)로 매핑한 뒤 구현. (2) 두 화면을 MVP에서 제외 — 단 제외하면 사용자가 푸시를 구독할 UI가 없어 FR-PLAN-06의 푸시 알림이 실사용에서 동작하지 않을 수 있다 **[추정]**. (3) 구현은 하되 매핑 없이 "보조 화면"으로 표기.
- **[권장]** 1(매핑은 설계 담당의 매트릭스 개정 사항).
- **영향**: WO-117, WO-227.

## PD-11. `field_assignment` 구현 범위(+ 미연결 테이블 12개 확인)

- **[사실]** (a) 매트릭스 §5.2는 `field_assignment`를 "의도된 미사용 훅" 12개 테이블에 포함했다(2026-11-10 결정, 구현 금지 지시). (b) 그러나 `TC-FR-PLAN-02-12`(작업계획 담당자 후보는 해당 필지 배정자 중 FIELD_WORKER·FARM_MANAGER)와 FR-PLAN-02 문장은 `field_assignment`에 의존한다. (c) API Core v1.26 §0.0.15 C(122~124행)에 `GET·POST /fields/{id}/assignments`, `POST /field-assignments/{id}/end`가 "신규"로 적혀 있으나 **DOM-02 본문 표에는 행이 없고** FR 인용도 없다(grep으로 이 3곳뿐임을 확인). (d) Permission 코드 `FIELD_ASSIGN`은 존재한다(71개 시드). (e) 데이터 범위 `ASSIGNED_FIELDS`(FIELD_WORKER)와 FR-AUTH-02 케이스 `TC-FR-AUTH-02-04`("배정 필지만 200")도 배정 데이터가 필요하다.
- **판정(계획자 의견)**: `field_assignment`는 "미사용 훅"이 아니라 FR-PLAN-02·FR-AUTH-02에 필요한 테이블이다. 구현 금지 대상 목록과 충돌하므로 사용자 확인이 필요하다.
- **선택지**: (1) **WO-107에서 3개 엔드포인트 + 테이블 사용을 보조 구현**(FR-PLAN-02·AUTH-02 완료에 필요). (2) 테이블과 쿼리만 구현(엔드포인트 없이 테스트 픽스처로 배정 생성) — 화면에서 배정할 수 없어 FIELD_WORKER에게 계획을 줄 수 없다. (3) 보류하고 FR-PLAN-02 후보 규칙 케이스를 미통과로 둔다.
- **[권장]** 1. 매트릭스·명세의 FR 연결 보완은 설계 담당 후속 조치.
- **나머지 11개 테이블**(ai_feedback, drying_log, field_alias, growth_stage, growth_stage_photo, permission, seedling_log, sensor_data, sensor_device, water_log, weather_data): 구현하지 않는다. 예외 1건: `permission`은 권한 판정이 읽는 시스템 테이블이므로 WO-004가 **읽기만** 다룬다(DDL 18 시드, 쓰기 API 없음 — FR-AUTH-16·18). `field_alias`는 ADR-0153/BMD-0020 훅이라 건드리지 않는다.
- **영향**: WO-107(blocked → 승인 시 해제), WO-202, WO-112.

## PD-12. 외부 연동 어댑터 정책

- **[사실/구분]**

| 연동 | 관련 FR | 현재 결정된 것 | 미결정 | 계획의 기본 처리 |
|---|---|---|---|---|
| OTP 문자 발송 사업자 | FR-AUTH-27 | 사업자 정보·위탁 고지는 DB(`otp_provider_config`)에서 관리(ADR-0156 §4) | 실제 발송 사업자·계약·API 키 | `SmsSender` 인터페이스 + 개발용 스텁(코드 로그만, 운영 설정에서는 비활성) |
| 웹 푸시 VAPID | FR-PLAN-06, FR-RISK-04 | VAPID는 환경변수 주입(ADR-0086) | 운영 키 발급자·도메인(HTTPS) | 개발용 키 쌍을 로컬에서 생성, 발송은 `WebPushSender` 인터페이스 + 스텁 |
| 파일 저장소 | FR-WORK-10 등 | 로컬 볼륨 `/data/uploads`(ADR-0084) | 없음(외부 서비스 아님) | 로컬 디렉터리 구현 |
| OpenRouter(LLM) | FR-PEST-02·03 | **ADR 없음** → PD-13 | 제공자·모델·키 | PD-13 승인 전 구현 금지 |
| 공공데이터(KAMIS·NCPMS 등) | FR-DATASRC, FR-RISK | MVP는 수동 입력·출처 표시만(ADR-0002, FR-RISK-03은 Out of MVP) | 자동 연동 조건 | 연동 코드를 만들지 않는다 |

- **선택지**: (1) 위 기본 처리대로 진행하고 실연동은 사업자·키가 정해지면 별도 WO. (2) 사업자를 지금 정하고 실연동까지 포함(키 필요, 샌드박스 비용). (3) 일부 연동은 Gate 5(테스트) 전까지 보류.
- **[권장]** 1. 완료 정의는 스텁으로 통과(테스트 전략 §4: 외부 연동은 스텁). 단 실연동 점검은 Gate 5 수동 점검 항목으로 남긴다.
- **영향**: WO-103, 007, 211.

## PD-13. ADR-0158(OpenRouter) 승인 — 초안 첨부

- **[사실]** 현재 `docs/DECISIONS.md`·`BUSINESS_MODEL_DECISIONS.md`에 OpenRouter·LLM 제공자 결정이 없다(grep 확인, 0건). 아키텍처 v1.2 §12가 Extended 구현 시 별도 설계로 남겼다. ai-integration-specialist 정의는 "ADR 등록이 선행"이라고 규정한다. BMD-0014(AI는 참고용)와 ADR-0103(외부 전송 허용 항목)은 있다.
- **초안**: `docs/orchestration/ADR-0158_draft.md`(제공자, 모델 설정 방식, 폴백, 비용·속도 제한 제안값, 개인정보 마스킹 2단계, 응답 처리, 기록). **기술 승인(technical sign-off)이 필요한 항목**이다. 모델 이름·제한 수치는 제가 정하지 않았다 `[확인 필요]`.
- **선택지**: (1) 초안 그대로 승인(모델·제한 수치는 별도 지정). (2) 수정 후 승인. (3) 보류 — 이 경우 FR-PEST-02·03의 구현 완료 정의는 스텁 LLM으로 충족하되 실제 조언은 동작하지 않는다. (4) AI 조언을 MVP에서 제외(FR 변경이 필요 → PRD·ADR 절차).
- **[권장]** 2 또는 1. W4 시작(W3 게이트 후) 전에만 승인되면 일정에 영향이 없다.
- **영향**: WO-403(blocked), WO-422.

## PD-14. Core→Extended 순서와 NULL-safe 규약

- **[사실]** BMD-0018: Core를 구현·검증한 뒤 Extended. 매트릭스 §5.3: Core FR이 Extended 도메인 테이블 10개(audit_log, data_source_registry, disaster_log, growth_observation, harvest_log, market_risk_log, pest_disease_log, quality_test, sales_log, storage_lot)를 교차 참조한다. DDL은 76개 업무 테이블을 한 번에 만들므로 Extended 테이블이 "없다"가 아니라 "비어 있다"가 실제 상황이다(`audit_log`·`harvest_log`·`sales_log`는 Core 소유라 실질적으로는 Extended 소유 테이블 7개가 대상 — **[추정]**, 구현 WO에서 재확인).
- **계획의 규약**: Core 코드는 Extended 모듈을 import하지 않고, Extended 데이터가 비어 있어도(손실 요인 없음, 저장 로트 없음) 손익·판매·대시보드가 동작해야 한다(`loss_factors`는 빈 목록, 로트 없는 판매는 Core 직접차감). WO-316이 "Extended 모듈 미등록·테이블 빈 상태"에서 Core 케이스를 재실행해 증명한다.
- **선택지**: (1) W4를 W3 게이트(Core 완결) 후 시작(BMD-0018 원문 그대로). (2) W3 백엔드가 끝나면 W4 백엔드를 일부 겹쳐 시작(일정 단축, Core FE·검증과 동시 진행). (3) Extended를 Core 릴리스 이후로 미룸.
- **[권장]** 1. 겹침(2)은 W4 백엔드가 W3 백엔드 검증(WO-316) 직후 시작하도록 바꿔 계산하면 임계 경로가 65 → 58 에이전트-일(약 7일 단축, 이 계획의 추정식 기준)이지만, BMD-0018의 "검증 후" 원칙과 충돌한다.
- **영향**: W4 전체.

## PD-15. 현장 검증 전 잠정값(`TODO: FIELD_VALIDATION_REQUIRED`) 표시 규칙

- **[사실]** matrix.csv에서 이 표식이 FR 제목에 있는 FR: FR-MASTER-10(재배방식 코드), FR-GROW-03(생육단계별 측정 항목), FR-QUAL-06(품질등급 정량 기준). 시드는 `review_status='DRAFT'`(재배방식 4종, 품질등급 4종; ADR-0156 §8). 이 표식이 있는 케이스는 1건이다.
- **계획의 처리**: (a) 잠정값을 코드에 상수로 박지 않고 기준정보 테이블·설정에서 읽는다. (b) 응답에 `review_status`를 포함하고 화면은 `DRAFT`에 "잠정" 배지를 항상 표시한다(확정값처럼 보이지 않게). (c) 코드에 `TODO: FIELD_VALIDATION_REQUIRED`를 유지한다. (d) 해당 FR의 완료 정의는 "정의된 케이스 통과"이며, 현장 검증 완료는 별도 사항이다.
- **선택지**: (1) 위대로. (2) 현장 검증이 끝날 때까지 해당 FR 구현 보류(일정상 W4·W1 일부가 막힘). (3) 값 확정을 사용자가 지금 제공.
- **[권장]** 1.
- **영향**: WO-101, WO-401, WO-405, WO-113·421·424(배지 표시).

## PD-16. 에이전트 정의의 낡은 문구 갱신 요청

- **[사실]** 에이전트 정의 4종(backend/frontend/qa/ai)의 "현재 기준선"에는 다음이 있어 구현 시작 후 낡아진다: "no application source code exists", "Gate 4 has not started", 테스트 DB를 "001 + 004–018"로 적은 부분(ADR-0157은 019까지), ai-integration-specialist의 "no ADR registers OpenRouter"(ADR-0158 승인 후 변경). 테스트 전략 §4는 "004~016"이라 적었고 §11-6 문장과도 차이가 있다(문서 내부 불일치, 사소).
- **지침**: 에이전트 정의·CLAUDE.md는 이 계획자가 수정하지 않는다(사용자 승인 필요). 갱신 문안 초안은 Gate 4 승인 직후 제시할 수 있다.
- **선택지**: (1) Gate 4 승인과 함께 갱신 승인, (2) W0 종료 시 한 번에 갱신, (3) 갱신하지 않고 WO 서두에 "현재 상태" 블록을 둔다.
- **[권장]** 2 — 첫 코드가 생긴 뒤 실제 상태로 한 번에 맞춘다. 그 전까지 WO 본문이 현재 상태를 명시하므로 위험은 낮다.

## PD-17. 골격 케이스의 화면·역할 재지정 권한(SCREEN/ROLE)

- **[사실]** SCREEN·ROLE 케이스는 FR당 "연결된 화면 앞 3개"를 자동 기입한 골격이다(테스트 전략 §3). 결과: 횡단·권한 FR의 FE 케이스가 엉뚱한 화면을 가리킨다. 예: `TC-FR-AUTH-19-02`(판매확정≠정산확정)와 `TC-FR-AUTH-16-02`는 `SCR-ACCOUNT-01·02·03` 화면 흐름을 기대한다. 또 화면 설계서 Core v1.33 제목에서 `SCR-ACCOUNT-02`는 "(폐지·흡수)"로 표시된 화면인데, 매트릭스는 AUTH FR 29건 전부를 이 화면에 연결하고 SCREEN 케이스도 이를 인용한다. FE 케이스 383건 중 SCREEN·ROLE이 314건(82%)이다.
- **문제**: 그대로 구현하면 (a) 폐지 화면을 만들거나 (b) 의미 없는 화면 흐름으로 통과시키게 된다 — 둘 다 DoD의 취지에 어긋난다.
- **선택지**: (1) qa-engineer가 해당 케이스의 **대상 화면을 실제로 그 규칙이 실행되는 화면으로 재지정**하고(예: AUTH-19 → SCR-SALE-02·SCR-SETTLE-01) 모든 변경에 사유를 남긴다. 케이스 수는 줄이지 않고 기대 결과는 약화하지 않는다. 사용자는 목록을 사후 승인. (2) 건별로 사용자 사전 승인. (3) 설계 담당이 매트릭스 화면 연결·케이스를 일괄 재생성(`gen_test_cases.py`는 `--force` 없이는 덮어쓰지 않음).
- **[권장]** 1(사후 승인 목록). ADR-0155 §2는 케이스 변경을 PR 리뷰·사유 기록으로 허용한다.
- **영향**: WO-111, 112, 117, 327 및 AUTH FR 전체(29건). 이 결정 전에는 이 FR들의 FE 케이스를 "통과"로 처리하지 않는다.

## PD-18. NFR 측정 환경·시드 규모·실기기 수동 검증 범위

- **[사실]** NFR 케이스 19건은 릴리스 게이트다(PERF 5, LOAD 1, SEC 4, OPS 5, UX 1, E2E 3). 스테이징 환경이 없다. OPS 케이스(가용성 99%, RTO 8h, RPO 24h, 백업·복구)는 배포 환경에서만 의미가 있다. NFR-WORK-01(현장 입력 1분)은 실제 사용자·기기 측정이 필요하다. iOS Safari의 웹 푸시·홈 화면 설치는 Playwright(Chromium)로 검증할 수 없다.
- **선택지**: (1) 성능·부하는 개발 PC 단일 호스트(로컬 PostgreSQL)에서 시드 규모(사용자 500·농가 N)로 측정하고 결과에 환경을 명시, OPS는 Gate 5/6 배포 환경에서 수행. (2) 별도 스테이징 환경 마련 후 측정. (3) 일부 NFR은 수치 기준 완화 요청(PRD 변경이므로 ADR 필요).
- **[권장]** 1 + 실기기(안드로이드·iOS) 수동 점검표를 `docs/orchestration/ops_checks/`에 둔다. NFR-04~08 미달 시 인덱스·사전집계를 설계한다(아키텍처 §12).
- **영향**: WO-504, WO-505, WO-223(NFR-WORK), WO-227(푸시).

## PD-19. 소스·테스트 디렉터리 구조와 JUnit 보고서 위치

- **[사실]** `scripts/trace_check.py`의 `scan_trace_tags`는 `backend/`·`frontend/` 아래 **모든** `.py/.vue/.ts/.js` 파일에서 `@trace`를 찾는다(테스트 파일 포함). 따라서 `backend/tests/`에 `@trace`가 있으면 앱 코드가 없어도 BE_Status가 Done이 될 수 있다. JUnit은 저장소 전체 `**/junit*.xml`을 스캔하며 같은 TC-ID가 여러 파일에 있으면 마지막 파일이 이긴다(오래된 보고서가 새 결과를 가릴 수 있음).
- **제안**: 테스트는 최상위 `tests/`(`tests/backend`, `tests/frontend`, `tests/qa`, `tests/nfr`)에 두어 BE/FE 상태가 앱 코드 태그만 반영하게 한다. JUnit은 `reports/junit-<수준>.xml`로 출력하고 실행 때마다 이전 보고서를 지운 뒤 새로 만든다. `reports/`는 `.gitignore` 대상.
- **선택지**: (1) 제안대로. (2) 테스트를 각 앱 폴더 안에 두고 `trace_check.py`에서 테스트 경로를 제외하도록 도구를 수정(도구 수정은 이 계획 범위 밖, qa가 별도 승인). (3) 현행 스캔 규칙을 감수하고 qa가 감사로 보정.
- **[권장]** 1.
- **영향**: WO-002, 008, 019 및 모든 WO의 경로.

## PD-20. 프런트엔드 근거 자료 접근(와이어프레임 Artifact)

- **[사실]** 화면 설계서(Word, 59화면)와 `docs/design/ui/`(component_catalog.md, design-tokens.css, vue_component_spec.md)는 파일로 있다. 와이어프레임은 claude.ai Artifact(CLAUDE.md의 링크)에만 있고 로컬 HTML 원본은 삭제되었다고 기록되어 있다. 서브에이전트가 Artifact를 읽을 수 있는지는 확인하지 못했다 **[추정: 메인 세션의 도구에 의존]**. 프런트 에이전트 정의는 "화면 명세 + 와이어프레임을 화면 ID로 짝지어 구현"하라고 한다. 메모리 지침(UI/UX 고도화 원칙)은 Screen ID·API·Permission·Workflow 기준선을 깨지 않는 선에서 다듬으라고 한다.
- **선택지**: (1) 메인 세션이 Artifact의 화면 파일을 읽어 `docs/design/wireframes/export/`(읽기 전용 참조본)로 내보내고 프런트 WO가 이를 근거로 삼는다. (2) 화면 설계서 + 컴포넌트 카탈로그만으로 구현(레이아웃은 설계서 필드표 기준). (3) 화면마다 사용자가 Artifact 링크를 열어 확인(느림).
- **[권장]** 1. 내보내기는 Artifact 편집·게시가 아니라 읽기 복사이므로 "다른 작성자의 저장을 덮어쓰지 않는다" 규칙에 저촉되지 않는다. 와이어프레임 자체는 59개 중 일부(44개)가 설계 검토 이전 상태일 수 있다(CLAUDE.md 기록 — 최신 여부는 확인 필요).
- **영향**: WO-008 및 모든 FE WO(30건 + 스캐폴딩 WO-008)의 근거 자료. 결정이 없으면 WO-008을 시작하지 않는다.

## PD-21. DB 사용 방식과 DDL 19 운영 적용 시점 — **사용자 결정(2026-11-18)으로 확정**

- **[사실]** live `farm_db`에는 DDL 009~018이 적용(77개 테이블)되어 있고 DDL 19(`idempotency_key`)는 미적용이다. `farm_app_user`(`DATABASE_URL`)는 public DML 전용·스키마 CREATE 불가, `farm_db_admin`(`TEST_DB_ADMIN_URL`)은 `farm_db`에 CREATE 가능·슈퍼유저 아님. 확장(PostGIS·uuid-ossp)은 public에 이미 있다.
- **이전 잠정안(폐기)**: 별도 DB `farm_dev`/`farm_test_<난수>` — 슈퍼유저 없이는 확장을 만들 수 없고 사용자가 기존 `farm_db` 사용을 지시해 폐기.
- **확정 결정**: ① 기존 `farm_db`를 사용한다. ② 테스트 격리는 **`farm_db` 안의 임시 스키마 `test_<난수>`**(사용자 선택). 모든 DDL 검증·통합 테스트는 `TEST_DB_ADMIN_URL`로 임시 스키마를 만들어 하고 종료 시 `DROP SCHEMA ... CASCADE`로 정리한다. ③ 구현 중에도 **public 데이터를 읽거나 쓰는 테스트·앱 경로는 금지**(WO-001의 public 불변 확인용 건수 집계만 예외). ④ 임시 스키마 빌드는 search_path를 임시 스키마 우선·확장은 public에서 찾게 하고, 001의 CREATE EXTENSION·CREATE ROLE·GRANT·`\connect` 줄은 러너가 건너뛴다. ⑤ **DDL 19는 임시 스키마에서만 적용**, `farm_db` public 적용은 Gate 5 시작 시 별도 승인. ⑥ 개발 서버가 DB 데이터를 필요로 하면 관리 계정이 만든 임시 스키마에 `farm_app_user`가 DML만 받도록 하고 `DEV_SCHEMA`(search_path)로 접속한다(WO-001).
- **영향**: WO-000·001·005·006·007·008·019 모두 이 방식으로 수정함. 남은 불확실성: 관리 계정이 `farm_app_user`에게 임시 스키마 권한을 GRANT할 수 있는지는 WO-001이 실측해 보고한다.

---

## 계획 중 발견한 추가 사항(결정 항목에 포함하지 않은 참고)

1. 테스트 전략 §4(004~016)와 §11-6, ADR-0157 §3(001·004~019)의 DDL 범위 표기가 다르다. 실행 기준은 ADR-0157(019까지).
2. 매트릭스의 BE_Status는 `backend/` 아래 `@trace`로만 Done이 되므로, 공통 기반 WO(WO-002, 005, 006, 007 등)의 코드는 FR 태그가 없어 상태에 반영되지 않는다. 이는 정상이며 진척은 FR 단위로만 센다.
3. Extended 구현 항목 중 AI 조언 외에 "텍스트 생성·요약" 같은 AI 기능은 승인된 FR이 없다. 구현하지 않는다.
4. 감사로그 3년 경과분 삭제 실행은 잠정 보류, 바이러스 검사는 MVP 제외(아키텍처 §4·§7·§12) — 결정이 이미 있으므로 이 문서의 결정 항목이 아니다.
5. DDL 001의 평문 CREATE ROLE 비밀번호 줄은 "제거는 사용자가 요청할 때"로 결정되어 있다(아키텍처 §3). 러너는 이 줄을 건너뛸 뿐 파일을 고치지 않는다.

---

## PD-22 (WO-001 제기). TC-DB-04 기대값과 DDL 불일치: crop_cycle_id 형식 CHECK·핵심 속성 불변 장치 없음

- **[사실]** `test_cases.csv` TC-DB-04(IT)는 "crop_cycle_id 형식 위반은 거부, 핵심 속성 변경은 새 crop_cycle_id 발급 경로만 허용"을 DB 케이스로 정의한다. 그런데 `database/ddl/001_create_tables.sql` 431~455행의 `crop_cycle.crop_cycle_id`는 `TEXT PRIMARY KEY`이고(주석: "애플리케이션에서 생성, 불변"), 형식 CHECK도 불변 트리거도 없다. 001·004~019 전체에 CREATE TRIGGER/FUNCTION이 0건이다(실측: 임시 스키마의 pg_trigger·pg_proc 0건).
- **영향**: WO-001의 TC-DB-04 테스트는 케이스 원문대로 작성되어 실패한다(잘못된 id가 INSERT되고, season_year 변경 UPDATE가 허용됨). 케이스·테스트를 약화하지 않았다.
- **선택지**: (1) 케이스를 앱 규칙 검증(서비스 계층 단위·통합 테스트)으로 옮기고 DB 케이스는 PK·UNIQUE만 확인(케이스 수정 = 사용자·planner 결정) (2) DDL에 형식 CHECK(`~ '^\d{4}-.+-\d{4}$'` 등)와 핵심 속성 불변 트리거를 추가하는 새 ADR·DDL 20(DDL 수정은 설계 결정 필요).
- **[권장]** 어느 쪽이든 결정은 사용자 몫이다. 구현 쪽 권장은 (2): ADR-0050이 "불변"을 명시했고 TC가 DB 층 보장을 기대한다.
- **막힌 WO**: WO-001 완료 조건(11건 전부 통과)·WO-019(W0 게이트). W1 이후 crop_cycle 구현(WO-201)은 앱 규칙으로 진행 가능하나 (1)/(2) 확정 전에는 DB 보장에 기대지 않는다.

### WO-001 참고 사항(결정 항목 아님)
- DDL 001의 `farm_app_user` GRANT는 모든 테이블에 DELETE를 준다(1367행). TC-DB-06은 "DELETE 권한 없음 또는 앱 코드에 DELETE 경로 없음"이라 임시 스키마에서는 DELETE를 `idempotency_key`에만 주는 더 엄격한 권한을 쓴다(`app.db.devschema.grant_app_user`). 운영 public의 DELETE 부여(ADR-0019 관점)는 Gate 5에서 검토 필요.
- TC-DB-01 원문은 76개(001+004~018)이며 DDL 19를 포함한 빌드는 77개다. 테스트는 두 빌드를 모두 검증한다.

---

## PD-23 (WO-001 TC-DB-04 후속, ADR-0159 결정 1 이행 중 제기). crop_cycle_id 구성요소(필지코드·품종코드)에 하이픈 허용 여부

- **[사실]** ADR-0159 결정 1은 "6개 구성요소를 하이픈으로 구분"하되, 각 코드에 하이픈이 들어갈 수 있는지를 DDL 20 작성 시 기존 정의로 확인하라고 했다. 확인 결과:
  - `field.field_code`(001 337행): `TEXT NOT NULL`, UNIQUE(farm_business_id, field_code). 형식 CHECK 없음. ADR-0049는 "짧은 코드(예: A01)"라고만 하고 서버 자동 채번(FR-FIELD-05)의 문자 규칙은 어느 ADR·DDL에도 없다. 사용자 입력이 아니라 서버 채번이므로 앱 구현에 달려 있다.
  - `crop_variety.variety_code`(001 396행): `TEXT NOT NULL`, 형식 CHECK 없음, 시드 없음(018은 crop_master 5종만 시드, 품종 시드 0건). 마스터 관리자가 자유 입력한다(FR-MASTER-02). TC 예시는 `SINDONGJIN`.
  - `crop_master.crop_code`: 시드 5종(RICE, ONION, GARLIC, SWEETPOTATO, PEPPER)은 하이픈 없음. 단 컬럼 CHECK는 없어 신규 작물 코드는 자유.
  - `crop_cycle.cultivation_type`: 4종(TRANSPLANT_GENERAL/TRANSPLANT_ECO/DIRECT_DRY/DIRECT_WET)은 밑줄만 사용, 하이픈 없음. 컬럼 CHECK는 없음(코드 마스터 관리 FR-MASTER-10).
  - 즉 하이픈을 금지하는 규칙도 허용하는 규칙도 없다. 하이픈이 섞이면 정규식으로 구성요소를 되짚을 수 없어, 하이픈 허용 여부에 따라 형식 CHECK의 모양이 달라진다. 임의로 정하지 않고 정지했다.
- **영향**: DDL 20(`020_draft_adr0159_crop_cycle_id.sql`)을 작성하지 못했다. TC-DB-04는 계속 FAIL. WO-001 완료 조건 미충족 유지.
- **선택지**:
  1. 하이픈 금지. 형식 `^[0-9]{4}-[^-]+-[^-]+-[^-]+-[^-]+-[0-9]{4}$`. 구성요소 코드가 하이픈을 갖지 못하도록 `field.field_code`·`crop_variety.variety_code`·`crop_master.crop_code`에도 CHECK(`!~ '-'`)를 DDL 20에 함께 넣는다(ADR-0159에 없는 추가 제약이므로 ADR-0159 보완 필요). 기존 행이 있으면 위반 보고. 형식이 가장 엄격하고 id에서 구성요소를 복원할 수 있다.
  2. 하이픈 허용. 형식 `^[0-9]{4}-.+-[0-9]{4}$`(연도·순번 4자리와 구분자만 검사). 구성요소 CHECK 추가 없음. 단순하지만 "{필지}-{작물}-{품종}-{재배방식}" 구조 위반(예: `2026-x-0001`)을 DB가 잡지 못한다.
  3. 하이픈 허용 + 구성 일치 검증. 정규식은 2와 같고, INSERT 트리거가 id가 해당 행의 연도·field_code·crop_code·variety_code·cultivation_type·cycle_seq로 합성한 값과 같은지 검증한다. 가장 강하지만 트리거가 field·crop_master·crop_variety를 조회하고, 구성요소 코드가 사후 변경되지 않는다는 전제(필지코드는 변경 불가 FR-FIELD-05, 품종·작물 코드는 규정 없음)가 필요하다. 범위가 ADR-0159를 넘는다.
- **[권장]** 1. 이유: ADR-0159가 "하이픈으로 구분 6개 구성요소·연도 4자리·순번 4자리"를 이미 정했고, 구성요소 코드가 하이픈을 안 쓰는 것이 현재 시드·예시와 일치하며, 서버 채번(필지코드)·마스터 입력(품종코드)의 문자 규칙이 아직 없어서 지금 막는 편이 운영 데이터가 생긴 뒤 막는 것보다 싸다. 선택 시 필지코드 채번 규칙과 마스터 입력 검증도 하이픈 금지로 맞춘다(FR-FIELD-05, FR-MASTER-02는 PRD·API 변경이 아니라 구현 규칙으로 처리 가능한지 planner 확인).
- **막힌 WO**: WO-001(TC-DB-04), WO-019.
- **다른 충돌 사전 고지(결정 항목 아님, 같은 DDL 20 작업에서 해결)**: ① 내가 작성한 TC-DB-07 테스트가 "스키마에 트리거·함수 0개"를 단언한다(감사로그 자동 삭제 루틴이 없음을 보이려던 과한 단언). 케이스 원문(감사로그 보관)은 트리거 전체 금지가 아니므로 DDL 20의 불변 트리거와 충돌한다. DDL 20 확정 후 이 단언을 "audit_log·access_log를 삭제하는 함수·트리거·룰 없음"으로 좁히되 케이스 원문은 바꾸지 않는다. ② TC-DB-01 테스트의 파일 범위 단언(001, 004~019)을 020 포함으로 갱신한다(케이스의 76개 기대는 001+004~018 빌드라 불변).

---

## PD-24 (WO-003 제기). TC-FR-AUTH-13-06 기대값이 로그인의 정의와 모순 + 인증 응답 형식 보완

- **[사실 1: TC-FR-AUTH-13-06(IT, PERM)]** 케이스는 "허용 역할 -, 거부 역할 FO·FM·FW·SM·AM·CO·SA(7역할 전부)가 POST /auth/login 호출 시 403 PERMISSION_DENIED"를 기대한다. API 명세 Core v1.26 §14는 `/auth/login`의 Permission을 "(비로그인)"으로 정하고, TC-FR-AUTH-13-01·09는 같은 역할 사용자의 로그인 성공(200)을 기대한다. 따라서 -06은 -01·09·API 명세와 동시에 만족할 수 없다(PERM 템플릿이 비로그인 엔드포인트에 기계적으로 적용된 것으로 보인다). 코드·케이스를 맞추지 않고, 케이스 원문 그대로의 테스트 7건을 작성해 FAIL로 둔다(`test_login_denied_for_every_role_literal_case_text`).
- **선택지**: (1) -06을 폐기·재정의(예: 비활성 계정·잠금 등 "로그인 불가" 조건의 AUTH_INVALID/423 기대로 교체 또는 N/A 처리). (2) 로그인에도 역할 제한을 두는 새 결정(권장하지 않음: ADR-0020/FR-AUTH-13의 인증·인가 분리 위반). **[권장]** (1). 케이스 변경은 planner/qa 권한.
- **[사실 2: 인증 응답 보완, 결정 필요 없음이면 확인만]** 구현 중 명세에 없어 가정한 값(변경 시 한 곳 수정): 로그인·갱신 응답 본문 `{access_token, refresh_token, token_type:"Bearer", expires_in:900}`; 로그아웃은 본문 `refresh_token`으로 해당 계보를 폐기하고 `204`(Bearer 불요, 모르는 토큰도 204); 갱신에서 알 수 없는/만료/폐기된 refresh 토큰은 `401 AUTH_REQUIRED`, 이미 사용된 토큰만 `401 REFRESH_REUSED`; `refresh_token` 해시는 SHA-256 소문자 hex.
- **[사실 3: ADR-0081 #3 ↔ API 명세·DDL 문구]** ADR-0081 #3은 재사용 감지 시 "같은 사용자의 모든 리프레시 토큰"을 폐기, API 명세 §14·DDL 001 주석은 "같은 계보(family) 전체"다. WO-003 지시와 명세를 따라 계보 전체로 구현했다(다른 기기 세션은 유지). ADR 문구 정정 또는 확인 필요.
- **[사실 4: 요청 제한 저장소]** ADR-0081 #6에 저장소 지정이 없어 프로세스 내 메모리(슬라이딩 윈도우)로 구현했다. 다중 프로세스 배포 시에는 공유 저장소가 필요하다(아키텍처 배포 구성은 api 1개 서비스). 프록시 뒤 IP(X-Forwarded-For) 처리 규칙도 ADR에 없어 소켓 상대 IP만 쓴다.
- **막힌 WO**: WO-003 완료 조건(8건 중 -06 미통과), WO-019.

---

## PD-25 (WO-007 제기, 자동 승인: 권장안). 파일 업로드·제공 구현 중 설계 공백(보수적 기본값으로 진행)

- **1. HEIC 저장 형식**: 명세는 "jpeg·png·heic 허용"만 있고 저장 형식이 없다. 브라우저가 HEIC를 표시하지 못하므로 업로드 시 **JPEG로 변환해 저장**(확장자 jpg, 품질 90)한다. 원본 HEIC는 보관하지 않는다. [권장] 유지. 원본 보관이 필요하면 별도 결정.
- **2. 415 형식 판정**: 신고된 Content-Type·파일명은 믿지 않고 바이트(디코드 결과)로 판정한다. 손상·잘림 파일도 415. 10MB 초과는 디코드 전에 413(413이 415보다 우선).
- **3. 오류 코드**: 413/415에 해당하는 error_code가 명세 0.5.2에 없다. 새 코드를 만들지 않고 기존 `HTTP_ERROR`에 상태 413/415를 실어 표준 본문으로 응답한다. [권장] 명세에 `PAYLOAD_TOO_LARGE`/`UNSUPPORTED_MEDIA_TYPE` 코드명을 정할지는 설계 담당 후속.
- **4. observation_photo 취소 컬럼 없음**: ADR-0057 DDL 3의 취소 열이 `work_log_photo`·`evidence_photo`에만 있고 `observation_photo`(생육·병해충 사진)에는 `cancelled_at`이 없다. 따라서 "취소 사진 404"는 현재 두 테이블에만 적용되며, `/files`는 행에 `cancelled_at`이 있으면 404로 처리하는 방식이라 DDL에 열이 추가되면 코드 수정 없이 적용된다. 관찰 사진 취소가 필요한지는 W4(WO-401·402)에서 확인 필요(DDL 21 후보).
- **5. 상위 기록 권한 검사**: ADR·명세는 "연결 레코드의 조회 권한·데이터 범위"만 정한다. 구현은 등록형(`register_file_owner_check(table, fn)`, `fn(conn, user_id, photo_row) -> bool`)이고, **검사기가 등록되지 않은 테이블의 파일은 제공하지 않는다(403, fail closed)**. 상위 도메인 WO(WO-210 작업일지, WO-401/402 생육·병해충, WO-404/408 재해·폐기)가 자기 검사기를 등록해야 한다. 거부는 403, 존재하지 않음·취소는 404이며, 취소 여부 확인이 권한 검사보다 먼저다(취소 사진은 존재 여부를 노출하지 않음).
- **6. 저장 위치**: `UPLOAD_ROOT`(없으면 저장소 밖이 아닌 `<repo>/data/uploads`, git 제외). 상대 키 `yyyy/mm/<uuid>.<ext>`, 연·월은 Asia/Seoul 기준. 외부 객체 저장소 연동 없음(PD-12).
- **7. worker 작업 시각**: `idempotency_key_sweep` 03:30만 등록(아키텍처 §6). `invitation_expiry_sweep` 03:00은 문서에 있으나 이 WO 범위 밖이라 예약 이름만 둔다. `overdue_plan_alert`·`notification_dispatch`는 주기가 문서에 없어 후속 WO가 정한다. 작업 함수 계약은 `func(conn)`이며 WO-006의 `app.core.idempotency.sweep(conn)`이 이 시그니처라고 가정했다(WO-006 확정 시 확인).


---

## PD-26 (WO-003b 제기, 자동 승인: 권장안). GET /auth/me — 설계 공백 3건

- **1. CONSULTANT(READ_ONLY)의 ACCOUNT_CREATE**: 시드(DDL 18)·Permission 매핑표 v1.12는 CONSULTANT에게 `ACCOUNT_CREATE`(동작 CREATE)를 부여하지만, 권한 판정(`core.permissions.evaluate`)은 READ_ONLY 역할의 VIEW 외 동작을 거부한다. `/auth/me`의 permissions는 서버 판정과 같게 **READ_ONLY 역할은 VIEW 동작 코드만** 낸다(UI가 서버가 거부할 버튼을 보이지 않도록). 결과적으로 CONSULTANT의 permissions는 시드보다 `ACCOUNT_CREATE` 1개 적다. ACCOUNT_CREATE는 비로그인 가입 흐름용 코드("역할 제한 없음", SCR-ACCOUNT-01)라 소속 내 권한으로는 의미가 없다. [권장] 현행 유지; 시드 수정 없음(운영 적용분). 다르게 하려면 설계 담당이 ACCOUNT_CREATE를 역할 부여 대상에서 빼거나 READ_ONLY 예외를 ADR로 정한다.
- **2. user.status 값**: 명세는 `status`를 정의하지 않고 `app_user`에도 상태 컬럼이 없다(`is_active`만). 인증을 통과한 호출자는 항상 활성이므로 `"ACTIVE"` 고정값을 낸다(비활성은 401). 잠금(`locked_until`)은 로그인 단계에서만 쓰이므로 반영하지 않는다. [권장] 현행 유지; 값 집합이 필요하면 후속 ADR.
- **3. 한 농가에 역할이 둘 이상인 경우**: 응답 항목 스키마의 `role_code`가 단수라 **(농가, 역할)당 항목 1개**로 내고 합치지 않는다(권한 합집합 금지, ADR-0031). 정렬은 농가명, 농가 ID, 역할 코드. `data_scope`는 역할의 `role_data_scope` 값(역할당 1개). [권장] 현행 유지.


---

## PD-27 (WO-007b 제기, 자동 승인: 권장안). SYS_ADMIN 전역 권한 코드 집합의 근거와 남은 공백

- **1. 전역 코드 집합(코드에 명시)**: `NAV_MENU_MANAGE`, `OTP_PROVIDER_MANAGE`, `AUTH_ROLE_GRANT`(GET /role-permissions·/role-data-scopes), `ACCOUNT_UNLOCK`. 근거: DDL 18의 SYS_ADMIN 부여와 API 명세 Core v1.26(§14.2 메뉴·OTP 사업자·역할 매핑 조회·잠금 해제가 농가 소유가 아닌 전사 자원). 소속 없는 SYS_ADMIN은 농가를 지정하지 않은 호출에서만 통과하고, 농가를 지정하면 계정 범위(소속)를 그대로 요구한다. [권장] 유지.
- **2. 계정 전역 보기(GET /farm-businesses, GET /users)**: ADR-0163은 "영농경영계정 전역 보기"를 전역 자원으로 적었으나, `GET /farm-businesses`의 Permission은 `ACCOUNT_MANAGE`(SYS_ADMIN에게 시드 부여 없음, FARM_OWNER·ACCOUNT_MANAGER만)이고 `GET /users`는 "역할로 게이트, 별도 Permission 코드 없음"이다. 부여되지 않은 코드를 전역 집합에 넣으면 시드와 어긋나므로 이번 WO는 넣지 않았다(코드는 시드를 따른다는 ADR-0163 §1). 해당 엔드포인트 WO(W1 계정)에서 (a) SYS_ADMIN에 `ACCOUNT_MANAGE`를 부여하는 DDL 시드 변경(설계 담당) 또는 (b) `GET /users`·`GET /farm-businesses`에 역할 직접 게이트를 쓸지 정해야 한다. [권장] (b) `primary_role_code` 게이트(`GET /users`는 명세가 이미 그렇게 정의).
- **3. 남은 SYS_ADMIN 부여 코드의 소속 요구 유지**: CLOSE_PERIOD_REOPEN, ACCOUNT_PASSWORD_RESET(같은 농가 구성원 대상), CODE_MASTER_MANAGE/VIEW, DATA_SOURCE_MANAGE/VIEW, ACCOUNT_CREATE. 마스터 코드·데이터 출처는 농가 비종속 성격이지만 ADR-0163 §1의 열거에 없어 보수적으로 소속 필수를 유지했다. 해당 WO(W1 마스터)에서 필요하면 전역 집합에 추가(결정 필요). [권장] 마스터 코드·데이터 출처 4개는 W1에서 전역으로 확정.
- **4. `primary_role_code`는 표시용**(ADR-0007, DDL 001 주석)이지만 ADR-0163 §1에 따라 전역 자원 판정에 쓴다. 이 컬럼이 가입·초대 흐름에서 SYS_ADMIN으로 설정될 수 없어야 한다(가입 API가 요청 본문의 역할을 받지 않음을 W1 WO-103·계정 WO에서 테스트). 현재 코드에는 이 컬럼을 쓰는 곳이 없다.


---

## PD-28 (W1 계획 중 제기, 자동 승인: 권장안). OTP 발급 이력 테이블 `phone_otp` 부재 → ADR-0164(DDL 21) 초안

- **[사실]** ADR-0093은 OTP 규칙(6자리·3분·재발송 1분 간격·일 5회·실패 5회 무효화)을 정했지만, DDL 009 120~125행의 `phone_otp`는 "발송 사업자 확정 후 추가"로 주석 처리되어 있고 이후 DDL(010~019)에도 없다(grep 확인). FR-AUTH-27 구현(WO-103)에 저장 위치가 없다.
- **선택지**: (1) DDL 21에 `phone_otp`(+가입 소비 표시 `verified_at`·`consumed_at`) 추가 — 초안 `ADR-0164_draft.md`. (2) 프로세스 메모리에 OTP 보관(다중 프로세스·재시작에 취약, 재발송 한도 일 5회 판정 불가). (3) FR-AUTH-27을 MVP에서 제외(PRD 변경).
- **자동 승인(권장안)**: (1). 메인 세션은 ADR-0164를 DECISIONS.md에 Accepted로 등록하고 `database/ddl/021_draft_adr0164.sql`을 임시 스키마에서 검증해야 한다. **WO-103은 이것이 없으면 시작하지 않는다**(STATE: blocked).
- **영향**: WO-103, TC-DB 건수 기대값(업무 테이블 +1).

## PD-29 (W1 계획 중 제기, 자동 승인: 권장안). 문자열 키 엔터티 감사 — `audit_log.entity_ref` (ADR-0164에 포함)

- **[사실]** `audit_log.entity_id`는 `UUID NOT NULL`이라 문자열 기본키 `crop_cycle.crop_cycle_id`의 정정·취소를 기록할 수 없다(RESULT-WO-005, `core/README.md`). W1 대상 엔터티는 모두 UUID 키라 영향 없음. W2 WO-201(작형) 전에 필요.
- **자동 승인(권장안)**: ADR-0164 결정 2(`entity_ref TEXT`, `num_nonnulls(entity_id, entity_ref)=1`). W2 WO-201 발행 전 완료.

## PD-30 (W1 계획 중 제기, 자동 승인: 권장안). 필지코드 서버 채번 규칙

- **[사실]** FR-FIELD-05는 "농장 내 유일한 짧은 필지코드"만 정했고 문자 규칙은 ADR-0049의 예시 `A01`뿐이다. ADR-0159(DDL 20)는 하이픈을 금지한다.
- **자동 승인(권장안)**: 영문 대문자 1자 + 숫자 2자리(`A01`~`Z99`)를 농가 내 순차 채번, 하이픈 금지, 생성 후 변경 불가. 한계(26×99개 초과 시 오류 422)는 RESULT에 가정으로 기록. WO-107에 반영.

## PD-31 (W1 계획 중 제기, 자동 승인: 권장안). 계정 전역 조회(`GET /farm-businesses`, `GET /users`) 판정 — PD-27 #2의 구체화

- **[사실]** SYS_ADMIN에게 `ACCOUNT_MANAGE`는 시드 부여가 없고, `GET /users`는 별도 Permission 코드가 없다(역할로 게이트). 전역 집합에 부여되지 않은 코드를 넣으면 시드와 어긋난다.
- **자동 승인(권장안)**: 새 Permission 코드를 만들지 않고, 두 엔드포인트는 `app_user.primary_role_code='SYS_ADMIN'`(활성) 판정으로 전역 접근을 허용한다(`GET /farm-businesses`는 일반 사용자에게 자기 소속만). 판정 코드는 각 WO(103·104) 모듈 안에 둔다. 공용화가 필요하면 변경 요청.
- **영향**: WO-103, WO-104.

## PD-32 (W1 계획 중 제기, 자동 승인: 권장안). 화면 소유 분할과 확장 지점

- 계정 화면군(SCR-ACCOUNT-01·03·04·05·06, SCR-AUTHROLE-01, SCR-MASTER-05)은 FR 29건에 걸리므로 WO-111(로그인·가입·사용자 관리·OTP 사업자·역할 조회), WO-112(계정·구성원·역할·검증·전환 = SCR-ACCOUNT-01), WO-117(초대 = -03/-04)로 소유를 나눴다. 동의(WO-115)는 SCR-ACCOUNT-01의 탭이므로 WO-112가 `features/*/account-tabs.ts` 자동 수집 확장 지점을 만들고 WO-115가 그것만 사용한다(WO-115 선행에 WO-112 추가). 설계서가 역할 부여 UI를 SCR-AUTHROLE-01에 두면 WO-111/112 중복이 생기므로 WO-112가 RESULT로 보고하고 WO-111 완료 후 조정한다.
- PD-10(자동 승인 기록: 미연결 화면 구현 보류)에 따라 `SCR-ACCOUNT-04-M` 별도 구현은 W1에서 하지 않는다(PC·모바일 겸용 SCR-ACCOUNT-04로 처리).

---

## PD-103b (WO-103b 제기, 자동 승인: 권장안). 비밀번호 변경 강제 구현 중 남은 설계 공백

- **1. `access_log` 동작 코드 부재**: ADR-0165 결정 2는 비밀번호 변경을 `access_log`에도 남기라고 하나 `access_log.action_code` CHECK(DDL 001·009)에 해당 값이 없다. 구현은 `audit_log`(`PASSWORD_CHANGE`)만 남겼다. [권장] DDL 23 후보로 `PASSWORD_CHANGED`를 CHECK에 추가하거나, 감사 로그만으로 충분하다고 ADR-0165에 명시.
- **2. 현재 비밀번호 오답 처리**: 명세에 없어 로그인과 같은 잠금 규칙(연속 5회 실패 → 15분 423 `ACCOUNT_LOCKED`)을 적용했고 오답은 400 `VALIDATION_FAILED`(field `current_password`)로 응답한다. 새 비밀번호가 현재와 같으면 400(field `new_password`). [권장] 유지.
- **3. 변경 성공 시 모든 Refresh Token 폐기(현재 세션 포함)**: 클라이언트는 204 후 다시 로그인해야 한다(ADR-0165 결정 2 문구 그대로). [권장] 유지, FE(WO-111)는 변경 후 재로그인 화면으로 이동.
- **4. 로그인·refresh 응답의 `must_change_password`**: 로그인뿐 아니라 refresh 응답에도 같은 필드를 싣는다. 임시 비밀번호 사용자의 access token은 `/auth/me`·`/auth/password/change` 외 모든 `current_user` 의존 라우트에서 403 `PASSWORD_CHANGE_REQUIRED`(예외는 `current_user_password_exempt` 두 곳뿐). `/auth/logout`·`/auth/refresh`는 access token을 쓰지 않아 영향 없음. [권장] 유지.
- **5. 가입·재설정 공통 오류 코드**: `CONFLICT`(409)·`UNPROCESSABLE`(422)·`PASSWORD_CHANGE_REQUIRED`(403)를 `core/errors.py`의 별도 표 `ACCOUNT_ERROR_STATUS`로 등록(스펙 8코드 표 불변). OTP 확인 실패(400)·사업자 종료된 행 수정(409 `INVALID_STATE_TRANSITION`)은 기존 코드 유지. [권장] 유지, 명세 0.5.2 표에 3코드 추가는 설계 담당 후속.

## PD-104 (WO-104 제기, 자동 승인: WO-105에서 확정). 사용자↔자격검증 행 연결 열 부재 (FR-AUTH-14)
- **[사실]** `farm_business_verification`에는 요청자·대상 사용자 열이 없다(DDL 001: verification_id, farm_business_id, verification_type, external_id_value_masked, verification_status, verified_by, verified_at, created_at). `GET /users/{id}/external-id`가 "대상 사용자의 식별정보"를 돌려주려면 사용자와 검증 행의 연결이 필요하고, FR-AUTH-08의 "요청자 본인 승인 금지"도 요청자 열이 있어야 판정된다.
- **WO-104 처리(보수적)**: 호출자가 ACCOUNT_VERIFY를 가진 계정 중 대상이 활성 구성원인 계정의 검증 행(마스킹)을 반환(공유 계정 해석). 조회마다 `audit_log` `EXTERNAL_ID_VIEW`.
- **결정 필요(WO-105 확정)**: 요청자 열(예: `requested_by`)을 DDL로 추가할지(설계 담당 DDL 22 후보) 또는 `audit_log`의 요청 기록으로 요청자를 판정할지. [권장] audit_log(`CREATE` 행의 `performed_by`)로 요청자를 판정하고 DDL은 건드리지 않는다.

## PD-106 (WO-106 제기, 자동 승인: 가정 승인, 일부 보류). 사용자 초대 구현 중 가정과 남은 공백
- **승인된 가정**: 초대 가능 역할 5종(FARM_MANAGER·FIELD_WORKER·SALES_MANAGER·ACCOUNT_MANAGER·CONSULTANT; SYS_ADMIN·FARM_OWNER 제외), 같은 농가·같은 번호 PENDING 중복은 409 `CONFLICT`, 회수는 발송자 본인(ACCOUNT_INVITE)·사유 필수·저장 상태 PENDING/EXPIRED, 응답·audit는 마스킹 번호, sweep(`invitation_expiry_sweep` 매일 03:00)은 audit 미기록.
- **보류(구현 안 함, 결정 필요)**: (1) FARM_OWNER가 타인(ACCOUNT_MANAGER)이 보낸 초대를 회수 — ADR-0054 표는 "발송 권한 보유자"라 설계 확인 필요. (2) SYS_ADMIN 감독 조회(SCR-ACCOUNT-04 PC) — ACCOUNT_INVITE가 SYS_ADMIN에 시드 부여되지 않음. (3) 받은 사람 초대 목록 API(SCR-ACCOUNT-04-M) — 명세에 없음, PD-10에 따라 보류.
- **케이스 정정(qa)**: TC-FR-AUTH-11-05·11-06은 ADR-0071(reason 선택)에 맞춰 정정(정정안 승인).

## PD-117 (WO-117 제기, 자동 승인: 가정 승인). 사용자 초대 화면(SCR-ACCOUNT-03/04) 구현 중 설계 공백
- **1. 수락 진입점과 쉘 밖 라우트**: 받은 초대 목록·단건 조회 API가 없어(PD-106 #3) 수락은 초대 링크 `/invitations/:invitationId`(로그인 필요)로만 진입한다. 초대받는 사람은 소속이 없는 경우가 대부분이고 쉘은 소속 없음이면 "소속된 농가가 없습니다"만 보이므로 이 화면은 **쉘 밖 단독 카드**(헤더 없음, 명세 일치)로 만들었다. 링크 전달 방법(알림·문자 발송)은 설계에 없어, 발송자의 상세 패널에 **초대 링크를 표시**해 전달하게 했다(명세에 없는 표시 항목, 최소 가정). 수락 전에는 계정명·역할을 알 수 없어(조회 API 없음) 카드가 일반 안내만 보이고, 수락 응답 후에 계정명·역할을 알려준다. [권장] 받은 초대 조회 API(`GET /invitations/mine` 또는 `GET /invitations/{id}`)와 알림 연결을 설계에 추가.
- **2. 사이드바 진입점**: `nav_menu` 시드(DDL 12/17/18)에 SCR-ACCOUNT-03 행("관리 > 사용자·권한 > 초대")이 없다. 화면은 `meta.screenPrefix='SCR-ACCOUNT-03'`만 선언했으므로 메뉴 관리 화면에서 해당 `screen_prefix`의 행을 추가하면 노출된다(데이터 주도, ADR-0144). [권장] 설계 담당이 시드 행(`permission_code='ACCOUNT_INVITE'`) 추가를 DDL 후속으로 결정.
- **3. SYS_ADMIN 감독 화면(PC SCR-ACCOUNT-04)**: 화면은 구현(읽기 전용, 필터 2종)했으나 서버는 SYS_ADMIN의 `GET /farm-businesses/{id}/invitations`를 403으로 막는다(PD-106 #2, 실백엔드로 확인). 화면은 403을 "조회할 권한이 없습니다…"로 안내한다. 또한 소속 없는 SYS_ADMIN은 쉘이 "소속 없음"만 보여 이 화면에 닿지 못한다(쉘 동결). 사이드바에도 등록하지 않았다(역할 게이트 화면에 `permission_code`가 없어 전 역할에 노출될 위험). [권장] SYS_ADMIN 전체 조회 엔드포인트 확정 + 소속 없는 SYS_ADMIN의 쉘 처리 결정.
- **4. NoMembershipNotice에서 초대 수락으로의 안내**: 쉘 파일(동결)이라 변경하지 않았다. 명세(SCR-ACCOUNT-05 이동 흐름)는 "초대 대기 목록(SCR-ACCOUNT-04)" 링크를 두라고 하지만 받은 초대 목록 API가 없어 링크할 곳이 없다.
- **5. 초대 취소 버튼 조건**: 명세는 "대기 상태", 서버는 PENDING/EXPIRED 모두 허용. 명세대로 PENDING만 활성, 그 외는 비활성+사유. 발송자가 아니면(예: FARM_OWNER가 회계담당자의 초대) 비활성+사유(PD-106 #1 서버 규칙을 UI에 반영).
- **6. 비밀번호 변경 강제 403**: `PASSWORD_CHANGE_REQUIRED`는 `/auth/password/change`로 이동시키는 연결 지점만 만들었다(WO-111이 화면을 만들면 그대로 동작, 현재 라우트가 없으면 router 경고만 남음).


## PD-111 (WO-111 제기, 자동 승인: 가정 승인). 로그인·가입·사용자 계정·역할 조회·OTP 사업자 화면 구현 중 설계 공백

- **1. 본인 OTP 비밀번호 재설정 엔드포인트 없음(명세 필요)**: ADR-0169 #1은 "다른 농가에도 소속된 대상의 재설정은 본인 OTP 흐름(FR-AUTH-27)만 가능"이라 하나 `POST /auth/otp/send·verify`는 가입 전용이고 `signup_token`을 받는 비밀번호 재설정 API(ADR-0169 #2 "비밀번호 재설정(본인) 요청")는 명세·백엔드에 없다. 프런트는 만들지 않았고(요청대로), 임시 비밀번호 발급이 거부된 경우의 안내문에 "본인 OTP 재설정"을 약속하지 않는다. [권장] 설계 담당이 `POST /auth/password/reset`(phone_number, signup_token, new_password) 계약과 화면(로그인의 "비밀번호를 잊으셨나요")을 명세에 추가. FR-AUTH-28은 "사용자가 본인 비밀번호를 스스로 재설정하지 않도록"이라 FR 문장과의 관계도 함께 정리 필요.
- **2. 비밀번호 변경 화면에 화면 ID 없음**: ADR-0165는 API만 정의하고 화면설계명세서 Core v1.33에 해당 화면이 없다. 로그인 카드와 같은 구성(현재 비밀번호·새 비밀번호, 확인 입력 없음)으로 쉘 밖 `/password-change`를 만들었다. [권장] 명세서에 화면 ID(예: SCR-COMMON-02) 추가.
- **3. SCR-ACCOUNT-06의 변경 작업**: 명세는 이 화면을 "조회전용"이라 하고 임시 비밀번호·잠금 해제 API를 SCR-ACCOUNT-01로 매핑했으나(§API↔화면), WO-111은 SYS_ADMIN의 임시 비밀번호 발급(대표자 대상)·잠금 해제를 SCR-ACCOUNT-06 상세 패널에 두라고 지시했다. 그대로 구현했다(SYS_ADMIN 전용, 서버가 최종 판단). 농가 대표자가 구성원에게 발급하는 화면은 SCR-ACCOUNT-01(WO-112)이며 같은 확인·1회 표시 패턴을 쓰면 된다. [권장] 명세서 SCR-ACCOUNT-06을 "조회 + 임시 비밀번호 발급·잠금 해제"로 개정하거나 두 동작의 위치를 한 곳으로 확정.
- **4. SCR-ACCOUNT-06 상세 패널의 소속 계정·역할**: 명세는 "선택한 사용자의 소속 영농경영계정·역할 확인(읽기전용)"이나 `GET /users` 응답에는 소속·역할이 없다("별도 상세 API 불필요"와 모순). 화면은 응답에 있는 항목(사용자ID·이름·마스킹 전화·인증·상태·잠금·가입일)만 표시하고 소속·역할은 보이지 않는다. [권장] 응답에 `memberships[]`를 추가하거나 명세에서 해당 문구 삭제.
- **5. nav_menu 시드에 SCR-ACCOUNT-06 행 없음**: 명세의 진입점은 "관리 > 사용자·권한 > 사용자 계정"이나 DDL 12/17/18 시드(26개)에 행이 없다. 화면은 `meta.screenPrefix='SCR-ACCOUNT-06'`을 선언했고 SCR-AUTHROLE-01(사용자·권한)에서 SYS_ADMIN에게 "사용자 계정 조회" 링크를 둔다. [권장] DDL 시드에 행 추가(설계 담당) 또는 메뉴 관리에서 등록.
- **6. SYS_ADMIN 전역 접속 시 소속이 없으면 화면 전체가 "소속된 농가가 없습니다"**: `/auth/me`의 memberships에는 농가 소속 항목만 있어, 농가 소속이 전혀 없는 SYS_ADMIN은 쉘이 안내문만 보이고 SCR-MASTER-05·SCR-ACCOUNT-06 등 전역 화면에 들어갈 수 없다(W0 SCR-MENU-01과 같은 제약). 화면 가드는 memberships의 역할/권한 코드를 본다. [권장] `/auth/me`에 전역 권한(예: `global_permissions[]`) 또는 `user.primary_role_code`를 추가하고 쉘이 이를 소속과 별개로 처리(공유 파일 변경 요청 참조).
- **7. 가입 화면 사용자 ID "포커스 아웃 시 중복 확인"**: 화면 명세(A-22)와 케이스 TC-FR-AUTH-26-09 본문은 포커스 아웃 중복 조회를 요구하나 ADR-0169 #6은 사전 중복 확인 API를 만들지 않고 가입 시점 409로 안내한다고 정했다. 프런트는 ADR을 따랐다(포커스 아웃에서는 형식만 검사). 케이스·명세 정정은 qa/설계 담당(RESULT-WO-111 충돌 ID 참조).
- **8. 소속 없음 안내 문구 확정**: 명세는 화면(A-16)만 지정하고 문구가 없어 다음으로 확정(제목 "소속된 농가가 없습니다" 유지): ① 이 계정은 아직 어느 농가에도 소속되어 있지 않아 사용할 수 있는 화면이 없습니다. ② 농가 대표자에게 초대를 받았다면, 받은 초대 링크를 열어 초대를 수락해 주세요. 초대는 발송 후 6일 동안 유효합니다. ③ 초대를 받지 못했다면 농가 대표자(농장주)에게 초대를 요청해 주세요. 직접 농가를 개설해야 한다면 시스템 관리자에게 문의해 주세요. 링크는 두지 않았다: 쉘이 소속 없음일 때 모든 화면을 이 안내로 대체하고 받은 초대 목록 API가 없다(PD-106 #3, PD-10).
- **9. 가입 화면 문구·타이머(명세에 없는 값, 잠정)**: OTP 3분 타이머 표시 "남은 시간 m:ss"; 재발송 버튼 "인증번호 다시 받기 (N초 후)"(1분); 만료 "인증번호가 만료되었습니다. 인증번호를 다시 받아 주세요"; 5회 실패(서버는 모든 실패를 같은 400으로 응답하므로 클라이언트가 400 응답을 5회 세어 안내) "인증번호를 5회 잘못 입력해 인증번호가 무효가 되었습니다…"; 확인 후 유효시간은 서버 `signup_window_seconds`(30분)로 카운트하며 지나면 다시 인증; 오프라인 "인터넷 연결 후 다시 시도해 주세요"(명세 A-24). 인증번호 입력란은 항상 표시하되 발송 전에는 비활성.
- **10. 역할/권한 조회 화면의 한글 명칭**: 역할명(시스템관리자·농장주·농장관리자·현장작업자·판매담당자·회계담당자·컨설턴트)은 다른 계정 화면과 같은 표기를 쓰고, 데이터 범위 설명(농가 전체 등)은 ADR-0041의 의미를 풀어 쓴 잠정 문구다. 권한 코드는 `GET /role-permissions`가 코드 문자열만 주므로 {도메인}_{동작} 분해·한글 설명 없이 코드 그대로 표시한다.
- **11. 역할 부여·회수**: SCR-AUTHROLE-01의 Primary Action(역할 부여)·상세 패널의 역할 회수는 MASTER_PLAN §WO-112 소유(PD-32)라 이 WO에서는 읽기 전용 부분(역할별 권한 코드·데이터 범위 5종)만 구현했다. 구성원·역할 목록 API가 있어야 부여·회수 대상을 고를 수 있다.

## PD-112c (WO-111b·WO-112c 제기, 자동 승인: 가정 승인). 셸 전역 접근·구성원/검증 목록 연동 중 설계 공백

- **1. ACCOUNT_MANAGER는 구성원·역할 목록을 볼 수 없다(설계 공백)**: 서버의 `GET /farm-businesses/{id}/members` 권한은 시드에 `ACCOUNT_VIEW`가 없어 `AUTH_ROLE_GRANT`(FARM_OWNER·SYS_ADMIN)다. 화면은 "구성원·역할" 탭을 AUTH_ROLE_GRANT 보유자에게만 보이고(TC-FR-AUTH-01-08 유지), ACCOUNT_MANAGE만 가진 역할(회계담당자)에게는 계정 정보 탭에 "구성원·역할 목록은 역할 부여 권한(농장주)이 있는 사용자만 볼 수 있습니다" 안내를 둔다. [권장] 목록 조회 전용 코드(예: ACCOUNT_VIEW) 신설 여부를 설계 담당이 결정(Permission 매핑표·시드 변경이라 구현자 임의 불가).
- **2. 소속 없는 SYS_ADMIN의 구성원 읽기는 읽기 전용**: 구성원 목록 GET만 platform_admin_read로 허용되고 역할 부여·회수는 계정 소속이 필요하다(ADR-0163). 화면은 소속 없는 계정에서 부여 폼을 숨기고 회수를 비활성+사유로 둔다.
- **3. SYS_ADMIN 승인 대기 화면 위치**: 별도 화면 ID가 없어 SCR-ACCOUNT-01의 계정 목록 위 "승인 대기(시스템 관리자)" 섹션으로 구현했다(`GET /verifications?status=PENDING`, SELF_DECLARATION만). 별도 화면이 필요하면 명세에 ID 추가 필요.
- **4. 대표자 이양 대상은 아직 로그인 ID 직접 입력**: 구성원 목록을 쓰면 "활성 FARM_OWNER 중 선택"으로 바꿀 수 있으나 이번 WO는 역할 부여 대상 선택까지만 바꿨다(대표자 이양은 ACCOUNT_MANAGE 흐름이며 목록은 AUTH_ROLE_GRANT 필요). 후속.
- **5. 검증 내역의 "조회 이력" 안내 제거**: 목록 API는 조회 감사를 남기지 않는다(WO-112b). 식별정보 원문 조회(`external-id`)는 이 화면에서 더 이상 호출하지 않으므로 TC-FR-AUTH-14-03/14-04의 "조회 이력" 문구 부분은 화면이 아니라 서버 기록으로만 검증된다(케이스 문구 정정은 qa).
- **6. 소속 없는 SYS_ADMIN의 농가 종속 화면**: "농가를 선택해야 하는 화면입니다" 안내(forbidden)로 막는다(ADR-0163). SYS_ADMIN의 `ACCOUNT_PASSWORD_RESET`은 global_permissions에 없으나 ADR-0171 #2에 따라 소속과 무관하게 UI에서 허용 표시(서버가 판정).


---

## PD-33 (W2 계획 중 제기, 자동 승인: 권장안). 모듈 간 의존 규칙 — 공개 서비스 함수만

- **[사실]** W1에서는 "다른 WO 모듈 import 금지"였으나, W2는 선행 모듈의 기능을 호출해야 한다(WO-202→201 작형 조회, WO-203→202 계획 전이, WO-209→205·207·208 투입 취소 연쇄).
- **자동 승인(권장안)**: 선행 WO가 만든 모듈의 **공개 서비스 함수**(모듈 `__init__.py`의 `__all__`)만 import한다. 라우터·repo·내부 모듈 import 금지, 선행이 아닌 모듈 import 금지, 순환 금지. 공개해야 할 함수는 각 WO 본문에 명시했다(WO-201·202·203·205·207·208).

## PD-34 (W2 계획 중 제기, 자동 승인: 권장안). DDL 25 / ADR-0173 — 알림 재시도 열·중복 방지, 동기화 유일 제약, 인덱스

- **[사실]** 아키텍처 §6의 알림 재시도(1분·5분·15분)·지연 계획 알림 중복 방지 유일 제약, ADR-0018 동기화 멱등 키를 받쳐 줄 열·제약·인덱스가 DDL 001~024에 없다(`notification_log`에 시도 횟수·다음 시도 열 없음, 유일 제약 없음, `work_log`에 동기화 키 유일 제약 없음). 상세는 `ADR-0173_draft.md`.
- **자동 승인(권장안)**: DDL 25 추가(임시 스키마 검증, 운영 적용은 Gate 5). **WO-211은 이것이 없으면 시작하지 않는다**(STATE: blocked). WO-204·206 등은 DDL 없이도 진행 가능(앱 수준 보호).

## PD-35 (W2 계획 중 제기, 자동 승인: 권장안). 화면 소유 분할·공유 파일 예외·모바일 라우트 규약

- SCR-HOME-M-01은 FR-PLAN-04·WORK-01·PLAN-06 FE 케이스에 걸려 있어 **WO-222가 소유**(`features/home/` 예외), WO-223·227은 이 화면을 수정하지 않는다. 모바일 라우트 규약: 작업일지 빠른입력 `/m/work/new`(`?plan_id=`), 충돌 확인 `/m/work/conflicts`(WO-223 소유, WO-222는 링크만).
- WO-221은 W1 필지 화면의 작형 목록 어댑터(`features/field/api.ts`·`types.ts`)를 모의→실제 응답 형태로 맞추는 한정 예외를 가진다. WO-201은 `core/cancel.py`(UUID|str 키 확장)를, WO-211은 `worker/` 작업 등록을 한정 예외로 가진다.

## PD-36 (W2 계획 중 제기, 자동 승인: 권장안). 푸시 구독 UI 부재(SCR-NOTIF-M-02 보류)의 한계

- **[사실]** PD-10 자동 승인에 따라 `SCR-NOTIF-M-02`(푸시 설정)는 구현 보류다. 백엔드는 구독 API·알림 큐를 구현(WO-211)하지만, 사용자가 푸시 권한을 허용·구독할 화면이 없어 **실사용 푸시 알림은 동작하지 않는다**. 알림함(SCR-NOTIF-01) 조회는 동작한다.
- **자동 승인(권장안)**: W2에서는 구독 UI를 만들지 않고 한계로 기록한다. 설계 담당이 `SCR-NOTIF-M-02`를 FR-PLAN-06(및 FR-RISK-04)에 매핑하는 후속 결정이 있으면 W3 이후 별도 WO로 구현한다. FR-PLAN-06의 FE 케이스 중 구독 UI를 요구하는 것이 있으면 WO-227이 정지·보고한다(skip 금지) — **그 경우 FR-PLAN-06은 W2에서 Done이 못 되고 보류 목록에 올라간다.**

## PD-37 (W2 계획 중 제기, 자동 승인: 권장안). 라우트 린터 허용 목록과 `World.ids` 등록 책임

- **[사실]** 푸시 구독 해제 `DELETE /me/push-subscriptions*`는 "업무 기록 DELETE 금지"의 명시 예외(ADR-0019, 명세 §0)다. `tests/qa` 라우트 린터·`World.ids` 해석기는 qa 소유다.
- **자동 승인(권장안)**: 백엔드 WO는 `tests/qa/`를 수정하지 않고 RESULT에 "공유 파일 변경 요청"(허용 목록)과 "World.ids 해석기 목록"을 적는다. qa가 WO-216에서 등록한다.

## PD-227 (WO-227 구현 중 제기, 자동 승인: 권장안). PD-10 보류 해제 — SCR-NOTIF-M-02 를 FR-PLAN-06 의 UI 로 연결
- **[사실]** 사용자가 2026-11-19 자동 승인 정책에 따라 PD-10(SCR-NOTIF-M-02 보류)을 해제했다. WO-227 이 SCR-NOTIF-01·SCR-NOTIF-M-02 를 구현했다(PD-36 의 "푸시 구독 UI 부재" 한계는 해소, 실기기 푸시는 수동 점검표 `docs/orchestration/ops_checks/push_manual_checklist.md`).
- **자동 승인(보수적 기본값, 명세 공백 채움)**: ① 라우트 `/notifications`(SCR-NOTIF-01, 사이드바 '알림'), `/m/notifications/settings`(SCR-NOTIF-M-02, 알림함의 "알림 설정" 링크로 진입; 하단 탭은 W3 모바일 셸). 둘 다 권한 코드 없음(본인 것만). ② "알림 열기" 대상: 계획 알림은 계획 관리 권한자 → SCR-PLAN-01, 그 외 WORK_PLAN_VIEW 보유자(현장작업자) → SCR-HOME-M-01, 권한 없음 → 비활성+사유, 시장위험(Extended) → 비활성+"Extended 단계에서 활성화". ③ 일괄 "모두 읽음"은 API 가 없어 읽지 않은 항목마다 PATCH .../read 를 보낸다. ④ 유형·기간 필터는 서버 질의가 없어 가져온 최대 200건에 클라이언트에서 적용. ⑤ 시각 필드는 명세의 created_at 이 아니라 API 의 occurred_at 사용(명세-API 필드명 불일치, qa 가 명세 정정 요청 검토).
