# RESULT-WO-427 — 외부데이터 출처 표시·시장위험 화면 (SCR-MASTER-04 Extended, SCR-RISK-01, SCR-RISK-M-01)

## ① 요약
**조건부 PASS (자기보고, qa 미검증).** 대상 FE 케이스 16건 전부 통과(skip 0, 데스크톱·모바일 두 프로젝트 모두), 출처 배지 상시 표시 전용 증명(NFR-DATASRC-01) 통과, W1 master e2e 기준선 164 → 164(감소 0), 사이드바 menu 28/28, 단위 47건(신규) 통과, 타입체크·빌드 통과, axe(serious·critical) 0, 실백엔드 3스펙 8/8 통과, 고아 스키마 0. 조건: ① **SCR-NOTIF-01(알림함)에서 시장위험 알림을 눌러 SCR-RISK-M-01로 가는 링크는 이 WO가 만들 수 없다**(`features/notification/rules.ts`가 시장위험 알림을 '열 수 없음'으로 막고 W2 테스트가 그 동작을 단언 — 공유 파일 변경 요청 ⑥-1). M-01은 `?notification_id=` 딥링크(푸시)로 열린다. ② 모바일 OFFLINE 골격 케이스 3건(`RISK-01-13`·`02-10`·`04-09`)과 `DATASRC-02-05`는 '해당 없음' 근거(⑤-13)를 두고, 입력이 있는 곳(PC 폼·재확인 대화상자)에서 입력 보존·재시도·중복 없음을 증명했다.

**구현 범위(화면 ID / FR)**
- SCR-MASTER-04 (FR-DATASRC-01, 02): Extended 필드(이용범위·확인일·제한사항) 활성·필수, 검토 상태 4값 문자 배지, 재확인(PATCH, 변경 전후 + 사유 필수), 사용 금지(사유 필수), 출처 URL http(s) 검증, 조회 전용 역할은 쓰기 버튼 숨김.
- 출처 배지 공통 컴포넌트 `SourceBadge`(출처명·라이선스 유형·검토 상태, 상시 표시): 시장위험 목록 행·상세·등록 폼·정정 폼, 모바일 알림 상세, 레지스트리 목록·상세 (FR-DATASRC-02, NFR-DATASRC-01).
- SCR-RISK-01 (FR-RISK-01, 02, 04): 목록(작물·위험등급 필터, KPI 카드, 좌 목록·우 상세), 기록(내부원가 서버 값 미리 채움·수정 가능, 시장가 수동 입력, 가격 출처 + 출처 메모 필수, PROHIBITED 선택 불가, 높음 저장 확인창 '알림이 발송됩니다'), 판매 결정 남기기(4값), 정정·기록 취소(사유 필수, 변경 전후), 응답 `reference_gap` 표시, 마감 월 안내(재오픈 요청 링크), 알림에서 진입 시 행 강조(`?risk_id=`).
- SCR-RISK-M-01 (FR-RISK-04): `/m/market-risks/:riskId[?notification_id=]` 읽기 전용 카드(위험 요약·가격·출처 배지·기록된 의사결정·'PC에서 의사결정을 기록하세요'), 알림 읽음 처리(W2 클라이언트 재사용), 취소된 기록 안내, 조회 실패 시 온라인 전용 안내 + 다시 시도.
- 라우트: `/market-risk`(meta `screenPrefix` SCR-RISK, `MARKET_RISK_VIEW`) → 사이드바 '시장위험' 항목이 이 화면으로 연결된다. FIELD_WORKER·ACCOUNT_MANAGER·CONSULTANT·SYS_ADMIN은 권한이 없어 메뉴 비노출, URL 직접 진입은 `/forbidden`이고 시장위험·원가·알림 요청이 0건이다(가격·원가·목표가를 가져오지도 않는다).

