# RESULT-WO-504 — NFR 성능·부하 측정 (k6, 개발 PC 단일 호스트 기준) — 재측정 판정

## ① 요약 · 판정: **PASS(로컬 단일 호스트 기준) — 6건 전부 통과**
WO-438(ADR-0183, 대시보드 SQL 13문장·쓰기 0) 반영 후 같은 스크립트·시드 규모·환경(워커 2, 3회 반복, 로그인 제한 우회 없음, 기준 완화 없음)으로 `python tests/nfr/perf/run_k6.py --only dashboard,load --keep <임시 상태 파일>`을 새 스키마·새 시드로 재측정했다(11:21~12:14). QA-D-100·101은 Closed. `python scripts/nfr_gate.py` → NFR 19건 중 **15 통과**, 4 미통과(WO-505 소유 사유 있는 skip: NFR-13·15·16·WORK-01, Gate 5/6 이월). **Gate 5/6 배포 환경에서 같은 스크립트로 재측정해야 릴리스 최종 판정이 난다.** 코드·DDL·ADR·명세는 수정하지 않았다. 고아 스키마 0, 서버·k6 프로세스 없음.

## 재측정 결과
| TC-ID | 한도 | 이번 측정 | 판정 |
|---|---|---|---|
| TC-NFR-07-01-PERF 대시보드 | p95 3,000 ms | **262 · 291 · 258 ms**(엔드포인트 D01~D03 251~293), 5xx·타임아웃 0, 17.3~17.5 req/s, 1 VU 기준선 121 ms | **통과**(이전 60,001 ms) |
| TC-NFR-03-01-LOAD 혼합 20명 30분(10→15→20 TPS 각 10분) | 오류율 < 1 %, NFR-04~08 충족, 도착률 유지 | 요청 27,069건, 평균 15.0 req/s, 5xx·타임아웃 0 %, 예상 밖 상태 0 %, **누락 반복 0**, 최대 VU 20, refresh p95 16 ms·실패 0 | **통과** |
| LOAD 클래스 p95(워밍업 제외) | 읽기 2,000 / 쓰기 3,000 / 코드 1,000 / 대시보드 3,000 / 손익 5,000 | 읽기 **76**, 쓰기 **37**, 코드 **13**, 대시보드 **125**, 손익 **46**(이전 2,391) ms | 전부 충족 |
| LOAD 단계별(10/15/20 TPS) 읽기·쓰기·코드·대시보드·손익 | | 57/64/95 · 35/37/38 · 13/13/14 · 116/118/127 · 34/48/50 ms | 부하 증가에 따른 완만한 증가 |
| TC-NFR-04-01 / 05-01 / 06-01 / 08-01 | 2 / 3 / 1 / 5 초 | **첫 전체 측정값 유지**: 120 / 29 / 12 / 50 ms (3회 반복) | 통과(재측정 대상 아님: WO-438은 대시보드만 변경, 같은 클래스가 LOAD에서 재확인됨 — 부록 A) |
- LOAD 엔드포인트 최악 p95: R04(`/work-logs` 농가 전체) 272 ms, D01~D03 124~126 ms, R06 66 ms, R25 45 ms(이전 2,490 ms).
- 시드·서버: 사용자 500·농가 200·작형 1,195(대농가 200), DB 크기·행 수는 부록 A와 같은 시드 코드로 새로 생성(시드 약 8분). 환경: i7-1360P·15.7 GB·Windows 11, PostgreSQL 15.18(기본 설정), uvicorn 워커 2, k6 v2.4.0. 원자료 `reports/perf/env.json`·`summary-*.json`, JUnit `reports/junit-nfr-perf.xml`(6건; 04·05·06·08은 첫 측정값을 `junit_from_env.py`가 이월하고 설명에 표기, 07·LOAD는 이번 측정).
- 측정 격리(QA-D-104): 시작·종료 시 python·uvicorn·k6·pytest·playwright 프로세스는 러너 자신뿐. 사용자 Edge(67)·Chrome(16)·webview(24)·MCP node(5)는 유휴로 존재, 시작 시 CPU 사용률 약 27 %. 다른 에이전트·테스트는 병렬로 돌지 않았다. 따라서 수치는 보수적 방향의 잡음을 포함할 수 있다.

