# RESULT-WO-001 — DB 실적용 검증·마이그레이션 러너·테스트 DB 픽스처

## ① 요약
**부분 완료 — 완료 조건 FAIL 1건(TC-DB-04).** TC-DB 11건 중 10건 통과, 1건(TC-DB-04) 실패: 케이스 기대값("crop_cycle_id 형식 위반 거부, 핵심 속성 변경 거부")을 DDL이 제공하지 않는다. 케이스·테스트를 약화하지 않았고 DDL도 고치지 않았다. PENDING_DECISIONS.md에 PD-22로 올렸다. 자기 보고이며 qa 독립 검증 전이다.

| 완료 조건 | 결과 | 근거 |
|---|---|---|
| `pytest tests/backend/db` TC-DB-01~11 전부 통과(skip 0) | **FAIL** | 최종 38건 중 37 통과·1 실패(TC-DB-04), skip 0. TC-DB 11건 중 10건 통과 |
| 임시 스키마에서 001+004~019 적용·재적용·시드 검증, public 불변 | PASS | 17개 파일 오류 0 적용, 재적용·시드 통과, public 시작=종료(아래 ③ 표) |
| 종료 후 `test_*` 고아 스키마 0 | PASS | `python -m app.db.sweep` → `orphan test_* schemas: 0` |
| RESULT에 순서·테이블 수·시드·롤백/재적용 증거·버전·건너뛴 줄·grep·GRANT 실측 | PASS | 아래 ③·⑤ |
| `trace_check.py` 가 TC-DB를 정의된 ID로 인식, 미정의 ID 경고 없음 | PASS | `rows=164 ... junit_testcases=11, defects found: 0` (TC-DB 11개 키 인식, 경고 없음) |

## ② 변경 파일 (수정 가능 경로 밖 변경 1건: 요청 허용 파일 `PENDING_DECISIONS.md` 항목 추가, 아래 ⑥)
- 신규 `backend/app/db/`: `__init__.py`, `conn.py`(접속·이름 가드·DEV_SCHEMA 옵션), `migrate.py`(DDL 파일 러너), `introspect.py`(스키마 덤프·행 수), `snapshot.py`(public 건수), `sweep.py`(고아 정리), `devschema.py`(개발 스키마·GRANT)
- 신규 `tests/backend/conftest.py`, `tests/backend/db/conftest.py`, `tests/backend/db/test_db_schema_cases.py`(TC-DB 11건), `tests/backend/db/test_db_runner_tooling.py`(러너·가드·GRANT 등 보조 15건), `tests/backend/factories/__init__.py`·`db_rows.py`(카탈로그 기반 행 팩토리)
- 신규 생성물(gitignore 대상 `reports/`): `junit-db.xml`(최종), `first-run-db-before-runner.xml`(최초 실행), `public_snapshot.json`(건수만)
- 수정 `docs/orchestration/PENDING_DECISIONS.md`(PD-22 추가), `docs/orchestration/wo/WO-001.md`(진행 로그)
- `database/ddl/**`·PRD·API·matrix·test_cases·DECISIONS 수정 0건. 비밀·접속 문자열 값 기록 0건.

## ③ 실행 명령과 결과

### 최초 실행 (러너 없음, 테스트 먼저)
`python -m pytest tests/backend/db -p no:cacheprovider --junitxml=reports/junit-db-initial.xml` → **23 errors, 0 passed**(`app.db` 없음; 파일명은 이후 `reports/first-run-db-before-runner.xml`로 변경해 trace_check 가 최신 리포트와 섞지 않게 함).

