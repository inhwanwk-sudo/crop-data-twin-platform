# NFR 성능·부하 측정 엔드포인트 집합 (WO-504)

기계 판독본은 `endpoints.json`이다. 이 문서는 선정 근거를 적는다. 경로의 `{farm}`·`{cycle}`·`{heavy}`·`{crop}`은 시드 매니페스트에서 채우고, 역할별 접근 여부는 **가정하지 않고** 실행 직전 사전 점검(역할별 실제 호출, 200만 허용)으로 결정한다(`run_k6.py preflight`). 사전 점검 결과(역할 x 엔드포인트)는 `reports/perf/env.json`의 `read_access`·`write_ops`에 남는다.

## 선정 원칙
1. 화면이 실제로 호출하는 목록·상세·요약 GET만 쓴다(근거: 프런트 `features/*/api.ts`, API 명세 Core v1.26 §화면 대응, 화면 설계 명세 59 화면의 'API 호출' 각주). 명세에 없는 호출은 넣지 않는다.
2. **최대 페이지 크기 `limit=500`**을 쓰는 목록은 그 값으로 호출한다(QA-WO-329 §9 목록 500행 상한 점검). `limit`이 없는 목록(작업일지·작업계획·수확·정산)은 화면이 보내는 그대로(필터만) 호출하므로 농가 전체 행이 한 번에 내려온다 — 이것이 실제 사용 조건이다.
3. 금전 API(POST/PATCH 비용·판매·수확)는 `Idempotency-Key`를 보낸다(ADR-0059). 사진 업로드는 NFR-09 소유라 제외한다.
4. 쓰기 대상은 농가의 정렬 순서 100번 이후 작형(대량 작형 10개 제외)이라 읽기 측정 대상 데이터를 거의 바꾸지 않는다(판매 수량 0.1kg 단위로 판매가능 잔량 안에 머문다).

## NFR-04 일반 조회 (class `read`, 27개, 한도 p95 2초)
| ID | 화면 | 경로 |
|---|---|---|
| R01 | SCR-CYCLE-01 | `GET /crop-cycles?farm_business_id&limit=500` |
| R02 | SCR-CYCLE-02 | `GET /crop-cycles/{id}` |
| R03 | SCR-FIELD-01 | `GET /fields?limit=500` |
| R04 | SCR-WORK-01(농가 전체) | `GET /work-logs?farm_business_id` (limit 없음 — 대농가 8,000건 이상) |
| R05 | SCR-WORK-01·MATERIAL·EQUIP | `GET /work-logs?crop_cycle_id` |
| R06 | SCR-PLAN-01 | `GET /work-plans?limit=500`(서버는 limit 미적용) |
| R07 | SCR-HOME | `GET /work-plans/overdue` |
| R08 | SCR-PLAN-01 | `GET /work-plans/kpi?crop_cycle_id` |
| R09 | SCR-COST-01 | `GET /cost-logs?crop_cycle_id={대량 작형}&limit=500` |
| R10 | SCR-COST-01 | `GET /cost-logs/summary?crop_cycle_id={대량 작형}` |
| R11 | SCR-HARVEST-01 | `GET /harvest-logs` |
| R12 | SCR-SALE-01 | `GET /sales-logs?crop_cycle_id={대량 작형}&limit=500` |
| R13 | SCR-SALE-01 | `GET /sales-logs/channel-summary?crop_cycle_id` |
| R14 | SCR-SETTLE-01 | `GET /farm-businesses/{id}/settlements?limit=500` |
| R15 | SCR-HOME | `GET /approvals/pending` |
| R16 | SCR-NOTIF-01 | `GET /me/notifications?limit=100` |
| R17 | SCR-MATERIAL-01 | `GET /materials/stock` |
| R18 | SCR-LABOR-01 | `GET /labor/cost-summary?crop_cycle_id` |
| R19~R24 | Extended 6 화면 | growth-observations·pest-logs·disaster-logs·quality-tests·storage-lots·market-risks (`limit=500`) |
| R25 | SCR-PROFIT-01 | `GET /crop-cycles/{id}/unit-cost` |
| R26 | SCR-HOME | `GET /dashboard/worker` |
| R27 | SCR-ACCOUNT-02 | `GET /farm-businesses/{id}/members` |

## NFR-05 등록·수정 (class `write`, 7개 조작, 한도 p95 3초)
W01 `POST /work-logs`, W02 `PATCH /work-logs/{id}`(사유), W03 `POST /cost-logs`(멱등), W04 `PATCH /cost-logs/{id}`(멱등·낙관적 잠금·사유), W05 `POST /sales-logs`(멱등), W06 `PATCH /sales-logs/{id}`(멱등·낙관적 잠금·사유), W07 `POST /harvest-logs`(멱등). PATCH는 같은 가상 사용자가 앞서 만든 행을 고친다.

## NFR-06 코드·기준정보 (class `code`, 6개, 한도 p95 1초)
`GET /code-details`, `/code-categories`, `/crops`, `/crops/{id}/varieties`, `/work-codes`, `/nav-menu-items`.

## NFR-07 대시보드 (class `dashboard`, 한도 p95 3초)
`GET /dashboard/metrics`(연 단위 period=2026) 3종: scope farm_business / crop(basis CASH) / field(basis MANAGEMENT). PROFIT_VIEW 보유 역할(FO·FM·SM·AM)만. 대농가(작형 200개)를 대상으로 한다.

## NFR-08 손익분석 (class `profit`, 한도 p95 5초)
`GET /crop-cycles/{id}/profit-summary` 를 대농가 작형 200개 전체에 대해 가상 사용자별 다른 시작점에서 순회(균등 커버리지). 대량 작형 10개(작형당 비용 약 1,500행·판매 150건)는 태그 `kind:heavy`로 따로 p95를 낸다.

## 혼합 시나리오 (LOAD)
읽기 60 % · 코드 10 % · 쓰기 18 % · 손익 7 % · 대시보드 5 %(역할이 쓸 수 없는 종류는 읽기로 대체). 이 비율은 **측정 계획자의 가정**이다(PRD NFR-03·11은 사용자 20명·10~20 TPS만 정하고 비율을 정하지 않음). 도착률 10 → 15 → 20 TPS를 각 10분씩 30분, 최대 가상 사용자 20, 첫 60초 워밍업은 `phase:warm`으로 표시해 집계에서 제외한다.
