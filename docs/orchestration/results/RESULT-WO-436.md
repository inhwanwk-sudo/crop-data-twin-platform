# RESULT-WO-436 — W5 감사 결과 수정(백엔드): QA-D-090~094·098 (ADR-0182, 2026-12-04)

## ① 요약
ADR-0182 결정 1~5와 총괄 보충 6(QA-D-098)을 구현했다. WO-501이 고정한 strict xfail 15건은 모두 통과로 바뀌었고(표식만 제거, 단언 불변), WO-505의 QA-D-098 xfail 1건도 통과로 바뀌었다. 영향 폴더 회귀 감소 0, 실패 0. 신규 DDL 없음, 운영 farm_db `public` 쓰기 없음, 커밋·푸시 없음, matrix/test_cases 수정 없음.
**Gate 5 선결 조건**: QA-D-091 교체로 코드가 DDL 29 열(`payment_log.updated_at/updated_by`, `sales_log.sales_channel_name`, `cost_log.equipment_code_id`, `evidence_photo.description`)을 직접 읽고 쓴다. 운영 `farm_db` 는 DDL 29 미적용이므로 **DDL 29 적용 후에만 이 코드를 배포**해야 한다(Gate 5 인계표 항목).

## ② 결함별 처리
| 결함 | 처리 | 파일 |
|---|---|---|
| QA-D-093 (High) | 선실패 먼저 확인(`reports/junit-first-WO-436.xml`, `--runxfail` 2건 실패: TC-FR-AUTH-25-208·214, 타인 수확 PATCH·취소가 200). `_assert_may_write_record`(FIELD_WORKER만의 호출자는 `created_by == 본인`, 아니면 403 `PERMISSION_DENIED`)를 정정·취소에 추가, 행 잠금 직후 판정. FARM_OWNER·FARM_MANAGER 무제한. xfail 2건 통과 | `backend/app/modules/harvest/service.py` |
| QA-D-090 | 서비스 맨 앞에서 `cancel.require_reason` → 400 `VALIDATION_FAILED`(field_errors `reason`). 필지는 소유자 변경 권한 판정(403) 뒤 항상 사유 필수. 임대차 PATCH 스키마에 `reason` 추가, 감사 행에 사유 기록(전에는 NULL). 작업계획·작형은 감사·이력에 사유가 그대로 들어감 | `field/service.py`·`field/schemas.py`·`work_plan/service.py`·`work_plan/schemas.py`·`crop_cycle/service.py` |
| QA-D-092 | `include_cancelled`(기본 false) 추가: disaster·growth·harvest·storage-lots·market-risks 목록. 포함 시 취소 행도 items 에 나오고 합계(`totals`)·집계는 살아 있는 행만(harvest) | 각 `router.py`·`service.py` |
| QA-D-091 | ① 입금: `_SELECT` 를 `p.*`, 낙관적 잠금 값=`payment_log.updated_at` 열, 정정 `UPDATE` 에 `updated_at=now(), updated_by`, 취소는 `cancel_with_columns(touch_updated_by=True)`(신규 선택 인자, 기본 동작 불변) ② 판매: INSERT·PATCH 가 `sales_log.sales_channel_name` 저장(OTHER 외 채널은 NULL, OTHER→다른 채널은 이름 비움), 감사 전용 덧붙임 제거(열이 읽기에 그대로 나옴) ③ 비용: 신규 행은 `equipment_code_id` 열(source_table NULL), 응답 `equipment_code_id` 는 열 우선·과거 `source_table='equipment_code'` 행은 읽기 호환, 장비 비용 요약·중복 방지도 둘 다 인식 ④ `evidence_photo.description` 재해·폐기 증빙 업로드 저장, 사진 응답과 로트 거래 사진 목록에 `description`. 응답 필드 이름 불변 | `payment/service.py`·`core/cancel.py`·`sales/service.py`·`cost/service.py`·`disaster/photos.py`·`disaster/evidence.py`·`storage_disposal/photos.py`·`storage_disposal/service.py`·`storage/service.py` |
| QA-D-094 | `# @trace FR-AUTH-25`(`core/cancel.py`·`audit.py`·`close_guard.py`), `# @trace FR-PLAN-06, FR-AUTH-05`(푸시 구독 비활성 라우트). 주석만 | 해당 4개 |
| QA-D-098 | `POST /auth/login`·`/auth/refresh` 응답에 `Cache-Control: no-store`·`Pragma: no-cache`(`_no_store`). 기존 테스트 xfail 표식 제거 + 신규 테스트 1건(Pragma·오류 응답 401 유지) | `modules/auth/router.py`, `tests/nfr/sec/test_security_extended.py` |
| QA-D-099 | **이번에 변경하지 않음**(총괄 결정): Gate 5 웹 프록시의 본문 크기 제한(`client_max_body_size`)으로 이월. strict xfail 유지 | — |
| QA-D-095·096 | ADR-0182 결정 6대로 현행 유지(설계 후속) | — |

