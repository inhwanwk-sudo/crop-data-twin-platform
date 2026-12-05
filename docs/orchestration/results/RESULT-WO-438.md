# RESULT-WO-438 — 대시보드 성능 개선(QA-D-100·101, ADR-0183)

## ① 요약
`GET /dashboard/metrics`·`GET /dashboard/worker`를 작형별 반복 조회·`profit_summary` UPSERT 없이 농가 단위 일괄(배치) 조회로 재작성했다. 응답 필드·값·정의는 그대로다(손익 기준 CASH/MANAGEMENT, 보조금 별도, `loss_factors` 참고, FW 금액 비노출). 작형 20→200에서 SQL 문장 수는 **13개로 동일**, 쓰기 0, `profit_summary` 불변. 사전 점검(k6 대시보드, 시드 사용자 500·농가 200·작형 1,195, 대농가 200작형, 워커 2) **p95 60,001 ms(타임아웃) → 252 ms**(한도 3,000 ms, 5xx·오류 0, 17.3 req/s). 정식 판정은 WO-504 재호출 qa(혼합 부하 LOAD 포함)이며 이 수치는 참고값이다. DDL 30은 필요 없어 만들지 않았다.

## ② 변경 파일
- 대시보드: `backend/app/modules/dashboard/service.py`(재작성), `repo.py`(문서 문구만).
- 소유 모듈에 공개 배치 함수 추가(각 `__init__.py` 내보내기 포함, 읽기 전용):
  `cost.cost_totals_of_cycles`, `labor.labor_cash_of_cycles`, `subsidy.subsidy_breakdowns_of_cycles`, `sales.sales_totals_of_cycles`, `settlement.settlement_totals_of_cycles`, `payment.received_amounts_of_cycles`, `harvest.marketable_qty_of_cycles`, `disaster.disaster_losses_of_cycles`, `storage.loss_factors_of_cycles`, `work_plan.list_plans_of_cycles`.
- `profit`: `figures_from_totals`(기존 `rules.figures` 산식 그대로, 읽기·저장 없음), `confirmation_of_counts`, 배치 훅 `register_loss_factors_batch_provider` / `loss_factors_of_cycles`. `storage/__init__.py`가 import 시 훅 등록. 기존 `get_profit_summary`·`recalculate`·`list_profit_summaries`는 **동작 불변**(저장 UPSERT는 여기서만).
- 테스트: 신규 `tests/backend/integration/dashboard/test_dashboard_perf_wo438.py`(5건). 기존 단언 약화 없음; 한 곳만 확장: `tests/backend/integration/harvest/test_harvest_services.py`의 "공개 API는 정확히 문서화된 집합" 기대 집합에 신규 공개 함수 `marketable_qty_of_cycles` 1개 추가(정확 일치 단언은 그대로).
- 증거: `reports/junit-first-WO-438.xml`(선), `reports/junit-WO-438.xml`(후), `reports/wo438-regress.log`, `reports/perf-wo438/`(k6 사전 점검 요약 JSON·env·JUnit 2회). WO-504 증거(`reports/perf/`, `reports/junit-nfr-perf.xml`)는 측정 중 덮어써지지 않도록 백업 후 복원했고 바이트 단위로 같음을 확인했다.

## ③ 설계 결정(권장안, 질문 없이 진행)
1. 집계 SQL을 `dashboard` 안에 두려 했으나 기존 테스트 TC-FR-PROFIT-03-06(PD-33)이 대시보드의 `cost_log`·`sales_log`·`settlement_log`·`payment_log`·`labor_usage` 직접 조회를 금지한다. 단언을 건드리지 않고, **소유 모듈의 공개 배치 함수**로 SQL을 옮겼다(읽기 전용, 각자 단건 함수와 같은 조건).
2. 첫 전체 회귀에서 가드 3건이 실패했다(harvest 공개 집합 1, Core→Extended import 정적 가드 2: 대시보드가 `storage`를 직접 import). 대시보드는 Extended를 import하지 않는다는 ADR-0180 원칙을 지켜 **profit 배치 훅**(단건 훅과 같은 방식)으로 해결했고, harvest는 위 기대 집합에 1개를 추가했다. qa가 이 확장을 확인해야 한다.
3. 비용 합계는 ADR-0098 포함표를 SQL로 옮겼다(취소·보조금 행 제외, 노무 행은 MANAGEMENT만, 자재는 `recognition_basis` 일치, 감가상각은 MANAGEMENT만, 노무 현금은 `labor_usage.cash_cost_amount`, 0일 사용분 제외). `total_cost = 비용 − 운영보조`, `순이익 = 매출 + 소득보조 − 총비용`은 `rules.figures` 그대로다.
4. DDL 30(인덱스 전용)은 만들지 않았다. 측정에서 목표를 충족해 인덱스가 필요하지 않았다(ADR-0183 결정 3은 "필요 시"). 판단 근거: 문장 수 13개, p95 252 ms.

