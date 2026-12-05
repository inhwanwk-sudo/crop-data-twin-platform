# RESULT-WO-303 — 수확 등록·단계별 수량·0 이하 검증·정정/취소

## 1. 요약
**자기보고: PASS(qa 미검증).** `harvest` 모듈(DOM-09)을 새로 만들어 FR-HARV-01~05의 BE 케이스 27건을 모두 통과시켰다. 통합+단위 246 통과·실패 0·skip 0, `ruff check backend/app/modules/harvest`·`mypy backend/app/modules/harvest` 오류 0. 가드(`tests/qa` 라우트 린터·`tests/backend/db` TC-DB-06 포함) 128 통과, 실패 3건은 이 WO 소관이 아님(아래 §3·§6).

## 2. 변경 파일 (수정 가능 경로 밖 0건)
- 신규 `backend/app/modules/harvest/`: `__init__.py`(공개 서비스), `rules.py`(순수 규칙), `schemas.py`, `gates.py`, `service.py`, `router.py`
- 신규 `tests/backend/unit/harvest/test_harvest_rules.py`
- 신규 `tests/backend/integration/harvest/`: `conftest.py`, `harv_tcmark.py`, `test_harvest_create.py`, `test_harvest_list.py`, `test_harvest_patch_cancel.py`, `test_harvest_services.py`
- 이 WO 파일의 진행 로그. `main.py`·core·DDL·matrix/test_cases.csv 변경 없음.

엔드포인트(`@trace`는 FR-HARV-01~05만): `POST /harvest-logs`(HARVEST_CREATE), `GET /harvest-logs?crop_cycle_id=`(HARVEST_VIEW), `PATCH /harvest-logs/{id}`·`POST /harvest-logs/{id}/cancel`(HARVEST_CREATE). 온라인 전용·IdempotentRoute 비대상(API §0.5.3 목록에 없음)·준비 계정 허용. 물리 삭제 없음(취소 = `cancelled_at/by/reason` + `audit_log` CANCEL).

공개 서비스(`__all__`): `get_harvest`, `list_harvests_of_cycle(conn, cycle_id, include_cancelled=False)`, `total_harvest_qty(conn, cycle_id) -> HarvestTotals`(count, period_start/end, raw/dried/processed/marketable/non_marketable 합계, 취소 제외), `marketable_qty_total(conn, cycle_id)`. WO-304는 `marketable_qty_total`로 잔여 수량을 계산하고, **판매 쓰기 전에 `crop_cycle` 행을 `SELECT … FOR UPDATE`로 잠가야** 한다(수확 정정·취소가 같은 잠금을 쓴다).

## 3. 실행 명령과 최초 실행 결과
- **구현 전 최초 실행(실패 증거)**: `python -m pytest tests/backend/unit/harvest tests/backend/integration/harvest -p no:cacheprovider -q --continue-on-collection-errors --junitxml=reports/junit-first-be-WO-303.xml` → **216 실패·1 통과·수집 오류 1**(`app.modules.harvest` 없음). 파일: `reports/junit-first-be-WO-303.xml`.
- **구현 후**: 같은 명령(`--junitxml=reports/junit-it-harvest.xml`) → **246 통과, 0 실패, 0 skip**(재시도 아님; 첫 구현 후 실행에서 테스트 쪽 오타 1건(audit_log 열 이름)만 고쳐 재실행).
- `ruff check backend/app/modules/harvest tests/backend/unit/harvest tests/backend/integration/harvest` → 통과. `mypy backend/app/modules/harvest` → 오류 0. (`ruff check backend` 전체의 E501 1건은 병렬 WO-301 `cost/rules.py`.)
- 가드: `python -m pytest tests/qa tests/backend/db` → 128 통과·3 실패: ① `test_permission_matrix` 2건 = 새 경로 파라미터 `harvest_log_id` 해석기가 `World.ids`에 없음(백엔드는 `tests/qa` 수정 금지, qa WO-316이 등록 — §6), ② `test_w2_gate::test_photo_upload_retry…` = WO-230이 QA-D-053을 해소해 xfail(strict)이 XPASS(WO-232 처리 대상). 라우트 린터(R1~R4)·TC-DB-06은 통과.
- sweep: `cd backend && python -m app.db.sweep` → 5개 `test_*` 스키마가 남아 있음(`test_b4c1f10a`, `test_b567bac3`, `test_bda02d5e`, `test_cf09dde0`, `test_f8f4ed59`). 내 실행은 모두 정상 종료·픽스처 정리되었고 병렬 WO(301·231 등)가 라이브 스키마를 가질 수 있어 `--drop`은 하지 않았다. **병렬 세션이 없을 때 총괄이 `sweep --drop`으로 정리 필요.**

