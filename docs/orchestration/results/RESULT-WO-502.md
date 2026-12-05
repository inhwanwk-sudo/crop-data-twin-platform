# RESULT-WO-502 — 삭제 금지·사유 입력 화면 규약 전수 (모든 정정·취소 화면) (2026-12-04)

**첫 줄(WO 고유 보고 조건): 규약 위반 화면 없음.** '삭제' 라벨은 허용 목록 근거가 있는 1곳(SCR-WORK-M-01 작성 중 초안 행 제거 5개 버튼)뿐이고, 사유 없이 정정·취소 요청이 전송되는 화면은 감사한 28개 동작 어디에도 없다(소스 전수 R1 정적 점검 포함). 수정 WO 발행이 필요한 규약 위반은 0건이다. 아래 ⑤의 관찰 사항(비위반)과 "전수 범위의 한계"는 반드시 읽을 것.

## ① 요약·판정
**PASS(자기보고, qa 미검증).** FE 4 케이스(`TC-FR-AUTH-05-02·05-03`, `TC-FR-AUTH-25-89·25-90`) 데스크톱·모바일 모두 통과, 인벤토리 59 SCR 전수·R1~R7 파라미터화 감사(드라이버 28개, 동작 29개)·QA-D-083 점검·접근성·실백엔드 6건 통과. 프런트 소스는 수정하지 않았다(수정 가능 경로: 테스트·reports·자기 RESULT뿐).
- 최종 `reports/junit-fe-WO-502.xml`: **604 통과 / 16 skip(사유 기록, 아래) / 0 실패** (xcut_audit 전체, 데스크톱 1280×800 + 모바일 390×844, 워커 3, 7.1분).
- 부정 대조(engine_selftest): 위반을 일부러 만든 가짜 화면에서 R1·R2(미전송 위반·본문 사유 누락)·R4·R5(2종)를 엔진이 **검출**함을 확인 — 녹색 감사가 공허하지 않음을 증명.
- FR-AUTH-05·25는 Done 아님: BE `@trace`·xfail 해소는 WO-436 이후 qa 재검증 몫, 이 WO는 FE 4 케이스만 담당. matrix/test_cases는 수정하지 않았다.

## ② 변경 파일 (수정 가능 경로 밖 0건)
신규 `tests/frontend/e2e/xcut_audit/`: `support/engine.ts`(요청 기록·역할 집합·준비 계정 전환·R1~R7 공통 단언), `support/drivers.ts`(드라이버 28개), `support/inventory.ts`(59 SCR 인벤토리), `audit_rules.spec.ts`(R1~R7 파라미터화), `catalog_cases.spec.ts`(TC 4), `inventory_coverage.spec.ts`(인벤토리 전수·소스 정적 R1·JSON 산출), `dup_submit_audit.spec.ts`(QA-D-083), `a11y_dialogs.spec.ts`(정정·취소 폼 접근성), `engine_selftest.spec.ts`(부정 대조), `audit_real.real.ts` + `real_driver_502.py`(실백엔드). 산출물 `reports/w5_screen_inventory.json`, `reports/junit-*-WO-502*.xml`, 실행 로그. `docs/orchestration/wo/WO-502.md`(진행 로그만), 이 결과서. 작업 트리에서 다른 변경(`tests/nfr/perf/junit_from_env.py` 등)은 이 WO의 것이 아니다.

