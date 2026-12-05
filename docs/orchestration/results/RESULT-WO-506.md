# RESULT-WO-506 — 매트릭스 전수 감사·최종 보고 (qa, 2026-12-04)

**첫 줄(릴리스 차단 후보): 신규 QA-D-105(Medium, 보안·공급망) — `pip-audit` 가 파이썬 의존성 7개 패키지에서 알려진 취약점 55건(pillow 42건 포함)을 보고했다. Gate 5 전에 의존성 갱신과 회귀가 필요하다.** 그 밖에 High Open 0, 삭제 금지·이중 처리·운영 `public` 변경·고아 스키마·비밀 기록 위반 0.

## ① 요약·PASS/FAIL
- **이 WO(감사): PASS** — 정지 조건에 해당하는 것이 없다(선행 WO 전부 PASS, 통과 수 감소 0, 이중 처리 0, 운영 `public` 불변, 고아 스키마 0, 사유 없는 skip/xfail 0, 비밀 값 기록 0).
- **Gate 4 릴리스 게이트 판정: 조건부 완료.** 근거(스크립트 집계): MVP 157 FR = **Done 153 + Done 후보(커밋 Evidence 만 대기) 3 + 보류 1**(FR-AUTH-05, 프런트 `@trace` 한 줄 부재 — QA-D-108). 케이스 1,758건 중 FR 케이스 1,727건 전부 통과(BE 1,333/1,333·FE 394/394), DB 12/12, NFR 19건 중 15 통과·4 사유 기록 skip(Gate 5/6 이월). `trace_check` 결함 0, `trace_render --check` 일치. 결함은 High Open 0 이지만 **보안 Medium Open 2건(QA-D-001 배포 구성 의존·QA-D-105 신규)** 이 남아 "보안 Medium 이상 Open 0" 기준을 채우지 못한다 → '조건부'. 조건은 최종 보고서 §1 에 있다.
- 수행한 것: 전체 최초 재실행(백엔드 단일 프로세스·ruff·mypy·vitest·typecheck·build·Playwright A~D·실백엔드 46세션) → 157 FR 감사표 → 케이스 카탈로그 정합 → DB 12·NFR 19 집계 → 결함 110개 분류 → 설계 후속·Gate 5·문서 갱신 목록 → 최종 보고서.

## ② 변경 파일 (수정 가능 경로 밖 0건)
- `docs/traceability/matrix.csv`(상태 열만, `trace_check --write` — 5행: FR-FIELD-04·COST-08·HARV-05 Blocked→Done(낡은 중간 JUnit 때문이던 Failing 해소), FR-AUTH-05·25 Test Passing), `docs/TRACEABILITY_MATRIX.md`·`docs/design/영농경영플랫폼_테스트케이스정의서_v1.0.md`(생성물, `trace_render.py`), `docs/traceability/test_cases.csv`(1행: `TC-NFR-21-01(SEC)` 범위 주석, 원문 보존 — QA-WO-506 부록 A)
- `docs/orchestration/DEFECTS.md`(끝에 추가만: QA-D-105~109, 상태 갱신 줄, 110개 분류표), `docs/orchestration/wo/WO-506.md`(진행 로그)
- `docs/orchestration/results/`: `RESULT-WO-506.md`, `QA-WO-506.md`, `FINAL-REPORT-GATE4.md`, `QA-WO-506-audit.py`, `QA-WO-506-catalog-check.py`, `QA-WO-506-defect-class.py`, `QA-WO-506-case-corrections.py`, `w5_final_audit.csv`, `w5_done_candidates.json`, `w5_done_candidates_out_of_mvp.json`
- `reports/`(git 추적 밖): 아래 JUnit·로그, `archive-selfreports/pre-WO-506/`(낡은 중간 JUnit 270개 이동, 삭제 아님, MANIFEST.txt), `pip-audit-WO-506.json`
- `docs/orchestration/ops_checks/nfr14_restore_rehearsal_result.json`: NFR-14 복구 리허설 테스트가 실행 때마다 다시 쓰는 결과 파일(이번 실행 값으로 갱신됨, 수정 가능 경로 안)
- 코드·DDL·ADR·명세·`CLAUDE.md`·`STATE.md` 수정 0, 커밋·푸시 0, 되돌리는 git 0. 실백엔드 드라이버(저장소 밖 스크래치 `q506/`)와 `pip-audit` 용 격리 venv(스크래치)만 저장소 밖에 만들었다.

## ③ 실행 명령과 **최초 실행** 결과
시작 전: 낡은 중간 JUnit 270개 이동 후 `trace_check` 는 junit 6건(= 비어 있음)이라 결함 0 이 의미 없다는 것을 확인했다. 부하(QA-D-104 와 같은 조건): msedge 67·webview2 24·chrome 14·node 5, CPU 10~37%, 여유 메모리 1.9~2.9GB — 사용자 브라우저는 건드리지 않았다. 단일 프로세스 실행 중 다른 에이전트·측정은 없었다(백엔드 실행 중에는 문서 읽기·정적 점검·`npm audit`·격리 venv `pip-audit`만 병행).