## 4. TC 통과표 (BE 27건; 테스트 이름에 TC-ID, 파일은 `tests/backend/…`)
| TC-ID | 결과 | 테스트 |
|---|---|---|
| HARV-01-01, 03-01 (HAPPY) | PASS | test_harvest_create::test_create_by_permitted_roles (FO·FM·FW × 농가 지정 유무) 외 |
| HARV-01-02, 03-02 (VALID) | PASS | test_missing_required_field_is_400, test_format_and_range_violations…, test_non_object… |
| HARV-01-03, 03-03 (PERM) | PASS | test_roles_without_the_permission_are_403(SM·AM·CO·SA), test_other_farm_unassigned_worker…, 철회된 배정 FW 403 |
| HARV-01-07 | PASS | test_each_harvest_date_keeps_raw_quantity_and_moisture (수분율 0~100 경계) |
| HARV-02-01, 02-02 | PASS | test_harvest_list (역할·농가 지정·FW 범위·타 농가) |
| HARV-02-03 (UT) | PASS | unit test_period_is_min_to_max…, test_empty_and_all_cancelled… |
| HARV-02-07, 02-08 | PASS | test_several_dates…(기간 10/15~10/25), test_cancelled_harvest_is_out… |
| HARV-03-07, 03-08(UT) | PASS | test_stage_chain_raw_dried…, unit test_stage_consistency(14 경계) |
| HARV-04-01, 04-05 | PASS | POST·PATCH 모두 0·-1·-0.5·"0" → 400 `field_errors[raw_harvest_qty]`; 0.001·소수 허용 |
| HARV-05-01, 05-12 | PASS | test_correction_by_permitted_roles, 부분 수정, 마감 월·시즌 409(재오픈 안내)·재오픈 후 성공 |
| HARV-05-02 | PASS | test_patch_violations…(22 변형: 사유 누락·null·형식·단계 불일치·금지 필드) |
| HARV-05-03 | PASS | 사유 없으면 400·audit 0, 있으면 UPDATE 1건 before/after/actor_role |
| HARV-05-04, 05-14 | PASS | test_cancel_by_permitted_roles, 판매 침범 시 취소 409(데이터 불변) |
| HARV-05-05, 05-06, 05-07 | PASS | 사유 8변형 400 · 재취소 409 INVALID_STATE_TRANSITION · CANCEL audit 전후값 |
| HARV-05-08 | PASS | test_patch_by_roles_without_the_permission_is_403, 타 농가·미배정·없는 id 403·형식 오류 id 404 |
| HARV-05-13 | PASS | 판매 3,000 상태에서 3,800→2,500 정정 409 `CONFLICT`·`field_errors[marketable_qty]`·데이터 불변 외(취소·PENDING 판매, 다중 수확 합계, 저장 로트) |
추가: 최종 상태 작형 거부, 마감 월·시즌 409, FW 응답 금액 키 없음, 미인증 401, 공개 서비스 4종, 라우트 권한 코드·DELETE 부재.

