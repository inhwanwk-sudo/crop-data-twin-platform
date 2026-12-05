# RESULT-WO-307 — 입금 기록·미수금·입금 정정/취소

## 1. 요약
**자기보고: 조건부 PASS(qa 미검증).** `payment` 모듈(DOM-17)을 새로 만들어 `POST /settlements/{id}/payments`, `PATCH /payments/{id}`(금전 API 2건, `IdempotentRoute`), `POST /payments/{id}/cancel`, `GET /settlements/{id}`와 공개 서비스 3종을 구현했다. 신규 테스트 253건 전부 통과(0 실패·0 skip). `ruff check backend` 오류 0, `mypy backend/app/modules/payment` 오류 0, `python -m app.db.sweep` 고아 스키마 0.

**조건(§5 참고)**: ① `payment_log`에 `updated_at` 열이 없어 낙관적 잠금 값을 감사 로그에서 파생했다(DDL 보강 권장). ② 케이스 TC-02-04/06-13(입금 POST "reason 없으면 400")·TC-06-02(PATCH "필수 필드 하나씩 제거 → 400")는 명세와 충돌해 해당 단계는 테스트하지 않았다(코드에 맞춰 케이스를 고치지는 않았다). ③ 권한 매트릭스 2건은 WO-301의 `cost_log_id` 해석기 미등록으로 실패(내 변경과 무관).

## 2. 변경 파일 (수정 가능 경로 밖 0건)
- 신규 `backend/app/modules/payment/`: `__init__.py`(공개 서비스), `rules.py`, `schemas.py`, `gates.py`, `service.py`, `router.py`
- 신규 `tests/backend/integration/payment/`: `conftest.py`, `pay_fixtures.py`, `test_payment_create.py`, `test_payment_idempotency.py`, `test_payment_patch_cancel.py`, `test_payment_get_services.py`, `test_payment_rules_unit.py`
- 신규 보고서 `reports/junit-first-be-WO-307.xml`, `reports/junit-it-payment.xml`, `reports/junit-it-payment-full.xml`
- `main.py`·core·DDL·`approvals`·`settlement`·`sales`·matrix/test_cases.csv·tests/qa 변경 없음. 다른 모듈은 `settlement`(`ensure_settlement_access`, `get_settlement`, `get_settlement_scope`) 공개 서비스만 import(소스 가드 테스트로 확인).

엔드포인트(`@trace` FR-SETTLE-02·03·06만):
- `POST /settlements/{id}/payments`(201) — `IdempotentRoute`, SETTLEMENT_CREATE(FO·AM), `require_operational_account`. 순서: 게이트(권한·농가) → 작형 `FOR UPDATE` → 정산 행 `FOR UPDATE`(WO-306 취소와 같은 순서) → `close_guard.assert_open(paid_at 월·시즌)` → 정산이 CONFIRMED 아니면 409 INVALID_STATE_TRANSITION → 10분 내 중복이면 409 CONFLICT → INSERT → `audit_log` CREATE → 합계가 정산금액 초과면 `OVERPAYMENT_WARNING` 감사 + 응답 `warnings:[{code:'PAYMENT_EXCEEDS_SETTLEMENT', detail:{over_amount}}]`. 응답: 입금 열 + `updated_at` + `paid_total` + `receivable_amount` + `warnings`.
- `PATCH /payments/{id}`(200) — `IdempotentRoute`, 부분 수정(생략=변경 없음, 명시적 null·변경 없음 400), `reason` 필수, 잠금 값 `expected_updated_at`(케이스 문구의 `updated_at`도 수용), 옛 `paid_at`·새 `paid_at` 모두 마감 확인, 낡은 값 409 CONCURRENT_UPDATE, 취소된 입금 409 INVALID_STATE_TRANSITION, 감사 `UPDATE`(전후값·사유·역할), 초과 시 경고+`OVERPAYMENT_WARNING`.
- `POST /payments/{id}/cancel`(200) — 일반 라우터(명세 §0.5.3 목록에 없음; 두 번째 호출은 상태 전이라 409), 사유 필수, `paid_at` 월 마감 409, `cancel.cancel_with_columns`로 취소 열+감사 `CANCEL`.
- `GET /settlements/{id}`(200) — SETTLEMENT_VIEW(FO·AM): 정산 행 + `paid_total` + `receivable_amount` + `over_amount` + `payments`(취소 제외, `?include_cancelled=true`로 포함).
- 공개 서비스(`payment.__all__`): `received_amount(conn, crop_cycle_id)`, `receivable_amount(conn, settlement_id)`, `list_payments_of_settlement(conn, settlement_id, include_cancelled=False)`. 모두 취소 입금·취소 판매·취소 정산 제외.

