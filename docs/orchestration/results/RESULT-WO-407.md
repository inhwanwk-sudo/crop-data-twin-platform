# RESULT-WO-407 — 저장 로트·재고 사건·손실 연계 (FR-STORE-01, 02, 03)

## ① 요약·판정
**PASS(자기보고, qa 미검증).** BE 케이스 23건 전부 통과(skip 0), 신규 테스트 188건, 관련 회귀 1,637 통과·0 실패(storage·profit·dashboard·disaster·harvest·sales·tests/backend/db·unit), `ruff`(내 경로) 0·`mypy app/modules/storage profit dashboard` 0, `python -m app.db.sweep` 고아 0(`--drop` 미사용). 선실패 JUnit `reports/junit-first-WO-407.xml`(190건 중 189 실패·1 통과).
- `loss_factors`를 W3 profit·dashboard에 배선(로트·재해 행이 없으면 W3 빈 리스트 유지, `net_profit_amount` 등 모든 금액 불변을 테스트로 증명). TC-DISASTER-02-02·02-07의 손익 화면 몫(loss_factors 단언)을 본 WO에서 증명(`test_storage_loss.py`, `profit/test_profit_loss_factors.py`, `dashboard/test_dashboard_loss_factors.py`).
- 총괄 보충 3항(증빙 사진 소유 확인 훅): 함수는 만들고 테스트했으나 **import 시점 자동 등록은 하지 않았다** — ⑤-3 참조(WO-404의 기존 테스트와 충돌).

## ② 변경 파일 (수정 가능 경로 밖 0건; 아래 '공유 파일 예외'는 WO 본문이 허용)
신규 `backend/app/modules/storage/`: `__init__.py`(공개 함수·profit 훅 등록) · `rules.py`(순수 파서·SQL 잔량식) · `ledger.py`(잔량·사건 쓰기·`record_outbound`/`record_restore`) · `service.py`(로트 등록·정정·취소·조회·사건·이동·손실, `@trace FR-STORE-01/02/03`) · `gates.py` · `owner_check.py` · `router.py`(8 라우트, 자동 등록).
신규 테스트: `tests/backend/integration/storage/`(`conftest.py`·`storage_tcmark.py`·`test_storage_lots.py`·`test_storage_transactions.py`·`test_storage_loss.py`), `tests/backend/integration/profit/test_profit_loss_factors.py`, `tests/backend/integration/dashboard/test_dashboard_loss_factors.py`. 보관 JUnit: `reports/junit-first-WO-407.xml`, `reports/junit-it-storage.xml`.
**공유 파일 예외(최소 변경, 수정 직전 재읽기)**
- `backend/app/modules/profit/service.py`: `register_loss_factors_provider` 훅 + `_loss_factors` + `_present`의 `loss_factors` 인자(`net_profit_amount` 계산 무변경). `profit/__init__.py`: 훅 이름 export 1건.
- `backend/app/modules/dashboard/service.py`: `_loss_widget`(각 작형 요약의 `loss_factors` 객체 합산) + `extended.loss_factors` 한 줄.
- `docs/orchestration/wo/WO-407.md`: 진행 로그만.
W3 기존 테스트 파일·단언은 수정하지 않았다(신규 파일만 추가).

