# RESULT-WO-324 — 정산·입금 화면(SCR-SETTLE-01 정산 확정, SCR-SETTLE-02 입금 기록·미수금)

## ① 요약·판정
**자기보고: 조건부 PASS(qa 미검증).** 정산 확정·취소(SCR-SETTLE-01)와 입금 기록·정정·취소·미수금(SCR-SETTLE-02)을 구현했다. FE 케이스 12건(SCREEN 6 + ROLE 6)이 모의 모드에서 전부 통과(128건 = 64 × 데스크톱·모바일 뷰포트, skip 0, axe serious·critical 0), 단위 32건 통과(`npm test` 674 통과), 실백엔드 E2E 4건 통과(임시 스키마, 종료 후 정리), `npm run typecheck`·`npm run build` 통과, 메뉴 스펙 28/28(WO-325 병합 후 포함).

**조건(핵심 1건)**: API에 **정산 목록 엔드포인트가 없다**(§5-1). 화면은 승인 대기 API(`GET /approvals/pending?type=SETTLEMENT_CONFIRM`) + 이 브라우저가 확정했거나 번호로 연 정산의 기록(id·표시용 문구만, 금액은 항상 `GET /settlements/{id}` 서버 값) + "정산 번호로 열기"로 대체했다. 다른 사용자가 만든 정산이나 새 브라우저에서는 확정·취소 정산 목록이 비어 있다. 후속 BE 작업(`GET /settlements`)이 필요하다.

## ② 변경 파일 (수정 가능 경로 밖은 사이드바 공유 테스트 2건과 WO 진행 로그뿐)
- 신규 `frontend/src/features/settlement/`: `routes.ts`, `api.ts`, `types.ts`, `rules.ts`, `intent.ts`, `errors.ts`, `registry.ts`, `flash.ts`, `settlement.css`, `pages/SettlementConfirmPage.vue`(SCR-SETTLE-01), `pages/PaymentsPage.vue`(SCR-SETTLE-02), `components/PendingPanel.vue`(정산 확정), `components/SettledPanel.vue`(정산 상세·취소), `components/PaymentPanel.vue`(입금 기록·정정·취소·이력)
- 신규 `tests/frontend/unit/settlement/`(`rules`·`intent`·`types`·`registry`), `tests/frontend/e2e/settlement/`(`settlement_screen.spec.ts`, `support/fakeSettle.ts`, `real/settlement.real.ts`)
- 수정(사이드바 공유 테스트, 수정 직전 재읽기 후 WO-321·322·323이 병합한 값 위에 병합): `tests/frontend/e2e/menu/support/sidebarRule.ts` — `'SCR-SETTLE': 'SETTLEMENT_VIEW'` 한 줄, `W1_SNAPSHOT` SYS_ADMIN 15→14·FARM_MANAGER 22→21·FIELD_WORKER 15→14(FARM_OWNER 25 불변) + 주석 한 줄; `tests/frontend/e2e/menu/menu_screen.spec.ts` — 이름 맵에 `'SCR-SETTLE': '정산 관리'` 한 항목. 이후 WO-325가 SCR-PROFIT을 같은 파일에 병합했고(SYS_ADMIN 13·FIELD_WORKER 13) 두 병합이 모두 남은 상태에서 메뉴 스펙 28/28 통과를 확인했다. 최종 값 대조는 WO-329.
- 수정(WO 로그): `docs/orchestration/wo/WO-324.md` 진행 로그. 보고서 `reports/*-WO-324*`.
- 동결 파일(`shell/**`, `src/api/**`, `core`, `main.py`)·판매 화면 파일(`features/sales/**`)·DDL·matrix/test_cases.csv 변경 0. 판매 화면은 읽기만 했고 복사(`intent`·`errors`·CSS 패턴)해 이 폴더에 두었다. 구현 코드·케이스 약화 없음.

