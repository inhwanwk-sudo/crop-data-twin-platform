# RESULT-WO-302 — 공동비용 배분·재배분·취소, 보조금 3유형 (FR-COST-03/04/07/09)

## ① 요약
**판정: 조건부 PASS (자기 보고, qa 재검증 전).** 대상 BE 케이스 35건(IT 30 + UT 5) 모두 테스트로 존재·통과, skip 0. 검증 명령 결과 **221 passed, 0 failed**(cost_allocation 90 = UT 43 + IT 47, subsidy IT 31, 회귀 cost 100). `ruff check backend`(+새 테스트 경로) 0, `mypy app/modules/{cost_allocation,subsidy}` 0. 가드: route lint·`tests/backend/db`(TC-DB-06 포함) 통과. `tests/qa/test_permission_matrix.py` 2건 실패는 WO-301 때와 같은 원인(하네스 해석기 미등록, ⑥) — 이 WO가 새로 만든 실패는 아님(첫 실패가 `cost_log_id`에서 멈춰 이 WO 경로까지 도달하지 못함).
조건부 사유: 케이스↔명세 불일치와 설계 공백(⑤), FR-COST-04-09의 엔드포인트 검증은 WO-308 몫.

## ② 변경 파일 (수정 가능 경로 밖 0건)
- `backend/app/modules/cost_allocation/{__init__,rules,schemas,gates,service,router}.py` (신규)
- `backend/app/modules/subsidy/{__init__,rules,schemas,gates,service,router}.py` (신규)
- `tests/backend/integration/cost_allocation/{conftest,alloc_tcmark,test_alloc_create,test_alloc_reallocate,test_alloc_cancel}.py`
- `tests/backend/integration/subsidy/{conftest,sub_tcmark,test_sub_register}.py`
- `tests/backend/unit/cost_allocation/{test_alloc_rules_unit,test_subsidy_rules_unit}.py`
- `reports/junit-first-WO-302.xml`, `reports/junit-it-cost_allocation.xml`, WO-302.md 진행 로그, 이 문서.
- 공유 파일·`database/ddl`·`tests/qa`·matrix/test_cases.csv 수정 0건, 커밋·푸시 0건.

## ③ 실행·최초 결과
1. 구현 전 최초 실행(`pytest tests/backend/integration/cost_allocation tests/backend/integration/subsidy tests/backend/unit/cost_allocation --continue-on-collection-errors`): **78 failed, 0 passed, 2 collection errors**(UT 두 파일은 모듈 없음) → `reports/junit-first-WO-302.xml`. 멱등 케이스(같은 키 재생·다른 본문 409·키 없음 400·새 키 재시도·4xx 미저장)도 이 시점에 이미 작성되어 실패로 기록됨.
2. 구현 후 첫 실행: UT 43 통과. IT 78건 중 **3건 실패** — 모두 테스트 쪽 오류(리스트 항목 오류의 `field_errors` 필드명이 `target_crop_cycle_ids.0` 형태라 정확 일치 검사가 틀림 2건, 같은 월 마감을 두 케이스 파라미터가 공유한 테스트 데이터 충돌 1건). 구현 무변경, 테스트 보정(`has_field_error` 접두 일치, 케이스별 다른 월) 후 통과.
3. 검증 명령: `python -m pytest tests/backend/integration/cost_allocation tests/backend/integration/subsidy tests/backend/unit/cost_allocation tests/backend/integration/cost -p no:cacheprovider --junitxml=reports/junit-it-cost_allocation.xml` → **221 passed**.
4. 회귀: `tests/qa/test_route_lint.py`, `tests/backend/db` 통과. `tests/qa/test_permission_matrix.py` 85 통과 · 2 실패(⑥).
5. DB: 임시 스키마 `test_<hex>`만 사용. 종료 후 `python -m app.db.sweep`에서 7~10개가 남아 보였으나 모두 병렬 WO(판매 등)의 활성 스키마였다(각 스키마에 `ALLOCATED` 행·보조금 행 0건으로 확인, 내 세션 스키마는 fixture가 정리) → 본인 고아 0. 운영 farm_db `public` 쓰기·DDL 0.