## ③ 실행 명령과 최초 실행 결과
| 실행 | 파일 | 결과 |
|---|---|---|
| **최초 실행**(xcut_audit 전체, 위 스펙 중 a11y·selftest·실백엔드 제외) | `reports/junit-first-WO-502.xml`, 로그 `reports/first-run-WO-502.log` | 496건: 480 통과·14 skip·**2 실패** — 2건은 화면 결함이 아니라 하니스 오류(카탈로그 25-89의 R4 마감 점검이 필지·구획·임대차 같은 마감과 무관한 리소스까지 돌려 '재오픈 안내 없음'으로 실패). `closable=false` 드라이버를 제외하도록 엔진을 고쳐 해소 |
| 최종 전체 | `reports/junit-fe-WO-502.xml`, 로그 `reports/run-WO-502-final.log` | 620건: **604 통과·16 skip·0 실패** |
| 실백엔드 | `reports/junit-fe-real-WO-502-audit_real.xml`, 로그 `reports/run-WO-502-real.log` | **6/6 통과**(임시 스키마 `test_a0571584`, 종료 시 DROP) |
| 단위 | `reports/junit-WO-502-unit.xml`(vitest 공유 파일 `junit-fe-unit.xml`을 실행 직후 복사) | **1,042 통과** — 기준선 1,042 대비 감소 0 |
| typecheck | — | 프런트 tsc 0 오류. 테스트 tsc 11건은 모두 타 WO 파일의 기존 오류(`node:*` 타입 등), **xcut_audit 0건** |
| build | — | 성공 |
정직 기록: 최초 실행 이전에 데스크톱 단일 프로젝트 하니스 디버그 실행이 2회 있었고(18건 실패 → 전부 하니스 오류로 정정: 마감과 무관한 리소스의 R4, 정산 취소 허용 역할이 대표 단독(ADR-0054)인데 계정 담당도 허용으로 가정, 작업일지 PATCH 사유 키 가정 오류[서버는 `reason`·`change_reason` 둘 다 읽음], FW 담당 필지 범위 밖 행 선택 대기, 순이익 문구 설명문 오탐, 저장 로트 409 시나리오), 그 JUnit(`junit-dev-WO-502.xml`)은 덮어쓰였다. 화면 결함으로 분류해야 할 것을 하니스 탓으로 돌린 항목은 없다(각 정정 사유는 코드 주석·이 표에 근거 기재).
전체 Playwright(WO-429 기준 3,080 통과)는 재실행하지 않았다: 이 WO는 프런트 소스를 바꾸지 않고 신규 스펙만 더했으므로 기존 케이스에 영향이 없다(`xcut_audit`만 7.1분). 기준선 감소 판단은 WO-506의 전체 재실행 몫.
Skip 16건 = R4(마감 409) 점검 8 드라이버 × 2 프로젝트: 월 마감은 작업·투입·비용·판매·정산·입금만 잠그고(ADR-0069/0070/0073) 필지·구획·임대차·초대·역할·인력 단가에는 `CLOSED_PERIOD`가 발생하지 않는다(드라이버 `closable:false`, 사유 주석 기재).
명령: `cd frontend && PW_PORT=5207 PW_WORKERS=3 PW_OUTPUT_DIR=test-results/WO-502 PW_JUNIT_FILE=../reports/junit-fe-WO-502.xml npx playwright test xcut_audit` · 실백엔드 `python tests/frontend/e2e/xcut_audit/real_driver_502.py audit_real.real.ts junit-fe-real-WO-502-audit_real.xml`(잠금 `reports/real-backend-8000.lock` 규약 준수: 실행 중 보유, 종료 시 해제 확인). `python -m app.db.sweep`: 고아 스키마 0.

## ④ TC 통과표
| TC-ID | 유형 | 데스크톱 | 모바일 | 내용 |
|---|---|---|---|---|
| `TC-FR-AUTH-05-02(E2E)` | SCREEN | 통과 | 통과 | SCR-ACCOUNT-01·03(02는 ADR-0117로 01에 흡수): 초대 취소·역할 회수가 삭제 라벨 없이 사유 필수, 기록은 '초대 취소'·'회수됨'으로 남음 |
| `TC-FR-AUTH-05-03(E2E)` | ROLE | 통과 | 통과 | 7개 역할 × 계정 화면 2종: 허용 역할만 동작 활성, 그 밖은 직접 URL 차단, FW 금액 문구 없음 |
| `TC-FR-AUTH-25-89(E2E)` | SCREEN | 통과 | 통과 | SCR-FIELD-01·02, PLAN-01·02, WORK-01, COST-01, HARV-01, SALE-02의 14개 동작: 사유 없으면 전송 0·요청 본문에 사유, 마감 대상 9개 동작(계획 2·작업일지 2·비용 2·수확 2·판매 1)은 409에 재오픈 안내, 필지·구획·임대차 5개 동작은 마감과 무관해 제외 |
| `TC-FR-AUTH-25-90(E2E)` | ROLE | 통과 | 통과 | 위 14개 동작 × 7개 역할: 허용 활성 / 조회 역할 비활성+사유 / 권한 없음 차단 / FW 금액 문구 없음 |
중복 정리: 이 4개 TC-ID를 title에 단 기존 E2E는 `grep` 결과 없음(병합 대상 0). 감사 보조 스펙(`dup_submit_audit` 등)은 PD-19(마지막 JUnit이 이긴다) 오염을 피하려고 TC-ID를 쓰지 않고 `QA-D-083 (WO-502 audit)`·`R#[드라이버]`로 명명했다.