## ② 변경 파일 (수정 가능 경로 밖 0건 — 공유 파일 예외는 WO 본문에 명시된 것만)
**신규(자기 폴더)**
- `frontend/src/features/market_risk/` : `routes.ts`, `types.ts`, `rules.ts`, `api.ts`, `errors.ts`, `online.ts`, `market_risk.css`, `components/{SourceBadge,SourcePicker,ChangeConfirmDialog,DateField,RiskCreateForm,RiskCorrectForm,RiskDetailPanel}.vue`, `pages/{MarketRiskPage,RiskAlertPage}.vue`
- `tests/frontend/unit/market_risk/{rules,types,source_rules}.test.ts`
- `tests/frontend/e2e/market_risk/{risk_screen,risk_role,risk_offline,datasource_screen,datasource_role,badge_always}.spec.ts`, `support/{fakeRisk,helpers}.ts`, `real/{datasource,market_risk,alert_mobile}.real.ts`
**공유 파일 예외 — `frontend/src/features/master/` (SCR-MASTER-04 Extended, 최소 변경, 수정 직전 `git status`로 다른 WO 변경 없음 확인)**
- `pages/DataSourcePage.vue`: 전면 개편(Extended 필드 활성, 수정·사용 금지 활성, 배지, 오프라인·재시도). 기존 테스트가 쓰는 라벨·버튼 이름('소스 추가', '수정', '사용 금지', '저장', '데이터 소스 목록·상세' 영역)은 유지.
- `api.ts`: `patchSource(id, body, reason)` 1개 추가.
- `rules.ts`: `SOURCE_STATUS_LABEL`을 화면설계명세서 §0.7 값으로 정렬(RESTRICTED_USE '제한 활용' → '제한 사용', APPROVED '승인' → '사용 가능'; 기존 테스트는 이 라벨을 단언하지 않음), Extended용 함수 추가(`emptySourceExt`, `validateSourceExt`, `sourceCreateBodyExt`, `sourceEditFormOf`, `validateSourceEdit`, `sourcePatchOf`, `sourceChangeRows`). **W1 Core 함수(`validateSource`, `sourceCreateBody`, `emptySource`)와 W1 단위 테스트(`unit/master/rules.test.ts`)는 그대로**이다.
- `types.ts`: 변경 없음(필요한 필드가 이미 있음).
**기존 테스트 변경(변경 줄 기록, 약화 아님 — 명세가 뒤집은 부분 + 입력 보강)**
- `tests/frontend/e2e/master/master_crops_sources.spec.ts` `TC-FR-MASTER-03-05-E2E`(SCR-MASTER-04) 한 케이스만:
  1. `수정`·`사용 금지` `toBeDisabled()` → `toBeEnabled()`, `toContainText('MVP-Extended')` → `not.toContainText('MVP-Extended')` (**명세가 뒤집은 부분**: Core v1.33 "Extended 단계에서 활성화", ADR-0075, FR-DATASRC-01 — W1이 '비활성 표시'를 단언했던 바로 그 기능이 이 WO의 구현 대상).
  2. Extended 3필드 `toBeDisabled()` → 필수 검증(`aria-invalid`)과 `toBeEnabled()`, '`Extended 단계에서 활성화`' 문구 단언 삭제.
  3. 입력 보강: 이용범위·확인일·제한사항 입력 3줄 추가, POST 본문 기대값에 3필드 추가(8필드). 나머지(행 4개, 상태 메시지, DELETE/PATCH 없음, axe)는 그대로.
- `tests/frontend/e2e/master/support/masterFake.ts`: POST가 3필드를 저장하고 PATCH(사유 필수)를 받도록 확장(가짜 서버를 WO-410 실제 동작에 맞춤).
- `tests/frontend/e2e/menu/support/sidebarRule.ts`·`menu_screen.spec.ts`(사이드바 공유 테스트): **수정 직전 재읽기 후 병합** — WO-422(SCR-PEST)·WO-423(SCR-DISASTER)가 먼저 병합한 값 위에 `SCR-RISK`(`MARKET_RISK_VIEW`) 1행, 이름표 `'SCR-RISK': '시장위험'`, 스냅샷 `SYS_ADMIN 10 → 9`, `FIELD_WORKER 12 → 11`(FARM_OWNER 25·FARM_MANAGER 21은 권한 보유로 불변)만 더했다. 최종 대조는 WO-429.
- 공유 파일·동결 경로(`shell`, `api`, `main.py`, `core`, backend, tests/backend, tests/qa, docs/design, matrix/test_cases) 변경 **0건**. `docs/orchestration/wo/WO-427.md`(진행 로그)와 이 결과서만 문서로 수정.

