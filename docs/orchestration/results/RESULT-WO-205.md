# RESULT-WO-205 — 자재 투입: 등록(비료·농약 상세)·분류·정정·취소·비용·재고 연쇄 (FR-MATERIAL-01·02·05·07)

## ① 요약
**판정: 조건부 PASS (자기 보고, qa 재검증 전).** WO 대상 BE 케이스 21건(TC-ID 기준)이 모두 테스트로 존재하고 통과했다(자재 통합·단위 **77건 통과, 실패 0, skip 0**). 영향 폴더(work_log·work_plan·crop_cycle 통합 + work_log 단위) 281건 통과(회귀 없음). `ruff check backend`·`mypy backend/app` 전체 오류 0.
조건부인 이유(숨기지 않음):
- 케이스↔명세 불일치 4건(§5 A): 05-06(400 대 422), 07-02(필수 하나씩 제거 대 부분 수정), 07-02·01-02의 "quantity=0 (또는 0)", 01-02 기본 본문에 `material_name` 없음. 명세·ADR-0077·WO 공통 규칙을 따랐고 케이스는 고치지 않았다.
- `tests/qa/test_route_lint.py`·`test_permission_matrix.py` 3건은 여전히 실패하나 **내 라우트가 원인이 아니다**: 린터 R3는 WO-211 알림 라우트, 매트릭스는 `crop_cycle_id` 해석기 미등록(WO-201·202·203 RESULT와 동일). 내 라우트 3개는 린터 위반 0을 직접 확인했다(`work_log_id`·`material_usage_id` 해석기는 §6 표 — qa가 등록해야 매트릭스가 내 라우트를 돈다).
- 설계 공백 7건은 보수적 기본값으로 구현(§5 B).

수정 가능 경로 밖 수정 0건(WO 파일 진행 로그 + 이 RESULT + `reports/` JUnit만 예외 범위). 공유 파일 변경 0건, `core/**` 무수정. 커밋·푸시·설치·git 되돌리기 0건, 운영 farm_db public 접근 0건(임시 스키마 `test_<hex>`만), `.env` 값 비기록, 매트릭스·DDL·ADR 변경 0건. 병렬 WO-204·211 경로(`modules/work_log`·`work_plan`·worker·notification)는 읽기·공개 함수 호출 외 건드리지 않았다.
테스트 먼저: 구현 전 실행을 `reports/junit-first-WO-205.xml`로 저장(54건 실패 + 모듈 없음 수집 오류 1건).

## ② 변경 파일
신규 코드: `backend/app/modules/material_usage/{__init__,rules,schemas,service,gates,router}.py` (`main.py`는 모듈 자동 등록으로 연결).
신규 테스트: `tests/backend/integration/material_usage/{conftest,mat_tcmark,test_material_create,test_material_patch}.py`, `tests/backend/unit/material_usage/test_material_rules.py`. 팩토리는 새 파일 없이 기존 `RowFactory`·`create_user`·`add_membership`·`assign_field` 사용.
기타: `docs/orchestration/wo/WO-205.md` 진행 로그, 이 RESULT, JUnit `reports/junit-first-WO-205.xml`·`junit-it-material_usage.xml`·`junit-it-material_usage-regression.xml`.