## ③ 실행 명령과 최초 실행 결과
- **구현 전 최초 실행(테스트 우선)**: `cd frontend && PW_PORT=5194 PW_OUTPUT_DIR=../test-results-wo324 PW_JUNIT_FILE=D:/WKS/crop-data-twin-platform/reports/junit-first-WO-324.xml PW_WORKERS=6 npx playwright test ../tests/frontend/e2e/settlement --timeout=8000` → **128건 중 통과 0 · 실패 95 · 오류 33 · skip 0**(`reports/junit-first-WO-324.xml`, 콘솔 `reports/first-run-WO-324.log`). 실패 사유는 정산 라우트·화면 부재. 정직한 단서: 이 실행 도중 순수 모듈 3개(`types.ts`·`intent.ts`·`registry.ts`)가 먼저 만들어졌으나 `routes.ts`와 화면 파일은 없었다. (`--reporter=junit` CLI 옵션으로 한 번 먼저 돌렸으나 JUnit이 표준 출력으로만 나가 저장되지 않아 설정 리포터로 다시 실행했다.) 단위 최초 실행: 4파일 모두 import 실패("no tests")로 `reports/junit-first-WO-324-unit.xml`에 저장.
- 구현 후 첫 실행: 128건 중 106 통과 · 22 실패(고유 11건×2뷰포트). 원인은 모두 테스트 쪽 오류 2종: ① `toContainText`가 `textContent`를 써서 `<dt>`/`<dd>` 사이에 공백이 없는데 정규식에 `\s+`를 썼음 → `\s*`로 수정 ② `page.goto`는 메모리 모의 세션을 끊는데 화면 전환에 사용 → `login(page, url)`로 다시 로그인. 구현 코드 변경 없음, 단언 약화·삭제 없음(정규식은 `\s+`→`\s*`로만 바뀌었고 각 값 앞의 항목 이름은 그대로다). 재실행 → **128 통과 · 0 실패 · 0 skip**(`reports/junit-fe-settlement-WO-324.xml`).
- 단위: `npx vitest run ../tests/frontend/unit/settlement` → 32 통과(`reports/junit-fe-unit-WO-324.xml`); `npm test` → **674 통과**(`reports/junit-fe-unit-WO-324-full.xml`; vitest가 공유 `junit-fe-unit.xml`을 덮어쓰므로 복사본 보관). `npm run typecheck`·`npm run build` 통과.
- 메뉴 스펙: `npx playwright test ../tests/frontend/e2e/menu` → **28 통과**(`reports/junit-fe-menu-WO-324.xml`; 중간에 WO-325가 SCR-PROFIT을 병합하고 이름 맵을 아직 추가하지 않은 순간 6건이 `names[prefix]` 미정의로 실패했으나 그 WO의 병합 완료 후 28/28).
- **실백엔드(드라이버는 저장소 밖 스크래치패드 `w324_real.py`, WO-323과 같은 방식, `PW_PORT=5194`, API 8000)**: 임시 스키마 `test_<hex>` 생성 → 사용자 5(OWNER·SALES_MANAGER·ACCOUNT·FARM_MANAGER·FIELD_WORKER)·작형·수확(판매가능 1,000)을 시드 → `settlement.real.ts` **4건 통과**(0 실패, `reports/junit-fe-real-WO-324.xml`) → 스키마 삭제. 첫 실행에서 1건 실패(시나리오 2: 로그인 요청이 쓰기 기록에 섞임, 테스트 쪽)·나머지 3건은 직렬이라 미실행 → 기록을 비우고 재실행해 4건 통과. 내 스키마 2개(`test_e85a90ce`, `test_f00367e3`)는 정상 종료로 삭제됐다. `python -m app.db.sweep`은 스키마 이름 3개를 표시했으나 모두 내 것이 아니다(내 이름은 위 2개이고 드라이버가 삭제를 출력했다; 병렬 WO의 실행 중 스키마일 수 있어 내가 지우지 않았다). 운영 `farm_db` public 접근 없음.
- 실백엔드 시나리오: ① 회계 담당(ACCOUNT)이 판매확정자(SALES)가 확정한 판매의 정산을 화면에서 확정(수수료 100,000·운송비 50,000 → 서버 계산 1,850,000, 요청 1건 `POST …/settlement 201`) → 서버 GET으로 CONFIRMED·금액 확인 → 판매 확정자(SALES) 본인의 정산 호출은 서버 403 → 입금 1,000,000 기록 → 사유와 함께 900,000으로 정정(`PATCH` 1건) → 950,000 기록 → 미수금 0·완납·입금 기록 비활성, 서버 합계 1,850,000/0 → 입금이 있는 정산 취소 409. ② 회계 담당은 정산 취소 버튼 없음(농장 대표 안내)·API 403, 대표(OWNER)가 사유 필수로 취소 → 서버 CANCELLED·읽기 전용. ③ 월 마감 후 입금 기록 → "입금일 기준 마감, 재오픈 요청" 안내·입력 유지·서버에 입금 0건. ④ FARM_MANAGER·SALES_MANAGER·FIELD_WORKER는 두 화면 직접 URL이 금지 화면으로 가고 정산·입금·승인 요청 0건, FIELD_WORKER가 금액을 보내도 서버 403·응답 금액 키 0.