| # | 명령 | 최초 실행 결과 | JUnit·로그 |
|---|---|---|---|
| 1 | `python -m pytest tests/backend tests/qa tests/nfr/sec tests/nfr/ops -p no:cacheprovider --tb=short` | **7,513건: 7,506 통과 · 3 skip(NFR-13·15·16, 사유 문자열) · 4 strict xfail(QA-D-001·002·026·099) · 0 실패 · 0 오류** — 45분 37초(14:30→15:16), 재시도 0 | `reports/junit-be-WO-506.xml`(=`junit-first-WO-506-be.xml` 사본), `first-run-WO-506-be.log`. JUnit·로그에 `postgresql://`·`JWT_SECRET`·`DATABASE_URL=` 0건, 연결 소진·설정 오류 0 |
| 2 | `ruff check backend tests` | 39건 — **CI 명령 범위(`backend tests/backend tests/qa scripts/…`)는 2건**(`dashboard/service.py:7` E501, `xcut_audit/test_derived_columns.py:18` F401), 나머지 37건은 `tests/nfr` 기본 규칙 위반 | `first-run-WO-506-ruff.log` → **QA-D-106** |
| 3 | `cd backend && python -m mypy app` | 319 파일 0건 | `first-run-WO-506-mypy.log` |
| 4 | `cd frontend && npm test` | 85 파일 **1,042 통과** | `junit-first-WO-506-fe-unit.xml`(=`junit-fe-unit.xml`), `first-run-WO-506-fe-unit.log` |
| 5 | `npm run typecheck` | 앱 소스 `tsc` 0건 / **`tests/frontend` `tsc` 11건 실패**(rc 1) → **QA-D-106** | `first-run-WO-506-typecheck.log` |
| 6 | `npm run build` | 통과 | `first-run-WO-506-build.log` |
| 7 | `PW_PORT=5208 PW_WORKERS=3 npx playwright test e2e/<폴더>/…` 4묶음 A~D(경로 접두 필터라 **중복 0**, `--list` 합 3,706 = 전체 3,706·86 파일) | **A 856 통과 · B 825 통과+1 skip · C 969 통과+3 skip · D 1,036 통과+16 skip = 3,686 통과·20 skip·0 실패**, 타임아웃 없음(8.2·9.0·8.2·11.5분) | `junit-fe-e2e-WO-506-{A..D}.xml`(=`junit-first-WO-506-fe-e2e-*` 사본), `first-run-WO-506-fe-e2e-*.log`, 상태표 `.status`, 부하 `.load-start` |
| 8 | 실백엔드 E2E 46세션(스펙 파일별, 임시 스키마+uvicorn 8000, `q506/chain506.sh`) | **156 통과 · 3 실패**(낡은 스펙 2개 = QA-D-107) + 7세션이 시드 부족(드라이버 미스매치)으로 실패(아래) | `junit-fe-real-WO-506-*.xml`, `first-run-WO-506-real.status.first`, 로그 `first-run-WO-506-real-*.log` |
| 9 | `python scripts/trace_check.py --write` → `trace_render.py` → `--check` | 결함 0, matrix 5행 변경, MD 일치 | — |
| 10 | `python scripts/nfr_gate.py` | NFR 19건 중 **15 통과·4 미통과**(전부 사유 skip) | — |
| 11 | `python -m app.db.sweep` | 고아 스키마 0(시작·종료) | — |
| 12 | `npm audit --omit=dev` · `pip-audit -r backend/requirements.lock --no-deps`(스크래치 격리 venv) | 0건 · **7 패키지 55건** → **QA-D-105** | `reports/pip-audit-WO-506.json` |

- **Playwright 20 skip 의 사유**: login_smoke 모바일 전용 규칙 1(소스 `test.skip(..., 'mobile-only rule')`), `TC-NFR-WORK-01-01(UX)` 데스크톱·모바일 + 보조 LOCAL-WORK-01 데스크톱 건너뜀 3(소스 주석+`skip-reason` 어노테이션, 현장 5회 측정 필요), xcut_audit R4 8드라이버×2프로젝트 16(`'no closed-period path'`). Playwright JUnit 에는 사유 문자열이 없다(QA-D-109 보조) — 사유는 소스에 있다. 이 skip 들은 통과로 세지 않았다.
- **재시도 이력(정직 기록)**: 백엔드·vitest·typecheck·build·Playwright 는 **재시도 0**(최초=최종). 실백엔드 최초 실행의 실패 9세션과 재실행은 아래 표.
- **실백엔드 최초 실행 실패 9세션의 원인 분석**(첫 실행 결과는 보존, 재실행은 별도 표기)

| 세션(스펙) | 최초 | 원인(코드 결함/하네스/낡은 스펙) | 조치·재실행 |
|---|---|---|---|
| labor·material·equipment | 각 1 실패 | **하네스**: W2 게이트 전용 시드(`w233`: 표준일당·자재·장비 사용)가 필요한데 w329 드라이버로 실행 | 올바른 드라이버로 재실행 3·2·2 통과(`junit-fe-rerun-WO-506-*`) |
| work_log_admin | 1 실패 | **하네스**: WO-224 전용 시드('파종' 일지)가 필요한데 w329 사용. (w233 으로 1차 재실행도 같은 이유로 실패) | WO-224 드라이버로 3 통과 |
| profit | 1 실패+4 통과 | **하네스**: 폴더의 `profit_loss.real.ts` 가 전용 드라이버(WO-434) 시드를 요구 | `profit.real.ts` 4 통과, `profit_loss` 는 전용 세션 3 통과 |
| cycle_real | 2 실패 | **하네스**: WO-229 게이트 드라이버가 보존되지 않아 시드가 비어 있음 → 시드(필지 A01·면적 12,500㎡·신동진·작형 2·FW 배정 1)를 **재구성**(재구성 1차·2차는 면적 값이 맞지 않아 실패, 3차 5/5 통과; 시도 로그 `rerun-WO-506-real-cycle_real.attempt{1,2}.log`) | 5 통과(하네스 가정임을 QA-D-109 에 기록) |
| w1 account | 1 실패 | **하네스**: 스펙이 이후 `REP3` 시드(QA-D-032 수정)를 요구하는데 드라이버 사본에 없음 | REP3 시드 추가 후 5 통과 |
| **settlement** | 1 실패 | **낡은 스펙(제품 정상)**: `/approvals/pending` 을 FW 가 호출하면 스펙은 403 을 기대하나 서버는 200+빈 목록(QA-D-066 종결, BE 단언 통과) | **QA-D-107** — 테스트 소유 수정은 수정 가능 경로 밖, 실패는 그대로 둠 |
| **w1 master** | 2 실패 | **낡은 스펙(제품 정상)**: SCR-MASTER-04 가 WO-427 이후 `이용범위`·`확인일` 필수(화면이 오류 문구 표시) | **QA-D-107** |

  최종 실백엔드: 최초 156 통과 + 재실행 20 통과, 남은 실패 3(낡은 스펙 2개). W4 기준 71건 세션(growth·pest·disaster·quality·storage·sales_lot·alert·datasource·market_risk·menu·smoke 3·sales·home·notification)은 **WO-429 와 같은 71건 전부 통과**. 이 실백엔드 케이스는 TC-ID 를 쓰는 것이 menu·photo_retry(`TC-FR-WORK-10-20`) 뿐이고 둘 다 통과 → 매트릭스에 영향 없음.
