# RESULT-WO-304 — 판매 등록(Core 직접차감)·주문·정정·취소

## 1. 요약
**자기보고: PASS(qa 미검증).** `sales` 모듈(DOM-16)을 새로 만들어 FR-SALE-01·02·06·07의 BE 케이스 33건을 모두 통과시켰다. sales 영역 269 통과·0 실패·0 skip. 수확·qa·db 가드 포함 619 통과, 실패 2건은 이 WO 소관이 아님(§3). `ruff check`(sales 모듈·테스트)·`mypy backend/app/modules/sales` 오류 0.

## 2. 변경 파일 (수정 가능 경로 밖 0건)
- 신규 `backend/app/modules/sales/`: `__init__.py`(공개 서비스), `rules.py`, `schemas.py`, `gates.py`, `service.py`, `router.py`
- 신규 `tests/backend/integration/sales/`: `conftest.py`, `sale_tcmark.py`, `test_sales_rules_unit.py`(UT), `test_sales_create.py`, `test_sales_patch_cancel.py`, `test_sales_services.py`
- `main.py`·core·DDL·matrix/test_cases.csv·tests/qa 변경 없음.

엔드포인트(`@trace` FR-SALE-01·02·06·07만):
- `POST /sales-logs`, `PATCH /sales-logs/{sales_log_id}`, `POST /sales-logs/{sales_log_id}/cancel` — `IdempotentRoute`(키 필수), SALES_CREATE, 준비 계정 403(`require_operational_account`를 작형의 농가 기준 authorize에 연결), PATCH는 `expected_updated_at` 낙관적 잠금, `sold_at` 월·시즌 마감 409 CLOSED_PERIOD, 사유 필수·audit_log 전후값. 확정 판매 취소는 SALES_CANCEL(FARM_OWNER)만, 연결 정산이 CONFIRMED면 409.
- `GET /sales-logs?crop_cycle_id=`(SALES_VIEW, limit/offset·include_cancelled, `remaining_sellable_qty`), `POST /sales-orders`(SALES_CREATE, 0.5.3 목록 밖이라 멱등 키 없음).
- 공개 서비스(`__all__`): `get_sales_log`, `list_sales_of_cycle`, `net_sales_amount`(취소 제외), `get_sales_scope`(`SalesScope`: 농가·작형·상태·sold_at·created_by·approved_by), `remaining_sellable_qty`, `ensure_sales_access`, `SalesScope`. 판매 쓰기는 `crop_cycle` 행 FOR UPDATE 후 `harvest.marketable_qty_total`로 잔여를 계산(수확 정정과 같은 잠금; 병렬 4건 초과 판매 테스트 통과).
- NULL-safe: Extended 테이블은 `storage_lot` EXISTS 한 곳만 읽고(JOIN 없음) 소스 문자열 가드 테스트로 확인. 저장 로트가 없는 DB에서 전 케이스 통과.

## 3. 실행 명령과 최초 실행 결과
- **구현 전 최초 실행(실패 증거)**: `python -m pytest ../tests/backend/integration/sales -p no:cacheprovider -q --continue-on-collection-errors --junitxml=../reports/junit-first-be-WO-304.xml` → 236 실패·수집 오류 1(`app.modules.sales` 없음). 파일 `reports/junit-first-be-WO-304.xml`.
- **구현 후 첫 실행**: sales 269 중 267 통과·2 실패(테스트 쪽 오류: 파라미터 케이스가 같은 Idempotency-Key를 재사용, 잔여수량 산술 오기). 테스트만 고쳐 재실행 → **269 통과·0 실패·0 skip**(구현 코드 변경 없음, 케이스 약화 없음).
- 통합 실행: `pytest tests/backend/integration/sales tests/backend/integration/harvest tests/qa tests/backend/db --junitxml=reports/junit-it-sales.xml` → **619 통과·2 실패**. 실패 2건 = `test_permission_matrix` 2건: 병렬 WO-301의 `cost_log_id` 등 `World.ids` 해석기 미등록(qa WO-316 몫). 라우트 린터(R1~R4)·TC-DB-06 통과(R4: 판매 3 라우트 IdempotentRoute 확인).
- sweep: `python -m app.db.sweep` → 고아 `test_c81b5fbe` 1개. 내 실행은 정상 종료·픽스처 정리했고 병렬 WO의 활성 스키마일 수 있어 `--drop` 하지 않음(총괄이 병렬 종료 후 정리).