## 5. 설계 공백·불일치 (가정 포함 — 모두 보수적 기본값으로 진행, 메인 세션이 PENDING_DECISIONS에 반영 요청)
1. **텍스트 불일치(정지 사유는 아님)**: API 명세 v1.26 §11 `raw_harvest_qty<=0 → 422` vs 케이스 TC-FR-HARV-04-05·WO 본문 "400 field_errors[raw_harvest_qty]". 케이스·WO 우선으로 **400 VALIDATION_FAILED** 구현(코드를 케이스에 맞춘 것이 아니라 케이스를 따른 것; 명세 §11 문구 정정은 설계 후속).
2. **TC-05-01 예시 본문**(`dried=processed=marketable=non_marketable=100`)은 TC-03-08(상품+비상품 > 가공후 → 400)과 모순 → 테스트는 일관된 값으로 작성. **TC-05-02 "필수 필드를 하나씩 제거"**는 PATCH 부분 수정 규칙(생략=변경 없음)과 충돌 → 필수는 `reason`뿐이며, null·형식 위반·사유 누락을 400으로 검증. qa 정정 검토 요청.
3. **A-1 작형 상태**: 등록·정정·취소는 PLANNED·IN_PROGRESS·HARVESTED에서만, SETTLED·CLOSED·CANCELLED·FAILED는 409 INVALID_STATE_TRANSITION. **수확 등록이 작형을 HARVESTED로 자동 전이하지 않는다**(명세에 전이 시점 없음; DDL 제약 아님 → 정지하지 않고 가정 기록). 필요하면 별도 결정.
4. **A-2 단계 일관성**(명세·DDL에 정의 없음): raw>0, 나머지 ≥0, 건조후≤원물, 가공후≤건조후(없으면 원물), 상품+비상품≤가공후(없으면 건조후→원물), 개별 초과는 해당 필드, 합 초과는 두 필드를 `field_errors`에 표시. `moisture_percent`는 케이스(TC-01-02)·명세 표(`?` 없음)에 따라 **POST 필수**, 범위 0~100.
5. **A-4 판매 한도 바닥**: Σ(취소 아닌 `marketable_qty`)가 이미 약정된 수량보다 작아지면 409 `CONFLICT`(+`field_errors[marketable_qty]`). 약정 = 취소 아닌 `sales_log.sold_qty`(PENDING 포함) 중 로트에서 나온 몫(`sales_lot_allocation`)을 뺀 값 + 취소 아닌 `storage_lot.initial_qty` + INBOUND `inventory_txn`(로트 판매는 로트 안에 이미 있으므로 이중 계산 안 함). 판매가능수량이 바뀌거나 취소할 때만 검사. 에러 코드는 명세에 `409`만 있어 계정 오류표의 `CONFLICT` 사용.
6. **PATCH에 `updated_at` 낙관적 잠금 없음**(§0.5.3 대상 아님; 행·작형을 FOR UPDATE). 변경 없는 PATCH는 400. FW도 배정된 작형의 어떤 수확이든 정정·취소 가능(권한 코드 HARVEST_CREATE, 본인 행 제한 근거 없음).
7. `weighing_slip_photo_url`(ADR-0060, WO 본문)은 선택 입력으로 받되 https URL 또는 상대 키(`..`·스킴·공백 금지)만 허용. GET /files 제공은 MVP 제외(§0.5 명세)이므로 저장·반환만. `notes`·`client_temp_id`는 노출하지 않음(온라인 전용). GET `?include_cancelled`는 명세에 없어 만들지 않음(취소 행은 목록에서 항상 제외). `GET /harvest-logs/{id}`도 명세에 없어 만들지 않음.
8. 목록은 페이지네이션 없음(QA-D-049 일괄 정비 대상). 응답에 금액 필드가 없어 FW 비노출 처리는 공통 필터만 적용.

## 6. 공유 파일 변경 요청·다음 WO 메모
- **qa(WO-316) `World.ids` 해석기 목록**:

| 경로 파라미터 | 테스트 데이터 생성 방법 |
|---|---|
| `harvest_log_id` | IN_PROGRESS 작형(FW 배정 포함)에 FO로 `POST /harvest-logs` `{crop_cycle_id, harvest_date:"2027-05-10", raw_harvest_qty:5000, dried_qty:4200, processed_qty:4000, marketable_qty:3800, non_marketable_qty:200, moisture_percent:21.5}` → 응답의 `harvest_log_id`(권한 매트릭스용은 PATCH/cancel이 상태를 바꾸므로 요청마다 새 행 권장, 취소는 1회성) |
| `crop_cycle_id` 쿼리 | 기존 해석기 재사용 |

  현재 `test_permission_matrix` 2건이 이 해석기 부재로 실패한다(WO-316 선행 전까지 예상된 실패).
- WO-304(판매): `harvest.marketable_qty_total`로 잔여 계산 + 작형 행 잠금(§2). 수확 정정이 판매량 이하로 내려가지 않도록 `sales_log` 비취소 합계를 이미 읽는다(취소 판매는 `approval_status='CANCELLED'`).
- WO-308(손익): `total_harvest_qty`(취소 제외 합계·기간) 사용.
- WO-322(수확 FE): 입력 수분율 필수, 오류는 400 `field_errors`, 판매 한도 위반은 409 `CONFLICT`(`marketable_qty`), 마감 월은 409 `CLOSED_PERIOD`.
- 병렬 WO-230이 해소한 `tests/qa/test_w2_gate.py` xfail(strict) XPASS는 WO-232 몫.

## 7. Evidence
커밋은 웨이브 종료 시 메인 세션. 증거 파일: `reports/junit-first-be-WO-303.xml`(최초 실패), `reports/junit-it-harvest.xml`(통과 246).

## 8. 남은 일
qa 독립 검증(WO-316), `World.ids` 해석기 등록, 위 §5 가정의 PENDING_DECISIONS 등록(특히 1·3·5), 잔여 `test_*` 스키마 sweep --drop(병렬 세션 종료 후), 명세 §11 422→400 문구 정정.
