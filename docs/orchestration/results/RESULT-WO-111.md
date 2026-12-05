# RESULT-WO-111 — 로그인·가입·OTP·사용자 계정 관리·역할/권한 화면 (frontend)

작성: frontend-developer · 2026-11-20 · 커밋·푸시 없음(웨이브 종료 시 메인 세션) · 매트릭스·케이스 파일 수정 없음

## 1. 요약
**PASS(수정 가능 경로 안의 모든 대상 케이스 통과, 공유 파일 변경 4건은 아래 §6에 명시).** 대상 FR 7건(FR-AUTH-13·16·18·26·27·28·29)의 FE 케이스 16건이 모의 모드에서 PC 1280×800·모바일 390×844 양쪽 모두 통과(TC 16건 × 2 = 32 실행, 보조 포함 전체 42 실행, skip 0, axe serious·critical 0). 실백엔드(임시 스키마) 보조 E2E 5건 통과. 실연동 전제(BE WO RESULT PASS + WO-116)가 충족된 상태라 가입·로그인·계정·역할·OTP API는 확정 계약대로 호출한다(모의 mock 없이 네트워크 경계 가짜 + 실백엔드 둘 다 검증).
구현 화면: SCR-COMMON-01 마무리(소속 없음 안내·완료 알림·임시 비밀번호 분기), SCR-ACCOUNT-05(가입·OTP), SCR-ACCOUNT-06(사용자 계정 관리), SCR-AUTHROLE-01(읽기 전용 부분), SCR-MASTER-05(OTP 발송 사업자), 비밀번호 변경(ADR-0165, 화면 ID 없음). SCR-ACCOUNT-02는 폐지 화면이라 만들지 않았다.
**막힌 것·충돌은 §5(케이스 정정 요청 3건, 백엔드 발견 1건, 설계 공백 11건 = PENDING_DECISIONS.md PD-111에 기록).**

## 2. 변경 파일 (수정 가능 경로 밖은 §6 공유 4건 + 문서 3건뿐)
신규
- `frontend/src/features/account/` — `routes.ts`(/signup 공개·SYS_ADMIN /admin/users), `api.ts`, `signupRules.ts`, `userRules.ts`, `errors.ts`, `guards.ts`, `account.css`, `pages/SignupPage.vue`, `pages/UserAccountPage.vue`, `components/AccountDialog.vue`
- `frontend/src/features/auth/` — `pages/PasswordChangePage.vue`, `passwordRules.ts`
- `frontend/src/features/authrole/` — `routes.ts`(/authority/roles), `api.ts`, `labels.ts`, `pages/RolePermissionPage.vue`
- `frontend/src/features/otp_provider/` — `routes.ts`(/admin/otp-providers), `api.ts`, `rules.ts`, `pages/OtpProviderPage.vue`
- 테스트: `tests/frontend/e2e/account/{signup,otp_provider,user_admin}.spec.ts`, `account/support/{fakeAccount,helpers}.ts`, `account/real/account_real.real.ts`, `tests/frontend/e2e/auth/{authrole,login_account}.spec.ts`, `tests/frontend/unit/account/{signup_rules,password_and_users}.test.ts`
수정(자기 경로): `frontend/src/features/auth/routes.ts`(비밀번호 변경 라우트 + `/auth/password/change` 별칭), `frontend/src/features/auth/pages/LoginPage.vue`(?notice 알림, must_change_password 분기)
문서: 이 파일, `docs/orchestration/wo/WO-111.md`(진행 로그), `docs/orchestration/PENDING_DECISIONS.md`(PD-111 추가, 말미 append만)
저장소 밖: 실백엔드 드라이버 스크립트(scratchpad), 임시 구성 파일 `frontend/playwright.wo111real.tmp.config.ts`는 실행 후 삭제함.

