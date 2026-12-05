# RESULT-WO-314 — 정산 목록 API·/auth/me 계정 유형 (ADR-0179)

## ① 요약·판정
**PASS(자기보고, qa 미검증).** `python -m pytest tests/backend tests/qa` 한 프로세스 **4990 통과 · 0 실패 · 0 skip · 0 xfail**(1928초, `reports/junit-be-final-w3-314.xml`). 직전 WO-313 기준 4961 + 신규 29건. `ruff check backend tests/qa tests/backend` 0, `mypy app` 0(235 파일). `python -m app.db.sweep --drop`(다른 pytest 없음 확인 후) 고아 스키마 0.

## ③ 실행 결과
- 선실패: `reports/junit-first-WO-314.xml` — 신규 29건 중 28 실패(목록 라우트 404, `business_type` 없음), 1건은 구현과 무관하게 통과하는 부정 케이스(NEW-ME-BT-03).
- 구현 후: 신규 + auth + payment + 권한 매트릭스 + 라우트 린터 373 통과, 이어 전체 4990 통과. 중간 실패·재시도 없음.
- 운영 farm_db public 쓰기·DDL 없음(임시 스키마만).

## ② 변경 파일
- `backend/app/modules/settlement/service.py` — 공개 서비스 `list_settlements_of_farm`(계정 단위 정산 조회: 작형·상태 필터, 취소 기본 제외, 데이터 범위 `visible_cycle_ids`, 페이징, 총건수). `rules.py` — `ALL_STATUSES`·`CYCLE_ID_PATTERN`·`DEFAULT_LIMIT`·`MAX_LIMIT`. `__init__.py` — 공개 목록 갱신.
- `backend/app/modules/payment/service.py`·`router.py` — `GET /farm-businesses/{farm_business_id}/settlements`(SETTLEMENT_VIEW, 준비 계정 차단, 멱등 키 없음). 입금 합계·미수금·초과액은 서버 계산(취소 입금 제외, 소수 둘째 자리 half up, 부호 있는 미수금). 현장작업자는 SETTLEMENT_VIEW가 없어 403이며 응답 필터도 `_HIDDEN`으로 유지.
- `backend/app/modules/auth/me.py`·`schemas.py` — `/auth/me` memberships 항목에 `business_type` 추가(읽기 전용, 기존 필드 불변).
- 테스트: 신규 `tests/backend/integration/payment/test_settlement_list.py`(NEW-SETTLE-LIST-01~11), 신규 `tests/backend/integration/auth/test_auth_me_business_type.py`(NEW-ME-BT-01~03). 기존 `test_auth_me.py`는 membership 키 집합 단언에 `business_type` 한 개만 추가(ADR이 정한 추가 필드; 단언은 정확 일치 그대로라 약화 아님).
- matrix.csv·test_cases.csv·DDL·main.py·운영 DB 변경 없음. 진행 로그 `docs/orchestration/wo/WO-314.md`.

## 설계 결정(권장안, 기록)
1. 목록 라우트는 `payment` 모듈에 둠: 입금 합계가 필요한데 payment가 settlement를 import하므로 settlement 쪽에 두면 순환이 됨. 정산 행 조회는 settlement 공개 서비스, 입금 합계는 payment가 자기 테이블에서 일괄 조회(N+1 없음).
2. 정렬 최신 정산 우선(`created_at DESC`), 기본 limit 100·최대 500(sales와 동일), 응답 `{items, total, limit, offset}`.
3. `status=CANCELLED`를 명시하면 `include_cancelled` 없이도 취소 행을 보여 줌. 잘못된 status·작형 ID 형식은 400 INVALID_QUERY.
4. 항목 필드: settlement_log_id, sales_log_id, crop_cycle_id, approval_status, approved_by, 공제 3종, settlement_amount, sales_amount, sold_at, buyer_name, created_at, updated_at, paid_total, receivable_amount, over_amount.

## 신규 TC 제안(qa가 test_cases.csv에 반영)
NEW-SETTLE-LIST-01 금액·입금합계·미수금 서버 계산(취소 입금 제외) / 02 초과 입금 음수 미수금·over_amount / 03 취소 기본 제외·include_cancelled / 04 작형·상태 필터 / 05 잘못된 쿼리 400 / 06 페이징·total / 07 권한 없는 5역할 403 / 08 타 계정·무소속·미지 계정·무토큰·준비 계정 / 09 타 계정 행 비노출 / 10 읽기 전용(감사 행 불변) / 11 금액 키가 현장작업자 필터에 포함. NEW-ME-BT-01 계정 유형 5종 / 02 다농가·기존 필드 불변 / 03 소속 없음. 제안 FR: FR-SETTLE-03(목록), FR-AUTH-13(/auth/me).

## 설계 공백·메모
- API 명세 Core v1.27 개정 필요(ADR-0179 후속): 목록 응답 필드·status/include_cancelled 의미·`/auth/me` business_type.
- 권한 매트릭스 테스트는 `farm_business_id` 경로 해석기가 이미 있어 새 라우트가 자동 포함되고 통과.
