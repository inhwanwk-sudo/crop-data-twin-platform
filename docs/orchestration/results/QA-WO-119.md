# QA-WO-119 — W1 게이트: 독립 재실행·프런트 코드 리뷰·케이스 정정 (2026-11-20)

## 판정
**조건부 PASS.** 백엔드 1606 통과·0 실패(첫 실행), 프런트 단위 248 통과, 타입체크·빌드·ruff·mypy 통과, 기본 구성 Playwright 736건 중 731 통과·4 실패·1 skip. 실패 4건은 원인 2종(케이스 모순→정정 완료 2건, 테스트 하네스 타임아웃 2건)이며 앱 결함으로 분류된 실패는 0건이다. 다만 W1 39 FR 중 **36 FR이 Done 후보**이고 3 FR(AUTH-02·27·28)과 W0의 FR-MENU-01(Done→Blocked)은 아래 사유로 보류한다. 신규 결함 QA-D-031~040(Medium 3, Low 4, Info 3).

## 직접 실행한 명령과 최초 실행 결과 (재시도 없음)
| 명령 | 결과 |
|---|---|
| `python -m pytest tests/backend/unit tests/backend/integration tests/backend/db tests/qa -p no:cacheprovider -q --junitxml=reports/w119/junit-be-first.xml` | **1606 passed, 0 failed, 0 skipped, 0 xfail**, 1083 s. `reports/w119/junit-be-first.xml` |
| `python -m ruff check backend tests` / `python -m mypy backend/app` | All checks passed / Success: 100 source files |
| `cd frontend && npm test` | 25 files, **248 passed** (`reports/junit-fe-unit.xml`) |
| `npm run typecheck` / `npm run build` | 오류 0 / 성공 |
| `cd frontend && npx playwright test`(기본 구성, 포트 5174, 병렬) | **736건: 731 passed, 4 failed, 1 skipped**, 7.5분. `reports/junit-fe-e2e.xml` |
| `python -m pytest tests/qa/test_w1_gate.py`(신규, 이 게이트에서 추가) | 첫 실행 14 passed·1 failed(내 테스트 오류: 자기신고 검증 본문에 `external_id_value` 누락) → 수정 후 15 passed(`reports/w119/junit-qa-w1gate-first.xml`/`-second.xml`). 이 파일은 BE 첫 실행이 수집된 뒤 작성돼 위 1606건에 포함되지 않음 |
| 실백엔드 E2E 5+1 세션(`w119_real.py` 드라이버, scratchpad) | 아래 표. 세션마다 임시 스키마 생성→시험 사용자 시드→스텁 SMS uvicorn→종료→DROP, `python -m app.db.sweep` orphan 0 |
| `trace_check.py --write` → `trace_render.py` → `trace_render.py --check` | 일치 |

### 기본 구성 Playwright 실패 4건 분류
| 테스트 | 원인 분류 | 처리 |
|---|---|---|
| TC-FR-MENU-01-15 첫 변형 PC·모바일(`menu_screen.spec.ts:170`) | **케이스 모순**(SCR-MASTER-05가 SYS_ADMIN 전용이라 FARM_OWNER 26→25) | 케이스 정정(아래 §1). 테스트 수정은 frontend(QA-D-034) |
| TC-FR-AUTH-27-07 PC·모바일(`otp_provider.spec.ts:55`) | **하네스**(한 테스트에서 7역할 로그인, 부하에서 37.7 s로 30 s 초과; 단독 12.6 s 통과) | QA-D-033, frontend 수정 |