## 4. TC 통과표 (BE 33건; 테스트 이름에 TC-ID)
| TC-ID | 결과 | 테스트 |
|---|---|---|
| SALE-01-01, 06-01 (HAPPY) | PASS | test_create_by_permitted_roles(FO·FM·SM × 농가 지정 유무) |
| SALE-01-02, 06-02 (VALID) | PASS | 필수 5종 제거·형식 22변형·비객체 본문 |
| SALE-01-03, 06-03, 07-03, 07-08 (IDEMP) | PASS | 같은 키 재생(부수효과 1회)·다른 본문 409·키 없음 400·동시 중복·4xx 미저장·새 키 재시도 |
| SALE-01-04, 06-04, 07-11 (PERM) | PASS | FW·AM·CO·SA 403, 타 농가·무소속·미지 작형·농가 쿼리 불일치·준비 계정 403, FM의 타인 판매 403 |
| SALE-01-07 | PASS | 금액=수량×단가, 초기 PENDING |
| SALE-01-08 | PASS | 코드 5종 허용, 코드 외 422, 누락 400, OTHER 명칭 필수 400 |
| SALE-01-09 | PASS | 작형 누락 400, 키 없음 400, 같은 키 1건만 |
| SALE-02-01·02·03·06 | PASS | 주문 등록·검증·권한, 판매에 선택 연결(타 작형·미존재·취소 주문 400) |
| SALE-06-05, 07-12 (UT) | PASS | rules 단위(금액 반올림, 잔여, 취소 제외, 채널, 상태 규칙, 순매출, 중복 보호) |
| SALE-06-08 | PASS | 3,800 중 1,000 판매 → 잔여 2,800, 로트 배분 0 |
| SALE-06-09 | PASS | 2,800에 3,000 → 422, 취소 후 성공, 정확히 잔여는 허용, 병렬 초과 방지 |
| SALE-07-01·02·04·05 | PASS | PATCH 정상(금액 재계산)·검증·낙관적 잠금 409·사유/감사 전후값 |
| SALE-07-06·07·09·10 | PASS | 취소 정상·사유 필수·재취소 409 INVALID_STATE_TRANSITION·감사 |
| SALE-07-15·16 | PASS | PENDING만 수정·취소, 확정 후 PATCH 409, 확정 취소 SM 403·FO 200·정산 확정 시 409 |
| SALE-07-17 | PASS | 취소 판매는 잔여수량·`net_sales_amount`에서 제외(손익 화면 profit-summary는 WO-308) |
추가: 마감 월(등록·정정 이전/이후 날짜·취소)·시즌 마감 409, 작형 상태 409, 저장 로트 작형 409, 취소된 로트는 허용, 미인증 401, FW 403, 공개 서비스, 라우트 표.

