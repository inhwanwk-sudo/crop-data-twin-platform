# RESULT-WO-424 — 품질 화면 (SCR-QUAL-01 검사 등록·현황·정정, SCR-QUAL-02 등급 변경 요청·승인; FR-QUAL-01~06)

## ① 요약·판정
**PASS(자기보고, qa 미검증).** FE 케이스 12건(TC-FR-QUAL-01-08/09, 02-04/05, 03-04/05, 04-14/15, 05-06/07, 06-06/07) 전부 통과(skip 0). E2E 166건(데스크톱·모바일 폭 각 83) 통과·0 실패, 단위 43건 통과, 메뉴 spec 28/28, 실백엔드 8/8(스펙 파일 2개 분리), `npm run build` 성공, 타입체크의 quality 관련 오류 0, axe serious·critical 0(주요 상태에서 단언), `python -m app.db.sweep` 고아 0. 선실패 JUnit 저장(E2E 166건 전부 오류·통과 0, 단위 3파일 import 실패).

핵심 구현: 승인·반려는 **IdempotentRoute 규약**(의도당 Idempotency-Key 1개, 같은 동작 재시도는 같은 키, 진행 중 비활성이라 더블클릭도 1건), **요청자 본인 승인·반려 비활성+사유('본인이 요청한 건은 승인할 수 없습니다.')와 서버 403**, 준비 계정 사전 비활성+사유, 승인 후 '기존 판매 단가는 바뀌지 않습니다(신규 판매부터 적용)' 안내(상시 고정 문구 + `affects_existing_sales:false` 결과 문구), KPI(수확 기록 원물 기준)와 표본 값('참고(표본 기준)') 분리, 정량 기준 미확정 등급은 '기준 미확정' 표시, 등급 체계는 코드 목록(`/code-details?selectable=true`) 그대로(대분류는 선택지 아님), 마감 409는 `ClosedAwareBanner`(재오픈 요청 링크). 모든 수치(비율)는 숫자 또는 숫자 문자열 모두 파싱(WO-423 발견 반영). 이 화면들에는 금액 필드가 없고 FIELD_WORKER·ACCOUNT_MANAGER·SYS_ADMIN은 QUALITY_VIEW가 없어 메뉴 비노출·직접 URL 차단·품질 요청 0.

## ② 변경 파일 (수정 가능 경로 밖은 WO 허용 공유 테스트 파일 2건뿐)
- 신규 `frontend/src/features/quality/`: `routes.ts`(`/quality` SCR-QUAL, `/quality/grade-changes` SCR-QUAL-02; 둘 다 `QUALITY_VIEW`) · `types.ts` · `rules.ts` · `intent.ts`(settlement와 같은 규칙의 사본) · `errors.ts` · `api.ts` · `quality.css` · `pages/QualityPage.vue` · `pages/GradeChangePage.vue`. 전부 `@trace FR-QUAL-*`. 기존 `master/api.ts`의 `listSelectableByGroup`·`close_period`의 `ClosedAwareBanner`는 import만(수정 없음).
- 신규 `tests/frontend/e2e/quality/`: `quality_screen.spec.ts`(SCR-QUAL-01) · `quality_change_screen.spec.ts`(SCR-QUAL-02) · `quality_role.spec.ts`(ROLE 6건, 케이스당 1역할) · `support/{fakeQuality,helpers}.ts` · `real/{quality,quality_guard}.real.ts`. 신규 `tests/frontend/unit/quality/{rules,types,intent_errors}.test.ts`.
- **공유 테스트 파일(수정 직전 재읽기, WO-421이 먼저 병합한 값 위에 병합)**: `tests/frontend/e2e/menu/support/sidebarRule.ts`(`'SCR-QUAL': 'QUALITY_VIEW'` 행, 스냅샷 SYS_ADMIN 8→7, FIELD_WORKER 11→10, 주석 한 줄; FARM_OWNER 25·FARM_MANAGER 21은 QUALITY_VIEW 보유라 불변), `menu_screen.spec.ts`(`names`에 `'SCR-QUAL': '품질 관리'` 1건). 최종 대조는 WO-429.
- 기록: `docs/orchestration/wo/WO-424.md`(진행 로그만), 이 결과서, `reports/` JUnit·로그(아래). backend/·tests/backend·tests/qa·matrix·test_cases·`database/ddl` 변경 0. 실백엔드 드라이버(저장소 밖, scratchpad): 임시 스키마 생성 → 사용자 4(OWNER·MANAGER·WORKER·CONSULT, 무작위 비밀번호, 프로세스 환경변수만)·농가·작형·수확 1건·거래처 등급 코드(+guard는 검사 행·대기 요청·마감 월) → uvicorn → Playwright → 스키마 DROP.

