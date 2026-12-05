# RESULT-WO-112c — SCR-ACCOUNT-01 목록 연동(ADR-0170, 백엔드 WO-112b)

## ① 요약
**PASS (자기 보고, qa 독립 검증 전).** WO-112의 우회(구성원 목록 없음 → "이 화면에서 처리한 역할", 검증 목록 없음 → `GET /users/{me}/external-id`)를 제거하고 세 목록 API에 연동했다.
- 구성원·역할 탭: `GET /farm-businesses/{id}/members` 실제 목록(역할 행마다 한 줄, 전화번호는 서버가 마스킹), 회수는 목록의 `user_farm_role_id`로, 역할 부여 대상은 활동 중 구성원 선택(UUID 직접 입력 제거), 쓰기마다 목록 재조회.
- 자격 검증 탭: `GET /farm-businesses/{id}/verifications`를 탭을 열 때 불러와 마스킹 값·요청자·처리자를 표시(식별정보 원문 없음). "검증 내역 조회" 버튼·`external-id` 호출 제거. 요청자 본인 승인 불가는 목록의 `requested_by`로 판정.
- 승인 대기(시스템 관리자): `GET /verifications?status=PENDING`(SELF_DECLARATION만) 목록 + 승인·반려(반려 사유 필수, 요청자 본인은 비활성+사유, 서버 거부 메시지 표시). SCR-ACCOUNT-01의 계정 목록 위 섹션.
- ACCOUNT_MANAGER: 서버상 구성원 목록 권한이 `AUTH_ROLE_GRANT`(FARM_OWNER·SYS_ADMIN)라 탭 없이 계정 정보 탭에 안내만(설계 공백은 PENDING_DECISIONS PD-112c #1).
- 소속 없는 SYS_ADMIN: 어느 계정이든 구성원을 읽기 전용으로 조회(부여 폼 숨김, 회수 비활성+사유).
정직한 기록: 구현을 먼저 하고 단위·모의 E2E를 이어 작성했다(구현 전 실패 실행 파일 없음 — 중단·재시작 중 소실). 정의된 FE 케이스는 약화하지 않았다(아래 §⑤ 변경 사유 기록).

## ② 변경 파일
- `frontend/src/features/farm_business/`: `types.ts`(`Member`·`VerificationItem` + 파서), `api.ts`(`listMembers`·`listVerifications`·`listPendingVerifications`, `lookupExternalIds` 제거), `rules.ts`(`memberStatusLabel`), `components/MembersTab.vue`(재작성), `components/VerificationTab.vue`(목록 연동), `components/PendingQueue.vue`(신규), `components/InfoTab.vue`(AM 안내 prop), `pages/AccountPage.vue`(큐 섹션·전역 코드 판정·읽기 전용 전달), `README.md`.
- 테스트(신규): `tests/frontend/e2e/farm_business/account_lists.spec.ts`(14 시나리오), `tests/frontend/e2e/account/real/global_real.real.ts`(8, WO-111b·115 공용). 단위: `tests/frontend/unit/farm_business/api_parse.test.ts`(+5).
- 테스트(수정): `farm_business/support/fakeFarmBusiness.ts`(구성원·검증 목록·전역 큐 엔드포인트, 역할 행 = 구성원 목록과 연동), `account_screens.spec.ts`(TC-FR-AUTH-01-07·14-03 재작성), `account_roles.spec.ts`(TC-FR-AUTH-14-04·17-11·08-11 등 새 UI), `farm_business/real/account_real.real.ts`(새 UI로 갱신, **이번에 재실행하지 않음** — 별도 시드 필요).

## ③ 실행 명령과 결과
- `npm run typecheck` 오류 0, `npx vitest run` **248 passed**, `npm run build` 성공.
- `PW_PORT=5184 PW_OUTPUT_DIR=../test-results-wo111b PW_JUNIT_FILE=../reports/junit-fe-wo112c-e2e.xml npx playwright test e2e/farm_business --workers=3` → **216 passed, 0 failed**(WO-112의 188 + 신규 28; PC 1280×800 + 모바일 390×844, axe serious·critical 0 단언).
- 실백엔드(임시 스키마 → 시드 → uvicorn → 종료 → DROP → orphan 0; 비밀번호 환경변수만): `global_real.real.ts` **8 passed**(`reports/junit-fe-wo111b-e2e-real.xml`) — 구성원 목록(마스킹 전화·여러 역할 행), 구성원 선택 후 역할 부여·중복 409 안내·`user_farm_role_id`로 회수(사유 필수)·대표자 FARM_OWNER 회수 거부 안내, OWNER의 자기신고 제출 → 목록에 대기·승인 비활성·식별번호 미표시, SYS_ADMIN 승인 대기 목록에서 승인(목록 비워짐), ACCOUNT_MANAGER는 검증 목록은 보이고 구성원 탭 없음+안내, 소속 없는 SYS_ADMIN의 읽기 전용 구성원 조회. **WO-115 동의 탭 실백엔드 1회**: 사유 필수 확인 → 익명통계 동의 부여 → 철회 → 이력 2행(최신순, 부여 행 불변, 수정·삭제 버튼 없음) 통과.
- 기본 구성 전체 스위트: §⑥.

## ④ 시나리오 ↔ 테스트
| 시나리오 | 모의 E2E | 실백엔드 |
|---|---|---|
| 구성원 목록·역할 행별 표시·마스킹 전화 | TC-FR-AUTH-01-07, account_lists(초대 구성원 비선택·역할 없는 구성원) | ✓ |
| 부여(선택)·중복 안내·회수(사유)·대표자 회수 거부 안내 | TC-FR-AUTH-01-07 | ✓ |
| 목록 실패·재시도, 다른 곳에서 회수된 역할 | account_lists | — |
| ACCOUNT_MANAGER 안내(탭·요청 없음) | account_lists, TC-FR-AUTH-01-08 | ✓ |
| 소속 없는 SYS_ADMIN 읽기 전용 | account_lists | ✓ |
| 검증 목록(마스킹·요청자), 요청자 본인 승인 불가, 처리 후 재조회 | TC-FR-AUTH-14-03·14-04·17-11·08-10, account_lists | ✓ |
| SYS_ADMIN 승인 대기: 승인·반려(사유 필수)·본인 요청 비활성·서버 403·빈 큐·실패 재시도·타 역할 큐 없음 | account_lists(7) | ✓(승인) |

## ⑤ 정의 케이스 영향·가정
- TC-FR-AUTH-01-07(SCREEN)·14-03(SCREEN)·14-04(ROLE)·17-10/17-11·08-11·09-07·10-11 등 기존 케이스의 **화면 흐름이 새 계약에 맞게 바뀌었다**: 대상 사용자 UUID 입력 → 구성원 선택, "검증 내역 조회" 버튼 → 목록 자동 조회. 검증 의도(역할 부여·회수·중복·사유 필수, 마스킹만 표시, ACCOUNT_VERIFY 보유자만 목록 열람)는 유지·강화했고 약화한 단언은 없다. 단 TC-FR-AUTH-14-03/14-04의 "조회 이력 안내" 문구는 UI에서 사라졌다(목록 API는 조회 감사를 남기지 않음, WO-112b §④; 원문 조회 `external-id`는 더 이상 화면에서 호출하지 않음) — 케이스 문구 정정은 qa(PD-112c #5).
- **사고 기록**: 작업 중 `account_roles.spec.ts`의 일부 케이스(08-11 후반·09-07·10-11 ×2·14-04·15-05 ×2·17-11)를 편집 스크립트 오류로 한때 지웠다가 junit 이름·화면 코드·첫 실행 출력으로 복원·재작성했다. 케이스 수는 복원 확인(farm_business 스위트 188 → 216 = 신규 28), 단 08-11·09-07·10-11 본문의 세부 단언은 원본 그대로가 아니라 같은 의도로 재작성한 것이다 → qa 검토 요청.
- 가정(PD-112c): 승인 대기는 별도 화면 ID가 없어 SCR-ACCOUNT-01 섹션으로 구현, 대표자 이양 대상은 아직 로그인 ID 직접 입력(구성원 선택은 후속), 소속 없는 SYS_ADMIN의 회수는 비활성.

## ⑥ 기본 구성 전체 스위트 (`cd frontend && npx playwright test`)
결과: **733 passed, 1 skipped, 2 failed**(6.3분, 기본 포트 5174, `reports/junit-fe-e2e.xml`). skipped 1 = 기존 모바일 전용 44px 케이스(WO-010부터). failed 2 = `TC-FR-MENU-01-15-E2E`(menu_screen.spec.ts:170, PC·모바일): 원인 분류 = **기존 케이스 정정 대기**(SCR-MASTER-05가 SYS_ADMIN 전용으로 구현되며 FARM_OWNER 사이드바 26→25, RESULT-WO-111 §5-2, STATE 메모 34의 qa 정정 대상) — 이번 WO 변경과 무관(변경 전부터 존재). 그 외 회귀 없음.

## ⑦ Evidence
커밋 없음(웨이브 종료 시 메인). 매트릭스 갱신은 qa. JUnit: `reports/junit-fe-wo112c-e2e.xml`(216), `reports/junit-fe-wo111b-e2e-real.xml`(8), `reports/junit-fe-unit.xml`(248), `reports/junit-fe-e2e.xml`(기본 구성 전체).