## 5. 설계 공백·불일치 (가정 포함 — 보수적 기본값, 메인이 PENDING_DECISIONS에 올려 주세요)
1. **초과 수량 상태코드**: WO 본문은 "400/409(명세 기준)"이나 명세에는 코드가 없고 케이스 TC-FR-SALE-06-09가 **422**라 케이스를 따랐다(422 `UNPROCESSABLE`, `field_errors[sold_qty]`).
2. **OTHER 채널 명칭 저장 위치 없음**: 명세는 "명칭 필수"만 있고 필드명·컬럼이 없다(`sales_log`에 열 없음). 본문 `sales_channel_name`(필수, 다른 채널엔 금지 400)로 받고 응답·audit_log 값에만 남긴다 → **DDL 열 추가 또는 필드명 확정 필요(설계 공백)**.
3. **새 키 재시도 이중 판매 방지(생성형)**: 같은 작형에 같은 내용(구매처·수량·단가·일자·채널·주문)이 10분 안에 다시 오면 409 `CONFLICT`. 정의가 없어 보수적으로 막았다. PATCH는 낙관적 잠금(409 CONCURRENT_UPDATE), 취소는 409 INVALID_STATE_TRANSITION.
4. **케이스 본문 불일치(정지 사유 아님)**: TC-01-01 예시의 `sales_channel:'테스트'`는 TC-01-08(코드 5종 외 422)과 모순 → 테스트는 유효 코드로 작성. TC-07-02 "필수 필드를 하나씩 제거"는 PATCH 부분 수정 규칙과 충돌 → 필수는 `reason`·`expected_updated_at`뿐이며 null·형식 위반을 400으로 검증(qa 정정 검토). TC-07-06~10 Spec_Ref가 Extended 명세 문구를 가리킴(Core 규칙으로 구현). TC-07-17의 `profit-summary` 조회는 WO-308 이후 증명.
5. **작형 상태**: 신규 판매 IN_PROGRESS·HARVESTED만, 정정·취소는 SETTLED 추가, 주문은 PLANNED~HARVESTED; 그 외 409 INVALID_STATE_TRANSITION(명세에 없음, 가정).
6. 단가 ≥ 0(0 허용)·수량 > 0, 금액 = 수량×단가 소수 둘째 자리 half-up. `sold_at`은 날짜 또는 ISO 일시(KST 날짜로 저장).
7. 정산 연결 확인은 CONFIRMED만 막는다(명세). PENDING 정산은 막지 않음 → WO-306이 판매 취소 시 PENDING 정산 처리 규칙을 정해야 함.
8. 주문 상태(OPEN→PARTIALLY_FULFILLED/FULFILLED) 자동 전이 규칙은 명세에 없어 구현하지 않음(OPEN 유지). 주문 조회/취소 API 없음. 주문 연결은 등록 시에만(PATCH 불가).
9. PATCH/취소 권한: 등록자 본인 또는 `SALES_CONFIRM` 보유자(FO·SM). FM은 본인 건만. 확정 취소는 `SALES_CANCEL` 별도 authorize(FO 전용).
10. FW는 SALES 권한이 없어 모든 판매 API가 403(금액 필드 포함 여부와 무관, 응답 본문에도 금액 키 없음). 민감 필드 필터는 `unit_price_amount·sales_amount·order_price_amount·paid_amount·…`로 유지.
11. GET /sales-logs는 `crop_cycle_id` 필수(없으면 400), 페이지네이션 limit 기본 100·최대 500(WO-301과 동일).

## 6. 공유 파일 변경 요청·다음 WO 메모
- **qa(WO-316) `World.ids` 해석기**:

| 경로 파라미터 | 테스트 데이터 생성 방법 |
|---|---|
| `sales_log_id` | 판매가능 수량(수확 `marketable_qty`)이 있는 IN_PROGRESS 작형에 FO로 `POST /sales-logs`(새 Idempotency-Key, 본문 `{crop_cycle_id, buyer_name, sold_qty, unit_price_amount, sold_at, sales_channel:'DIRECT'}`) → 응답 `sales_log_id`. 권한 매트릭스에서 PATCH/cancel은 상태를 바꾸므로 요청마다 새 행(구매처·수량을 달리해 중복 보호 409 회피) |
| `crop_cycle_id` 쿼리 | 기존 해석기 재사용 |
| 헤더 | 3개 금전 라우트는 `Idempotency-Key` 필수 |
- WO-305(확정): `sales.get_sales_scope`(상태·created_by·approved_by), 쓰기 전 `crop_cycle` FOR UPDATE, 확정은 `approval_status` PENDING→CONFIRMED·`approved_by` 기록. 확정된 판매의 취소 규칙·정산 선취소는 이 WO에 구현됨.
- WO-306: 판매 취소 시 PENDING 정산 처리(§5-7). WO-308: `sales.net_sales_amount`·`list_sales_of_cycle` 사용(취소 제외).
- 작업 트리 되돌리기 명령·가드 우회·운영 DB 접근 없음, 비밀 비기록.

## 7. Evidence
커밋은 웨이브 종료 시 메인 세션. 증거 파일: `reports/junit-first-be-WO-304.xml`(최초 실패 236), `reports/junit-it-sales.xml`(sales·harvest·qa·db 통합 619 통과/2 실패 — 실패는 타 WO 해석기).

## 8. 남은 일
qa 독립 검증(WO-316), `World.ids` 해석기 등록, §5 가정(특히 1·2·3·5)의 PENDING_DECISIONS 등록, OTHER 채널 명칭 저장 설계, 고아 스키마 `test_c81b5fbe` 확인·sweep --drop(병렬 종료 후).