## ④ TC 통과표 (모두 PASS)
COST-03: 01·02·03·04(IT)·05(UT)·08(UT)·09(IT) / COST-04: 01·02·03(IT)·04(UT)·07(IT)·08(UT)·09(IT, ⑤ C-1) / COST-07: 01·02·03·06·07(IT) / COST-09: 01~12·16·17·18(IT)·13(UT).
추가 케이스: 멱등 5종(같은 키 재생·같은 키+다른 본문 409·키 없음 400·새 키 재시도(생성=업무 중복 409 CONFLICT, PUT=구버전 CONCURRENT_UPDATE, 취소=INVALID_STATE_TRANSITION)·4xx 미저장 후 같은 키 재전송)을 POST·PUT·cancel·보조금 POST 각각에, 준비 계정 403(POST·PUT·cancel·보조금), FW 금액 전송 403, 재배분 중 실패 주입 시 그룹 전체 롤백(`audit.record`가 예외를 던지게 해 금액·updated_at·행 수 불변 확인), 한 작형이라도 마감(월·시즌, 새 대상·기존 대상) 시 전체 409·불변, 감사 1건(전후값 포함), 취소 후 합계 제외, 라운딩 잔차, 알 수 없는 id 403/비 UUID 404, 다른 농가 대상 403.

## ⑤ 설계 공백·불일치·가정

### A. 케이스↔명세/케이스끼리 불일치 (qa 정정 요청, 코드를 케이스에 맞추지 않음)
1. **보조금 등록 역할**: TC-FR-COST-04-01/04-03/07-01/07-03은 허용 역할 "FO, FM"(DDL 18의 `COST_CREATE` 보유 역할에서 자동 생성), 그러나 TC-FR-COST-07-07은 "FARM_MANAGER → 403", FR-COST-07 본문·Permission 매핑표 v1.12는 **FARM_OWNER 전용**. 한 엔드포인트에서 FM의 정상 호출이 성공(04-01)이자 403(07-07)일 수 없다. FR 본문·매핑표·07-07 쪽을 따라 **FARM_OWNER만 허용**, FM·그 외 403으로 구현했고(`COST_CREATE` 권한 코드는 공유하므로 서비스에서 역할 확인), 테스트는 FO 정상·FM 포함 나머지 403으로 작성. 04-01·04-03·07-01·07-03의 허용 역할 목록에서 FM 삭제 정정 필요(qa). 권한 매트릭스 하네스는 `json={}`로 호출하므로 FM도 본문 검증 400까지 가서 "권한 계층 통과"로 판정되어 기존 매트릭스와 충돌하지 않는다.
2. **TC-FR-COST-03-02 "필수 필드 하나씩 제거"의 본문 예**가 `allocation_basis:'테스트'`, `cost_category:'테스트'` 같은 자리표시값이다. 유효 분류·기준이 아니면 400이 맞아 케이스 본문 정정 필요(WO-301 A-2와 같은 문제). 필수 목록에 `target_crop_cycle_ids`가 빠져 있으나 명세상 필수(2개 이상)이므로 필수로 처리.
3. **TC-FR-COST-03-09 / 09-16**의 `basis`는 명세·다른 케이스의 `allocation_basis`와 이름이 다르다 → 둘 다 받는다(`AliasChoices`).
4. **TC-FR-COST-04-09**("profit-summary에 노출")는 `GET /crop-cycles/{id}/profit-summary`가 WO-308 몫이라 이 WO에서 엔드포인트 응답으로 검증할 수 없다. 이 WO는 그 입력(`subsidy_breakdown_of_cycle`)과 공식(`profit_effect`)을 서비스 수준으로 검증했다(테스트 이름은 TC-ID 그대로). **FR-COST-04는 WO-308이 응답 노출을 같은 TC-ID로 증명할 때까지 Done 보류 권고.**
5. API 명세 v1.26 E절은 "작형별 배분 금액 필수(합계≠금액이면 422)"인데 케이스(03-01·03-09·09-16)는 대상 작형 목록만 보낸다. 둘 다 만족하도록 `allocated_amounts`(작형별 금액)를 **선택** 필드로 두고, 주면 합계 검증(422), 없으면 기준(AREA·PERIOD)으로 서버가 계산한다.

