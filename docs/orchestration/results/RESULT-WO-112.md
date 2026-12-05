# RESULT-WO-112 — 영농경영계정·구성원·역할·자격검증·준비계정 전환 화면 (SCR-ACCOUNT-01)

## ① 요약
**조건부 PASS (자기 보고, qa 독립 검증 전).** SCR-ACCOUNT-01(좌 목록·우 상세 패널·탭)을 구현했다: 계정 목록(검색·필터)·등록(5종 유형)·정보 수정(사유·낙관적 잠금)·대표자 이양·준비계정 전환, 자격 검증 제출·마스킹 조회·승인/반려, 구성원·역할 부여/회수, **탭 확장 지점 `features/*/account-tabs.ts`**(WO-115용). 대상 FE 케이스 22건(SCREEN 11·ROLE 11) 전부 통과, skip 0. 백엔드 WO-104/105와 qa(WO-116) 통과 후 작업했으므로 모의(네트워크 경계 가짜)와 실백엔드(임시 스키마) 둘 다 실행했다.

**그러나 아래 설계 공백 때문에 화면이 완전하지 않다(§5 A, 정지·보고 해당)**: ① 계정의 구성원·역할 목록 API가 없어 역할 회수는 "이 화면에서 부여한 역할"만 가능, ② 검증 목록 API가 없어 대기 중인 비법인 자기신고를 시스템 관리자가 화면에서 찾을 수 없음(BMD-0016 수동 승인 UI 경로 막힘), ③ 역할 부여가 명세상 SCR-AUTHROLE-01 소속(WO-111 경로와 겹침). 케이스는 약화하지 않았고, 불가능한 부분은 아래에 명시했다.

## ② 변경 파일 (수정 가능 경로 밖 0건, 공유 파일 변경 0건)
- `frontend/src/features/farm_business/`: `routes.ts`, `types.ts`, `rules.ts`, `api.ts`, `accountTabs.ts`(확장 지점), `flash.ts`, `farmBusiness.css`, `README.md`(확장 지점 사용법 한 단락), `components/{CreateForm,InfoTab,VerificationTab,MembersTab,ReasonBox,SelectField}.vue`, `pages/{AccountPage,AccountCreatePage}.vue`
- `tests/frontend/unit/farm_business/`: `rules.test.ts`(23), `account_tabs.test.ts`(7), `api_parse.test.ts`(8)
- `tests/frontend/e2e/farm_business/`: `account_screens.spec.ts`(SCREEN 11), `account_roles.spec.ts`(ROLE), `support/{fakeFarmBusiness,helpers}.ts`, `real/account_real.real.ts`
- 기록: `docs/orchestration/wo/WO-112.md`(진행 로그), 이 파일, `reports/junit-fe-wo112-e2e.xml`·`junit-fe-wo112-e2e-real.xml`·`first-run-wo112-*.xml`
- 임시 구성(실백엔드용 Playwright 구성·시드 스크립트)은 저장소 밖(scratchpad). 공유 `playwright.config.ts`는 수정하지 않음.

## ③ 실행 명령과 결과
- **최초(구현 전) 실행**: `reports/first-run-wo112-fe-e2e-before-impl.xml` — E2E(PC) 94건 중 **82 실패**(라우트 없음; 통과 12건은 권한 없는 역할이 /forbidden으로 가는 기존 동작), `reports/first-run-wo112-fe-unit-before-impl.xml` — 단위 3파일 전부 import 실패(모듈 없음). 구현 코드는 테스트 작성 후에 썼다.
- 구현 후 최초 전체 실행에서 실패 1묶음(TC-FR-AUTH-02-03 7건)은 **테스트 오류**: 토큰이 메모리뿐이라 `page.goto`가 로그아웃시킴 → URL 직접 진입을 새 로그인(redirect)으로 바꿈. 구현 변경 없음.
- `cd frontend && npx vitest run farm_business` → 3 files, 38 passed(작성 직후 36, revoke·옵션 2건 추가). `npm test` → **22 files, 219 passed**. `npm run typecheck` → 오류 0. `npm run build` → 성공(`AccountPage` 청크 33 kB).
- E2E(PC 1280×800 + 모바일 390×844, 모의 API): `PW_PORT=5182 PW_OUTPUT_DIR=../test-results-wo112 PW_JUNIT_FILE=../reports/junit-fe-wo112-e2e.xml npx playwright test farm_business` → **188 passed, 0 failed, 0 skipped**(94건 × 2 프로젝트). axe(wcag2a/2aa/21a/21aa) serious·critical 0을 테스트마다 단언(PC·모바일). 판매단가·입금액·손익 요청 0건도 단언.
- 실백엔드: `python -m app.db.devschema create`(임시 스키마) → 일회용 사용자 5명·계정 3개 시드(env로만 전달, 값 비기록) → uvicorn(DEV_SCHEMA는 프로세스 환경변수) → `account_real.real.ts` **4 passed**(`reports/junit-fe-wo112-e2e-real.xml`) → uvicorn 종료 → 스키마 DROP 확인. 운영 public 접근 없음. 서버 로그로 POST 계정 생성 201·검증 제출 201·승인 200·역할 부여 201/중복 409/회수 200·전환 200을 확인. 실연동으로 확인된 것: 낙관적 잠금 스탬프(`updated_at`) 왕복, 마스킹만 표시, 조회 요청자 판정(대표 제출분을 회계담당자가 승인, 대표 본인은 승인 비활성), `/role-data-scopes` 응답, SYS_ADMIN 전역 목록.

