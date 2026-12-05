# RESULT-WO-225 — 자재 화면(재고·안전재고·투입) (FR-MATERIAL-01·02·03·04·05·07·08)

## ① 요약
**판정: 조건부 PASS (자기 보고, qa 재검증 전). 모의 모드 E2E만 실행 — 실백엔드 E2E 미실행.**
- FE 케이스 16건(TC-ID 기준) 전부 테스트가 있고 최종 실행 **60/60 통과(30건 × 데스크톱 1280×800·모바일 390×844), skip 0**. 단위 `tests/frontend/unit/material` 21건, `npm test` 전체 391건 통과, `npm run typecheck` 0 오류, `npm run build` 성공, axe(serious/critical) 위반 0(재고·상세·입고 폼·안전재고·투입 이력·자재비 요약·모바일 자재 행, 두 뷰포트). 공유 메뉴 스펙 28/28 통과(`TC-FR-MENU-01-15` 포함, 사이드바 규칙 갱신 후).
- 조건부인 이유(숨기지 않음):
  1. **실백엔드 E2E 미실행**(모의 모드, 네트워크 경계 가짜). 응답 형태는 백엔드 소스(`material_stock`·`material_usage` 라우터·서비스)와 RESULT-WO-205/206/209를 읽어 맞췄다. 임시 개발 스키마 절차는 시간·한도 사정으로 수행하지 못했다. WO-229(W2 게이트)에서 투입 등록→재고 차감→정정→취소를 확인해야 한다.
  2. **케이스 대상 화면 불일치 3건**(§⑤ A): 01-04·02-04의 SCR-WORK-M-01(WO-223 소유, 이 WO는 자재 행 컴포넌트와 호스트 페이지까지), 03-04의 SCR-COST-01(미구현, 자재 화면에서 요약 증명), 07-06은 qa 보류 행(설계서에 해당 FR 화면 없음)이라 WO 본문대로 SCR-MATERIAL-01에 구현. 완전 판정은 qa.
  3. 구현 순서: 순수 모듈(`types.ts`·`rules.ts`)을 화면 테스트보다 먼저 작성했다. E2E는 구현 전에 먼저 실행해 실패를 저장했다(60건 전부 오류). 단위 테스트는 순수 모듈과 같은 시점에 작성돼 "구현 전 실패" 기록이 없다.
- 수정 가능 경로 밖 변경: 사이드바 규칙 2파일(WO 본문이 허용, 추가만)·WO 진행 로그·이 RESULT·`reports/`. 커밋·푸시·설치·git 되돌리기 0건, 운영 farm_db 접근 0건, `.env` 값 비기록, 매트릭스·케이스·DDL·명세 변경 0건. 새 패키지 0건.

## ② 변경 파일
신규 `frontend/src/features/material/`: `routes.ts`, `types.ts`, `rules.ts`, `api.ts`, `errors.ts`, `material.css`, `pages/{MaterialPage,MobileMaterialPage}.vue`, `components/{StockTab,SafetyTab,UsageTab,StockForm,AdjustForm,SafetyForm,UsageForm,UsageCorrectForm,CostSummaryView}.vue`.
테스트: `tests/frontend/unit/material/rules.test.ts`, `tests/frontend/e2e/material/material_screen.spec.ts` + `support/fakeMaterial.ts`.
공유 테스트 파일(WO 본문 허용, 추가만, 마지막에 현재 상태를 다시 읽고 병합): `tests/frontend/e2e/menu/support/sidebarRule.ts`(`'SCR-MATERIAL': 'MATERIAL_MANAGE'` 한 줄 추가, `W1_SNAPSHOT` SYS_ADMIN 20→19·FIELD_WORKER 19→18, FARM_OWNER 25·FARM_MANAGER 22 불변), `tests/frontend/e2e/menu/menu_screen.spec.ts`(`names`에 `'SCR-MATERIAL': '자재 관리'`).
기록: `docs/orchestration/wo/WO-225.md` 진행 로그, 이 RESULT, JUnit `reports/junit-first-fe-WO-225-e2e.xml`(구현 전), `reports/junit-fe-wo225-e2e.xml`(구현 후 재고·메뉴 88/88), `reports/junit-fe-wo225-unit.xml`(전체 단위 391).
화면 구성: SCR-MATERIAL-01 = `/materials`(구역 탭 3개: **재고**(조회조건·좌 목록·우 상세 패널: 구매·입고 등록/기준 수량 설정/재고 조정·입출고 이벤트, 헤더 입고 등록), **안전재고 기준**(적용 중 기준 목록·기준 등록·기준 수량 설정=새 행+이전 행 종료·사유 필수), **투입 이력·자재비**(작형→작업일지 선택, 자재비 요약, 투입 목록·자재 투입 추가·수정(정정)·투입 취소)). SCR-WORK-M-01 자재 행 = `/m/work/:workLogId/materials`(모바일 호스트 페이지, 재사용 `UsageForm`).

