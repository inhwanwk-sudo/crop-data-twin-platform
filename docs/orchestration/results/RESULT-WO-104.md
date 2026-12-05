# RESULT-WO-104 — 영농경영계정·구성원·역할 부여/회수·준비계정 전환·외부식별정보 조회 (FR-AUTH-01·06·07·09·14·15·23)

## ① 요약

**판정: 조건부 PASS (자기 보고, qa 재검증 전).** 대상 BE 케이스 41건(TC-ID 기준)을 모두 구현하고 통과했다(skip 0, xfail 0). 단 아래 4건은 케이스 문구와 승인된 명세·결정이 달라 **케이스 문구 그대로는 만족할 수 없고**, 명세·결정 쪽으로 구현해 통과시켰다(정지·보고 규칙 §5 A). 해당 케이스의 정정은 qa 몫이다.

| 케이스 | 문제 | 처리 |
|---|---|---|
| TC-FR-AUTH-14-02 | "허용 역할 -, 거부 역할 FO·AM 포함" 이지만 시드(DDL 18)·명세는 ACCOUNT_VERIFY를 FARM_OWNER·ACCOUNT_MANAGER에 부여 | 명세대로 구현. FM·FW·SM·CO·SYS_ADMIN(계정 내 역할)·타 계정 소유자 403으로 검증 |
| TC-FR-AUTH-23-03 | "허용 … CO" 이지만 PD-26(자동 승인)·tests/qa 매트릭스는 CONSULTANT×ACCOUNT_CREATE를 서버가 거부 | 소속 없는 최초 가입자는 모두 허용, CONSULTANT 소속 사용자만 403 |
| TC-FR-AUTH-07-07 / 09-05 | "거부 … SA" 이지만 명세·PD-31은 SYS_ADMIN에게 전역 목록 허용 | 계정을 지정하지 않은 호출만 전역. `farm_business_id`를 지정하면 계정 범위(SA 403) |
| TC-FR-AUTH-06-07 | 단계가 `POST /sales-logs`·정산 확정·회계확정을 호출하나 W3 전까지 엔드포인트 없음 | 서버 차단 기전(`require_operational_account`)과 시험용 라우트로 검증. **엔드포인트 단위 PASS는 W3 연결 후**(§5 B) |

- 코드 위치: `backend/app/modules/farm_business/`, `backend/app/modules/user_role/`. 수정 가능 경로 밖 수정 0건(진행 로그 한 줄씩 `docs/orchestration/wo/WO-104.md`에 추가, 이 RESULT). DDL·PRD·API 명세·화면·Permission·matrix·test_cases·DECISIONS 수정 0건, 커밋·푸시·설치 0건, git 되돌리기 명령 0건, 운영 farm_db public 접근 0건(임시 스키마 `test_<hex>`만), `.env` 값 비기록, 매트릭스 상태 갱신 0건.
- 테스트는 구현보다 먼저 작성했지만, **구현 전 실패 실행을 따로 저장하지는 않았다**(구현·테스트를 한 번에 마친 뒤 첫 실행이 아래 ③의 1차). 자기 보고의 한계로 기록한다.

## ② 변경 파일 (수정 가능 경로 밖 0건)

신규 코드
- `backend/app/modules/farm_business/{__init__,schemas,service,guards,router}.py`
- `backend/app/modules/user_role/{__init__,schemas,service,masking,router}.py`

신규 테스트(`tests/backend/integration/`)
- `farm_business/{conftest.py, farm_tcmark.py, test_farm_business_create.py, test_farm_business_read_update.py, test_farm_business_convert.py}`
- `user_role/{conftest.py, role_tcmark.py, test_user_role_grant_revoke.py, test_user_role_external_id.py}`

기타: `docs/orchestration/wo/WO-104.md`(진행 로그만), `reports/junit-it-farm_business.xml`, `reports/junit-be-wo104-regression.xml`, 이 파일. 공유 파일(`core/**`, `main.py`) 수정 0건 — `main.py`는 모듈 자동 등록(`register_module_routers`)으로 두 라우터가 연결됐다.