## 3. 실행 명령과 최초 실행 결과
테스트-우선: 구현 전에 Vitest 2파일·Playwright 5파일(21케이스)을 먼저 작성하고 실패를 확인했다.
- 구현 전 최초 실행(터미널 기록만 남김: `--reporter` 지정으로 JUnit 파일은 저장되지 않았고 공유 `junit-fe-unit.xml`은 이후 전체 실행으로 덮임) — `npx vitest run tests/frontend/unit/account` → **2 files failed, 0 tests**(`@/features/account/signupRules` 없음). `npx playwright test e2e/account e2e/auth --max-failures=4`(PC) → **4 failed, 4 interrupted, 34 did not run**(회원가입 화면 없음).
- 구현 후 (재시도 없는 단계별 수정 이력): 첫 전체 실행 31 passed / 11 failed → 원인은 화면 3건(인증번호 입력란이 발송 후에만 보임·axe scrollable-region-focusable·URL 인코딩 단언)과 테스트 오류 3건(같은 비밀번호는 버튼이 비활성이라 클릭 불가·이메일 값 `farmer@…`이 `farm` 정규식에 걸림·모바일 드로어) → 수정 후 **42 passed**.
- 최종: `cd frontend && PW_PORT=5181 PW_OUTPUT_DIR=../test-results-wo111 PW_JUNIT_FILE=../reports/junit-fe-wo111-e2e.xml npx playwright test e2e/account e2e/auth --workers=3` → **42 passed, 0 failed, 0 skipped**(21 케이스 × PC·모바일, 54.5 s), JUnit `reports/junit-fe-wo111-e2e.xml`(tests=42, failures=0).
- `cd frontend && npm test`(Vitest 전체) → **22 files, 219 passed**, 실패 0 (그중 이 WO 신규 2파일 19건; `reports/junit-fe-unit.xml`).
- `npm run typecheck` → 오류 0(`tsc` 두 프로젝트). `npm run build` → 성공(`OtpProviderPage`·`auth` 등 청크 생성).
- 회귀(내가 건드린 공유 파일이 W0 화면에 미치는 영향): `npx playwright test e2e/login_smoke.spec.ts e2e/shell_me.spec.ts e2e/menu`(PW_JUNIT_FILE=`../reports/junit-fe-wo111-regression.xml`) → **75 passed, 1 skipped(기존 모바일 전용 44px), 2 failed** — 실패 2건은 `TC-FR-MENU-01-15-E2E`(Sidebar 26개 단언)의 PC·모바일. **원인은 의도된 동작 변경**: SCR-MASTER-05 화면이 생기면서 `OTP_PROVIDER_MANAGE`(SYS_ADMIN만)가 없는 FARM_OWNER에게 메뉴가 숨겨져 26→25가 됨(명세 SCR-MASTER-05 "그 외 역할은 메뉴가 보이지 않는다", TC-FR-AUTH-27-13도 요구). 케이스를 약화하지 않고 §5-A에 정정 요청.
- 실백엔드(임시 스키마 `test_<hex>` 생성 → 시험용 발송기를 단 uvicorn → 일회용 사용자 → 종료 후 DROP, `python -m app.db.sweep` orphan 0, 운영 public 접근 없음, 비밀번호는 프로세스 환경변수 `E2E_USERS_JSON`으로만): `tests/frontend/e2e/account/real/account_real.real.ts` → **5 passed**(가입 OTP 전 과정·중복 409·가입 후 소속 없음 안내 / 임시 비밀번호 로그인 → 변경 화면 고정 → 오답 거부 → 변경 후 재로그인·옛 비밀번호 거부 / SYS_ADMIN 검색·잠금 해제·대표자 임시 비밀번호 1회 표시·대상 로그인 강제 변경·비대상 403 안내 / OTP 사업자 변경 등록·가입 화면 고지·타 역할 차단 / 역할·권한 조회 및 FIELD_WORKER 요청 0). 첫 실백엔드 실행은 2건 실패였고 원인은 ① 테스트가 로그인 화면의 같은 라벨 입력에 먼저 입력한 레이스(테스트 수정) ② 아래 §5-C 백엔드 발견(SYS_ADMIN 소속 보유 시 타 농가 대표자 발급 403) — 시드를 같은 농가로 바꿔 화면 경로를 검증하고 발견은 보고.

