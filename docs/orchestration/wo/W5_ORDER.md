# W5 실행 순서·병렬 묶음 (WO-501~506)

발행: PPM, 2026-12-04. 기준: MASTER_PLAN §W5 표(선행·병렬 L 열), W4_ORDER 규약, STATE 메모 93~131, 동시 실행 **3개 이내**(사용량 한도 대비). 선행 WO의 RESULT가 PASS(qa 검증 포함)이기 전에는 시작하지 않는다. 같은 단계의 WO는 수정 가능 경로가 겹치지 않는다.

**상태: 전 WO '발행됨(선행 대기)'.** 모든 W5 WO의 선행에 **WO-429(W4 게이트, Extended 29 FR 상태 갱신·Core 회귀)** 가 포함된다. WO-429가 진행 중이므로(2026-12-04 시점 BE 단일 프로세스·Playwright 최초 실행 중) 그 PASS 전에는 어떤 W5 WO도 시작하지 않는다. W5는 **Gate 4의 마지막 웨이브**이며 **Gate 5(배포)·운영 `farm_db` 적용(DDL 19~29 포함)은 포함하지 않는다**(별도 사용자 승인).

```
단계 S0 [게이트]    : WO-429 PASS (W4 게이트 — W5 시작 가능 판정)
단계 S1 [동시 3]    : WO-501(삭제 금지·사유 전수 BE 94) ∥ WO-503(스모크 5 시나리오·위험 회귀 5축) ∥ WO-505(NFR 보안·운영·UX·E2E 13 + axe)
단계 S2 [단독]      : WO-504(NFR 성능·부하 PERF 5·LOAD 1 — k6, 측정 격리)
단계 S3 [동시 ≤3]   : WO-502(FE 화면 규약 전수; 501 후) ∥ 후속 수정 WO들(총괄 발행, 아래 표) → 수정 후 해당 qa WO 재호출(strict xfail 해제 확인)
단계 S4 [단독]      : WO-506(전체 재실행·157 FR 감사·릴리스 판정·최종 보고)
```

의도
1. **S1**: MASTER_PLAN L29는 WO-501·503·504·505를 병렬로 적었으나 한도 3개와 **성능 측정의 격리**를 함께 지키려고 WO-504를 분리했다(동시 pytest·Playwright가 있으면 p95가 오염된다). DB를 쓰는 pytest 3개가 동시에 돌므로 임시 스키마 `test_<hex>` 분리와 연결 수 한도(WO-313 훅)를 지킨다.
2. **S2**: WO-504는 다른 부하 작업이 없을 때만 측정한다(시작·종료 시 프로세스 목록 기록). 미달이 나오면 인덱스·사전집계 수정 WO가 필요하므로 **가장 먼저 위험을 드러내도록** S1 직후에 둔다. 수정이 성능 경로(목록·손익·대시보드)를 건드리면 WO-506이 해당 케이스만 재측정한다.
3. **S3**: WO-502(FE 규약 전수)는 WO-501의 서버 계약 표(사유 필드·오류 코드·삭제 예외)가 필요해 S1 뒤에 둔다. 같은 단계에서 S1·S2가 낸 위반을 고치는 후속 수정 WO를 병행한다(없으면 WO-502 단독).
4. **S4**: WO-506은 전체 단일 프로세스(약 45~60분)와 전체 Playwright를 쓰므로 단독. 추정 합계: S1 3 + S2 3 + S3 1(+수정) + S4 2 = 9 에이전트-일(병렬 반영, 임계 경로) / WO 추정 합계 15(MASTER_PLAN §W5와 일치).

## 선행 요약 (MASTER_PLAN 표 + 게이트)
| WO | 마스터 플랜 선행 | 추가 | 병렬 |
|---|---|---|---|
| WO-501 | WO-429 | — | S1 (503·505와) |
| WO-502 | WO-501 | WO-429(이행) | S3 |
| WO-503 | WO-429 | — | S1 (501·505와) |
| WO-504 | WO-429 | **k6 설치(PD-03, 메인 세션)**, 측정 격리(S2 단독) | S2 단독 |
| WO-505 | WO-429 | — (실백엔드 E2E는 WO-503 종료 후) | S1 (501·503과) |
| WO-506 | WO-501~505 | WO-429, W5 중 발행된 후속 수정 WO | S4 단독 |

