# RESULT-WO-301 — 비용 조회·수기 등록·정정/취소·총액 기준·임차료·장비 보유비용 (FR-COST-01/05/06/08, FR-EQUIP-03)

## ① 요약
**판정: 조건부 PASS (자기 보고, qa 재검증 전).** 대상 BE 케이스 33건 모두 테스트로 존재·통과, skip 0. `tests/backend/integration/{cost,labor,equipment,work_log_edit}` **406 passed, 0 failed**. `ruff check backend tests/backend/integration/cost` 0, `mypy app`(backend) 0. 가드: route lint·TC-DB-06 등 통과. `tests/qa/test_permission_matrix.py` 2건은 `cost_log_id` 해석기 미등록으로 실패(qa 등록 대상, ⑥). sweep 최종 고아 0.
조건부 사유: 케이스↔명세 불일치와 설계 공백(⑤).

## ② 변경 파일 (수정 가능 경로 밖 0건)
- `backend/app/modules/cost/{__init__,rules,schemas,service,gates,router}.py`
- `tests/backend/integration/cost/{conftest,cost_tcmark,test_cst_rules_unit,test_cst_list_summary,test_cst_create,test_cst_patch_cancel,test_cst_equipment}.py`
- `reports/junit-first-WO-301.xml`, `reports/junit-it-cost.xml`, WO-301.md 진행 로그, 이 문서.

## ③ 실행·최초 결과
1. 구현 전: `pytest tests/backend/integration/cost --continue-on-collection-errors` → **86 failed, 2 passed, 1 error**(`reports/junit-first-WO-301.xml`).
2. 구현 후 첫 실행: 54 중 1건 실패 — 테스트 쪽 오류(표준일당 중복 삽입), 구현 무변경. 이후 94 통과, 추가 테스트 후 cost 폴더 전체 통과.
3. 검증 명령: 406 passed(`reports/junit-it-cost.xml`). 회귀(route lint, matrix, db, material, work_log, crop_cycle) 378 통과·2 실패(matrix, ⑥).

## ④ TC 통과표 (모두 PASS)
COST-01: 01·02·03(UT)·06·07·08 / COST-05: 01·02·03·06 / COST-06: 01·02·03·06 / COST-08: 01~08·11·12·13 / EQUIP-03: 01·02·03·04·05·06(UT)·09·10. 추가: 이중 집계 0(노무 1행+labor_usage 현금), 마감 월·시즌 409, 낙관적 잠금, 동시 취소 1회, 감사 전후값, 보조금 별도 표시.

