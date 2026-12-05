# RESULT-WO-228 — 장비 화면 SCR-EQUIP-01 (사용이력·비용 현황, FR-EQUIP-01·02·05·06·07, 프런트)

## ① 요약
**판정: 조건부 PASS (자기 보고, qa 재검증 전). 모의 모드 E2E만 실행 — 실백엔드 E2E 미실행.**
- 대상 FE 케이스 11건 전부 테스트 존재, 최초(구현 후) **E2E 22/22 통과(11건 x 데스크톱 1280x800·모바일 390x844), skip 0**, axe(serious/critical) 위반 0. 단위 `npm test` 389 통과(장비 신규 23), `npm run typecheck` 0 오류, `npm run build` 성공.
- 조건부 사유: (1) 재지정된 케이스 4건의 대상 화면이 타 WO 소유(§5 A) — 이 WO는 SCR-EQUIP-01 쪽만 증명(부분). (2) 실백엔드 미실행. (3) 마감 월 사전 비활성은 조회 API가 없어 서버 409 후 잠금으로 구현(§5 B-3).
- 수정 가능 경로 밖 변경: 공유 메뉴 테스트 2개(추가만, §6). 커밋·푸시·설치·git 되돌리기 0, 운영 farm_db 접근 0, .env 값 비기록, DDL·명세·matrix·test_cases 변경 0.

## ② 변경 파일
- 신규 `frontend/src/features/equipment/`: `routes.ts`(`/equipment`, SCR-EQUIP, EQUIPMENT_VIEW), `types.ts`, `rules.ts`, `api.ts`, `errors.ts`, `equipment.css`, `pages/EquipmentPage.vue`, `components/UsageCorrectionForm.vue`.
- 테스트: `tests/frontend/unit/equipment/{rules,types,form}.test.ts`, `tests/frontend/e2e/equipment/equipment_screen.spec.ts` + `support/fakeEquipment.ts`.
- 공유(추가만): `tests/frontend/e2e/menu/support/sidebarRule.ts`(`'SCR-EQUIP': 'EQUIPMENT_VIEW'` 한 줄, `W1_SNAPSHOT`에서 SYS_ADMIN·FIELD_WORKER 각 -1 — WO-225·226 줄과 병합 확인), `menu_screen.spec.ts`(`names`에 `'SCR-EQUIP': '장비 관리'`). 기존 항목·단언 약화 없음.
- 화면: 필터(작형, 장비 분류 = 대분류 optgroup+상세 7종) → 장비비 현황(건수·시간·면적·합계 카드, 계산 기준 3식·반올림 문구, 보유·임차 표, 단가 기준별 표) → 보유 장비 비용(FR-EQUIP-03 자리·문구만) → 장비 종류별 사용(대분류별 합계 표, 행 열기 = 상세 패널) → 장비 사용 이력(작업일지 선택 → 사용 행, 정정 인라인 폼: 사유 필수, 0 정정=취소 문구·확정 버튼, UNIT_RATE_MISSING 경고, 409 CLOSED_PERIOD 재오픈 안내+해당 일지 잠금, 취소 행 재정정 비활성+사유). 금액은 COST_VIEW 있을 때만 표시, 폼의 단가·기준은 금액 비노출 역할에서 필드째 없고 본문에 절대 포함되지 않음(ADR-0176).

## ③ 실행 명령과 최초 실행 결과
1. 구현 전: `npx vitest run ../tests/frontend/unit/equipment` → 2파일 실패(모듈 없음), `reports/junit-first-fe-WO-228-unit.xml`. E2E: `PW_PORT=5197 PW_OUTPUT_DIR=../test-results-wo228 PW_JUNIT_FILE=../reports/junit-first-fe-WO-228-e2e.xml npx playwright test ../tests/frontend/e2e/equipment --timeout=6000` → 22건 전부 실패(라우트 없음), `reports/junit-first-fe-WO-228-e2e.xml`.
2. 구현 후 첫 E2E: 9 통과 / 13 실패. 원인은 **테스트 코드 오류 2종**(앱 결함 아님): ① 역할 차단 검증에서 `page.goto`로 직접 이동해 메모리 토큰이 사라져 로그인으로 감 → 로그인 redirect로 직접 URL 진입하도록 수정 ② `getByText('사용 건수')` strict 위반(카드·표 머리글 3곳) → term 역할로 한정. 케이스 단언은 약화하지 않았다(재시도 초록임을 밝힘).
3. 최종: `cd frontend && PW_PORT=5197 PW_OUTPUT_DIR=../test-results-wo228 PW_JUNIT_FILE=../reports/junit-fe-wo228-e2e.xml npx playwright test ../tests/frontend/e2e/equipment --workers=4` → **22 passed (42.9s), 실패 0, skip 0**.
4. `npm test` → 38 파일 389 통과. `npm run typecheck` 0 오류. `npm run build` 성공.
5. 회귀: menu E2E → 공유 파일 병합 직후 한 번 `TC-FR-MENU-01-15` 4건 실패(병렬 WO의 `W1_SNAPSHOT` 편집 중), 마지막 상태로 `-g 01-15` 재실행 → 5 passed.