## 4. TC 통과표 (현재 test_cases.csv 행 기준, 모두 `reports/junit-fe-wo111-e2e.xml`에서 PC·모바일 통과, skip 0)
| TC | 유형 | 대상 화면(PD-17 재지정 반영/이 WO 확정) | 결과 |
|---|---|---|---|
| TC-FR-AUTH-13-07(E2E) | SCREEN | SCR-COMMON-01 — **이 WO에서 확정** | PASS |
| TC-FR-AUTH-13-08(E2E) | ROLE | 비로그인·역할별 직접 URL | PASS |
| TC-FR-AUTH-16-02(E2E) | SCREEN | SCR-AUTHROLE-01 — **이 WO에서 확정** | PASS |
| TC-FR-AUTH-16-03(E2E) | ROLE | AUTH_ROLE_GRANT(FO·SA)만 | PASS |
| TC-FR-AUTH-18-03(E2E) | SCREEN | SCR-AUTHROLE-01(qa 재지정 적용 행) | PASS |
| TC-FR-AUTH-18-04(E2E) | ROLE | 데이터 범위 조회 FO·SA만 | PASS |
| TC-FR-AUTH-26-04(E2E) | SCREEN | SCR-ACCOUNT-05(재지정 적용 행) | PASS |
| TC-FR-AUTH-26-05(E2E) | ROLE | 가입은 비로그인 전용·역할 미생성 | PASS |
| TC-FR-AUTH-26-09(E2E) | ACCEPT | 동의 거부 시 버튼 비활성은 그대로 검증, **"포커스 아웃 시 중복 확인"은 ADR-0169 #6에 따라 가입 시점 409로 검증(충돌, §5-A)** | PASS(충돌 기록) |
| TC-FR-AUTH-27-06(E2E) | SCREEN | SCR-ACCOUNT-05, SCR-MASTER-05(재지정 적용 행) | PASS |
| TC-FR-AUTH-27-07(E2E) | ROLE | SCR-MASTER-05 SYS_ADMIN만 | PASS |
| TC-FR-AUTH-27-13(E2E) | ACCEPT | 사업자 변경 → 가입 화면 고지, 활성 없음 → 숨김·경고 | PASS |
| TC-FR-AUTH-28-04(E2E) | SCREEN | SCR-ACCOUNT-06(SYS_ADMIN 발급·잠금 해제) + 비밀번호 변경 화면 — **이 WO에서 확정** | PASS |
| TC-FR-AUTH-28-05(E2E) | ROLE | SYS_ADMIN 화면에서만, 불가 대상은 비활성+사유 | PASS |
| TC-FR-AUTH-29-03(E2E) | SCREEN | SCR-ACCOUNT-06(재지정 적용 행) | PASS |
| TC-FR-AUTH-29-04(E2E) | ROLE | SYS_ADMIN만 | PASS |
실패 TC: 없음(이 WO 대상). 보조 테스트(TC 미주장, FR-AUTH-26·27): OTP 규칙(429·3분 타이머·1분 재발송·5회 실패·만료), 인증 30분 유효시간·422 재인증, 오프라인, 모바일 레이아웃(44px·숫자 키패드·one-time-code), 공개 고지 조회·404 숨김.

**PD-17 보류 중 이 WO가 확정한 대상 화면(qa가 `test_cases.csv`에 반영해 주세요)**
- TC-FR-AUTH-13-07(E2E) → **SCR-COMMON-01**(FR 문장: 로그인 성공 ≠ 농가 데이터 접근권한 → 로그인 직후 소속 없음 안내·역할별 차단을 보여 주는 화면은 로그인/셸 진입).
- TC-FR-AUTH-16-02(E2E) → **SCR-AUTHROLE-01**(Permission 코드 목록을 역할별로 보여 주는 화면).
- TC-FR-AUTH-28-04(E2E) → **SCR-ACCOUNT-06**(SYS_ADMIN 임시 비밀번호 발급·잠금 해제) **+ 비밀번호 변경 화면(화면 ID 없음)**. 단, 케이스 FR 문장의 "농가 대표자가 구성원에게 발급"은 SCR-ACCOUNT-01(WO-112) 상세 패널에서 일어나므로 WO-112가 같은 케이스의 해당 부분을 claim할 수 있다.
- TC-FR-AUTH-02-02(E2E, WO-112 대상): 역할+농장 범위+데이터 범위 조합을 보여 주는 화면은 SCR-AUTHROLE-01(내 화면)이 읽기 전용으로 표시한다 — 대상 화면 확정은 WO-112/qa 몫(제안: SCR-AUTHROLE-01).

