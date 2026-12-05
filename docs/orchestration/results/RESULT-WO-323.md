# RESULT-WO-323 — 판매 화면(등록·목록/확정·채널 비교)

## ① 요약·판정
**자기보고: PASS(qa 미검증).** SCR-SALE-01(판매 등록)·SCR-SALE-02(판매 목록/확정/수정/판매 취소)·SCR-SALE-03(채널별 순수익 비교)을 구현했다. FE 케이스 12건(SCREEN 6 + ROLE 6)이 모의 모드에서 전부 통과(106건 = 53 × 데스크톱·모바일 뷰포트, skip 0, axe serious·critical 0), 단위 33건 통과, 실백엔드 E2E 2건 통과(임시 스키마, 종료 후 정리, `sweep` 고아 0). `npm test` 616 통과, `npm run typecheck`·`npm run build` 통과, 메뉴 스펙 28/28(사이드바 병합 후). Extended 로트 배분(FR-SALE-03·08)은 만들지 않고 비활성+"확장 단계에서 활성화" 안내만 둔다.

## ② 변경 파일 (수정 가능 경로 밖 사이드바 공유 테스트 1건만, 병합 명시)
- 신규 `frontend/src/features/sales/`: `routes.ts`, `api.ts`, `types.ts`, `rules.ts`, `intent.ts`, `errors.ts`, `flash.ts`, `sales.css`, `pages/SalesListPage.vue`(SCR-SALE-02), `pages/SaleRegisterPage.vue`(SCR-SALE-01), `pages/ChannelComparePage.vue`(SCR-SALE-03), `components/SaleDetail.vue`(우측 상세 패널: 확정·수정·판매 취소·배분 내역)
- 신규 `tests/frontend/unit/sales/`(`rules`·`intent`·`types`), `tests/frontend/e2e/sales/`(`sales_screen.spec.ts`, `support/fakeSales.ts`, `real/sales.real.ts`)
- 수정(사이드바 공유 테스트, 수정 직전 재읽기·WO-321이 병합한 값 위에 병합): `tests/frontend/e2e/menu/support/sidebarRule.ts` — `'SCR-SALE': 'SALES_VIEW'` 한 줄 추가, `W1_SNAPSHOT` SYS_ADMIN 17→16, FIELD_WORKER 16→15(FARM_OWNER 25·FARM_MANAGER 22는 SALES_VIEW 보유로 불변). `menu_screen.spec.ts`는 수정 없음(규칙을 따름), 28/28 통과.
- 동결 파일(`shell/**`, `src/api/**`, `core`, `main.py`)·DDL·matrix/test_cases.csv 변경 0. 구현 코드·케이스 약화 없음.

## ③ 실행 명령과 최초 실행 결과
- **구현 전 최초 실행(테스트 우선)**: `PW_PORT=5193 PW_OUTPUT_DIR=../test-results-wo323 PLAYWRIGHT_JUNIT_OUTPUT_FILE=<절대경로>/reports/junit-first-WO-323.xml npx playwright test ../tests/frontend/e2e/sales --timeout=6000 --reporter=junit` → **106건 중 통과 0 · 실패 10 · 오류 96 · skip 0**(구현 파일 없음: 라우트·화면 부재). 파일 `reports/junit-first-WO-323.xml`. 단위 최초 실행은 3파일 모두 import 실패(`@/features/sales/*` 없음, "no tests")였고 vitest가 공유 `reports/junit-fe-unit.xml`에 써서 이후 다른 실행이 덮어썼다(출력은 위 한 줄 요약으로만 보존).
- 구현 후 첫 실행: `npx playwright test ../tests/frontend/e2e/sales` → 104 통과 · 2 실패(테스트 쪽 오류: TC-FR-SALE-06-06 한 단계가 "잔여 1,000인 작형에 2,000을 넣고 활성"을 기대 — 모순. 구현이 아니라 새로 쓴 테스트를 "초과 시 모자란 수량 표시·비활성 → 정확히 잔여는 활성"으로 바로잡음, 케이스 약화 아님). 재실행 → **106 통과 · 0 실패 · 0 skip** (`reports/junit-fe-sales-WO-323.xml`).
- `cd frontend && npx vitest run tests/frontend/unit/sales` → 33 통과. `npm test` → 616 통과. `npm run typecheck` · `npm run build` 통과. 메뉴 e2e `reports/junit-fe-menu-WO-323.xml` → 28 통과.
- 실백엔드(드라이버는 저장소 밖, `PW_PORT=5193`, API 8000): 임시 스키마 `test_<hex>` 생성 → 수확(판매가능 1,000)을 실제 API로 시드 → `sales.real.ts` 2건 **통과**(0 실패) → 스키마 삭제. `python -m app.db.sweep` → 고아 0. 운영 `farm_db` public 접근 없음. (첫 실백엔드 실행 1건 실패는 테스트 쪽 경합: 링크 클릭 직후 같은 라벨의 이전 화면 select를 잡음 → 제목 대기를 추가해 해결.)

