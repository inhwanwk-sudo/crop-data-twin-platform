# RESULT-WO-117 — 사용자 초대 발송·수락 화면 (SCR-ACCOUNT-03 / SCR-ACCOUNT-04, PC·모바일; FR-AUTH-11·24)

## ① 요약: PASS (자기 보고, qa 독립 검증 전)
- FE 케이스 4건(TC-FR-AUTH-11-08·11-09·24-05·24-06) 모두 통과, skip 0. 모의 모드 E2E 46건(PC 1280×800 23 + 모바일 390×844 23) 통과, 단위 19건 통과, 실백엔드 E2E 8건 통과(임시 스키마, 종료 후 DROP).
- 화면 근거는 화면설계 명세서 Core v1.33(SCR-ACCOUNT-03·04)과 API 명세 Core v1.26 §14. 와이어프레임 export 없음(PD-20).
- 수정 가능 경로 밖 변경 0건(shell·api·router 미수정). 설치·커밋·푸시·git 되돌리기 0건, 운영 `farm_db` public 접근 0건, `.env` 값 비기록. DDL·명세·matrix·test_cases·DECISIONS 수정 0건, 매트릭스 상태 갱신 0건.
- 같은 시점의 전체 `npx playwright test`는 371 passed / 14 failed / 1 skipped: 실패 14건은 전부 `tests/frontend/e2e/account/signup.spec.ts`(WO-111이 테스트를 먼저 올려 두고 구현 중인 SCR-ACCOUNT-05, 이 WO 소관 아님). 전체 `npm test`/`typecheck`의 실패·오류도 WO-111·112의 `tests/frontend/unit/account`·`farm_business`(구현 미완)뿐이며 `invitation` 관련 오류는 0건.

## ② 변경 파일 (수정 가능 경로 밖 0건)
- 신규 `frontend/src/features/invitation/`: `routes.ts`, `api.ts`, `types.ts`, `rules.ts`, `errors.ts`, `invitation.css`, `pages/InvitationManagePage.vue`(SCR-ACCOUNT-03), `pages/InvitationRespondPage.vue`(SCR-ACCOUNT-04 수락·거절), `pages/InvitationSupervisePage.vue`(SCR-ACCOUNT-04 PC 감독), `components/ReasonBox.vue`, `components/SelectField.vue`
- 신규 `tests/frontend/e2e/invitation/invitation_screen.spec.ts`, `support/fakeInvitation.ts`, `real/invitation_real.real.ts`
- 신규 `tests/frontend/unit/invitation/rules.test.ts`
- 문서: 이 RESULT, `docs/orchestration/PENDING_DECISIONS.md`에 PD-117 추가(덧붙임만), `wo/WO-117.md` 진행 로그
- 산출물: `reports/junit-fe-e2e-invitation.xml`, `reports/junit-fe-e2e-invitation-real.xml`, 최초 실패 실행 `reports/first-run-fe-invitation-before-impl-{unit,e2e}.xml`
- 임시 파일(Playwright·Vite 임시 구성 3개, 드라이버 스크립트)은 실행 후 삭제하거나 저장소 밖(scratchpad)에 두었다.

라우트(자동 등록, `router.ts` 미수정):
| 경로 | 화면 | 위치 | 가드 |
|---|---|---|---|
| `/account/invitations` | SCR-ACCOUNT-03 사용자 초대 관리 | 앱 셸 안 | `ACCOUNT_INVITE`(`meta.screenPrefix='SCR-ACCOUNT-03'`) |
| `/account/invitations/supervision` | SCR-ACCOUNT-04 PC: SYS_ADMIN 초대 현황 감독(읽기 전용) | 앱 셸 안 | SYS_ADMIN 역할(권한 코드 없음) |
| `/invitations/:invitationId` | SCR-ACCOUNT-04 수락·거절(PC·모바일 겸용, 별도 `-M` 파일 없음) | **쉘 밖 단독 카드** | 로그인만(미로그인 → 로그인 후 같은 링크로 복귀) |

