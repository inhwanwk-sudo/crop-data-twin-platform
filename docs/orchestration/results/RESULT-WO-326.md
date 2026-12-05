# RESULT-WO-326 — 월마감·시즌마감·재오픈 화면(SCR-CLOSE-01·02) + 마감 거부 안내 UX

## 1. 요약
**자기보고: PASS (qa 미검증).** SCR-CLOSE-01(월마감/시즌마감 처리)과 SCR-CLOSE-02(마감 재오픈 요청/승인)를 구현하고, 마감 거부(409 CLOSED_PERIOD) 안내를 재사용 컴포넌트 `CloseGuidance.vue`로 만들었다. FE 케이스 9건(SCREEN 3·ROLE 3·WORK-09 3)이 모의 모드에서 전부 통과(40건 × 데스크톱·모바일 뷰포트 = **80건 통과, skip 0**, axe serious·critical 0), 단위 34건 통과(전체 `npm test` 708 통과), `typecheck`·`build` 통과, 메뉴 스펙 28/28(SCR-CLOSE 병합 후), **실백엔드 E2E 6/6 통과**(임시 스키마 `test_<hex>`, 종료 후 정리). 마감 상태는 `GET /farm-businesses/{id}/close-status?month=`(ADR-0177 결정 2)로 미리 읽어 마감된 기간의 실행 버튼을 409 이전에 비활성+사유로 보여 준다. 서버 409는 그대로 안내로 바뀐다(낡은 화면 대비).

설계 그대로 두지 못한 곳은 §5(화면 명세 vs ADR-0178 권한, 미리보기 API 없음, SYS_ADMIN 경로 등)에 모았다.

## 2. 변경 파일 (수정 가능 경로 밖: 공유 테스트 파일 2건만, 아래 명시)
- 신규 `frontend/src/features/close_period/`: `routes.ts`, `types.ts`, `rules.ts`, `intent.ts`, `errors.ts`, `guidance.ts`, `api.ts`, `close_period.css`, `components/CloseGuidance.vue`, `pages/ClosePage.vue`(SCR-CLOSE-01), `pages/ReopenPage.vue`(SCR-CLOSE-02)
- 신규 `tests/frontend/unit/close_period/`: `rules.test.ts`(19), `types.test.ts`(8), `intent.test.ts`(3), `guidance.test.ts`(4)
- 신규 `tests/frontend/e2e/close_period/`: `close_screen.spec.ts`, `work09_closed.spec.ts`, `support/fakeClose.ts`, `real/close_period.real.ts`
- **공유 테스트 파일(재읽기 후 병합, 덮어쓰기 없음)**: `tests/frontend/e2e/menu/support/sidebarRule.ts`(`ROUTE_PERMISSION_BY_NAV_PREFIX`에 `'SCR-CLOSE': 'CLOSE_PERIOD_REOPEN_REQUEST'` 한 줄, 주석 한 줄, `W1_SNAPSHOT`을 `{FARM_OWNER 25, SYS_ADMIN 12, FARM_MANAGER 21, FIELD_WORKER 12}`로), `tests/frontend/e2e/menu/menu_screen.spec.ts`(이름 표에 `'SCR-CLOSE': '마감 관리'` 한 항목)
- 보고서: `reports/junit-first-WO-326.xml`, `reports/junit-first-unit-WO-326.xml`, `reports/junit-fe-WO-326.xml`, `reports/junit-fe-real-WO-326.xml`, `reports/junit-fe-WO-326-menu.xml`, `reports/junit-fe-unit-close_period-WO-326.xml`, `reports/junit-fe-unit-full-WO-326.xml`, `reports/wo326-first-run.log`, `reports/wo326-real-run.log`
- 동결 파일(`shell/**`, `src/api/**`, `core`, `main.py`)·다른 features 폴더·DDL·matrix/test_cases.csv 변경 0. 운영 `farm_db` public 접근 0.

