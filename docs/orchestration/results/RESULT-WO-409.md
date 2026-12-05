# RESULT-WO-409 — 로트 배분 판매·FIFO 제안 (FR-SALE-03, FR-SALE-08)

## ① 요약·판정
**PASS(자기보고, qa 미검증).** BE 케이스 16건 전부 통과(skip 0). 신규 테스트 193건(`tests/backend/integration/sales_lot`), 회귀(sales_lot+sales+storage+harvest+sales_confirm+profit+settlement) **1,214 통과·0 실패**. `ruff`(내 경로) 0, `mypy app/modules/sales_lot sales harvest` 0. 선실패 JUnit `reports/junit-first-WO-409.xml`(155건 중 124 실패·2 오류·29 통과 — 통과분은 권한·400 등 구현 무관 거부 경로).
- 총괄 보충 1항(W3 결함): `harvest.committed_quantity`의 로트 입고 이중 계산 수정, 선실패 테스트 포함(`test_harvest_committed_once.py`).
- 총괄 보충 2·3항: 훅(`sales.register_lot_mode`)으로 로트 처리 위임, `record_outbound`·`record_restore`·`lot_balance` 사용.

## ② 변경 파일
신규 `backend/app/modules/sales_lot/`: `__init__.py`(훅 등록·공개 함수) · `rules.py`(FIFO·합계·차이 순수 규칙) · `service.py`(핸들러·읽기·질의 파서) · `gates.py` · `router.py`(GET 2개).
**공유 파일 예외(최소 변경)**: `backend/app/modules/sales/`: `lot_hook.py`(신규: 핸들러 Protocol·`register_lot_mode`/`get_lot_mode`) · `schemas.py`(`allocations[]`·`quality_grade_detail_id` 허용, PATCH `allocations`) · `service.py`(로트 409→422, 훅 위임 create/patch/cancel, 등급 검증) · `__init__.py`(export). `backend/app/modules/harvest/service.py`(총괄 보충 1항 수정, 이 함수만).
테스트: `tests/backend/integration/sales_lot/`(conftest, sl_tcmark, create/patch_cancel/reads/harvest_committed_once, `unit/`). **W3 단언 변경 1건**: `tests/backend/integration/sales/test_sales_create.py::test_a_cycle_with_a_storage_lot_must_sell_through_lots_not_direct` — 변경 전 `409 CONFLICT` → 후 `422 UNPROCESSABLE`(사유: 케이스 SALE-03-13·API Extended §6이 후행 기준, 검증 강도 동일). 그 밖의 W3 단언 변경 없음. 기준선: 변경 전 `tests/backend/integration/sales` 269 통과.
수정 가능 경로 밖 변경 0건. `database/ddl`·core·main 미수정.

### 엔드포인트
| 메서드·경로 | 권한 | 비고 |
|---|---|---|
| `POST /sales-logs`(배분 모드) | SALES_CREATE | Core 라우트, `allocations[{storage_lot_id, allocated_qty}]`, 선택 `quality_grade_detail_id`. 판매(PENDING)+배분 N행+OUTBOUND N행 한 트랜잭션 |
| `PATCH /sales-logs/{id}` | 기존 | `allocations[]` 로트별 차이만 OUTBOUND/ADJUSTMENT(+), 빠진 로트는 0·행 유지 |
| `POST /sales-logs/{id}/cancel` | 기존 | 배분 로트마다 ADJUSTMENT(+) 복원, 배분 행 이력 유지 |
| `GET /sales-logs/{id}/allocations` | SALES_VIEW | 배분 행+로트 정보, `limit/offset/total`, `total_allocated_qty` |
| `GET /sales-logs/allocation-suggestion?crop_cycle_id=&sold_qty=` | SALES_VIEW | FIFO(입고일→created_at→lot_code→id), 읽기 전용, `shortage_qty` |

공개 서비스(`app.modules.sales_lot.__all__`): `allocations_of_sale(conn, sales_log_id)`, `suggest_allocation(conn, crop_cycle_id, sold_qty)`. `@trace FR-SALE-03, FR-SALE-08`.

