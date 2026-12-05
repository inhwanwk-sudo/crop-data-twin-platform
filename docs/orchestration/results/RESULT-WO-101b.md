# RESULT-WO-101b — 기준정보 조회 권한을 CODE_MASTER_VIEW로 (ADR-0166)

## ① 요약
**PASS(담당 범위).** GET 조회 라우트 4군(`/code-categories`, `/code-details`, `/crops`+`/crops/{id}`, `/work-codes`+`/work-codes/{id}`)을 `CODE_MASTER_VIEW`로 변경, POST/PATCH/cancel은 `CODE_MASTER_MANAGE` 유지, `?selectable=true`는 표준 유지. `/code-categories`·`/code-details` GET은 WO-101에서 이미 VIEW였다. SYS_ADMIN은 소속 없이 허용(전역 집합), 소속 없는 일반 역할은 403.
전체 실행 결과는 ④. 이 WO 범위 밖 테스트 실패 14건(signup, WO-103b 진행 중)이 남아 있다.

## ② 변경 파일 (허용 경로 내)
- `backend/app/modules/master_code/router.py` — 4개 GET 의존성 `_manage`→`_view`, 모듈 docstring 갱신.
- `tests/backend/integration/master_code/test_master_code_crops.py`, `test_master_code_workcodes.py`, `test_master_code_details.py` — ADR-0166 기준으로 허용/거부 기대 정정(아래 ③), WO-102 케이스 ID(09-xx, 04-02) 병기.

## ③ 시드와 ADR 본문의 불일치 + 충돌 케이스 (qa 정정 요청)
- **ADR-0166 "7개 역할 전부 CODE_MASTER_VIEW 부여"는 DDL 18 시드와 다르다.** 시드(`role_permission`)는 FARM_OWNER·FARM_MANAGER·SALES_MANAGER·ACCOUNT_MANAGER·CONSULTANT·SYS_ADMIN **6개**에만 부여하고 **FIELD_WORKER에는 없다**(DATA_SOURCE_VIEW도 동일). DDL은 수정 금지이므로 코드는 시드를 따른다: FIELD_WORKER·타 농가 FW·소속 없는 FO는 GET 403. 현장 작업자의 선택 목록(작업일지 작업코드 등)이 막히므로 시드 보강(DDL 22) 또는 ADR 정정이 필요하다 — 메인 세션 결정 사항.
- 충돌 케이스(원문 → 사유). 테스트는 ADR-0166·시드 기준으로 작성했고 해당 테스트에 주석을 남겼다. 약화·skip 없음.
  - **TC-FR-MASTER-01-19(IT), TC-FR-MASTER-09-12(IT)**: "허용 FO, SA / 거부 FM, FW, SM, AM, CO — GET /crops 403". ADR-0166으로 FM·SM·AM·CO는 GET 허용이 되어 거부 기대가 충돌. 테스트는 거부를 FW·타 농가 FW·소속 없는 FO로, FM·SM·AM·CO는 읽기 200/쓰기 403 별도 테스트로 검증.
  - **TC-FR-MASTER-01-01(IT), 09-01, 01-06(IT)**: 사전조건 "CODE_MASTER_MANAGE 보유 FO, SA" — GET은 이제 VIEW 보유 6역할이 허용. 테스트는 6역할 전부 200.
  - 07-08·06-03(GET /code-categories)은 이미 VIEW 기준이라 충돌 없음.

## ④ 실행 결과
- `python -m pytest tests/backend/unit tests/backend/integration tests/backend/db -p no:cacheprovider --junitxml=reports/junit-all-be-wo102.xml` → **1131 passed, 23 failed**(641 s). master_code 219건은 전부 통과.
  - 실패 23건은 이 WO 소관이 아님: `integration/auth/test_auth_me.py` 8건과 `db/test_db_schema_cases.py::test_schema_build[TC-DB-01-IT]` 1건은 병행 WO가 파일을 수정하던 중의 일시 실패로, 이어서 재실행(`tests/backend/db tests/backend/integration/auth tests/backend/integration/signup`)에서 통과했다. **`integration/signup/*` 14건**(`..._403_literal_case_text`, TC-FR-AUTH-26-03·27-05)은 재실행에서도 실패 — WO-103b(계정·OTP)가 작업 중인 경로이며 케이스 원문과 명세 충돌을 의도적으로 실패로 두는 테스트로 보인다. 내 변경과 무관(수정 안 함).
- `ruff check backend tests/backend` → All checks passed. `mypy backend/app` → no issues (81 files).

## ⑤ 남은 일
- qa: 케이스 정정(§③). 메인: FIELD_WORKER의 CODE_MASTER_VIEW/DATA_SOURCE_VIEW 시드 보강 결정.
- 커밋·매트릭스 갱신은 하지 않았다.