- **기준선(WO-429) 대비**: 백엔드 7,150 → **7,506 통과**(감소 0) · vitest 1,033 → **1,042** · Playwright 고유 3,020 → **3,706 중 3,686 통과**(감소 0) · 실백엔드 W4 71 → 71 · ruff·mypy: 0 → ruff CI 범위 2건(**신규 린트 회귀 — QA-D-106**).
- **성능 NFR**: 재측정하지 않았다 — `git diff 94dbe84 0ccda47 -- backend database` 가 비어 있고(WO-438 이후 백엔드·DDL 변경 없음) WO-504 재측정(WO-438 반영 후)이 현재 코드와 같으므로 WO-504 결과를 인용한다(아래 §④).
- **운영 public 불변**: 메타데이터만 조회(행 데이터 미접근) — 전/후 기본 테이블 77개·스키마 `public`+`topology` 만, `pg_stat_user_tables` 의 삽입·수정·삭제 누적 카운터 전체 digest 동일(`6fb324ac6b5e29b1`, 합 489/13/10). 실행 중 임시 스키마 `test_*` 가 있었으나 종료 후 `sweep` 고아 0.

## ④ TC 통과표 (스크립트 집계: `QA-WO-506-catalog-check.py`, `QA-WO-506-audit.py`)
| 구분 | 정의 | 통과 | 그 밖 |
|---|---|---|---|
| BE(UT·IT) | 1,333 | 1,333 | 0 |
| FE(E2E) | 394 | 394 | 0 |
| DB(TC-DB-01~12) | 12 | 12 | 0 (DB-01 = 001+004~029 빌드 78 테이블, 임시 스키마) |
| NFR | 19 | 15 | 4 사유 skip |
| **합계** | **1,758** | **1,754** | skip 4(NFR) |
- 정의 안 된 TC-ID 로 실행된 테스트 0, 정의했는데 결과 없는 케이스(missing) 0, 사유 없는 skip/xfail 0(소스 기준), `NEW-*` 케이스 이름 0(JUnit 0건; 소스에는 옛→새 ID 매핑을 설명하는 docstring 7줄만 남음), 같은 TC-ID 가 여러 JUnit 에 있는 경우 24(PC·모바일 겹침·여러 폴더 중복, **상태가 서로 다른 것 0**).
- 카탈로그 행: **1,758**(WO-429 1,622 + W5 추가 136 — AUTH-25-95~228 보강 134 + AUTH-05 보강 2), 정정·재정의 행 330(Corrected 186·Redefined 144) + 이 WO 의 Annotated 1(`TC-NFR-21-01`). 원문은 각 QA 문서 부록(QA-WO-116·216·316·416·429·501·505)에 보존, 이 WO 의 1건은 QA-WO-506 부록 A. `gen_test_cases.py --force` 미사용.
- **NFR 19 게이트**(`python scripts/nfr_gate.py` 인용: `NFR cases=19 passing=15 not passing=4`)

| TC-ID | 결과 | 근거 | 통과하려면 필요한 것 |
|---|---|---|---|
| TC-NFR-04-01 읽기 p95 | 통과 | WO-504: 120 ms / 한도 2 s | (Gate 5/6 배포 환경 재측정) |
| TC-NFR-05-01 쓰기 | 통과 | 29 ms / 3 s | 〃 |
| TC-NFR-06-01 코드·기준정보 | 통과 | 12 ms / 1 s | 〃 |
| TC-NFR-07-01 대시보드 | 통과 | 262·291·258 ms / 3 s(WO-438 후 재측정, 이전 60,001 ms) | 〃 |
| TC-NFR-08-01 손익 | 통과 | 50 ms / 5 s | 〃 |
| TC-NFR-03-01 혼합 부하 20명 30분 | 통과 | 27,069건·오류 0%·누락 0, 클래스 p95 읽기 76·쓰기 37·코드 13·대시보드 125·손익 46 ms | 〃 |
| TC-NFR-09-01 업로드 10MiB | 통과 | 413/415, 7개 엔드포인트(케이스 400→413 정정, WO-505) | — |
| TC-NFR-19-01 Argon2id·토큰 | 통과 | 이번 최초 실행 통과 | — |
| TC-NFR-20-01 라우트 권한 | 통과 | 236 라우트 | — |
| TC-NFR-21-01 감사 | 통과(대상 4종+3) | '손익확정'은 API 에 행위 없음 → 범위 주석(QA-WO-506 부록 A) | PRD 문구 정리 또는 ADR(D-11) |
| TC-NFR-14-01 복구 | 통과(로컬 리허설 2.17초) | 소규모·단일 PC | 운영 환경 재리허설(G-05) |
| TC-NFR-17-01 감사·접속 로그 | 통과 | 삭제 SQL 0 | — |
| TC-NFR-WORK-02-01 오프라인 | 통과 | 10/10 | iOS·오프라인 새로고침은 수동(G-11) |
| TC-NFR-DATASRC-01-01 출처 상시 표시 | 통과 | API+화면 8/8 | — |
| TC-NFR-PEST-01-01 AI 면책·신뢰도 | 통과 | AiAdviceCard 단일 컴포넌트 | 실호출 점검은 Gate 5(G-08) |
| **TC-NFR-13-01 월 가용성 99.0%** | **skip** | 운영 모니터링 지표(보조 LOCAL-13: 재기동 3.2초) | 배포 환경·한 달 모니터링(G-06) |
| **TC-NFR-15-01 백업 스케줄** | **skip** | 02:00 스케줄·14세대 잡 산출물 없음(보조 LOCAL-15 통과) | 백업 스케줄 산출물(G-06) |
| **TC-NFR-16-01 로그 회전·3개월** | **skip** | 컨테이너 로그 드라이버·회전 구성 필요(보조 LOCAL-16 통과) | 배포 구성(G-06) |
| **TC-NFR-WORK-01-01 입력 1분** | **skip** | 현장 사용자 5회 측정 필요(보조: 최단 3조작, 스크립트 0.17초는 사람 시간 아님) | 실사용자 측정(G-11) |
  한계(PD-18): 성능은 개발 PC 단일 호스트·워커 2·PG 기본 설정·사용자 브라우저 유휴 상태에서 얻은 값이다. Gate 5/6 에서 같은 스크립트(`run_k6.py --all`)를 배포 환경에서 재측정해야 최종 판정이 난다.