### 최종 실행
`python -m pytest tests/backend/db -p no:cacheprovider --junitxml=reports/junit-db.xml` → **38 tests: 37 passed, 1 failed, 0 skipped** (18.4 s). 실패 = `test_crop_cycle_id_format_and_immutability[TC-DB-04-IT]` 하나.
중간 수정 이력(실패는 실패대로): ① 러너의 public 지문 비교가 `pg_get_constraintdef` 출력의 `public.` 접두사 차이(search_path 의존)로 001을 거짓 거부 → 비교 시 접두사 제거로 수정(public 데이터·구조는 변하지 않았음을 확인). ② TC-DB-10 테스트의 비용 코드 기대 건수 오류(자체 오류): 비용 분류는 대분류 6 + 상세 14 + 장비 하위 5(ADR-0053) = 25행이라 케이스 문구 "상세 14개 정확히 하나의 대분류"는 14행 모두 대분류 부모 1개로 검증하도록 정정(케이스 기대값 변경 아님). ③ 팩토리가 `app_user.user_id` 정규식 CHECK 값을 못 만들어 훅 추가(테스트 보조 코드).

### 적용 파일 순서 (임시 스키마, 파일 단위 단일 트랜잭션, 오류 0)
`001_create_tables.sql`, `004_addendum_adr0060.sql`, `005_addendum_adr0066_0067.sql`, `006_addendum_adr0072_0073.sql`, `007_draft_adr0076_0078.sql`, `008_draft_adr0080.sql`, `009_draft_adr0081_0087.sql`, `010_migration_app_user_pk.sql`, `011_draft_adr0104_0106_0108_0110.sql`, `012_draft_adr0144_navmenu.sql`, `013_draft_adr0147_0148_worklog_actual.sql`, `014_draft_adr0150_photo_channel.sql`, `015_draft_adr0153_diff_hooks.sql`, `016_draft_adr0154_consent_hooks.sql`, `017_draft_adr0156_gap_fill.sql`, `018_seed_adr0156_master_data.sql`, `019_draft_adr0157_idempotency.sql` (17개; 002·003 번호 파일은 없음)

### DB 환경
- `SELECT version()` → `PostgreSQL 15.18, compiled by Visual C++ build 1944, 64-bit`
- PostGIS 3.4.2 (`postgis_full_version`: GEOS 3.12.1), uuid-ossp 1.1 (둘 다 public에 설치, 읽기 카탈로그 조회)

### 실측값
- 임시 스키마 업무 테이블 수(`schema_migrations` 제외): **001+004~018 = 76**, **+019 = 77**(`idempotency_key` 1개 추가). farm_db public의 77은 DDL 18까지 76개 업무 테이블 + `spatial_ref_sys`(PostGIS)이므로 임시 스키마 76과 일치하고, 019 포함 77과 숫자만 같다(구성이 다름).
- DDL 18 시드 건수(임시 스키마 실측, ADR-0156 기대값과 일치): code_category 12, code_detail 106, crop_master 5, work_code 28(생육단계 연결 24·NULL 4), permission 71, role_permission 189, role_data_scope 7, nav_menu 하위 26(전체 33).
- `idempotency_key`: 유일 제약 `uq_idempotency_key`, 메서드 CHECK(DELETE 거부), `chk_idempotency_done`(199·600 거부), `expires_at - created_at = 48시간` — TC-DB-11 통과.

### 롤백·재적용 증거
- 파일 단위 롤백: 고의로 깨뜨린 사본(`CREATE TABLE`+`ALTER 정상`+`ALTER 없는 테이블`)을 적용 → 오류로 중단, 앞 문장의 테이블·컬럼·이력 행 모두 남지 않음(`test_failing_file_rolls_back_whole_file`, 통과).
- 스키마 DROP→재생성→재적용: 구조 덤프(컬럼·제약·인덱스·주석)와 행 수가 동일(`test_drop_recreate_reapply_gives_identical_schema`, 통과).
- 이미 적용된 스키마에 재실행: 기본(SHA-256 이력)은 17개 전부 `skipped`. 009~016을 강제 재적용한 결과: 009·014 = 변경 없이 성공, 010·011·012·013·015·016 = 오류로 중단되어 롤백. 재적용 후 스키마 덤프와 행 수가 불변(TC-DB-08 통과).

