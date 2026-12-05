# RESULT-WO-312 — 마감 우선 판정 보강·승인 대기 재오픈 소스

## 변경 (ADR-0178 결정 1·2, FR-AUTH-21/22, FR-WORK-09)
- `work_log/service.py` create_log: `close_guard.assert_open(..., crop_cycle_id=)`를 작형 상태 검사 앞으로.
- `sales_confirm/service.py` confirm_sale: 마감 검사를 판매·작형 상태 검사 앞으로.
- `settlement/service.py` create: 마감 검사를 상태 검사 앞으로(뒤쪽 중복 호출 제거). 동시성 잠금 순서 불변.
- `sales/service.py` create_order: 상태 검사가 마감 검사보다 먼저였던 점을 교정(나머지 sales 경로는 이미 마감 우선).
- payment, cost, cost_allocation: 점검 결과 이미 마감 검사가 상태 검사보다 앞이라 변경 없음.
- `approvals/sources.py`: `CLOSE_PERIOD_REOPEN` 소스 등록(`close_period.pending_reopen_for_caller`, 공개 패키지 import 한 지점 유지, 가드 변경 없음).
- 신규 테스트 `tests/backend/integration/close_period/test_reopen_in_pending.py`(TC-FR-AUTH-22-01-IT 표기, 소유자 목록 노출·요청자 비노출).

## 테스트
- 최초(변경 전): `reports/junit-first-be-WO-312.xml` close_period+approvals 286건 중 7 실패(대상 7건 정확히 일치).
- 변경 후 전체 회귀(`reports/junit-it-WO-312.xml`): work_log, sales_confirm, settlement, payment, cost, cost_allocation, sales, approvals, close_period, tests/qa, tests/backend/db = 1459 통과 / 2 실패. 7건 모두 통과.
- 2 실패는 tests/qa 권한 매트릭스(`close-monthly` 경로 파라미터 해석 400)로 RESULT-WO-310 §6의 qa 해석기 이월분. 이 WO 변경과 무관.
- ruff 오류 0.

## 보수적 기본값·참고
- CLOSE_PERIOD_REOPEN 신규 테스트는 소스 등록과 함께 작성(소스가 없을 때 빈 목록이 되어 실패하는 구조). 월은 2020-01(이전 월 순서 규칙을 피하려는 선택).
- 커밋·DDL·운영 DB 변경 없음. dashboard(WO-309) 미접촉.