- **157 FR 감사표**: `results/w5_final_audit.csv`(FR별 BE·FE·DB·Test 상태, BE/FE/DB 케이스 통과 수, 운영 코드 `@trace`(BE=`backend/app`, FE=`frontend/src`), skip 케이스, Evidence, 판정, 사유) · `w5_done_candidates.json`. 결과: Core 128 = **Done 126 · Done 후보 1(FR-AUTH-25) · 보류 1(FR-AUTH-05)**, Extended 29 = **Done 27 · Done 후보 2(FR-DISASTER-02·FR-STORE-03)**. 횡단 FR AUTH-03·04·12·19 포함 156 FR 의 BE `@trace` 와 FE `@trace` 가 모두 있고(보류 1건만 FE 태그 없음), FR 케이스 중 skip 0. **MVP 밖 7 FR**(FR-MATERIAL-06, FR-EQUIP-04, FR-DISASTER-03, FR-DATASRC-03, FR-CONSENT-05·06, FR-RISK-03)은 Not Started/N/A 이고 `@trace`(backend/app·frontend/src·tests)·정의된 케이스가 모두 0 — 코드·케이스 통과로 오인되지 않았다(`w5_done_candidates_out_of_mvp.json`).

## 선행 확인 표 (작업 순서 1)
| WO | 판정 | 조건(skip 사유·strict xfail·미통과 NFR·수정 요청) | 이번 재실행 결과 |
|---|---|---|---|
| 501 | 조건부 PASS | strict xfail 15(QA-D-090·091·092·093·094) → WO-436 이 해소, 보강 케이스 134 | 15건 전부 통과, xfail 0(남은 4건은 다른 WO 소유) |
| 502 | PASS(자기보고) | skip 16(R4 마감 무관 8×2, 사유 주석), 77개 액션 중 29개만 규칙 엔진 직접 감사·나머지 48개는 기존 스펙 증거, 관찰 ①~④ | xcut_audit 전체 통과(20 skip 안에 16 포함), 관찰 ①④ → WO-439, ②③ 설계 후속(D-13) |
| 503 | PASS | QA-D-097(CI 스모크 배선) → WO-435, 변이 15규칙 탐지 | tests/qa 통과, 스모크 체인 실백엔드 7/7 |
| 504 | 재측정 PASS 6/6 | 04·05·06·08 첫 측정값 이월(WO-438 은 대시보드만 변경) | 코드 변경 없음 확인 후 인용 |
| 505 | 조건부 PASS | skip 4(NFR-13·15·16·WORK-01), QA-D-098(→436)·099(Open), 설치 필요 `pip-audit` | skip 4 그대로, 098 통과, 099 xfail |
| 435 | 완료(정적 검증) | 첫 원격 실행은 사용자 몫 | 정적 테스트 통과(tests/qa), 로컬에서 CI 단계 2종 실패 발견 → QA-D-106 |
| 436 | 완료(자기보고) | DDL 29 적용 후에만 배포 가능 | 백엔드 전체 통과로 확인 |
| 437·439 | 완료(자기보고) | 낡은 화면 후속(RiskCorrectForm 마감 409 시 대화상자 닫힘 — 일관성 후속 후보) | vitest·Playwright 통과 |
| 438 | 완료(자기보고) | 혼합 부하는 WO-504 재호출 | WO-504 재측정 PASS |
후속 수정 WO 발행: B-1→WO-436(QA-D-091), B-2→WO-437, B-3→WO-436·437·439, B-4→WO-438(DDL 30 불필요), B-5 해당 없음(axe 위반 0). **미해소 항목**: QA-D-001·002·026·099(Open·strict xfail), QA-D-102, 설계 후속(아래 §⑥).