### B. 설계 공백 (보수적 기본값, 메인 세션이 PENDING_DECISIONS에 올릴 것)
1. **배분 기준 코드**: FR-COST-03 문장의 면적·기간·사용량만 코드 `AREA`/`PERIOD`/`USAGE`로 둠(ADR-0012의 작업시간·매출비중·저장량·출하량은 코드 미정이라 제외, 새 코드 임의 도입 금지). `AREA`=작형 `cultivation_area_m2`(없거나 0이면 422), `PERIOD`=재배일수(시작=`actual_start_date` 없으면 `planned_start_date`, 끝=`end_date`, 둘 중 하나라도 없으면 422), `USAGE`=읽어 올 수치가 없어 `allocated_amounts` 필수(없으면 422). 기준 코드 집합·USAGE 정의는 결정 필요.
2. **잔차 규칙(ADR 없음)**: 각 몫은 0.01원 단위로 버림(ROUND_DOWN), 남은 잔차(작형당 최대 0.01)는 **가중치가 가장 큰 작형**에, 동률이면 목록 앞쪽 작형에 더한다. 합계는 항상 정확히 보존. 금액은 소수 2자리 초과 400(반올림 규칙 미도입), 총액 > 0, 상한 1e12.
3. **날짜**: 명세 본문에 발생일이 없어 `incurred_date` 선택(기본 오늘, Asia/Seoul). 마감 검사·월 집계에 필요. 그룹의 날짜·비용 항목·인식 기준은 PUT으로 바꿀 수 없다(총액·기준·대상 작형만).
4. **인식 기준**: `recognition_basis` 선택(기본 MANAGEMENT), 그룹 단위 단일 값(ADR-0110 §3). 감가상각 CASH 422, 임차료(`LAND_RENT_COST`)는 모든 대상이 임대 필지(`LEASED`)일 때만(WO-301 A4와 동일).
5. **보조금 본문**: 명세에 `crop_cycle_id`·발생일·비용 항목이 없으나 `cost_log.crop_cycle_id`가 NOT NULL이라 작형을 필수로 추가, 발생일은 선택(기본 오늘), 비용 항목(`cost_category`/`cost_detail_code_id`)은 선택(기본 `ETC` 분류·코드 없음; 운영비 보전형이 어느 항목을 줄이는지 지정하는 용도). 명칭 최대 200자. 인식 기준은 MANAGEMENT 고정.
6. **금전 API 처리**: 명세 0.5.3 목록의 배분 2개(POST·PUT)에 더해 **배분 취소 POST와 보조금 POST도** `IdempotentRoute`+`require_operational_account`로 처리(WO-301 추가분과 같은 총괄 지시 취지). PUT은 `expected_updated_at`(그룹 행 `updated_at`의 최댓값) **필수**(0.5.3), 취소는 선택. 응답의 `updated_at`이 그룹 버전이다.
7. **새 키 재시도 이중 처리 방지(정의 없어 보수적 기본값)**: 배분 생성은 같은 대상 작형 집합·항목·발생일·기준·총액의 살아 있는 그룹이 있으면 409 CONFLICT(농가 단위 advisory lock), 보조금 생성은 같은 작형·유형·명칭·금액·발생일의 살아 있는 행이 있으면 409. PUT은 새 키로 재전송해도 읽어 온 버전이 낡아 409 CONCURRENT_UPDATE, 취소는 409 INVALID_STATE_TRANSITION.
8. **감사 키**: 배분 그룹 테이블이 없어 `audit_log.entity_type='cost_log'`, `entity_id`=allocation_group_id로 그룹당 1건(before/after에 총액·기준·상태·행별 금액)을 기록한다(생성 CREATE, 재배분 UPDATE, 취소 CANCEL). 행 단위 감사는 만들지 않는다. 다른 화면이 `entity_id`로 cost_log 행을 찾으면 그룹 id 감사는 안 잡힌다(알려진 차이).
9. **재배분 대상 생략**: PUT에서 `target_crop_cycle_ids`를 생략하면 "현재 금액이 0보다 큰 작형"을 그대로 유지(이전에 빠져 0이 된 작형은 빠진 채로). null 명시는 400. 대상 1개도 허용(POST는 2개 이상).
10. **조회 엔드포인트 없음**: 명세에 배분·보조금 전용 GET이 없어 만들지 않았다(`GET /cost-logs`·`/cost-logs/summary`의 `subsidy_breakdown`으로 조회). 공개 서비스 `get_allocation_group`·`list_allocations_of_cycle`만 제공. 보조금 정정·취소는 기존 `PATCH /cost-logs/{id}`·`POST /cost-logs/{id}/cancel`(보조금 행은 수기 행이라 허용, 테스트로 확인).
11. 보조금이 운영비 보전형으로 비용보다 클 때 `total_cost_amount`가 음수가 되는 것을 그대로 둔다(클램프·ADR 없음).

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- **qa(WO-316) World.ids 해석기**: `allocation_group_id` = 하네스 농장의 작형 2개에 `rf.insert("cost_log", crop_cycle_id=<각 작형>, cost_category='ETC', cost_origin='ALLOCATED', allocation_basis='AREA', allocation_group_id=<같은 uuid>, amount=500, incurred_date=…, recognition_basis='MANAGEMENT')` 두 행. `FARM_OWNED_PARAMS`에 `allocation_group_id` 추가(알 수 없는 id·다른 농가 id는 403이므로 농가 소유 파라미터). 허용 역할: 세 경로 모두 FO·FM(PUT은 본문 `{}`이면 400, 취소도 400). 보조금 POST도 FO·FM이 권한 계층을 통과(FM은 본문이 유효할 때만 403).
- **하네스 보강 필요**: `IdempotentRoute` 경로는 `Idempotency-Key` 없으면 400이 권한 검사보다 먼저 나온다. 매트릭스 하네스가 `json={}` 호출에 키 헤더를 붙이지 않으면 거부 역할·타 농가가 403이 아니라 400이 되어 `test_every_guarded_route…`/`test_farm_outsider…`가 실패한다(WO-301의 POST/PATCH/cancel `/cost-logs`에서 이미 발생). 쓰기 요청마다 새 키 헤더를 붙이도록 보강 필요.
- **WO-308(손익)**: `from app.modules.subsidy import subsidy_breakdown_of_cycle, profit_effect, Breakdown` — 비용 합계는 `app.modules.cost.cost_total_by_basis`(보조금 제외·배분 행 포함). 배분 정보는 `app.modules.cost_allocation.list_allocations_of_cycle`/`get_allocation_group`. 두 공개 서비스는 커밋하지 않는다.
- **WO-310(마감)**: 배분 행은 `incurred_date` 월과 각 대상 작형의 시즌 마감으로 잠긴다(`close_guard.assert_open`).
- 공유 파일(`core/**`, `main.py`) 변경 요청 없음. 새 모듈은 `register_module_routers`가 자동 등록.

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션. JUnit: `reports/junit-first-WO-302.xml`(78 실패·2 수집 오류), `reports/junit-it-cost_allocation.xml`(221 통과).

## ⑧ 남은 일
qa: ⑤ A-1~5 케이스 정정(역할 목록·자리표시 본문·`basis` 표기·04-09 증명 위치), 해석기·키 헤더 보강(⑥). 메인: ⑤ B-1·B-2·B-5·B-6 PENDING_DECISIONS 등록. WO-308: profit-summary 응답으로 FR-COST-04-09 증명.