### 화면·라우트 계획 (명세 v1.33 SCR-CLOSE-01·02)
| 화면 | 경로 | 라우트 권한 | 비고 |
|---|---|---|---|
| SCR-CLOSE-01 월마감/시즌마감 | `/close` (Sidebar '마감 관리', `screenPrefix: SCR-CLOSE`) | `CLOSE_PERIOD_REOPEN_REQUEST` (FARM_OWNER, FARM_MANAGER) | 월 마감 카드(연월 조회→상태→확인 창→실행) + 시즌 마감 카드(작형 표·확인 창에 대상 작형·상태) |
| SCR-CLOSE-02 재오픈 요청/승인 | `/close/reopen` (`screenPrefix: SCR-CLOSE-02`) | `CLOSE_PERIOD_REOPEN_REQUEST` **또는** `CLOSE_PERIOD_REOPEN` | 좌 요청 목록 · 우 상세 패널(ADR-0115) · 목록 헤더 '재오픈 요청 작성' |
| 마감 안내 컴포넌트 | `features/close_period/components/CloseGuidance.vue` | — | 다른 화면이 재사용 |

### 역할 × 상태 버튼 표 (`rules.ts`, 단위 테스트 19건 + E2E)
| 동작 | 보이는 역할 | 활성 조건 | 비활성 사유(문구) |
|---|---|---|---|
| 월 마감 실행 | CLOSE_PERIOD_CLOSE(FARM_OWNER) | 열린 월, 정식 계정 | 이미 마감된 기간 / 준비 계정 |
| 시즌 마감 | CLOSE_PERIOD_CLOSE(FARM_OWNER) | SETTLED 작형, 아직 시즌 마감 아님 | 정산완료 상태가 아님(현재 상태 표시) / 준비 계정 |
| 재오픈 요청(링크) | CLOSE_PERIOD_REOPEN_REQUEST(FARM_MANAGER, FARM_OWNER) | 마감된 월·시즌, close_period_id를 알 수 있을 때 | 준비 계정 |
| 재오픈 요청 작성(목록 헤더) | 위와 같음 | 대상 기간이 마감 상태(없으면 '마감되지 않은 기간입니다') | 준비 계정 시 등록 버튼 비활성 |
| 재오픈 승인(상세 패널) | CLOSE_PERIOD_REOPEN(FARM_OWNER, SYS_ADMIN) | 대기 요청 + 요청자≠본인 + 사유 | 본인 요청 / 준비 계정 |
| 반려·취소 | **없음**(2026-09-30 결정) | — | — |
권한이 없는 역할에는 버튼을 숨기고 안내 문구만 둔다(예: FARM_MANAGER: "월 마감은 농장 대표자(FARM_OWNER)만 실행할 수 있습니다"). FIELD_WORKER·SALES_MANAGER·ACCOUNT_MANAGER·CONSULTANT는 메뉴 비노출 + 직접 URL 진입 차단(forbidden) + 마감 API 요청 0. 마감 응답에 금액 필드가 없어 FIELD_WORKER 금액 비노출 항목은 해당 없음(마감 화면 자체가 막힘).

### Idempotency-Key
월 마감·시즌 마감·재오픈 요청·재오픈 승인 4개 쓰기 모두 사용자 동작(의도) 1회에 키 1개(`intent.ts`). 응답 유실·타임아웃·5xx는 **같은 키로 재시도**(확인 창·입력 유지), 성공·4xx는 의도 종료(다음 동작은 새 키). 진행 중 버튼 비활성 + 더블클릭 1회 전송. `409 IDEMPOTENCY_CONFLICT`·`CONCURRENT`성 `INVALID_STATE_TRANSITION`·`CLOSED_PERIOD`는 다음 행동을 안내하고 목록을 새로 읽는다.