## ④ TC 통과표 (모의 E2E, PC+모바일 각 1회; ROLE은 7역할 각각)
| TC | 유형 | 대상 | 결과 |
|---|---|---|---|
| AUTH-01-07 | SCREEN | 역할 부여·중복 안내·회수(사유)·대표자 회수 안내 — 구성원·역할 탭 | PASS (§5 A-3: 케이스 대상은 SCR-AUTHROLE-01) |
| AUTH-01-08 | ROLE | AUTH_ROLE_GRANT 보유자만 탭·부여 버튼(SYS_ADMIN 옵션 7, 소유자 6) | PASS |
| AUTH-02-02 | SCREEN | 목록은 데이터 범위로 필터(소속만 / 시스템관리자 전체 읽기 전용) | PASS (§5 D-1: 케이스 대상 화면 재지정 보류분) |
| AUTH-02-03 | ROLE | 사이드바 항목·URL 직접 진입 7역할 | PASS |
| AUTH-06-05 / 06-06 | SCREEN / ROLE | 정보 수정(사유·잠금·준비계정 안내) / ACCOUNT_MANAGE만, SYS_ADMIN 읽기 전용 | PASS |
| AUTH-07-08 / 07-09 | SCREEN / ROLE | 5종 유형·대표자·대표자 이양 / 등록 버튼, 이양은 현재 대표자만(그 외 사유와 함께 비활성) | PASS |
| AUTH-08-10 / 08-11 | SCREEN / ROLE | 검증 제출 후 마스킹만 표시 / ACCOUNT_VERIFY만 제출 | PASS |
| AUTH-09-06 / 09-07 | SCREEN / ROLE | 다중 계정·한 계정 두 역할은 역할별 행 / 본인 소속 계정만 | PASS |
| AUTH-10-10 / 10-11 | SCREEN / ROLE | 공동영농조직 법인/비법인 유형 구분 / 자기신고 옵션은 공동영농조직만 | PASS |
| AUTH-14-03 / 14-04 | SCREEN / ROLE | 마스킹 조회는 버튼으로만·조회 이력 안내 / ACCOUNT_VERIFY만 | PASS |
| AUTH-15-04 / 15-05 | SCREEN / ROLE | 전환(확정 단계, 되돌릴 수 없음 안내) / ACCOUNT_CONVERT만, 정식 계정은 사유와 함께 비활성 | PASS |
| AUTH-17-10 / 17-11 | SCREEN / ROLE | 자기신고 제출→대기, 승인·반려는 시스템관리자만 / 요청자 본인·자기신고 승인은 사유와 함께 비활성 | PASS (§5 A-2: SYS_ADMIN 승인 경로 미검증) |
| AUTH-23-04 / 23-05 | SCREEN / ROLE | 소속 없는 사용자의 최초 계정(FARM_OWNER 자동, 권한 재조회) / CONSULTANT 진입 차단 | PASS |
실패 TC 0. 단위(TC 미주장): rules 23, account_tabs 7(확장 지점), api_parse 8.