## ③ 실행 명령과 최초 실행 결과
모든 Playwright 실행: `cd frontend && PW_PORT=5197 PW_OUTPUT_DIR=test-results/WO-427… PW_JUNIT_FILE=../reports/<이름>.xml npx playwright test …`(CLI `--reporter` 미사용). 실백엔드는 스펙 파일별로 따로 실행(드라이버는 저장소 밖).

| 실행 | JUnit | 결과 |
|---|---|---|
| **선실패(구현 전, 최초 실행)** E2E | `reports/junit-first-WO-427.xml`(로그 `reports/first-run-WO-427.log`) | 134건 중 **실패 124**(failure 115·error 9)·통과 10·skip 0. 통과 10건은 W1 `DataSourcePage`가 이미 만족하던 권한 차단 케이스(`datasource_role` FARM_MANAGER·SALES_MANAGER·ACCOUNT_MANAGER·CONSULTANT·FIELD_WORKER × 2 프로젝트)이고, 나머지는 라우트·화면·컴포넌트 부재 |
| 선실패 단위 | `reports/junit-first-WO-427-unit.xml` | 2 파일 모두 import 실패(모듈 없음) |
| W1 master e2e 기준선(변경 전) | `reports/junit-fe-WO-427-master-baseline.xml` | **164 통과**·0 실패·0 skip(3.7분) |
| 구현 후 첫 E2E | `reports/junit-fe-WO-427-run1.xml` | 134건 중 128 통과·실패 6 — 실행 직후 처음 시작한 6개 테스트가 로그인 후 5초 내 이동하지 못함(`badge_always` 4 + `datasource_role` FARM_OWNER 2, Vite 콜드 스타트에서 6 워커 동시 컴파일). 단독 재실행(10.3초 통과)·재실행에서 통과, 제품 결함 아님 |
| 시장위험 E2E 최종 | `reports/junit-fe-WO-427.xml`(로그 `reports/run-WO-427-final.log`) | **136 통과**·0 실패·0 skip(68 테스트 × 데스크톱·모바일, 55초) |
| 시장위험+master+menu 합산 | `reports/junit-fe-WO-427-combined.xml` | **328 통과**(136 + master 164 + menu 28)·0 실패·0 skip(4.5분) |
| master e2e(변경 후) | `reports/junit-fe-WO-427-master.xml` | **164 통과**(기준선 대비 감소 0) |
| menu e2e(사이드바 병합 후) | `reports/junit-fe-WO-427-menu.xml` | 28/28 통과 |
| 단위(신규) | `reports/junit-fe-unit-WO-427.xml` | market_risk 3파일 47건 통과(master 단위 포함 58건 통과) |
| 단위 전체 | `reports/junit-fe-unit-WO-427-full.xml` | 878 통과, 실패 파일 1개 = `unit/growth/rules.test.ts`(병렬 WO-421의 테스트 선작성, 구현 전 — 이 WO 소관 아님) |
| 타입체크 | — | 이 WO 파일 오류 0. 전체 `npm run typecheck`는 `unit/growth`(WO-421 선작성 테스트의 미구현 모듈) 오류만 남음 |
| 빌드 | — | `npm run build` 통과 |
| 실백엔드 `datasource.real.ts` | `reports/junit-fe-real-WO-427-datasource.xml` | 3/3 통과 |
| 실백엔드 `market_risk.real.ts` | `reports/junit-fe-real-WO-427-market_risk.xml` | 3/3 통과 |
| 실백엔드 `alert_mobile.real.ts` | `reports/junit-fe-real-WO-427-alert_mobile.xml` | 2/2 통과 |
| 고아 스키마 | `python -m app.db.sweep` | `orphan test_* schemas: 0` |