## 포트·공유 자원 할당
| 자원 | 사용 WO | 값 | 비고 |
|---|---|---|---|
| Playwright `PW_PORT` | WO-503 | 5201~5203 | `PW_OUTPUT_DIR=test-results/qa-WO-503`, `PW_JUNIT_FILE=../reports/junit-fe-qa-WO-503.xml` |
| | WO-505 | 5204~5206 | `test-results/qa-WO-505`, `junit-fe-qa-WO-505.xml` |
| | WO-502 | 5207 | `test-results/WO-502`, `reports/junit-fe-WO-502.xml` |
| | WO-506 | 5208 | `test-results/qa-WO-506` (묶음 A~D는 같은 포트를 순차 사용) |
| 백엔드(uvicorn) | WO-504 | 8104 | k6 대상, 임시 스키마, 단독 단계 |
| | WO-505 | 8105 | 재기동(가용성) 시험 |
| **실백엔드 E2E 단일 자원(8000)** | WO-503 → WO-505 → WO-502 → WO-506 | 8000 | 프런트 개발 서버 프록시가 `127.0.0.1:8000` 고정이라 **동시에 한 WO만**. 잠금 파일 `reports/real-backend-8000.lock`(내용: WO 번호·시작 시각)을 만들고 끝나면 지운다. 다른 WO가 잡고 있으면 목 모드 작업을 먼저 하고 기다린다. 잠금 보유 WO의 진행 로그가 '완료'인데 파일이 남아 있으면 지우고 진행한다. |
W4 포트(5181~5183 qa, 5191~5197 FE)와 겹치지 않는다. 실백엔드 E2E는 스펙 파일별로 분리 실행하고 `reports/junit-fe-real-WO-5xx-<spec>.xml`로 저장한다(로그인 IP 제한 429 회피, WO-330 사례). 백엔드 pytest WO는 포트를 쓰지 않는다(`TestClient`).

## 경로 충돌 방지
| WO | 수정 가능 경로(요약) | 겹침 점검 |
|---|---|---|
| WO-501 | `tests/qa/`, `tests/backend/integration/xcut_audit/`, matrix(BE 상태 열), test_cases(추가·정정), DEFECTS, results | `tests/qa/`는 WO-503도 씀 → **새 파일만, 기존 파일은 수정 직전 재읽기**. 같은 TC-ID를 두 WO가 소유하지 않는다 |
| WO-502 | `tests/frontend/e2e/xcut_audit/` | 단독 |
| WO-503 | `tests/frontend/e2e/smoke/`, `tests/qa/`, DEFECTS, results | 위와 동일 |
| WO-504 | `tests/nfr/perf/`, `docs/orchestration/ops_checks/`(측정 환경 문서), DEFECTS, results | 단독 단계 |
| WO-505 | `tests/nfr/sec/`·`ops/`, `tests/frontend/e2e/nfr/`, `docs/orchestration/ops_checks/`, DEFECTS, results | `ops_checks/`는 WO-504와 파일명이 겹치지 않게(접두 `perf_`/그 외) |
| WO-506 | matrix(상태 열), test_cases(추가·정정), `docs/orchestration/` 일부, `reports/` | 단독 단계 |
- **DEFECTS.md 공유**: WO-501·503·505가 S1에서 동시에 추가한다 → **수정 직전 재읽기 후 파일 끝에 추가만**, 번호는 그 시점의 마지막 번호 다음부터(충돌하면 다음 번호). 기존 항목은 상태 갱신 줄만 덧붙인다.
- 모듈 간 호출 규칙(PD-33)과 동결 파일(`backend/app/core/**`·`main.py`·`frontend/src/shell/**`·`frontend/src/api/**`)은 W5 WO가 수정하지 않는다(W5 WO는 테스트·문서만 쓴다). 코드 수정은 후속 수정 WO의 몫이다.
- 팩토리는 `tests/backend/factories/`에 **자기 WO 이름의 새 파일**.