## ④ TC 통과표 (모의 모드, 데스크톱+모바일 뷰포트)
| TC-ID | 유형 | 결과 | 테스트(요지) |
|---|---|---|---|
| TC-FR-SETTLE-01-06(E2E) | SCREEN | PASS | 사이드바→정산 대기 목록(본인 확정 판매 미노출)→상세→필수 공제 검증→예상 정산금액→확정(더블클릭 요청 1건·키 UUID v4·본문은 공제 3종만)→확정 행·서버 금액·미수금; 공제 합계 초과 차단·서버 422 필드 오류; 응답 분실 재전송 같은 키·마감 월 "판매일 기준·재오픈" 안내·거절 뒤 새 키; 필터(작형·상태)·번호로 연 정산; 빈 상태; 준비 계정 비활성+사유·서버 403 사유 |
| TC-FR-SETTLE-01-07(E2E) | ROLE | PASS | 7역할 각 1테스트: FARM_OWNER·ACCOUNT_MANAGER 진입(메뉴 '정산 관리'), 그 외 5역할 직접 URL 차단·메뉴 없음·요청 0·금액 응답 0 |
| TC-FR-SETTLE-02-06(E2E) | SCREEN | PASS | 번호로 정산 열기→입금 기록 검증(입금액·미래 입금일·결제수단)→저장(더블클릭 1건·키)→이력·합계 갱신; 응답 분실 재시도 같은 키·새 입금 새 키·동일 입금 409 CONFLICT 안내·마감 월 "입금일 기준" 안내; 준비 계정·취소된 정산 비활성+사유; 번호로 열기·빈 상태 |
| TC-FR-SETTLE-02-07(E2E) | ROLE | PASS | 7역할: FARM_OWNER·ACCOUNT_MANAGER만 입금 기록 버튼, 나머지 차단·요청 0 |
| TC-FR-SETTLE-03-04(E2E) | SCREEN | PASS | 정산별 미수금 표(정산금액·입금 합계·미수금=서버 값)·미수/완납/초과/취소 배지·요약 건수; 입금 취소 뒤 서버의 새 미수금; 초과 입금은 저장 허용+경고·미수금 음수 표시·추가 기록 비활성 |
| TC-FR-SETTLE-03-05(E2E) | ROLE | PASS | 7역할: 두 역할만 조회, 나머지 응답 본문 금액·입금 키 0, FIELD_WORKER 화면에 금액 표기 0 |
| TC-FR-SETTLE-04-05(E2E) | SCREEN | PASS | 판매 확정자 본인 정산 확정 비활성+사유, 서버 403 "분리 승인" 메시지 그대로 표시 후 다시 누르면 새 키, 정산 확정자 '본인' 기록, 이 화면은 판매 확정 API를 호출하지 않음 |
| TC-FR-SETTLE-04-06(E2E) | ROLE | PASS | 7역할: FARM_OWNER·ACCOUNT_MANAGER 정산 확정 버튼(보기만 하면 요청 0), 나머지 메뉴 없음·차단 |
| TC-FR-SETTLE-05-07(E2E) | SCREEN | PASS | 정산 취소(사유 필수·삭제 버튼 없음·"삭제가 아닙니다" 안내·더블클릭 1건·키), 취소 건 읽기 전용; 입금이 있으면 비활성+"입금 취소 후 가능"; 그 사이 입금이 생기면 서버 409 CONFLICT 다음 행동 안내; 마감 월·이미 취소됨 안내; 대기 정산 취소; 준비 계정 비활성 |
| TC-FR-SETTLE-05-08(E2E) | ROLE | PASS | 7역할: FARM_OWNER만 취소 버튼, ACCOUNT_MANAGER는 "농장 대표" 안내만, 나머지 차단 |
| TC-FR-SETTLE-06-15(E2E) | SCREEN | PASS | 더보기→입금 수정(변경 없음·사유 필수 검증, 본문 변경 필드+reason+`expected_updated_at`·키·합계 갱신, 초과 시 경고); 동시 수정 409 안내+수정 폼 닫힘·응답 분실 같은 키·마감 월 안내; 입금 취소(사유 필수·삭제 아님·취소 입금 읽기 전용·합계 제외·이미 취소됨 안내) |
| TC-FR-SETTLE-06-16(E2E) | ROLE | PASS | 7역할: 두 역할만 행 더보기의 입금 수정·입금 취소, 나머지 차단·요청 0 |