## ③ 실행 명령과 최초 실행 결과
| 구분 | 명령(요지) | 결과 |
|---|---|---|
| **선실패(단위)** | `npx vitest run tests/frontend/unit/quality`(구현 전) | 3파일 import 실패(테스트 0 실행) → `reports/junit-first-WO-424-unit.xml` |
| **선실패(E2E)** | `PW_PORT=5194 PW_WORKERS=4 PW_OUTPUT_DIR=test-results/WO-424 PW_JUNIT_FILE=../reports/junit-first-WO-424.xml npx playwright test ../tests/frontend/e2e/quality --timeout=2500`(frontend에서; 구현 전) | **166건 오류·0 통과**(화면 없음) → `reports/junit-first-WO-424.xml`, 로그 `reports/first-run-WO-424-fe-e2e.log` |
| 구현 후 E2E | 같은 명령에서 `--timeout` 없이, `PW_WORKERS=3`, `PW_JUNIT_FILE=../reports/junit-fe-WO-424.xml` | 첫 실행 164 통과·2 실패(fake 서버의 등급 체계 검사가 요청 구분 대신 필드명으로 체계를 판정한 **테스트 하네스 결함**, 단언 변경 없이 하네스 수정) → 해당 spec 36/36(`junit-fe-WO-424-rerun.xml`) → 전체 재실행 **166 통과·0 실패·0 skip**(`junit-fe-WO-424.xml`) |
| 단위 | 위 단위 명령 / `npm test`(전체) | 43 통과 (`junit-fe-WO-424-unit.xml`) / 950 통과·**타 WO 2파일 실패**(`unit/storage`·`unit/offline/storage` = 구현 전인 WO-425), `junit-fe-WO-424-unit-full.xml` |
| 메뉴 spec | `PW_PORT=5194 … PW_JUNIT_FILE=../reports/junit-fe-WO-424-menu.xml npx playwright test ../tests/frontend/e2e/menu/menu_screen.spec.ts` | 28/28 |
| 정적 | `npm run typecheck` / `npm run build` | quality 관련 오류 0(전체에는 타 WO storage 테스트의 미해결 import 오류만) / 성공 |
| **실백엔드** | 드라이버 `main`(`quality.real.ts`) / `guard`(`quality_guard.real.ts`), 스펙 파일별 분리, 대문자 `D:\` 경로 | **4/4 + 4/4 통과**, `reports/junit-fe-real-WO-424-quality.xml`·`…-quality_guard.xml`, `python -m app.db.sweep` 고아 **0** |
기록 주의: ① 선실패 E2E 첫 시도는 `timeout`에 걸려 JUnit 없이 끝났고 ② 둘째 시도는 `--reporter` CLI 인자가 JUnit을 덮어 JUnit이 없어 ③ 셋째 시도가 위 최초 JUnit이다(셋 모두 구현 전, 전부 실패). 첫 시도와 셋째 시도 사이에 테이블 셀 순서(`nth`)만 고쳤다(구현 전 확정한 화면 열 구성에 맞춤). 실백엔드 guard 첫 실행은 테스트 자체 결함(로그인 POST를 '쓰기'로 센 단언) 1건으로 실패해 그 단언만 고쳐 재실행했다(의미 보존: 읽기만 하면 쓰기 요청 0). JUnit에 `password` 문자열 0.

## ④ TC 통과표 (12건, `reports/junit-fe-WO-424.xml`; 각 케이스는 두 뷰포트·여러 시나리오)
| TC-ID | 유형 | 검증 내용 요지 | 판정 |
|---|---|---|---|
| 01-08 SCREEN (SCR-QUAL-01) | 진입(작형 선택 전 안내)·등록(요청 본문 필드 일치, 검사기관·성적서번호 없음)·등록 검증(필수·범위·수확일 이전·미래)·서버 필드 오류 표시와 입력 유지·정정(측정값만, 사유 필수, 변경 필드+reason+expected_updated_at)·변경 없음/비운 값 null·취소(사유, 취소됨 표시, 삭제 버튼 0)·대기 요청 있는 검사 취소 비활성+사유와 서버 409 안내·마감 409 재오픈 링크·반응형(가로 넘침 0)·상세 행 작업 | PASS |
| 01-09 ROLE | FO·FM 등록·정정·취소 사용 / SM·CO 조회 전용(폼·쓰기 숨김, 수확 기록 요청 0, 쓰기 0) / AM·FW·SA 메뉴 비노출·직접 URL 차단·품질 요청 0(FW 응답 0) | PASS |
| 02-04 SCREEN | 공식 등급은 공식 체계 4단계만·거래처 등급은 거래처 등급만(대분류·사용 중지 코드 없음, `selectable=true`), 두 등급 따로 등록·따로 표시, 정정 폼에 등급 입력 없음·'등급 변경 요청' 링크는 해당 검사로 | PASS |
| 02-05 ROLE | QUALITY_CREATE 보유(FO·FM)만 등급 고르는 폼, SM·CO·QUALITY_VIEW만 가진 관리자는 폼 숨김, AM·FW·SA 차단 | PASS |
| 03-04 SCREEN | KPI = 수확 기록(원물) 기준(54.8%·3.0%)과 미입력 건수 안내, 표본 값 '참고(표본 기준)' 분리(두 카드에 서로의 값이 섞이지 않음), 수확 기록 없음은 확정값처럼 표시 않고 이유 안내, 등록 후 표본 건수만 증가 | PASS |
| 03-05 ROLE | FO·FM·SM·CO가 KPI·표본 참고값 조회, AM·FW·SA는 화면·quality-rates 요청 0 | PASS |
| 04-14 SCREEN (SCR-QUAL-02) | 승인 대기 목록(status=PENDING, 요청자 표시, 본인 건 포함)·승인(Idempotency-Key UUID v4, 등급 갱신, 기존 판매 단가 불변 안내, 판매 요청 0)·**더블클릭 1건**·응답 유실 후 **같은 키 재전송(처리 1회)**·명확한 거절 뒤 **새 키**·이미 처리된 409/동시 수정 409 안내와 목록 재조회·반려(사유 필수, 사유 전송)·변경 이력(요청자·처리자·상태)·'품질검사 보기'로 갱신된 등급 확인·마감 409 재오픈 링크·변경 요청(구분·새 등급·사유, 현재 등급과 같음 차단, 같은 구분 대기 시 비활성+사유, 서버 409 안내, 없는 검사)·반응형 | PASS |
| 04-15 ROLE | FO·FM 승인·반려 가능, **본인 요청 건 승인·반려 비활성+사유**(눌러도 요청 0), **준비 계정 비활성+사유**, SM·CO 조회 전용(승인·반려·요청 폼 숨김, 쓰기 0), AM·FW·SA 차단 | PASS |
| 05-06 SCREEN | SCR-QUAL-01: 등급이 코드 목록에서 오고 체계별, 등급 코드 생성·삭제 버튼 없음 / SCR-QUAL-02: 새 등급 선택지는 고른 구분의 체계 등급만 | PASS |
| 05-07 ROLE | FO·FM 두 화면에 코드 관리 동작 없음, SM·CO 읽기 전용(라디오·콤보 없음), SYS_ADMIN 포함 AM·FW 차단 | PASS |
| 06-06 SCREEN | 공식 4단계 순서·'기준 미확정' 표시(목록·선택지·상세 패널), 승인된 코드는 표시 없음, 확정 전 값이 아니라는 상시 안내 | PASS |
| 06-07 ROLE | FO·FM은 미확정 등급 선택 가능+표시, SM·CO는 읽기 전용+표시, AM·FW·SA 차단 | PASS |
실백엔드(보조 증거, TC-ID 없음): 등록→KPI 76.0%·4.0%→같은 사용자 요청→본인 승인 UI 비활성+서버 403→다른 사용자 더블클릭 승인(요청 1건·등급 PREMIUM·이력 APPROVED)→거래처 요청 반려(등급 불변·이력 REJECTED), FW 차단(요청 0), CO 서버 403, 정정·취소 반영, 대기 요청 있는 검사 취소 서버 409, 마감 월 승인 서버 409 CLOSED_PERIOD+재오픈 링크.

## ⑤ 설계 공백·불일치(가정 포함)
1. **검사기관·성적서 번호(`inspection_org`·`certificate_no`)**: 명세 v1.15·API §0.0.7 C는 선택 필드지만 백엔드는 DDL 열이 없어 400으로 거부한다(RESULT-WO-405 §5-1). **입력칸을 두지 않았다**(보내면 400, 조용히 버리면 입력 손실). DDL+ADR 후 칸 2개와 본문 2키만 추가하면 된다.
2. **수분율 필수 여부**: 화면 명세는 '선택', API는 `moisture_percent` 필수(400). API를 따라 필수로 표시.
3. **대기 중 등급 변경이 있을 때 측정값 정정**: 명세는 409, 서버는 정정을 허용한다(취소만 409). 서버를 따라 정정은 활성으로 두고 **취소만 비활성+사유**(서버 409 안내도 같은 문구 계열로 표시).
4. **'요청 취소(요청자 본인만)'**: 명세 SCR-QUAL-02 보조 동작에 있으나 API에 등급 변경 요청 취소가 없다 → **만들지 않음**(임의 엔드포인트 금지). 요청자는 승인권자의 반려를 기다려야 한다. 필요하면 API+ADR 후속.
5. **변경 요청 폼 위치**: 명세 '구성요소'는 SCR-QUAL-02에 요청 폼을 두고, Primary Action 문구는 요청을 SCR-QUAL-01이라 적어 서로 다르다. SCR-QUAL-01 행의 '등급 변경 요청' 링크가 `?test=<id>`로 SCR-QUAL-02의 요청 폼을 여는 형태로 구현(QUALITY_CREATE 보유자만).
6. **승인 대기 목록 출처**: 통합 `/approvals/pending`(type 값 문제)이 아니라 명세의 `GET /quality-grade-changes?status=PENDING`을 사용(응답 type 불일치와 무관). 요청자 본인 건도 목록에 보이며(명세: 본인 행에 승인 비활성+안내) 서버 통합 목록은 본인 건을 뺀다.
7. **반려 사유 표시 없음**: 서버가 반려 사유를 `audit_log`에만 저장(RESULT-WO-406 §5-5)해 이력 타임라인에 반려 사유를 보이지 않는다(열 추가 DDL 후 표시 가능).
8. **실 시드와 모의 시드 차이**: 실 시드의 대분류 이름은 '공식등급'·'거래처등급', 4단계 이름은 특·상·보통·등외이고 거래처 등급 코드는 시드에 없다(운영자가 코드 관리에서 추가). 화면은 코드 이름을 그대로 쓰므로 영향 없음(모의는 '규격 외').
9. **등급 이름 조회**: SCR-QUAL-02의 이름·확정 여부는 선택 가능 코드 목록으로 찾고(없으면 이력 행의 코드값으로 대체), 코드 조회 권한이 없는 조회 전용 역할의 실백엔드 동작은 **확인하지 못했다**(모의에서만 확인; 실패해도 코드값으로 표시되도록 처리).
10. **모바일·오프라인**: 두 화면 모두 PC 전용·온라인 전용(명세 '모바일 화면 없음', '오프라인: PC 미지원'). 12건 중 OFFLINE 케이스는 없고, 모바일 OFFLINE 골격은 **해당 없음**(근거: 위 명세, ADR-0009 PC=관리·승인). 좁은 폭(390px) 프로젝트에서도 같은 케이스가 통과하며(한 열, 표 자체 스크롤, 가로 넘침 0) 반응형만 확인.
11. **마감 판정 기준일**: 검사의 `test_date` 월(백엔드와 동일). 마감 상태 사전 조회(`close-status`)는 쓰지 않았고 서버 409가 최종 기준(W4 보충 6 허용).
12. **승인 본문**: 빈 객체 `{}` 전송(선택 필드 comment·expected_updated_at 미사용). 서버 행 잠금으로 보호되고 정정(PATCH)에는 `expected_updated_at`을 보낸다.
13. **금액**: 이 화면들에 금액 필드 없음(비율·수분율만). 비율은 숫자·숫자 문자열 모두 파싱.

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- 공유 파일 변경 요청 없음(shell·api·main 미수정). 홈 화면(MobileHomePage 등)에는 품질 진입점이 없어 변경 요청 대상 아님(품질은 PC 사이드바).
- WO-429: 사이드바 최종값 대조(SCR-QUAL 행, SYS_ADMIN 7·FIELD_WORKER 10은 병렬 WO 병합 순서에 따른 중간값이며 WO-421의 8 위에서 -1). qa: 품질 FE 12건 통과 확인 후 matrix FE·Test 층 갱신(구현자는 수정하지 않음).
- 설계 후속 제안: 위 ⑤-1(2열 DDL+ADR)·⑤-4(요청 취소 API)·⑤-7(반려 사유 열)·API 명세 Extended의 `moisture_percent` 필수 표기·등급 변경 대기 중 정정 허용 여부.
- 케이스 추가 제안(catalog는 qa): 승인·반려 더블클릭 1건, 응답 유실 후 같은 키 재전송, 명확한 거절 후 새 키, 본인 요청 비활성+사유, 준비 계정 비활성+사유 — 모두 `TC-FR-QUAL-04-14/15` 이름 아래 테스트로 이미 존재.

## ⑦ Evidence
`reports/junit-first-WO-424-unit.xml`(3파일 import 실패) · `junit-first-WO-424.xml`(166 오류) · `junit-fe-WO-424.xml`(166 통과) · `junit-fe-WO-424-rerun.xml`(하네스 수정 후 36) · `junit-fe-WO-424-unit.xml`(43) · `junit-fe-WO-424-unit-full.xml`(950, 타 WO 2파일 실패 포함) · `junit-fe-WO-424-menu.xml`(28) · `junit-fe-real-WO-424-quality.xml`·`junit-fe-real-WO-424-quality_guard.xml`(4+4). 커밋은 웨이브 종료 시 메인 세션(이 WO는 커밋·푸시·되돌리기 git 0, matrix·test_cases 수정 0, 운영 `farm_db` public 접근·DDL 0, 비밀 기록 0).

## ⑧ 남은 일
- qa 검증·matrix 상태 갱신(WO-429), 사이드바 최종 대조.
- ⑤-1·4·7 설계 후속 결정 후 해당 칸·동작 추가.