## 5. 설계 공백·불일치 (가정 포함). 전체 문장은 PENDING_DECISIONS.md PD-111(1~11)에 기록함
### A. 케이스↔명세 충돌 — 케이스 정정 요청(qa)
1. **TC-FR-AUTH-26-09**: 본문 "사용자 ID 포커스 아웃 시 중복 확인 / 중복 ID는 즉시 안내" ↔ ADR-0169 #6 "사전 중복 확인 API는 만들지 않고 가입 시점의 409로 안내(TC-FR-AUTH-26-09 정정)". 화면 명세 SCR-ACCOUNT-05 필드 규칙(A-22)도 포커스 아웃 조회를 말해 같은 정정이 필요하다. 구현은 ADR을 따랐다(포커스 아웃은 형식만 검사, 409는 필드 아래 즉시 표시·인증 유지).
2. **TC-FR-MENU-01-15(E2E) 첫 번째 변형**(`menu_screen.spec.ts:170`, FR-MENU-01 Done 케이스): FARM_OWNER가 Sidebar 하위메뉴 26개를 본다고 단언하나 SCR-MASTER-05(SYS_ADMIN 전용)가 구현되며 FARM_OWNER는 25개를 본다(스펙·TC-FR-AUTH-27-13 일치). 정정안: 그 테스트의 역할을 SYS_ADMIN으로(26) 바꾸거나 기대를 25로. 이 WO는 그 파일을 수정하지 않았다.
3. **TC-FR-AUTH-28-04**: 위 §4 대상 화면 확정과 함께, 케이스 본문이 "농가 대표자 발급"인데 이 WO의 발급은 SYS_ADMIN(SCR-ACCOUNT-06)이다(WO 지시). 두 화면에서 나눠 검증.
ROLE 골격(13-08·16-03·18-04·26-05·27-07·28-05·29-04)의 본문은 공통 문구라 각 화면의 허용/비허용 역할로 해석해 검증했다(26-05는 "가입 화면은 비로그인 전용이므로 모든 로그인 역할은 홈으로").