## ⑤ 설계 공백·불일치(가정 포함) — 메인이 PENDING_DECISIONS에 올릴 것
### A. 정지·보고 해당(백엔드/설계 보강이 필요)
1. **구성원·역할 목록 API 없음**(WO-114 RESULT F와 같은 공백). 화면은 ① 대상 사용자를 `app_user_id`(UUID) 직접 입력, ② 역할 회수는 이 화면에서 부여한 역할 행(`user_farm_role_id`)만, ③ "내 소속 역할"은 `/auth/me`의 본인 행(역할별 행). 이미 있는 구성원의 역할을 회수할 수 없다. 요청: `GET /farm-businesses/{id}/members` → `[{app_user_id, user_id, username, roles:[{user_farm_role_id, role_code, granted_at, revoked_at}]}]`(ACCOUNT_MANAGE 또는 AUTH_ROLE_GRANT). 이것이 생기면 대표자 이양의 "활성 FARM_OWNER 중 선택"(현재 로그인 ID 입력)과 역할 부여 대상 선택도 목록 선택으로 바뀐다.
2. **검증 목록 API 없음**. 화면은 `GET /users/{내 app_user_id}/external-id`(ACCOUNT_VERIFY, 응답이 대상 사용자 소속 계정 전체의 검증 행)를 "검증 내역 조회" 버튼(조회 기록 안내 포함)에만 쓴다. **시스템 관리자는 ACCOUNT_VERIFY 시드가 없어 대기 중인 비법인 자기신고를 조회할 수 없다** → BMD-0016의 "시스템 관리자 수동 승인"을 화면에서 수행할 방법이 없다(승인 버튼 로직 `decideState`는 구현·단위 검증, 목록이 없어 E2E 불가). 요청: `GET /farm-businesses/{id}/verifications`(요청자·요청일시 포함) 또는 `GET /verifications?status=PENDING`, ACCOUNT_VERIFY 보유자 + 플랫폼 SYS_ADMIN.
3. **역할 부여/회수가 명세상 SCR-AUTHROLE-01**(WO-111 `features/authrole` 소유, 현재 읽기 중심). WO 본문 3단계가 이 WO에 역할 UI를 요구하므로 `features/farm_business/components/MembersTab.vue`("구성원·역할" 탭, AUTH_ROLE_GRANT 보유 시에만 노출)로 구현하고 화면 라우트는 만들지 않았다. TC-AUTH-01-07/08은 이 탭에서 검증했다. 조정안: WO-111 완료 후 authrole 화면이 `MembersTab`을 가져다 쓰거나 이 탭을 옮긴다(메인 결정).
4. **SYS_ADMIN 진입**: ACCOUNT_MANAGE 시드가 없어 Sidebar 항목이 보이지 않는다. 라우트 가드가 `/auth/me`에 SYS_ADMIN 역할이 있으면 URL 직접 진입을 허용(UI 힌트, 서버가 `primary_role_code`로 판정). `/auth/me`에 `primary_role_code`가 없어 힌트가 "어느 계정에든 SYS_ADMIN 역할 보유"다. 또 SYS_ADMIN은 `GET /farm-businesses/{id}`가 소속 없으면 403이라 상세는 목록 행으로만 채우고 **읽기 전용**으로 둔다. 소속이 하나도 없는 SYS_ADMIN은 셸이 "소속 없음"만 보여 화면에 못 들어온다. 요청: `/auth/me.user.primary_role_code`, SYS_ADMIN×ACCOUNT_MANAGE(조회) 시드 또는 nav_menu 행 `permission_code` 조정.
5. **공유 파일 변경 요청(셸, 동결)**: `shell/NoMembershipNotice.vue`에 "신규 영농경영계정 등록" 링크(`/account/farm-businesses/new`)가 필요하다(명세 진입점 "소속 없음 안내 화면"). 이 WO는 소속 없는 사용자용 등록 폼을 **셸 밖 별도 라우트**(`/account/farm-businesses/new`, 가드: 소속 없음 또는 ACCOUNT_CREATE)로 만들어 두었다. git status상 `NoMembershipNotice.vue`는 다른 WO가 수정 중이므로 조정 필요.

### B. 구현 가정(보수적 기본값, 외부 동작에 영향)
1. 사이드바 연결은 nav_menu 시드 행 `SCR-ACCOUNT`(계정/권한 관리)의 `screenPrefix`를 이 화면이 가진다(기준정보 화면군처럼 그룹 대표 화면). 초대(`SCR-ACCOUNT-03`)·사용자 계정(`-06`)은 별도 행.
2. 역할 부여 요청에 `data_scope_code`를 시드 범위가 하나일 때만 보낸다(API 변경 이력은 필수, 엔드포인트 표·백엔드는 선택). 화면에 "데이터 범위: ALL_FARM"을 표시(`GET /role-data-scopes`, 실패해도 부여는 동작).
3. 전환: 서버에 "검증 승인" 선행 조건이 없다. 화면은 막지 않고 검증 미승인 시 "농업경영체 등록 완료를 확인" 안내만 표시, 본문은 `business_type`만(정식 4종, 필수), 사유 생략(선택). 전환은 "전환 확정" 한 단계 더 거친다.
4. 검증 유형은 백엔드 최소 규칙과 같게: 공동영농조직 = 법인등록번호/자기신고, 그 외 4종(자기신고 없음). 자기신고도 `external_id_value`(4~30자)를 서버가 요구하므로 "외부식별번호" 입력을 유지(서버는 저장하지 않음, WO-105 §5-4).
5. 대표자 이양은 `PATCH {representative_user_id, reason, expected_updated_at}`(화면 Action 표). API 변경 이력의 `POST …/owner-transfer`(이전 대표 역할 유지 선택)는 백엔드 미구현이라 쓰지 않았다.
6. 정보 수정 가능한 필드는 명세 필드표의 영농경영체명만(유형 변경은 전환, 위치·노동시간은 명세 화면 필드에 없음). 모든 PATCH에 사유(백엔드 필수)와 `expected_updated_at`(낙관적 잠금, 409 `CONCURRENT_UPDATE`는 "다시 불러온 뒤 시도" 안내)를 보낸다.
7. 등록 폼 진입: ACCOUNT_CREATE 보유(= READ_ONLY CONSULTANT 제외) 또는 소속 없음. 등록 성공 후 `/auth/me`를 다시 읽고(`access.reload`) 새 계정을 활성 계정으로 설정, 안내 문구는 일회성(flash)으로 계정 화면에 전달.
8. 권한은 **선택한 계정 기준**으로 `/auth/me`에서 읽는다(여러 계정에 서로 다른 역할이 있을 때 활성 농장 전환과 무관하게 선택 계정의 권한).
9. 임시 비밀번호(FR-AUTH-28)는 지시서대로 WO-111 담당이라 구현하지 않았다. STATE 메모의 "WO-112의 임시비번 UI 조건"은 구성원 목록 API가 없어 이 화면에 대상 행이 없다는 점과 함께 메인이 정리 필요.
10. 이 화면은 PC 전용(명세 "모바일 화면 없음")이다. 테스트는 모바일 390×844에서도 깨지지 않음·axe 0만 확인(표는 카드형으로 접힘, 터치 목표 44px).