## ⑤ 설계 공백·불일치·가정
A. 케이스↔명세 (qa 정정 요청)
1. COST-08-02 "필수 필드 하나 제거 → 400"은 PATCH 부분 수정과 모순: 생략=200(테스트 명시), 형식 위반·사유 누락·null은 400.
2. 예시 본문 `cost_category:'테스트'`는 유효 분류(MATERIAL/LABOR/EQUIPMENT/POST_HARVEST/LOGISTICS/ETC)가 아니라 400. 케이스 본문 정정 필요.
3. COST-01-07이 쓰는 `GET /cost-logs/summary`는 API 명세에 없음 → 케이스대로 추가(`basis` 기본 MANAGEMENT).
B. 설계 공백 (보수적 기본값)
1. `cost_log`에 equipment_code_id 열이 없음(명세 POST는 받음) → 수기 행의 장비 연결을 `source_table='equipment_code'`, `source_id`로 저장(수기 판정에 포함). **DDL 후보: cost_log.equipment_code_id**.
2. DDL 18 시드에 `LAND_RENT_COST` 없음(FR-COST-06이 명시). 테스트는 ETC 하위에 삽입. **시드 추가 필요**. 임차료는 필지 `ownership_type='LEASED'` 작형에만 허용(아니면 422). field 모듈 공개 함수가 없어 SQL로 읽음.
3. 총액: ADR-0098 포함표 준수 — 구매(CASH 자재)=현금만, 사용(MANAGEMENT 자재)=경영원가만, 노무 현금=`labor.cost_summary().cash_cost_amount`, 감가상각=경영원가만(CASH 등록 422), 그 밖은 양쪽. WO 본문 "관리원가(모든 인식 기준 포함)"은 포함표와 충돌해 포함표를 따름. 보조금 행은 두 총액 제외·`subsidy_breakdown` 별도(정책 적용은 WO-308).
4. POST/PATCH/cancel `/cost-logs`는 API 0.5.3 목록(비용은 배분 2개뿐)에 없어 IdempotentRoute·준비 계정 차단 미적용(FR-AUTH-06은 판매·정산·회계확정만). 총괄이 필요 시 route_class·state_check 추가만 하면 됨. PATCH/cancel `expected_updated_at` 선택.
5. 금액 >0, 소수 2자리 초과 400(반올림 규칙 미도입), 상한 1e12. 장비 연결은 장비비 5항목+EQUIPMENT_COST에만. 자동·배분 행 PATCH/cancel은 409 INVALID_STATE_TRANSITION+안내.
6. 목록은 `limit`(1~500, 기본 100)·`offset`, 응답 `{items,total,limit,offset}`. `/equipment-usages`는 계정을 farm_business_id 또는 유일 소속에서 결정(복수면 400).
7. UT는 허용 경로 때문에 `tests/backend/integration/cost/test_cst_rules_unit.py`에 둠.

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- **중복 라우트**: `GET /equipment/cost-summary`를 cost 라우터가 두 모드(crop_cycle_id=WO-208 동작 그대로 위임, equipment_code_id/기간=FR-EQUIP-03)로 처리. 패키지명 순서로 cost가 먼저 등록되어 equipment/router.py의 동명 라우트는 사실상 죽은 코드 → 메인 세션이 제거 검토.
- **World.ids 해석기(qa, WO-316)**: `cost_log_id` = `rf.insert("cost_log", crop_cycle_id=<하네스 작형>, cost_category='ETC', cost_origin='DIRECT', amount=1000, incurred_date=…, recognition_basis='MANAGEMENT')`; FARM_OWNED_PARAMS에 추가. 허용: GET /cost-logs·summary FO·FM·AM(crop_cycle_id 쿼리 필수), POST·PATCH·cancel FO·FM(빈 본문은 400), /equipment-usages·/equipment/cost-summary FO·FM·AM.
- **공개 서비스(`app.modules.cost.__all__`)**: `list_cost_logs`, `count_cost_logs`, `get_cost_log`, `get_cost_log_scope`, `cost_total_by_basis(conn, crop_cycle_id, basis)`(Decimal), `cost_summary`, `create_cost_log`, `update_cost_log`, `cancel_cost_log`, `equipment_usage_history`, `equipment_cost_summary`, `check_equipment_code`.
- WO-302: 배분 행(ALLOCATED)은 양 기준에 포함, allocation_group_id 유지, 직접 정정은 409로 막혀 있음.

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션. JUnit: junit-first-WO-301.xml(86 실패), junit-it-cost.xml(406 통과).

## ⑧ 남은 일
qa: matrix 해석기·케이스 정정(A-1~3). 메인: B-1·B-2 DDL/시드 결정, 중복 라우트 정리.

## 추가분 (총괄 지시: 금전 API 보강)
- `POST /cost-logs`, `PATCH /cost-logs/{id}`, `POST /cost-logs/{id}/cancel`을 `IdempotentRoute` 하위 라우터(`money`, `router`에 include)로 옮기고 `require_operational_account`를 적용(gate·cycle_context에 `state_check`). 이로써 ⑤ B-4(미적용 가정)는 폐기. GET·장비 경로는 그대로.
- 케이스 추가(`test_cst_create.py`): 준비 계정 403(등록·정정·취소), 같은 키 재생(행 1개·감사 1건), 같은 키+다른 본문 409 IDEMPOTENCY_CONFLICT, 키 없음 400, 새 키 재시도 — 생성은 **업무 중복 보호**(같은 작형·항목·금액·발생일·기준·장비의 살아 있는 수기 행이 있으면 409 CONFLICT, 작형 단위 advisory lock), 취소는 409 INVALID_STATE_TRANSITION·감사 1건. 기존 테스트 헬퍼는 요청마다 새 키를 자동 부착.
- 가정: 중복 보호 기준은 위 6개 값(보수적 기본값). 새 테스트는 구현과 같은 단계에서 작성해 별도의 실패 선행 JUnit은 없음(기존 junit-first-WO-301.xml은 원 33건 기준).
- 결과: cost 폴더 100 통과, ruff(cost)·mypy(cost) 0. 총괄 수용 사항: 장비 연결(source_table='equipment_code')은 DDL 후속, LAND_RENT_COST는 DDL 29 시드, 관리원가는 ADR-0098 유지.