### 러너 처리 내역
- 001에서 건너뛴 줄 27개(줄 번호): 67, 68(CREATE ROLE 2), 70~74(CREATE DATABASE), 76(`\connect`), 78, 79(GRANT), 81(`CREATE SCHEMA IF NOT EXISTS public`), 82~86(GRANT), 88~90(CREATE EXTENSION 3), 1366~1370(GRANT·ALTER DEFAULT PRIVILEGES), 1372~1374(GRANT). 원본 파일은 수정하지 않았다.
- 004~019의 `public.`·GRANT·CREATE EXTENSION·CREATE ROLE·ALTER DEFAULT PRIVILEGES·`\connect` grep 결과: **0건**(러너가 001 외 파일에서 이런 줄을 발견하면 거부하도록 되어 있고 거부되지 않았다). 009의 `information_schema` 조회는 `current_schema()`를 쓰므로 search_path 방식으로 해결된다. BEGIN/COMMIT: 최상위 `BEGIN;`·`COMMIT;` 줄을 제거하고 러너가 파일 단위 트랜잭션을 연다(이중 BEGIN 없음; 004~008과 001은 원래 트랜잭션이 없어 러너 트랜잭션으로 원자화).
- 안전장치: 파일마다 public 카탈로그 지문(컬럼·제약·인덱스)을 적용 전후로 비교해 바뀌면 롤백·정지.

### `farm_app_user` GRANT 실측
관리 계정(`farm_db_admin`)이 자기가 만든 임시 스키마에서 `GRANT USAGE ON SCHEMA`·`GRANT SELECT,INSERT,UPDATE ON ALL TABLES`·`GRANT DELETE ON idempotency_key`·시퀀스 USAGE,SELECT를 `farm_app_user`에게 줄 수 있음을 실측(정지 조건 아님). `farm_app_user`(DATABASE_URL, `search_path=<임시>,public`)로 접속해 임시 스키마 테이블 SELECT/INSERT/UPDATE 성공, DELETE는 `InsufficientPrivilege`, CREATE TABLE 거부 확인(`test_app_account_grants_on_temp_schema_only`, 통과). public에는 접속·쓰기 없음. `python -m app.db.devschema create/drop` 실행·정리 확인.

### farm_db public 불변 (WO-001의 유일한 public 접근: 테이블 목록·행 수 집계)
시작 스냅샷 = 종료 스냅샷(`reports/public_snapshot.json` `equal: true`, 마지막에 CLI로도 재확인 `SAME`). 테이블 수 **77 → 77**.

| 테이블 | 행 수(시작=종료) |
|---|---|
| code_category | 12 |
| code_detail | 106 |
| crop_master | 5 |
| nav_menu | 33 |
| permission | 71 |
| role_data_scope | 7 |
| role_permission | 189 |
| spatial_ref_sys | 8500 |
| work_code | 28 |
| 나머지 68개 테이블 | 0 |

종료 후 `test_*` 고아 스키마 0개. 러너가 public 이름 `public`·잘못된 이름(`test_1234567`, `test_ABCDEF12` 등 9종)을 모두 거부함을 테스트로 확인(CLI 종료 코드 2).