## ⑤ 설계 공백·불일치(가정 포함)
1. **카탈로그의 DB 케이스는 12건**(TC-DB-01~12; WO 본문은 11). TC-DB-12(DDL 29)를 포함해 12/12 통과로 집계했다.
2. **가정(보수적 기본값)**: Gate 4 종료 판정은 WO-506 표 그대로(조건부). "사유 있는 skip" 은 소스에 사유(문자열·어노테이션·주석)가 있는 skip 으로 해석했다(Playwright JUnit 은 사유를 담지 않으므로 JUnit 만으로는 확인되지 않음 — QA-D-109 보조).
3. **PRD NFR-21 '손익확정'**: 행위가 API 에 없다. 대상 4종(+시즌 마감·재오픈)만 검증한 WO-505 판단을 따르고 카탈로그 행에 범위 주석을 남겼다(원문 보존). PRD 문구 정리 또는 ADR 이 필요.
4. **NFR 카탈로그 분리(로컬/배포) 미실시**: 제안(PD-18, WO-505 ⑤-6)은 있었으나 `nfr_gate` 가 정직하게 15/19 를 가리키도록 4건을 skip 으로 둔다. 분리는 ADR-0155 §2 에 따른 사용자 결정이 필요한 선택 사항이다(약화가 되지 않게).
5. **실백엔드 최초 실행 실패 9세션** 중 7세션은 드라이버(하네스) 문제, 2세션은 낡은 스펙(QA-D-107)이다. 하네스 문제는 최초 실행 JUnit 을 `junit-first-WO-506-real-*-harness.xml` 로 보존하고 재실행을 `junit-fe-rerun-WO-506-*.xml` 로 따로 두었다 — "재시도로 초록 만들기"가 아니라 시드가 다른 전용 드라이버로의 정정이며, 어느 쪽 JUnit 에도 TC-ID 가 없어 매트릭스 판정에는 영향이 없다.
6. **`cycle_real` 시드 재구성**은 qa 하네스 가정이다(원 드라이버 미보존). 필지 면적 12,500㎡ 는 스펙의 "겹침+면적 합계 초과 409 / 필지 전체 초과 422" 두 단계를 모두 만족하는 값으로 시행착오 끝에 정했다(1·2차 시도 실패 로그 보존).
7. **신규 결함**: QA-D-105(Medium, 의존성 취약점)·106(Low, CI 린트·타입체크 2단계 실패)·107(Low, 낡은 실백엔드 스펙 2개)·108(Low, FR-AUTH-05 FE `@trace` 부재)·109(Info, 드라이버 재현성). 상세·재현은 `DEFECTS.md`.
8. **내 실수 기록**: 초기에 `.env` 변수 존재만 확인하려고 `sed 's/=.*/=<redacted>/'` 를 썼는데 여러 줄 PEM 값(`VAPID_PRIVATE_KEY`)의 연속 줄이 가려지지 않고 도구 출력(대화 기록)에 나왔다. 어떤 파일·로그·RESULT·보고서에도 기록하지 않았다. 개발용 키이지만 이 대화 기록이 보관된다면 회전을 권고한다(운영 키 아님으로 보이나 확인하지 못함).

## ⑥ 공유 파일 변경 요청·다음 WO 메모
**수정 WO 요청(코드는 qa 권한 밖)**
| # | 대상 | 내용 | 담당 |
|---|---|---|---|
| 1 | QA-D-105 | pillow 13.0.0·pyasn1·cryptography·dnspython·certifi 갱신, `python-jose`·`ecdsa` 잠금 파일 제거 가능 여부, 전체 회귀, `pip-audit` 0 | backend |
| 2 | QA-D-106 | `dashboard/service.py:7` 줄 길이, `xcut_audit/test_derived_columns.py:18` 미사용 import, `tests/frontend` 타입 정의(`@types/node`·tsconfig `types`)·`nfr_work_input_time.spec.ts` TS2559 | backend + frontend |
| 3 | QA-D-107 | `settlement.real.ts:214-215` 기대를 200+빈 목록으로, `master_real.real.ts` 데이터 소스 등록에 `이용범위`·`확인일` 입력 추가 | frontend |
| 4 | QA-D-108 | 계정 화면(SCR-ACCOUNT-01·03 초대 취소·역할 회수 컴포넌트)에 `// @trace FR-AUTH-05` 한 줄 → `trace_check --write` → FR-AUTH-05 Done 후보 | frontend |
위 4건 후 qa WO-506 을 같은 번호로 재호출해 `trace_check`·감사 스크립트를 다시 돌리면 FR-AUTH-05 가 후보로 합류한다.

**설계 후속 통합표(작업 순서 8 — QA-WO-329 §10·QA-WO-416 §11·QA-WO-429 §10·WO-501~505·435~439 RESULT 의 '설계 공백'·'수정 요청' 중복 제거, 자동 승인된 ADR-0158·0179~0183 이 이미 결정한 것은 '명세 개정만')**

