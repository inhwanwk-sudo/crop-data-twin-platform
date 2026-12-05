# RESULT-WO-503 — 핵심 스모크 5 시나리오 전수 · 위험 기반 회귀 5축 · 변이 점검 (qa, 2026-12-04)

## ① 요약·PASS/FAIL
**PASS(조건부: 신규 결함 1건은 코드가 아닌 CI 구성 공백).** 스모크 5 시나리오(+Extended 변형 1)를 실백엔드에서 **한 작형(`crop_cycle_id` 동일)** 으로 연속 실행해 4회 연속 통과(이중 처리 0), 회귀 5축 21건 통과, 변이 점검 **규칙 15종(탐침 19개) 모두 탐지**, 실서버에서 규칙을 끈 변이 3종도 연속 스펙이 탐지(3/3), `tests/qa` 전체 190건 통과, 통과 수 감소 0, 구현 코드 결함 0, 운영 `public` 접근 0·고아 스키마 0. 신규 결함 **QA-D-097**(Medium, PR 단계 스모크 E2E 가 전략 §6의 5 시나리오가 아님 — 저장소에 구동기가 없었고 CI 가 호출하지 않음). 정지 조건 해당 없음. 상세는 `results/QA-WO-503.md`.

## ② 변경 파일 (수정 가능 경로 밖 0건)
- `tests/qa/w5_probes.py`, `tests/qa/test_w5_risk_regression.py`, `tests/qa/test_w5_mutation.py`(신규; 기존 `tests/qa` 파일 수정 0)
- `tests/frontend/e2e/smoke/smoke_w5_chain.real.ts`, `tests/frontend/e2e/smoke/real_driver.py`(신규 구동기)
- `docs/orchestration/DEFECTS.md`(QA-D-097 끝에 추가, 병렬 WO-501 의 QA-D-090~096 다음 번호), `docs/orchestration/results/{QA-WO-503.md, RESULT-WO-503.md}`, `docs/orchestration/wo/WO-503.md`(진행 로그)
- `reports/`: `junit-first-WO-503*.xml`, `junit-qa-WO-503.xml`, `junit-be-final-WO-503.xml`, `junit-fe-real-WO-503-*.xml`, 실행 로그
- 변경 없음: `backend/`·`frontend/`·`database/ddl/`·`.github/`·`docs/prd`·`docs/design`·ADR/BMD·STATE.md·CLAUDE.md, **`matrix.csv`·`test_cases.csv`(이 WO 는 FR 을 닫지 않아 수정하지 않았다 — 병렬 WO-501 과의 충돌 회피)**. 커밋·푸시·되돌리기 git 0. `trace_check --write` 미실행.

## ③ 실행 명령과 최초 실행 결과
| 명령 | 최초 실행 결과 | 최종 |
|---|---|---|
| `python -m pytest tests/qa -p no:cacheprovider --junitxml=reports/junit-qa-WO-503.xml` | 190 통과·0 실패·0 skip(140 s) | 동일 |
| `pytest tests/qa/test_w5_risk_regression.py`(최초, `reports/junit-first-WO-503.xml`) | 21건: **18 통과·3 실패**(전부 qa 탐침의 작성 오류 — QA-WO-503 §6) | 21 통과; 변이 파일 포함 40 통과(`junit-be-final-WO-503.xml`) |
| `python tests/frontend/e2e/smoke/real_driver.py smoke_w5_chain.real.ts <junit>`(실백엔드·임시 스키마·포트 8000, 잠금 규약 준수) | `junit-first-WO-503-real-chain.xml`: 1 실패(작성 가정 오류) → 2회차·3회차도 시나리오 데이터 오류 2건 | 7/7 통과 ×4(벽시계 22 s 측정) |
| `W5_MUTATE=distinct|close|replay` 실서버 변이 | — | 3종 모두 연속 스펙 실패(③·⑤·③) |
| `python scripts/trace_check.py` · `python -m app.db.sweep` | 결함 0 · 고아 0 | 동일 |
| `python scripts/ci_select_tests.py …`(드라이런) | §QA-WO-503 §9: 5 시나리오 미포함 → QA-D-097 | |
- 모의 모드 `playwright test tests/frontend/e2e/smoke`: 이 폴더에는 `*.spec.ts` 가 없어(전부 `*.real.ts`) 기본 설정으로는 0건이 선택된다 — 실백엔드 구동기로만 실행된다(WO 검증 명령의 해당 줄은 무의미, 아래 ⑤).
- 로그·JUnit 에 접속 문자열·`JWT_SECRET`·`DATABASE_URL=` 0건(문자열 검색). 스펙의 신규 사용자 비밀번호는 실행 중 메모리에서만 생성된다.

