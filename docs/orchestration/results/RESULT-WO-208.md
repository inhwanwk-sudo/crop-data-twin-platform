# RESULT-WO-208 — 장비 투입·장비비 계산·정정 연쇄 (FR-EQUIP-01·02·05·06·07)

## ① 요약
**판정: 조건부 PASS (자기 보고, qa 재검증 전).** WO 대상 BE 케이스 25건(TC-ID 기준)이 모두 테스트로 존재하고 통과했다(장비 통합·단위 **61건 통과, 실패 0, skip 0**). 영향 폴더(work_log·material_usage 통합 + work_log 단위) 159건 통과(회귀 없음). `ruff check`(장비 경로)·`mypy backend/app` 오류 0(전체 `ruff check backend`는 병렬 WO-207 `modules/labor`·WO-206 `modules/material_stock` 파일의 38건 때문에 실패 — 내 경로 아님).
조건부인 이유: 케이스↔명세 불일치(§5 A), 설계 공백 보수적 기본값(§5 B), `tests/qa` 린터·매트릭스 3건 실패는 내 라우트가 원인이 아님(R3는 WO-211 `GET /me/notifications` 등, 매트릭스는 `crop_cycle_id`·`work_log_id` 등 해석기 미등록. 장비 라우트 위반 0건 확인).
수정 가능 경로 밖 수정 0건(WO 진행 로그·이 RESULT·`reports/` 제외). 공유 파일 변경 0건, `core/**` 무수정. 커밋·푸시·설치·git 되돌리기 0건, 운영 farm_db public 접근 0건(임시 스키마만), `.env` 값 비기록, 매트릭스·DDL·ADR 변경 0건.
테스트 먼저: `reports/junit-first-WO-208.xml` — 구현 전 61건 전부 실패.

## ② 변경 파일
코드: `backend/app/modules/equipment/{__init__,rules,schemas,service,gates,router}.py` (모듈 자동 등록).
테스트: `tests/backend/integration/equipment/{conftest,eq_tcmark,test_equipment_create,test_equipment_patch,test_equipment_summary,test_equipment_rules}.py`. 단위(UT) 케이스도 WO의 수정 가능 경로가 이 폴더뿐이라 `test_equipment_rules.py`로 같은 폴더에 둠(DB 픽스처 미사용).
기타: WO-208 진행 로그, 이 RESULT, `reports/junit-first-WO-208.xml`·`junit-it-equipment.xml`·`junit-it-equipment-regression.xml`.

## ③ 실행 명령과 최초 실행 결과
1. 구현 전: `python -m pytest tests/backend/integration/equipment -p no:cacheprovider -q --junitxml=reports/junit-first-WO-208.xml --continue-on-collection-errors` → 61 failed.
2. 구현 후 첫 실행: `python -m pytest tests/backend/integration/equipment -p no:cacheprovider --junitxml=reports/junit-it-equipment.xml` → **61 passed, 0 failed, 0 skipped**(약 12초). 이후 린트 정리 뒤 재실행도 61 통과.
3. 회귀: `pytest tests/backend/integration/work_log tests/backend/integration/material_usage tests/backend/unit/work_log` → 159 passed.
4. `ruff check backend/app/modules/equipment tests/backend/integration/equipment` 오류 0, `mypy backend/app/modules/equipment` 0, `mypy backend/app` 151개 파일 0.
5. `pytest tests/qa/test_route_lint.py tests/qa/test_permission_matrix.py` → 20 passed, 3 failed(위 사유, 장비 무관).