## ③ 실행 명령과 실제 출력
테스트-우선: 테스트(`invitation_screen.spec.ts`·`fakeInvitation.ts`·`rules.test.ts`)를 구현 전에 작성하고 실패 실행을 저장했다.
- 구현 전 단위: `npx vitest run tests/frontend/unit/invitation` → 1 failed(모듈 없음), `reports/first-run-fe-invitation-before-impl-unit.xml`.
- 구현 전 E2E: 임시 Playwright 구성(포트 5181, 다른 에이전트의 5174와 충돌 방지)으로 실행 → 46건 전부 실패(5 failure + 41 error), `reports/first-run-fe-invitation-before-impl-e2e.xml`.
- 구현 후 첫 E2E 실행: 44 passed / 2 failed(테스트의 locator가 안내문·도움말 두 곳과 일치하는 strict 위반, 테스트 쪽 선택자만 구체화, 케이스 의미 불변) → 이후 **46 passed**(PC 23 + 모바일 23, 29.5 s, `reports/junit-fe-e2e-invitation.xml`).
- 단위: `npx vitest run tests/frontend/unit/invitation` → **19 passed**. 전체 `npm test`: 162 passed(실패 5개 파일은 WO-111/112의 구현 전 테스트, `reports/junit-fe-unit.xml` 공용 파일). `npm run typecheck`: 내 파일 오류 0(WO-111/112 구현 전 파일 오류만 남음; 내 작업 직후 첫 실행은 오류 0). `npm run build`: 성공.
- 실백엔드(임시 스키마 `test_<hex>` 생성 → uvicorn 127.0.0.1:8011 → 일회용 사용자 7명(휴대폰 인증 완료 번호 포함) → 임시 Vite 구성(프록시 8011) + Playwright → 종료 후 DROP 확인, 비밀 비기록, `D:\` 대문자 경로): **8 passed**(10.3 s, `reports/junit-fe-e2e-invitation-real.xml`).
  1. FARM_OWNER가 5종 역할 선택지 확인, 3건 발송(마스킹 번호, 링크 표시), 같은 번호 중복 시 409 필드 오류.
  2. FARM_OWNER 초대 취소: 사유 비면 전송 없음, 사유와 함께 CANCELLED, 이후 버튼 비활성.
  3. ACCOUNT_MANAGER: 선택지 FIELD_WORKER·CONSULTANT만, 소유자 초대는 비활성+사유.
  4. 다른 인증 번호의 사용자가 링크 수락 → 403 안내, 초대는 대기 유지.
  5. 초대받은 본인 수락 → `/auth/me` 재조회로 새 소속·역할이 즉시 반영(수락 전에는 "소속된 농가가 없습니다"), 재수락은 "이미 수락한 초대입니다".
  6. 본인이 사유를 적어 거절 → 소속 미생성.
  7. 회수된 초대는 수락 시 "발송자가 초대를 취소했습니다", 발송자 목록에 수락·거절·초대 취소가 모두 표시.
  8. SYS_ADMIN 감독 화면: 실서버가 403 → 화면이 "조회할 권한이 없습니다" 안내(PD-106 #2 재확인).
- 접근성: axe(wcag2a/2aa/21a/21aa) serious·critical 위반 0 — PC·모바일: 목록+작성 양식, 취소 사유 양식, 수락 카드, 만료 오류 카드, SYS_ADMIN 감독 화면(PC·모바일 모두 실행), 실백엔드 목록·수락 카드.

## ④ 완료 조건별 결과 · TC 통과표
| 완료 조건 | 결과 |
|---|---|
| 대상 FR의 FE 케이스 전부 통과(skip 0) | PASS |
| 모바일 뷰포트 케이스 통과 | PASS(모든 E2E를 PC·모바일 두 프로젝트로 실행, 수락 카드 버튼 높이 ≥ 44px, 가로 넘침 없음 확인) |
| 빌드·axe | PASS |
| FIELD_WORKER 금액 비노출 | PASS(초대 화면 진입 차단, 판매·정산·손익·단가 계열 요청 0건 단언) |
| SCR-ACCOUNT-04-M 별도 구현 | 하지 않음(PD-10), 케이스도 요구하지 않음 |

| TC | 유형 | 결과 | 증명하는 테스트(모의 E2E, PC+모바일) |
|---|---|---|---|
| TC-FR-AUTH-11-08(E2E) | SCREEN | PASS | 사이드바 진입 → 빈 상태 → 초대 생성(2단계 UX: 생성은 API 없음) → 형식 오류는 요청 없음 → 초대 보내기 → 목록·링크 → 중복 409 → 초대받는 사람이 링크로 수락 → `/auth/me` 재조회 → 홈에 새 농가. 상태 표시(대기·수락·거절·만료=6일 지연 판정·초대 취소), 표준 오류(500·403 상한·네트워크), 거절(사유 선택), 만료·취소·이미 수락·이미 거절·본인 아님 403·없음 404 안내, 네트워크 단절 후 재시도, 미로그인 링크 → 로그인 복귀, SYS_ADMIN 감독(필터·읽기 전용·403 안내). 9건 |
| TC-FR-AUTH-11-09(E2E) | ROLE | PASS | FARM_MANAGER·FIELD_WORKER·SALES_MANAGER·CONSULTANT·SYS_ADMIN: 메뉴 비노출·직접 URL 차단·초대 API 요청 0·금액 요청 0. FARM_OWNER 5종 / ACCOUNT_MANAGER 2종 선택지, 서버 상한 403 안내, 감독 화면은 SYS_ADMIN만, 수락 화면은 로그인한 누구나 열되 처리는 본인만. 10건 |
| TC-FR-AUTH-24-05(E2E) | SCREEN | PASS | 대기 초대를 사유와 함께 취소(사유 비면 전송 없음, 본문 `{reason}`, 상태 반영, 이후 비활성), 서버 오류 메시지 표시, 수락·만료 초대는 비활성+사유, axe. 2건 |
| TC-FR-AUTH-24-06(E2E) | ROLE | PASS | 발송자가 아니면 비활성+사유("초대를 보낸 사용자만…"), 발송자 본인 활성, 초대 권한 없는 5개 역할은 진입 불가, 감독 화면에 취소 버튼 없음. 2건 |

## ⑤ 설계 공백·불일치(가정 포함) — 상세는 `PENDING_DECISIONS.md` PD-117
케이스 ↔ 명세 충돌은 **없음**(재지정된 4건이 SCR-ACCOUNT-03·04, 수락·거절·회수 흐름과 일치). 정지 조건(SCR-ACCOUNT-04-M 전용 동작 요구) 해당 없음.
1. **수락 진입점**: 받은 초대 목록·`GET /invitations/{id}`가 없다(PD-106 #3). 수락은 초대 링크 `/invitations/:id`로만 진입하며, 발송자의 상세 패널에 "초대 링크"를 표시해 전달하게 했다(명세에 없는 표시 항목 — 최소 가정). 수락 전에는 계정명·역할을 보여줄 수 없어 카드는 일반 안내이고 수락 응답 후에 알려준다.
2. **수락 화면은 쉘 밖**: 초대받는 사람은 소속이 없고 쉘은 소속 없음이면 "소속된 농가가 없습니다"만 표시한다. 명세(헤더 없음·중앙 카드)와도 맞다. WO 본문의 "앱 셸 안"에서 이 한 라우트만 벗어난다.
3. **사이드바 진입점 없음**: `nav_menu` 시드에 SCR-ACCOUNT-03 행이 없다("관리 > 사용자·권한 > 초대"). 화면은 `screenPrefix`만 선언했으므로 메뉴 관리에서 행을 추가하면 나온다(E2E는 가짜 메뉴 트리에 행을 넣어 검증). SYS_ADMIN 감독 화면은 역할 게이트라 `permission_code`가 없어 전 역할에 노출될 위험이 있어 `screenPrefix`를 일부러 달지 않았다.
4. **SYS_ADMIN 감독 화면은 모의 모드로만 동작**: 서버는 SYS_ADMIN의 초대 조회를 403으로 막는다(PD-106 #2; 실백엔드 확인). 화면은 계정별 조회 결과를 합치고, 전부 403이면 안내를 보이며, 일부만 실패하면 건수를 알린다. 또 소속 없는 SYS_ADMIN은 쉘이 소속 없음 화면만 보여 이 화면에 닿지 못한다(쉘 동결).
5. **초대 취소 버튼**: 명세 "대기 상태만"에 맞춰 PENDING만 활성(서버는 EXPIRED도 허용), 발송자가 아니면 비활성+사유(서버 규칙 반영). 사유 필수(명세 0.0.10·케이스 24-03).
6. **PASSWORD_CHANGE_REQUIRED(403)**: 발송·목록·취소·수락·거절에서 `/auth/password/change`로 이동시키는 연결만 구현(WO-111이 화면을 올리는 중 — 작업 트리에 `PasswordChangePage.vue`가 보임, 연결은 라우트가 생기면 그대로 동작). 라우트 이동 자체는 단위로 코드 매핑만 검증했고 E2E는 WO-111 완료 후 qa/통합 확인이 필요하다.
7. 역할 한글 표시명(농장주·농장관리자·현장작업자·판매담당자·회계담당자·컨설턴트·시스템관리자)은 명세에 없어 잠정. 휴대폰번호 입력은 010-XXXX-XXXX(하이픈 선택), 목록·상세에는 서버가 내려준 마스킹 번호만 표시하고 전체 번호는 화면·로그에 없다.
8. 수락 응답 후 `access.reload()`로 `/auth/me`를 다시 읽고 활성 농가를 새 농가로 바꾼다(`setActiveFarm`). 재조회가 실패하면 경고 배너와 홈 이동 안내를 보인다.

## ⑥ 공유 파일 변경 요청 · 다음 WO 메모
- 요청(동결 파일, 변경하지 않음): `frontend/src/shell/NoMembershipNotice.vue` — 현재 문구는 "초대 안내에 따라 수락"만 말하고 링크할 곳이 없다. 받은 초대 조회 API가 정해지면 SCR-ACCOUNT-05 이동 흐름("초대 대기 목록")의 링크를 추가.
- 메인 세션/설계: nav_menu 시드 행(SCR-ACCOUNT-03, `permission_code='ACCOUNT_INVITE'`), 받은 초대 조회 API, SYS_ADMIN 전체 초대 조회 엔드포인트와 쉘의 소속 없는 SYS_ADMIN 처리 결정.
- 병렬 WO와의 충돌: WO-112의 `features/*/account-tabs.ts` 확장 지점은 사용하지 않았다(독립 라우트). `routes.ts`의 `withShell` 부모(`/_shell`)는 다른 기능과 동일 로더를 공유.
- 환경 메모: 병렬 에이전트와 포트 충돌을 피하려고 Playwright 임시 구성을 별도 포트(5181/5183)로 썼고 모두 삭제했다. `reports/junit-fe-unit.xml`은 공용 파일이라 마지막 실행이 덮어쓴다(내 19건의 단독 JUnit은 vitest 구성이 고정이라 만들지 못함 — 단위는 TC 비바인딩이라 매트릭스 증거가 아님).
- qa 요청: E2E 46건·단위 19건·실백엔드 8건 독립 재실행(실백엔드 절차는 `frontend/README.md` + `ops/dev/README.md`, 이 WO의 임시 구성은 `playwright.real.config.ts`를 복제해 `testMatch: '**/*.real.ts'`, `testDir: ../tests/frontend/e2e/invitation/real`, Vite 프록시 대상을 별도 포트로 바꾼 것).

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션. JUnit: `reports/junit-fe-e2e-invitation.xml`(46 passed), `reports/junit-fe-e2e-invitation-real.xml`(8 passed), 최초 실패 `reports/first-run-fe-invitation-before-impl-{unit,e2e}.xml`.

## ⑧ 남은 일
받은 초대 조회 API·알림 연결, nav_menu 행 시드, SYS_ADMIN 전체 조회 확정(감독 화면 실연동), WO-111 완료 후 비밀번호 변경 유도 통합 확인, qa 독립 검증과 매트릭스 반영.