## ③ 실행 명령과 최초 실행 결과
1. 구현 전: `python -m pytest tests/backend/integration/material_usage tests/backend/unit/material_usage -p no:cacheprovider -q --junitxml=reports/junit-first-WO-205.xml --continue-on-collection-errors` → **54 failed, 1 error**(라우트 404 / `app.modules.material_usage` 없음).
2. 구현 후 첫 실행(`-x`): 50 통과 후 1건 실패 — **테스트 쪽 오류**(헬퍼 `_make`가 `log_date`를 요청 본문으로 보냄 → 날짜 직렬화 오류). 구현 코드는 바뀌지 않았고 헬퍼만 고쳤다. 이후 전체 실행 77건 통과.
3. WO 검증 명령: `python -m pytest tests/backend/integration/material_usage tests/backend/unit/material_usage -p no:cacheprovider --junitxml=reports/junit-it-material_usage.xml` → **77 passed, 0 failed, 0 skipped** (약 10초).
4. 영향 범위: `python -m pytest tests/backend/integration/work_log tests/backend/integration/work_plan tests/backend/integration/crop_cycle tests/backend/unit/work_log ... --junitxml=reports/junit-it-material_usage-regression.xml` → 281 passed.
5. `python -m pytest tests/qa/test_route_lint.py tests/qa/test_permission_matrix.py` → 20 passed, 3 failed(위 사유, 내 라우트 무관). 내 라우트의 `route_lint.lint` 위반 0건을 별도 확인.
6. `ruff check backend tests/backend/{integration,unit}/material_usage` 오류 0, `mypy backend/app/modules/material_usage` 0, `mypy backend/app` 136개 파일 0 오류. (테스트 파일의 ruff 자동 수정은 `Decimal("20")`→`Decimal(20)`·미사용 언패킹 `_` 접두 뿐, 단언 불변. ruff·mypy 결과는 병렬 WO 진행 상태에 따라 달라질 수 있음.)

## ④ TC 통과표 (모두 PASS, 테스트 이름에 TC-ID, `@trace FR-xxx`)
| FR | TC-ID | 결과 |
|---|---|---|
| FR-MATERIAL-01 | 01-01, 01-02, 01-03, 01-07 | PASS 4/4 (01-02 문구 충돌 §5 A-3·A-4) |
| FR-MATERIAL-02 | 02-01, 02-02, 02-03, 02-06 | PASS 4/4 |
| FR-MATERIAL-05 | 05-01, 05-02, 05-03, 05-06, 05-07 | PASS 5/5 (05-06은 422, §5 A-1. 05-07 키 저장 위치 §5 B-6) |
| FR-MATERIAL-07 | 07-01, 07-02, 07-03, 07-04, 07-05(UT), 07-08, 07-09, 07-10 | PASS 8/8 (07-02 문구 충돌 §5 A-2) |

추가(비 TC) 검증: 권한 역할 3 × 계정 지정 유무 2 매트릭스(FO·FM·FW 허용, SM·AM·CO·SA 403, 타 농가·구성원 없는 계정·미배정/회수 FW 403, 미존재 id 403, 비 UUID 404, 무토큰 401), 한 트랜잭션 롤백(비용 행 생성 실패 주입 → 투입·상세·재고·감사 0건), 마감 월(작업일 기준)·시즌 마감 409 `CLOSED_PERIOD`+재오픈 안내·다른 달 허용·재오픈 후 허용, 취소된 작업일지 409, FIELD_WORKER 응답 금액 비노출(`unit_price_amount`·`total_cost_amount`·`cost_amount`), 단가 없음 경고, 음수 재고 경고(관리 품목만), 금액 반올림(half up 2자리), 낙관적 잠금(선택 `expected_updated_at` → 409 `CONCURRENT_UPDATE`), 0 행 최종성(409), 품목·유형·상세 수정 시도 400, 감사 전후값(수량·총액·비용·재고), 공개 서비스 함수(`cancel_usages_for_work_log` 재호출 시 빈 결과·감사 중복 없음).

## ⑤ 설계 공백·불일치 (가정 포함) — 메인 세션이 PENDING_DECISIONS에 올릴 것