## ④ TC 통과표 (모두 PASS, 테스트 이름에 TC-ID, `@trace FR-xxx`)
| FR | TC-ID | 결과 |
|---|---|---|
| FR-EQUIP-01 | 01-01, 01-02, 01-03, 01-07, 01-08 | PASS 5/5 (01-02 문구 충돌 §5 A-1·A-2) |
| FR-EQUIP-02 | 02-01, 02-02, 02-03(UT), 02-06(UT), 02-07 | PASS 5/5 |
| FR-EQUIP-05 | 05-01, 05-02, 05-03, 05-06 | PASS 4/4 |
| FR-EQUIP-06 | 06-01, 06-02, 06-03, 06-06 | PASS 4/4 (06-06 코드 7종 등록은 create 테스트에서 7종 모두 POST 성공으로 확인; 마스터 코드 조회 GET 자체는 WO-103 영역) |
| FR-EQUIP-07 | 07-01, 07-02, 07-03, 07-04, 07-05(UT), 07-08 | PASS 6/6 (07-02 문구 충돌 §5 A-2) |

추가 검증: 역할 3 × 계정 지정 유무 매트릭스(FO·FM·FW 허용, SM·AM·CO·SA 403), 타 농가·구성원 없는 계정·미배정/회수 FW 403, 미존재 id 403, 비 UUID 404, 무토큰 401, 한 트랜잭션 롤백(생성·정정 비용 단계 실패 주입), 마감 월(작업일 기준)·시즌 마감 409 `CLOSED_PERIOD`+재오픈 안내·다른 달 허용·재오픈 후 허용, 취소 일지 409, FW 응답 금액 비노출, 계산 기준 3종, 단가 없음 경고, 낙관적 잠금, 0 행 최종성, 감사 전후값, 공개 함수 `cancel_equipment_for_work_log`, 요약의 취소 행·취소 일지·타 작형 제외.