## 보조 확인 ③ (대시보드 동일성·`profit_summary` 불변)
- 응답 값: 대농가 200작형에서 대시보드(`scope=farm_business`) 합계가 작형별 `GET /profit-summary` 200건의 합과 정확히 일치 — CASH 총비용 1,206,445,414.37 / 매출 205,770,256.28 / 순이익 −1,000,675,158.09, MANAGEMENT 총비용 822,142,435.91 / 매출 205,770,256.28 / 순이익 −616,372,179.63, 기타수입·자산투자 0(전부 MATCH). 이전(WO-438 전) 응답 원본은 저장하지 않았으므로 "이전 값과 같다"는 직접 비교 대신, 변경되지 않은 per-cycle 손익 경로를 기준 오라클로 삼았다(WO-438 테스트 ①②와 같은 방법, 독립 재실행).
- `profit_summary`: 2,390행의 해시(id·합계·`calculated_at`)가 대시보드 호출(CASH·MANAGEMENT) 전후 동일 → 읽기 경로 쓰기 0 확인.
- 시드의 CASH 총비용이 MANAGEMENT보다 큰 것은 시드 데이터(노무 현금·관리 기준 포함 규칙) 특성이며 이번 변경과 무관.

## ⑤ 설계 공백·가정(추가분)
- 04·05·06·08은 재측정하지 않았다(변경 없는 경로). 필요하면 `--all`로 전체 재측정(약 1시간 40분).
- QA-D-102(`limit` 미적용 4개 목록)는 Open(범위 밖). 워커 수 1/2/4 비교는 이번에 반복하지 않음(대시보드가 CPU 병목에서 벗어났으므로 참고값 가치 낮음).
- 인덱스 전용 DDL 30은 필요 없었다(WO-438 문장 13개로 충족).

## ⑥ 다음 WO 메모
WO-506: NFR 게이트 15/19(남은 4건은 배포·실사용자 이월) 반영, Gate 5/6 재측정 조건 명시. 재측정 명령 `python tests/nfr/perf/run_k6.py --all`, `python tests/nfr/perf/junit_from_env.py reports/junit-nfr-perf.xml`.

## ⑦ Evidence
커밋 전. `reports/junit-nfr-perf.xml`, `reports/perf/env.json`, `reports/archive-perf-WO-504-run1/`(첫 측정 보존), `docs/orchestration/DEFECTS.md`.

---
# 부록 A — 첫 전체 측정(WO-438 이전, 2026-12-04 07:58~09:47) 원문

## ① 요약 · 판정: **FAIL (릴리스 차단 2건: TC-NFR-07-01 대시보드, TC-NFR-03-01 혼합 부하)**
6건 중 4건 통과(NFR-04 읽기 p95 ≤ 120 ms, NFR-05 쓰기 ≤ 29 ms, NFR-06 코드 ≤ 12 ms, NFR-08 손익 ≤ 50 ms), 2건 미달. 미달 원인은 대시보드(`GET /dashboard/metrics`)가 작형 200개 농가에서 요청 1건당 SQL 3,406문장(쓰기 400 포함)을 실행하는 구조다(QA-D-100, 101). **이 통과·미달은 "개발 PC 단일 호스트 기준"이며 Gate 5/6 배포 환경에서 같은 스크립트로 재측정해야 최종 판정이 난다.** 코드·DDL·ADR·명세는 수정하지 않았다. 고아 스키마 0.

