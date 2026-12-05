# RESULT-WO-106c — 초대 역할 상한(QA-D-024)·literal 테스트 재작성·qa 강화 단언 (backend)

## ① 요약: PASS (자기 보고, qa 재검증 전)
영향 폴더 테스트 971 passed, 0 failed. `ruff check backend tests/backend` 통과, `mypy backend/app` Success(100 files). DDL·명세·matrix·test_cases·DECISIONS·core·main·tests/qa·signup·otp·user_admin 수정 0건, 커밋·푸시·설치·git 되돌리기 0건, public 접근 0건(임시 스키마만).

## ② 변경 파일
- 코드: `backend/app/modules/invitation/schemas.py`(상한 상수), `service.py`(발송 시 역할 상한 판정). 다른 모듈 코드 변경 없음(③의 강화 단언은 기존 구현이 이미 충족).
- 테스트: `tests/backend/integration/invitation/test_invitation_send.py`, `test_invitation_respond.py`(literal 2건 재작성); 신규 `master_code/test_master_patch_partial.py`, `variety/test_variety_patch_partial.py`, `field/test_field_patch_partial.py`, `consent/test_consent_reason_cases.py`; `farm_business/test_farm_business_convert.py`(+2); 공용 `tests/backend/factories/wo106c_patch_cases.py`(신규).

## ③ 항목별 결과
1. **QA-D-024(ADR-0169 §3)**: FARM_OWNER·SYS_ADMIN만 5종 전부, 그 외 ACCOUNT_INVITE 보유 역할(ACCOUNT_MANAGER)은 FIELD_WORKER·CONSULTANT만, 위반은 403 `PERMISSION_DENIED`(field_errors `invited_role_code`), 기록 0. 재현 시나리오(AM이 FARM_MANAGER 초대, 이전 201)가 이제 403이며 FARM_MANAGER·SALES_MANAGER·ACCOUNT_MANAGER 3종 회귀 테스트로 고정. AM의 FIELD_WORKER·CONSULTANT 201, FO의 5종 201 확인. 기존 TC-11-01 테스트의 AM 발송 역할은 상한에 맞춰 CONSULTANT로 조정(케이스 의미 불변).
2. **literal 테스트 재작성**: `test_decline_without_reason_is_400_literal_case_text` → `test_decline_without_reason_is_accepted_and_only_format_violations_are_400`(TC-11-05: 빈값·공백·비문자·501자·여분 필드 400, 생략 200). `test_decline_audit_requires_reason_literal_case_text` → `test_decline_without_reason_is_200_with_one_audit_row`(TC-11-06: reason 없이 200 + audit 1건, 전후값·행위자·역할). TC-ID 마크 유지.
3. **qa 강화 단언(정정 케이스 문구대로)**
   - PATCH 9건(MASTER-01-05·01-10·01-12·02-05·05-02·07-03, FIELD-02-02·03-02·04-03): 공용 구동기로 ① 필드를 하나씩 생략 → 2xx·생략 필드 값 불변(전부 생략도 2xx·무변경) ② 형식 위반 → 400+field_errors ③ 필드별 명시적 null → 400, 위반 시 행 불변. 모두 통과(코드 수정 불필요, location·is_renewed·attributes null 포함).
   - MASTER-01-22: PATCH `is_active` 400, cancel(reason) 후 선택 목록 제외·기본 목록·단건 유지·사유·audit·물리 삭제 없음.
   - CONSENT-02-04·03-04·04-03: reason 비문자(5, 0, 1.5, true/false, 배열, 객체) 400·변경 없음, 생략 시 2xx + audit 1건(reason NULL), 지정 시 audit.reason 저장(grant·revoke 모두).
   - FIELD-03-07: reason 없이 호출하는 문구 그대로의 단계(FO 400, 계정 내 SA·FM 403, 비구성원 400/422), 거부 호출은 audit 없음, 사유 있을 때 audit에 owner_id 전후·사유·행위자 역할.
   - AUTH-15-01: 정식 4종 모두 2xx(reason 선택)+audit, business_type 누락·PREP 지정 400, 이미 정식 409(audit 없음).
   - data_source는 정정 대상 PATCH 케이스가 없어 변경 없음.

## ④ 실행
`python -m pytest tests/backend/integration/{invitation,master_code,variety,field,consent,farm_business,data_source} tests/backend/unit -p no:cacheprovider --junitxml=reports/junit-be-wo106c.xml` → **971 passed**(979 s). 이후 린트 정리(import 정렬·미사용 import)만 수정, 해당 파일 재실행 통과. 전체 `tests/backend/db`와 signup/otp/user_admin은 이번 범위 밖이라 재실행하지 않음.

## ⑤ 가정·메모
- 상한 판정은 `ctx.roles`(권한을 주는 활성 역할) 중 FARM_OWNER/SYS_ADMIN 보유 여부. 두 역할을 겸한 사용자는 전체 5종 가능.
- 수락 시점에는 상한을 재판정하지 않음(발송 시점 판정, 수락 시 역할 목록 재검증은 유지).
- 보류 항목(PD-106: FARM_OWNER의 타인 초대 회수, SYS_ADMIN 감독 조회, 받은 초대 목록)은 구현하지 않음.
