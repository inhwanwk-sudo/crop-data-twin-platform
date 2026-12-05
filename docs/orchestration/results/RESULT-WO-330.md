# RESULT-WO-330 — 정산 목록 API·계정 유형 FE 연결 (ADR-0179 결정 2·3)

## ① 요약·판정
**자기보고: PASS(qa 미검증).** 정산 화면(SCR-SETTLE-01·02)이 localStorage 임시 대체 대신 `GET /farm-businesses/{id}/settlements`를 읽고, `/auth/me`의 `business_type`을 세션에 반영해 판매·정산·비용 화면의 금전·승인 버튼을 준비 계정에서 처음부터 비활성+사유로 보여 준다. 서버 403 안내는 그대로 유지한다.
- 단위 `npx vitest run` 721 통과(69 파일), `npm run typecheck`·`npm run build` 통과.
- 전체 Playwright(모의 모드, 데스크톱+모바일) **2121 통과 · 0 실패 · 1 skip**(`reports/junit-fe-e2e-WO-330.xml`; skip 1건은 이 WO와 무관한 기존 `login_smoke.spec.ts:81` 모바일 터치 타깃 케이스).
- 실백엔드 E2E(임시 스키마, 종료 후 삭제) **8건 통과**: 기존 `settlement.real.ts` 4건 + 신규 `settlement_list.real.ts` 4건. 운영 `farm_db` public 접근 없음.

## ② 변경 파일
**프런트 소스**
- `frontend/src/shell/me.ts` — membership에 `business_type: string | null`(없으면 null, 문자열이 아니면 오류). `frontend/src/shell/access.ts` — `activeBusinessType`, `isPrepAccount`(준비 계정 = `FARM_STARTUP_PREP`, 미로드·미상은 false). **동결 파일(`shell/**`) 최소 변경, 사유: ADR-0179 결정 2가 세션 반영을 요구.** 기존 필드·메뉴·가드 로직은 불변.
- `frontend/src/features/settlement/`: `api.ts`(`listSettlements`, `getFarmType` 제거), `types.ts`(`parseSettlementList`, `SettlementListItem`; `parseFarmType` 제거), `rules.ts`(`listItemTitle`, `toListRow`, `PREP_LIST`), `pages/SettlementConfirmPage.vue`·`pages/PaymentsPage.vue`(서버 목록·서버 필터·"정산 번호로 열기" 제거), `registry.ts` 삭제.
- `frontend/src/features/sales/`: `SalesListPage.vue`·`SaleRegisterPage.vue`가 `access.isPrepAccount` 사용(별도 농장 조회 제거), `api.ts`·`types.ts`에서 `getFarmType`·`parseFarmType` 제거.
- `frontend/src/features/cost/`: `rules.ts`(`PREP_REASON`, `PREP_REGISTER_REASON`, `rowActions`에 `prep`), `CostRegisterPage.vue`(세 탭 저장 비활성+사유 안내, 요청 가드), `AllocationForm.vue`(`locked`), `CostDetailPanel.vue`·`CostPage.vue`(수정·비용 취소·재배분 비활성+사유).

**테스트(선작성)**
- 신규 `tests/frontend/e2e/settlement/settlement_list.spec.ts`(NEW-SETTLE-LIST-FE-01~04, NEW-PREP-FE-01~04, 데스크톱·모바일), 신규 `tests/frontend/e2e/settlement/real/settlement_list.real.ts`(실백엔드 4건), 신규 단위 `tests/frontend/unit/settlement/list.test.ts`, `tests/frontend/unit/shell_business_type.test.ts`, `tests/frontend/unit/cost/prep.test.ts`.
- 모의 서버 실제 응답형 갱신: `settlement/support/fakeSettle.ts`(목록 라우트·`buyer_name`·준비 계정 목록 403·`meType`), `sales/support/fakeSales.ts`(`meType`), `cost/support/fakeCost.ts`(`businessType`), 공용 `menu/support/fakeBackend.ts`(`businessType` 옵션, membership에 `business_type` 출력, 기본 `INDIVIDUAL_FARMER` — 추가 필드뿐).
- 기존 케이스 조정(단언 약화 없음, 아래 설명): `settlement/settlement_screen.spec.ts`, `sales/sales_screen.spec.ts`, `unit/access_store.test.ts`(membership 정확 일치에 `business_type: null` 추가 한 줄 — ADR이 정한 추가 필드), `unit/settlement/types.test.ts`.
- matrix.csv·test_cases.csv·DDL·backend/·tests/backend·tests/qa·운영 DB 변경 없음. 커밋·푸시 없음.

