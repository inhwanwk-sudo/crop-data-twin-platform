# RESULT-WO-316 — W3 백엔드 독립 검증(증분) + Core 교차 의존 NULL-safe 점검

## ① 요약·판정
**조건부 PASS (qa 독립 재실행).** W3 백엔드 WO-301~312 의 Core 범위 BE 케이스 312건(FR-AUTH-25=W5, FR-SALE-03·08=W4 제외)이 독립 재실행에서 모두 통과, 독립 교차 테스트(`tests/qa/test_w3_gate.py`) 통과, 변이 검증 10/10 실패 확인, 케이스 정정·재지정·추가 74행(1,575 → 1,585), 하네스 확장(권한 매트릭스 2건 실패 해소), sweep 고아 0, 운영 `public` 불변(77 기본 테이블, 메타데이터 조회만).
- **조건**: ① QA-D-072 백엔드 전체 단일 프로세스 실행은 연결 100개 소진으로 뒤쪽 976건이 설정 오류(최초·격리 재실행 모두) — 폴더별 분리 실행은 전부 통과 ② QA-D-068 `trace_check` Core 결함 15건: 낡은 JUnit 3개를 archive 로 옮기면 0(아래 ⑥) ③ QA-D-066 승인 대기 403 vs 빈 목록 설계 결정 ④ QA-D-067 profit-summary N+1.
- **정지 조건**: 해당 없음(3회 FAIL 없음, public 불변 위반 없음 — 단 아래 ⑤ 의 의도치 않은 public 읽기 1건 자기 보고, 고아 스키마 0, Core 의 Extended 부재 실패 없음).
- 상세: `results/QA-WO-316.md`(부록에 정정 전 원문).

## ② 변경 파일 (수정 가능 경로 안만)
- `tests/qa/test_permission_matrix.py`(수정: World.ids W3 7종·`Idempotency-Key`·본문·W3 라우트 포함 단언), `tests/qa/route_lint.py`·`test_route_lint.py`(수정: 금전 비용 5 라우트·W3 19 라우트 고정), `tests/qa/test_w3_gate.py`(신규 11건)
- `docs/traceability/test_cases.csv`(정정·재지정·PD-17·추가; 스크립트로만), `docs/traceability/matrix.csv`(상태 열만, `trace_check --write`), `docs/TRACEABILITY_MATRIX.md`(`trace_render` 산출)
- `docs/orchestration/DEFECTS.md`, `docs/orchestration/results/RESULT-WO-316.md`·`QA-WO-316.md`·`QA-WO-316-case-corrections.py`·`QA-WO-316-pd17-retarget.py`·`QA-WO-316-case-additions.py`
- `reports/junit-first-WO-316.xml`·`junit-first-WO-316-run2.xml`·`junit-be-final-w3.xml`·`junit-be-final-w3-1..5.xml`(내 산출물)
- 수정 가능 경로 밖: `docs/orchestration/wo/WO-316.md` 진행 로그 5줄(WO 본문이 지시) 외 0건. 구현 코드·DDL·ADR·명세 변경 0.

## ③ 실행 명령과 최초 결과
- `python -m pytest tests/backend tests/qa -p no:cacheprovider --junitxml=reports/junit-first-WO-316.xml` → **3980 통과 · 3 실패 · 965 오류 · 0 skip**(24분 49초). 실패 3 = `test_settlement_idempotency` 병렬 새 키(응답 [409,409,500,500]), 오류 965 = 설정 단계 `UnicodeDecodeError`(DB 연결 거절 메시지가 cp949).
- 격리 재실행(`--tb=short`, 다른 DB 작업 없음) `reports/junit-first-WO-316-run2.xml` → 3981 통과 · 3 실패 · 976 오류 · 1 xfail — 같은 폴더(signup 이후, settlement 병렬 3건, tests/qa 일부)에서 재현. 원인: 실행 중 `pg_stat_activity` 47 → 59 → 65 연결로 단조 증가(QA-D-072).
- 분리 재실행(폴더 5묶음, 각자 프로세스): settlement 200, signup·subsidy·user_admin·user_role·variety·verification 392, work_log·work_log_edit 269, work_log_photo·work_log_sync·work_plan 264, tests/qa 83 + 1 xfail → **전부 통과**. 합본 `reports/junit-be-final-w3.xml` 4961건: 4960 통과 · 0 실패 · 0 오류 · 1 xfail(QA-D-067).
- `ruff check backend tests/qa` 0, `mypy app` 0(235 파일), `ruff check .` 238건(QA-D-069), `python -m app.db.sweep` 고아 0(`--drop` 0), `python scripts/trace_render.py --check` 일치.
- 보안 메모: 최초 JUnit 이 pytest 기본 `--tb=auto` 때문에 DB 관리자 비밀번호를 1,014곳에 기록해, 값을 `REDACTED` 로 치환했다(값은 어디에도 옮겨 적지 않음). 이후 실행은 `--tb=short`. 다른 보고서에는 같은 노출이 없음(`reports/*.xml` 검색).

## ④ TC 통과표
| 구분 | 건수 | 결과 |
|---|---|---|
| W3 Core BE 케이스(COST·HARV·SALE-01/02/04/05/06/07·SETTLE·PROFIT·AUTH-19~24·WORK-09·EQUIP-02/03·MATERIAL-03·LABOR-02/03) | 312 | **312 통과**(합본 JUnit + 낡은 JUnit 3개 제외) |
| 제외: FR-AUTH-25 BE 92(W5, MASTER_PLAN 결정 3), FR-SALE-03 11·SALE-08 5(W4 Extended) | 108 | 미작성(일정대로) |
| 신규 `tests/qa/test_w3_gate.py` | 11 | 10 통과 + 1 strict xfail(QA-D-067) |
| 변이 검증 | 10 | 10 모두 해당 테스트 실패(구현을 무력화하면 잡힘) |
| 마감 잠금 전수(독립 재현) | 20셀 | 20 모두 409 CLOSED_PERIOD + 재오픈 안내 + 불변 |
| 케이스 정정·재지정·추가·PD-17 | 39 + 25 + 10 | `QA-WO-316.md` §6, 원문은 부록 |