### 실백엔드 E2E 결과
| 세션(스펙) | 결과 | 비고 |
|---|---|---|
| account (`account/real/account_real.real.ts`: 가입 OTP 전 과정·중복 409·임시 비밀번호 로그인→변경·SYS_ADMIN 검색·잠금해제·발급·OTP 사업자·역할/권한) | 5건 중 3 통과·**2 실패**(유휴 환경에서 2회 재현) | 스펙의 낡은 탐침이 ADR-0171 이후 OWNER의 비밀번호를 바꿔 뒤 테스트가 로그인 실패(QA-D-032, 하네스) — ADR-0171 종단 동작은 확인 |
| global (`global_real.real.ts`: SYS_ADMIN 전역 접근·구성원 목록·역할 부여/회수·검증 목록·승인 대기 큐·AM·**동의 부여/철회/이력**) | 8/8 통과 | 첫 시도는 내 시드가 농가를 하나 더 만들어 1 실패·6 미실행(드라이버 오류, 수정 후 재실행) |
| master (SCR-MASTER-01~04) | 6/6 통과 | |
| invitation (SCR-ACCOUNT-03/04) | 8/8 통과 | |
| farm (SCR-ACCOUNT-01) | 4/4 통과 | 구현자가 재실행하지 않은 스펙 |
| menu (SCR-MENU-01·Sidebar) | 6건 중 2 통과·**4 실패** | 기대값이 W0 시점(26/25) — 실제 FO 25·SA 24·FM 22·FW 22(QA-D-034) |
필지(SCR-FIELD)는 실백엔드 E2E 스펙이 없다. 필지는 API 수준 스모크로 대신 검증.

