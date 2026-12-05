# RESULT-WO-111c — W1 게이트 qa 후속(프런트): QA-D-031·032·033·034·039

## ① 요약
**PASS (자기 보고, qa 독립 검증 전).** 기본 구성 전체 `npx playwright test` **773 passed · 1 skipped(기존 모바일 전용 44px 케이스) · 0 failed**(7.5분, `reports/junit-fe-e2e.xml`), vitest 26 파일 **254 passed**, typecheck 0, build 성공. 실백엔드 `*.real.ts` 6개 전부 재실행 **40 passed**(account 5·global 8·master 6·invitation 8·farm 5·menu 8). 케이스(`test_cases.csv`)·matrix·DDL·명세·DECISIONS 미수정, 커밋 없음, 매트릭스 갱신 없음.

정직한 기록(테스트-우선): 수정 대상 5건의 "구현 전 실패 실행"은 이 WO에서 새로 만들지 않았다. 구현 전 실패의 증거는 qa의 첫 실행(QA-WO-119.md: MENU-01-15 PC·모바일 2건, AUTH-27-07 PC·모바일 2건, 실백엔드 account 2건·menu 4건)이다. 신규 테스트(28-04 ②, 02-02 AUTHROLE, 17-11 큐)는 구현·테스트를 같은 세션에서 이어서 작성했고 구현 후 실행 결과만 증거화한다.