### 엔드포인트 (`/api/v1`)
| 메서드·경로 | 권한 | 요약 |
|---|---|---|
| `POST /storage-lots` | STORAGE_CREATE | 로트 + INBOUND 자동. 201 |
| `PATCH /storage-lots/{id}` | STORAGE_CREATE | `lot_code`·`location`만 + `reason` + audit, 선택 `expected_updated_at` |
| `POST /storage-lots/{id}/cancel` | STORAGE_CREATE | 패턴 A + `reason` + audit |
| `GET /storage-lots` | STORAGE_VIEW | `crop_cycle_id` 또는 농가, `limit/offset/total`, `balance_qty`·`pending_disposal_qty` |
| `GET /storage-lots/{id}/transactions` | STORAGE_VIEW | 사건 목록 + DISPOSAL 행의 `evidence_photos[{file_id, upload_channel}]` + `balance_qty` |
| `POST /storage-lots/{id}/transactions` | STORAGE_CREATE | INBOUND/LOSS/ADJUSTMENT, `reason` 필수 + audit |
| `POST /storage-lots/{id}/transfers` | STORAGE_CREATE | 출발(−)·도착(+) 2행 한 트랜잭션, audit 1행(`TRANSFER`) |
| `GET /crop-cycles/{id}/storage-loss` | STORAGE_VIEW | 손실수량·손실액·kg당 원가(`basis` 선택), FW는 금액 키 제거 |
UPDATE·DELETE 경로 없음(`inventory_txn` 불변, 테스트로 라우트 전수 확인).

### 공개 서비스 함수 (`app.modules.storage.__all__`)
`lot_balance(conn, lot_id)`, `list_lots_of_cycle(conn, cid, include_cancelled=False)`, `has_live_lot(conn, cid)`, `storage_loss_of_cycle(conn, cid, *, total_cost_amount=None, basis=None)`, `record_outbound(conn, ctx, lot_id, qty, txn_date, related_sales_log_id)`, `record_restore(conn, ctx, lot_id, qty, txn_date, related_sales_log_id, reason)`(ADJUSTMENT +), `stock_in_limit(conn, cid)`, `register_stock_evidence_check()`, `MONEY_FIELDS`. WO-408용 `record_disposal_request(conn, ctx, lot_id, qty, txn_date, reason)` / `apply_disposal_decision(conn, ctx, inventory_txn_id, approve, reason)`는 서명만 `__init__` 문서에 합의(구현은 WO-408). **수량 저장 규약**: INBOUND·OUTBOUND·LOSS·DISPOSAL는 양수(유형이 부호), ADJUSTMENT·TRANSFER는 부호 있는 값. DISPOSAL은 `approval_status='APPROVED'`만 잔량 반영.

## ③ 실행 명령과 최초 실행 결과
| 실행 | 명령 | 결과 |
|---|---|---|
| **선실패(저장본)** | `python -m pytest tests/backend/integration/storage tests/backend/integration/profit/test_profit_loss_factors.py tests/backend/integration/dashboard/test_dashboard_loss_factors.py -p no:cacheprovider --tb=short -q --junitxml=reports/junit-first-WO-407.xml` | **189 실패 · 1 통과 · 0 skip**(라우트·모듈 없음 NOT_FOUND / ModuleNotFoundError) |
| 구현 후(신규) | 같은 명령 | 188 통과(역할 파라미터화 조정으로 190→188) |
| 회귀 | `pytest tests/backend/integration/{storage,profit,dashboard,disaster,harvest,sales} tests/backend/db tests/backend/unit -p no:cacheprovider --junitxml=reports/junit-it-storage.xml` | **1,637 통과 · 0 실패 · 0 skip**(약 3분) |
| 정적 | `ruff check backend`(내 경로 0; 남은 1건은 `market_risk/service.py` E501 — 타 WO) · `mypy app/modules/storage app/modules/profit app/modules/dashboard` | 0 / 0 |
| qa 하네스 | `pytest tests/qa` | 91 통과 · 2 실패(`test_permission_matrix` World.ids 해석기 미등록 — WO-416 몫) |
| 정리 | `python -m app.db.sweep` | 고아 0 |
중간에 한 번 `profit/test_profit_services`의 W3 가드(Core가 Extended 모듈을 import하지 않음)가 실패했으나, 가드를 고치지 않고 **훅 방식**으로 구현을 바꿔 통과시켰다(⑤-1). 단일 프로세스 전체 pytest는 하지 않았다(WO-416).

