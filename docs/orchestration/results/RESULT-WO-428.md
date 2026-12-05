# RESULT-WO-428 — W4 프런트 공유 파일 통합 후속

**결과: 완료(자기보고, qa 미검증).** 6개 목표 모두 반영, 전체 Playwright 회귀 3,077 통과·1 skip(기존)·0 실패, 단위 1,033, typecheck·build 통과. 커밋·푸시·작업 트리 되돌리기 git·matrix/test_cases 수정·backend 수정·DB 접근 없음.

## ① 변경 파일
소스(`frontend/src`):
- `features/home/pages/MobileHomePage.vue` — Extended 비활성 4버튼을 `QUICK_INPUTS`로 교체: 생육→`/m/growth/new`(GROWTH_CREATE), 병해충→`/m/pest/new`(PEST_DISEASE_CREATE), 재해→`/m/disaster/new`(DISASTER_CREATE), 폐기→`/m/storage/disposal/new`(STORAGE_CREATE). 권한 없으면 기존처럼 보이되 비활성+title '이 기록을 만들 권한이 없습니다'.
- `features/profit/pages/ProfitPage.vue` — '재해 손실 보기': DISASTER_VIEW 보유 시 `/disaster?crop_cycle_id=<선택 작형>` 링크, 없으면 비활성+사유. '저장 손실 보기'는 비활성 유지.
- `shell/navTree.ts`·`shell/SidebarNav.vue`(동결, 최소 변경) — `fieldWorkerOnly`(활성 역할이 전부 FIELD_WORKER, `pcOnly` 가드와 같은 판정)일 때만 `SCR-PEST`·`SCR-GROW` 하위 메뉴 숨김(`FIELD_WORKER_ONLY_HIDDEN`). 기존 규칙·구조 불변.
- `features/notification/rules.ts`·`pages/NotificationListPage.vue` — 시장위험 알림: MARKET_RISK_VIEW 보유+`related_entity_id` 있으면 `/m/market-risks/:riskId?notification_id=` 로 열기, 권한 없음/기록 id 없음은 사유와 함께 차단. `EXTENDED_REASON`·목록의 'MVP-Extended' 배지 제거. 다른 Extended 알림 차단 규칙은 없었음(원래 시장위험 한 종류만 차단).
- `features/dashboard/rules.ts` — `approvalTarget`에 `STORAGE_DISPOSAL`(ADR-0180 §7)→SCR-STORE-03(`/storage/disposals`), `QUALITY_APPROVE`→SCR-QUAL-02(`/quality/grade-changes`) 추가(쿼리 없음: 두 화면이 자기 대기 목록을 직접 조회). 모르는 type은 여전히 null.

테스트(`tests/frontend`): `e2e/home/home_mobile.spec.ts`, `e2e/profit/profit_screen.spec.ts`, `e2e/profit/dashboard_screen.spec.ts`, `e2e/notification/notification.spec.ts`, `e2e/notification/support/fakeNotif.ts`(N_RISK에 related_entity_id 추가), `e2e/market_risk/risk_screen.spec.ts`, `e2e/menu/menu_screen.spec.ts`, `e2e/menu/support/sidebarRule.ts`, `unit/menu/navTree.test.ts`, `unit/notification/rules.test.ts`, `unit/profit/rules.test.ts`.

## ② 기존 단언 변경(원문·사유)
1. `home_mobile.spec.ts` TC-FR-PLAN-04-04-E2E 본문: 원문 `await expect(ext).toContainText('Extended 단계에서 활성화')` + 4개 `getByRole('button',{name:n})).toBeDisabled()` → 4개 `link`의 href 단언 + `ext` 안 button 0개. 사유: WO 목표 1·6(FW는 4개 생성 권한 보유). 비활성 동작은 새 케이스(권한 없는 5가지 조합)가 전부 증명. 나머지 단언 불변. 안내 문구는 '권한이 없는 항목은 비활성으로 표시됩니다'로 변경.
2. `notification.spec.ts` TC-FR-PLAN-06-07-E2E: 원문(FARM_OWNER·FIELD_WORKER 둘 다 '알림 열기' disabled + 'Extended 단계에서 활성화') → FARM_OWNER는 enabled+클릭 시 `/m/market-risks/<id>?notification_id=` 이동, FIELD_WORKER(MARKET_RISK_VIEW 없음)는 disabled+'권한' 사유, 둘 다 읽음 PATCH 1회·Extended 문구·배지 없음. 사유: 목표 4.
3. `unit/notification/rules.test.ts`: 원문 'market risk is MVP-Extended: blocked with the Extended note' → 허용/권한 없음/기록 id 없음/인코딩 4+1 케이스.
4. `unit/profit/rules.test.ts`: 원문 `approvalTarget(QUALITY_APPROVE)` `toBeNull()` → SCR-QUAL-02 대상. 사유: 목표 6(화면 존재). STORAGE_DISPOSAL·미지 type null 추가.
5. `menu_screen.spec.ts` 역할별 이름 루프: 원문 `held.has(code) ? 1 : 0` → `hiddenPrefixes(role)`(FW 제외 규칙 포함) 기준. 사유: 목표 3. 규칙 자체는 별도 신규 케이스와 단위 테스트가 직접 증명.
6. `sidebarRule.ts`: `FIELD_WORKER_ONLY_HIDDEN_PREFIXES` 추가, `W1_SNAPSHOT.FIELD_WORKER` 10→8.
약화·skip·삭제 0.