## ③ 실행 명령과 결과
- **선실패(테스트 우선)**: `cd frontend && PW_PORT=5191 PW_OUTPUT_DIR=../test-results-wo330 PW_JUNIT_FILE=D:/WKS/crop-data-twin-platform/reports/junit-first-WO-330.xml PW_WORKERS=6 npx playwright test ../tests/frontend/e2e/settlement/settlement_list.spec.ts ../tests/frontend/e2e/settlement/settlement_screen.spec.ts --timeout=8000` → 158건 중 **30 실패**(신규 목록·준비 계정 케이스; 기존 케이스 128은 구현 전에도 통과). `reports/junit-first-WO-330.xml`, 콘솔 `reports/first-run-WO-330.log`. 단위 최초 실행: 7파일 중 3 실패(13건) `reports/junit-first-WO-330-unit.xml`.
- 구현 후: 정산 2파일 **158 통과**(`reports/junit-fe-settlement-WO-330.xml`). 첫 구현 후 실행에서 1건(빈 상태, 데스크톱+모바일 2건)이 실패했으나 테스트 쪽 설정 문제(서버 목록이 비어 있어야 빈 상태)였고 setup에서 `f.settlements`도 비움. 전체 실행: `PW_PORT=5191 … npx playwright test --timeout=15000` → **2121 통과 · 1 skip**(`reports/junit-fe-e2e-WO-330.xml`, 18.6분). 처음 시도한 전체 실행은 `timeout 590`에 끊겨 JUnit이 저장되지 않아 버렸고 백그라운드로 다시 돌렸다.
- 단위: `npx vitest run` → 721 통과(`reports/junit-fe-unit-WO-330-full.xml`; vitest가 공유 `junit-fe-unit.xml`을 덮어쓰므로 실행 직후 복사).
- 실백엔드(드라이버는 저장소 밖 스크래치패드 `w330_real.py`, 임시 스키마 `test_<hex>`, API 8000, `PW_PORT=5191`, 사용자·비밀번호는 프로세스 환경변수만): 시드 = 정식 농장(OWNER·SALES·ACCOUNT·MANAGER·WORKER) + 준비 농장(PREP = FARM_OWNER, `business_type=FARM_STARTUP_PREP`). **두 번으로 나눠 실행**: `settlement.real.ts` 4 통과(`reports/junit-fe-real-WO-330.xml`), `settlement_list.real.ts` 4 통과(`reports/junit-fe-real-list-WO-330.xml`). 한 번에 돌리면 API의 IP당 로그인 제한(429)으로 기존 마지막 케이스가 로그인에 실패해 나눴다. 중간 실패 이력: ① 취소 정산의 판매가 "정산 확정 대기" 행으로 되돌아오는 점을 테스트가 놓침(테스트 쪽, 제목 패턴으로 구분) ② 수확 재고(1,000)를 내 시드가 더 써서 기존 케이스의 판매 등록이 422 → 내 수량을 20·10으로 축소 ③ 로그인 제한. 구현 코드 변경 없음. 스키마는 드라이버가 모두 삭제.

## ④ 케이스 표 (자기보고, 신규 ID는 qa가 test_cases.csv에 반영할 제안; 모의 모드 데스크톱+모바일)
| ID(제안) | 유형 | 결과 | 요지 |
|---|---|---|---|
| NEW-SETTLE-LIST-FE-01 | SCREEN | PASS | SCR-SETTLE-01 목록이 서버 목록(브라우저 기억·행별 조회 없음, 다른 사용자 확정 정산·서버 금액), 취소는 기본 제외, 행 열면 GET /settlements/{id} |
| NEW-SETTLE-LIST-FE-02 | SCREEN | PASS | 상태·작형 필터는 서버 쿼리(status, crop_cycle_id), 취소 상태 선택 시 취소 정산 표시 |
| NEW-SETTLE-LIST-FE-03 | SCREEN | PASS | SCR-SETTLE-02 미수금 표(정산금액·입금 합계·미수금 서버 값), 건수 요약 + "서버 전체 N건", 정산 번호로 열기 없음, 확정 직후 목록 갱신 |
| NEW-SETTLE-LIST-FE-04 | SCREEN/ROLE | PASS | 읽기 실패 재시도, FARM_MANAGER 차단·목록 요청 0 |
| NEW-PREP-FE-01 | SCREEN | PASS | 정산 확정·취소 준비 계정 비활성+사유(ACCOUNT_MANAGE 없는 역할 포함, 농장 정보 조회 없음), 서버 목록 403은 안내 문구, 대기 판매는 유지 |
| NEW-PREP-FE-02 | SCREEN | PASS | 입금 기록 준비 계정 비활성+사유 / 정식 계정 활성 |
| NEW-PREP-FE-03 | SCREEN | PASS | 판매 등록(FARM_MANAGER)·판매 확정(SALES_MANAGER) 비활성+사유 |
| NEW-PREP-FE-04 | SCREEN | PASS | 비용 등록 세 탭 저장·비용 수정/취소 비활성+사유 / 정식 계정 활성 |
기존 TC-FR-SETTLE-01-06 외 12개 FE 케이스와 TC-FR-SALE·COST 케이스는 모두 통과(전체 2121). 제안 FR: FR-SETTLE-03(목록), FR-AUTH-13(/auth/me), FR-AUTH-06(준비 계정).