## 3. 실행 명령과 **최초 실행** 결과
- **구현 전 최초 실행(실패 증거)**: `PW_PORT=5196 PW_OUTPUT_DIR=../test-results-wo326 PW_JUNIT_FILE=../reports/junit-first-WO-326.xml PW_WORKERS=6 npx playwright test close_period` → **80건 중 74 실패(failures 40 + errors 34) · 6 통과 · skip 0**. 통과한 6건은 구현과 무관하게 기존 화면만 확인하는 케이스다(SCR-WORK-02 읽기 전용·SCR-WORK-M-01 마감 월 입력·TC-FR-WORK-09-04 오프라인 보존·재전송, 각 데스크톱·모바일). 단위: `npx vitest run tests/frontend/unit/close_period` → 4파일 전부 import 실패(구현 없음). 보고서 `reports/junit-first-WO-326.xml`, `reports/junit-first-unit-WO-326.xml`.
- **구현 후**:
  - 단위 `npx vitest run tests/frontend/unit/close_period` → 34 통과. 전체 `npx vitest run` → **708 통과**.
  - `npm run typecheck` 통과, `npm run build` 통과.
  - E2E `PW_PORT=5196 PW_OUTPUT_DIR=../test-results-wo326 PW_JUNIT_FILE=../reports/junit-fe-WO-326.xml PW_WORKERS=6 npx playwright test close_period` → **80 통과(실패 0, skip 0, errors 0)**, axe serious·critical 0(여러 케이스에서 `seriousA11yViolations` 단언).
  - 메뉴 스펙 `npx playwright test menu/menu_screen.spec.ts`(PW_PORT=5196) → **28/28 통과**(SCR-CLOSE 병합 후 규칙·스냅샷 일치).
  - **실백엔드**(저장소 밖 드라이버, `PW_PORT=5196`, API 8000): 임시 스키마 `test_fae3e85c` 생성 → 사용자(OWNER·OWNER2·MANAGER·WORKER·SALES)·농장·2027-03 작업일지·작형 2건(IN_PROGRESS, SETTLED)을 시드 → `real/close_period.real.ts` **6/6 통과** → 스키마 삭제. 첫 시도에서 1건 실패는 테스트 쪽 오류(작형 id는 UUID가 아니라 경로 치환이 안 됨)였고 기대값을 고쳐 재실행(케이스 약화 없음). 보고서 `reports/junit-fe-real-WO-326.xml`.
  - `python -m app.db.sweep`: 고아 `test_*` 48개가 보이나 **내 두 스키마(`test_03a44619`·`test_fae3e85c`)는 없다**. 나머지는 병렬 WO 세션/이전 세션 소유라 `--drop`하지 않았다(§6 메모).

## 4. TC 통과표
케이스는 `test_cases.csv` 현재 행(PD-17 재지정). 테스트 이름에 TC-ID 포함, 케이스당 1역할(QA-D-063). 숫자는 테스트 수(데스크톱 기준; 모바일 뷰포트에서도 동일 통과).

| TC-ID | 결과 | 테스트(모의 모드) |
|---|---|---|
| TC-FR-AUTH-20-06(E2E) SCR-CLOSE-01 | PASS | Sidebar→조회→잠기는 기록 안내→확인 창 닫기(전송 0)→마감 실행·마감됨·재오픈 링크, 서버 순서 규칙 거부 표시 / 연월 검증(전송 전 차단) / 낡은 화면 409 CLOSED_PERIOD→재오픈 요청 링크 / 응답 유실 시 같은 키 재전송(처리 1회) / 더블클릭 1회 / 준비 계정 비활성+사유 (6) |
| TC-FR-AUTH-20-07(E2E) ROLE | PASS | FARM_MANAGER(실행 숨김·안내·재오픈 요청 가능) + FIELD_WORKER·SALES_MANAGER·ACCOUNT_MANAGER·CONSULTANT·SYS_ADMIN(메뉴 비노출·직접 URL 차단·API 0) (6) |
| TC-FR-AUTH-21-04(E2E) SCR-CLOSE-01 시즌 | PASS | 작형 표(SETTLED만 활성, 그 외 사유 표시)→확인 창(대상 작형·상태, 맥락 헤더 전환)→실행→시즌 마감됨 / 낡은 상태 409 INVALID_STATE_TRANSITION / 이미 마감 409 CLOSED_PERIOD / 준비 계정 (4) |
| TC-FR-AUTH-21-05(E2E) ROLE | PASS | FARM_MANAGER(시즌 마감 숨김·재오픈 요청만) / CLOSE_PERIOD_CLOSE 없는 권한 목록이면 버튼 없음 (2) |
| TC-FR-AUTH-22-14(E2E) SCR-CLOSE-02 | PASS | 승인 흐름(사유 필수·승인·목록에서 사라짐·반려/취소 버튼 없음·정정 화면 링크) / 본인 요청 비활성+사유 / 승인 응답 유실 같은 키 / 이미 승인 409 후 목록 갱신 / 요청 작성(링크로 진입·대상 읽기 전용·사유 필수·FARM_MANAGER) / 중복 요청 서버 안내 / 대상 없이 진입→유형·대상 확인→시즌 재오픈 요청 / 재오픈 시 작형 정산완료 복원 (8) |
| TC-FR-AUTH-22-15(E2E) ROLE | PASS | FARM_MANAGER(작성 가능·승인 숨김) / SYS_ADMIN(화면 열림, 목록 호출 0·안내) / FIELD_WORKER·SALES_MANAGER·ACCOUNT_MANAGER·CONSULTANT(차단) / 서버 403 문구 표시 (7) |
| TC-FR-WORK-09-02(E2E) SCR-WORK-01/02/M-01 | PASS | SCR-WORK-01 마감 월 정정 거부 안내→Sidebar→마감 관리→재오픈 요청 작성 / SCR-WORK-02 마감 월 일지 읽기·쓰기 버튼 없음 / SCR-WORK-M-01 마감 월 입력은 전송 실패+재오픈 안내 (3) |
| TC-FR-WORK-09-03(E2E) ROLE | PASS | FIELD_WORKER(관리자·마감 화면 차단, API 0) / FARM_OWNER(정정 거부→타인 요청 승인→정정 저장) / FARM_OWNER 본인 요청은 비활성 (3) |
| TC-FR-WORK-09-04(E2E) OFFLINE | PASS | 오프라인 임시저장→복구 시 마감 월이라 거부(SYNC_FAILED·CLOSED_PERIOD)·입력 보존·자동 재전송 없음→재오픈 뒤 같은 client id로 1건만 |
**실백엔드 E2E(보조 증거, TC 주장 없음)**: ① 월 마감(FARM_OWNER) ② 마감 월 작업일지 정정 거부 안내(FARM_MANAGER, 서버도 409 CLOSED_PERIOD)→재오픈 요청 작성(FM 승인 403 확인) ③ 대표자 승인→월 열림·정정 200 ④ 본인 승인 403 + 다른 대표자 승인 ⑤ 시즌 마감(SETTLED만)→요청→승인→작형 SETTLED 복원 ⑥ FIELD_WORKER·SALES_MANAGER 메뉴 비노출·직접 URL 차단·API 403.