실백엔드는 임시 스키마 `test_<hex>`(`create_dev_schema`, 종료 시 DROP)에서만 실행했고 운영 `farm_db` `public`에는 접근하지 않았다. 사용자 비밀번호는 실행마다 무작위(프로세스 환경변수 `E2E_USERS_JSON`로만 전달, 파일·로그 기록 없음). 실백엔드 첫 실행 중 1회는 시드 사용자의 첫 API 로그인이 401이었고(같은 코드·같은 시드로 재실행 시 재현되지 않음, 원인 미상) 이후 전부 통과 — 참고로만 기록.
JUnit 주의: `junit-first-WO-427*.xml`·`junit-fe-WO-427-run1.xml`은 의도된 실패를 담고 있어 `trace_check`가 FR-DATASRC-01·02를 'Failing'으로 읽는다(`reports/` 전체를 스캔). qa/메인이 낡은 JUnit을 보관 폴더로 옮겨 주세요(W3 선례).

## ④ TC 통과표 (FE 16건 전부 PASS — 건수는 데스크톱·모바일 합산 테스트 수)
| TC | 유형 | 결과 | 검증(스펙·테스트) |
|---|---|---|---|
| TC-FR-DATASRC-01-07 | SCREEN | PASS 4/4 | `datasource_screen`: 4값 배지, Extended 3필드 활성·필수, 재확인 PATCH(변경 전후+사유), 사용 금지(사유), 등록 8필드 본문 |
| TC-FR-DATASRC-01-08 | ROLE | PASS 14/14 | `datasource_role`: 7역할(관리 2 / 조회 4 / FW 차단, 요청 0건) |
| TC-FR-DATASRC-01-10 | ACCEPT | PASS 2/2 | `datasource_screen`: 등록(기본 검토 대기)→검토상태 변경, 사용 금지는 사유 후 적용 |
| TC-FR-DATASRC-02-03 | SCREEN | PASS 6/6 | MASTER-04 배지 4종·사용 금지 안내, RISK-01 목록·상세·정정, RISK-M-01 배지 |
| TC-FR-DATASRC-02-04 | ROLE | PASS 14/14 | 7역할 × (레지스트리 + 시장위험 화면) 배지·차단 |
| TC-FR-DATASRC-02-05 | OFFLINE | PASS 6/6 | MASTER-04 등록·재확인: 연결 없음 차단(사유)·입력 유지·복구 후 1회, 응답 유실 후 재시도 중복 없음 |
| TC-FR-DATASRC-02-07 | ACCEPT | PASS 2/2 | 출처 선택 목록(PROHIBITED 비활성+사유, 제한 사용 경고, 검토 대기 안내), 출처 없이 저장 불가, 서버가 막은 금지 출처 필드 오류 |
| TC-FR-RISK-01-11 | SCREEN | PASS 4/4 | 목록·필터·기록(내부원가 미리 채움·출처 필수)·취소(사유), 마감 월 안내 |
| TC-FR-RISK-01-12 | ROLE | PASS 14/14 | 7역할: FO·SM 기록 버튼, FM 조회 전용, 나머지 차단(메뉴 비노출·요청 0건·가격 키 0) |
| TC-FR-RISK-01-13 | OFFLINE | PASS 6/6 | PC 기록 폼 + 모바일 M-01(⑤-13) |
| TC-FR-RISK-02-08 | SCREEN | PASS 2/2 | 판매 결정 4값, 정정(변경분만+사유), 높음 전환 알림 안내, 마감 월 안내 |
| TC-FR-RISK-02-09 | ROLE | PASS 16/16 | 7역할 + 권한 코드 기준(VIEW만) 쓰기 버튼 숨김 |
| TC-FR-RISK-02-10 | OFFLINE | PASS 8/8 | 기록·정정(대화상자)·M-01: 입력·사유 유지, 응답 유실 후 재시도해도 PATCH 1회·'변경 없음' 오류 없음 |
| TC-FR-RISK-04-07 | SCREEN | PASS 10/10 | 높음 확인창(돌아가기/확인), 알림 진입 행 강조, M-01 카드·읽음 처리·읽은 알림 재처리 없음·취소 기록 |
| TC-FR-RISK-04-08 | ROLE | PASS 14/14 | 7역할 M-01: 3역할 열람(읽기 전용), 4역할 직접 URL 차단·요청 0건 |
| TC-FR-RISK-04-09 | OFFLINE | PASS 6/6 | PC 기록 + M-01 온라인 전용 안내·다시 시도 |
| NFR-DATASRC-01(전용 증명) | — | PASS 8/8 | `badge_always`: 목록 모든 행·상세·폼(선택 후)·정정 폼·M-01·레지스트리 목록·상세에 상호작용 없이 배지가 보이고 `details`·`hidden`·`aria-hidden` 안에 없음, 출처 없는 기록은 '출처 미연결'. 릴리스 게이트 NFR 케이스 행(`NFR-DATASRC-01-01`)의 상태는 qa·W5 |