## ③ 기존 테스트 정정 목록 (원문·사유; 나머지 단언 불변)
사유 필수화(QA-D-090)로 사유 없는 PATCH 가 400 이 되어 의도(상태 409·200 성공·감사 확인 등)를 지키려고 **PATCH 본문에 `"reason": "정정 사유"`만 추가**했다(요청 본문 외 단언 변경 없음). 사유 자체를 검증하는 본문(`reason: ""`, `5`, 없음)은 그대로 둔다.
- `tests/backend/integration/field/test_field_crud.py`: `test_patch_field_by_permitted_roles`(2곳)·`test_patch_field_validation`(3곳)·`test_cancel_field_twice_and_with_active_cycle`(1곳) PATCH 본문.
- `field/test_field_lease.py`: `test_patch_lease_contract`·`test_patch_lease_validation`(본문 `{**body, "reason"}`)·`test_cancel_lease_state_and_audit`·`test_ownership_type_switch_and_multiple_contracts`·`test_lease_changes_do_not_touch_past_cycles`.
- `field/test_field_owner.py`: 같은 소유자 재전송+이름 변경 1곳(FM). `field/test_field_patch_partial.py`+공용 `tests/backend/factories/wo106c_patch_cases.py`: `check_patch_case(extra=None)` 인자 추가(요청 본문에만 합침, 비교 대상 아님; 기본값이면 master_code·variety 호출은 불변), 필지·임대차 호출만 `extra={"reason": ...}`.
- `crop_cycle/test_cycle_patch.py`(`_patch` 헬퍼가 기본 reason 보충, 본문이 자체 `reason` 을 가지면 유지)·`crop_cycle/test_cycle_transitions.py`(시즌 마감 PATCH 1곳).
- `work_plan/test_plan_update_cancel.py`(`_patch` 헬퍼 동일 방식)·`work_plan/test_plan_read_scope.py`(2곳)·`notification/test_notif_alert_job.py`(PATCH 3곳)·`tests/qa/test_w2_gate.py`(시즌 마감 PATCH cycle 1곳).
- **QA-D-093 때문에 바뀐 의도 정정**: `harvest/test_harvest_patch_cancel.py` 의 `test_correction_by_permitted_roles`·`test_cancel_by_permitted_roles` — 원문은 FARM_OWNER 가 만든 수확 기록을 FIELD_WORKER 가 수정·취소해 200 을 기대(바로 QA-D-093 의 위반). 이제 FIELD_WORKER 행은 **본인이 작성한 기록**으로 시험(`harvest/conftest.py::mk_harvest(role=...)` 선택 인자 추가, 기본 FARM_OWNER 불변). 타인 기록 403 은 xcut_audit TC-FR-AUTH-25-208·214 가 증명.
- **QA-D-091 교체 대상 단언 1건**: `cost/test_cst_patch_cancel.py::test_a_corrected_machine_cost_keeps_its_machine…`(TC-FR-COST-08-11) 의 `source_table == "equipment_code"`(파생 방식 고정 단언) → `source_table is None and equipment_code_id == TRACTOR`(열). 장비 응답·422 단언은 불변.
- `tests/backend/integration/xcut_audit/targets_extra.py::tok_payment`: 입금 잠금 값 도출을 감사 시각 파생에서 `updated_at` 열 조회로(헬퍼 교체, 단언 아님).