## 화면 인벤토리 (`reports/w5_screen_inventory.json`)
59 SCR 전수(Core 42 중 폐지된 SCR-ACCOUNT-02 포함 + Extended 16 + SCR-MENU-01). 정정·취소·종료·회수·반려·사용중지 동작 77개, 동작 없는 화면 20개(사유 기재: 로그인·홈·조회 전용·등록 전용·폐지 등). `inventory_coverage.spec.ts`가 (a) SCR 59 전수·중복 없음, (b) 라우터의 모든 `screenPrefix`가 인벤토리 화면에 대응, (c) 프런트 `api.ts`가 호출하는 모든 정정·취소·종료·회수·반려·전이 엔드포인트가 인벤토리에 있음, (d) `proof` 파일·`driver` 존재를 강제하므로 새 화면·엔드포인트가 생기면 이 테스트가 실패한다(WO-501의 라우트 가드와 같은 방식).

## R1~R7 결과 행렬 (드라이버 28 = 동작 29; 데스크톱·모바일 모두 통과해야 PASS)
`R1·2·3` = 삭제 라벨 없음·사유 필수(빈·공백 사유 전송 0, 본문에 사유)·취소 후 기록 유지 / `R4` = 마감 409 재오픈 안내·상태 409 설명·성공 표시 없음 / `R5·6` = 7개 역할(허용 활성·조회 숨김 또는 비활성+사유·차단·FW 금액 비노출) / `R7` = 준비 계정 비활성+사유 / `A11Y` = 폼 axe serious·critical 0·사유 라벨·필수 표시·모달 포커스·Esc.

| 드라이버 | 화면 | R1·2·3 | R4 | R5·6 | R7 | A11Y |
|---|---|---|---|---|---|---|
| COST-CANCEL / COST-CORRECT | SCR-COST-01 | PASS | PASS | PASS | PASS | PASS |
| FIELD-END / FIELD-CORRECT / PLOT-CANCEL | SCR-FIELD-01 | PASS | N/A(마감 무관) | PASS | 해당 없음(서버 가드 없음) | PASS |
| LEASE-CANCEL / LEASE-CORRECT | SCR-FIELD-02 | PASS | N/A | PASS | 해당 없음 | PASS |
| PLAN-CANCEL | SCR-PLAN-01 | PASS | PASS | PASS | 해당 없음 | PASS |
| PLAN-EDIT | SCR-PLAN-02 | PASS | PASS | PASS | 해당 없음 | PASS |
| WORK-CANCEL / WORK-CORRECT | SCR-WORK-01 | PASS | PASS | PASS | 해당 없음 | PASS |
| HARVEST-CANCEL / HARVEST-CORRECT | SCR-HARV-01 | PASS | PASS | PASS | 해당 없음 | PASS |
| SALE-CANCEL | SCR-SALE-02 | PASS | PASS | PASS | PASS | PASS |
| SETTLEMENT-CANCEL | SCR-SETTLE-01 | PASS | PASS | PASS | PASS | PASS |
| PAYMENT-CANCEL | SCR-SETTLE-02 | PASS | PASS | PASS | PASS | PASS |
| LABOR-END | SCR-LABOR-01 | PASS | N/A | PASS | 해당 없음 | PASS |
| GROWTH-CANCEL / GROWTH-CORRECT | SCR-GROW-01 | PASS | PASS | PASS | 해당 없음 | PASS |
| PEST-CANCEL / PEST-CORRECT | SCR-PEST-01 | PASS | PASS | PASS | 해당 없음 | PASS |
| DISASTER-CANCEL / DISASTER-CORRECT | SCR-DISASTER-01 | PASS | PASS | PASS | 해당 없음 | PASS |
| QUALITY-CANCEL | SCR-QUAL-01 | PASS | PASS | PASS | 해당 없음 | PASS |
| STORAGE-LOT-CANCEL | SCR-STORE-01 | PASS | PASS | PASS | 해당 없음 | PASS |
| RISK-CANCEL | SCR-RISK-01 | PASS | PASS | PASS | 해당 없음 | PASS |
| INVITATION-CANCEL | SCR-ACCOUNT-03 | PASS | N/A | PASS | 해당 없음 | PASS |
| ROLE-REVOKE | SCR-ACCOUNT-01·SCR-AUTHROLE-01 | PASS | N/A | PASS | 해당 없음 | PASS |
R7은 서버가 `require_operational_account`로 막는 라우트(비용·배분·입금·판매·정산·품질 등급 변경·폐기 승인·마감; `backend/app/modules/*/gates.py`·`router.py` 확인)에만 적용했다. 그 밖 화면은 서버도 준비 계정을 막지 않으므로 FE도 막지 않는 것이 맞다(추측으로 R7을 전 화면에 요구하지 않음). 마감 화면의 준비 계정 비활성은 기존 `close_screen.spec.ts`(TC-FR-AUTH-20-06·21-04)가 증명하고, 품질 등급 변경·폐기 승인 화면의 R7은 이 WO에서 점검하지 않았다(미점검 48동작에 포함, ⑤-6).
R1 정적 소스 점검(전체 `frontend/src/**/*.vue`): 버튼·링크·메뉴 라벨에 '삭제'가 있는 곳은 `WorkLogQuickPage.vue` 5곳(자재·인력·장비·사진 행 삭제 + 사진 신규 삭제)뿐이며 허용 목록 근거는 아래와 같다.