## ④ TC 통과표 (모의 모드, 데스크톱+모바일 뷰포트)
| TC-ID | 유형 | 결과 | 테스트(요지) |
|---|---|---|---|
| TC-FR-SALE-01-05(E2E) | SCREEN | PASS | 사이드바→목록→판매 등록→필수 검증→저장→상세; 응답 분실 후 재전송은 같은 키·1건; 새 판매는 새 키; 기타 채널명·마감 월 재오픈 안내·중복 409; 준비 계정 비활성+사유/서버 403 사유 |
| TC-FR-SALE-01-06(E2E) | ROLE | PASS | 7역할 각 1테스트: FO·FM·SM 진입, AM·FW·CO·SA 직접 URL 차단(판매 요청 0·금액 비노출) |
| TC-FR-SALE-02-04(E2E) | SCREEN | PASS | 사전 주문·계약 함께 등록(POST /sales-orders → sales_order_id 연결), 미입력 시 연결 없음 |
| TC-FR-SALE-02-05(E2E) | ROLE | PASS | 5역할: 입력은 FO·FM·SM만, 그 외 차단·주문 요청 0 |
| TC-FR-SALE-04-06(E2E) | SCREEN | PASS | 목록→상세→판매 확정(더블클릭 요청 1건·키 UUID v4), 응답 분실 재시도 같은 키, 이미 확정됨·마감 월·준비 계정 안내 |
| TC-FR-SALE-04-07(E2E) | ROLE | PASS | 7역할: 확정 버튼은 FO·SM만, FM·AM은 조회만, FW·CO·SA 메뉴 없음·차단 |
| TC-FR-SALE-05-03(E2E) | SCREEN | PASS | 작형 선택→채널 표·막대(서버 수치 그대로, 순수익 큰 순), 채널 행→목록 필터, 빈 상태·오류 재시도, 전년 대비 미표시 |
| TC-FR-SALE-05-04(E2E) | ROLE | PASS | 7역할: FO·FM·SM·AM 조회, FW·CO·SA 차단(요청 0·금액 응답 0) |
| TC-FR-SALE-06-06(E2E) | SCREEN | PASS | 잔여 판매가능 수량 표시, 초과 시 모자란 수량+저장 비활성, 서버 422 필드 오류, Core 직접 차감 안내, 로트 배분 비활성+안내 |
| TC-FR-SALE-06-07(E2E) | ROLE | PASS | 5역할: 등록 화면/버튼 노출 규칙, AM은 목록만(등록 링크 없음), FW 차단 |
| TC-FR-SALE-07-13(E2E) | SCREEN | PASS | 대기 건 수정(사유 필수·expected_updated_at·키), 동시 수정 409 안내, 확정 건 수정 비활성+사유, 판매 취소(사유 필수·삭제 버튼 없음·취소 건 읽기 전용), 확정+정산 409 안내 후 새 키 재시도, 필터, 배분 내역 비활성, 딥링크 |
| TC-FR-SALE-07-14(E2E) | ROLE | PASS | 7역할: 수정·판매 취소 노출 규칙(확정 건 취소는 FO만, 그 외 "농장 대표" 안내) |

