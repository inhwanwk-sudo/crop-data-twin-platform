# RESULT-WO-230 — W3 사전 공통 BE (QA-D-053·057·058·059)

## 1. 요약
**PASS (조건부: 059의 GET 읽기 부분은 케이스 충돌로 보류, 아래 §5)**. 영향 폴더 회귀 805건 통과·실패 0·skip 0, 신규 59건 포함. ruff·mypy 오류 0. `python -m app.db.sweep` → 고아 test_* 스키마 0.

| 결함 | 결과 |
|---|---|
| QA-D-053 사진 업로드 멱등 | 구현. `Idempotency-Key` 헤더(ADR-0177 #1). 같은 사용자·키·경로·내용 재전송 = 최초 응답(같은 `file_id`, 201) 재생, 행·파일 증가 0. 내용(파일 바이트·channel·description)이 다르면 409 IDEMPOTENCY_CONFLICT. 헤더 없으면 현행 동작. 새 키 = 새 사진(5장 한도 PHOTO_LIMIT가 방지) |
| QA-D-057 `include_cancelled` | 구현. `GET /work-logs?include_cancelled=true|false`, true는 WORK_PLAN_UPDATE 보유(FO·FM)만, 그 외 403, 잘못된 값 400 INVALID_QUERY. 기본은 취소 제외 |
| QA-D-058 FW 본인 일지 정정(BE) | 코드 변경 없음, 보강 테스트로 증명(본인·배정·마감 전·사유 필수·낙관적 잠금·금액 비노출). 금액 키 전송은 현재 400(§5-2) |
| QA-D-059 하루 환산 시간 | 부분 구현. `PATCH /farm-businesses/{id}`: LABOR_MANAGE 보유 FM이 `labor_hours_per_day`만(+reason, expected_updated_at) 저장 가능, 응답은 `farm_business_id`·`labor_hours_per_day`·`updated_at`뿐. 다른 필드는 ACCOUNT_MANAGE 유지. **GET 읽기는 보류(§5-1)** |

## 2. 변경 파일 (수정 가능 경로 밖 0건)
- `backend/app/modules/work_log_photo/router.py` — `_store_once`(core `IdempotencyStore` 재사용, 내용 해시 비교; 멀티파트 경계가 매번 달라 원본 본문 해시를 쓸 수 없음). `IdempotentRoute`는 헤더 필수·본문 해시라 쓰지 않음(ADR: 헤더 없으면 현행 유지).
- `backend/app/modules/work_log/router.py`, `service.py` — `include_cancelled`(`ListQuery.include_cancelled`, `parse_list_query` 인자 추가·기본값이라 기존 호출 호환).
- `backend/app/modules/farm_business/router.py`, `service.py` — `patch_gate`(ACCOUNT_MANAGE 후 본문 키가 hours 단독일 때만 LABOR_MANAGE), `service.labor_view`.
- 테스트 신규: `tests/backend/integration/work_log_photo/test_qad053_idempotent_upload.py`, `.../work_log/test_qad057_058_list_cancelled_and_fw_self_edit.py`, `.../farm_business/test_qad059_labor_hours_permission.py`. (`@trace FR-WORK-10 / FR-WORK-07·02 / FR-LABOR-02·03`; 이름에 QAD 번호, 기존 TC는 `TC-FR-WORK-07-13-IT` 연결.)
- 공개 서비스(`__all__`) 변경 없음. `database/ddl`·`core`·`tests/qa` 수정 없음. DDL 29 불필요(ADR-0177).

## 3. 실행 결과
- 최초 실행(구현 전): `reports/junit-first-WO-230.xml` — 59건 중 **21 실패**(053 11건, 057 10건), 38 통과. 038 중 058(11)·059(전부)는 기존 동작으로 통과한 것. **프로세스 주의**: farm_business PATCH 게이트는 최초 실행 전에 먼저 작성해 059는 "실패 최초 실행"이 없다(059 테스트 자체는 신규).
- 구현 후 신규 59건: 59 통과.
- 회귀 `work_log_photo work_log work_log_edit work_log_sync labor farm_business tests/backend/db`: `reports/junit-it-wo230.xml` — 805 통과 / 0 실패 / 0 skip. 동시성 경쟁(같은 키 4스레드 × 3회) 통과.
- `tests/qa/test_permission_matrix.py`·`test_route_lint.py`: 23 통과(게이트는 `permission_code="ACCOUNT_MANAGE"` 표시, FM이 본문 조건 불충족이면 403이라 매트릭스 유지).
- `tests/qa/test_w2_gate.py::test_photo_upload_retry_with_the_same_key_stores_one_photo`: xfail(strict)가 이제 XPASS로 **실패** 보고됨(기대된 결과).

## 4. TC 통과표
TC-FR-WORK-10-01~11·15~17, TC-FR-WORK-07-01~09·13, TC-FR-LABOR-02/03 기존 케이스 전부 회귀 통과(위 805건). 신규 보강: QAD053(멱등 재생·내용 불일치·채널 불일치·새 키·헤더 없음·빈/긴 키·사용자/경로 범위·오류 미저장·거부 유지·취소 후 재생·동시 3회·한도), QAD057(역할·플래그 값·타 계정·필터 조합), QAD058(본인/타인/배정 해제/마감 월·시즌/사유/금액/잠금/취소/비노출), QAD059(FM 저장·FO 전체 응답·AM 규칙·다른 필드 403·타 역할 403·타 계정 403·검증·잠금·깨진 본문).

## 5. 설계 공백·불일치(가정 포함)
1. **QA-D-059 읽기 보류 — 케이스 충돌**: `GET /farm-businesses/{id}`를 FM에게 열면 `TC-FR-AUTH-06-04(IT)`("거부 역할 FM … 403")와 기존 테스트 `test_get_detail_is_403_for_other_roles_and_outside_accounts`가 깨진다. 규칙상 케이스를 고치지 않고 정지했다. 권장: qa가 06-04를 ADR-0177 #5로 재정의(FM은 hours 전용 축소 응답 200) 후 메인 세션 지시 시 `farm_business` GET에 `patch_gate`와 같은 방식의 LABOR_MANAGE 허용 + `service.labor_view` 응답(약 10줄)을 적용. 대안: LABOR_MANAGE용 조회 API(명세 공백). FM 저장은 되나 읽기는 안 되므로 FM 화면의 환산 미리보기는 아직 기본 8시간 안내.
2. **QA-D-058 금액 403**: WO는 "금액 필드 포함 시 403"을 기대하나 `PATCH /work-logs/{id}`는 `extra="forbid"`라 금액 키 전송이 **400**이다(`work_log_edit` 소관, 수정 불가 경로). 정지 대신 "거부 + 행 불변 + 이력 0"으로 단언(400·403 허용)했다. 403 `money_not_allowed`가 필요하면 work_log_edit 정정 WO 필요.
3. 가정: 멱등 키 오류 응답(CLOSED_PERIOD 포함)은 저장하지 않는다(재전송 시 같은 키로 다시 검사). 재생은 권한·마감을 다시 검사하지 않는다(ADR-0163 §2와 같은 수용 위험). 멱등 키 충돌 중인 첫 요청이 죽으면 48시간까지 409(core 기존 한계 QA-D-015).
4. `include_cancelled`의 "관리자"는 ADR-0177 #6에 따라 WORK_PLAN_UPDATE 대용.
5. 값 판정: `include_cancelled`는 대소문자 무시 true/false만 허용.

## 6. 공유 파일 변경 요청·다음 WO 메모
- qa(WO-232): `test_photo_upload_retry_…` xfail 해제; `TC-FR-AUTH-06-04` 재정의 결정(위 §5-1); 필요 시 TC-FR-WORK-10-14 등에 QAD053 테스트 연결.
- World.ids 해석기: 새 경로 파라미터 없음(기존 `work_log_id`·`farm_business_id` 재사용).
- frontend(WO-231): 오프라인 큐는 사진마다 `Idempotency-Key`로 `photo_id`를 보내면 됨; 목록은 `include_cancelled=true`; FM 환산 시간 저장은 PATCH hours 단독 본문.

## 7. Evidence
커밋은 웨이브 종료 시 메인 세션(커밋·푸시 하지 않음).

## 8. 남은 일
§5-1 GET 읽기(qa 케이스 재정의 후), §5-2 FW 금액 403 정렬(work_log_edit), xfail 해제.

## 9. 추가분 (총괄 후속 지시)
- **QA-D-059 읽기 완료**: `GET /farm-businesses/{id}/labor-settings`(LABOR_MANAGE: FO·FM) 추가, 응답은 `farm_business_id`·`labor_hours_per_day`·`updated_at`만. 다른 역할·타 농장 403, 없는 id 403/404, 비로그인 401. `GET /farm-businesses/{id}`·TC-FR-AUTH-06-04는 변경 없음(§5-1 해소). 변경 파일: `farm_business/router.py`(`get_labor_settings`), 테스트 `test_qad059_labor_hours_permission.py` 확장(+8). 최초 실행(구현 전) `reports/junit-first-WO-230-labor-settings.xml`: 24건 중 8 실패. 구현 후 farm_business 폴더 전부 통과, `tests/qa` 매트릭스·린터 23 통과, ruff·mypy 0.
- **QA-D-058 금액 필드**: 현 400 거부 수용(변경 없음). 나머지 가정 수용.
- World.ids: 새 경로 파라미터 없음(`farm_business_id`).
- 참고: 최초 실행 도중 timeout으로 끊긴 실행이 임시 스키마 1개(test_b030a127)를 남겨 `app.db.sweep --drop`으로 정리, 고아 0 재확인.