| # | 항목 | 출처(결함·문서) | 필요한 조치 | ADR 필요 | 현행 기본값(이 WO가 바꾸지 않음) |
|---|---|---|---|---|---|
| D-01 | 순이익이 정산 공제(수수료·운송비·기타공제)를 빼지 않는다 | QA-D-071, QA-WO-329 §10-2, QA-WO-503 §5-5 | ADR(손익 정의 개정) → PRD FR-PROFIT 문구·API 명세 → 구현 WO(손익·대시보드) → 케이스·스모크 단언(`test_w5_*`) 함께 변경 | **예** | 현행 유지(서버 값을 화면이 그대로 표시) |
| D-02 | SALES_MANAGER 에 `SETTLEMENT_VIEW` 없음(정산 확정 카드 링크가 `/forbidden`) | QA-WO-329 §10-3 | Permission매핑표 v1.13·역할권한매트릭스 개정 + DDL 시드 파일(권한 시드) + 구현 → 또는 카드 비노출 | **예** | 현행 유지(테스트가 현재 동작을 단언) |
| D-03 | SALES_MANAGER 에 `STORAGE_VIEW` 없음(로트 배분 판매에서 로트 목록 403, 제안 조회로 우회) | QA-WO-429 §10-2, WO-426 ⑤-1 | D-02 와 같은 개정(또는 판매 쪽 로트 조회 API 제공) | **예** | 현행 유지 |
| D-04 | API 명세 **Core v1.27** 개정 | WO-436·438·329·330·501·502 RESULT | ① 정산 목록 `GET /farm-businesses/{id}/settlements`(필드·`status`·`include_cancelled`·limit) ② `/auth/me` `business_type` ③ 정정 PATCH 4행(필지·작형 목표·작업계획·임대차) `reason` 필수 ④ `include_cancelled` 5개 목록 ⑤ 목록·사진 응답 `description` ⑥ 승인 대기 응답 `type` = `STORAGE_DISPOSAL` ⑦ 금액 직렬화(문자열/숫자 혼재) ⑧ `raw_harvest_qty<=0` 오류 코드(명세 422 vs 구현 400) ⑨ 입금 취소 멱등(§0.5.3 표) ⑩ 판매채널 `sales_channel_name` ⑪ `loss_factors` 객체 5키 ⑫ 인증 응답 `Cache-Control: no-store` ⑬ 목록 `limit/offset/total`(D-10) | 아니오(ADR-0179·0180·0181·0182·0183 이 이미 결정) | 명세 문서 개정은 사용자 승인 후 총괄(이 WO 는 수정하지 않음) |
| D-05 | API 명세 **Extended v1.11** 개정 | QA-WO-416 §11-5, QA-WO-429 §10-13, WO-421~427 RESULT | FW 금액 전송 응답 403(ADR-0176 §2)·재해 등록·증빙 multipart·성장단계 10개·면적 구간 코드·AI 피드백 `rating` 값·스텁 503·`reference_gap` 식·재고 사건 엔드포인트 구성·잔량 초과 409 `field_errors`·승인 대기 항목 상세(로트 id·수량·사유·사진)·등급 변경 요청 취소 API·반려 사유 열·대기 중 측정값 정정 허용 여부·시장위험 FARM_MANAGER 입력 권한(명세 입력 vs 시드 조회)·`price_source` 필수 여부·위험등급 제안 기준 수치(HG-16)·내부원가 기준 선택 파라미터·응답 `source` 4키 | 일부(권한·반려 사유 열·취소 API 는 ADR/DDL) | 현행 구현 유지 |
| D-06 | QA-D-083 확장 POST 중복 제출(서버) | QA-D-083, PPM-W5 B-2 | FE 진행 중 비활성은 WO-437·502 로 완료. 폐기 요청·시장위험에 `Idempotency-Key` 확장·동일 내용 단시간 중복 방어 = ADR-0059 §0.5.3 확장 | **예** | 현행 유지(FE 완화만) |
| D-07 | QA-D-084 PENDING_REVIEW·RESTRICTED_USE 출처를 시장가 출처로 선택 가능한지 | QA-D-084, FR-DATASRC-02·FR-RISK-03 | 합격 기준 정의(PRD 문구 또는 ADR) → 구현 변경 | **예**(기준 정의) | 선택 가능 + 상시 배지·안내 |
| D-08 | `inspection_org`·`certificate_no` | QA-WO-416 §11-5-③, WO-424 ⑤-1 | DDL 열 + ADR 또는 명세에서 삭제 | **예**(열을 둘 경우) | 서버 400 거부·입력칸 없음 |
| D-09 | ADR-0078 생육 필수 항목 표가 '잠정'·`최고분얼기` 코드 없음 | QA-WO-416 §11-6-④, QA-WO-429 §10-18 | 공식 기준서 검증 → 시드(DDL)·ADR-0078 개정 | **예** | 서버 required_fields(잠정 표시) |
| D-10 | QA-D-102 `limit` 미적용 4개 목록(`/work-logs`·`/work-plans`·`/harvest-logs`·`/work-plans/overdue`) + PC 목록 500행 상한·페이징 UI | QA-D-102, QA-D-049, QA-WO-329 §10-8 | 상한·`total`·`offset` 적용 범위 결정 → 구현 WO(BE) + FE 페이징 WO | **예**(ADR-0183 §5 가 현행 유지로 결정 — 개정 필요) | 현행 유지(농가 전체 행 반환) |
| D-11 | PRD NFR-21 '손익확정' 감사 대상 공백 | PPM-W5-issue 가정 6, RESULT-WO-505 ⑤-2 | PRD 문구 정리(대상 = 판매확정·정산확정·월마감·권한변경(+시즌 마감·재오픈)) 또는 '손익 확정' 행위 도입 ADR | **예**(도입할 경우) | 존재하는 행위만 검증(`TC-NFR-21-01` 에 범위 주석 기록) |
| D-12 | 계량표 사진 업로드 API 없음 | QA-WO-329 §10-5, WO-322 | API·화면 명세 + 구현 WO | 아니오 | `weighing_slip_photo_url` URL/키만 수용 |
| D-13 | 취소 포함 보기 부재(필지·저장 로트·시장위험)·SCR-PLAN-01 '취소 포함' 토글 대신 상태 필터 | WO-502 ⑤(관찰), 레지스터 CG-01 | 화면 명세 확정 + FE WO | 아니오 | 현행 유지 |
| D-14 | FW 본인 기록 정정 모바일 화면(명세 없음)·SCR-GROW-01 'FW 접근 없음' vs 모바일 정정 | QA-WO-429 §10-4, WO-421 ⑤-2 | 명세 개정 또는 폐기 결정(생육·병해충·재해·폐기 요청 공통) | 아니오 | 모바일 화면 없음 |
| D-15 | 사진 `description` 서버 필수 vs 화면 명세에 필드 없음 | QA-WO-429 §10-8 | 명세에 필드 추가 또는 서버 선택으로 | 아니오 | 화면이 기본 문구 전송 |
| D-16 | SCR-STORE-M-01 증빙 1장 vs API·ADR-0106 1~5장 · 사유 필수 범위 · 입고 가능 수량 읽기 API 없음 · 단위 코드 마스터 · `GET /storage-lots/{id}` 없음 | QA-WO-429 §10-9 | 화면·API 명세 정정/추가 | 아니오 | 구현은 1~5장 |
| D-17 | 시드 `nav_menu` 에 '폐기 승인(SCR-STORE-03)' 항목 없음 | QA-WO-429 §10-15 | 메뉴 항목 추가 여부 결정(시드 DDL) | 아니오(ADR-0144 범위) | 홈 승인 카드·SCR-STORE-01·02 링크로 진입 |
| D-18 | 화면 명세 vs 시드·ADR: SCR-HARV-01 FW 접근('없음' vs 시드 FW HARVEST_VIEW·CREATE)·SCR-CLOSE-01 월마감 실행자(FARM_MANAGER vs FARM_OWNER 단독, ADR-0178)·SCR-HOME FW 홈(`/dashboard` vs SCR-HOME-M-01) | QA-WO-329 §10-4 | 화면 설계명세서 개정 | 아니오 | 구현은 시드·ADR 기준 |
| D-19 | QA-D-055 작업일지 관리자 화면 전용 권한 코드 없음(`WORK_LOG_VIEW`+`WORK_PLAN_UPDATE` 대용) | QA-D-055 | Permission 맵 개정 + 시드(권한 코드 추가) | **예** | 현행 유지 |
| D-20 | 보안 규칙: QA-D-001 프록시 뒤 IP 버킷·X-Forwarded-For 신뢰 규칙, QA-D-002 423 vs 401 오라클, QA-D-026 비밀번호 변경 후 access 15분 유효 | QA-D-001·002·026, WO-505 | ADR(프록시 신뢰 규칙, 잠금 응답 정책) — Gate 5 배포 구성과 함께 | **예** | 현행 유지(strict xfail 4건이 해소 시 알림) |
| D-21 | QA-D-099 인증 전 대용량 멀티파트 본문 수신 | QA-D-099 | 프록시 본문 크기 제한(배포) 또는 미들웨어 | 아니오(배포 구성) | 현행 유지 |
| D-22 | 입금 취소·정산: 같은 정산·금액·입금일·결제수단 10분 중복 방어·판매 확정 알림 없음·마감 대상 미리보기 엔드포인트 없음·재오픈 승인 목록을 SYS_ADMIN 이 볼 수 없음 | QA-WO-329 §10-9, WO-326 ⑤-4 | 각각 ADR/명세 결정 | 일부 | 현행 유지 |
| D-23 | 문서 표기 드리프트: ADR-0063 `STORAGE_APPROVE` 표기·API 명세 §14 `/auth/me` 행·알림 명세 필드명(QA-D-060)·작형 명세 3건(QA-D-062)·권한 `domain_code` 6건(QA-D-019) | QA-D-019·040·060·062, QA-D-082 잔여 | 명세·문서 정렬 | 아니오 | 구현 우선 |
| D-24 | 테스트 격리(Info): `files/conftest.py`·`work_log_photo` 테스트가 전역 파일 소유 등록부를 비운 뒤 복원하지 않음 | QA-WO-429 §10-16 | 테스트 정리(소유 WO) | 아니오 | 단일 프로세스에서는 재현 안 됨(이번 실행도 통과) |
| D-25 | CI 재현성: 실백엔드 E2E 드라이버가 저장소 밖 스크래치·Playwright 기본 JUnit 경로 공유(`--list` 가 덮어씀)·폴더 인자 정규식 중복 | QA-WO-429 §10-21~23 | `ops/` 표준 스크립트화·`PW_JUNIT_FILE` 분리·`--shard` | 아니오 | 이번 WO 는 `e2e/<폴더>/` 접두 필터로 중복 0 분할 |