## ⑤ 설계 공백·불일치·가정 (메인이 PENDING_DECISIONS에 올려 주세요)
1. **사이드바 한 항목에 화면 3개**: nav_menu 시드에 판매 하위 메뉴는 `SCR-SALE`(판매 관리) 하나뿐이고, 명세 진입점은 "판매 > 판매 / 채널 비교"로 두 항목을 말한다. 사이드바 항목은 목록(SCR-SALE-02, `/sales`)을 열고 판매 등록(`/sales/new`)·채널 비교(`/sales/channels`)는 목록 상단 버튼으로 진입한다. 메뉴 항목 추가가 필요하면 NAV_MENU_MANAGE로 별도 처리.
2. **명세 필드표 vs API**: 구매처·판매채널을 명세는 "선택"이라 하나 API·FR·ADR-0100은 필수(400) → 필수로 구현. 단가 "0 초과"는 명세를 따라 화면에서 0 초과(서버는 0 허용). 판매 단위(EG-11)는 API에 필드가 없어 표시하지 않음.
3. **채널 비교 명세 vs API**: 명세 필터 "기간·작형(선택)"과 행 클릭 `GET /sales-logs?channel=`은 API에 없다(채널 요약은 `crop_cycle_id` 필수, 기간·채널 쿼리 없음). 작형 필터만 구현하고, 채널 행은 `/sales?crop_cycle_id=&channel=`로 이동해 목록 응답을 **화면에서 채널 필터**한다. 기간 필터는 비교 화면에 두지 않음.
4. **PATCH 낙관적 잠금 필드명**: `ApiClient`의 `updatedAt` 옵션은 본문에 `updated_at`을 넣지만 판매 PATCH는 `expected_updated_at`을 받는다(BE WO-304). 본문에 직접 `expected_updated_at`을 넣었다.
5. **준비 계정 판별 불가**: `/auth/me`에 계정 유형이 없고 `GET /farm-businesses/{id}`는 `ACCOUNT_MANAGE`(FARM_OWNER·ACCOUNT_MANAGER) 필요. 확인 가능한 역할은 등록·확정·수정·취소를 비활성+사유로 막고, 확인 불가한 역할(FM·SM)은 서버 403 메시지를 그대로 보여 준다. **공유 파일 변경 요청**: `/auth/me` memberships에 `business_type`(또는 `is_prep`) 추가 시 모든 역할이 사전 비활성 가능.
6. **마감 상태 사전 조회 API 없음(QA-D-056)**: 명세 "마감 기간 작형: 저장 비활성"은 사전 조회 없이는 불가 → 저장 시 409 CLOSED_PERIOD를 재오픈 안내로 표시(입력 유지).
7. **OTHER 채널 명칭**: BE는 `sales_channel_name`을 받되 저장하지 않는다(RESULT-WO-304 §5-2). 등록 화면은 명칭을 필수로 받아 전송하며, 목록·상세에는 "기타"로만 보인다(저장 열 결정 대기). 수정 화면은 채널을 기타로 바꿀 때만 명칭을 요구.
8. **확정 취소 버튼 노출**: 명세 역할표는 SM에게 "확정 건 취소 비활성(대표자만)", WO는 "FARM_OWNER만 노출". WO·ADR-0057(권한 없으면 비노출)을 따라 SALES_CANCEL 없는 역할은 버튼 대신 "확정된 판매의 취소는 농장 대표만 할 수 있습니다" 문구만 표시.
9. **본인 건 제한(FM)**: FM은 본인 등록 건만 수정·취소 가능(BE 403). 화면은 FM에게 버튼을 열어 두고 서버 403 사유를 표시(created_by와 사용자 식별자 매핑이 `/auth/me`에 없음).
10. **손익 상세 보기**: SCR-PROFIT 라우트가 아직 없으면 비활성+"손익 화면은 아직 제공되지 않습니다". WO-325 병합 후 `meta.screenPrefix === 'SCR-PROFIT'` 라우트를 자동으로 링크한다.
11. 목록은 취소 건 포함(`include_cancelled=true`)으로 읽고 상태 필터로 가른다. 100건 단위 페이지. 확정 알림은 BE가 보내지 않으므로(RESULT-WO-305 §5-6) 화면도 알림 UI 없음. FW 대시보드 경로(QA 316 §5-3)는 이 WO 범위 밖.

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- `/auth/me` memberships에 계정 유형 추가 요청(위 5항, 메인 결정).
- WO-325: 손익 화면 라우트에 `meta.screenPrefix: 'SCR-PROFIT'`를 두면 채널 비교의 "손익 상세 보기"가 자동 연결. 승인 대기 카드(SCR-HOME-PC-01)는 `/sales?crop_cycle_id=…&sales_log_id=…`로 연결하면 해당 판매가 열린다.
- WO-327(횡단 권한): 판매 라우트 권한은 SALES_VIEW(목록·비교)·SALES_CREATE(등록).
- 사이드바 병합 결과(WO-321 병합값 위): SYS_ADMIN 16, FIELD_WORKER 15, FARM_OWNER 25, FARM_MANAGER 22. WO-322·324~326이 같은 방식으로 이어서 병합하며 최종 대조는 WO-329.
- 공유 `reports/junit-fe-unit.xml`은 vitest 실행마다 덮어써진다(WO별 보관은 `--outputFile` 인자가 이 vitest 버전에서 무시됨: 필요 시 qa가 설정 변경).

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션. 증거 파일: `reports/junit-first-WO-323.xml`(최초 실패 106), `reports/junit-fe-sales-WO-323.xml`(106 통과), `reports/junit-fe-menu-WO-323.xml`(28 통과), `reports/junit-fe-unit.xml`(공유, 단위 616 통과 시점), 실백엔드는 드라이버 콘솔 출력(`2 passed`, JUnit 요약 `tests="2" failures="0"`)만 보존했고 JUnit 파일은 CLI reporter 지정 때문에 저장되지 않았다(재실행 시 드라이버 `W323_JUNIT`로 저장 가능).

## ⑧ 남은 일
qa 독립 검증(WO-329 게이트에서 매트릭스 상태·Evidence), §5 가정(특히 1·3·5·7)의 PENDING_DECISIONS 등록, WO-327에서 판매 라우트 횡단 권한 점검.