## ③ 실행 명령과 최초 실행 결과
1. 구현 전: `cd frontend && PW_PORT=5195 PW_OUTPUT_DIR=../test-results-wo225 PLAYWRIGHT_JUNIT_OUTPUT_FILE=../reports/junit-first-fe-WO-225-e2e.xml npx playwright test ../tests/frontend/e2e/material --timeout=4000 --workers=4 --reporter=dot,junit` → **tests=60 failures=0 errors=60**(라우트 없음), `reports/junit-first-fe-WO-225-e2e.xml`.
2. 구현 후 첫 실행: **56 통과 / 4 실패(2개 테스트 × 2 뷰포트)**. 원인 전부 **테스트 쪽 + 화면 중복 문구 1건**: ① `getByRole('tab', {name:'재고'})`가 '안전재고 기준'과 부분 일치(strict) → `exact` 추가 ② 서버 필드 오류가 필드 아래와 배너에 두 번 표시됨 → 구현 수정(화면에 표시되지 않는 필드만 배너로, 필드 오류는 필드 아래에만). 이후 2차: 구역 전환 시 선택·입력이 사라져 테스트 2건이 걸림 → 구현 수정(`KeepAlive`로 구역 상태 유지, 재고·기준 구역은 되돌아올 때 서버를 다시 읽음). 케이스 약화·skip 없음.
3. 최종: `cd frontend && PW_PORT=5195 PW_OUTPUT_DIR=../test-results-wo225 PW_JUNIT_FILE=../reports/junit-fe-wo225-e2e.xml npx playwright test ../tests/frontend/e2e/material ../tests/frontend/e2e/menu --workers=4` → **88 passed (1.0m), failures 0, errors 0, skipped 0**(material 60 + menu 28).
4. `cd frontend && npm test` → 391 통과(내 21 포함). `npm run typecheck` → 오류 0. `npm run build` → 성공.

## ④ TC 통과표 (현재 `test_cases.csv` 행 기준, 모의 모드; 모두 데스크톱·모바일 2뷰포트)
| TC-ID | 유형 | 대상 화면(현재 행) | 결과 | 비고 |
|---|---|---|---|---|
| TC-FR-MATERIAL-01-04-E2E | SCREEN | SCR-MATERIAL-01, SCR-WORK-M-01 | **부분 PASS** | PC 투입 추가→목록·재고 차감·경고(음수 재고·단가 없음)까지. SCR-WORK-M-01 화면 자체는 WO-223 |
| TC-FR-MATERIAL-01-05-E2E | ROLE | 〃 | PASS | FW: 단가·금액 입력란 없음, 본문에 금액 키 없음, 투입 목록(MATERIAL_VIEW) 비요청, 응답 금액 비표시. 관리자는 단가 입력 보임 |
| TC-FR-MATERIAL-01-06-E2E | OFFLINE | 모바일 | PASS(부분: 아웃박스 아님) | 단절 시 모든 입력 보존·재시도·중복 없음(연타 1건, 응답 유실 후 재시도는 서버 목록 재확인으로 1건). 영구 큐(IndexedDB)는 WO-204/223 범위 |
| TC-FR-MATERIAL-01-08-E2E | ACCEPT | SCR-WORK-M-01 | PASS(호스트 페이지) | 모바일에서 대분류·이름·사용량·단위 → 저장 → 작업일지의 자재 행에 표시, 터치 44px |
| TC-FR-MATERIAL-02-04-E2E | SCREEN | SCR-WORK-M-01, SCR-MATERIAL-01 | PASS | 비료(성분비·시용방법·면적당 시용량)/농약(방제대상·유효성분·안전사용기준 0~365·희석배수) 상세가 분류에 따라 나오고 본문에 해당 블록만 전송 |
| TC-FR-MATERIAL-02-05-E2E | ROLE | 〃 | PASS | AM·CO·SM은 모바일 자재 행 차단(MATERIAL_CREATE), FW는 상세 입력 가능 |
| TC-FR-MATERIAL-03-04-E2E | SCREEN | SCR-COST-01(재지정) | **부분 PASS** | 자재비 요약(경영원가=사용일/현금=구매일, 실거래·표준·단가 없음 구분, 대분류·월별, 원가-투입 불일치 경고)을 SCR-MATERIAL-01에서 증명. SCR-COST-01 화면은 미구현 |
| TC-FR-MATERIAL-03-05-E2E | ROLE | 〃 | PASS | FW 화면 차단·자재비 요청 0, COST_VIEW 없는 사용자는 단가 입력란 없음 |
| TC-FR-MATERIAL-04-05-E2E | SCREEN | SCR-MATERIAL-01 | PASS | Sidebar→목록→상세→입고 등록(필수 검증)→구매(작형 지정/미지정 경고)→재고 조정(사유 필수·음수 재고 경고)·서버 오류 표시 |
| TC-FR-MATERIAL-04-06-E2E | ROLE | 〃 | PASS | FO·FM 노출, AM·FW·SM·CO·SYS_ADMIN 메뉴 비노출·직접 URL 차단·재고 API 비요청 |
| TC-FR-MATERIAL-05-04-E2E | SCREEN | SCR-MATERIAL-01 | PASS | 대분류 고정 4종(전체+종자·비료·농약·기타, 편집 기능 없음), 필터(`material_type`·`material_name_key`), 다른 표기 안내(차단 없음), 서버 키 병합 |
| TC-FR-MATERIAL-05-05-E2E | ROLE | 〃 | PASS | 위와 같은 역할 매트릭스 |
| TC-FR-MATERIAL-07-06-E2E | SCREEN | SCR-MATERIAL-01(qa 보류 행) | PASS(구현 위치는 가정 §⑤ B-1) | 투입 이력→수정(사유 필수, 변경분만 전송)→수량 0 정정=취소 문구→투입 취소(삭제 아님)→취소 행 재정정 비활성+사유→시즌 마감 작형 비활성+사유→월 마감 409는 재오픈 안내 |
| TC-FR-MATERIAL-07-07-E2E | ROLE | 〃 | PASS | MATERIAL_CREATE 없으면 수정·투입 취소·투입 추가 비노출 |
| TC-FR-MATERIAL-08-09-E2E | SCREEN | SCR-MATERIAL-01 | PASS | 부족(빨간 배지·행 강조)/정상/단위 확인(판정 안 함)/기준 없음(안내), 기준 설정(POST, 시작일 오늘)·변경(PATCH, 사유 필수)·이력(새 행·사유)·중복 409 안내 |
| TC-FR-MATERIAL-08-10-E2E | ROLE | 〃 | PASS | 위와 같은 역할 매트릭스 |
**통과 TC 16/16 (완전 12건, 부분 3건: 01-04·01-06·03-04; 01-08은 호스트 페이지 기준), 실패 TC 0.**