**문서 정합 점검(작업 순서 10 — 수정은 하지 않고 목록만, 메인 세션이 갱신)**
| # | 문서 | 낡은 내용·불일치 | 필요한 것 |
|---|---|---|---|
| S-01 | `CLAUDE.md` | "no application source code exists"(13~15행)·"Tech stack, not yet scaffolded"(111행)·"No build, lint, or test commands exist"(172행)·"Current state"(설계 단계)·ADR 157건·Core 126 FR 등 낡은 수치·"DDL 19 draft" | 현재 상태(Gate 4 구현 완료·조건부), 명령(pytest·vitest·playwright·k6·`nfr_gate`·`trace_check`), ADR 183건·FR 157(128+29) 등 갱신 |
| S-02 | `docs/orchestration/STATE.md` | §1 한 줄 상태·§3·§5 웨이브 표·§6 WO 상태가 2026-11-18 계획 시점(W0 대기·구현 코드 없음)에서 멈춤, 메모 146 이후 없음 | 현재 상태로 갱신(Gate 4 종료 판정 후) |
| S-03 | `docs/orchestration/HANDOFF.md` | 2026-11-30 기준(W4 진행 중) | 갱신 또는 이 보고서 링크 |
| S-04 | `docs/orchestration/ddl025_pending.sql` | `database/ddl/025_draft_adr0173.sql` 과 같은 내용의 옛 초안 | 보관 폴더로 이동(적용 대상 아님) |
| S-05 | `docs/orchestration/ADR-0158_draft.md`·`ADR-0164_draft.md`·`ADR-0173_draft.md` | 세 ADR 은 `DECISIONS.md` 에 Accepted 로 반영됨 | 보관 표시 |
| S-06 | 화면 설계명세서(Core v1.33·Extended v1.15) | 테스트 ID `TBD` 97건(테스트전략 §11-2)·명세-구현 차이(D-14·D-16·D-18) | 다음 개정에서 카탈로그 ID 로 교체 |
| S-07 | API 명세 Core v1.26 / Extended v1.10 | 설계 후속 D-04·D-05 목록 | v1.27 / v1.11 개정(사용자 승인 후) |
| S-08 | PRD v1.23 NFR-21 | '손익확정' 대상이 API 에 없음(D-11) | 문구 정리 또는 ADR |
| S-09 | Permission매핑표 v1.12·역할권한매트릭스 v1.11 | SALES_MANAGER SETTLEMENT_VIEW·STORAGE_VIEW(D-02·D-03), 작업일지 관리자 전용 권한 코드(D-19), `domain_code` 6건(QA-D-019) | 결정 후 v1.13 |
| S-10 | `docs/DECISIONS.md` | ADR-0158 이 ADR-0179 뒤에 놓여 있음(번호 순서), ADR-0063 `STORAGE_APPROVE` 표기(QA-D-082 잔여) | 정렬(내용 변경 아님) |
| S-11 | `docs/design/…테스트전략_v1.0.md` §11·§12 | 체크리스트의 'Gate 4 시작 승인 문구'·'trace_check CI 연결'·'DDL 19 운영 적용' 등이 미체크 상태 그대로 | 현재 상태 반영 |
| S-12 | `docs/TRACEABILITY_MATRIX.md`·`테스트케이스정의서` | 이 WO 가 `trace_render.py` 로 재생성(`--check` 일치) | 커밋 시 함께 |
| S-13 | `DEFECTS.md` | QA-D-097 번호 중복(둘째는 `097b`), 일부 옛 항목은 종결 근거가 갱신 줄로 흩어져 있음 → 이 WO 의 110개 분류표가 현재 상태의 단일 요약 | 필요하면 번호 정리 |