## 3. 실행 명령과 최초 실행 결과
- **구현 전 최초 실행(실패 증거)**: `cd backend; python -m pytest ../tests/backend/integration/payment -p no:cacheprovider -q --continue-on-collection-errors --junitxml=../reports/junit-first-be-WO-307.xml` → **253건 전부 실패·0 통과**(라우트 404, `app.modules.payment` 없음; 픽스처 오류 아님을 확인). 멱등 5종(POST·PATCH 각각)·FW·준비 계정 케이스도 구현 전에 작성해 이 실행에 포함.
- **구현 후 첫 실행**: `python -m pytest ../tests/backend/integration/payment --junitxml=../reports/junit-it-payment.xml` → **253 통과·0 실패·0 skip**(재시도·약화 없음. 그 뒤 약한 테스트 1건을 공개 서비스 단정으로 강화하고 ruff 줄 길이만 정리).
- 통합: `python -m pytest ../tests/qa ../tests/backend/db ../tests/backend/integration/approvals ../tests/backend/integration/payment ../tests/backend/integration/settlement --junitxml=../reports/junit-it-payment-full.xml` → **614 통과·2 실패**. 실패 2건 = `tests/qa/test_permission_matrix.py`의 `test_every_guarded_route_allows_exactly_the_seeded_roles`·`test_farm_outsider_is_refused_on_every_guarded_route`: `PATCH /cost-logs/{cost_log_id}`의 해석기 미등록(WO-301, qa WO-316 몫; WO-304·305·306 RESULT와 같은 증상). 이 테스트가 첫 실패에서 멈추므로 **입금 라우트가 매트릭스 검증에 들어갔는지는 해석기 등록 전에는 확인 불가**(§6 표). 라우트 린터 R1~R4·TC-DB-06은 통과.
- 정적 검사: `ruff check backend` All checks passed, `mypy backend/app/modules/payment` no issues.
- `python -m app.db.sweep` → `orphan test_* schemas: 0`.