## ⑤ 설계 공백·불일치·가정 (메인이 PENDING_DECISIONS에 올려 주세요)
1. **정산 목록 API 없음(정지 조건 아님, 보수적 대체)**: 명세 SCR-SETTLE-01은 상태 필터(대기·확정·취소)와 목록, SCR-SETTLE-02는 "정산별 미수금 표"를 요구하나 API 명세·구현(WO-306·307)에는 `GET /approvals/pending`(대기 판매만)과 `GET /settlements/{id}`뿐이고 판매 응답에도 정산 id가 없다. 대체: 대기 목록은 승인 API, 확정·취소 정산은 **이 브라우저가 확정했거나 번호로 연 정산 최대 30건**(`registry.ts`: 농장별 `localStorage`, id·제목·작형·판매금액만 저장, 금액·상태는 매번 서버 조회)과 "정산 번호로 열기"(SCR-SETTLE-02). 한계: 다른 사용자·다른 기기의 정산은 보이지 않는다. **공유 파일 변경 요청(BE 후속 WO)**: `GET /settlements?crop_cycle_id=&status=&limit=&offset=`(SETTLEMENT_VIEW, 항목: `settlement_log_id`, `sales_log_id`, `crop_cycle_id`, 구매처·수량 제목, `sales_amount`, `settlement_amount`, `approval_status`, `paid_total`, `receivable_amount`). 생기면 `registry.ts`와 두 페이지의 `readKnown`만 바꾸면 된다(코드에 `TODO` 표기).
2. **SALES_MANAGER는 SETTLEMENT_CONFIRM은 있고 SETTLEMENT_VIEW가 없다**(시드 permission): 명세는 정산 확정을 FARM_OWNER·ACCOUNT_MANAGER, 조회를 SETTLEMENT_VIEW로 적었다. 두 화면의 라우트 권한을 SETTLEMENT_VIEW로 두어 SALES_MANAGER는 메뉴 없음·차단이다(서버는 확정 호출을 허용하지만 BMD-0017상 판매 확정자와 같은 사람이면 403). 판매 담당이 정산도 할 수 있어야 하면 권한 매트릭스 결정이 필요하다(WO-327 횡단 점검).
3. **정산 "대기" 상태의 의미**: 정산 확정 API가 생성 즉시 CONFIRMED(RESULT-WO-306 §5-2)라 화면의 "대기"는 "확정된 판매 중 아직 정산이 없는 것"(승인 대기 항목)이다. API가 만들 수 없는 PENDING 정산 행(데이터 이관)은 번호로 열면 보이고 SETTLEMENT_CONFIRM 권한으로 취소만 가능하다(확정 API 없음).
4. **정산금액 필드**: 명세 필드표는 `settlement_amount`를 필수·자동계산으로 적었으나 API는 서버 계산이며 본문 값을 읽지 않는다(EG-17). 화면은 "예상 정산금액"(판매금액 − 공제 3종, 소수 둘째 자리 반올림)을 미리 보여 주되 보내지 않고, 확정 뒤 표시는 서버 응답 값이다. 공제 합계가 판매금액을 넘으면 서버 422와 같은 규칙을 화면에서 먼저 막는다.
5. **결제수단 필수**: 명세는 "선택", API(RESULT-WO-307 §5-6)는 필수 → 필수로 구현. 입금일은 명세의 PastOnly를 따라 오늘 이후를 막는다.
6. **판매 확정자 본인 판별**: 승인 항목의 `requested_by`(판매 확정자)와 `/auth/me`의 `app_user_id`를 비교한다. 서버가 본인 건을 목록에서 이미 빼므로 화면의 비활성은 보조 장치이고, 서버 403은 메시지 그대로 표시한다.
7. **준비 계정 판별 불가**: WO-323 §5-5와 같음(`/auth/me`에 계정 유형 없음; ACCOUNT_MANAGE 보유 역할만 사전 비활성+사유, 나머지는 서버 403 사유). 사전 조회 가능하려면 `/auth/me` memberships에 `business_type` 추가 요청(메인 결정).
8. **마감 사전 조회 API 없음(QA-D-056)**: 저장·취소 시 409 CLOSED_PERIOD를 받아 안내한다(정산은 판매 `sold_at` 월, 입금은 `paid_at` 월 문구를 구분). 입력은 유지한다.
9. **한 사이드바 항목에 화면 2개**: nav_menu 시드의 정산 하위 메뉴는 `SCR-SETTLE`('정산 관리') 하나뿐이고 명세 진입점은 "판매 > 정산 > 입금"까지 말한다. 사이드바 항목은 SCR-SETTLE-01(`/settlements`)을 열고 SCR-SETTLE-02(`/settlements/payments`)는 그 화면의 버튼으로 진입한다(WO-323 §5-1과 같은 방식).
10. **SCR-SETTLE-02 필터·KPI 일부 미구현**: 명세 v1.29 개정의 "필터·KPI 신설" 중 KPI는 건수만(정산·미수·완납 건수, 금액 합계는 클라이언트 합산 금지 원칙으로 생략), 02 화면의 상태 필터는 두지 않았다(01 화면에는 작형·상태 필터가 있다). 목록 API가 생기면 함께 구현.
11. **입금 취소 요청에도 Idempotency-Key를 보낸다**: 서버는 이 경로를 멱등 라우트로 두지 않아 키를 무시한다(RESULT-WO-307 §5-8, 두 번째 호출은 409 INVALID_STATE_TRANSITION). WO 규칙(금전 요청 키)에 따라 보내며 무해하다.
12. **중복 입금 방어**: 같은 정산·금액·입금일·결제수단이 10분 안에 또 오면 서버 409 CONFLICT(RESULT-WO-307 §5-5). 화면은 서버 문구를 그대로 보여 주고 입력을 남긴다. 같은 날 같은 금액을 두 번 입금하는 정상 업무는 10분 간격이 필요하다.
13. **입금 정정의 낙관적 잠금**: 입금 `updated_at`이 DB 열이 아니라 감사 시각에서 파생된다(RESULT-WO-307 §5-1). 화면은 읽은 `updated_at`을 `expected_updated_at`으로 보낸다. 열 보강 DDL이 생겨도 필드 이름은 같다.
14. **케이스·명세 표기**: TC-FR-SETTLE-01-06의 원문 대상에 있던 SCR-COMMON-01은 PD-17 재지정으로 빠졌다(로그인은 모든 테스트의 진입 경로로 간접 확인). 명세 일치·API 이름 불일치로 코드를 맞춘 곳은 위 4·5뿐이다.

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- **BE 후속 WO**: `GET /settlements` 목록(위 §5-1). FE는 `features/settlement/registry.ts`·`pages/*.vue`의 `readKnown`/`load`만 교체.
- **`/auth/me` memberships에 계정 유형 추가** 요청(§5-7, WO-323과 중복).
- **WO-325**: 손익 화면의 정산 미수금 링크는 `/settlements/payments?settlement_id=…`로 연결 가능(정산 id를 알 때). **홈 승인 대기 카드(SCR-HOME-PC-01)**: 정산 확정 대기 항목은 `/settlements`로 연결하면 같은 목록이 열린다(항목 선택은 현재 클릭 방식; 필요하면 `?sales_log_id=` 딥링크를 추가할 수 있다).
- **WO-327(횡단 권한)**: 정산 라우트 권한은 SETTLEMENT_VIEW(두 화면), 액션은 SETTLEMENT_CONFIRM·SETTLEMENT_CANCEL·SETTLEMENT_CREATE. SALES_MANAGER 처리(§5-2) 결정 필요.
- 사이드바 병합 결과(내 값): SYS_ADMIN 14·FARM_MANAGER 21·FIELD_WORKER 14·FARM_OWNER 25 → WO-325 병합 후 현재 파일 값은 SYS_ADMIN 13·FARM_MANAGER 21·FIELD_WORKER 13. 최종 대조는 WO-329.
- 공유 `reports/junit-fe-unit.xml`은 vitest 실행마다 덮어써진다(WO별 보관은 복사본 `junit-fe-unit-WO-324*.xml`).

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션. 증거 파일: `reports/junit-first-WO-324.xml`(최초 128건 중 0 통과), `reports/first-run-WO-324.log`, `reports/junit-first-WO-324-unit.xml`(단위 최초 4파일 실패), `reports/junit-fe-settlement-WO-324.xml`(128 통과), `reports/junit-fe-real-WO-324.xml`(실백엔드 4 통과), `reports/junit-fe-menu-WO-324.xml`(28 통과), `reports/junit-fe-unit-WO-324.xml`(단위 32), `reports/junit-fe-unit-WO-324-full.xml`(674).

## ⑧ 남은 일
qa 독립 검증(WO-329 게이트에서 매트릭스 상태·Evidence); §5-1 목록 API 후속 WO와 §5-2·7 결정의 PENDING_DECISIONS 등록; 목록 API 연결 뒤 SCR-SETTLE-02 필터·KPI 보강(§5-10); WO-327에서 정산 라우트 횡단 권한 점검.