## 5. 설계 공백·불일치 (가정 포함 — 보수적 기본값, PENDING_DECISIONS에 올려 주세요)
1. **월 마감 실행자**: 화면 명세 SCR-CLOSE-01은 "보조: FARM_MANAGER(월 마감 실행)"이지만 ADR-0178 결정 4·Permission seed·TC-FR-AUTH-20-05는 **FARM_OWNER만**이다. ADR·seed를 따랐다(FARM_MANAGER에게는 실행 버튼 숨김+안내). 명세 정정 필요(WO-310 §5-7과 같은 건).
2. **"마감 대상 미리보기(잠기는 기록 수)"**(SCR-CLOSE-01 Secondary Action): 엔드포인트가 없어 만들지 않았다. 대신 잠기는 기록의 종류를 안내 문구로 보여 준다. 필요하면 후속 ADR·API가 필요하다.
3. **Sidebar 진입 권한**: 같은 `SCR-CLOSE` 접두사 하나가 두 화면을 가리키고 `meta.permission`은 코드 1개라, 첫 화면(/close)의 진입 권한을 `CLOSE_PERIOD_REOPEN_REQUEST`(FARM_OWNER·FARM_MANAGER)로 정했다. 결과: SYS_ADMIN(재오픈 승인 보유)은 메뉴에 마감 항목이 없다(직접 URL `/close/reopen`은 열림). 사이드바 스냅샷 변화: SYS_ADMIN 13→12, FIELD_WORKER 13→12(FARM_OWNER 25, FARM_MANAGER 21 불변). 메뉴 항목에 `permission_code`를 두는 대안은 후속 결정.
4. **SYS_ADMIN 승인 경로(ADR-0109)**: 승인 API는 SA를 허용하지만 목록 API `GET /close-periods/reopen-requests`는 `CLOSE_PERIOD_REOPEN_REQUEST`만 허용(WO-310 §5-7)이라 SA는 화면에서 승인할 요청을 볼 수 없다. 화면은 SA에게 목록을 요청하지 않고 안내만 보인다(요청 ID를 직접 입력하는 UI는 명세에 없어 만들지 않음). 목록 API에 `CLOSE_PERIOD_REOPEN` 허용(또는 `/approvals/pending`의 `CLOSE_PERIOD_REOPEN` 소스 연결 — WO-310 §6 메모)이 필요하다.
5. **재오픈 요청의 대상 기간**: 명세는 "대상 기간은 SCR-CLOSE-01 진입점에서 결정, 읽기 전용". 그대로 구현했다(링크 진입 시 읽기 전용). 단 **대상 없이 들어온 경우**(Sidebar에서 바로 `/close/reopen`) 명세에 흐름이 없어, "마감 유형·대상 선택 → 대상 확인(close-status로 마감 여부 확인) → 사유" 폼을 가정으로 두었다(보수적: 마감되지 않은 기간은 전송 전에 막음).
6. **요청자 표시**: 목록 API가 `requested_by`(사용자 id)만 주고 이름이 없다. 화면은 본인이면 '본인', 아니면 '다른 사용자'로 표시한다(id 노출 안 함). 이름 표시가 필요하면 API 확장이 필요하다.
7. **시즌 마감 판별**: `close-status`의 `season_closed_cycles`는 월과 무관한 전체 활성 시즌 마감 목록이다. 작형 상태가 CLOSED인데 활성 시즌 마감 행이 없는 경우(데이터 불일치)는 '-'로 보이고 재오픈 링크가 없다(period id를 알 수 없음).
8. **재오픈 요청 목록의 기간 표시**: 명세 필드표에 '대상 기간'만 있어 월 마감은 `YYYY-MM`, 시즌 마감은 작형 id로 보인다(`periodLabel`).
9. **TC-FR-WORK-09-02/03/04 대상 화면**(SCR-WORK-01·02·M-01)은 다른 WO 소유라 **수정하지 않았다**. 그 화면들은 마감 안내를 문구로만 보인다(기존 테스트가 "링크 없음"을 단언). 케이스 문구("마감 재오픈 절차를 거치도록 안내")는 문구 안내로 충족되고, 이 WO는 그 뒤 절차(Sidebar→SCR-CLOSE-01→SCR-CLOSE-02)가 끊김 없이 이어지는 것을 검증했다. 링크 연결은 §6 방법으로 후속 WO가 한다.
10. **월 마감 순서 규칙**(ADR-0178 결정 3)은 서버가 판정한다. 화면은 선판정하지 않고 서버 `INVALID_STATE_TRANSITION` 문구를 그대로 보여 준다(이전 월 목록을 가져오는 API가 없음).
11. **재오픈 승인 후 안내 링크**: 승인 직후 '작업일지 정정 화면으로 이동'(`/work-logs`, `WORK_PLAN_UPDATE` 보유자만)을 보인다. 명세의 "해당 기록 정정 화면(SCR-WORK-01 등)" 중 가장 일반적인 한 곳만 연결했다.
12. 마감 화면은 PC 전용이다(명세 11번 "모바일 화면 없음"). 모바일 뷰포트 테스트는 반응형(표→카드)과 접근성만 확인한다. 오프라인에서는 PC 화면이 요청을 보내지 못해 네트워크 안내가 뜨고 입력이 남는다(전용 오프라인 모드 없음, 명세 "오프라인: PC 전용").