## 4. TC 통과표 (BE 28건; 테스트 이름에 TC-ID)
| TC-ID | 결과 | 테스트 |
|---|---|---|
| SETTLE-02-01, 06-10 (HAPPY) | PASS | FO·AM × 농가 쿼리 유무 201, `paid_at` 날짜·ISO datetime(KST 날짜), 응답 `receivable_amount` |
| SETTLE-02-02, 06-11 (VALID) | PASS(§5-3 단서) | 필수 3종 제거 400, 형식 위반 26변형(음수·0·문자·null·bool·배열·객체·NaN·Infinity·소수 3자리·거대값·잘못된 날짜·빈 방법 등)·서버 소유 필드·본문 없음 400, 저장 0 |
| SETTLE-02-03, 06-12 (IDEMP) | PASS | 같은 키 재생(입금·감사 1회), 다른 본문 409 IDEMPOTENCY_CONFLICT, 키 없음 400, 4xx 미저장 후 같은 키 재전송, 동시 같은 키, **새 키 재시도 409 CONFLICT(입금 1건)**, 동시 새 키 4건 중 201 1건, 거부된 첫 호출은 저장되지 않음 |
| SETTLE-02-04, 06-13 (AUDIT) | PASS(§5-2 단서) | 감사 `CREATE` 1건(행위자·역할·`reason` 선택 입력·before null/after) |
| SETTLE-02-05 (PERM) | PASS | FM·FW·SM·CO·SA 403, 타 농가·무소속·농가 쿼리 불일치·미지/형식 오류 id·무토큰, FW 403(금액 비노출), 준비 계정 403 |
| SETTLE-02-08 | PASS | 입금 별도 저장, 정산 행 불변, 같은 정산에 여러 입금, PENDING·CANCELLED 정산 409 |
| SETTLE-03-01, 03-07 (HAPPY/ACCEPT) | PASS | FO·AM 200, `settlement_amount`·`paid_total`·`receivable_amount`·`over_amount`·`payments`, 취소 입금 제외, `include_cancelled`, 취소된 정산 조회 |
| SETTLE-03-02 (PERM) | PASS | FM·FW·SM·CO·SA 403(금액 키 없음), 타 농가·무소속·농가 쿼리 불일치·미지/형식 오류 id·무토큰 |
| SETTLE-03-03 (UT) | PASS | 0·경계·소수 반올림(half up)·전부 취소·초과(음수)·최대값 |
| SETTLE-03-06 (UT) | PASS | 3,500,000 − (1,000,000 + 1,500,000), 취소 500,000 제외 → 1,000,000 |
| SETTLE-06-01, 06-17 (HAPPY/ACCEPT) | PASS | FO·AM 정정 200, 사유·감사 전후값, 부분 수정, `updated_at` 별칭, 변경 없음 400, 마감 월(옛·새 `paid_at`)·시즌 409, 오래된 `updated_at` 409, 취소된 입금 409 |
| SETTLE-06-02 (VALID) | PASS(§5-4 단서) | 형식 위반·null·서버 소유 필드 400, 변경 없음 |
| SETTLE-06-03 (IDEMP) | PASS | 재생·다른 본문 409·키 없음 400·4xx 미저장·**새 키 재시도 409 CONCURRENT_UPDATE(정정 1회)**·동시 새 키 4건 중 200 1건·준비 계정 403 |
| SETTLE-06-04 (STALE) | PASS | 409 CONCURRENT_UPDATE, 데이터·감사 불변 |
| SETTLE-06-05 (AUDIT) | PASS | `reason` 누락·빈 값·공백·null·501자 400, 정정 시 감사 1건 |
| SETTLE-06-06, 06-19 (HAPPY/ACCEPT) | PASS | FO·AM 취소 200, `cancelled_at/by/reason`, 미수금 재계산, GET 합계 반영, 입금 취소 후 정산 취소 가능 |
| SETTLE-06-07 (VALID) | PASS | 사유 누락·빈 값·공백·null·숫자·501자·추가 필드·본문 없음 400 |
| SETTLE-06-08 (STATE) | PASS | 재취소 409 INVALID_STATE_TRANSITION, 행·감사 불변 |
| SETTLE-06-09 (AUDIT) | PASS | 감사 `CANCEL` 1건(사유·역할·전후값) |
| SETTLE-06-14 (PERM) | PASS | PATCH·취소: FM·FW·SM·CO·SA 403, 타 농가·무소속·미지/형식 오류 id·무토큰·준비 계정 |
| SETTLE-06-18 (ACCEPT) | PASS | 3,500,000 + 100,000 → 201 + `warnings[PAYMENT_EXCEEDS_SETTLEMENT, over_amount 100000]` + 감사 `OVERPAYMENT_WARNING`, 정정으로 초과해도 동일, 취소 입금은 합계 제외 |
추가: 마감 월이 `paid_at` 기준(판매 월이 마감이어도 다른 달 입금은 201), 공개 서비스, 소스 가드(타 모듈 router/repo import 없음, `.delete(` 없음), 두 금전 라우트가 `IdempotentRoute`임.