## 측정 환경(재현용)
| 항목 | 값 |
|---|---|
| 하드웨어 | Intel Core i7-1360P(12코어·16스레드), 메모리 15.7 GB, Windows 11 Home |
| DB | PostgreSQL 15.18 로컬(shared_buffers 128MB, work_mem 4MB, effective_cache_size 4GB, max_connections 100, jit on), 임시 스키마 `test_<hex>`(DDL 001+004~029) |
| 서버 | uvicorn 포트 8104, **API 워커 2**(기본값; 1·2·4 비교는 아래), 연결 풀 기본(5+10/프로세스), Python 3.12.10 |
| 부하 | k6 v2.4.0(`D:\WKS\tools\k6\...\k6.exe`, 저장소 밖), 같은 PC에서 실행 |
| 격리 | 시작·종료 시 python·uvicorn·pytest·playwright·k6 프로세스는 러너 자신 외 없음(러너가 있으면 무효 처리). 사용자 Edge·Chrome·MCP node 프로세스는 유휴로 떠 있었음(QA-D-104, `reports/perf/env.json`) |
| 기간 | 2026-12-04 07:58~09:47(전체 1회) |

## 시드 규모와 전제 NFR 표(NFR-01·02·10·12)
| 전제 | 기준 | 시드·부하 규모 | 비고 |
|---|---|---|---|
| NFR-01 사용자 | 500 | app_user 500(20명 부하용, 역할 FO2·FM5·SM4·AM4·FW5) | |
| NFR-02 농가 | 200 | farm_business 200 | |
| 작형 | 농가당 평균 5+, 한 농가 200 | 1,195개(대농가 200, 나머지 199농가×5); 대농가에 비용 약 1,500행·판매 150건짜리 "대량 작형" 10개 | |
| 행 수 | | work_log 17,950, cost_log 28,660, sales_log 4,250, settlement 2,125, payment 1,462, harvest 1,595, audit_log 46,610, profit_summary 2,390(앱 재계산 함수로 생성, 17초), notification_log 1,200 | |
| NFR-10 월 요청량 50만(≈0.2 req/s) | | 부하 10~20 TPS는 이를 훨씬 상회하는 보수적 값 | |
| NFR-12 DB 1~10 GB | | 시드 후 39.4 MB(감사 로그 11 MB, 비용 8 MB, 작업일지 7 MB가 상위). 선형 외삽 시 1 GB ≈ 시드의 25배 규모(작형 약 3만 개 상당) — 1 GB는 만들지 않음 | |
시드 경로: 사용자·농가·필지·작형은 일괄 INSERT(`execute_values`), 대량 행은 `generate_series` SQL, `profit_summary`는 앱의 `recalculate_profit_summary` 호출. `crop_cycle_id` CHECK(ADR-0159)와 충돌 없음(앱 형식으로 직접 생성). 시드 시간 약 443초(감사 로그·작업일지 INSERT가 행당 약 2~4 ms로 느림).

## ② 변경 파일 (수정 가능 경로 밖 0건)
`tests/nfr/perf/`: `seed.py`, `perfenv.py`, `run_k6.py`, `junit_from_env.py`, `endpoints.json`, `endpoints.md`, `k6/{lib,perf_read,perf_write,perf_code,perf_dashboard,perf_profit,load_mixed}.js` · `docs/orchestration/DEFECTS.md`(QA-D-100~104 추가) · `docs/orchestration/results/RESULT-WO-504.md`·`QA-WO-504.md` · `docs/orchestration/wo/WO-504.md`(진행 로그) · 산출물 `reports/junit-nfr-perf.xml`, `reports/junit-first-WO-504.xml`, `reports/perf/*`(요약 JSON·`env.json`·`workers-compare/`).