### A. 케이스 ↔ 명세/WO 불일치 (qa 정정 요청, 원문 보존)
1. **TC-FR-MATERIAL-05-06 "material_type 'MACHINE' 등 4종 외 값 → 400"**: API 명세 §6(v1.13)·ADR-0077 검증 방법은 **422**다. 승인된 ADR 기준으로 구현·테스트했다(비어 있거나 문자가 아닌 값은 400, 비어 있지 않은 4종 외 문자열은 422 `UNPROCESSABLE`, `field_errors[material_type]`). qa: 케이스를 "4종 외 → 422"로 정정 요청.
2. **TC-FR-MATERIAL-07-02 "필수 필드를 하나씩 제거(quantity, unit, unit_price_type) → 400"**: 명세 PATCH는 `quantity, unit, unit_price_type, unit_price_amount + reason`을 나열할 뿐이고 WO 공통 규칙은 "PATCH는 부분 수정(생략=변경 없음)"이다. 생략은 허용(200)하고 **`reason` 생략·변경 값 전무·명시적 null(`quantity`·`unit`·`unit_price_type`)·형식 위반만 400**으로 구현했다. qa: "필드 하나 제거"를 "reason 제거"로 정정 요청.
3. **TC-FR-MATERIAL-01-02/02-02/05-02/07-02 "quantity=-1 (또는 0) → 400"**: POST는 0도 400(01-07 "quantity ≤ 0 은 400")이지만 **PATCH quantity=0은 취소 정정(07-09)이라 200**이다. 같은 문구가 PATCH 케이스(07-02)에 붙어 07-09와 모순. PATCH는 -1만 400. qa 문구 정정 요청.
4. **TC-FR-MATERIAL-01-02/02-02/05-02 기본 본문에 `material_name` 없음**: 명세 POST는 `material_name`을 입력으로 두고 `material_detail.material_name`은 NOT NULL이다. `material_name`을 필수로 구현했다(테스트는 이를 포함한 정상 본문에서 필수 5개를 하나씩 제거). 케이스 본문·"필수 4종" 문구 정정 필요.
5. **TC-FR-MATERIAL-01-01류 본문 예 `material_type: '테스트'`·`unit_price_type: '테스트'`**: 형식 예시일 뿐 유효값은 4종·ACTUAL/STANDARD다(WO-203과 같은 지적).
6. 계정은 작업일지가 정한다: `?farm_business_id=`는 작업일지의 계정과 같을 때만 통과(다르면 403), 없어도 됨. 알 수 없는 id = 타 계정 id = 403, 비 UUID 경로 = 404(WO-201~203 선례, QA-D-036).