## ④ 통과표
- 스모크 ①~⑤(+③′): 7/7 테스트 통과(QA-WO-503 §2). 회귀 5축: 21/21(§3). 변이: 19 탐침/15 규칙 탐지, 미탐지 0(§4). 사이드바 최종 스냅샷 대조: FO 25(실로그인)·FM 21(실)·FW 8(실)·SM 8(실)·AM 10(실)·SA 6·CO 9(`test_s9` 서버 시드 재계산, 통과).
- 기준선(WO-429) 대비 통과 수 감소 0, 신규 결함: **QA-D-097**.
- W4 후속 확인표: QA-D-088 해소 확인(실서버 한국어 표시), QA-D-083·084·071·055·077 현행 유지(QA-WO-503 §8). strict xfail 사용 0.

## ⑤ 설계 공백·불일치(가정 포함)
1. **QA-D-097**(Medium): PR 스모크 E2E 는 `login_smoke shell_me` 뿐, `ci_select_tests.py` 는 백엔드 통합만 선택. 이번에 구동기를 저장소에 넣어 실행 가능하게 했지만 `.github/**` 는 qa 수정 금지 → 메인 세션이 CI 단계 추가(공유 파일 변경 요청 §⑥).
2. 준비 계정의 **읽기** 허용 여부는 기준 미정의(FR-AUTH-06·ADR-0176 는 쓰기만) → 현행 200 유지(합격 기준 미정의, 결함 아님).
3. "같은 작형에서 로트 배분 판매 변형" 은 ADR-0055(로트가 있는 작형은 Core 직접 차감 판매 불가) 때문에 **같은 농가의 둘째 작형**으로 구성했다(가정).
4. 마감 409 는 저장(ADR-0157)되어 같은 키 재전송은 재오픈 뒤에도 같은 409 — 설계 의도, 프런트 `close_period` 는 4xx 후 새 키를 쓴다(다른 화면 전수는 안 함).
5. 현행 순이익은 정산 공제를 빼지 않는다(QA-D-071 대기): ④ 단언이 현행 규칙에 묶여 있으므로 결정 시 함께 변경.
6. 브라우저 IndexedDB 오프라인 큐는 실백엔드 연속 스펙에서 구동하지 않았다(큐가 보내는 동기화 API 의 재전송·충돌·마감 월 시나리오로 대체). 큐 UI 는 모의 모드 스펙(WO-423 계열) 소유.
7. 변이 점검은 W4 방식(소스 수정 없는 `monkeypatch`)이며 규칙 표면(전역 함수·모듈 속성)에 의존한다 — 함수 이름이 바뀌면 `test_w5_mutation.py` 가 먼저 AttributeError 로 알린다(조용히 통과하지 않음).
8. 테스트 날짜는 2027 고정 업무일(마감 월 규칙 시험용)이며 호출 시점 오늘 날짜에 의존하지 않는다 — 시점 의존 규칙(예: 미래일자 거부)은 이 WO 범위에 없다.

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- **CI(`.github/workflows/ci.yml`, 메인 세션)**: e2e 잡에 PostgreSQL 서비스 + `python tests/frontend/e2e/smoke/real_driver.py smoke_w5_chain.real.ts junit-fe-real-smoke.xml` 단계를 PR 조건으로 추가(QA-D-097). 필요 환경 변수 이름: `DATABASE_URL`, `TEST_DB_ADMIN_URL`(값 비기록). 임시 스키마 권한이 필요하다.
- 동결 파일(`core/**`·`main.py`·`frontend/src/shell|api/**`) 변경 요청 없음.
- WO-505/502/506: `tests/frontend/e2e/smoke/real_driver.py` 는 스펙 파일명만 바꿔 재사용 가능(`W5_MUTATE` 는 이 WO 용). 8000 포트 잠금은 구동기가 만들고 지운다(남은 잠금 없음 확인).
- WO-506: `trace_render.py --check` 가 현재 "MD가 matrix.csv와 다름"을 낸다 — 병렬 WO-501 이 `matrix.csv`/`test_cases.csv` 를 편집 중이라서이며 이 WO 의 변경이 아니다(WO-506 에서 재렌더·확인).

## ⑦ Evidence
- 커밋은 웨이브 종료 시 메인 세션. 지금은 작업 트리: `tests/qa/{w5_probes,test_w5_risk_regression,test_w5_mutation}.py`, `tests/frontend/e2e/smoke/{smoke_w5_chain.real.ts,real_driver.py}`, JUnit 은 ③ 의 경로.

## ⑧ 남은 일
- 사용자 몫: GitHub Actions 첫 실행(원격 저장소·푸시 필요), CI 단계 추가 후 PR 에서의 실제 소요 시간 확인.
- 설계 후속(기존): QA-D-071·083·084·055, 준비 계정 읽기 기준.
- 운영 `farm_db` DDL 19~29 적용·배포는 Gate 5 별도 승인(이 WO 에 포함되지 않음).