추가(케이스 외) 증빙: 단위 47건(`rules`·`types`·`source_rules`), 실백엔드 8건(출처 등록→재확인→사용 금지→등록 시 PROHIBITED 선택 불가→시장위험 기록·결정·정정·취소→HIGH 알림 수신자 FO·SM·미수신 FW→모바일 상세 읽음 처리, 서버 값 대조).

## ⑤ 설계 공백·불일치(가정 포함)
1. **[공유 파일 필요] SCR-NOTIF-01 → SCR-RISK-M-01 링크.** `notification/rules.ts` `targetFor`가 `MARKET_RISK_ALERT`를 `{kind:'blocked', EXTENDED_REASON}`으로 돌려주고(W2, ADR-0075 당시 값) `tests/frontend/unit/notification/rules.test.ts`·`e2e/notification/notification.spec.ts`가 그 동작을 단언한다. 서버 푸시의 `url`은 `/notifications`(RESULT-WO-411 ⑤-12 `PUSH_URL`)라 사용자는 알림함에서 '알림 열기'를 눌러야 상세로 간다. → ⑥-1 변경 요청. 그때까지 M-01은 딥링크로 동작하고 테스트는 직접 URL(`?notification_id=`)로 증명했다.
2. **FARM_MANAGER의 시장위험 입력 권한**: 화면설계명세서 SCR-RISK-01은 '주: SALES_MANAGER, FARM_MANAGER, FARM_OWNER 입력'이라 하나 Permission 시드(DDL 18)·RESULT-WO-411은 `MARKET_RISK_CREATE` = FARM_OWNER·SALES_MANAGER, FARM_MANAGER는 VIEW만. **권한 시드를 따랐다**(FARM_MANAGER: 조회 전용, 쓰기 버튼 숨김). 명세 정정은 총괄/설계 후속.
3. **가격 출처 메모(`price_source`)**: 화면 필드표는 '선택'이지만 HG-17·API(`price_source` 필수)에 따라 **필수**로 했고, 출처를 고르면 출처명이 메모에 기본으로 채워진다(비어 있을 때만, 수정 가능). 명세 필드표 정정 대상.
4. **검토 상태 한글 라벨**: W1은 RESTRICTED_USE '제한 활용'·APPROVED '승인'이었으나 화면설계명세서 Core v1.33/Extended v1.15 §0.7과 케이스 `DATASRC-02-07`은 '검토 대기 / 제한 사용 / 사용 가능 / 사용 금지'. **명세를 따라 정렬**(WO 본문의 '승인·제한 사용'과는 '승인'만 다름 — 명세 우선).
5. **PROHIBITED 출처 처리**: 케이스 문구 '선택 목록에서 제외'와 WO '비활성+사유'가 다르다. **별도 비활성 그룹**('사용 금지 출처(선택할 수 없음)')으로 목록에는 두되 선택 불가이며 안내 문구가 항상 보인다(제외의 효과 + 사유 노출). 서버도 400으로 한 번 더 막는다.
6. **위험등급 제안 기준(HG-16)**: 명세는 '참고 차이율에 따른 등급 제안 기준 표시'라 하나 ADR-0056·0107·명세 어디에도 수치 기준이 없다. **임의 기준을 만들지 않고** 차이율(미리보기·서버 값)만 보여 주며 '등급은 직접 고릅니다'로 안내했다(제안 기준은 PENDING 등록 대상).
7. **내부원가 기준(ADR-0107 4항)**: '현금/경영원가 중 사용자가 고른 것'이나 API에 선택 파라미터가 없고 응답은 `basis=MANAGEMENT`뿐 → 화면은 '경영원가 기준'으로만 표시.
8. **차이율 미리보기**: 서버 식 `(원가−시장가)÷시장가×100`, 소수 2자리 half-up(RESULT-WO-411 A-3·A-4)을 정수 연산으로 동일 구현(저장 후에는 서버 값 표시). 명세 구성요소 '참고 차이율'에 대응. 식·반올림 규칙은 설계 문서에 없어 RESULT-WO-411 가정을 따름.
9. **중복 등록 방지**: `POST /market-risks`·`POST /data-sources`는 Idempotency-Key API가 아니다(QA-D-083 미결). 진행 중 버튼 비활성 + 응답이 없는 시도 뒤 재시도 때 **먼저 저장된 항목을 찾는다**(내용 일치 + 첫 시도 전에 없던 id; 스냅샷이 없으면 첫 시도 시각 −120초 이후 생성분). 재확인·정정(PATCH)은 재시도 전에 조회해 이미 같은 값이면 성공으로 본다. 서버 쪽 멱등 키 도입 여부는 QA-D-083(설계 후속).
10. **마감 사전 조회**: `GET /farm-businesses/{id}/close-status`(ADR-0177 §2)는 쓰지 않았다(선택 사항). 서버 409 `CLOSED_PERIOD`를 `ClosedAwareBanner`(재오픈 요청 링크, month·cycle 포함)로 안내 — 기록·정정·취소 3경로 테스트. 마감 기준일은 관찰일(RESULT-WO-411 A-2).
11. **준비 계정(FARM_STARTUP_PREP)**: 시장위험 기록은 금전 입력·승인 동작이 아니라(손익에 반영되지 않는 판단 기록) 사전 비활성을 적용하지 않았다. 필요하면 후속.
12. **FIELD_WORKER(ADR-0176 §2)**: 시드상 FW는 `MARKET_RISK_VIEW`·`CREATE`가 없어 라우트 가드가 막고(메뉴 비노출, `/forbidden`) 화면은 시장위험·원가·알림을 **요청하지도** 가격 키를 받지도 않는다(가짜 서버와 실서버 모두 단언). 파서 `parseRisk(raw, showMoney=false)`는 금액 키를 버리는 이중 방어(단위 테스트).
13. **OFFLINE 골격 케이스 '해당 없음' 근거**: 케이스 문구는 '모바일 — 네트워크 불안정 시 입력 보존·재시도'이나 이 FR들에는 **모바일 입력 화면이 없다** — SCR-RISK-01·SCR-MASTER-04는 PC('오프라인: PC 미지원'), SCR-RISK-M-01은 조회 전용('오프라인: 온라인 전용 [추정]'). 시장위험·출처 기록은 오프라인 큐(outbox)에 넣지 않는다(ADR-0065 취지, 명세 Extended §0.5). 그래서 같은 케이스 ID로 (a) 입력이 있는 PC 폼·재확인 대화상자에서 '연결 없음 → 저장 차단(사유) + 입력·사유 유지 → 복구 후 1회 전송', '네트워크 오류·응답 유실 → 다시 시도해도 1건'을, (b) 모바일 M-01에서 '입력란 없음 + 온라인 전용 안내 + 다시 시도 + 복구 후 열림'을 증명했다. 모바일 큐 테스트는 해당 없음.
14. **역할 케이스의 '모바일' 뷰포트**: PC 화면도 두 프로젝트(데스크톱·390px)에서 같은 테스트로 통과하도록 좁은 화면은 목록·패널을 세로로 쌓고 표를 카드로 바꾼다(PC 화면에 모바일 전용 화면은 없음).
15. **W1 라벨·테스트 영향**: ⑤-4의 라벨 정렬과 ② 기존 테스트 변경(명세가 뒤집은 Extended 비활성 단언)은 의도된 변경이다. 다른 W1 master 단언은 0건 변경.
16. 시장위험 응답 `source`는 서버 코드(`data_source_ext.source_object`)상 `source_id`·`source_name`·`license_type`·`review_status` 4키이고 명세 문구(id 없음)와 다르다 — 화면은 id가 없어도 동작(null 허용).