## ④ TC 통과표
| TC-ID | 결과 | 비고 |
|---|---|---|
| TC-DB-01(IT) | PASS | 001+004~018 = 76, +019 = 77, 적용 이력 17개 파일 순서 일치 |
| TC-DB-02(IT) | PASS | sales_log.approval_status·crop_cycle.status CHECK, FK 위반 거부 |
| TC-DB-03(IT) | PASS | 13개 테이블 각각 INSERT/UPDATE에서 `chk_<table>_cancel_reason` 거부 |
| TC-DB-04(IT) | **FAIL** | DDL에 형식 CHECK·불변 장치 없음 → ⑤ 참고(PD-22) |
| TC-DB-05(IT) | PASS | scope_type 기본 FARM, FARM+scope_ref_id 거부, 부여/철회 별도 행; "기존 행 UPDATE 금지"는 케이스가 앱 규칙이라 코드 스캔(consent_log UPDATE/DELETE 0건)으로 확인 |
| TC-DB-06(IT) | PASS | 임시 스키마에서 `farm_app_user`의 DELETE 권한은 `idempotency_key`만; 앱 코드에 DELETE 경로 없음 |
| TC-DB-07(IT) | PASS | 스키마에 트리거·함수·룰 0, pg_cron 없음, 코드에 audit/access log 삭제 0건 |
| TC-DB-08(IT) | PASS | ③ 롤백·재적용 증거 |
| TC-DB-09(IT) | PASS | drainage_type CHECK, field_plot 활성 코드 유일·면적 0·사유 없는 취소 거부, 취소 코드 재사용 허용, OTP 활성 2행 거부 |
| TC-DB-10(IT) | PASS | 시드 건수·무결성(비용 25행 구조 포함) |
| TC-DB-11(IT) | PASS | 유일·CHECK·경로 다르면 허용·만료 48시간 |

통과 10, 실패 1(TC-DB-04), 미실행 0.

## ⑤ 설계 공백·불일치
1. **TC-DB-04 ↔ DDL (PD-22)**: 케이스는 DB 층에서 crop_cycle_id 형식 위반 거부와 핵심 속성 변경 거부를 기대하나, `001_create_tables.sql` 431~455행에는 `TEXT PRIMARY KEY`와 UNIQUE(season_year, field_id, crop_id, variety_id, cultivation_type, cycle_seq)만 있다(주석 "애플리케이션에서 생성, 불변"). 001·004~019에 트리거·함수가 없다. 실패 증거: 형식 위반 id가 INSERT되고 `UPDATE crop_cycle SET season_year`가 허용됨. 케이스 수정이나 DDL 수정이 필요하며 둘 다 이 WO의 권한 밖이다. 선택지·권장은 PENDING_DECISIONS.md PD-22.
2. 참고: 001 1367행이 모든 테이블에 DELETE를 부여한다(운영 public). TC-DB-06 원문은 "권한 없음 또는 앱 코드에 경로 없음"이라 통과하지만, ADR-0019 관점의 운영 권한 정리는 Gate 5 검토 대상. 개발 스키마는 더 엄격히(DELETE는 idempotency_key만) 부여했다 — 이후 WO가 다른 테이블 DELETE를 필요로 하면 보고해야 한다.
3. 테스트 전략 §4(76개)와 ADR-0157 §3의 범위(019까지) 표기 차이: 테스트는 둘 다 검증한다.
4. 사소: pytest 실패 출력에 접속 객체의 dsn(비밀번호는 `xxx`로 마스킹됨, 호스트·사용자·스키마명)이 나타날 수 있다. 값은 파일에 기록되지 않지만 JUnit 실패 메시지에는 들어갈 수 있다.

## ⑥ 공유 파일 변경 요청 / 다음 WO 메모
- 변경 요청: PENDING_DECISIONS.md에 PD-22 항목을 추가했다(번호는 메인 세션이 조정 가능). STATE.md §7·§4 갱신은 메인 세션 몫.
- WO-002 메모: `backend/app/db/conn.py`의 `app_search_path_options()`가 `DEV_SCHEMA` 없으면 `DevSchemaMissing`을 던진다(public 폴백 없음) — 앱 엔진이 `connect_args={"options": ...}`로 사용. `backend/app/__init__.py`는 만들지 않았다(네임스페이스 패키지로 동작, WO-002가 스캐폴딩 시 생성). 실행 위치는 `backend/`(`python -m app.db.*`)이고 pytest는 저장소 루트에서 `tests/backend/conftest.py`가 `backend/`를 sys.path에 추가한다.
- 고정 의존: `psycopg2`, `SQLAlchemy`(URL 파싱만) — 둘 다 requirements.txt에 있음.
- 병렬 WO: 각자 `schema_factory`를 쓰면 독립 스키마를 갖는다. `app.db.sweep --drop`은 다른 세션의 스키마도 지우므로 병렬 실행 중에는 쓰지 말 것(기본은 목록만).
- 임시 스키마 하나 빌드에 약 3~4초(001+004~019).
- 개발 서버용 스키마는 필요 시 `python -m app.db.devschema create`(이름 출력, `.env`의 `DEV_SCHEMA`에 수동 기록). 지금은 만들어 두지 않았다.