## ② 변경 파일
화면(frontend/src)
- `features/farm_business/components/MembersTab.vue` — **대표자 임시 비밀번호 발급 UI**(QA-D-031): 구성원별 버튼(첫 역할 줄, 역할 없는 구성원은 자기 줄), 확인 대화상자 → 발급 → 1회 표시 대화상자(`AccountDialog` 재사용, 닫으면 DOM에서 제거). 임시 비밀번호는 컴포넌트 메모리(`secret` ref)에만 있고 닫기·농가 전환·언마운트 시 비운다. **복사 버튼 없음**(ADR-0172 #3), 저장소·URL·콘솔 기록 없음.
- `features/farm_business/rules.ts` — `tempPasswordState`(농장주·SYS_ADMIN 역할 보유 구성원, 활동 중이 아닌 구성원은 비활성+사유 / 일반 구성원은 활성), `TEMP_PASSWORD_CONFIRM`, `tempPasswordError`(403 "다른 농가에도 소속된 구성원이나 농장주 계정은 대상이 아님", 409, 404, 네트워크, PASSWORD_CHANGE_REQUIRED).
- `features/farm_business/pages/AccountPage.vue` — `:can-issue="canInMembership('ACCOUNT_PASSWORD_RESET') && !platformAdmin"` 전달(플랫폼 SYS_ADMIN은 SCR-ACCOUNT-06에서 발급, 이 탭에는 버튼 없음). `farmBusiness.css` — 사유 문구 줄바꿈 1규칙.
- `features/account/pages/UserAccountPage.vue`(SCR-ACCOUNT-06) — **복사 버튼과 `navigator.clipboard` 호출 제거**(ADR-0172 #3, QA-D-039), 안내 문구 1줄.
테스트
- ① QA-D-034: `tests/frontend/e2e/menu/support/sidebarRule.ts`(신규: 규칙 "시드 26 − 라우트 권한 미보유 항목", 라우트 권한 표 1개, 그룹 수 규칙, W1 스냅샷), `menu/menu_screen.spec.ts`(TC-FR-MENU-01-15 첫 변형 재작성 + SYS_ADMIN·FARM_MANAGER·FIELD_WORKER 변형 3개 추가), `menu/real/menu_real.real.ts`(15를 4역할 규칙 기반으로, 12의 하드코딩 25를 규칙으로).
- ② QA-D-033: `account/otp_provider.spec.ts` TC-FR-AUTH-27-07을 **역할별 테스트 7개로 분리**(단언 동일). 같은 위험이 있는 다역할 루프 테스트 7개(`signup` 26-05, `user_admin` 29-04·28-05, `authrole` 16-03·18-04, `login_account` 13-08, `invitation_screen` 24-06)에 `test.slow()`(단언 불변).
- ③ QA-D-031: `farm_business/temp_password.spec.ts`(신규, 18 실행), `farm_business/support/fakeFarmBusiness.ts`(`POST /users/{id}/password-reset` 가짜: ADR-0169 #1·0171 #2·0172 #1 규칙, `otherFarmUsers` 옵션, `TEMP_PASSWORD`), `tests/frontend/unit/farm_business/temp_password_rules.test.ts`(신규, 6).
- ④ `auth/authrole.spec.ts`: `TC-FR-AUTH-02-02-E2E`(SCR-AUTHROLE-01 부분) 추가.
- ⑤ QA-D-032: `account/real/account_real.real.ts` 낡은 탐침 교체(아래), `farm_business/real/account_real.real.ts`에 대표자 발급 실백엔드 테스트 추가.
- ⑥ `farm_business/account_roles.spec.ts`: 17-11 SYS_ADMIN 승인 큐 단언 보강 + 비 SYS_ADMIN 역할은 큐 영역·`GET /verifications` 요청 없음 단언, 파일 머리에 **"복원본 선언"**.

## ③ 케이스 해석과 구현 (정정된 케이스 원문 기준)
**TC-FR-MENU-01-15**: 하위메뉴 수 = 시드 26 − 권한 없는 화면 항목. 라우트 권한 표(`SCR-FIELD`→FIELD_VIEW, `SCR-MASTER`→CODE_MASTER_VIEW, `SCR-ACCOUNT`→ACCOUNT_MANAGE, `SCR-AUTHROLE`→AUTH_ROLE_GRANT, `SCR-MASTER-05`→OTP_PROVIDER_MANAGE, `SCR-MENU`→NAV_MENU_MANAGE)와 `SEED_PERMISSIONS`(SYS_ADMIN은 전역 코드 합집합)에서 계산하고 W1 스냅샷(FO 25·SA 24·FM 22·FW 22)을 같이 단언한다. ① FARM_OWNER: 7그룹 순서·25개·OTP 사업자 항목 없음·API 응답은 26 전체·**보이는 항목(시장위험) 1개 사용중지 후 정확히 24**(옛 테스트는 이미 숨겨진 OTP 항목을 사용중지해 25→25가 되어 깨졌을 것). ② 역할별 3변형은 항목 이름 단위로 노출/비노출을 단언(개수만으로 약화하지 않음). 실백엔드도 4역할 + `GET /nav-menu-items` 26 확인.
- **케이스 문구 모호함(qa 확인 요청)**: 정정 케이스는 "그룹 7개는 모든 역할 공통"이라고 쓰나, 같은 계열 케이스(TC-FR-MENU-01-12)와 기존 구현·테스트는 **권한이 없어 비게 된 그룹은 숨김**(FARM_MANAGER·FIELD_WORKER는 설정 그룹 없음 → 6그룹)을 요구한다. 두 요구는 동시에 만족할 수 없어 "7그룹 = 시드·API 응답 기준"으로 읽고, 보이는 그룹 수는 규칙(`expectedGroupCount`)으로 단언했다(FO·SA 7, FM·FW 6).
**TC-FR-AUTH-27-07**: 7역할 루프를 역할별 테스트로 분리(단독 12.6초였던 단일 테스트가 7개 독립 예산). 기본 구성 전체에서 PC·모바일 14건 통과.
**TC-FR-AUTH-28-04 ②**: 위 UI + E2E(`TC-FR-AUTH-28-04-E2E: ② …`): 대표자 로그인 → 구성원·역할 탭 → 일반 구성원 활성, 다른 농장주(본인 포함)·SYS_ADMIN 구성원·비활성 구성원은 비활성+사유(접근 가능한 설명 연결) → 확인 대화상자 취소 시 요청 0 → 발급 → 1회 표시(복사 버튼 0, 클립보드 쓰기 0, localStorage/sessionStorage/cookie/URL/콘솔에 없음, 닫은 뒤·탭 전환 뒤 DOM에 없음, Esc로도 닫힘) → 다른 농가에도 소속된 구성원은 서버 403을 사유 문구로 안내 → 409 안내. 매 테스트 axe 위반 0(대화상자 열린 상태 포함), 가격·입금·손익 요청 0. 노출 보충 테스트 7역할: 버튼은 FARM_OWNER만, SYS_ADMIN(플랫폼)·ACCOUNT_MANAGER(탭 없음)·나머지 4역할(화면 차단)은 없음.
  - 케이스 ②의 "다른 농가에도 소속된 구성원은 비활성+사유"는 **구성원 목록 API가 다른 소속 정보를 주지 않아** 화면이 미리 알 수 없다 → 버튼은 활성으로 두고 서버 403 시 같은 내용을 사유로 안내(위 테스트가 검증). 필요하면 `GET /farm-businesses/{id}/members`에 플래그를 넣는 후속 ADR 후보.
**TC-FR-AUTH-02-02(AUTHROLE)**: 7역할 각각 목록 행의 역할·데이터 범위·권한 수, 상세의 범위 설명·권한 코드 표 행 수(= 시드 집합), 두 조회가 활성 농가(`farm_business_id=farm-1`)를 싣고 감, FIELD_WORKER에 금전 코드 0.
**TC-FR-AUTH-17-11**: SYS_ADMIN 분기에 승인 대기 큐 가시성·`GET /verifications?status=PENDING`·승인/반려 가능·사유 없는 반려 거부(요청 0), 그 외 역할은 큐 영역 없음·요청 없음.
**복원 8케이스**: `account_roles.spec.ts` 머리에 "복원본 선언"(복원본이며 원본 텍스트와 줄 단위 비교 불가, 각 케이스를 `test_cases.csv` 정의 기준으로 판단, WO-119 qa의 JUnit 확인 수치 인용).

## ④ 실백엔드 (QA-D-032)
- 낡은 탐침 교체: SYS_ADMIN(농가 소속 보유)이 **다른 농가 대표자**에게 발급하면 ADR-0171 #2에 따라 **발급 성공**(단언)하며, 대상은 일회용 `REP3`(SYS_ADMIN이 소속되지 않은 농가의 대표자)로 분리해 뒤 테스트가 쓰는 OWNER 비밀번호를 건드리지 않는다. 임시 비밀번호 1회 표시·복사 버튼 없음·그 비밀번호로 로그인하면 변경 화면으로 강제 이동을 단언.
- **하네스 변경 필요**: `account` 세션 시드에 `REP3` 사용자(대표자인 농가 1개, SYS_ADMIN 비소속)가 필요하다. QA 드라이버(`results/QA-WO-119-real-e2e-driver.py`)에는 아직 없다 — 이 WO는 그 파일의 사본(scratchpad)에 `REP3`만 추가해 실행했다. qa가 드라이버에 반영해야 `account_real.real.ts`가 재현된다(스펙 머리에 명시).
- 절차: 세션마다 임시 스키마 `test_<hex>` 생성 → 일회용 사용자(무작위 비밀번호, 프로세스 환경변수만) 시드 → 스텁 SMS uvicorn(8000, 대문자 `D:\`) → 해당 `*.real.ts` → 서버 종료 → 스키마 DROP. 내 7개 스키마(`test_86f062ae`·`37788f2f`·`9371fc60`·`217e9eba`·`838e68e0`·`2f2edaf1`·`10824408`)는 전부 DROP 출력 확인. 운영 public 접근·`.env` 값 기록 없음.
- 첫 실행에서 farm 세션 1건 실패: **내 테스트 오류**(템플릿 리터럴 정규식 이스케이프 `\(`가 `(`로 해석) — 수정 후 재실행 통과(재시도 아님, 원인 수정). 모의 temp_password 스펙은 이 결함이 없던 형태로 작성돼 통과.
- `python -m app.db.sweep`: **고아 2건**(`test_9071df52`, `test_8d86c46b`) — 내 세션 스키마가 아니다(위 7개는 모두 DROP). 병행 backend(WO-105b) 세션의 스키마로 보이며 병행 작업 보호를 위해 `--drop`하지 않았다. 병행 세션 종료 후 메인이 `--drop` 필요.

## ⑤ 명령과 결과
| 명령 | 결과 |
|---|---|
| `cd frontend && npm test` | 26 files, **254 passed**(`reports/junit-fe-unit.xml`; 신규 6) |
| `npm run typecheck`(`tsc` 앱·테스트) / `npm run build` | 오류 0 / 성공 |
| 기본 구성 전체 `npx playwright test`(포트 5174, 병렬) | **773 passed, 1 skipped, 0 failed**, 7.5분(`reports/junit-fe-e2e.xml`). skip = 기존 모바일 전용 44px. 로그의 `[WebServer] vite http proxy error ECONNREFUSED :8000`은 모의 모드에서 가짜가 없는 경로로 나간 요청의 잡음으로, 실패 아님 |
| 격리 포트 개별 실행(개발 중) | temp_password 18 passed, authrole 10 passed, menu+otp_provider 48 passed, account_roles `17-11` 14 passed |
| 실백엔드 6세션(`reports/wo111c/real-*.xml`) | account 5, global 8, master 6, invitation 8, farm 5, menu 8 = **40 passed** |
JUnit TC-ID: `TC-FR-MENU-01-15-E2E` 10건, `TC-FR-AUTH-27-07-E2E` 14건(7역할×PC·모바일), `TC-FR-AUTH-28-04-E2E` ②(2건 신규), `TC-FR-AUTH-02-02-E2E` AUTHROLE(2건 신규), 17-11 14건 모두 통과. 실패 0이라 원인 분류 대상 없음.

## ⑥ 설계 공백·가정 (자동 승인 요청)
1. 위 "그룹 7개" 문구 모호함 → qa가 케이스 문구에서 "시드 그룹 7(API 응답 기준), 권한으로 비게 된 그룹은 숨김" 식으로 한 줄 정정 권고.
2. 구성원 발급 버튼 대상 판정은 **역할**(FARM_OWNER·SYS_ADMIN 활성 보유자 비활성)로만 할 수 있고, "다른 농가에도 소속"은 서버 403으로만 알 수 있다(§③). `ACCOUNT_MANAGER`는 구성원 목록 자체가 없어 버튼도 없다(ADR-0172 #5 현행 유지).
3. 플랫폼 SYS_ADMIN에게는 구성원·역할 탭에 발급 버튼을 두지 않는다(SYS_ADMIN은 대표자 대상만 발급 가능, SCR-ACCOUNT-06).
4. 케이스 `TC-FR-AUTH-28-05`("임시 비밀번호 발급은 SYS_ADMIN 화면에서만")의 제목은 대표자 경로 추가로 낡았다 — 테스트는 그대로 통과(SCR-ACCOUNT-06 접근 차단 검증)하나 케이스 문구 정정은 qa 몫.
5. `test.slow()`를 7개 다역할 루프 테스트에 일괄 적용(분리하지 않은 이유: 루프 뒤에 같은 테스트의 후속 단언이 이어져 분리하면 단언 구성이 바뀜).

## ⑦ 하지 않은 것
커밋·푸시, 매트릭스·케이스·명세·DDL·DECISIONS 수정, 병행 backend(WO-105b)·PPM 경로 접근, 패키지 설치, 고아 스키마 `--drop`. 모바일 실기기·실제 클립보드 동작 점검은 하지 않음(클립보드 쓰기 0은 모의 주입으로만 확인).