### B. 설계 공백 (보수적 기본값으로 진행, 결정 필요)
1. **재고 상쇄 방식(A1)**: WO 본문은 "재고 상쇄는 ADJUSTMENT 방식"이라고 쓰지만 API 명세 §6 PATCH 행은 "`material_stock_txn`(USAGE_DEDUCTION, related_input_usage_id) **수량** 갱신"이고 ADR-0054 패턴 B도 같은 말이다(ADJUSTMENT 상쇄는 Extended `inventory_txn`의 규칙). **명세 문구대로 연결된 USAGE_DEDUCTION 행의 수량을 제자리 갱신**하고 감사(전후 `stock_qty`)로 이력을 남긴다. 한 투입당 USAGE_DEDUCTION 1행이 유지되어 WO-206의 txn_type별 합산이 맞는다. ADJUSTMENT 방식으로 바꾸려면 ADR이 필요(함수 한 곳 `_apply`).
2. **0 정정·취소의 표현(A1·A2)**: `input_usage`에는 취소 열이 없어 **수량 0 = 취소 행**. 행·상세·재고(`txn_qty` 0)는 남고, 연결 `cost_log`는 금액 0 + **`cancelled_at/by/reason` 표시**(ADR-0057, 집계 제외, `cancel.cancel_with_columns`가 `cost_log` CANCEL 감사 1건 추가). 0 행은 다시 고칠 수 없다(409 `INVALID_STATE_TRANSITION`; 새 행을 추가). `PATCH` 0 정정의 투입 감사 행동은 `UPDATE`, `cancel_usages_for_work_log`는 `CANCEL`.
3. **비용 상세 코드(A3, 정지 조건에 해당 — 보수적으로 진행)**: SEED→`SEED_COST`, FERTILIZER→`FERTILIZER_COST`, PESTICIDE→`PESTICIDE_COST`(ADR-0029 14개 코드), OTHER는 대응 상세 코드가 없어 **대분류 `MATERIAL` 코드**를 `cost_detail_code_id`로 쓴다(`cost_category='MATERIAL'`). `육묘비`(SEEDLING_COST)·`관수비` 등은 자재 대분류에 대응하지 않아 쓰지 않음. `recognition_basis='MANAGEMENT'`(ADR-0110: 사용 비용), `cost_origin='DIRECT'`, `incurred_date`=작업일, `source_table='input_usage'`·`source_id`=투입 id. 현금 기준 행은 만들지 않는다(구매 비용은 `POST /materials/stock` PURCHASE, WO-206 — ADR-0097 중복 방지).
4. **금액 계산(A4)**: `수량 × 단가`를 정확한 Decimal로 계산해 **소수 둘째 자리 half up**(PD-30 방식을 금액에 확장; 새 규칙이므로 확인 필요). **단가가 없으면**(FW 입력 등) `total_cost_amount`는 NULL, `cost_log` 행은 **금액 0으로 생성**하고 응답에 `warnings[UNIT_PRICE_MISSING]`; 이후 PATCH로 단가를 주면 같은 행이 채워진다. 표준단가 테이블이 없어 `unit_price_type=STANDARD`도 단가는 클라이언트가 입력해야 한다. 응답 금액은 JSON 숫자(float)로 직렬화(WO-203과 동일).
5. **재고 음수(A5, 정지 조건 보수안)**: 허용하고 `warnings[NEGATIVE_STOCK]`(`balance_qty`, `unit`)만 반환. 잔량은 같은 농가·단위·정규화 품목 키(`material_stock_txn`에 키·대분류 열이 없어 이름을 서버에서 정규화해 비교)의 Σ`txn_qty`. **입고·구매·조정 기록이 한 번도 없는 품목은 관리 대상이 아니라 경고하지 않는다**(재고를 안 쓰는 농가에 상시 경고 방지). WO-206이 같은 키 규칙(`material_name_key`)을 쓰도록 공개했다.
6. **`material_name_key` 저장 위치(A6, 설계 공백)**: ADR-0077은 키를 만든다고만 하고 DDL 1~25에는 `material_detail`·`material_stock_txn`에 키 열이 없다(`material_safety_stock`만 있음). TC-05-07 "원문과 정규화 키가 함께 저장"을 위해 **`material_detail.extra_data->>'material_name_key'`**에 저장하고 응답 `material_name_key`로 노출한다. 키 규칙: NFKC(전각→반각)·소문자·모든 공백 제거(ADR-0077 §4 예시 통과). 정식 열이 필요하면 DDL 초안(`material_detail.material_name_key`·`material_stock_txn.material_name_key` + 인덱스)을 요청.
7. **FIELD_WORKER 범위(A7)**: 등록(POST)은 배정된 작형의 **모든** 작업일지에 가능(ADR-0168, 일지 작성자 제한 없음 — 명세에 없는 제한을 만들지 않음). 정정(PATCH)은 **본인 작성 작업일지만**(명세 "FIELD_WORKER는 본인 작성 작업일지만"); 본인이 아니거나 배정이 회수되면 403. 관리자(FO·FM)는 계정 전체.
8. **유형별 상세 입력 모양(FR-MATERIAL-02)**: 명세에 본문 필드명이 없어 중첩 객체 `fertilizer_detail{npk_ratio, application_method, application_amount_per_area}`, `pesticide_detail{target_pest, active_ingredient, phi_days(0~365 정수), dilution_ratio}`로 정했다(DDL 컬럼명 그대로, 모두 선택, 알 수 없는 키 400). 유형 불일치(비료에 농약 상세 등, SEED·OTHER에 상세)는 400 `field_errors[fertilizer_detail|pesticide_detail]`. **성분비 형식 검증은 하지 않았다**(명세에 형식 없음). 상세 수정은 PATCH 범위 밖(명세: 품목·유형 수정 불가 → 틀리면 0 정정 후 새 행).
9. **낙관적 잠금**: 명세 PATCH에 `expected_updated_at`이 없고 ADR-0059상 금전·승인 API만 대상이라 **선택 필드**로만 받는다(보내면 비교 → 409 `CONCURRENT_UPDATE`). 행 잠금(`FOR UPDATE`)은 항상 건다.
10. **GET `/work-logs/{id}/materials`**: 권한은 명세대로 `MATERIAL_VIEW`(시드: FO·FM·AM) — **FIELD_WORKER·CONSULTANT는 403**(WO 본문의 "FW 노출 규칙 판단"은 응답 필터로 해결: POST·PATCH 응답에서 금액 제거). 응답 `{items:[…]}`는 작성순, 0 정정 행도 `is_cancelled`와 함께 포함(집계용이 아님). 페이지·필터 없음(명세에 없음).
11. **`input_usage`의 `created_by`·`updated_by` 부재**: 투입 행에는 작성자 열이 없어 "누가"는 `audit_log`(`performed_by`, `actor_role`)로만 남는다.
12. **작업일지 취소 연쇄(WO-209용)**: `cancel_usages_for_work_log`는 권한·마감 판정을 하지 않는다(호출자가 작업일지에 대해 이미 판정). 호출 시 살아 있는 투입을 모두 0 정정+비용 취소+재고 0으로 만들고 감사 `CANCEL`을 투입별로 남긴다. 작업일지 취소 후에는 PATCH·POST가 409.

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- 공유 파일 변경 요청 없음. 허용 목록 요청 없음(라우트 3개 모두 `gates.usage_gate`로 권한 선언).
- **qa(WO-216) — `World.ids` 해석기 목록**:

