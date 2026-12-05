# RESULT-WO-308 — 손익 profit_summary

## 1. 요약
**자기보고: 조건부 PASS(qa 미검증).** `backend/app/modules/profit/` 신규. `GET /crop-cycles/{id}/profit-summary`, `POST .../recalculate`, 공개 서비스 4종. 신규 테스트 단위 21 + 통합 95 = 116 전부 통과(0 실패·0 skip). `ruff check backend` 0, `mypy backend/app/modules/profit` 0, `python -m app.db.sweep` 고아 0. 조건: 권한 매트릭스 2건 실패는 WO-301 `cost_log_id` 해석기 미등록(내 변경 무관, 이전 RESULT와 동일).

## 2. 변경 파일 (수정 가능 경로 밖 0건)
- 신규 `backend/app/modules/profit/`: `__init__.py`, `rules.py`, `service.py`, `gates.py`, `router.py`
- 신규 `tests/backend/unit/profit/test_profit_rules_unit.py`, `tests/backend/integration/profit/{conftest,profit_fixtures,test_profit_get,test_profit_services}.py`
- 신규 보고서 `reports/junit-first-be-WO-308.xml`, `junit-first-be-WO-308-unit.xml`, `junit-it-profit.xml`

## 3. 실행 결과
- 최초 실행(구현 전): `junit-first-be-WO-308.xml` = 88 실패 + 2 수집오류(모듈·라우트 없음). 단위는 import 오류로 수집 실패.
- 구현 후: 단위 21 통과, 통합 95 통과. 검증 명령(qa·db·unit/profit·integration profit·cost·cost_allocation·settlement·payment) = 849 통과 / 2 실패(`test_every_guarded_route_allows_exactly_the_seeded_roles`, `test_farm_outsider_is_refused_on_every_guarded_route`: `POST /cost-logs` 해석기 미등록으로 400, 첫 실패에서 중단되어 profit 라우트 포함 여부는 해석기 등록 전 확인 불가).

## 4. TC 통과표
대상 BE 35건 전부 통과(테스트 이름에 TC-ID): 01-01~04·07·08·09, 02-01·02·03·06·07, 04-01·02·03·06·07, 06-01·02·05, 07-01·02·05·06, 08-01·02·03·06·07, 09-01·02·03·06·07·08. 추가: 노무 이중 집계 0(cost_log 노무 행 1개 + labor_usage 현금), 취소 행 제외, 보조금 3유형, NULL-safe(Extended 행 없음·재해 손실 이중 차감 없음), FW 403(금액 전송 포함), 준비 계정 조회, 공개 서비스, 소스 가드.

## 5. 설계 공백·불일치(가정)
1. **PERM 케이스 문구 오류**: 01-03 등은 "거부 역할 FO, FM, FW, SM, AM, CO, SA"(전 역할)이나 01-02·Permission 맵 v1.12는 PROFIT_VIEW = FO·FM·SM·AM. 맵을 따라 FW·CO·SA·타 농가·무소속만 403. qa 정정 필요.
2. **재계산 방식**: 선행 모듈 미수정 → 조회 시점 계산 + `profit_summary` 두 기준 upsert(GET·POST 모두). `recalculate_profit_summary`(= `recompute_profit` 별칭), `get_profit_summary`, `list_profit_summaries` 공개.
3. 기본 basis = MANAGEMENT(cost 모듈 기본). `basis`·`profit_basis` 둘 다 수용, 불일치·잘못된 값(빈 문자열 포함) 400 INVALID_QUERY. 응답에 `by_basis`(두 기준)·`basis_comparison` 포함.
4. 총매출 = 취소 제외 판매(PENDING 포함) 합계, 두 기준 동일. 확정 상태 = 살아 있는 판매 중 CONFIRMED 정산 보유 비율(0건·0 정산=PROVISIONAL, 일부=PARTIALLY_CONFIRMED, 전부=CONFIRMED).
5. 손익분기(ADR-0101): CONFIRMED 판매만, 실현 단가 = 확정 정산금액(없으면 판매금액) ÷ 수량. 불가 사유 코드 NO_CONFIRMED_SALES / ZERO_QTY / NO_COST(총비용 ≤ 0) / NON_POSITIVE_PRICE. ADR-0101 §5의 "판매 전 예상값(목표수확량×상품화율)"은 케이스(04-07·09-08: null+사유)와 달라 케이스를 따랐다(미구현).
6. 목표 대비: 수확량 = 살아 있는 `raw_harvest_qty` 합(단계 미정의라 원물 선택), 수익 = 선택 기준 순이익, 편차 = 실적−목표, % 소수 1자리, 목표 0이면 % null, 목표 없으면 `TARGET_NOT_SET`+"목표 미설정".
7. `loss_factors`는 `[]`(WO 지시; 명세 §13 예시는 객체형 — 설계 후속 정리 필요). Extended 테이블은 읽지 않음(소스 가드 테스트).
8. POST recalculate는 0.5.3 금전 목록 밖·상태 불변(파생값만 기록)이라 일반 라우트(Idempotency-Key 없음). 조회 허용에 준비 계정 차단 없음(확정 API가 아님).
9. 금액 반올림 소수 2자리 half up, 수익률 소수 1자리 half up.

## 6. 공유 파일 변경 요청·다음 WO 메모
- **재계산 훅**: 현재 read-through로 정확성 보장, 훅 불필요. 저장 행을 쓰는 WO-309(대시보드)는 `profit.list_profit_summaries`로 조회하면 항상 최신. 쓰기 모듈 훅은 필요 시 후속 소규모 WO.
- **qa World.ids**: 경로 파라미터 `crop_cycle_id`(기존 해석기 사용). 케이스 데이터: stocked 작형 + `POST /sales-logs`→confirm→`/sales-logs/{id}/settlement`, 비용·보조금은 cost_log 행. 권한: GET·POST = PROFIT_VIEW → FO·FM·SM·AM 허용, 나머지 403.
- WO-310(마감)·WO-309: 공개 함수만 import.

## 7. Evidence
커밋은 웨이브 종료 시 메인 세션.

## 8. 남은 일
qa 독립 검증(WO-316), PERM 케이스 정정(§5-1), `loss_factors` 형태·ADR-0101 §5 예상값 결정, 필요 시 쓰기 모듈 재계산 훅.