## ⑤ 설계 공백·불일치 (가정 포함) — 메인 세션이 PENDING_DECISIONS에 올릴 것
### A. 케이스 ↔ 명세 불일치 (qa 정정 요청, 원문 보존)
1. **TC-FR-EQUIP-01-02/05-02/06-02 "필수 필드 하나씩 제거(equipment_code_id …) → 400"** 대 **01-08 "equipment_code_id 없이 POST → 422"**·API 명세 §8(ADR-0076: 코드가 없거나 EQUIPMENT_TYPE이 아니면 422). 명세·01-08을 따라 **코드 누락/null/미존재/다른 분류/대분류(상세 아님)는 422 `UNPROCESSABLE`**, UUID 형식 위반·숫자 등은 400. qa: 01-02의 "equipment_code_id 제거"를 422로 정정 요청.
2. **TC-FR-EQUIP-01-02·07-02 "usage_hours, usage_area_m2 를 하나씩 제거"**: 01-07은 "사용시간·면적 둘 다 없으면 400"(둘 중 하나면 201)이고 WO 공통 규칙은 "PATCH는 부분 수정(생략=변경 없음)"이다. 하나만 제거해서는 400이 되지 않는다. 둘 다 없음·0·음수·기준과 수량 불일치만 400. 07-02의 "(또는 0)" 값 대입도 PATCH에서 0은 취소 정정(07-01 설명: "사용시간·면적=0으로 정정")이라 둘 다 0일 때만 취소, 한쪽만 0이고 다른 쪽이 양수면 기준 수량 검사로 판정. qa: 문구 정정 요청. PATCH "rate_basis 제거"도 생략 허용(200).
3. 케이스 본문 예 `ownership_type: '테스트'`·`rate_basis: '테스트'`는 형식 예시일 뿐 유효값은 OWNED/RENTED, HOUR/AREA/FLAT(DDL CHECK).
4. 계정은 작업일지가 정한다: `?farm_business_id=`는 작업일지 계정과 같을 때만 통과(다르면 403). 알 수 없는 id = 타 계정 id = 403, 비 UUID 경로 404(QA-D-036).
### B. 설계 공백 (보수적 기본값, 결정 필요)
1. **계산식(FR-EQUIP-02)**: HOUR = 사용시간×단가, AREA = 작업면적(㎡)×단가, FLAT = 단가 그대로(임차 단가 직접). 고르지 않은 기준의 수량은 영향 없음. 소수 둘째 자리 half up(PD-30 확장, 자재 WO-205와 동일). 단가 단위(㎡당)는 명세에 없어 ㎡당으로 해석. 감가·연료 등은 ADR-0053대로 `POST /cost-logs`(W3)이며 여기서 계산하지 않음.
2. **비용 상세 코드**: 임차 → `EQUIPMENT_RENTAL_COST`, 보유 → 상위 `EQUIPMENT_COST`(ADR-0053은 하위 5종 사용을 말하나 보유 장비의 사용당 비용에 맞는 하위 코드가 없음). `cost_category='EQUIPMENT'`, `recognition_basis='MANAGEMENT'`, `cost_origin='DIRECT'`, `source_table='equipment_usage'`. 임차료 현금 기준 행은 만들지 않음(명세 없음). 소유 구분을 PATCH로 바꾸면 비용 코드도 같이 바뀜.
3. **단가 없음**: `total_cost_amount` NULL, `cost_log` 0원 행 생성, 응답 `warnings[UNIT_RATE_MISSING]`(보유 장비는 항상 뜰 수 있음). 단가를 주면 `rate_basis` 필수, 기준 HOUR/AREA는 해당 수량 필수.
4. **0 정정=취소 표현**: `equipment_usage`에 취소 열이 없어 사용시간·면적 둘 다 0 = 취소 행. 행은 남고 총액 0, 연결 `cost_log`는 0원+`cancelled_at/by/reason`(ADR-0057, 집계 제외). 0 행 재정정은 409 `INVALID_STATE_TRANSITION`. 둘 다 NULL로 지우려 하면 400(0을 명시해야 취소). PATCH 0 정정의 감사 행동은 `UPDATE`, `cancel_equipment_for_work_log`는 `CANCEL`.
5. **장비 코드 규칙**: `code_detail`(category_group `EQUIPMENT_TYPE`)이며 상위 분류(parent)가 있는 활성 상세여야 함(대분류 COMMON/RICE_SPECIFIC 자체는 422). `equipment_name`은 코드 명칭으로 서버가 채우며 본문의 `equipment_name`은 수용하되 무시(명세 "직접 입력 불가"의 처리 방식은 미정). PATCH로 장비 코드·이름 변경은 400(틀리면 0 정정 후 새 행).
6. **FIELD_WORKER**: 등록은 배정된 작형의 모든 작업일지(ADR-0168), 정정은 본인 작성 일지만(명세). GET `/work-logs/{id}/equipment`는 명세대로 `EQUIPMENT_VIEW`(FO·FM·AM) — FW·CO·SM·SA 403. FW 응답에서 `unit_rate_amount`·`total_cost_amount`·`cost_amount`·`unit_price_amount` 제거.
7. **`extra_data.unit_label`(설계 공백, DDL 요청 후보)**: `equipment_usage`에 `extra_data` 열이 없다(DDL 1~25). 입력은 검증해 받되 영속 저장 열이 없어 CREATE 감사 이미지에만 남기고 GET에는 나오지 않는다. 정식 저장은 `equipment_usage.extra_data JSONB` DDL 초안이 필요.
8. **요약 응답 모양**(명세에 필드명 없음): `{crop_cycle_id, totals, by_ownership[], by_rate_basis[], by_equipment[]}`, 각 항목 `usage_count, usage_hours, usage_area_m2, total_cost_amount`. 취소 행(수량 0)·취소된 작업일지·타 작형 제외. `crop_cycle_id` 필수(없으면 400). 장비 단위·기간 변형(`equipment_code_id`·`period_*`, FR-EQUIP-03)과 `cost_log` 5종 집계는 WO-301 몫.
9. **낙관적 잠금**: 명세에 없고 금전·승인 API가 아니므로 선택 필드 `expected_updated_at`만(보내면 409 `CONCURRENT_UPDATE`). 행 잠금은 항상 건다.
10. **`equipment_usage`에 작성자 열 없음**: "누가"는 `audit_log`로만 남음.

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- 공유 파일 변경 요청 없음. 허용 목록 요청 없음(라우트 4개 모두 권한 선언).
- **qa(WO-216) — `World.ids` 해석기 목록**:

| 경로 파라미터 | 해당 행을 만드는 방법 |
|---|---|
| `work_log_id` (`POST·GET /work-logs/{work_log_id}/equipment`) | WO-203 해석기와 같은 작업일지. POST는 본문 `{equipment_code_id:<EQUIPMENT_TYPE 상세 id, 예 TRACTOR>, ownership_type:"OWNED", usage_hours:1}`가 필요(본문 `{}`는 400). GET은 `EQUIPMENT_VIEW`(FO·FM·AM 허용, FW·CO·SM·SA 403). 쿼리 `?farm_business_id=`는 일지 계정과 같을 때만 통과. |
| `equipment_usage_id` (`PATCH /equipment-usages/{equipment_usage_id}`) | `rf.insert("equipment_usage", work_log_id=<위 일지>, equipment_name="트랙터", ownership_type="OWNED", usage_hours=1)["equipment_usage_id"]`. 본문 `{}`는 400. FW는 본인이 작성한 일지의 사용만 정정 가능(타인 작성이면 403): 해석기가 만든 일지의 `user_id`를 FW로 하거나 FW 케이스 예외 처리. |
| (쿼리) `crop_cycle_id` (`GET /equipment/cost-summary`) | 하네스 작형 id. 필수(없으면 400), FO·FM·AM만 허용. |

- **공개 서비스 함수(PD-33, `app.modules.equipment.__all__`)**: `create_equipment_usage(conn, ctx, work_log_id, body: EquipmentCreate)`, `update_equipment_usage(conn, ctx, usage_id, patch: EquipmentPatch)`, `cancel_equipment_for_work_log(conn, work_log_id, reason, actor_user, *, actor_role=None) -> list[dict]`(WO-209), `get_equipment_usage(conn, id)`, `list_equipment_of_work_log(conn, work_log_id)`, `get_equipment_usage_scope(conn, usage_id) -> LogScope`, `cost_summary_of_cycle(conn, ctx, crop_cycle_id)`, `OWNERSHIP_TYPES`, `RATE_BASES`, `EquipmentCreate`, `EquipmentPatch`. 모두 커밋하지 않음.
- **WO-204(동기화)**: 배치의 `equipment[]`는 `create_equipment_usage`를 호출할 수 있음(ctx는 EQUIPMENT_CREATE 필요). 같은 `client_temp_id` 멱등은 이 WO에 없음(열 없음).
- **WO-209**: 작업일지 취소 시 `cancel_equipment_for_work_log` 호출, 마감 판정은 호출자 몫. 비용 귀속은 `cost_log.source_table='equipment_usage'`.
- **WO-301**: `GET /equipment/cost-summary`의 장비·기간 변형과 `GET /equipment-usages`를 같은 모듈(`router.py`·`service.cost_summary_of_cycle` 옆)에 추가하면 됨.
- **프런트**: 오류 — 마감 409 `CLOSED_PERIOD`, 취소 일지·0 행 재정정 409, 코드 누락/오류 422 `UNPROCESSABLE`, 형식 400, 권한/미배정/타인 작성(FW 정정) 403. `warnings[UNIT_RATE_MISSING]` 표시.

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션. JUnit: `reports/junit-first-WO-208.xml`(구현 전 61 실패), `reports/junit-it-equipment.xml`(61 통과), `reports/junit-it-equipment-regression.xml`(159 통과).

## ⑧ 남은 일
- qa(WO-216): 해석기 등록, 케이스 정정 요청 A-1·A-2, 후속 WO와 연쇄 확인(FR-COST-02 BE는 WO-209).
- 메인: B-1(단가 단위·계산식), B-2(보유 장비 비용 코드), B-4(0 정정 표현), B-7(`extra_data` DDL 요청 여부)를 PENDING_DECISIONS에 기록.
- WO-209(일지 취소 연쇄), WO-301(FR-EQUIP-03 비용 5종·장비 단위 요약)은 후속.