## QA-D-083 점검 (등록 POST 중복 제출)
`dup_submit_audit.spec.ts` 10건 × 2 프로젝트 **전부 통과**(요청 1건, 응답을 지연시킨 상태에서 빠른 두 번 탭): 필지 등록(SCR-FIELD-01)·임대차 계약 등록(SCR-FIELD-02)·표준단가 추가(SCR-LABOR-01)·작업계획 등록(SCR-PLAN-02)·판매 등록(SCR-SALE-01)·생육조사(M-01)·병해충(M-01)·재해(M-01)·폐기 승인 요청(STORE-M-01)·시장위험(SCR-RISK-01). `strict xfail` 사용 0, 후속 화면 수정 요청 0. WO-437이 이미 증명한 품질 등록·저장 입고·수확 모바일(`harvest_mobile.spec.ts`)·자재 행·비용 기타(`cost_register.spec.ts`)는 해당 spec이 계속 증명. **점검하지 못한 등록 화면**: SCR-WORK-M-01(오프라인 큐·client UUID 멱등이 따로 증명됨), SCR-CYCLE-02 작형 등록, SCR-ACCOUNT-03 초대 발송, 기준정보·메뉴 등록 폼 — 후속 점검 후보(WO-506 설계 후속). 서버 `Idempotency-Key` 확장·동일 내용 단시간 중복은 ADR 전제라 다루지 않음.

## 실백엔드 결과 (6건, 요구 5건 이상)
임시 스키마 `test_<hex>`에서 대표 계정으로 실제 화면·실제 API: ① 필지 사용 종료(SCR-FIELD-01) ② 비용 취소(SCR-COST-01) ③ 작업일지 기록 취소(SCR-WORK-01) ④ 판매 취소(SCR-SALE-02) ⑤ 역할 회수(SCR-ACCOUNT-01 구성원·역할) ⑥ 마감 월의 비용 취소(서버 409 `CLOSED_PERIOD` → 재오픈 안내, 기록 불변). 각 흐름에서 R1(삭제 라벨 0)·R2(사유 없으면 전송 0, 쓰기는 정확히 1건)·R3(서버 조회로 기록이 `cancelled_at`·`CANCELLED`·`REVOKED`로 남아 있음, 물리 삭제 없음)를 서버 값으로 확인했다. 실행은 한 번(6/6)이며 `reports/real-backend-8000.lock`은 실행 중에만 있었다.