## ④ 실행 증거
| 구분 | 파일/명령 | 결과 |
|---|---|---|
| 선 증거 QA-D-093 | `reports/junit-first-WO-436.xml` (`--runxfail`) | 2 실패(TC-FR-AUTH-25-208·214) |
| 선 증거 090·091·092 | WO-501 `reports/junit-first-WO-501.xml`(`--runxfail`) | 15 실패 = 결함으로 고정한 xfail 15건 |
| 선 증거 098 | WO-505 strict xfail(`test_LOCAL_SEC_token_responses_are_not_cacheable`) | xfail |
| 사유 필수화 직후 기존 영향 | `reports/junit-first-WO-436-090.xml`·`junit-WO-436-impact2.xml` | 기존 테스트 약 45건이 reason·소유자·파생 단언으로 영향 → 위 ③ 정정 |
| 최종 A(field·crop_cycle·work_plan·master_code·variety·payment·sales·sales_confirm·sales_lot·settlement·cost·cost_allocation·equipment·disaster) | `reports/junit-WO-436-final-a.xml` | **2,013 통과 / 0 실패** |
| 최종 B(storage·storage_disposal·harvest·growth·market_risk·profit·close_period·auth·authz·authz_xcut·core·notification·work_log·pest·quality·xcut_audit·nfr/sec·tests/qa) | `reports/junit-be-xcut-audit-WO-436.xml` | **2,935 통과 / 4 xfail / 0 실패** (xfail 4 = QA-D-001·002·026·099, WO-505 소관 열린 결함) |
| xcut_audit 단독 | — | 248 통과(WO-501 15 xfail → 0, 회귀 방지 4건 추가 `test_wo436_regression.py`) |
| ruff / mypy | `ruff check backend/app` / `mypy backend/app` | All checks passed / 319 파일 0건 |
| sweep | `python -m app.db.sweep` | 고아 스키마 0(`--drop` 불필요) |
전체 단일 프로세스 pytest 는 WO-506 몫이라 실행하지 않았다. 폴더 지정 실행 외 영향 폴더(위 A·B)와 `tests/qa` 는 모두 포함.

## ⑤ 설계 공백·가정 (보수적 기본값)
1. 사유 검사 순서: 권한 게이트(403) → 사유(400) → 존재·상태·마감. 필지는 소유자 변경이면 FARM_OWNER·SYS_ADMIN 판정(403)을 사유보다 먼저 둔다(기존 FM 403 테스트 유지).
2. 판매 PATCH 의 채널 이름: OTHER 유지+이름 생략=저장값 유지, OTHER→다른 채널=이름 NULL, 다른 채널 선택 시 이름 보내면 400(기존 규칙). 설계 변경 아님.
3. 비용: 과거 `source_table='equipment_code'` 행은 DB 에 없을 수 있으나(0행) 읽기 호환을 유지한다(새 행은 열만 사용). 이후 정리 마이그레이션이 필요하면 별도 결정.
4. `harvest` 의 `created_by` NULL 행은 FIELD_WORKER 에게 타인 기록으로 취급(403, 닫힌 방향).
5. 증빙 `description` 은 재해·폐기 단건 업로드(필수 입력)에서만 저장한다. 재해·폐기 생성 시 다중 사진 업로드는 description 입력이 명세에 없어 NULL.
6. `evidence_photo.description` 을 폐기 승인 대기 건 응답 등 기존 사진 응답에 추가 필드로 노출(필드 추가이며 기존 이름 불변).

## ⑥ 공유 파일·다음 WO 메모
- **WO-437(FE)**: 정정 PATCH 4개(필지·작형 목표·작업계획·임대차)에 `reason`(필수, 400 `VALIDATION_FAILED`+`field_errors[reason]`) 전송 필요. 실백엔드 E2E `smoke_w5_chain.real.ts` 등에 해당 PATCH 가 있으면 사유 추가 필요(이번에 FE 파일은 건드리지 않음).
- **API 명세 후속 개정**: Core v1.26 엔드포인트 표 4행에 `reason(필수)`, 5개 목록의 `include_cancelled`, 목록·사진 응답의 `description`.
- **qa 재호출(WO-501 재검증)**: DEFECTS QA-D-090~094·098 상태를 Fixed(qa 재검증 대기)로 갱신해 두었다. FR-AUTH-05·25 Done 판정·matrix 갱신은 qa 몫(`trace_check`).
- **Gate 5**: ① DDL 29 적용 후 배포 ② QA-D-099 프록시 본문 한도.

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션(현재 '구현 완료·Evidence 대기'). 커밋·푸시 하지 않음.