## 5. 설계 공백·불일치 (가정 포함 — 보수적 기본값, 메인이 PENDING_DECISIONS에 올려 주세요)
1. **`payment_log.updated_at` 열 없음(DDL 001)**: 명세·케이스(06-04)는 `updated_at` 낙관적 잠금을 요구한다. DDL 변경은 금지라서 잠금 값을 **파생**했다 — `GREATEST(created_at, 해당 입금의 최신 audit_log.performed_at)`(정정·취소는 같은 트랜잭션에 감사 행을 쓰므로 값이 바뀐다). 동작은 케이스를 모두 충족하나 감사 행 시각(트랜잭션 시작 시각)에 의존한다. **권장**: `payment_log.updated_at TIMESTAMPTZ NOT NULL DEFAULT now()`와 `updated_by` 추가 후 `concurrency.assert_unmodified`로 교체(응답 필드 이름은 그대로).
2. **입금 등록 POST의 `reason`**: 케이스 02-04·06-13은 "reason 없으면 400"이나 명세 POST 본문에는 `reason`이 없다(WO 본문도 "정정·취소는 사유 필수"). **선택 필드**로 받아 있으면 감사 `reason`에 저장하고 없으면 400을 내지 않는다. "reason 없으면 400" 단계는 테스트하지 않았다 → qa가 케이스 정정 필요.
3. **초과 입금 상한(WO 작업 순서 2 vs 명세·케이스)**: WO 작업 순서는 "입금 합계 ≤ 정산 금액(초과 400/409)"이나 명세 v1.26(ADR-0054)·TC-06-18은 **초과 허용 + 경고 + 감사**다. 명세·케이스를 따랐다(정지 조건 "초과 입금 허용 여부가 케이스와 충돌"에는 해당하지 않음: 케이스·명세는 일치). 그래서 합계 상한은 이중 입금 방어가 되지 않아 아래 4로 막았다.
4. **PATCH TC-06-02 "필수 필드를 하나씩 제거 → 400"**: WO 공통 규칙은 PATCH 부분 수정(생략=변경 없음)이라 `paid_amount` 또는 `paid_at` 하나만 보내는 것은 정상(200)이다. 필수는 `reason`과 잠금 값뿐이며 둘 중 하나를 빼면 400이다. 변경할 필드가 하나도 없으면 400. "paid_amount/paid_at 제거 → 400" 단계는 테스트하지 않았다 → qa 정정 필요.
5. **새 키 재시도 이중 입금 방지 규칙(P-2)**: 명세에 중복 판정이 없어 WO 지시대로 **같은 정산·금액·`paid_at`·방법의 취소 안 된 입금이 최근 10분 내 있으면 409 `CONFLICT`**로 정했다(`created_at` 기준, DB 시각). 취소된 입금은 무시, 10분 뒤에는 다른 입금으로 허용. 금액·날짜·방법 중 하나라도 다르면 별개 입금. 같은 날 같은 금액을 두 번 입금하는 정상 업무는 10분 이상 간격이 필요하다(UI에서 안내 권장). PATCH는 낡은 `updated_at`이 이중 정정을 막는다(새 키 재시도 = 409 CONCURRENT_UPDATE).
6. **`paid_at` 형식**: DDL은 DATE, 케이스 본문 예는 ISO datetime(`'2027-05-10T09:00:00+09:00'`). 날짜 또는 ISO datetime을 받아 **KST 날짜**로 저장(sales `sold_at`과 같은 규칙), 연도 2000~2100. 입금액은 > 0, 소수 둘째 자리까지, 12자리 미만. `payment_method`는 필수(케이스·명세; DDL은 NULL 허용)·1~100자.
7. **미수금 부호(P-5)**: `receivable_amount = 정산금액 − 유효 입금 합계`(소수 둘째 자리 half up)를 **그대로 부호 있게** 반환하고(초과 시 음수) `over_amount`(≥ 0)를 따로 준다. 0으로 자르지 않았다(명세 식 그대로).
8. **POST `/payments/{id}/cancel`은 멱등 키 없음**: 명세 §0.5.3 금전 API 목록(정산 4)에 없고 두 번째 호출이 409 INVALID_STATE_TRANSITION이라 일반 라우터로 두었다(키를 보내도 무시). 목록에 넣어야 하면 `IDEMPOTENT_ROUTES`와 라우터 한 줄이 필요하다.
9. **`GET /settlements/{id}`**: `payment` 모듈에 두었다(대상 FR이 이 WO). `settlement` 라우터에는 GET이 없어 충돌하지 않는다. 권한 SETTLEMENT_VIEW(FO·AM), 준비 계정 차단 포함. 입금 목록은 정산당 소수라 페이지네이션 없이 포함(QA-D-049는 목록 API 대상; 필요하면 별도 목록 API 제안).
10. **감사 키**: 입금 감사는 `entity_type='payment_log'`, `entity_id`=입금 PK, 동작 `CREATE`/`UPDATE`/`CANCEL`/`OVERPAYMENT_WARNING`. 입금·정정·취소는 판매·정산 상태를 바꾸지 않으며 손익 자동 재계산(명세 §13)은 WO-308 소관이라 호출하지 않았다.