## ④ TC 통과표 (BE 23건, `reports/junit-it-storage.xml`)
| TC-ID | 판정 | 대표 테스트 |
|---|---|---|
| STORE-01-01 (FO·FM·FW) · 01-02 (필수·형식 18종) · 01-07 (SM·AM·CO·SA·타 농가·무소속·미배정 FW) · 01-11 (입고·코드 중복 409·≤0 400·취소) | PASS | `test_storage_lots.py` |
| STORE-01-03 · 01-04 · 01-05 · 01-06 (취소 정상·reason 400·재취소 409·audit) | PASS | 동 |
| STORE-02-01 · 02-02 · 02-09 (조회·목록·거부) · 02-03 · 02-04 · 02-05 (사건·형식·audit) · 02-06 · 02-07 · 02-08 (이동) · 02-13 (6유형) · 02-14 (1000−300−50=650) | PASS | `test_storage_transactions.py` |
| STORE-03-01 · 03-03 (profit-summary 정상·거부) · 03-02 (storage-loss) · 03-07 (감모 50+승인 폐기 30=80, 재차감 없음) | PASS | `test_storage_loss.py` |
| DISASTER-02-02 · 02-07 (손익 화면 몫) | PASS | `test_storage_loss.py`, `profit/…loss_factors`, `dashboard/…loss_factors` |
추가 검증: 입고 한도 경계(±0.001), 취소 로트·취소 판매·취소 수확 제외, 로트 배분 판매량 이중 차감 없음, 마감 우선(월·시즌)·작형 상태 409, 이동 2행 원자성(실패 시 0행), 불변성(라우트 전수), DISPOSAL PENDING/REJECTED 비반영, FW 금액 키 제거·금액 전송 403, 공개 함수(트랜잭션 롤백 포함), 오프라인 sync 거부(work-logs/sync 항목 ERROR·전용 경로 4xx), 증빙 소유 확인 훅 등록·해제.

