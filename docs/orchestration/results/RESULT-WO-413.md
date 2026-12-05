# RESULT-WO-413 — 승인 대기 목록 정합(QA-D-066·type 별칭)과 pest 범위 조회 공개 함수

**PASS(자기보고, qa 미검증).** 신규 32건 통과, 회귀 1,502 통과·0 실패(한 프로세스, `reports/junit-it-WO-413.xml`). 선실패 `reports/junit-first-WO-413.xml`: 32건 중 20 실패·12 통과. `mypy`(approvals·pest·pest_ai) 0, 변경 모듈 `ruff` 0. `python -m app.db.sweep` 0건(다른 pytest 없음 확인 후 조회만, 삭제할 것 없음).

## ① 변경(구현)
| 파일 | 내용 | 근거 |
|---|---|---|
| `backend/app/modules/approvals/router.py` | `_member` 의존성: 선언 코드 `SALES_VIEW` 유지(`permission_code` 속성, 린터 R2/R3 그대로) → `authorize` 통과 시 기존 컨텍스트, 권한 없으면 "지정 농가(없으면 임의 농가)의 활성 소속" 확인 후 소속 컨텍스트로 폴백, 소속 없음·타 농가 지정은 403, 토큰 없음 401. 항목별 승인 권한·Data Scope 필터는 `sources.py`(변경 없음). SALES_VIEW 없는 호출자 응답에서는 `amount` 제거. `TYPE_ALIASES = {STORAGE_DISPOSAL, DISPOSAL → STORAGE_APPROVE}`, 알 수 없는 type은 400 | ADR-0063 항목 4, ADR-0180 §3, RESULT-WO-408 §⑤ |
| `backend/app/modules/pest/service.py`, `__init__.py` | 공개 `pest_scope(conn, pest_log_id, *, lock=False) -> PestScope`(+`PestScope`), `__all__`·문서 반영 | PD-33, RESULT-WO-403 요청 |
| `backend/app/modules/pest_ai/service.py` | `pest_disease_log` 범위 직접 SQL·`PestLogScope` 삭제, `pest_log_scope`는 `pest.pest_scope` 위임(동작 불변, 행 잠금 유지) | 위와 동일 |
라우트 린터(`tests/qa`)·`KNOWN_TYPES`·`sources.py` 단일 import 지점 가드는 변경하지 않았다.

## ② 신규 테스트
`tests/backend/integration/approvals/test_pending_membership_alias.py`(21건: FW·CO·SYS_ADMIN 빈 목록 200·모든 type 필터·타 농가/무소속 403·무토큰 401·금액 비노출·린터 선언 유지·별칭 3종·알 수 없는 type 6종 400·KNOWN_TYPES 불변), `tests/backend/integration/pest/test_pest_scope_public.py`(7건: export·필드·취소·문자열 id·404·행 잠금·pest_ai 직접 SQL 부재·동작 불변).

## ③ 수정한 기존 단언(원문·사유; 사유 모두 ADR-0063 항목 4·ADR-0180 §3·QA-D-066, 나머지 단언 불변)
| 파일·테스트 | 원문 | 수정 |
|---|---|---|
| approvals/test_pending.py `test_roles_without_any_sales_right_get_403` | `403 PERMISSION_DENIED` + `"items" not in body` | 200 + items `[]` + total 0 (이름 변경) |
| approvals/test_pending_settlement.py `test_roles_without_any_sales_right_are_403` | 동일 | 동일 |
| storage_disposal/test_disposal_pending.py `…are_403_on_the_list` | `403 PERMISSION_DENIED` (+폐기 id 비노출 유지) | 200 + items `[]` |
| settlement/test_settlement_services.py `…are_403_on_the_approval_list` | `403 and "items" not in body` | 200 + items `[]` |
| close_period/test_close_reopen.py `…refuses_roles_without_a_sales_right…` | 3역할 `403 PERMISSION_DENIED` | 3역할 200 + items `[]`; 타 농가·무소속 403 단언 유지 |
| authz_xcut/test_xcut_fw_sensitive.py `test_money_reads_are_refused…` | 모든 경로 `is_denied(r)` | approvals/pending만 200+빈 items, 금액 키 없음 검사 유지 |
(앞 5개 폴더 외 authz_xcut는 허용 경로 밖이지만 "해당 403 기대 테스트 최소 수정" 조항을 적용.)

## ④ 후속·미해결(WO-416 qa 몫, 이 WO 밖)
1. `tests/qa/test_w3_gate.py`(~L346 FW denied 목록의 `GET /approvals/pending`)과 `tests/qa/test_permission_matrix.py`(선언 코드 SALES_VIEW 기준 일반 매트릭스: 비보유 역할 403 기대)는 이제 이 라우트에서 어긋난다. 수정하지 않았다(qa 소유, 허용 경로 밖). 매트릭스는 이미 W4 `source_id` 해석기 부재로 먼저 실패 중. 제안: 매트릭스에 이 라우트 한 건만 "소속 멤버 200·빈 목록" 예외 등재, w3_gate는 목록에서 제외 후 별도 200 단언.
2. 케이스 SALE-04-05·AUTH-22-13·SETTLE-01-05(QA-D-066에서 현행 403으로 정정했던 것)를 빈 목록으로 되돌려 정정, QA-D-066 종결 표시(DEFECTS.md는 qa).
3. `authz_xcut test_no_route_a_field_worker_may_call_returns_a_money_key` 2건은 이 WO 이전부터 실패(W4 경로의 id 해석기 미등록) — WO-416.
4. API 명세 §18 권한 문구는 이미 "로그인 사용자"라 변경 불필요. 선언 코드 SALES_VIEW는 린터용이며 실제 요건은 소속 확인(코드 주석 명시) — 린터 R3가 "코드 선언"만 보므로 qa가 정적 검사로 보완할지 판단.