## 후속 수정 WO 슬롯 (번호 미부여 — 총괄이 필요 시 발행, MASTER_PLAN 표에 없는 번호는 이 발행분에 포함하지 않음)
W5 WO(qa)는 코드를 고치지 않는다. 위반·결함은 아래 후보로 올라오며, **총괄이 PPM에 발행을 요청**한다. 상세 범위·경로·ADR 전제는 `results/PPM-W5-issue.md` 후속 표(B-1~B-5)에 있다.
| 후보 | 내용 | 트리거 | ADR 전제 | 실행 단계 |
|---|---|---|---|---|
| B-1(BE) | W3 파생 방식 교체: `payment_log.updated_at`·`sales_log.sales_channel_name`·`cost_log.equipment_code_id`(+`evidence_photo.description` 서비스 반영) | WO-501 별첨 A의 strict xfail | 없음(ADR-0178 §5·ADR-0181 결정 2·3이 이미 결정) | S3 |
| B-2(FE) | 등록 POST 중복 제출 방지(저장 버튼 진행 중 비활성) — QA-D-083 ① | WO-502 점검 | 없음(FE 즉시 가능) | S3 |
| B-3(BE/FE) | WO-501·502가 발견한 삭제 금지·사유·감사 위반 수정 | WO-501·502 위반 | 위반 내용에 따라 | S3 |
| B-4(BE, DDL 필요 가능) | WO-504 미달 시 인덱스·사전집계 | WO-504 FAIL | 아키텍처 §11 설계 + DDL 30 초안(메인 세션) | S2 직후(S3 앞) |
| B-5(FE) | WO-505 axe 위반·NFR 표시 누락 수정 | WO-505 위반 | 없음 | S3 |
수정 WO 완료 후 해당 qa WO(501/503/505)를 같은 번호로 재호출해 strict xfail 해제와 회귀 감소 0을 확인한 뒤 S4로 간다.

## 모든 W5 WO 공통 필수 (각 WO 본문에 반영됨)
테스트 우선(`reports/junit-first-<WO>.xml` 저장, 실제 실패 또는 기록된 skip) · qa만 matrix 상태 갱신 · 케이스 원문 보존 정정(약화·삭제 금지, `gen_test_cases.py --force` 금지) · 같은 TC-ID는 한 WO만 소유(PD-19) · 사유 없는 skip/xfail 금지(사유 문자열과 결함 ID) · 병렬 중 전체 단일 프로세스 pytest·`sweep --drop` 금지(전체는 WO-506) · 임시 스키마 `test_<hex>`와 `python -m app.db.sweep` · 운영 farm_db public 쓰기·DDL 금지, DDL 19~29 운영 적용은 Gate 5 · 작업 트리를 되돌리는 git 명령·가드 테스트 우회 금지 · 커밋·푸시 금지 · 비밀 비기록(이름만) · 미설치 도구는 설치하지 않고 보고(PD-03) · 테스트 날짜는 호출 시점 계산.

## 총괄이 WO 착수 전에 처리할 것
1. **WO-429 PASS 확인**(W5 시작 가능 판정). 그 전에는 W5 착수 금지.
2. WO-429에서 구현자 자기보고 JUnit 보관(`first`/`archive` 이름), `tests/qa`·`tests/nfr` 경로 충돌 없음 확인.
3. **WO-504 착수 전 k6 설치**(PD-03 묶음 승인에 이미 포함, 설치는 메인 세션) 후 `k6 version` 기록. 미설치면 WO-504는 정지·보고한다.
4. 백업·복구 리허설(WO-505)이 `pg_dump`/`pg_restore`를 쓴다: PostgreSQL 클라이언트 도구(`D:\WKS\PostgreSQL\15\bin`)가 PATH에 있고 `farm_db_admin`이 임시 스키마 덤프·복원을 할 수 있는지 확인(권한 부족이면 RESULT에 한계 기록 — 슈퍼유저 요청 금지).
5. `.env`에 새 비밀을 추가하지 않는다. 필요한 변수는 **이름만** `.env.example`에(WO-504 측정용 변수가 필요하면 이름만, 값 비기록).
6. PD-18 권장안 1(개발 PC 단일 호스트 + 수동 점검표)이 이미 자동 승인 기록에 있는지 STATE §4에서 확인하고 없으면 기록.
7. NFR 4건(NFR-13·15·16·NFR-WORK-01)이 Gate 5/6 이월(사유 있는 미통과)이 될 수 있음을 사용자 최종 보고에 포함할 준비(PPM-W5-issue 가정 1·2).