## 6. 공유 파일 변경 요청·다음 WO 메모
- **qa(WO-316) `World.ids` 해석기·경로 파라미터 등록**:

| 경로 파라미터/대상 | 테스트 데이터 생성 방법 |
|---|---|
| `settlement_log_id`(`POST /settlements/{id}/payments`, `GET /settlements/{id}`) | WO-306 해석기로 CONFIRMED 정산 생성(판매 확정자 ≠ 정산자). POST는 상태를 바꾸므로 요청마다 **다른 금액/날짜**의 본문(같은 값이 10분 내 반복되면 409 CONFLICT) 또는 새 정산 사용. 본문 `{paid_amount, paid_at, payment_method}`(`reason` 선택) |
| `payment_log_id`(`PATCH /payments/{id}`, `POST /payments/{id}/cancel`) | 위 정산에 `POST .../payments`로 입금 1건 생성 → 응답 `payment_log_id`·`updated_at`. PATCH 본문 `{expected_updated_at, reason, paid_amount|paid_at|payment_method}`(요청마다 새 입금: 정정이 `updated_at`을 바꿈). 취소 본문 `{reason}`; 취소는 상태를 바꾸므로 요청마다 새 입금 |
| 헤더 | `Idempotency-Key`는 POST payments·PATCH payments에 필수(`IDEMPOTENT_ROUTES`에 이미 등록). cancel·GET은 불필요 |
| 권한 매트릭스 기대 | POST payments·PATCH payments·cancel = SETTLEMENT_CREATE → FO·AM 허용, FM·FW·SM·CO·SA 403. GET settlements/{id} = SETTLEMENT_VIEW → FO·AM 허용, 나머지 403 |

- **WO-308(손익)**: `payment.received_amount(conn, crop_cycle_id)`(실입금 합계), `payment.receivable_amount(conn, settlement_id)`, `settlement.settled_amount`와 함께 사용. 입금·정정·취소 후 `profit_summary` 자동 재계산 호출은 WO-308이 필요 시 이 모듈 쓰기 경로에 붙이는 방식을 정해야 한다(현재는 호출 없음, §5-10).
- **WO-310(마감)**: 입금은 `paid_at` 월 기준, 작형 시즌 마감도 적용(이 WO가 `close_guard.assert_open`으로 연결). 월 마감 후 입금 정정·취소는 409 CLOSED_PERIOD.
- **WO-311**: 홈 미수금 카드는 `payment.receivable_amount`/`list_payments_of_settlement`로 구성 가능.
- 팩토리/픽스처: 기존 파일 수정 없음(`pay_fixtures.py` 신규, conftest는 `sales_confirm`·`settlement`의 픽스처를 sys.path로 재사용). 작업 트리 되돌리기 명령·가드 우회·운영 DB 접근 없음, 비밀 비기록.

## 7. Evidence
커밋은 웨이브 종료 시 메인 세션. 증거 파일: `reports/junit-first-be-WO-307.xml`(최초 253 실패/0 통과), `reports/junit-it-payment.xml`(payment+settlement 453 통과, 검증 명령 그대로; payment만 253), `reports/junit-it-payment-full.xml`(qa·db·approvals·payment·settlement 614 통과/2 실패 — WO-301 `cost_log_id` 해석기).

## 8. 남은 일
qa 독립 검증(WO-316); `payment_log.updated_at`/`updated_by` DDL 보강 제안 검토(§5-1); TC-SETTLE-02-04·06-13·06-02 케이스 정정(§5-2·4); 입금 쓰기 후 손익 재계산 연결(WO-308); `payment_log_id`·`settlement_log_id` 해석기 등록 후 권한 매트릭스가 새 라우트를 포함하는지 확인; §5의 가정(2·4·5·6·7·8·9)을 PENDING_DECISIONS에 등록.