## ⑤ 설계 공백·불일치 (가정 포함) — 메인 세션이 PENDING_DECISIONS에 올릴 것
### A. 케이스 ↔ 명세 (qa 확인 요청, 원문 보존)
1. **01-04·01-08·02-04 대상 SCR-WORK-M-01**: 화면 명세에는 SCR-MATERIAL-01에 투입 목록·정정이 없고, 투입 입력은 모바일 작업일지(WO-223 소유)에 속한다. 이 WO는 재사용 `UsageForm`과 호스트 페이지 `/m/work/:workLogId/materials`까지 만들었다. 완전 증명은 WO-223의 같은 TC-ID와 합쳐서 qa 판정.
2. **03-04 대상 SCR-COST-01**: 미구현. 자재비 요약을 SCR-MATERIAL-01에서 보여 줬다(자재 화면이 요약 호출 `GET /materials/cost-summary`를 쓴다). SCR-COST-01 구현 WO에서 같은 요약을 쓸 수 있다.
3. **07-06**: 설계서에 FR-MATERIAL-07 화면이 없다(qa 보류). WO 본문대로 SCR-MATERIAL-01에 "투입 이력·수정" 구역을 만들었다.
4. **01-06 OFFLINE**: 입력 보존·재시도·중복 방지는 증명했으나 영구 오프라인 큐는 아니다. 작업일지 동기화(`POST /work-logs/sync`, `client_temp_id`)가 하위 자재 행을 받으므로 영구 큐는 WO-204/223 범위. 자재 POST에는 멱등 키가 없다(RESULT-WO-205/206).
### B. 설계 공백 (보수적 기본값)
1. **투입 이력·수정·자재비 요약의 화면 위치**: 명세에 없어 SCR-MATERIAL-01 구역 탭("투입 이력·자재비")으로 두었다(MATERIAL_MANAGE 보유자 = FO·FM만 진입). 별도 화면/메뉴가 필요하면 설계 결정.
2. **명세 vs 백엔드 — 재고 조정**: 명세 "잔량보다 많은 차감·조정은 저장 거부(field_errors)" ↔ 백엔드는 음수 재고를 허용하고 `NEGATIVE_STOCK` 경고(RESULT-WO-206 B-3). UI는 서버를 따라 저장 후 경고를 표시한다(사전 차단 안 함).
3. **마감 사전 비활성**: 월 마감 상태를 알 방법이 없어(마감 목록 조회 API 없음) 시즌 마감 작형(`status=CLOSED`)과 취소된 행만 사전 비활성+사유, 월 마감은 서버 409 `CLOSED_PERIOD`를 재오픈 안내 문구로 표시하고 그 행을 비활성으로 기억한다. 재오픈 화면 링크는 해당 라우트가 없어 문구만.
4. **FIELD_WORKER 단가**: `unit_price_type`(필수, 금액 아님)은 `ACTUAL` 고정으로 보내고 `unit_price_amount`는 보내지 않는다(ADR-0176 §2: 보내면 403). 금액 입력란 노출 기준은 `COST_VIEW` 보유 여부(FIELD_WORKER 시드에 없음).
5. **모바일 자재 행 진입점**: `/m/work/:workLogId/materials`는 사이드바 항목이 아니며(PD-35 `/m/...`), 링크하는 화면은 아직 없다. WO-223이 작업일지 저장 화면에서 이 라우트 또는 `UsageForm`을 쓰면 된다. 규약이 다르면 라우트만 맞추면 된다.
6. **FW 목록**: FW는 `GET /work-logs/{id}/materials`가 403이라 호출하지 않고 이번 방문에서 저장한 행만 저장 응답으로 보여 준다.
7. **작업일지 선택**: 작형 → `GET /work-logs?crop_cycle_id=`(WORK_LOG_VIEW)로 작업일지를 고른다. 작업일지 목록 표시 이름은 `로그일 + 작업명`(없으면 '작업').
8. **응답 유실 재시도**: MATERIAL_VIEW 보유자는 재시도 전에 서버 목록을 읽어 같은 내용(분류·이름·수량·단위)의 새 행이 있으면 저장된 것으로 본다. 같은 내용의 정당한 두 번째 행과 구분할 수 없는 경우는 첫 시도가 "응답 유실"로 표시된 직후 재시도일 때만 해당한다. 멱등 키가 생기면 이 로직을 대체.
9. **안전재고 목록**: 서버가 적용 중인 행만 돌려주므로 종료된 이력 행은 보이지 않는다. 변경 이력은 새 행의 시작일·사유로만 보인다(이력 조회 API 없음).
10. **입고 폼의 단가·작형**: 구매에만 비용 귀속 작형 선택(ADR-0097 #3, RESULT-WO-206 B-1), 단가는 COST_VIEW 보유자만 입력.

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- 이미 반영: `sidebarRule.ts`(`SCR-MATERIAL`), `menu_screen.spec.ts`(`names`). 병렬 WO(221·222·226·228)의 항목은 보존하고 한 줄만 추가했다. 다른 WO가 이후 같은 파일을 바꾸면 `W1_SNAPSHOT`(규칙이 기준, 스냅샷은 검산)을 재계산해야 한다.
- **WO-223**: 자재 행 컴포넌트 `features/material/components/UsageForm.vue`(props: `workLogId`, `withPrice`, `submitLabel`, `savedMessage`, 선택 `recheck`·`knownIds`)를 모바일 작업일지 화면에 넣을 수 있다. 오프라인 아웃박스에 쌓는 경우 이 폼의 `usageBody()`(rules.ts)를 `materials[]` 항목 모양으로 재사용.
- **SCR-COST-01 WO**: `getCostSummary`(api.ts)·`CostSummaryView.vue`를 그대로 쓸 수 있다.
- **WO-229(게이트)**: 실백엔드 E2E 필요. 시드: 농가 1(FO·FM·FW), 작형(IN_PROGRESS·CLOSED), 작업일지, 재고(입고·구매), 안전재고. 확인 응답 형태: `GET /materials/stock`(`items`+`transactions`, `safety_status`), 안전재고 PATCH 후 새 행, 투입 응답 `warnings[]`(UNIT_PRICE_MISSING·NEGATIVE_STOCK), FW 응답의 금액 키 부재, 마감 409.

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션. JUnit: `reports/junit-first-fe-WO-225-e2e.xml`(구현 전 60 오류), `reports/junit-fe-wo225-e2e.xml`(구현 후 재고+메뉴 88/88), `reports/junit-fe-wo225-unit.xml`(전체 단위 391). `@trace FR-MATERIAL-01·02·03·04·05·07·08`(+FR-AUTH-04)이 모든 소스·테스트 파일 머리에 있다.

## ⑧ 남은 일
- qa: A-1~A-4 판정(01-04·02-04·03-04·07-06·01-06), 실백엔드 E2E(WO-229).
- 메인: B-1(투입·자재비 구역의 화면 위치)·B-2(음수 재고 정책 명세 정정)·B-3(마감 상태 조회 API 필요 여부)·B-5(모바일 라우트 규약) 결정 기록.