## ⑤ 설계 공백·불일치(가정 포함)과 관찰 사항
**규약 위반 표(수정 WO 필요): 없음.** 관찰·질문(위반 아님, PPM 판단):
1. **마감 409 뒤 입력 유지**: SCR-COST-01(비용 취소·정정)과 SCR-RISK-01(기록 취소)은 마감 409 안내 후 사유 입력 폼을 닫아 입력한 사유가 사라진다(나머지 14개 동작은 유지). 안내 자체는 재오픈 절차를 포함하므로 규약(R4) 위반은 아님. 일관성 개선 후보(수정 WO가 필요하면 PPM이 발행).
2. **SCR-PLAN-01 '취소 포함' 토글**: 화면 점검 등록부 CG-01은 '취소 포함' 토글을 승인(반영 대기)했으나 구현은 상태 필터 '취소' 선택으로 취소 계획을 다시 본다. 취소 계획은 기록으로 조회 가능하므로 R3는 충족. 토글 명칭을 맞출지는 PPM 판단.
3. **취소 후 다시 볼 경로가 없는 3종**: 구획 취소(SCR-FIELD-01)·저장 로트 취소(SCR-STORE-01)·시장위험 기록 취소(SCR-RISK-01)는 취소 뒤 기본 목록에서 사라지고 '취소 포함' 보기가 없다(필지·임대차·작업일지·비용은 있음). 명세 문구가 이 3종에 '취소 포함 조회'를 요구하는지 확인 필요 — 요구하면 FE 후속 WO(B-3 FE 후보). 서버에서는 기록이 남아 있다(WO-501 증명).
4. **R1 허용 목록(근거)**: `WorkLogQuickPage.vue`의 '자재/인력/장비/사진 N 삭제' 5개 버튼 — 저장 전 입력 폼의 초안 행을 지우는 로컬 동작(레코드·요청 없음). 저장된 레코드의 정정·취소는 SCR-WORK-01/M-01 정정 화면에서 업무 이름으로 처리. 라벨을 '행 제거'로 바꿀지는 PPM 판단(ADR-0057 "D는 업무별 이름"의 적용 범위 확인 요청).
5. **작업일지 PATCH 사유 키**: 화면은 `reason`을 보낸다. WO-501 결과서는 `change_reason`이라 적었지만 서버(`work_log_edit/schemas.py`)가 둘 다 읽으므로 불일치 아님(결과서 문구 정정 권고).
6. **전수 범위의 한계(중요)**: 동작 77개 중 R1~R7 엔진이 직접 감사한 것은 29개(드라이버 28)이다. 나머지 48개는 인벤토리에 올리고 각 화면의 **기존 spec**을 `proof`로 지정했을 뿐 이 엔진의 R1~R7로 재검증하지 않았다(필지 소유자 변경·구획 수정·배정 종료, 작업계획 담당 바꾸기, 자재·인력·장비 투입 정정, 비용 배분·재배분, 판매·입금 수정, 기준정보 사용중지 계열, 메뉴 사용중지, OTP 적용 종료, 자격 검증·등급 변경·폐기 반려, 동의 철회 등). R1은 소스 전수 정적 점검이 전 화면을 덮고, 사유 필수·마감 안내는 각 spec이 이미 증명(WO-437 포함)한다. 드라이버를 더 늘리려면 해당 화면의 fake·셀렉터를 읽어 `drivers.ts`에 항목을 추가하면 된다(엔진은 그대로). WO-506 또는 후속 WO에서 확장 여부 결정 요청.
7. 테스트 가정: 마감 무관 리소스 판정(위 ③), 허용 역할 집합은 DDL 18 시드(`menu/support/seedPermissions.ts`)와 기존 role spec에서 도출, 정산 취소는 대표 단독(ADR-0054, `SETTLEMENT_CANCEL`). 준비 계정 전환은 `/auth/me` 응답의 `business_type`만 바꾸는 테스트 보조(`makePrepAccount`, 가짜 서버 등록 래핑)로 구현 — 실서버 규칙을 새로 만들지 않았다.
8. 새 ADR·DDL·권한·엔드포인트 도입 없음.

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- 동결 파일(`frontend/src/shell/**`·`api/**`·`backend/app/core/**`·`main.py`) 변경 요청 **없음**. 설치 요청 없음.
- FE 후속 수정 요청(B-3 FE) **없음**(규약 위반 0). PPM 판단 필요: ⑤ 1(마감 409 후 입력 유지), 2(CG-01 토글), 3(취소 후 보기 경로 3종), 4(초안 행 라벨).
- WO-506: ① 전체 Playwright 재실행으로 기준선 확인 ② 위 ⑤-6의 미감사 48동작 확장 여부 ③ `xcut_audit`을 PR 단계 E2E에 포함할지(7분) 결정. 실백엔드 스펙은 `real_driver_502.py`로 단독 실행(다른 WO가 8000을 잡고 있으면 대기).
- 실행 팁: R5·R6 테스트는 역할별 로그인 포함이라 느린 머신에서 `test.slow()`가 걸려 있다(QA-D-063 패턴). 준비 계정 점검은 `engine.makePrepAccount`가 `page.route`를 래핑하므로 fake가 `**/api/v1/auth/me`를 문자열로 등록해야 한다.

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션(커밋 전: '구현 완료·Evidence 대기'). JUnit: `reports/junit-first-WO-502.xml`(최초), `reports/junit-fe-WO-502.xml`(최종), `reports/junit-fe-real-WO-502-audit_real.xml`(실백엔드), `reports/junit-WO-502-unit.xml`(단위). 인벤토리 `reports/w5_screen_inventory.json`. matrix 상태 열·`test_cases.csv`는 수정하지 않음(qa 소유).

## ⑧ 남은 일
qa 독립 재실행·matrix 반영(FR-AUTH-05·25 FE 4 케이스 Evidence), PPM 판단 4건(⑤), 미감사 48동작 확장 여부, QA-D-083 미점검 등록 화면 4종 점검, 전체 Playwright 기준선 확인(WO-506).
