# RESULT-WO-111b — 앱 셸 전역 접근(ADR-0171 #3, ADR-0170 #3)

## ① 요약
**PASS (자기 보고, qa 독립 검증 전).** `/auth/me`의 `user.primary_role_code`·`global_permissions`를 읽어, 농가 소속이 없어도 전역 권한이 있는 SYS_ADMIN은 "소속 없음" 안내 대신 앱 셸(사이드바·홈)과 전역 화면(SCR-MENU-01, SCR-MASTER-01~05, SCR-AUTHROLE-01, SCR-ACCOUNT-06 등)을 쓴다. 농가 종속 화면은 여전히 활성 농가가 필요하다(ADR-0163): 전역 목록에 농가 종속 코드가 없으므로 `can()`이 자연히 거부하고, 이때 "농가를 선택해야 하는 화면입니다" 안내를 보인다. 일반 역할(`global_permissions` 빈 배열)과 `/auth/me` 실패(아무것도 허용 안 함, 재시도) 동작은 불변.
정직한 기록: 단위 테스트·구현을 같은 세션에서 먼저 구현 후 작성했다(구현 전 실패 실행 파일은 남기지 못했다 — 중단·재시작 중 소실). 검증은 구현 후 실행 결과로만 증거화한다.

## ② 변경 파일
공유 파일(최소 수정, 이 WO의 계약 변경에 필요한 것만; 임시 비밀번호 가드(`router.ts`)·세션 로직(`stores/auth.ts`)은 **미수정**)
- `frontend/src/shell/me.ts` — `primary_role_code`(없으면 null), `global_permissions`(없으면 [], 형식 오류는 예외) 파싱.
- `frontend/src/shell/access.ts` — `globalCodes`, `hasGlobalAccess`, `isPlatformAdmin`, `noAffiliation`, `canInActiveFarm()`; `can()` = 활성 농가 권한 ∪ 전역 권한.
- `frontend/src/shell/AppShell.vue` — 소속 없음 판정을 `access.noAffiliation`으로(전역 권한이 있으면 셸 유지).
- `frontend/src/shell/ForbiddenPage.vue` — 전역 권한만 있고 활성 농가가 없을 때 "농가를 선택해야 하는 화면입니다" 문구.
자기 경로
- `frontend/src/features/home/pages/HomePlaceholder.vue` — 농가 없는 SYS_ADMIN 안내문.
- 가드 정리(역할 힌트 → `access.isPlatformAdmin`): `features/account/guards.ts`(`requireSysAdmin`, `holdsAnywhere`: 전역 코드 또는 ADR-0171 #2에 따른 `ACCOUNT_PASSWORD_RESET`), `features/farm_business/routes.ts`, `features/invitation/routes.ts`(WO-117 SYS_ADMIN 감독 화면), `features/authrole/pages/RolePermissionPage.vue`, `features/farm_business/pages/AccountPage.vue`(WO-112 SYS_ADMIN 읽기 전용 진입), `features/farm_business/rules.ts`(`isPlatformAdmin` 역할 목록 힌트 제거).
- 문서: `frontend/README.md`(전역 접근 절).
테스트(신규·수정)
- 신규: `tests/frontend/unit/access_global.test.ts`(8), `tests/frontend/e2e/shell_global.spec.ts`(13 시나리오), `tests/frontend/e2e/menu/support/meContract.ts`(모든 `/auth/me` 가짜가 쓰는 두 필드).
- 수정: `fakeBackend.ts`·`fakeFarmBusiness.ts`·`fakeInvitation.ts`·`masterFake.ts`(`primary_role_code`·`global_permissions` 추가, 옵션 `platformAdmin`), `tests/frontend/unit/farm_business/rules.test.ts`(제거된 힌트 단언 삭제).
- 실백엔드: `tests/frontend/e2e/account/real/global_real.real.ts`(WO-112c·115와 공용).

## ③ 실행 명령과 결과
- `cd frontend && npm run typecheck` → 오류 0. `npx vitest run` → 25 files, **248 passed**(`reports/junit-fe-unit.xml`; 신규 `access_global` 8건 포함).
- `PW_PORT=5184 PW_OUTPUT_DIR=../test-results-wo111b PW_JUNIT_FILE=../reports/junit-fe-wo111b-e2e.xml npx playwright test e2e/shell_global.spec.ts --workers=3` → **26 passed**(13 × PC·모바일), axe serious·critical 0 단언 포함(`reports/junit-fe-wo111b-e2e.xml`는 이후 전체 실행이 덮어씀).
- 격리 포트 전체 스위트(`--workers=4`): **733 passed, 1 skipped(기존 모바일 전용 44px), 2 failed** — 실패 2건은 `TC-FR-MENU-01-15-E2E`(PC·모바일) 기존 건(WO-111 RESULT §5-2: SCR-MASTER-05가 SYS_ADMIN 전용이라 FARM_OWNER 사이드바가 26→25). 이번 변경과 무관(원인 분류: 케이스 정정 대기, qa).
- 기본 구성 `npx playwright test` 전체: 아래 §⑥.
- 실백엔드(임시 스키마 `test_<hex>` 생성 → 일회용 사용자 5명·농가 2개 시드(비밀번호는 프로세스 환경변수 `E2E_USERS_JSON`로만, 비기록) → uvicorn(DEV_SCHEMA 프로세스 환경변수, 대문자 `D:\` 경로) → `global_real.real.ts` **8 passed** → 서버 종료 → `devschema drop` → `python -m app.db.sweep` orphan 0): 소속 없는 SYS_ADMIN의 홈·전역 화면(메뉴 관리·사용자 계정·OTP 사업자) 진입과 `/fields` 거부("농가를 선택해야 하는 화면입니다"), 소속 있는 SYS_ADMIN, 일반 역할(MEMBER)의 OTP 사업자 화면 거부. 운영 public 접근 없음, `.env` 값 비기록. 임시 Playwright 구성(`playwright.tmp-real.config.ts`)은 실행 후 삭제.

## ④ 시나리오 ↔ 테스트
| 시나리오 | 단위 | 모의 E2E | 실백엔드 |
|---|---|---|---|
| 소속 없는 SYS_ADMIN: 전역 화면 허용·농가 화면 거부, 사이드바 = 전역 코드 화면만 | access_global | shell_global(홈·사이드바·전역 6화면 URL·거부 2경로) | 1·3 |
| 소속 있는 SYS_ADMIN(농가+전역 합집합) | access_global | shell_global | 3 |
| 일반 역할(빈 배열): 소속 없음 안내 유지, 전역 화면 거부 | access_global | shell_global(2) | 3(MEMBER) |
| `/auth/me` 실패: 전역 코드도 허용 안 함, 재시도 | access_global | shell_global(500 → 거부 → 재시도 성공) | — |
| 역할 행만 SYS_ADMIN(primary 아님) = 플랫폼 관리자 아님 | access_global | — | — |

## ⑤ 걸림돌·가정(PD-112c 참조)
1. SYS_ADMIN의 `ACCOUNT_PASSWORD_RESET`은 `global_permissions`에 없다(ADR-0163 집합 밖). ADR-0171 #2에 따라 서버가 소속과 무관하게 SYS_ADMIN 경로로 처리하므로 SCR-ACCOUNT-06은 `primary_role_code`로 허용 표시(서버가 판정).
2. SCR-ACCOUNT-01의 사이드바 항목은 `meta.permission = ACCOUNT_MANAGE`라 SYS_ADMIN에게 보이지 않는다(기존 TC-FR-AUTH-02-03 동작 유지, URL 직접 진입·SCR-AUTHROLE-01 링크로 진입). 목록·승인 대기는 소속 없이도 열린다.
3. WO-117 SYS_ADMIN 감독 화면: 이제 소속 없는 SYS_ADMIN도 URL로 닿지만 서버가 초대 조회를 403으로 막아 안내만 보인다(PD-106 #2 그대로).
4. 실백엔드로는 SCR-ACCOUNT-01의 SYS_ADMIN `GET /farm-businesses/{id}` 단건 조회를 호출하지 않는다(상세는 목록 행 사용, 변경 없음).
5. `NoMembershipNotice.vue`는 이 WO에서 미수정.

## ⑥ 기본 구성 전체 스위트(`npx playwright test`)
기본 구성 `cd frontend && npx playwright test`(포트 5174): **733 passed, 1 skipped(기존 모바일 44px), 2 failed(= 위 TC-FR-MENU-01-15-E2E PC·모바일, 기존 건·qa 정정 대기)**, 6.3분, `reports/junit-fe-e2e.xml`. 이번 변경으로 인한 새 실패 없음.

## ⑦ Evidence
커밋 없음(웨이브 종료 시 메인). 매트릭스 갱신은 qa. JUnit: `reports/junit-fe-unit.xml`, `reports/junit-fe-wo111b-e2e.xml`, `reports/junit-fe-wo111b-e2e-real.xml`.