| 경로 파라미터 | 해당 행을 만드는 방법 |
|---|---|
| `work_log_id` (`POST·GET /work-logs/{work_log_id}/materials`) | WO-203 해석기와 같은 작업일지(`rf.insert("work_log", crop_cycle_id=<하네스 작형>, user_id=<계정 app_user_id>, log_date=<날짜>)`; 하네스가 FW를 그 작형에 배정). POST는 본문 `{material_type:"FERTILIZER", material_name:"x", quantity:1, unit:"kg", unit_price_type:"ACTUAL"}`가 필요(본문 `{}`는 400이라 허용 역할의 `not in (401,403,404,500)` 검사는 통과). GET은 `MATERIAL_VIEW`(FO·FM·AM만 허용, FW·CO·SM·SA 403 — 시드 기준). 쿼리 `?farm_business_id=`는 작업일지 계정과 같을 때만 통과. |
| `material_usage_id` (`PATCH /material-usages/{material_usage_id}`) | `rf.insert("input_usage", work_log_id=<위 작업일지>, material_type="SEED", quantity=1, unit="kg")["input_usage_id"]`(상세·비용·재고 행 없이도 동작, 연쇄 UPDATE는 0행). 본문 `{}`는 400. **FW는 본인이 작성한 작업일지의 투입만 정정 가능**(타인 작성이면 403): 허용 역할 FW 검사를 통과시키려면 해석기가 만든 작업일지의 `user_id`를 FW 계정으로 하거나 FW 케이스를 예외로 둘 것. IDOR 점검용 `FARM_OWNED_PARAMS`에 `work_log_id`·`material_usage_id`를 추가하면 타 농가 id 403을 확인한다. |