## ③ 신규 테스트
- home 2(링크 권한 조합 5종, 클릭 이동 4종), profit 1(재해 링크/SM 비활성), dashboard 1(승인 카드 STORAGE_DISPOSAL·QUALITY_APPROVE 링크), risk_screen 1(TC-FR-RISK-04-07의 SCR-NOTIF-01 구간: 알림함→알림 열기→SCR-RISK-M-01→읽음), menu 1(FW만 병해충·생육 숨김, CONSULTANT·FM·FO 유지, FW 나머지 필드 화면 유지), navTree 단위 2. (데스크톱·모바일 두 프로젝트로 실행)

## ④ 검증
- 선실패: `reports/junit-first-WO-428.xml`(대상 5묶음 284건 중 19 실패, 로그 `first-run-WO-428.log`). 단위 선실패 JUnit은 누락(구현 후 단위를 처음 실행) — 증거 갭, E2E 선실패로 갈음.
- 통과: `reports/junit-fe-WO-428.xml`(284 통과), 단위 `junit-fe-WO-428-unit.xml`(72)·`junit-fe-WO-428-unit-full.xml`(1,033).
- 전체 회귀(PW_PORT=5191, PW_WORKERS=3, `reports/junit-fe-WO-428-reg-{A,B,C,D}.xml`, 로그 `run-WO-428-reg-*.log`): A(home·notification·profit·menu·pest·growth·disaster·market_risk·quality·storage·sales_lot) 1,148, B(account·auth·authz_xcut·close_period·consent·cost·crop_cycle·equipment) 498, C(farm_business·field·harvest·invitation·labor·master·material) 736, D(qa_w2_gate·sales·settlement·work_log_admin·work_log_mobile·work_plan·login_smoke·shell_*) 695 통과·1 skip(기존). 합계 3,077 통과·0 실패. 선실패 때 보인 모바일 알림 오프라인 케이스 1건 실패는 구현 후 재현되지 않음(추정: 온라인 이벤트 타이밍 변동성; 이 WO 변경과 무관해 보이나 원인은 확정 못 함 — 기존 케이스 감소 0).
- typecheck(`npm run typecheck`)·`npm run build` 통과. 실백엔드(*.real.ts) 미실행(이 WO는 모의 모드 범위; menu_real·smoke_roles_real은 규칙 함수로 따라가며 FW 기대값 8로 바뀜 → WO-429 실백엔드 확인 필요).

## ⑤ 사이드바 최종 스냅샷(`W1_SNAPSHOT`, 규칙 `expectedLeafCount` 기준, 시드 26)
| 역할 | 값 |
|---|---|
| FARM_OWNER | 25 |
| FARM_MANAGER | 21 |
| FIELD_WORKER | 8 (이전 10; SCR-PEST·SCR-GROW 제외) |
| SYS_ADMIN | 6 |
스냅샷 외 역할은 규칙 값(예상: SALES_MANAGER·ACCOUNT_MANAGER·CONSULTANT는 규칙이 계산; 별도 고정값 없음).

## ⑥ 자동 승인(권장안) 기록
- 숨김 판정은 `activeRoles` 전부 FIELD_WORKER일 때만(RESULT-WO-422 ④와 일치; FW+관리자 겸직은 PC 메뉴 유지).
- 홈 '폐기'는 STORAGE_CREATE만 확인(STORAGE_VIEW 불요, 화면 가드와 동일).
- 승인 카드는 대상 화면 권한을 추가로 검사하지 않음(서버가 항목을 권한 역할에게만 준다는 기존 판정 유지; QUALITY_APPROVE 보유자가 QUALITY_VIEW 없이 목록을 받는 경우는 가드가 forbidden 처리).
- 목록의 로트·txn 쿼리(`?lot=&txn=`)는 승인 응답에 로트 id가 없어 사용하지 않음(설계 후속 ⑤-2 그대로).

## ⑦ 남은 일
- qa(WO-429): `sidebarRule.ts` FW 8 반영 확인, 실백엔드 menu_real·smoke_roles 재확인, TC-FR-RISK-04-07 SCR-NOTIF-01 구간 증거 연결, 낡은 JUnit 정리.
- 설계 후속: 승인 항목 응답 확장(로트 id), `/quality/grade-changes` 승인 카드의 개별 항목 열기.