## ③ 실행 명령과 최초 실행 결과
| 실행 | 명령 | 결과 |
|---|---|---|
| 기준선 | `pytest tests/backend/integration/sales` | 269 통과 |
| **선실패(저장본)** | `pytest tests/backend/integration/sales_lot --continue-on-collection-errors --junitxml=reports/junit-first-WO-409.xml` | **124 실패·2 오류·29 통과·0 skip** |
| 구현 후 | 같은 폴더 | 193 통과 |
| 회귀 | `pytest tests/backend/integration/{sales_lot,sales,storage,harvest,sales_confirm,profit,settlement} --junitxml=reports/junit-it-sales_lot.xml` | **1,214 통과·0 실패** |
| qa 하네스 | `pytest tests/qa` | 91 통과·2 실패(`test_permission_matrix` World.ids 해석기 미등록 — WO-416 몫, 첫 오류는 타 WO의 `source_id`) |
| 정적 | `ruff check`(내 경로) / `mypy` | 0 / 0 (`ruff check backend` 잔여 2건은 타 WO: market_risk E501, storage_disposal F401) |
| 정리 | `python -m app.db.sweep`(`--drop` 미사용) | 고아 스키마 목록은 병렬 WO(403·408) 활성분으로 추정 — 내 스키마는 픽스처가 정리 |

## ④ TC 통과표 (BE 16건)
| TC-ID | 판정 | 대표 테스트 |
|---|---|---|
| SALE-03-01 · 08-01 | 통과 | `test_suggestion_for_view_roles_is_fifo_with_the_shortage`(FO·FM·SM·AM) |
| SALE-03-02 | 통과 | `test_allocations_of_a_sale_for_view_roles`, 페이지·취소 후 조회 |
| SALE-03-03 | 통과 | `test_create_by_permitted_roles`(FO·FM·SM, 농가 지정 유/무) |
| SALE-03-04 | 통과 | `TestValidation`(필수·allocated_qty·항목·등급 400, 데이터 불변) |
| SALE-03-05 | 통과 | `TestIdempotency`(재생·다른 본문 409·키 없음 400·4xx 미저장·새 키 재시도 409+출고 1회) |
| SALE-03-06 · 08-02 | 통과 | `TestSuggestionAccess`(FW·CO·SA·타 농가·무소속·준비 계정 403, 변경 없음) |
| SALE-03-07 · 08-03 · 08-06 (UT) | 통과 | `unit/test_sales_lot_rules.py`(300+400 사례, 경계값·0·취소 제외·차이 계산) |
| SALE-03-10 | 통과 | `test_one_sale_takes_quantity_from_several_lots`(600/500, 400+300) |
| SALE-03-11 | 통과(합계 불일치 422·잔량 초과 409, ⑤-2) | `TestRejections`(합계 불일치·잔량 초과·중복·취소/타 작형/타 농가 로트·병렬 4건 중 1건) |
| SALE-03-12 | 통과 | `test_cancel_puts_the_stock_back…`, `test_patch_moves_only_the_difference_per_lot`, 마감·낙관적 잠금·확정 취소 |
| SALE-03-13 | 통과 | `TestLotCycleMustAllocate`(배분 없음 422, 훅 미등록 422) |
| SALE-08-07 | 통과 | `test_the_suggestion_only_reads…`(재고·행·감사 불변, 확정 POST로만 차감) |
추가: 마감 우선(월·시즌, 잘못된 배분보다 먼저), 작형 상태 409, 준비 계정 403, FW 403, 병렬 초과 판매 차단, 품질등급 변경 승인이 등록된 판매 단가·등급을 바꾸지 않는 회귀(ADR-0055).