## ⑥ 공유 파일 변경 요청·다음 WO 메모
1. **[요청 — W2 notification 소유, 총괄] 알림함에서 시장위험 알림 열기**: `frontend/src/features/notification/rules.ts` `targetFor`를 시장위험 알림이면 `{ kind: 'path', path: `/m/market-risks/${n.related_entity_id}?notification_id=${n.notification_id}` }`(단 `can('MARKET_RISK_VIEW')`가 없으면 `NO_PERMISSION_REASON`으로 막기, `related_entity_id`가 null이면 막기)로 바꾸고, `EXTENDED_REASON` 상수와 `NotificationListPage.vue`의 `MVP-Extended` 배지(219행)를 제거. 함께 바꿔야 하는 테스트: `tests/frontend/unit/notification/rules.test.ts`(94행 'market risk is MVP-Extended: blocked'), `tests/frontend/e2e/notification/notification.spec.ts`(146행)와 `support/fakeNotif.ts`. PC 사용자는 `/m/...` 대신 `/market-risk?risk_id=`로 보내는 방안도 가능(명세: 알림에서 진입 시 해당 행 강조) — 결정은 총괄. 이 변경 후 TC-FR-RISK-04-07의 SCR-NOTIF-01 구간 E2E를 추가할 수 있다.
2. **다음 WO 재사용 가능 컴포넌트**(`features/market_risk/components/`): `SourceBadge`(출처 배지), `ChangeConfirmDialog`(변경 전후 + 사유 대화상자 — 정정·취소·사용 금지·확인창 겸용), `DateField`, `SourcePicker`. 외부데이터를 쓰는 새 화면은 `SourceBadge`만 붙이면 NFR-DATASRC-01을 만족한다. WO-429는 사이드바 최종값 대조(스냅샷 SYS_ADMIN 9·FIELD_WORKER 11은 이 시점 값, 병렬 WO가 더 병합할 수 있음).
3. **설계 후속(메인 PENDING 등록 대상)**: ⑤-2(FM 권한 명세 정정), ⑤-3(출처 메모 필수), ⑤-6(등급 제안 기준 수치), ⑤-7(원가 기준 선택), ⑤-9(QA-D-083 멱등 키), `PENDING_REVIEW`·`RESTRICTED_USE` 출처를 시장가 출처로 쓸 수 있는 합격 기준(QA-D-084 — 지금은 선택 가능 + 안내 문구).
4. **케이스 정정·추가 제안(qa)**: `DATASRC-02-07` Expected의 '제한 사용/사용 가능' 라벨은 구현과 일치(변경 불요), '사용 금지 출처는 선택 목록에서 제외' → '선택 불가(비활성+사유)'로 문구 정렬 제안(⑤-5). 추가 케이스 제안: `NEW-RISK-CLOSED-FE-01`(기록·정정·취소 마감 월 안내), `NEW-RISK-READ-FE-01`(알림 읽음 1회), `NEW-DATASRC-RETRY-FE-01`(응답 유실 후 재시도 1건), `NEW-NFR-DATASRC-FE-01`(배지 상시 표시 전수 — 이 WO의 `badge_always`).
5. 낡은 JUnit 보관 이동(③ 주의), `reports/junit-fe-WO-427-*.xml`·`junit-fe-real-WO-427-*.xml` 보관.

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션. 산출물: ③의 JUnit 파일들과 로그(`reports/first-run-WO-427.log`, `run-WO-427-final.log`, `run-WO-427-combined.log`, `run-WO-427-master-baseline.log`), 변경 파일(②). 실백엔드 드라이버(저장소 밖): 임시 스키마 생성·시드·uvicorn·Playwright·DROP을 한 번에 수행(비밀 미기록).

## ⑧ 남은 일
- 총괄: ⑥-1 공유 파일 변경(알림함 링크) 처리 후 SCR-NOTIF-01 구간 테스트 추가 요청, ⑥-3 PENDING 등록.
- qa(WO-429): 사이드바 최종값 대조, matrix 상태 갱신(이 WO는 matrix·test_cases 미수정), 낡은 JUnit 보관, 케이스 정정·추가(⑥-4), 릴리스 게이트 `NFR-DATASRC-01-01`.
- 이 WO 범위 밖(미구현): `close-status` 사전 조회(선택), 준비 계정 사전 비활성(⑤-11), 위험등급 제안 기준 표시(⑤-6).