## ⑤ 설계 공백·불일치(가정 포함)
**1) 손익 `loss_factors` 배선 방식 — 훅 사용(정지 조건 회피, 총괄 확인 요청)**: W3 `profit/test_profit_services`는 "profit이 Extended 모듈을 import하지 않고 `storage_lot` 등 문자열도 쓰지 않는다"를 단언한다(수정 불가). ADR-0180 #1은 profit이 공개 함수를 호출한다고 했으나 그대로면 이 W3 가드와 충돌한다. 그래서 profit에 `register_loss_factors_provider(fn)` 훅을 두고 storage 패키지 로드 시 등록(sales의 로트 훅과 같은 방식, ADR-0180 #1 ①의 정신). 단점: storage 패키지가 import되지 않은 프로세스에서는 `[]`(앱은 라우터 자동 로드로 항상 import). WO-416 정적 검사는 "profit→storage import 없음"으로 보면 된다.
**2) 형태 불일치**: W3 `loss_factors: []`(빈 리스트) vs 명세 객체. 로트·재해 행(취소 제외)이 있을 때만 객체(`storage_loss_qty`·`storage_loss_amount`·`unit_cost_per_kg`·`disaster_estimated_loss_amount`·`disaster_is_estimate:true`), 없으면 `[]`. 분모 0이면 금액·단가 null. 대시보드 위젯 `extended.loss_factors`는 작형별 객체의 합(`storage_loss_qty`·`storage_loss_amount`·`disaster_estimated_loss_amount`·`disaster_is_estimate`; 단가는 합산 불가라 제외), 없으면 `[]`(FARM_MANAGER 뷰는 기존대로 위젯 없음).
**3) 증빙 소유 확인 훅(총괄 보충 3항)**: `register_stock_evidence_check()`를 만들어 검증했으나 **import 시 자동 호출은 하지 않았다.** WO-404의 `tests/backend/integration/disaster/test_disaster_photos.py::test_evidence_of_other_targets_…`가 같은 대상을 직접 등록하고 "미등록이면 403"을 단언해, 자동 등록 시 1건이 깨진다(내 경로 밖이라 수정 불가). 이 WO는 DISPOSAL 사진을 만들지 않으므로 지금 등록해도 효과가 없다. **요청**: WO-408이 로드 시 한 번 호출하고 위 WO-404 테스트의 선행 상태를 맞출 것(또는 총괄이 해당 테스트 정정을 허용).
**4) 케이스 대 명세 차이(코드 대신 명세 준수, 정정은 WO-416 qa)**: ① 01-02는 `lot_code`·`location` 필수 제거를 400으로 적었으나 명세는 `lot_code` 자동 부여·`location` 선택 → 생략은 201(빈 문자열은 400), `unit`·`stored_at`도 선택(기본 `kg`, 호출일). ② 01-01 본문 `crop_cycle_id:'<uuid>'`는 실제로 작형 ID 문자열, `stored_at`은 날짜시각도 받아 한국시간 날짜로 변환. ③ 02-09·03-03의 "허용 역할 -/거부 FO…" 문구는 시드와 모순 — STORAGE_VIEW 없는 SM·AM·SA, PROFIT_VIEW 없는 FW·CO·SA, 타 농가·무소속·미배정 FW를 거부로 검증. ④ 02-13의 `POST /inventory-txns`는 명세에 없음 → `/transactions`(INBOUND/LOSS/ADJUSTMENT), `/transfers`, OUTBOUND=`record_outbound`, DISPOSAL=행 직접 삽입(WO-408)로 검증하고 허용 외 유형은 400. ⑤ 03-01은 본문 예가 Core breakeven 문구(생성기) — `loss_factors` 객체와 Core 키를 함께 단언.
**5) 보수적 기본값(PENDING_DECISIONS 등록 요청)**: A-1 마감 기준일=로트 `stored_at`/사건 `txn_date` 월 + 시즌 마감, 마감이 상태 검사보다 먼저. A-2 로트 등록은 IN_PROGRESS·HARVESTED, 사건·이동은 + SETTLED(판매 모듈과 같은 집합), 그 외 409 INVALID_STATE_TRANSITION. A-3 기존 로트에 대한 추가 INBOUND도 같은 입고 한도 적용, ADJUSTMENT는 제외. A-4 FW는 배정 작형에서 등록·감모·이동 가능, 정정(PATCH)·취소·ADJUSTMENT는 본인이 만든 로트만, 금액 키 전송 403. A-5 손실액=손실수량×총비용÷판매가능수량을 소수 2자리(half up), 총비용은 요청 `basis`(기본 MANAGEMENT)의 profit 뷰 값. A-6 자동 로트 코드 `LOT-YYYYMMDD-NNN`, 코드는 농가 내 유일(취소 로트 코드는 재사용 가능, 동시성은 advisory lock). A-7 단위 라벨과 무관하게 수량은 kg. A-8 로트 PATCH·이동에 `Idempotency-Key`는 요구하지 않음(§0.5.3 대상 아님; 이중 효과는 코드 유일·잔량·한도로 방지). A-9 이동 대상이 없음·타 농가는 같은 422(존재 비노출), 다른 작형 422, 취소 로트 409. A-10 PATCH `initial_qty`는 400(`not_editable`). A-11 목록은 `limit` 기본 100·최대 500.
**6) W3 결함 의심(수정 불가, 보고)**: `harvest/service.py::committed_quantity`는 로트 입고량을 `Σ initial_qty + Σ INBOUND txn_qty`로 더한다. 로트 등록은 `initial_qty`와 같은 값의 INBOUND를 자동 생성하므로 **로트 수량이 이중으로 잡혀** 수확 정정 하한이 2배가 된다. 입고량은 `Σ INBOUND`만 쓰는 것이 맞다(권장: 별도 소규모 BE WO 또는 WO-416에서 수정, 해당 W3 테스트 확인 필요). 이 WO의 입고 한도는 `Σ INBOUND`만 사용한다.

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- 공유 파일 변경 요청: 없음(core·main 미수정).
- **WO-408**: `from app.modules.storage import lot_balance, register_stock_evidence_check`; DISPOSAL은 양수·`approval_status='PENDING'`로 쓰고 승인 시 `APPROVED`(잔량 음수면 409+부족 수량), 로드 시 `register_stock_evidence_check()` 한 번(⑤-3) 및 WO-404 테스트 정리. 승인 대기 폐기량은 이미 `pending_disposal_qty`로 노출.
- **WO-409**: 출고 `record_outbound`, 복원 `record_restore`(ADJUSTMENT +), `has_live_lot`, `stock_in_limit`. 로트 판매 확장점은 sales 쪽.
- **WO-416(qa) — World.ids 해석기**