## ⑤ 설계 공백·불일치(가정 포함)
1. **사전 불일치 1**: W3 로트 작형 409 → 422 전환(위 W3 단언 1건).
2. **사전 불일치 2(총괄 결정 반영)**: 로트 잔량 초과는 ADR-0180 §3(총괄 확정)대로 **409 CONFLICT**로 구현(`OVER_BALANCE_CODE`, 테스트 `OVER_BALANCE_STATUS`). 케이스 SALE-03-11 원문은 '배분 합계≠판매수량 / 로트 A 700kg 배분 → 422'이며, 합계 불일치·중복 로트·무효 로트는 422로 케이스와 일치하나 **잔량 초과 부분만 409로 달라** 케이스 정정이 필요(사유: 명세 §6·ADR-0180 §3이 후행 기준; 정정은 WO-416 qa).
3. **Core 격리 가드와 훅**: W3 가드 `TC-FR-SALE-06-08`(Core sales 소스에 `sales_lot_allocation`·`inventory_txn` 문자열 금지)이 있어 Core는 배분 행 존재를 직접 조회하지 못한다 → 핸들러 메서드 `has_allocations`로 질의. **한계**: 훅 미등록 환경에서는 로트 판매를 식별할 수 없어 PATCH/취소가 Core 방식으로 진행된다(앱은 라우터 자동 로드로 항상 등록되므로 실사용 불가, 단 등록을 지운 테스트 환경 한정). 신규 로트 작형 판매 422는 훅 없이도 유지.
4. 로트 배분 판매의 `sold_qty`는 Core 직접차감(`_check_remaining`)을 건너뛰고 로트 재고로만 제한(입고 한도가 수확량을 이미 보장). 로트 작형의 `remaining_sellable_qty`는 기존 정의 유지.
5. 보수적 기본값: OUTBOUND 일자=판매일(`sold_at`), 복원(ADJUSTMENT +) 일자=처리일(KST, 호출 시점). 로트 잠금은 id 순 `FOR UPDATE`. 취소 후 취소된 로트는 복원 생략. 같은 정렬 동률은 created_at→lot_code→id. `quality_grade_detail_id`는 QUALITY_GRADE_SYSTEM의 OFFICIAL/BUYER 하위 사용 중 코드만(400), Core 모드에서도 허용. 응답에 배분이 있는 판매만 `allocations` 키 포함(Core 응답 불변). 배분 없는 PATCH(수량만)·배분 합계≠수량은 422.
6. **케이스 차이**: SALE-03-03·03-04는 본문 예가 Core 모델 문구(생성기) — 로트 모드와 Core 모드 모두 검증. 케이스 추가 제안: 병렬 초과 판매, 마감 우선, 훅 미등록 422, 취소 로트 건너뜀, 등급 변경 회귀, 하네스 읽기 무기록.
7. **W3 결함 수정**: `committed_quantity`를 로트별 `GREATEST(initial_qty, ΣINBOUND)`로 변경 — 정상 로트(INBOUND≥initial)는 `ΣINBOUND`와 같고, INBOUND 없는 레거시·테스트 행은 `initial_qty`로 센다(기존 harvest 단언 `HARV-05-13` 무수정 통과).

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- 공유 파일 변경 요청 없음(core·main 미수정).
- **WO-416 World.ids 해석기**

| 경로 파라미터 | 값 만들기 | 비고 |
|---|---|---|
| `sales_log_id`(`GET /sales-logs/{id}/allocations`) | 로트 있는 작형(`storage_lot`+INBOUND `inventory_txn`)에 `POST /sales-logs`(allocations) 또는 `sales_log` 행 직접 삽입(배분 없어도 200, 빈 목록) | 기존 sales_log_id 해석기로 충분 |
| 쿼리 | `GET /sales-logs/allocation-suggestion?crop_cycle_id=<작형>&sold_qty=1` | 경로 파라미터 없음. FW·CO·SA 403 |
| 본문 | 로트 있는 작형 POST는 반드시 `allocations`(없으면 422) | 허용 역할 일반 호출이 5xx·403이 아니어야 함 |
- 라우트 린터·권한 매트릭스: 새 라우트는 `permission_code`(SALES_VIEW) 보유, 신규 권한 코드 0. WO-416 정적 검사: `sales`는 `sales_lot`를 import하지 않음(`lot_hook`만).
- 후속 WO-426(FE): 응답 `allocations[]`·`shortage_qty`·`items[].rank` 사용.

## ⑦ Evidence
`reports/junit-first-WO-409.xml`(선실패), `reports/junit-it-sales_lot.xml`(1,214 통과), `reports/baseline-WO-409-sales.log`. 커밋은 웨이브 종료 시 메인 세션(이 WO는 커밋·푸시·작업 트리 되돌리기 git 0).

## ⑧ 남은 일
- WO-416: World.ids 해석기, 케이스 정정(SALE-03-03/04 문구·SALE-03-11 상태 코드 결정 반영), 정적 의존 검사.
- 총괄: ⑤-3 한계 수용 여부.