## ③ 실행 명령과 최초 실행
- `k6 version` → v2.4.0. `python tests/nfr/perf/run_k6.py --all --first --keep <임시 상태 파일>` → 3회 반복 × PERF 5 + LOAD 1(30분: 도착률 10→15→20 TPS 각 10분, 최대 VU 20) + 1 VU 진단 기준선. `python tests/nfr/perf/junit_from_env.py reports/junit-nfr-perf.xml reports/junit-first-WO-504.xml`(`env.json` 에서 JUnit 재생성; 대시보드 타임아웃을 '무효'가 아니라 '실패'로 판정하도록 러너 규칙을 정정한 뒤 재생성). `python scripts/nfr_gate.py` → NFR 19건 중 13 통과, 6 미통과(이 WO 소유 2: LOAD·대시보드, WO-505 소유 skip 4).
- **최초 실행**: 코드를 바꾸지 않았으므로 `junit-first-WO-504.xml` 은 최종과 같은 내용(통과 4·실패 2·skip 0). 단 **첫 시도는 하네스 결함(QA-D-103: PATCH 값 동일 → 400)으로 쓰기 1회 후 중단·폐기하고 시드부터 다시 측정**했다. 최종 수치는 모두 두 번째 시도다.
- 합격 규칙: 5개 PERF는 3회 반복 모두 p95 ≤ 한도(최악값 보고), 5xx·타임아웃률 < 1 %, 예상 밖 상태(4xx) < 1 %. 오류율은 5xx·타임아웃·연결 오류만(의도한 4xx 제외). 첫 60초 워밍업은 집계 제외. LOAD: 오류율 < 1 %, 도착률 유지(누락 반복 0), 클래스별 p95 한도, refresh 실패 0.

## ④ TC 통과표 (3회 반복 최악값; 안정 구간 180초)
| TC-ID | 한도 | 반복별 p95(ms) | 최악 | 5xx/타임아웃률 | 처리량 | 판정 |
|---|---|---|---|---|---|---|
| TC-NFR-04-01-PERF 일반 조회(27개 엔드포인트, `limit=500` 포함) | 2,000 | 110 · 106 · 120 | **120** | 0 | 19.4 req/s | **통과** |
| TC-NFR-05-01-PERF 등록·수정(7 조작) | 3,000 | 29 · 28 · 29 | **29** | 0 | 15.6 req/s | **통과** |
| TC-NFR-06-01-PERF 코드·기준정보(6개) | 1,000 | 11.7 · 11.8 · 12.1 | **12** | 0 | 19.7 req/s | **통과** |
| TC-NFR-07-01-PERF 대시보드(연 단위, 작형 200) | 3,000 | 60,001 · 60,001 · 60,001 | **60,001** | 59.7 · 70.4 · 79.1 % (타임아웃) | 0.37 req/s | **실패** |
| TC-NFR-08-01-PERF 손익(작형 200 순회) | 5,000 | 50 · 38 · 37 | **50** | 0 | 16~19.5 req/s | **통과** |
| TC-NFR-03-01-LOAD 혼합 20명 30분 | 아래 | — | — | 전체 0.55 %(대시보드 30 %) | 14.6 req/s 평균 | **실패** |
- 1 VU 기준선(진단, 게이트 아님) p95: 읽기 56 ms, 쓰기 33 ms, 코드 10 ms, **대시보드 3,206 ms(1명일 때도 한도 초과)**, 손익 54 ms.
- 읽기 PERF 엔드포인트별 최악 p95: R04(`/work-logs` 농가 전체, limit 없음 8,000건) 275 ms, R26 157 ms, R06 106 ms, R10 94 ms — 27개 모두 개별로도 2초 이내. 쓰기는 W03·W05 33 ms. 손익은 대량 작형 p95 반복1 2,928 ms·반복2·3 49 ms(반복1은 직전 대시보드 타임아웃 요청의 서버 잔여 처리 영향으로 추정, 클래스 p95는 50 ms).
- LOAD 클래스별 p95(ms, 한도): 읽기 228(2,000), 쓰기 124(3,000), 코드 93(1,000), 손익 2,391(5,000), **대시보드 60,001(3,000)**; 단계별(10/15/20 TPS) 읽기 179/193/266, 쓰기 53/63/177, 코드 13/45/159, 손익 2,221/2,657/2,433; refresh p95 106 ms·실패 0; 요청 26,686건; **누락 반복 378(도착률 유지 실패)**; 최대 VU 20. 읽기 중 `R25 unit-cost` p95 2,490 ms(한도 근접, 대시보드 혼잡의 영향으로 추정).
- 혼합 비율(읽기 60·코드 10·쓰기 18·손익 7·대시보드 5 %)은 측정 계획자의 가정이다.
- 워커 수 참고(축소 실행 1회, 게이트 아님): 워커 1/2/4에서 읽기 p95 251/163/146 ms, 대시보드 42.5/24.8/43.8초, 손익 2.4/2.6/2.4초(대시보드 직후라 오염) — 워커를 늘려도 대시보드는 개선되지 않았다. 원본은 `reports/perf/workers-compare/`.