## 설계 결정·가정 (권장안, 기록)
1. **딥링크 유지**: `?settlement_id=`(홈·손익·확정 직후 링크)는 `GET /settlements/{id}`로 읽는다. 목록에 없는 정산(취소·대기 이관 행 등)도 열리게 하려는 것이며 브라우저 저장은 없다.
2. **기존 케이스 조정 내역**(모두 대상 기능 제거·응답형 변경에 따른 것, 단언 값 약화 없음): 필터 케이스는 행 식별을 id 앞 8자리에서 서버가 주는 구매처명(청주농협)으로, 미수금 케이스는 `recent` 기억 시드 대신 서버 데이터에서 대기·4월 정산 2건을 setup에서 빼 원래 수치(정산 3건·미수 2건·완납 1건)를 유지, "번호로 정산 열기" 케이스는 기능 제거에 따라 "서버 목록 빈 상태·알 수 없는 링크 안내·목록에서 골라 열기" 두 케이스로 대체, 빈 상태 케이스는 서버 목록도 비움, "농장 유형을 알 수 없는 역할의 서버 403" 케이스 2건(정산·판매)은 세션이 뒤처진 상황(`meType` = 정식, 서버는 준비)으로 모델링해 서버 403 사유 표시를 그대로 검증. `registry.test.ts` 삭제(대상 모듈 삭제), `types.test.ts`의 `parseFarmType` 단언 2줄 삭제(함수 제거, 대체 단언은 `shell_business_type.test.ts`).
3. **준비 계정은 서버가 정산 목록을 403으로 막는다(WO-314)**: 화면은 대기 판매 조회와 목록 조회를 독립 처리해, 목록이 막혀도 대기 판매와 비활성 버튼은 보이고 "준비 계정에서는 정산 목록을 볼 수 없습니다" 안내를 표시한다(일반 오류 배너 아님).
4. **정산 제목**: 서버 목록에는 판매 수량이 없어 "구매처 (판매일)"로 표시한다(대기 행은 기존 승인 항목 제목 그대로).
5. **02 화면 요약**: 건수(정산·미수·완납)는 불러온 행에서 세고 금액 합계는 계산하지 않으며, 서버가 주는 `total`을 "서버 전체 N건"으로 표시한다(취소 포함 목록 기준). 응답에 금액 합계 필드가 없어 "서버 제공 합계"는 total뿐이다.
6. **마감 관리(close_period) 화면은 범위 밖**이라 기존 `getFarmType` 방식을 그대로 둔다(동작 변경 없음). 후속에서 `isPrepAccount`로 맞추면 추가 요청이 사라진다.
7. 목록 크기: `limit=500` 한 번(백엔드 최대). 페이징 UI는 이번 범위에 없음. 500건 초과 시 서버 전체 건수와 표시 건수가 달라진다.

## 공유·동결 파일 변경 보고
- `frontend/src/shell/me.ts`, `access.ts`(동결 경로): 위 사유로 최소 변경. `tests/frontend/e2e/menu/support/fakeBackend.ts`(공용 모의 서버): 선택 옵션 `businessType` 추가와 membership 출력 필드 1개. 다른 병렬 WO 파일은 건드리지 않았다.

## ⑦ Evidence
`reports/junit-first-WO-330.xml`(선실패 30), `reports/junit-first-WO-330-unit.xml`, `reports/junit-fe-settlement-WO-330.xml`(158 통과), `reports/junit-fe-e2e-WO-330.xml`(2121 통과·1 skip), `reports/junit-fe-unit-WO-330-full.xml`(721), `reports/junit-fe-real-WO-330.xml`(4)·`reports/junit-fe-real-list-WO-330.xml`(4), 콘솔 `reports/first-run-WO-330*.log`, `reports/run-full-WO-330.log`. 진행 로그 `docs/orchestration/wo/WO-330.md`.

## ⑧ 남은 일
qa 독립 검증과 신규 TC(NEW-SETTLE-LIST-FE, NEW-PREP-FE) 등록, API 명세 Core v1.27 개정(WO-314 §설계 공백), 마감 관리 화면의 `isPrepAccount` 전환(선택), 목록 페이징 UI(500건 초과 시), 실백엔드 로그인 제한(429)으로 실백엔드 spec을 파일별로 나눠 돌려야 하는 점의 운영 메모.