## ③ 실행 명령과 실제 출력

1. 1차(최초 실행, 구현 직후): `python -m pytest tests/backend/integration/farm_business -p no:cacheprovider -q -x` → `150 passed in 113.87s`; `…/user_role` → `43 passed in 58.16s`; WO 검증 명령(두 폴더 합산, `--junitxml=reports/junit-it-farm_business.xml`) → `193 passed in 189.42s`.
2. QA 게이트 하네스 점검: `python -m pytest tests/qa -p no:cacheprovider -q` → `4 failed, 20 passed`. 내 라우트가 원인인 부분을 아래 §5 C로 분석하고, 내 쪽으로 고칠 수 있는 것(권한 선검사, 404 일원화, list의 계정 범위 해석, CONSULTANT 판정)을 고쳤다. 남은 하네스 실패 중 내 라우트 원인은 §5 C에 모두 적었다(4건 중 나머지는 WO-103 라우트의 `R3`, `otp/send` 401).
3. 하드닝 후 2차: 같은 두 폴더 → `204 passed, 1 failed`(`test_other_roles_and_outside_accounts…`: 소속 밖 호출자의 외부식별정보 조회 응답을 403으로 단언했으나 구현은 404로 일원화 — 테스트를 "계정 지정 시 403, 미지정 시 404"로 정정). 케이스 약화 아님(케이스 문구 "403/404").
4. 회귀 포함 3차: `python -m pytest tests/backend/unit tests/backend/integration/{authz,core,nav_menu,files,farm_business,user_role} -p no:cacheprovider --junitxml=reports/junit-be-wo104-regression.xml -q` → `531 passed, 1 failed in 343.83s`. 실패 1건은 `tests/backend/integration/authz/test_authz_sys_admin_global.py::test_global_code_set_is_explicit_…`: 병렬 WO-101이 `core/permissions.py`의 SYS_ADMIN 전역 코드 집합에 CODE_MASTER_*/DATA_SOURCE_*를 추가(PD-27 #3 계획대로)해 이전 단언과 달라진 것으로, **이 WO와 무관**(WO-101이 테스트를 맞출 것). 내 두 폴더는 이 실행에서 `205 passed`(JUnit에서 집계).
5. 최종: WO 검증 명령 재실행 → JUnit `reports/junit-it-farm_business.xml` (결과는 아래 "최종 실행" 줄).
6. `ruff check backend tests/backend` → `All checks passed!` · `mypy backend/app` → `Success: no issues found in 75 source files` · `mypy backend/app/modules/farm_business backend/app/modules/user_role` → `Success: no issues found in 10 source files`.

최종 실행(하드닝·테스트 정정 후, WO 검증 명령): `python -m pytest tests/backend/integration/farm_business tests/backend/integration/user_role -p no:cacheprovider --junitxml=reports/junit-it-farm_business.xml` → `205 passed, 1 warning in 177.49s` (실패 0, skip 0). 경고 1건은 기존 starlette TestClient/httpx deprecation.

## ④ TC 통과표 (JUnit 기준, 테스트 이름에 TC-ID, 모두 `@trace FR-AUTH-xx`)

| FR | TC-ID(IT) | 결과 | 비고 |
|---|---|---|---|
| FR-AUTH-01 | 01-01, 01-02, 01-03, 01-04, 01-05, 01-06, 01-09, 01-10 | PASS 8/8 | 01-09: 7종 전부 부여, 7종 외 400, 같은 농가 같은 역할 중복 409 |
| FR-AUTH-06 | 06-01, 06-02, 06-03, 06-04, 06-08 | PASS 5/5 | |
| FR-AUTH-06 | 06-07 | **부분 PASS(기전만)** | §5 B |
| FR-AUTH-07 | 07-01, 07-02, 07-03, 07-04, 07-05, 07-06, 07-10, 07-11 | PASS 8/8 | |
| FR-AUTH-07 | 07-07 | PASS(문구 차이) | SA 행: §5 A |
| FR-AUTH-09 | 09-01, 09-02, 09-03, 09-04, 09-08 | PASS 5/5 | |
| FR-AUTH-09 | 09-05 | PASS(문구 차이) | SA 행: §5 A |
| FR-AUTH-14 | 14-01, 14-05, 14-06 | PASS 3/3 | |
| FR-AUTH-14 | 14-02 | PASS(문구 차이) | FO·AM 거부 불가: §5 A |
| FR-AUTH-15 | 15-01, 15-02, 15-03, 15-06 | PASS 4/4 | |
| FR-AUTH-23 | 23-01, 23-02, 23-06 | PASS 3/3 | |
| FR-AUTH-23 | 23-03 | PASS(문구 차이) | CO 행: §5 A |

합계 41 TC-ID 전부 테스트 존재·통과(이 WO 폴더 205건 통과/실패 0/skip 0). 추가 비-TC 테스트: 마지막 소유자·대표자 회수 409, 동시 회수 1건만 성공(스레드 2개), 재부여 시 같은 행 재활성, 감사 로그 검증, 외부식별정보 응답·로그 원문 부재, 권한 선검사(403이 400보다 먼저), 낙관적 잠금 409 등.

## ⑤ 설계 공백·불일치(가정 포함) — 메인 세션이 PENDING_DECISIONS에 올릴 것

### A. 케이스 ↔ 명세 불일치 (정지·보고 규칙 해당, qa가 케이스 정정)
1. **TC-FR-AUTH-14-02**: 케이스는 허용 역할 "-"·거부 역할 "FO, FM, FW, SM, AM, CO, SA". 시드(DDL 18 `ACCOUNT_VERIFY` = FARM_OWNER, ACCOUNT_MANAGER)·API 명세 §14·같은 FR의 14-05("ACCOUNT_VERIFY 보유자")와 모순이다. 구현은 명세대로. 제안: 허용 FO·AM, 거부 FM·FW·SM·CO·SA.
2. **TC-FR-AUTH-23-03**: 허용에 CO가 있으나 PD-26(자동 승인)로 서버는 CONSULTANT(READ_ONLY)×ACCOUNT_CREATE를 거부하고 `tests/qa/test_permission_matrix.py::test_consultant_write_grants_are_the_server_stricter_exception`이 이를 고정한다. 구현: 어떤 역할도 갖지 않은(소속 없는) 가입자는 항상 허용(최초 계정 생성), 역할을 가진 사용자는 `evaluate()` 교집합으로 판정 → CONSULTANT만 가진 사용자는 403. 제안: 케이스에 "CO 소속 사용자 403, 소속 없는 사용자 201" 명시.
3. **TC-FR-AUTH-07-07 / 09-05**: 거부 역할에 SA. 명세(§14 "SYS_ADMIN은 전체")·PD-31은 SYS_ADMIN(`primary_role_code`)에게 목록 전역 허용. 구현: 계정을 지정하지 않은 호출 → 전역(SYS_ADMIN) / 지정하면(`?farm_business_id=`) 계정 범위(ADR-0163 §1: 전역 지름길은 농가 미지정 호출만) → 계정 내 SYS_ADMIN 역할은 ACCOUNT_MANAGE가 없으니 403. 제안: SA 행 삭제 또는 "계정 지정 호출" 한정으로 정정.
4. **TC-FR-AUTH-15-01 입력**: 케이스 "유효한 값으로 호출"(본문 예 없음), 명세 행에 요청 필드 없음. ADR-0032는 "정식 유형 중 하나로 전환"이라 목표 유형이 필요하다. 구현: 본문 `{business_type(정식 4종 중 하나, 필수), reason?}`, 없거나 FARM_STARTUP_PREP이면 400. 명세 보강 필요(설계 담당).

### B. TC-FR-AUTH-06-07 (준비 계정 운영 기능 제한)
케이스 단계가 `POST /sales-logs`·정산 확정·회계확정이지만 아직 없는 엔드포인트다. 서버 차단 기전 `app.modules.farm_business.guards.require_operational_account`(상태 확인 4단계: 준비 계정이면 403 `PERMISSION_DENIED`, 정식 전환 안내 메시지)을 만들고 시험용 라우트(판매 권한+상태 확인, 계획 라우트)로 "운영은 403, 계획은 200, 전환 후 같은 호출 200(06-08)"을 검증했다. **W3의 판매·정산·마감 엔드포인트가 `require_permission(..., state_check=require_operational_account)`를 붙이는 순간에 케이스 원문이 PASS**가 된다. 다른 WO 모듈을 import하지 못하므로 `core/permissions.py`(또는 core 새 파일)로 옮기는 것을 공유 파일 변경 요청 1로 올린다. 그 전에는 W3 WO가 이 요구를 놓치지 않도록 WO-304~311 지시문에 명시해야 한다.

### C. tests/qa(W0 게이트 하네스)와 W1 라우트의 비호환 — qa 갱신 필요
`tests/qa/test_permission_matrix.py::test_every_guarded_route_allows_exactly_the_seeded_roles`·`test_farm_outsider_is_refused_on_every_guarded_route`는 모든 보호 라우트에 "경로의 모든 `{…}`를 임의 UUID로 치환하고 `?farm_business_id=<실제 농가>`를 붙여" 호출한다. 명세대로 **농가가 경로에 있는** 아래 3개 라우트는 구조적으로 이 가정을 만족할 수 없다(임의 UUID 농가는 소속이 없어 허용 역할도 403):
`GET /farm-businesses/{farm_business_id}`, `PATCH /farm-businesses/{farm_business_id}`, `POST /farm-businesses/{farm_business_id}/convert`(허용 역할 FO·AM이 403, 6건).
또 `POST /farm-businesses`는 "농가 밖 호출자는 403" 가정(두 번째 테스트)이 최초 계정 생성(소속 없음)과 모순이다(400 → 본문 `{}`). 하네스가 농가를 경로에서 해석하거나 농가 비종속 라우트 예외 목록을 두도록 갱신해야 한다(WO-116). 내 쪽에서 맞출 수 있는 항목은 맞췄다: 권한 선검사(403이 400보다 먼저, 역할 부여), 없는 대상은 권한 없는 호출자에게 항상 403(역할 회수)·404로 일원화(외부식별정보), 목록의 계정 지정 시 범위화, CONSULTANT 판정. `route_lint` R1~R4는 내 라우트 8개에 위반 0건(스크립트로 확인; 전체 R3 실패 7건은 WO-103 라우트).

### D. 구현 가정(보수적 기본값, 명세에 없어 외부 동작에 영향)
1. `{id}` = `app_user_id`(UUID, `user_farm_role.user_id`와 같은 값). 로그인 ID(`user_id`)는 `representative_user_id`에서만 쓴다(ADR-0094 D-1).
2. 역할 부여는 대상이 그 계정의 ACTIVE 구성원이어야 한다(아니면 400 `app_user_id`). 구성원 생성은 초대(WO-106)·가입 몫. 부여 후 `user_farm_business`는 건드리지 않는다.
3. 같은 농가·같은 역할 중복(활성)은 **409 `INVALID_STATE_TRANSITION`**(등록된 409 코드 중 가장 가까움; 새 코드 금지). 이미 회수된 같은 역할은 DDL `UNIQUE(user_id, farm_business_id, role_code)` 때문에 **같은 행을 재활성**(`revoked_*` 해제, `granted_*` 갱신)하고 `audit_log`에 `REVOKE`→`GRANT` 이력이 남는다.
4. 역할 회수 제약: 이미 회수된 행 409, 대표자(`representative_user_id`)의 FARM_OWNER는 409(ADR-0094 #2·#4, 이양 먼저), 계정의 마지막 활성 FARM_OWNER는 409(명세 `[INFERENCE]`). 둘 다 명세 근거가 있어 구현했다.
5. `SYS_ADMIN` 역할의 부여·회수는 SYS_ADMIN 역할 보유자만(그 밖은 403). 명세에 없는 보수적 제한이다(농가 소유자가 권한 상승용 SYS_ADMIN 역할을 나눠주는 것을 방지). 부여가 `primary_role_code`를 바꾸지 않음을 테스트로 고정(PD-27 #4).
6. `data_scope_code`: 명세 변경 이력(AF-15)은 필수라 하나 엔드포인트 표·케이스·DDL(저장 열 없음)에는 없다. 선택으로 받고, 주어지면 그 역할의 시드 범위(`role_data_scope`)와 일치할 때만 허용(아니면 400). 저장하지 않는다.
7. 계정 PATCH: 본문 필드는 명세 그대로(`business_name?, business_type?, location?, labor_hours_per_day?(1~24, DDL 5), representative_user_id?, reason(필수)`) + 선택 `expected_updated_at`(있으면 낙관적 잠금 409 `CONCURRENT_UPDATE`; ADR-0059는 금전·승인 API에만 필수라 필수로 하지 않음). `reason`만 있는 본문은 200·변경 없음·감사 없음(케이스 본문 예 `{reason}` 허용). 유형 변경은 정식 유형 간만(준비 계정으로 들어가거나 나오는 PATCH는 409 — 전환은 /convert, 되돌리기 없음). 대표자 변경은 현재 대표자만(그 외 403), 새 대표자는 활성 FARM_OWNER 구성원(아니면 400). 이전 대표자의 역할은 유지(기본).
8. `location` 형태는 명세에 없어 `{"latitude","longitude"}`(WGS84)로 정했다(저장은 geography Point 4326).
9. 목록: 활성 소속(+해제되지 않은 역할이 하나라도 있는) 계정만, 비활성 계정 제외. 정렬 `business_name, id`. 쿼리 `q`(LIKE 와일드카드 리터럴 처리), `business_type`, `verification_status`(계정의 최신 자격검증 상태), 잘못된 값 400. 응답 `{"items":[…]}`.
10. 응답에는 대표자 `user_id/username/phone_number`(ADR-0094, 화면 참조용)와 `verification_status` 요약만 있고 식별번호는 없다.
11. 외부식별정보(FR-AUTH-14): DB는 마스킹된 값만 저장(`external_id_value_masked`)하므로 **원문을 반환할 경로 자체가 없다 — "비마스킹 조회 권한자 미정의" 정지 조건은 발생하지 않음**. 호출자가 ACCOUNT_VERIFY를 가진 계정들 중 대상이 활성 구성원인 계정의 자격검증 행(마스킹)만 반환하고, 저장값이 마스킹되지 않은 형태(`*` 없음)면 출력 전에 다시 마스킹(주민번호는 전부, 나머지는 끝 4자리). 조회마다 `audit_log` 1행(`entity_type='EXTERNAL_ID_VIEW'`, `entity_id`=대상 `app_user_id`, `action_type='VIEW'`, 행위자·역할, after에 계정·검증 행 id만). 범위 밖/없는 대상은 404(존재 여부 비노출, 기록 없음). 자격검증 행과 사용자의 연결 열이 DDL에 없어(요청자 열 없음) "대상 사용자의 식별정보"를 **공유 계정의 검증 행**으로 해석했다(설계 공백, WO-105 자격검증 설계와 함께 확정 필요).
12. 계정 생성: 별도 본인인증 게이트를 두지 않았다(가입이 OTP를 통과한 사용자만 만든다는 FR-AUTH-26/27 전제, 자격검증은 계정이 생긴 뒤 `POST /verifications`로 이어지므로 생성 전 조건일 수 없음). 생성자=대표자, FARM_OWNER 자동 부여는 요청 본문이 역할을 받지 않는다(`extra=forbid`). `representative_user_id`를 주면 생성자 본인만 허용.
13. 전환(convert): 자격검증 승인 여부는 확인하지 않는다(명세·케이스에 선행 조건 없음). 정식 계정이거나 이미 전환된 경우 409, `audit_log` `CONVERT` 전후값(이력), 되돌리기 경로 없음.
14. 이름 규칙: 경로 파라미터를 `{app_user_id}`로 표기했다(명세 `{id}`와 정규화 후 동일).
15. `POST /farm-businesses/{id}/owner-transfer`는 API 명세 변경 이력에만 있고 엔드포인트 표·케이스·이 WO 목록에 없어 **구현하지 않았다**(대표자 이양은 PATCH `representative_user_id`로 가능). 필요하면 별도 WO.

### E. 기타
- 감사 키가 UUID인 대상(`farm_business`, `user_farm_role`, `app_user`)만 사용(`audit.record`의 UUID 분기).
- 같은 계정의 역할 부여·회수는 `farm_business` 행 `FOR UPDATE`로 직렬화(마지막 소유자 검사 경쟁 방지), 같은 역할 행 동시 회수는 한 건 200 + 한 건 409(테스트).

## ⑥ 공유 파일 변경 요청·다음 WO 메모
1. **`core/audit.py`**: `record()`가 `entity_type`을 소문자 테이블명 정규식(`^[a-z][a-z0-9_]{0,62}$`)으로 제한해, API 명세가 요구하는 `entity_type='EXTERNAL_ID_VIEW'`를 쓸 수 없다. 이 모듈은 같은 열을 가진 `INSERT INTO audit_log …`를 `user_role/service.py::lookup_external_ids`에 직접 쓴다(우회가 아니라 동일 열·동일 트랜잭션). 요청: `record()`가 대문자 이벤트형 entity_type(허용 목록 `EXTERNAL_ID_VIEW`)을 받도록 하거나 `record_event` 도우미 추가 후 이 모듈이 전환.
2. **`require_operational_account` 이전**: §5 B. `core/permissions.py`(또는 `core/account_state.py`)로 이동하고 W3 WO(WO-304~311) 지시문에 "판매·정산·회계확정·마감 엔드포인트는 이 state_check를 붙인다 + TC-FR-AUTH-06-07 엔드포인트 단위 테스트" 반영.
3. **`tests/qa` 하네스 갱신**(WO-116): §5 C.
4. WO-105(자격검증)가 `POST /verifications`로 만드는 `external_id_value_masked`는 반드시 마스킹 후 저장해야 FR-AUTH-14가 성립한다(이 모듈은 출력 시 한 번 더 막지만 저장 시점 책임은 WO-105).
5. WO-106(초대)는 초대 수락 시 `user_farm_business`(ACTIVE)와 `user_farm_role`을 만든다. 이 모듈의 역할 부여는 그 구성원에만 적용되며, 수락 시 만든 역할이 회수된 뒤 같은 역할을 다시 부여하면 이 모듈이 같은 행을 재활성한다(WO-106도 같은 UNIQUE 제약을 의식할 것).
6. 병렬 WO-103의 `/users/{id}/password-reset`·`/admin/users/{id}/unlock`은 `/users/{app_user_id}/…`와 같은 접두를 쓰지만 라우트가 달라 충돌 없음(앱 기동·테스트 확인).

## ⑦ Evidence
커밋·PR 없음(웨이브 종료 시 메인 세션). JUnit: `reports/junit-it-farm_business.xml`(WO 검증 명령), `reports/junit-be-wo104-regression.xml`(회귀 포함).

## ⑧ 남은 일
- qa: 케이스 정정(14-02, 23-03, 07-07/09-05, 15-01 입력, 06-07 엔드포인트 연결 후), tests/qa 하네스 갱신, 독립 재검증.
- 메인 세션: §6의 공유 파일 변경 요청 처리, §5 D의 가정(특히 11·12·13·5)을 PENDING_DECISIONS에 기록.
- W3: 준비 계정 제한 state_check 적용.