## ④ 선·후 비교(문장 수)
| 항목 | 이전(QA-WO-504) | 이후 |
|---|---|---|
| 작형 200, 요청 1건 SQL 문장 | 3,406(UPSERT 400 포함) | **13**(20작형·200작형 모두 13, 쓰기 0) |
| 같은 작형 200에서 기존 per-cycle 손익 루프만 | — | 2,816(참고 측정, 같은 테스트의 출력 `WO438_STATEMENTS`) |
| k6 대시보드 p95(한도 3,000 ms) | 60,001 ms(타임아웃, 3회 모두) | **252 ms**(두 번 측정: 253·252, 5xx·오류 0) |
| 1 VU 대시보드 | 3,206 ms | 측정 안 함(위 17 req/s 처리량 하의 p95로 대체) |
- 재현: `python -m pytest tests/backend/integration/dashboard/test_dashboard_perf_wo438.py -s -k statement_count_is` 출력의 `WO438_STATEMENTS`. k6: `python tests/nfr/perf/run_k6.py --only dashboard --reps 1 --no-baseline --skip-workers-compare --keep <상태파일> --junit <임시경로>`(시드 약 7.5분, 이어서 대시보드 4분). 측정 후 임시 스키마 삭제, 고아 0, `public` 77 불변.

## ⑤ 테스트 결과
- 선 증거: dashboard+profit 187 통과(`junit-first-WO-438.xml`, 구현 전).
- 신규 5건(`@trace FR-PROFIT-03, FR-PROFIT-05`, 카탈로그 TC-ID가 없어 이름에 `wo438`): ① 두 기준(CASH·MANAGEMENT)에서 배치 수치가 작형별 `get_profit_summary`와 일치(보조금 3종+취소, 자재 CASH/MANAGEMENT, 감가상각, 노무 현금·노무 비용 행, 대기 판매), ② 대시보드 합계가 작형 손익 뷰 합과 일치·대기 판매 수 1, ③ 20→200작형 문장 수 동일(≤40)·쓰기 0·`profit_summary` 행 수·`calculated_at` 불변, ④ worker 뷰 문장 수 상수·쓰기 0, ⑤ 손익 엔드포인트는 여전히 두 기준 행을 저장.
- 기존 W3 대시보드 79건·W4 loss_factors 위젯 테스트는 수정 없이 통과.
- 회귀(후): dashboard·profit·sales·cost·harvest·close_period·work_plan·storage·disaster·labor·subsidy·settlement·payment·sales_confirm·sales_lot·cost_allocation·authz_xcut 폴더 + `tests/qa` = **2,782 통과, 실패 0**(`junit-WO-438.xml`). 첫 회귀 3,실패(위 ③-2) 해결 후 재실행한 결과다. ruff·mypy 0.

## ⑥ 한계·가정·이월
- 정식 판정은 WO-504 재호출 qa. 혼합 부하(NFR-03) LOAD 30분은 실행하지 않았다(WO 지침: 사전 점검은 대시보드만). 손익 p95(LOAD에서 2,391 ms)는 손익 엔드포인트가 불변이라 이번 변경으로는 개선하지 않는다(대시보드 혼잡이 줄면 낮아질 것으로 보지만 측정 전).
- 동작 동일성은 테스트 ①②와 기존 테스트로 보증한다. 알려진 의미 차이는 없으나 대시보드가 더는 `profit_summary`를 갱신하지 않으므로, 그 표를 읽는 다른 소비자가 있으면 오래된 값을 볼 수 있다(현재 읽는 코드 없음, ADR-0183 결정 2).
- QA-D-102(`limit` 무시)는 범위 밖(ADR-0183 결정 5).
- `docs/traceability/*` 수정 없음. Evidence 커밋은 웨이브 종료 시 메인 세션 몫(커밋·푸시 안 함).