- **공개 서비스 함수(PD-33, `app.modules.material_usage.__all__`)**: `create_usage(conn, ctx, work_log_id, body: MaterialCreate)`(작업일지 접근 재확인·마감·상세·직접 비용·재고 차감·감사, 커밋 안 함, 서비스 단위 savepoint), `update_usage(conn, ctx, usage_id, patch: MaterialPatch)`(비용·재고 연쇄, 0 = 취소 정정), `cancel_usages_for_work_log(conn, work_log_id, reason, actor_user, actor_role=None) -> list[dict]`(WO-209), `get_usage(conn, id)`, `list_usages_of_work_log(conn, work_log_id)`, `get_usage_scope(conn, usage_id) -> LogScope`, `record_usage_deduction(conn, *, farm_business_id, material_name, quantity, unit, unit_price, txn_date, input_usage_id, actor_user)`(재고 차감 훅 — WO-206 인터페이스; 이 WO는 `material_stock_txn` 기록까지만 하고 조회·안전재고·요약은 WO-206), `material_name_key(name)`(ADR-0077 키), `MATERIAL_TYPES`, `MaterialCreate`, `MaterialPatch`. 모두 커밋하지 않는다.
- **WO-204(동기화)**: 배치의 `materials[]`는 `create_usage`를 그대로 호출할 수 있다(ctx는 MATERIAL_CREATE 보유 필요, 본문은 `MaterialCreate`). 같은 `client_temp_id` 멱등은 이 WO에 없다(투입 행에 임시 ID 열이 없음 — 필요하면 DDL 요청).
- **WO-206(재고)**: `material_stock_txn`에 `material_type`·키 열이 없다. 품목 키는 `material_name_key(txn.material_name)`로 맞추고(§5 B-6), 투입 차감 행은 투입당 1행(수량 제자리 갱신, 0 정정 시 0)이다. 현금 기준 구매 `cost_log`(`recognition_basis='CASH'`)는 이 WO가 만들지 않는다.
- **WO-207·208(인력·장비)**: 같은 패턴(마감 판정 = `get_log_date`/`LogScope.log_date`, 직접 비용 행 `source_table`/`source_id`, 0 정정=행 유지)을 따르면 WO-209가 한 방식으로 연쇄 취소할 수 있다.
- **WO-209**: 작업일지 취소 시 `cancel_usages_for_work_log` 호출. 마감 판정은 호출자 몫.
- **프런트(WO-224 등)**: 오류 — 마감 409 `CLOSED_PERIOD`(재오픈 안내), 취소 일지·0 행 재정정 409 `INVALID_STATE_TRANSITION`, 분류 4종 밖 422 `UNPROCESSABLE`, 형식·유형 불일치 400, 권한/미배정/타인 작성(FW 정정) 403. 응답 `warnings[]`(`UNIT_PRICE_MISSING`, `NEGATIVE_STOCK`)을 화면에 보여줄 것.

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션이 수행. 이 WO 시점 워크트리 기준 JUnit: `reports/junit-first-WO-205.xml`(구현 전, 54 실패+1 오류), `reports/junit-it-material_usage.xml`(77 통과), `reports/junit-it-material_usage-regression.xml`(work_log·work_plan·crop_cycle 281 통과).

## ⑧ 남은 일
- qa(WO-216): `work_log_id`·`material_usage_id` 해석기 등록(FW 정정 예외 포함), 케이스 정정 요청 A-1~A-4 처리(05-06 → 422, 07-02 문구, "(또는 0)" 문구, `material_name` 필수), 후속 WO와 연쇄 확인(FR-COST-02 BE 케이스는 WO-209).
- 메인: B-1(재고 제자리 갱신 vs ADJUSTMENT), B-3(OTHER 비용 코드), B-4(금액 반올림·단가 없음), B-5(음수 재고 경고 범위), B-6(품목 키 저장 위치·DDL 요청 여부)을 PENDING_DECISIONS에 기록.
- WO-206(재고 조회·안전재고·원가 요약), WO-207·208(인력·장비), WO-209(작업일지 취소 연쇄·비용 귀속), WO-210(사진)은 후속 WO.