## ⑦ Evidence
커밋 없음(PD-05: 웨이브 종료 시 메인 세션이 커밋·해시 기재). JUnit: `reports/junit-db.xml`(gitignore 대상; 증거 보존 방식은 qa/메인 세션 판단).

## ⑧ 남은 일
- PD-22 결정 후 TC-DB-04 통과 처리(DDL 20 추가 시 러너가 그대로 적용하며 `ddl_files()`가 번호순으로 읽음; 케이스를 앱 규칙으로 이관한다면 test_cases.csv 변경은 planner/qa 권한).
- 위 결정 전까지 WO-001은 "완료 조건 미충족"이며, W0 직렬 사슬(WO-002~)을 시작할지는 메인 세션 판단(WO-002는 DB 러너·픽스처를 이미 사용할 수 있고 TC-DB-04와 무관함).

## 추가 절: TC-DB-04 처리, ADR-0159 (2026-11-19)

**상태: 정지(차단). DDL 20을 작성하지 않았다. 사용자 결정 필요(PD-23).**

### 한 일
- 읽은 것: CLAUDE.md, 이 RESULT·WO-001, ADR-0159·ADR-0049·ADR-0050 본문, `001` crop_cycle(431~455)·field(333~354)·crop_master(375~390)·crop_variety(393~406), `018` crop_master·work_code 시드, TC-DB-04 케이스 원문(`test_cases.csv` 1545행)과 `test_db_schema_cases.py`의 TC-DB-04 테스트.
- 지시 1의 사전 확인(하이픈 허용 여부)을 수행했다. 결과(근거 파일·행은 PD-23에 기록):
  - `field.field_code`: 자유 TEXT, CHECK 없음, 서버 채번 규칙의 문자 규정 없음(ADR-0049 "예: A01").
  - `crop_variety.variety_code`: 자유 TEXT, CHECK 없음, 시드 0건.
  - `crop_master.crop_code`: 시드 5종 하이픈 없음, CHECK 없음.
  - `cultivation_type`: 4종 모두 밑줄만, CHECK 없음.
  - 하이픈을 금지·허용하는 규칙이 어디에도 없어 형식 규칙을 정할 수 없다. 지시("모호하면 임의로 정하지 말고 PENDING에 올리고 멈춰라")에 따라 정지했다.
- `docs/orchestration/PENDING_DECISIONS.md`에 PD-23 추가(선택지 3개와 권장 1: 하이픈 금지 + 구성요소 CHECK).

### 하지 않은 것(사유: 위 정지)
- `database/ddl/020_draft_adr0159_crop_cycle_id.sql` 미작성, 러너·테스트·`backend/app/db/` 무변경, 임시 스키마 생성 0회, DB 접속 0회(public 포함). 따라서 TC-DB-01~11 재실행 없음. 직전 실행 결과(37/38 통과, TC-DB-04 FAIL, `reports/junit-db.xml`)가 그대로 최신이며 이 절에서 새 실행 결과를 주장하지 않는다. 고아 스키마 확인도 이번에는 DB를 열지 않았으므로 해당 없음.
- 운영 farm_db public: 접근 0건.