## ④ TC 통과표 (모의 모드, 데스크톱+모바일 각 PASS)
| TC-ID | 유형 | 현재 대상 화면 | 결과 | 비고 |
|---|---|---|---|---|
| TC-FR-EQUIP-02-04-E2E | SCREEN | SCR-EQUIP-01, SCR-COST-01 | PASS | Sidebar → 작형 조회 → 현황·계산 기준·보유/임차·기준별 → 행 열기. SCR-COST-01/02 화면이 없어 "비용 추가"는 비활성+사유로만 증명(부분) |
| TC-FR-EQUIP-02-05-E2E | ROLE | 동일 | PASS | AM 조회만(비용 추가 비노출), FO 비용 추가, FW·SM·CO 메뉴 비노출·직접 URL 차단·장비 API 0건 |
| TC-FR-EQUIP-01-04-E2E | SCREEN | **SCR-WORK-M-01(재지정)** | **부분 PASS** | SCR-EQUIP-01 쪽(작업일지별 사용 이력, 보유/임차·시간·면적·단가·단가 없음·취소 표시)만. 모바일 입력 화면은 WO-223 |
| TC-FR-EQUIP-01-05-E2E | ROLE | 동일 | PASS | 정정 버튼 FO·FM만, AM(작업일지 조회 없음)은 사유 안내, EQUIPMENT_CREATE 회수 시 비노출 |
| TC-FR-EQUIP-01-06-E2E | OFFLINE | 모바일 | **부분 PASS** | 정정 폼: 네트워크 단절 시 입력 보존, 복구 후 재전송 한 번만 반영. 작업일지 입력 화면 자체는 WO-223(이 화면은 PC 전용, 명세 "오프라인: PC 전용") |
| TC-FR-EQUIP-05-04-E2E | SCREEN | SCR-EQUIP-01(PD-17 보류 행 — csv 현재 SCR-EQUIP-01) | PASS | 대분류별 표·합계(마스터 부모 계층), 분류·상세 필터, 초기화 |
| TC-FR-EQUIP-05-05-E2E | ROLE | 동일 | PASS | FO·FM·AM 분류 선택 노출, FW 차단 |
| TC-FR-EQUIP-06-04-E2E | SCREEN | SCR-MASTER-01, SCR-WORK-M-01(재지정) | **부분 PASS** | SCR-EQUIP-01 선택지: 대분류 2개 아래 상세 7종. 코드 등록 화면·모바일 입력은 타 WO |
| TC-FR-EQUIP-06-05-E2E | ROLE | 동일 | PASS | 기준정보 권한 없으면 분류 선택 비활성+안내, 집계는 "분류 확인 불가"로 묶여 계속 보임 |
| TC-FR-EQUIP-07-06-E2E | SCREEN | **SCR-WORK-01(재지정)** | **부분 PASS** | SCR-EQUIP-01 사용 이력의 정정: 사유 필수, 변경 필드만 전송(+expected_updated_at), 재계산 반영, 0 정정=취소·재정정 불가, 단가 없음 경고, 마감 월 409 안내·잠금. SCR-WORK-01 화면은 WO-224 |
| TC-FR-EQUIP-07-07-E2E | ROLE | 동일 | PASS | 서버 403·409 안내 문구와 입력 보존, FW 직접 URL 차단 |
FW의 금액 비송신은 단위 테스트(`rules.test.ts`·`form.test.ts`)로 증명(FW 화면에서 정정 폼을 쓰는 곳은 WO-223/224). 통과 11/11, 그중 완전 7·부분 4, 실패 0.