## 6. 공유 파일 변경 요청·다음 WO 메모
### 6-1. 다른 WO가 마감 안내에 SCR-CLOSE-02 링크를 연결하는 방법 (WO-321·323·324 등, 해당 WO 또는 후속 소규모 WO가 수행)
라우트 확정: **`/close/reopen`**(SCR-CLOSE-02), 쿼리 `?month=YYYY-MM`(월 마감) 또는 `?crop_cycle_id=<id>`(시즌 마감), 선택 `close_period_id`. 화면이 `close-status`로 close_period_id를 스스로 찾아 요청 폼을 연다. 링크는 `CLOSE_PERIOD_REOPEN_REQUEST` 보유자(FARM_MANAGER·FARM_OWNER)에게만 보이고, 나머지 역할에는 "농장 관리자·대표자에게 요청" 문구만 나온다(컴포넌트가 처리).
1. 가장 쉬운 방법(권장): 409 CLOSED_PERIOD를 받는 곳에서
   ```vue
   <CloseGuidance v-if="closed" :month="'2027-04'" />            <!-- 월 마감 -->
   <CloseGuidance v-if="closed" :crop-cycle-id="cycleId" />       <!-- 시즌 마감 -->
   ```
   `import CloseGuidance from '@/features/close_period/components/CloseGuidance.vue'` (자체 CSS 포함, `role="alert"`로 '마감된 기간입니다' + 재오픈 요청 작성 링크). 월은 기록 날짜(`YYYY-MM`)에서 만든다.