## ⑤ 설계 공백·불일치·가정
1. **QA-D-100(High)**: 대시보드 요청 1건 SQL 3,406문장(쓰기 400), 동시 8건이 정확히 직렬(+3.2초씩), DB 대기 없음 → 파이썬 CPU 병목. 수정 후보(B-4): 사전 집계 읽기·읽기 경로 UPSERT 제거·작형별 조회 일괄화·인덱스 점검. `dashboard_metric` 표는 쓰는 코드가 없다.
2. **QA-D-101(High)**: 혼합 부하 미달(대시보드·누락 반복 378·손익 p95 상승).
3. QA-D-102(Medium): `limit` 미적용 목록 4개(정의 없음 항목 포함). QA-D-103(Low, Closed, 하네스), QA-D-104(Info, 측정 한계).
4. 가정: 합격은 클래스 p95(WO 지시)이며 엔드포인트별 p95는 보조 보고. 가상 사용자 1명 = 고정 사용자(PROFIT_VIEW 없는 역할은 대시보드·손익 PERF에서 허용 역할 토큰을 빌려 씀; LOAD는 빌리지 않고 역할이 못 쓰는 종류는 읽기로 대체). 로그인은 러너가 4초 간격(분당 15회)으로 20명을 한 번씩 했고 제한을 우회하지 않았다. 토큰 갱신은 부하 중 VU가 12분 후 수행·측정했다.
5. NFR-18은 TC-NFR-15-01 소유(WO-505)로 중복 소유하지 않음. matrix 상태 열은 FR이 아니므로 변경 없음.

## ⑥ 공유 파일 변경 요청 · 다음 WO 메모
- **수정 WO 요청(B-4, backend)**: 대시보드 N+1·읽기 UPSERT 제거, 사전 집계(아키텍처 §11, DDL이면 ADR + DDL 30 초안은 메인 세션). 수정 후 `python tests/nfr/perf/run_k6.py --only dashboard,load` 재측정(손익·읽기도 영향 확인).
- WO-506: 최종 판정에 "로컬 단일 호스트 기준 통과 4건, 미달 2건, Gate 5/6 재측정 필요" 반영. `reports/perf/env.json` 이 환경·원자료. CI에 k6를 넣으려면 `K6_EXE` 환경 변수로 경로를 준다.
- 큰 이월 없음. 총괄은 시드가 약 7분 걸리므로 재측정 시간(PERF 약 1시간 + LOAD 31분 + 시드·로그인 약 10분)을 고려.

## ⑦ Evidence
커밋 전(웨이브 종료 시 메인 세션 커밋). 근거 파일: `reports/junit-nfr-perf.xml`, `reports/junit-first-WO-504.xml`, `reports/perf/env.json`, `reports/perf/summary-*.json`, `docs/orchestration/DEFECTS.md`.

## ⑧ 남은 일
QA-D-100·101 수정 WO 후 재측정, Gate 5/6 배포 환경 재측정, QA-D-102 상한 결정, 브라우저 등 배경 프로세스가 없는 환경에서 재확인.