### B. 설계 공백(보수적 기본값으로 진행, PD-111에 기록)
본인 OTP 비밀번호 재설정 API 없음(만들지 않음, 명세 필요) · 비밀번호 변경 화면 ID 없음 · SCR-ACCOUNT-06이 "조회전용"인데 WO는 발급·잠금 해제를 요구(그대로 구현) · SCR-ACCOUNT-06 상세의 소속·역할은 `GET /users` 응답에 없어 미표시 · nav_menu 시드에 SCR-ACCOUNT-06 행 없음(SCR-AUTHROLE-01에서 SYS_ADMIN에게 링크) · 소속 없음 안내 문구 확정(PD-111 #8 전문) · OTP/타이머/오류 문구(#9) · 역할·데이터 범위 한글 명칭(#10) · 역할 부여·회수는 WO-112 소유(#11).

### C. 백엔드 응답이 기대와 다른 점(결함 후보, 우회하지 않음)
- **SYS_ADMIN이 농가 소속(SYS_ADMIN 역할)을 하나라도 가지면 `POST /users/{id}/password-reset`이 소유자 경로(대상의 모든 활성 소속이 호출자 농가 안)로 처리되어, 다른 농가의 대표자에게는 403**이다(`user_admin/service.py::_reset_scope`는 `authorize(...)` 성공을 먼저 보고 SYS_ADMIN 경로는 `PERMISSION_DENIED`일 때만 탄다). 실백엔드 첫 실행에서 재현(SYS_ADMIN을 농가 A에 소속, 대표자는 농가 B). ADR-0169 #1·ADR-0091 #3의 "SYS_ADMIN은 대표자에게 발급"과 어긋난다. 반대로 소속이 없는 SYS_ADMIN은 `/auth/me`가 빈 memberships를 주어 쉘이 "소속된 농가가 없습니다"로 전역 화면을 막는다(PD-111 #6) — 두 상태 모두 SYS_ADMIN의 이 기능이 완전하지 않다. 화면은 403을 "이 계정에는 임시 비밀번호를 발급할 수 없습니다…"로 설명한다.

## 6. 공유 파일 변경(최소 변경) 및 요청 / 다음 WO 메모
**이 WO가 직접 바꾼 공유 파일 4건(요청 사항 "최소 변경·명시"):**
1. `frontend/src/stores/auth.ts` — `mustChangePassword`(로그인 응답의 `must_change_password`)를 보관·`clear()`에서 초기화, 스토어에서 노출. (+6줄)
2. `frontend/src/app/router.ts` — `AuthState`에 선택 필드 `mustChangePassword`, 전역 가드 첫 줄: 임시 비밀번호 세션은 `password-change` 라우트 외 모든 이동을 그곳으로(API가 어차피 403 `PASSWORD_CHANGE_REQUIRED`). (+5줄)
3. `frontend/src/api/mock.ts` — 모의 로그인에 시험 사용자 `temp01`/`temppass1`(응답에 `must_change_password: true`) 추가. 실서비스 영향 없음(VITE_API_MOCK 전용).
4. `frontend/src/shell/NoMembershipNotice.vue` — 소속 없음 안내 문구 확정(제목 유지, 문장 3개로 교체, 링크 없음). 기존 shell 테스트는 제목만 단언해 영향 없음.
참고: `/password-change`는 지시의 "meta.public" 대신 **비공개(로그인 필요) 라우트이면서 쉘 밖**이다 — 비로그인 접근은 로그인으로 가는 것이 안전하고(임시 세션 토큰이 있어야 API 호출 가능), 가드 순서도 단순해진다. 다른 WO가 쓰는 `/auth/password/change` 주소는 `password-change`로 리다이렉트하는 별칭을 추가해 동작시킨다(WO-112·117 코드가 이 주소로 이동시킴).
**공유 파일 변경 요청(동결 파일, 메인 세션/설계 판단):**
- `shell/access.ts`·`/auth/me`: 농가 소속이 없는 SYS_ADMIN이 전역 화면(SCR-MASTER-05, SCR-MENU-01, SCR-ACCOUNT-06)에 들어가지 못하는 문제(PD-111 #6). `/auth/me`에 전역 권한을 싣거나 `user.primary_role_code`를 추가하고 쉘의 소속 없음 판단을 분리해야 한다.
- DDL 시드: nav_menu에 SCR-ACCOUNT-06 행("사용자 계정") 추가(설계 담당).
- 문서: `frontend/README.md`에 "임시 비밀번호 세션(must_change_password)·`temp01` 모의 사용자·`*.real.ts` 실행법" 한 단락 추가(이 WO의 수정 허용 밖이라 하지 않음).
**다음 WO 메모**
- WO-112: SCR-AUTHROLE-01의 `screenPrefix`는 `SCR-AUTHROLE`(경로 `/authority/roles`)을 이 WO가 가졌다. 역할 부여·회수는 같은 페이지에 붙이거나 별도 라우트(prefix 구분)로. 대표자의 구성원 임시 비밀번호 발급은 `features/account/components/AccountDialog.vue`(확인·1회 표시)와 `features/account/userRules.ts`의 문구·`api.ts::issueTemporaryPassword`를 그대로 재사용하면 일관된다.
- WO-115: 이 WO는 계정 탭 확장 지점을 만지지 않았다.
- 실백엔드 재현: 드라이버는 저장소 밖이다. 같은 방식(시험용 `StubSmsSender`를 `app.state.sms_sender`에 넣고 `/__test/otp/{phone}`으로 마지막 코드를 읽는 앱 팩토리 + `tests/backend/factories`로 사용자 시드)이면 `*.real.ts`를 재실행할 수 있다. 8000 포트는 다른 WO의 uvicorn과 겹치지 않을 때만(Vite 프록시 고정).

## 7. Evidence
커밋은 웨이브 종료 시 메인 세션이 수행한다(여기서는 작업 트리 상태만). JUnit: `reports/junit-fe-wo111-e2e.xml`(42/0 실패), `reports/junit-fe-unit.xml`(219/0, 전체 실행), `reports/junit-fe-wo111-regression.xml`(75 pass / 1 skip / 2 fail=§5-A2). 실백엔드 결과는 터미널 기록(JUnit 미저장: 임시 구성 파일 삭제). 저장소 루트의 `test-results-wo111`·`test-results-wo111-real` 폴더는 내 실행 산출물이다(필요 시 삭제 가능).

## 8. 남은 일
- qa: §4 대상 화면 확정 3건 반영, §5-A 케이스 정정 3건, 매트릭스 상태 갱신(Evidence 위 경로).
- backend/메인: §5-C 백엔드 발견(SYS_ADMIN 소속 보유 시 대표자 발급 403)과 `/auth/me` 전역 SYS_ADMIN 표현.
- 설계 담당: 비밀번호 변경·본인 OTP 재설정 화면/API 명세, SCR-ACCOUNT-06 개정, nav_menu 시드 행, 문구 확정(PD-111).
- 후속 구현: SCR-AUTHROLE-01 역할 부여·회수(WO-112), 모바일 실기기 점검(PD-18).
