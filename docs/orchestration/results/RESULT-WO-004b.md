# RESULT-WO-004b — WO-004 qa 후속 (TC-FR-AUTH-16-04 테스트 정정, QA-D-005, QA-D-006)

## ① 요약
**PASS(자기 보고, qa 재검증 전).** authz 전체 55건(단위+통합) 통과, 실패 0·skip 0. FR 완료 주장 없음(매트릭스는 qa 전용).

| 지시 | 결과 | 근거 |
|---|---|---|
| 1. TC-FR-AUTH-16-04 테스트 2건 수정 | PASS | 건수 단언 71(`test_permission_list_has_seventy_one_codes_corrected_case_text`), 합성 단언은 예외 집합이 정확히 `{AUTH_ROLE_GRANT}`이고 그 행이 AUTH_ROLE_GRANT/MANAGE일 때만 통과(삭제·skip 없음) |
| 2. QA-D-005 | PASS | 아래 ② |
| 3. QA-D-006 | PASS(장치 제공, 적용은 후속 WO 필수) | `sensitive_response` 데코레이터 |
| 4. 전체 재실행 | PASS | ③ |

## ② QA-D-005 수정 내용 (`backend/app/core/permissions.py`)
- `AuthzContext`에 통과한 부여 역할(`grants`)을 보관하고 **농가별로** 계산: `restricted_farm_ids`(ASSIGNED_FIELDS이고 그 농가 안에 ALL_FARM 없음), `assigned_fields_only`=제한 농가가 하나라도 있음, `sensitive_roles`(농가 지정 호출=부여 역할, 농가 미지정 호출=어느 농가에서든 FW 단독이면 `{FIELD_WORKER}` — 가장 제한적인 쪽).
- `accessible_field_ids`: 제한 농가는 배정 필지만, 같은 사용자의 비제한 농가는 전체 필지(농가 미지정 목록에서 합집합으로 풀리지 않음).
- `require_permission`: `field_param` 값이 있으면 **필지의 농가**로 `authorize`(역할·스코프 재계산), `farm_param`을 함께 준 값이 다르면 403, 없는 필지 403, 이어서 `ensure_field_access`. 새 옵션 `farm_required=True`: 농가·필지 어느 쪽도 없으면 400 VALIDATION_FAILED(field_errors에 `farm_business_id`).
- 회귀 테스트(`tests/backend/integration/authz/test_authz_farm_isolation.py`, 단위 `test_authz_unit_farm_agnostic.py`): FW(농가 A, 필지 1개 배정)+FO(농가 B), `field_param`만 있는 라우트에서 A의 미배정 필지 403(IDOR 차단), B 필지 200(roles=FARM_OWNER), A 필지 응답에서 금액 4종 제거·B 필지에서는 유지, 농가 미지정 목록은 {A 배정 필지, B 전체}, 농가 미지정 금액 응답은 4종 제거, `farm_required` 400/403/401. 테스트 전용 라우트는 authz `conftest.py`에 추가.
- 영향: 농가 지정 호출의 기존 동작은 그대로(기존 테스트 전부 통과). 농가 미지정 호출은 더 엄격해짐. 금액·행을 반환하는 엔드포인트는 `farm_required=True` 권장.

## ③ QA-D-006 사용법 (`backend/app/core/sensitive.py::sensitive_response`)
```python
@router.get("/farm-businesses/{farm_business_id}/sales")
@sensitive_response()                       # fields= 로 목록 지정 가능(기본 4종)
def list_sales(ctx: AuthzContext = Depends(require_permission("SALES_VIEW"))):
    return {...}                            # dict / list / pydantic 모델
```
- 라우트 데코레이터 아래에 둔다. 엔드포인트는 `AuthzContext` 인자가 필수이고, 없거나 반환형이 dict/list/모델이 아니면 `RuntimeError`(500)로 fail-closed. 동기·비동기 모두 지원.
- 키를 제거하므로 `response_model`에서 금액 필드는 Optional이어야 한다. 판매·정산·손익 WO(WO-304/308/309 등)는 이 데코레이터(또는 `filter_sensitive(ctx.sensitive_roles, ...)`)와 FW 응답 본문 테스트를 필수로 적용한다. 민감 필드 목록 확장·`unit_price_amount` 이름 충돌은 여전히 설계 공백(RESULT-WO-004 ⑤-5).

## ④ 실행 명령과 결과
- 수정 전: `python -m pytest tests/backend/unit/authz tests/backend/integration/authz -p no:cacheprovider -q --junitxml=reports/first-run-wo004b-before-impl.xml` → 수집 오류(`sensitive_response` 없음)로 실행 불가. 즉 새 회귀 테스트의 동작 실패는 구현 전에 별도 기록하지 못했다(자기 보고 한계). 기존 결함 재현은 QA-WO-004의 순수 판정 재현과 수정 전 16-04 실패 2건(QA 실행)이 근거.
- 수정 후 `pytest tests/backend/unit/authz tests/backend/integration/authz` → **55 passed**(`reports/junit-it-authz.xml`). 이 중 16-04 관련 3건 포함 전부 통과.
- 회귀: `tests/backend/unit/core tests/backend/integration/core` 90 passed, `tests/backend/integration/auth` 46 passed, 전체 `tests/backend/unit tests/backend/integration` **191 passed, 0 failed, 0 skipped**(`reports/junit-wo005-wo004b-all.xml`).
- `ruff check backend` 0, `mypy backend/app/core backend/app/modules/authz` 0, `trace_check`(dry-run) 결함 0, sweep orphan 0.

## ⑤ 변경 파일
`backend/app/core/permissions.py`, `backend/app/core/sensitive.py`, `tests/backend/integration/authz/{conftest,test_authz_scope_and_codes}.py`(수정), `tests/backend/integration/authz/test_authz_farm_isolation.py`, `tests/backend/unit/authz/test_authz_unit_farm_agnostic.py`(신규). 경로 밖 수정·DDL·CSV·문서 수정 0건. 커밋 없음.

## ⑥ 설계 공백·메모
- 농가 미지정 호출의 "가장 제한적" 해석(FW가 한 농가라도 단독이면 금액 숨김)은 보수적 기본값이다. 명세에 없으므로 PENDING_DECISIONS 등록 권장. 금액·행 엔드포인트는 `farm_required=True`로 이 경로 자체를 피하는 것을 권장.
- QA-D-004(실제 API로 TC-06·18-06 재확인), QA-D-007(SYS_ADMIN 소속)은 그대로 열림.