## ⑤ 설계 공백·불일치·가정 (메인이 PENDING_DECISIONS 에 올려 주세요)
1. **QA-D-066**: ADR-0063 항목 4("승인 권한이 없으면 빈 목록, 403 아님") vs 라우트 린터 R3(모든 라우트 권한 선언) — 현행 FW·CO·SA 403. 선택지 (a) ADR 개정 (b) 인라인 권한(W1 선례)으로 빈 목록. 케이스는 현행으로 정정해 두었고 결정 후 재정정.
2. **QA-D-071**: 손익 순이익이 정산 공제(수수료·운송비·기타공제)를 빼지 않는다(FR-PROFIT-01 예시 문장대로). 농가가 손에 쥔 금액과 어긋날 수 있다 — 공제를 비용으로 볼지 결정 필요.
3. **PROFIT-05-05 등**: FW 대시보드는 `/dashboard/worker`(WORK_LOG_VIEW)로 분리됨을 케이스에 반영. 화면 명세 SCR-HOME-PC-01 은 이 FW 경로를 모른다 → FE WO-325 가 호출 경로를 정해야 함(설계 후속).
4. **API명세 §11 HARV 422 표기**: 구현은 400 VALIDATION_FAILED(§0.5.2). 명세 문구 정정 필요(설계 후속).
5. **프로브 설계**: 권한 매트릭스는 상태를 바꾸지 않는 프로브 행(취소된 판매·정산 등)을 쓴다 — 판단 대상은 403 대 비403 뿐이라 준비 계정·확정 흐름 등은 `test_w3_gate.py` 가 맡음.
6. **자기 보고(규칙 위반 1건)**: NULL-safe 실험에서 Extended 테이블을 임시 스키마에서 DROP 하자 `search_path=<schema>,public` 폴백으로 쿼리가 **public 의 같은 이름 테이블을 읽었다**(`storage_lot`·`sales_lot_allocation`·`inventory_txn`, 읽기 전용 SELECT, 반환 행 0, 쓰기·DDL 없음). 의도하지 않았고 이후 반복하지 않았다. 부재 시 동작은 결함 QA-D-070(수용)으로 정적 분석만 남김. **권고**: 테스트 연결의 `search_path` 에서 `public` 폴백을 PostGIS 함수 해석에만 쓰도록 좁히는 것(core/db.py, 메인 결정)은 W5 보안 점검 항목으로 올릴 만하다.
7. **WO-233 FM 하루 환산 시간 계약 변경(LABOR-04-06·07-04)** 정당성: ADR-0177 §5 가 Accepted 이며 케이스 ID 유지, 비허용 역할 차단 단언 유지 → **정당**, 케이스 재지정(Redefined)으로 문서화.

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- **메인(수정 가능 경로 밖)**: ① 낡은 중간 JUnit 3개를 archive 로 이동 — `mv reports/junit-it-close_period.xml reports/junit-it-close_period-only.xml reports/junit-it-settlement-run1.xml reports/archive-selfreports/` (그 뒤 `python scripts/trace_check.py` 결함 0 확인; 이미 같은 계산으로 matrix 상태를 갱신해 두었음) ② QA-D-072: 폴더별 세션 `world` 의 엔진·관리자 연결 해제 또는 CI 를 폴더 매트릭스로 분할, 앱 엔진 `pool_size` 제한, 연결 실패 메시지 디코딩 보호(`PGCLIENTENCODING`), CI JUnit 에 `--tb=short` ③ QA-D-066 결정 ④ QA-D-067 profit-summary 판매 상태 조회 일괄화(backend-developer) ⑤ QA-D-069 결제·정산 테스트 `ruff --fix`(backend-developer).
- **WO-308 후속(선택)**: 테스트 TC-ID 접미사를 정의 레벨에 맞추면 추가한 10행과 중복이 정리된다(필수 아님).
- **다음 WO**: WO-321~327(FE) 는 PD-17 재지정 결과(`QA-WO-316.md` 부록 B)를 기준으로 화면을 구현·증명한다. SCR-HOME-PC-01 승인 카드는 `/approvals/pending` 403(FW·CO·SA)을 처리해야 한다(QA-D-066). 개별 FR Done 은 커밋 Evidence 후(`w3_fill_evidence`) — 보류 사유 없음, 다만 FR-COST-04 는 FE(SCR-COST-02) 케이스 증명 후.

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션. 증거 파일: `reports/junit-first-WO-316.xml`(최초 실행), `junit-first-WO-316-run2.xml`(격리 재실행), `junit-be-final-w3-1..5.xml`·`junit-be-final-w3.xml`(분리·합본), 변이 검증 로그(스크래치패드, QA-WO-316 §3 표).

## ⑧ 남은 일
- 메인: ⑥ 의 ①~⑤ 조치 + PENDING_DECISIONS(⑤ 1·2·3·4·6).
- qa(WO-329 W3 게이트 최종): FE 층(SCR-COST/HARV/SALE/SETTLE/PROFIT/CLOSE/HOME) 실백엔드 E2E, QA-D-057 FE·QA-D-064 확인, uvicorn 실서버 스모크, `trace_check` 실제 결함 0 재확인(JUnit archive 후), NFR 측정.