### 미리 파악한 후속 충돌(PD-23 말미에도 기록)
1. 내가 쓴 TC-DB-07 테스트가 "스키마에 트리거·함수 0개"를 단언해 DDL 20의 불변 트리거와 충돌한다. 케이스 원문은 감사로그 삭제 루틴 부재이므로 단언을 "audit_log·access_log를 지우는 함수·트리거·룰 없음"으로 좁혀야 한다(내 테스트의 과한 단언 교정이며 케이스 기대값 변경 아님; 결정 후 진행).
2. TC-DB-01 테스트의 적용 파일 범위 단언(001, 004~019)을 020 포함으로 갱신해야 한다. 업무 테이블 수(76/77)는 DDL 20이 테이블을 추가하지 않으므로 불변.
3. TC-DB-04 테스트의 정상 id(`2026-FLD001-RICE-KOSHI-TRANSPLANT_GENERAL-0001`)는 권장안(하이픈 금지)에서 통과한다. 팩토리가 만드는 기본 crop_cycle_id가 새 형식 CHECK를 만족해야 하므로(TC-DB-02·03 등 다른 케이스가 crop_cycle을 만든다) 결정 후 `factories/db_rows.py`의 id 생성을 형식에 맞게 조정해야 한다.

### 남은 일
- 사용자가 PD-23 선택지(1/2/3)를 결정하면 DDL 20 작성(BEGIN/COMMIT, 사전 검사로 위반 행 보고, 초안·미적용 표기) → 러너 포함 확인 → TC-DB-01~11 재실행 → 이 절 갱신.

### 갱신(2026-11-19, PD-23 확정 후 완료): 선택지 1(하이픈 금지 + 코드 컬럼 CHECK)로 DDL 20 작성·검증

**결과: TC-DB 11건 전부 통과(skip 0). 아래가 이 RESULT의 최신 결과이며 위 "정지" 서술과 ⑤-1(TC-DB-04 FAIL)을 대체한다.**

- 실행: `cd backend && python -m pytest ../tests/backend/db -p no:cacheprovider --junitxml=../reports/junit-db.xml` → **39 passed, 0 failed, 0 skipped**(22.9 s). 이전 38건 + DDL 20 사전 검사 테스트 1건. TC-DB-01~11 모두 PASS(TC-DB-03은 13개 테이블 파라미터 각각 PASS). JUnit: `reports/junit-db.xml`.
- 중간 실패(실패 그대로): 새 사전 검사 테스트가 첫 실행에서 실패했다. `pg_constraint`를 스키마 필터 없이 세어 같은 세션의 공유 스키마(020 적용됨) 것까지 센 테스트 오류(2 != 0)였다. 스키마 필터를 넣어 수정, DDL·코드 변경 아님.
- 적용 순서: 001, 004~019에 이어 `020_draft_adr0159_crop_cycle_id.sql`(18개 파일; 러너는 번호순 자동 포함, 러너 코드 변경 없음 — docstring의 범위 표기만 019→020). 020에서 건너뛴 줄·`public.`·GRANT·확장·역할 참조 0건(러너가 거부하지 않음).
- 업무 테이블 수: 001+004~018 = **76**, 001+004~020 = **77**(020은 테이블 추가 없음). 시드 건수(DDL 18) 불변, TC-DB-10 PASS.
- 재적용 안전성(TC-DB-08 PASS): 기본 재실행은 전부 skipped; 020 강제 재적용은 "제약 이미 존재" 오류로 파일 전체 롤백, 스키마 덤프·행 수 불변을 테스트로 확인.
- `python -m app.db.sweep` → `orphan test_* schemas: 0`. `scripts/trace_check.py` → defects 0, junit_testcases=11.
- 운영 farm_db public: 시작=종료 스냅샷 `equal: true`(`reports/public_snapshot.json`, 건수 집계만, 테이블 77·행 수 기존 표와 동일). DDL 20은 적용하지 않았다(Gate 5 별도 승인).