### C. 케이스↔명세 충돌
- 없음(코드·케이스를 맞추려 변경한 곳 없음). 단 D-1의 재지정 보류분은 아래.

### D. 케이스 재지정 요청(qa)
1. **TC-AUTH-02-02/02-03**: `Spec_Ref`가 여전히 SCR-ACCOUNT-01·**02(폐지)**·**03(초대, WO-117)**. 이 화면에서는 "데이터 범위 필터(소속만/전역 읽기 전용)"와 "사이드바·URL 접근 제어"로 검증했다. SCR-ACCOUNT-01 단독으로 재지정 요청.
2. **TC-AUTH-01-07**: 대상이 SCR-AUTHROLE-01(§5 A-3). 검증은 SCR-ACCOUNT-01의 구성원·역할 탭에서 수행.

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- 공유 파일 변경 0건. 요청은 §5 A-4·A-5(`/auth/me` 필드, SYS_ADMIN 시드/메뉴 행, `NoMembershipNotice` 링크)와 백엔드 §5 A-1·A-2(목록 2종).
- **탭 확장 지점 사용법(WO-115용)**: `src/features/<name>/account-tabs.ts`에서 `export default { key: 'consent', label: '데이터 이용 동의', permission: 'CONSENT_VIEW', component: ConsentTab } satisfies AccountTab`(배열 가능, 이름 있는 export `accountTabs`도 가능). `import type { AccountTab } from '@/features/farm_business/accountTabs'`. 컴포넌트는 prop `farm`(선택된 계정, API 필드명)을 받는다. `loader: () => import(...)`로 지연 로드 가능. `permission`은 **선택한 계정**에서 보유 여부를 `/auth/me`로 판정(생략 시 모두에게 노출). 키는 유일하고 `info`·`verification`·`members` 금지, `order`가 경로순보다 먼저. 잘못된 export는 시작 시 예외. 자동 수집은 `collectAccountTabs()`(`import.meta.glob('../*/account-tabs.ts')`). 설명은 `frontend/src/features/farm_business/README.md`와 `accountTabs.ts` 머리 주석, 단위 테스트 `account_tabs.test.ts`. WO-115는 `farm_business/` 안을 건드리지 않아도 된다.
- 기본 구성 E2E 보고서(`reports/junit-fe-e2e.xml`)는 갱신하지 않았다(격리 변수 사용). 메인이 전체 재실행 필요.

## ⑦ Evidence
커밋 없음(웨이브 종료 시 메인). 매트릭스 상태 갱신은 qa. JUnit: `reports/junit-fe-wo112-e2e.xml`(188/0/0), `reports/junit-fe-wo112-e2e-real.xml`(4/0/0), 단위는 `reports/junit-fe-unit.xml`(전체 219 통과, 공유 파일이라 마지막 실행이 덮어쓴다).

## ⑧ 남은 일
qa 독립 검증, §5 A 1~5 결정(구성원·검증 목록 API가 생기면 회수·SYS_ADMIN 승인 UI를 목록 기반으로 보강하고 E2E 추가), D 재지정, WO-115(확장 지점 사용), W3에서 준비 계정 운영 기능 차단 안내(`require_operational_account` 403 메시지) 연결.