**Gate 5 인계 표**: `FINAL-REPORT-GATE4.md` §8(한 표, 근거 문서·선행 조건 포함).

## ⑦ Evidence
커밋은 총괄이 판정 후 웨이브 종료 시 수행(커밋 전: '구현 완료·Evidence 대기'). Evidence 후보: FR-AUTH-25·FR-DISASTER-02·FR-STORE-03(`w5_done_candidates.json`), FR-AUTH-05 는 QA-D-108 수정 후. JUnit·로그는 ③ 의 경로. `QA-WO-506-audit.py` 로 언제든 재현(`python docs/orchestration/results/QA-WO-506-audit.py`).

## ⑧ 남은 일
1. 수정 WO 4건(QA-D-105·106·107·108) → qa 재호출 → FR-AUTH-05 합류 → 총괄이 4 FR Evidence 기록.
2. 사용자 확인: Gate 4 '조건부 완료' 수용 여부와 Gate 5 진입 승인 문구, 설계 후속(ADR 필요 8건 안팎)의 처리 순서.
3. Gate 5: 운영 DDL 19~29·배포 산출물·실기기·AI·SMS·CI 첫 실행·k6 재측정(최종 보고서 §8).

## 총괄 보충 7항 처리표
| 항 | 처리 |
|---|---|
| 1 전체 최초 실행은 처음부터·재시도 금지·Playwright 분할·부하 기록 | 완료 — 낡은 JUnit 270개 이동 후 처음부터 실행, 백엔드·FE 전부 재시도 0, Playwright 는 워커 3·4묶음·시작 전 부하(msedge 67·chrome 14·node 5, CPU 10%, 여유 2.3GB) 기록, **타임아웃 0**(WO-439 의 35분 지연은 재현되지 않음: D 묶음 11.5분), 실백엔드의 최초 실패는 보존하고 재실행은 별도 표기 |
| 2 FR-AUTH-05·25 상태 재계산·Done 후보 JSON | 완료 — FR-AUTH-25 는 후보(전 계층 Done+226 BE 케이스+2 FE 케이스 통과), **FR-AUTH-05 는 FE `@trace` 부재(QA-D-108)로 보류** — 총괄 보충의 "AUTH-05 FE 반영" 전제와 다름(태그만 없음) |
| 3 성능 NFR 은 WO-504 인용·재측정 없음(코드 변경 없음 확인) | 완료 — `git diff 94dbe84 0ccda47 -- backend database` 비어 있음, 단일 호스트 한계 §④ 표에 명시 |
| 4 `trace_check` Core 결함 원인 분류·0·`--check` 일치 | 완료 — 시작 시 13건(FIELD-04·WORK-02·03·04·05·07·COST-08·HARV-05·AUTH-05·25·RISK-01·02·04)은 전부 **낡은 중간 JUnit(archive 이동 전)** 때문, 이동 후 결함 0·MD 일치. 이동은 삭제가 아니며 test-first 증거(`junit-first-*`)는 그대로 |
| 5 `pip-audit`·`npm audit --omit=dev` | 완료 — npm 0건, pip-audit(격리 venv, 개발 환경 변경 없음) 55건 → QA-D-105, 출력에 비밀 없음 확인 |
| 6 설계 후속 취합(ADR-0158·0179~0183·API v1.27·QA-D-102·취소 포함·NFR-21·SALES_MANAGER 권한) | 완료 — §⑥ 표 D-01~D-25 |
| 7 Gate 5 인계표(DDL 019~029·행 수 가드·백업·롤백·DDL 29 선적용·AI 잠금 해제·SMS·CI 첫 실행·k6·프록시 본문·XFF·푸시 금지) | 완료 — `FINAL-REPORT-GATE4.md` §8 G-01~G-18 |