2. 링크만 필요하면 `import { reopenRequestPath, isClosedPeriodError } from '@/features/close_period/guidance'` → `reopenRequestPath({ month })`, `isClosedPeriodError(e)`(409 + CLOSED_PERIOD 판별).
3. 기존 `CLOSED_PERIOD_GUIDE` 문구를 쓰는 곳(문구만 있고 링크 없음): `features/cost/errors.ts`, `equipment/errors.ts`, `harvest/errors.ts`, `labor/errors.ts`, `material/errors.ts`, `settlement/errors.ts`, `work_log_admin/errors.ts`, `work_plan/errors.ts`, `sales/errors.ts`, `crop_cycle/errors.ts`, `work_log_mobile/view.ts`(모바일은 FIELD_WORKER라 링크 없이 문구 유지 권장: 마감 화면이 막혀 있음). 각 WO가 자기 폴더에서 위 컴포넌트로 교체한다. 기존 테스트(예: 모바일 "재오픈 링크 없음" 단언)는 바뀐 동작에 맞게 해당 WO가 갱신한다.
4. 사전 비활성(선택): `getCloseStatus(farm, month)`(`close_period/api.ts`)로 기록 월의 `monthly_closed`를 읽어 정정·취소 버튼을 비활성+사유로 바꾼다. 같은 판정 규칙을 서버가 쓰므로(WO-310 패리티 테스트) 안전하다.
### 6-2. 동결 파일 변경 요청
없음. (사이드바 공유 테스트 파일은 §2대로 재읽기 후 병합 — **WO-329 대조 시 최종값**은 이 WO 병합 시점에 FARM_OWNER 25 / SYS_ADMIN 12 / FARM_MANAGER 21 / FIELD_WORKER 12(병렬 WO가 이후 병합하면 달라질 수 있음).)
### 6-3. 기타 메모
- 테스트 도구: `vitest`의 `--outputFile.junit=` 인자는 이 환경에서 무시되어 항상 `reports/junit-fe-unit.xml`을 덮어쓴다(공유). 병렬 WO는 실행 직후 자기 파일로 복사해야 한다. Playwright는 CLI `--reporter=` 를 주면 설정의 JUnit 파일 지정이 무시되므로 쓰지 않는다(`PW_JUNIT_FILE`만 사용).
- 실백엔드 드라이버(저장소 밖)는 API 포트 8000 고정이다. 동시에 둘 이상 실행하면 충돌한다.
- `python -m app.db.sweep`가 고아 48개를 보고한다(내 스키마 아님). 웨이브 종료 시 메인 세션이 병렬 세션이 없을 때 `--drop`으로 정리하기를 권한다.

## 7. Evidence
커밋은 웨이브 종료 시 메인 세션(커밋·푸시 금지 준수). 증거: `reports/junit-first-WO-326.xml`(최초 80건 중 74 실패·6 통과), `reports/junit-first-unit-WO-326.xml`(단위 최초 실패), `reports/junit-fe-WO-326.xml`(80/80 통과), `reports/junit-fe-real-WO-326.xml`(실백엔드 6/6), `reports/junit-fe-WO-326-menu.xml`(메뉴 28/28), `reports/junit-fe-unit-full-WO-326.xml`(단위 708).

## 8. 남은 일
- qa(WO-329 게이트): matrix 상태 갱신(FR-AUTH-20·21·22, FR-WORK-09 FE 케이스), §5의 1·3·4를 PENDING_DECISIONS에 등록(월 마감 실행자 명세 정정, SCR-CLOSE 메뉴 권한, SYS_ADMIN 목록 접근).
- 다른 화면 WO(321~325)의 마감 안내를 §6-1 방법으로 `CloseGuidance`/`reopenRequestPath`에 연결(소규모 후속 WO).
- 마감 미리보기 API(ADR 필요) 결정 시 SCR-CLOSE-01 Secondary Action 추가.