**형식 규칙**: `chk_crop_cycle_id_format` = `crop_cycle_id ~ '^[0-9]{4}-[^-]+-[^-]+-[^-]+-[^-]+-[0-9]{4}$'`. 하이픈 금지 CHECK 4개: `chk_field_code_no_hyphen`, `chk_crop_variety_code_no_hyphen`, `chk_crop_master_code_no_hyphen`, `chk_crop_cycle_cultivation_type_no_hyphen`(`NOT LIKE '%-%'`).
**트리거**: `trg_crop_cycle_identity_immutable` BEFORE UPDATE ROW, 함수 `fn_crop_cycle_identity_immutable()`. `crop_cycle_id, field_id, season_year, crop_id, variety_id, cultivation_type, cycle_seq` 중 하나라도 `IS DISTINCT FROM`이면 `integrity_constraint_violation`(SQLSTATE 23000)으로 거부하며 "새 crop_cycle_id로 신규 생성" 안내. status·면적·날짜·목표값 등은 허용, 같은 값으로의 UPDATE는 허용.
**사전 검사**: 020 앞부분 DO 블록이 위반 행(crop_cycle 형식·하이픈, field_code, variety_code, crop_code)을 id와 함께 나열해 예외로 중단(트랜잭션 롤백). 테스트로 검증(`test_ddl20_precheck_reports_violating_rows`). 임시 스키마는 0행.

**테스트 변경(케이스 원문·test_cases.csv 불변)**: TC-DB-01 파일 범위 단언을 004~020으로; TC-DB-07의 "트리거·함수 0개" 단언을 "audit_log·access_log 대상 트리거 없음, 두 로그를 지우는 함수 없음, 두 로그 대상 룰 없음, pg_cron 없음"으로 좁힘(내 과한 단언 교정); TC-DB-04에 잘못된 형식 7종 거부, 하이픈 코드 4종 거부, 핵심 속성 7개 UPDATE 거부, 정상 INSERT·비핵심 UPDATE·동일값 UPDATE 허용 추가; TC-DB-08에 020 강제 재적용 추가; 팩토리 `COLUMN_HOOKS`에 field_code·variety_code·crop_code·cultivation_type·crop_cycle_id 하이픈 없는 값 추가.

**부작용(알림)**: `crop_cycle.variety_id`의 FK(ON DELETE SET NULL) 동작도 UPDATE라 트리거가 막는다. 작형이 쓰는 품종의 물리 삭제가 거부되는 효과이며 ADR-0019 방향과 같다.

### 후속 사항(해당 WO 발행 시 반영 — 이번 WO 범위 밖)
1. **필지 채번(FR-FIELD-05)**: 서버가 만드는 `field_code`는 하이픈을 쓰면 안 된다(DB가 거부). 채번 규칙(예: `F01`)과 필지 등록 검증에 반영, 400 VALIDATION_FAILED 처리.
2. **품종 입력 검증(FR-MASTER-02)**: `variety_code`에 하이픈 금지 검증(및 `crop_code` 신규 작물 코드, FR-MASTER-10 재배방식 코드값). 앱 검증을 DB CHECK보다 먼저 두어 사용자에게 필드 오류로 안내한다.
3. **작형 생성(FR-CYCLE-08)**: 서버는 id를 위 정규식에 맞게 합성하고, 핵심 속성 변경 요청은 새 crop_cycle_id 발급 경로로만 처리한다(PATCH로 핵심 속성 변경 시 앱에서 먼저 4xx).
4. 운영 farm_db의 기존 `field`·`crop_variety` 행은 0행이라 사전 검사가 통과하지만(건수 집계상 0), Gate 5 적용 직전에 020 사전 검사를 다시 돌린다.
5. DECISIONS 갱신 요청 없음(ADR-0159 결정 1은 메인 세션이 이미 반영).

### 변경 파일(이 갱신분)
신규 `database/ddl/020_draft_adr0159_crop_cycle_id.sql`; 수정 `backend/app/db/migrate.py`·`devschema.py`(docstring 범위 표기만), `tests/backend/conftest.py`(docstring), `tests/backend/factories/db_rows.py`, `tests/backend/db/test_db_schema_cases.py`, `tests/backend/db/test_db_runner_tooling.py`, `docs/orchestration/results/RESULT-WO-001.md`, `docs/orchestration/wo/WO-001.md`. 기존 DDL·matrix·test_cases·PRD·API·DECISIONS 수정 0건, 커밋 없음.