## ⑤ 설계 공백·불일치 (가정 포함) — 메인이 PENDING_DECISIONS에 올릴 것
### A. 케이스 ↔ 명세 (qa 확인 요청)
1. 명세 v1.33의 SCR-EQUIP-01은 **조회 화면(주 Action 없음)**이며 정정 PATCH는 SCR-WORK-01, 등록은 SCR-WORK-M-01 소속이다. 그러나 WO 본문이 이 화면에 "사용 이력 수정"을 요구해 **작업일지별 사용 이력 + 인라인 정정**을 이 화면에 두었다(권장·보수 해석). 케이스 01-04·06-04·07-06은 재지정 대상이 타 화면이라 위 "부분". WO-223/224가 같은 TC-ID로 완성한 뒤 qa가 합산 판정.
2. 01-06 OFFLINE: 명세는 SCR-EQUIP-01을 "오프라인: PC 전용"으로 정한다. 모바일 오프라인 입력 보존은 WO-223 화면에서만 완전 증명(PD-17 OFFLINE 쟁점과 동일).
3. 05-04는 qa가 "설계서에 FR 화면 없음"으로 보류했으나 csv 현재 행은 SCR-EQUIP-01 `Defined`라 이 화면에서 구현.
### B. 설계 공백 (보수적 기본값)
1. **기간 필터·장비 단위 모드**(`period_from/to`, `equipment_code_id`)는 API가 W3(WO-301)라 만들지 않음. 장비 분류 필터는 요약 응답에 대한 **클라이언트 측 거름**이다.
2. **사용 이력 목록 API 없음**(`GET /equipment-usages`는 DG-10, W3). 대체로 `GET /work-logs?crop_cycle_id=`로 일지를 고르고 `GET /work-logs/{id}/equipment`를 읽는다. 작업일지 조회 권한(WORK_LOG_VIEW)이 없는 AM은 집계만 보고 이력은 사유 안내.
3. **마감 월 사전 비활성**: 마감 상태 조회 API가 없어 저장 시 서버 `409 CLOSED_PERIOD`를 받은 뒤 해당 일지의 정정을 비활성+사유로 잠그고 재오픈 안내. 사전 비활성이 필요하면 마감 상태 조회 API 결정 필요.
4. **금액 표시 기준**: 금액·단가 열과 폼의 단가 입력은 `COST_VIEW` 보유 시에만(FO·FM·AM). FW는 이 화면 접근 불가이므로 폼의 금액 비노출은 컴포넌트 속성(`showMoney`)·단위 테스트로 보장.
5. **"비용 추가"/비용 현황 링크**: SCR-COST-01·02 라우트가 없어 COST_CREATE 보유자에게 비활성+사유로만 표시. 작업일지 화면(SCR-WORK-01) 링크도 라우트 미정이라 두지 않음.
6. 작형 선택은 필수(작형을 고르기 전에는 안내만), `?crop_cycle_id=` 쿼리로 미리 선택 가능. 상세 패널은 요약 행(읽기 전용)이며 개별 행 정정은 이력에서.
7. 정정 본문: 바뀐 필드 + `reason` + `expected_updated_at`(낙관적 잠금, RESULT-WO-208 B-9). 수량 비움은 거부하고 0을 입력하게 함(둘 다 0 = 취소).
## ⑥ 공유 파일 변경 요청·다음 WO 메모
- 공유 메뉴 테스트 2개는 허용 범위에서 **추가만** 했다. 병렬 WO-225·226 줄이 이미 있어 같은 파일을 다시 읽고 병합했다. 최종 `W1_SNAPSHOT`(SYS_ADMIN 19, FIELD_WORKER 18 등)은 세 WO 합산값이며 마지막 편집자가 규칙값과 맞는지 WO-229가 재확인.
- WO-223/224: 장비 정정 폼은 `features/equipment/components/UsageCorrectionForm.vue`(props `usage`, `showMoney`)와 `rules.ts`의 `buildPatchBody`·`validateCorrection`을 재사용할 수 있다(FW는 `showMoney=false`).
- WO-229(게이트): 실백엔드 E2E 필요 — 시드: 작형 1, 작업일지 2(마감 월 포함), 장비 사용(보유·임차, HOUR/AREA/FLAT, 단가 없음), 장비 코드 7종. 확인 응답: `GET /equipment/cost-summary`, `GET /work-logs/{id}/equipment`(FW 403), `PATCH /equipment-usages/{id}`의 409 CLOSED_PERIOD·INVALID_STATE_TRANSITION·CONCURRENT_UPDATE.
## ⑦ Evidence
커밋은 웨이브 종료 시 메인. JUnit: `reports/junit-first-fe-WO-228-unit.xml`·`junit-first-fe-WO-228-e2e.xml`(구현 전 실패), `reports/junit-fe-wo228-e2e.xml`(구현 후 22/22), `reports/junit-fe-unit.xml`(전체 단위 389). `@trace FR-EQUIP-01·02·05·06·07`이 모든 소스·테스트 머리에 있다.
## ⑧ 남은 일
- qa: A-1·A-2 판정(01-04·01-06·06-04·07-06), 실백엔드 E2E(WO-229).
- 메인: B-1~B-3 결정 기록(이력 목록 API, 마감 상태 조회).