## 1. 케이스 정정 11건 (`docs/traceability/test_cases.csv` 해당 행만, 1,570건 불변, CRLF·BOM 유지, `gen_test_cases.py --force` 미사용)
| TC | 구분 | 내용 |
|---|---|---|
| TC-FR-MENU-01-15(E2E) | 정정 | 하위메뉴 수를 "시드 26 − 권한 없는 화면 항목"으로. W1 종료: FO 25, SA 24, FM 22, FW 22(실백엔드 관측). 사용중지는 정확히 −1. BE 응답은 26 전체 |
| TC-FR-AUTH-26-09(E2E) | 정정 | 포커스 아웃 중복 조회 → 가입 시점 409(`duplicate_user_id`) 즉시 안내(ADR-0169 #6). 포커스 아웃은 형식만 검사·중복 확인 API 호출 0건, 409 후 입력·OTP 인증 유지. **화면 명세 A-22·SCR-ACCOUNT-05 필드 규칙의 같은 정정은 설계 담당 요청** |
| TC-FR-AUTH-28-04(E2E) | 재정의 | 대상 SCR-ACCOUNT-06 + SCR-ACCOUNT-01(구성원 발급) + 비밀번호 변경 화면(화면 ID 없음). ②(대표자 발급)은 **미구현**(QA-D-031) — 검증 범위를 줄이지 않고 오히려 명시 |
| TC-FR-AUTH-13-07 | 재지정 | SCR-COMMON-01 (PD-17 보류 확정) |
| TC-FR-AUTH-16-02 | 재지정 | SCR-AUTHROLE-01 |
| TC-FR-AUTH-02-02 | 재지정 | SCR-AUTHROLE-01 + SCR-ACCOUNT-01 (AUTHROLE 부분은 이름으로 검증하는 테스트 없음 → FR-AUTH-02 보류) |
| TC-FR-AUTH-01-07 | 재지정·재서술 | SCR-ACCOUNT-01 구성원·역할 탭. UUID 직접 입력→구성원 선택, 이 화면에서 처리한 역할만→전체 역할 회수(검증 범위 **확대**) |
| TC-FR-AUTH-01-08 | 재지정 | 대상 화면 명시, AUTH_ROLE_GRANT 보유자만 탭·버튼(부여 가능 역할 SA 7·FO 6), AM는 안내만 |
| TC-FR-AUTH-14-03 | 재서술 | "조회 이력 안내 문구" → 마스킹 목록 자동 조회·원문 API 미호출. **검증 대상이 줄어든 부분**: 관리자 조회 이력은 UI가 원문 조회 경로를 갖지 않으므로 BE TC-FR-AUTH-14-05(IT)·14-01(IT)에서만 검증(향후 UI가 원문을 보이면 FE 케이스 추가 필요) |
| TC-FR-AUTH-14-04 | 재서술 | "검증 내역 조회" 버튼 → 목록 자동 조회, 비보유 역할은 요청 0건 |
| TC-FR-AUTH-17-11 | 재서술 | 검증 목록 기반 승인·반려 비활성 규칙 + SYS_ADMIN 승인 대기 큐 |
정정 후 `trace_check --write`·`trace_render`·`trace_render --check` 일치. 약화(삭제·기대 완화)는 없음. 검증 대상이 줄어든 곳은 14-03의 "조회 이력" 문구 1곳(위 사유 기록).

## 2. WO-112c가 삭제했다 복원한 account_roles.spec.ts 8케이스 독립 검증
복원 대상: 08-11, 09-07, 10-11(2종), 14-04, 15-05(2종), 17-11. 원문 본문은 저장소에 없어(미추적 파일) 원본과 줄 단위 비교는 불가하다. 대신 test_cases.csv의 정의(ROLE: 허용/비허용 역할 각각 로그인, 같은 화면 Action 확인, 비허용은 메뉴 비노출 또는 버튼 비활성+사유, 직접 URL 진입 차단, FIELD_WORKER 민감정보 미노출)에 비춰 점검했다.
- **JUnit 증거**: 첫 실행 JUnit에 모두 존재·통과 — 08-11 ×14, 09-07 ×14, 14-04 ×14, 17-11 ×14(7역할×PC·모바일), 10-11 ×18, 15-05 ×18(7역할+양성 2역할 변형, ×2), skip·fail 0.
- **충족**: `roleCase`가 7역할 전부를 돌며 비허용 역할은 `/forbidden`(API 호출 0건 단언)에서 끝나는지, 허용 역할의 버튼·탭 노출(없으면 `toHaveCount(0)`)·비활성+사유 문구(`현재 대표자만`·`준비 계정만 전환할 수 있습니다`·`시스템 관리자만`), 판매단가·입금액·손익 요청 0건(`spyMoney`), axe serious·critical 0을 매 케이스 단언한다.
- **한계(요청 사항으로 기록)**: ① 17-11의 SYS_ADMIN 분기는 "검증 표 없음"만 단언(승인 큐는 `account_lists` 쪽에서 검증됨). ② 민감정보 비노출은 요청 단위(모의 서버)라 응답 본문 자체는 BE 케이스가 검증(W1에는 금액 필드가 없음 — W3 FR-AUTH-04 전수에서 재확인). ③ 원본과의 차이는 확인 불가 — frontend가 복원 전 원본 이름·단언 목록(JUnit 이름·git 이전 커밋이 없으면 WO-112 RESULT §4 표)을 근거로 동일성 선언을 남길 것.

## 3. 프런트 코드 리뷰(독립)
- **토큰 저장**: `localStorage|sessionStorage|document.cookie` 사용 0건(`stores/auth.ts` 머리 주석대로 메모리 전용). signup_token은 컴포넌트 지역 변수(`SignupPage.vue`), 임시 비밀번호는 `secret` ref(닫으면 비움)에만 있고 URL·콘솔·저장소에 없음. `console.*` 0건.
- **XSS**: `v-html`·`innerHTML`·`outerHTML`·`eval` 0건, 사용자 입력은 `{{ }}`(자동 이스케이프). `:href`·`window.open` 0건.
- **오픈 리다이렉트**: `safeRedirect`가 `/`로 시작하는 동일 출처 경로만 허용(`//`·`/\` 거부).
- **권한 우회**: 라우트 가드(`requirePermission`·`requireAccounts`·`requireCreate`, `/auth/me` 실패 시 fail-closed)가 URL 직접 진입을 막고 서버가 최종 판정(`tests/qa` 매트릭스·IDOR·FW 범위 테스트 통과). 버튼 숨김만으로 방어하지 않음.
- **임시 비밀번호 세션**: 라우터 전역 가드가 `password-change` 외 모든 이동을 막고 API도 403 `PASSWORD_CHANGE_REQUIRED`(이중 방어).
- **접근성**: axe(wcag2a/2aa/21a/21aa) serious·critical 0을 모든 화면 스펙이 단언하고 첫 실행 JUnit에서 전부 통과.
- **지적**: ① 복사 버튼이 임시 비밀번호를 클립보드에 남김(QA-D-039). ② 대표자 발급 화면 부재(QA-D-031). ③ SYS_ADMIN Sidebar에 계정 관리 없음(QA-D-035, 사용성).

## 4. 보안·명세 리뷰(백엔드 보완)
`tests/qa/test_w1_gate.py` 15건으로 독립 재현: 구성원·검증 목록의 권한·IDOR·마스킹, `/auth/me` `global_permissions`가 계정 속성(`primary_role_code`)에서만 오고 소속 SYS_ADMIN 역할로는 비어 있음·비활성화 시 즉시 상실, 임시 비밀번호 대상 제한·평문이 감사·접근 로그에 없음·SYS_ADMIN 경로는 대표자만, signup_token 번호 결속·1회용, 초대 역할 상한 7조합, 스모크(가입→OTP→로그인→계정 생성→필지 등록→초대 수락)가 `/auth/me`와 함께 동작. DDL 20~24+임시 스키마 빌드(001·004~024)는 79 테이블·`role_permission` 190행·`nav_menu` 33행(그룹 7+하위 26)·필요한 열(`must_change_password`, `phone_otp.token_hash/token_purpose`, `audit_log.entity_ref`, `observation_photo.cancelled_at`) 확인. 발견: QA-D-036(검증 id 존재 오라클), 037(마스킹 함수 중복), 038(소유자 간 임시 비밀번호), 040(명세 드리프트).

## 5. 변경 파일
`tests/qa/test_w1_gate.py`(신규), `scripts/w1_fill_evidence.py`(신규, 요청), `scripts/trace_check.py`(QA-D-028 병합 한 줄 수정, 보고), `docs/traceability/test_cases.csv`(11행), `docs/traceability/matrix.csv`(상태 열·Test_IDs 파생), 생성 뷰 2개, `docs/orchestration/DEFECTS.md`, `results/QA-WO-119.md`·`RESULT-WO-119.md`·`w1_done_candidates.json`, `reports/`(gitignore).

---
# 부록 A — 정정 전 원문 (변경 전 Title/Preconditions/Steps/Expected/Spec_Ref/Status)
### TC-FR-MENU-01-15(E2E) — 정정 (메뉴 행에 permission_code 가 없고 각 화면 라우트의 meta.permission 이 숨김을 결정(WO-010 §5-3·ADR-0144): SCR-MASTER-05 는 OTP_PROVIDER_MANAGE 를 가진 SYS_ADMIN 전용(화면설계명세서 SCR-MASTER-05 "그 외 역할은 메뉴가 보이지 않는다", TC-FR-AUTH-27-07·27-13), W1 화면(ACCOUNT_MANAGE·FIELD_VIEW·CODE_MASTER_VIEW·DATA_SOURCE_VIEW 등)도 같은 방식. 실백엔드(임시 스키마, DDL 18+23 시드) 관측: FARM_OWNER 25, SYS_ADMIN 24, FARM_MANAGER 22, FIELD_WORKER 22. RESULT-WO-111 §5-A2)
- 변경 전 Title: Sidebar가 메뉴 트리로 구성되고 권한 없는 항목은 보이지 않음
- 변경 전 Preconditions: 표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가
- 변경 전 Steps: SCR-MENU-01에서 하위메뉴 사용중지 후 Sidebar 확인
- 변경 전 Expected: 사용중지된 항목은 Sidebar에서 사라짐(그룹 7개·하위 26개 시드 기준)
- 변경 전 Spec_Ref: PRD v1.23 FR-MENU-01 · DDL 017/ADR-0156 · [정정 2026-11-19, PD-07/ADR-0155 §2]
- 변경 전 Status: Corrected(PD-07; 시드 25→26, DDL 12 25개 + DDL 17 SCR-MASTER-05)

### TC-FR-AUTH-26-09(E2E) — 정정 (ADR-0169 #6(사전 중복 확인 API 는 계정 열거 위험으로 만들지 않음, 가입 시점 409), API명세 POST /auth/signup 409 duplicate_user_id; 화면설계명세서 SCR-ACCOUNT-05 필드 규칙·A-22 는 사전 조회를 말하므로 같은 정정이 필요(설계 담당 요청))
- 변경 전 Title: 가입 화면
- 변경 전 Preconditions: 표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가
- 변경 전 Steps: SCR-ACCOUNT-05에서 동의 거부 시 가입 버튼 비활성, 사용자 ID 포커스 아웃 시 중복 확인
- 변경 전 Expected: 동의 거부 시 버튼 비활성, 중복 ID는 즉시 안내
- 변경 전 Spec_Ref: PRD v1.23 FR-AUTH-26
- 변경 전 Status: Defined

### TC-FR-AUTH-28-04(E2E) — 재정의 (RESULT-WO-111 §4/§5-A3, ADR-0165(비밀번호 변경 화면, 화면 ID 없음), ADR-0171 #2, 화면설계명세서 SCR-ACCOUNT-01 API 매핑(POST /users/{id}/password-reset), SCR-ACCOUNT-06)
- 변경 전 Title: 화면 흐름 — SCR-ACCOUNT-01, SCR-ACCOUNT-02, SCR-ACCOUNT-03
- 변경 전 Preconditions: 해당 권한 역할로 로그인, 선행 데이터 준비
- 변경 전 Steps: 화면 진입 → 목록/상세 확인 → 주 Action 수행
- 변경 전 Expected: API 호출·응답이 화면에 반영(성공 메시지·갱신), 실패 시 표준 오류 메시지. FR: 시스템은 사용자가 본인 비밀번호를 스스로 재설정하지 않도록 하고, 농가 대표자가 구성원의 비밀번호를 임시로 발급할 수 있어야 한다. 임시 비밀번호는 최초 로그인 시 변경을 강제하며, 발급 시 기존…
- 변경 전 Spec_Ref: 화면설계명세서 SCR-ACCOUNT-01, SCR-ACCOUNT-02, SCR-ACCOUNT-03
- 변경 전 Status: Defined

### TC-FR-AUTH-13-07(E2E) — 재지정 (RESULT-WO-111 §4(대상 화면 확정): 로그인 직후 소속 없음 안내·임시 비밀번호 분기를 보이는 화면은 SCR-COMMON-01. SCR-ACCOUNT-02 는 폐지(ADR-0117))
- 변경 전 Title: 화면 흐름 — SCR-ACCOUNT-01, SCR-ACCOUNT-02, SCR-ACCOUNT-03
- 변경 전 Preconditions: 해당 권한 역할로 로그인, 선행 데이터 준비
- 변경 전 Steps: 화면 진입 → 목록/상세 확인 → 주 Action 수행
- 변경 전 Expected: API 호출·응답이 화면에 반영(성공 메시지·갱신), 실패 시 표준 오류 메시지. FR: 시스템은 로그인 인증, 영농경영주체 자격 검증, 기능 인가를 서로 다른 절차로 분리하여, 로그인 성공이 특정 영농경영계정의 데이터 접근권한을 의미하지 않도록 할 수 있어야 한다.
- 변경 전 Spec_Ref: 화면설계명세서 SCR-ACCOUNT-01, SCR-ACCOUNT-02, SCR-ACCOUNT-03
- 변경 전 Status: Defined

### TC-FR-AUTH-16-02(E2E) — 재지정 (RESULT-WO-111 §4(대상 화면 확정): Permission 코드 {도메인}_{동작} 목록을 역할별로 보여주는 화면은 SCR-AUTHROLE-01)
- 변경 전 Title: 화면 흐름 — SCR-ACCOUNT-01, SCR-ACCOUNT-02, SCR-ACCOUNT-03
- 변경 전 Preconditions: 해당 권한 역할로 로그인, 선행 데이터 준비
- 변경 전 Steps: 화면 진입 → 목록/상세 확인 → 주 Action 수행
- 변경 전 Expected: API 호출·응답이 화면에 반영(성공 메시지·갱신), 실패 시 표준 오류 메시지. FR: 시스템관리자는 Permission 코드 명명규칙({도메인코드}_{동작})을 확정할 수 있어야 한다. Permission 전체 목록은 설계 단계에서 확정한다.
- 변경 전 Spec_Ref: 화면설계명세서 SCR-ACCOUNT-01, SCR-ACCOUNT-02, SCR-ACCOUNT-03
- 변경 전 Status: Defined

### TC-FR-AUTH-02-02(E2E) — 재지정 (RESULT-WO-111 §4·RESULT-WO-112 §5-D1: 역할+농장 범위+데이터 범위의 조합은 SCR-AUTHROLE-01(조회)이 보이고, SCR-ACCOUNT-01 이 데이터 범위로 목록을 거른다. SCR-ACCOUNT-02 폐지(ADR-0117), SCR-ACCOUNT-03(초대)은 FR 과 무관)
- 변경 전 Title: 화면 흐름 — SCR-ACCOUNT-01, SCR-ACCOUNT-02, SCR-ACCOUNT-03
- 변경 전 Preconditions: 해당 권한 역할로 로그인, 선행 데이터 준비
- 변경 전 Steps: 화면 진입 → 목록/상세 확인 → 주 Action 수행
- 변경 전 Expected: API 호출·응답이 화면에 반영(성공 메시지·갱신), 실패 시 표준 오류 메시지. FR: 시스템은 사용자의 접근권한을 역할+조직·농장 범위+데이터 범위의 조합으로 판단할 수 있어야 한다.
- 변경 전 Spec_Ref: 화면설계명세서 SCR-ACCOUNT-01, SCR-ACCOUNT-02, SCR-ACCOUNT-03
- 변경 전 Status: Defined

### TC-FR-AUTH-01-07(E2E) — 재지정 (RESULT-WO-112 §5-A3·RESULT-WO-112c: 역할 부여·회수 화면은 SCR-ACCOUNT-01 구성원·역할 탭, SCR-AUTHROLE-01 은 읽기 전용(16-02·18-03 이 검증))
- 변경 전 Title: 화면 흐름 — SCR-AUTHROLE-01
- 변경 전 Preconditions: 해당 권한 역할로 로그인, 선행 데이터 준비
- 변경 전 Steps: 화면 진입 → 목록/상세 확인 → 주 Action 수행
- 변경 전 Expected: API 호출·응답이 화면에 반영(성공 메시지·갱신), 실패 시 표준 오류 메시지. FR: 시스템은 사용자에게 7종 RBAC 역할(SYS_ADMIN/FARM_OWNER/FARM_MANAGER/FIELD_WORKER/SALES_MANAGER/ACCOUNT_MANAGER/CONSULTANT…
- 변경 전 Spec_Ref: 화면설계명세서 SCR-AUTHROLE-01 · [재지정 2026-11-19, PD-17: 원문 대상 화면 SCR-ACCOUNT-01, SCR-ACCOUNT-02, SCR-ACCOUNT-03 중 SCR-ACCOUNT-02는 폐지·흡수(ADR-0117); 화면설계명세서 Core v1.33 §1 화면 목록 "관련 FR" 기준으로 재지정]
- 변경 전 Status: Redefined(PD-17; 대상 화면 재지정)

### TC-FR-AUTH-01-08(E2E) — 재지정 (RESULT-WO-112: 역할 부여·회수는 SCR-ACCOUNT-01 구성원·역할 탭)
- 변경 전 Title: 화면 권한 — 권한 없는 역할은 메뉴·버튼이 숨겨지거나 사유와 함께 비활성
- 변경 전 Preconditions: 허용 역할 / 비허용 역할 각각 로그인
- 변경 전 Steps: 같은 화면 진입 후 Action 확인
- 변경 전 Expected: 비허용 역할: 메뉴 비노출 또는 버튼 비활성+사유(CLAUDE 행 단위 CRUD 규칙), 직접 URL 진입도 차단. 민감정보(판매단가·손익)는 FIELD_WORKER 에 미노출
- 변경 전 Spec_Ref: 화면설계명세서 · ADR-0061
- 변경 전 Status: Defined

### TC-FR-AUTH-14-03(E2E) — 재서술 (RESULT-WO-112c §5, ADR-0170 #2(마스킹 목록 API), TC-FR-AUTH-14-05(IT)·14-01(IT)(원문 조회 이력은 BE 가 검증))
- 변경 전 Title: 화면 흐름 — SCR-ACCOUNT-01
- 변경 전 Preconditions: 해당 권한 역할로 로그인, 선행 데이터 준비
- 변경 전 Steps: 화면 진입 → 목록/상세 확인 → 주 Action 수행
- 변경 전 Expected: API 호출·응답이 화면에 반영(성공 메시지·갱신), 실패 시 표준 오류 메시지. FR: 시스템은 민감한 외부 식별정보를 일반 사용자 화면·로그·API 응답에서 제외하고 마스킹 표시하며, 관리자 조회 시에도 조회 이력을 남길 수 있어야 한다.
- 변경 전 Spec_Ref: 화면설계명세서 SCR-ACCOUNT-01 · [재지정 2026-11-19, PD-17: 원문 대상 화면 SCR-ACCOUNT-01, SCR-ACCOUNT-02, SCR-ACCOUNT-03 중 SCR-ACCOUNT-02는 폐지·흡수(ADR-0117); 화면설계명세서 Core v1.33 §1 화면 목록 "관련 FR" 기준으로 재지정]
- 변경 전 Status: Redefined(PD-17; 대상 화면 재지정)

### TC-FR-AUTH-14-04(E2E) — 재서술 (RESULT-WO-112c §5, ADR-0170 #2)
- 변경 전 Title: 화면 권한 — 권한 없는 역할은 메뉴·버튼이 숨겨지거나 사유와 함께 비활성
- 변경 전 Preconditions: 허용 역할 / 비허용 역할 각각 로그인
- 변경 전 Steps: 같은 화면 진입 후 Action 확인
- 변경 전 Expected: 비허용 역할: 메뉴 비노출 또는 버튼 비활성+사유(CLAUDE 행 단위 CRUD 규칙), 직접 URL 진입도 차단. 민감정보(판매단가·손익)는 FIELD_WORKER 에 미노출
- 변경 전 Spec_Ref: 화면설계명세서 · ADR-0061
- 변경 전 Status: Defined

### TC-FR-AUTH-17-11(E2E) — 재서술 (RESULT-WO-112c §5, ADR-0170 #2)
- 변경 전 Title: 화면 권한 — 권한 없는 역할은 메뉴·버튼이 숨겨지거나 사유와 함께 비활성
- 변경 전 Preconditions: 허용 역할 / 비허용 역할 각각 로그인
- 변경 전 Steps: 같은 화면 진입 후 Action 확인
- 변경 전 Expected: 비허용 역할: 메뉴 비노출 또는 버튼 비활성+사유(CLAUDE 행 단위 CRUD 규칙), 직접 URL 진입도 차단. 민감정보(판매단가·손익)는 FIELD_WORKER 에 미노출
- 변경 전 Spec_Ref: 화면설계명세서 · ADR-0061
- 변경 전 Status: Defined