| 경로 파라미터 | 값 만들기 | 비고 |
|---|---|---|
| `storage_lot_id` | `rf.insert("storage_lot", crop_cycle_id=<작형>, initial_qty=100, unit="kg", stored_at=<날짜>, created_by=<호출 역할 app_user_id>)` + `rf.insert("inventory_txn", storage_lot_id=<로트>, txn_type="INBOUND", txn_qty=100, txn_date=<날짜>)` | FW의 PATCH·cancel·ADJUSTMENT는 **그 FW가 만든(created_by) 로트**, FW는 작형 배정 필요. 입고 한도 때문에 API로 만들려면 작형에 수확(`harvest_log.marketable_qty`)이 있어야 함 |
| `crop_cycle_id` | 기존 값 | `/crop-cycles/{id}/storage-loss`는 기존 해석기로 충분 |
| 본문 | `POST /storage-lots` `{"crop_cycle_id","initial_qty":10}`(수확 있는 작형), PATCH `{"location":"x","reason":"x"}`, cancel `{"reason":"x"}`, transactions `{"txn_type":"LOSS","txn_qty":1,"txn_date":"2027-05-11","reason":"x"}`, transfers는 같은 작형의 두 번째 로트 필요 `{"target_storage_lot_id","txn_qty":1,"txn_date":…,"reason":"x"}` | 허용 역할의 일반 호출이 403·5xx가 아니어야 함 |
- 라우트 린터·권한 매트릭스: 모든 라우트가 `require_permission`/게이트의 `permission_code`를 가짐(STORAGE_CREATE·STORAGE_VIEW, 신규 코드 0).
- **케이스 추가 제안**(catalog 추가는 qa): ① 입고 한도 경계·취소 로트/판매 제외 ② 로트 코드 중복·자동 부여·타 농가 허용 ③ 마감 우선(월·시즌)·작형 상태 409 ④ 이동 실패 원자성·대상 422/409 ⑤ DISPOSAL PENDING/REJECTED 비반영 ⑥ 불변성(UPDATE/DELETE 라우트 없음) ⑦ FW 본인 로트만 정정·ADJUSTMENT, 금액 전송 403 ⑧ `record_outbound/record_restore` 공개 함수·롤백 ⑨ 대시보드 `extended.loss_factors` 합산·FW 비노출 ⑩ 오프라인 sync 거부 ⑪ 증빙 소유 확인 훅.

## ⑦ Evidence
`reports/junit-first-WO-407.xml`(선실패 189/190), `reports/junit-it-storage.xml`(1,637 통과). 커밋은 웨이브 종료 시 메인 세션(이 WO는 커밋·푸시·작업 트리 되돌리기 git 0).

## ⑧ 남은 일
- WO-408: 증빙 소유 확인 등록 호출 + WO-404 테스트 정리(⑤-3), 폐기 구현.
- WO-416: World.ids 해석기(`storage_lot_id`), 케이스 정정(⑤-4), `harvest.committed_quantity` 이중 계상 점검(⑤-6), profit→storage import 없음 정적 검사.
- 설계 후속: ⑤-1 훅 방식을 ADR-0180 #1 문구에 반영할지 총괄 확인.
