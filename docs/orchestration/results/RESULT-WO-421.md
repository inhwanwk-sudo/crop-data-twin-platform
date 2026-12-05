# RESULT-WO-421 — 생육조사 화면 (SCR-GROW-M-01 · SCR-GROW-01 · SCR-GROW-02)

## ① 요약·판정
**자기보고: PASS(qa 미검증).** FE 케이스 13건 전부 통과(skip 0). 모의 모드 Playwright `tests/frontend/e2e/growth` **108 실행 108 통과**(데스크톱 1280x800 + 모바일 390x844 두 프로젝트, 54 시나리오×2), 단위 `tests/frontend/unit/growth` 29 통과(전체 단위 907 통과; 전체 실행의 실패 3파일은 병렬 WO-424의 `tests/.../unit/quality`로 구현 전 상태 — 이 WO와 무관), axe serious·critical 0(스펙 안에서 단언), 빌드 통과, 타입체크의 growth 관련 오류 0, 실백엔드 E2E 2 스펙 **5 통과**(임시 스키마, 스펙 파일별 분리 실행, `python -m app.db.sweep` 고아 0), 메뉴 공유 스펙 28/28, 선실패 JUnit 저장.
- **SCR-GROW-M-01 `/m/growth/new`(GROWTH_CREATE)**: 작형(최근 사용 사전선택)·조사일(기본 오늘, 미래 불가)·생육단계(`GET /growth-stages`)·측정값 7종(초장·분얼수·엽색·출수일·출수율·등숙상태·도복여부)·측정 방법(`extra_data.measure_method`), 하단 고정 저장(44px+, 본문 16px+). 측정값 0개면 저장 비활성+'측정값을 1개 이상 입력하세요'. 선택한 단계의 **필수 항목은 서버 목록(`required_fields`)대로 '필수(잠정)' 글자 배지**로 표시하고 화면에 '단계별 필수 항목은 잠정 기준입니다' 안내를 둔다. 판정은 서버: 422 `REQUIRED_BY_STAGE`/`OUT_OF_RANGE`는 해당 필드 아래(필수 누락 문구는 필드 라벨로 바꿔 표시), 400 `AT_LEAST_ONE_REQUIRED`(7필드 동일 메시지)는 한 번만 표시. 저장 뒤 사진(카메라 우선, `MOBILE`, 5장, 사진마다 새 `Idempotency-Key`, 실패 시 같은 키로 재전송, 기본 description '생육조사 현장 사진' — WO-422와 같은 규칙). 온라인 전용(ADR-0065): 오프라인이면 저장·사진 비활성+사유, 입력 유지(메모리+sessionStorage), 큐 없음, 응답 유실 뒤 재시도는 먼저 기록 존재를 확인해 중복 0.
- **SCR-GROW-01 `/growth`(GROWTH_VIEW)**: 필터(작형·기간=서버, 생육단계=불러온 목록), 날짜 오름차순 시계열 목록(취소 제외, 열은 명세 필드표 그대로 + 상태), 우측 상세 패널. 생성 버튼 없음. 정정(사유 필수, 바뀐 필드+reason+`expected_updated_at`만 PATCH, 정정 뒤에도 측정값 1개 이상), `생육조사 취소`(사유 필수, 삭제 버튼 없음, 취소 행 회색·`취소됨`), 사진 보기·추가(PhotoReviewModal 패턴: PC 3장·전체 5장 사전 안내, 서버 409 최종), `작형 요약 보기`. 마감: `GET /farm-businesses/{id}/close-status`로 미리 조회해 정정·취소를 사유와 함께 비활성(재오픈 요청 링크), 서버 409 `CLOSED_PERIOD`가 최종(ClosedAwareBanner 재사용). 동시 수정 409 → `새로 불러오기`. CONSULTANT는 조회만(정정·취소 컨트롤 없음, 사진은 보기만).
- **SCR-GROW-02 `/growth/summary?crop_cycle_id=`(GROWTH_VIEW)**: 작형 선택 → 생육 추이(초장·분얼수 SVG 그래프+같은 값의 표), 생육단계 타임라인, 수확 합계 카드(HARVEST_VIEW 없으면 카드 숨김), 품질 요약 카드(QUALITY_VIEW 없으면 숨김), 고정 문구 '참고자료이며 예측값이 아닙니다'. 서버 값만 표시(계산·예측 없음, 금액 키 없음). 수확·품질 없음은 오류가 아니라 '수확 기록이 없습니다'/'품질검사 기록이 없습니다', 값이 null이면 '없음'(NULL-safe).
- **FIELD_WORKER와 PC 화면(등록부 GG-05 "접근 없음")**: `/growth`·`/growth/summary` 직접 진입은 모바일 `/m/growth/new`로 보내고 PC 목록·요약 요청은 0(WO-422와 같은 규칙). 관리자 역할을 함께 가진 사용자는 PC 화면을 쓴다.

## ② 변경 파일 (수정 가능 경로 밖: 사이드바 공유 테스트 2건·WO 문서 1건뿐, 모두 WO 본문이 허용)
- 신규 `frontend/src/features/growth/`: `routes.ts`, `types.ts`, `rules.ts`, `errors.ts`, `api.ts`, `growth.css`, `components/GrowthFields.vue`·`GrowthPhotoModal.vue`, `pages/GrowthQuickPage.vue`·`GrowthPage.vue`·`GrowthSummaryPage.vue`
- 신규 `tests/frontend/e2e/growth/`: `support/fakeGrowth.ts`·`support/helpers.ts`, `growth_mobile.spec.ts`·`growth_screen.spec.ts`·`growth_summary.spec.ts`, `real/growth_worker.real.ts`·`real/growth_manager.real.ts`
- 신규 `tests/frontend/unit/growth/rules.test.ts`
- 공유 테스트(수정 직전 재읽기, 병렬 WO 값 보존): `tests/frontend/e2e/menu/support/sidebarRule.ts`(`'SCR-GROW': 'GROWTH_VIEW'` 행 + 주석; `W1_SNAPSHOT.SYS_ADMIN` 9→8, FARM_OWNER 25·FARM_MANAGER 21·FIELD_WORKER 11 불변 — 모두 GROWTH_VIEW 보유. 읽은 시점 값은 WO-422·423·427 병합분), `tests/frontend/e2e/menu/menu_screen.spec.ts`(`names`에 `'SCR-GROW': '생육 관리'`)
- `docs/orchestration/wo/WO-421.md`(상태·진행 로그만), 이 결과서, `reports/` 하위 JUnit·로그. `frontend/src/shell`·`src/api`·`main.py`·`backend/`·`tests/backend`·`tests/qa`·DDL·matrix/test_cases.csv 변경 없음. 실백엔드 구동 스크립트(`w421_real.py`)는 저장소 밖(scratchpad).

## ③ 실행 명령과 최초 실행 결과
| 구분 | 명령 | 결과 |
|---|---|---|
| **선실패(구현 전 최초)** Playwright | `PW_PORT=5191 PW_OUTPUT_DIR=../test-results/WO-421 PW_JUNIT_FILE=../reports/junit-first-WO-421.xml PW_WORKERS=6 npx playwright test ../tests/frontend/e2e/growth --timeout=12000` | **108 실행 전부 실패**(실패 100·오류 8·skip 0; `/growth`·`/m/growth/new` 라우트 없음; 시간 절약용으로 `--timeout=12000`) → `reports/junit-first-WO-421.xml`, 로그 `reports/first-run-WO-421.log` |
| **선실패** 단위 | `npx vitest run ../tests/frontend/unit/growth` | 1파일 수집 실패(모듈 없음) → `reports/junit-first-WO-421-unit.xml` |
| 구현 후 1차 | 같은 Playwright 명령(기본 timeout, `PW_WORKERS=4`) | 102 통과·6 실패(=3 케이스×2). 원인은 모두 **테스트 쪽**: ① 모의 서버가 UTF-8 multipart를 latin1로 읽어 description이 깨져 보임, ② `has:` 안쪽 로케이터를 폼 기준으로 만들어 못 찾음. 구현·단언 약화 없음(로케이터·디코딩만 수정) |
| **최종** Playwright | 같은 명령(`PW_JUNIT_FILE=../reports/junit-fe-WO-421.xml`) | **108 통과·0 실패·0 skip** |
| 단위 | `npx vitest run ../tests/frontend/unit/growth`(→ `reports/junit-fe-WO-421-unit.xml` 복사), 전체 `npx vitest run`(→ `junit-fe-WO-421-unit-full.xml` 복사) | growth 29 통과, 전체 907 통과(실패 3파일은 WO-424 quality, 구현 전) |
| 실백엔드 | 드라이버(저장소 밖): 임시 스키마 `test_<hex>` 생성 → 일회용 사용자(FO·FM·FW·CO·SM)·농가·필지·작형 2·FW 배정·마감 월(2026-03) 기록+`close_period` 시드(비밀번호는 프로세스 환경변수 `E2E_USERS_JSON`만) → uvicorn → 스펙 파일 1개 → 종료 후 스키마 DROP. `growth_worker.real.ts` 2 통과(`reports/junit-fe-real-WO-421-growth_worker.xml`), `growth_manager.real.ts` 3 통과(`reports/junit-fe-real-WO-421-growth_manager.xml`). 종료 후 `python -m app.db.sweep` → **orphan test_* schemas: 0**. 운영 `farm_db` public 접근 없음. 첫 시도 실패 3회는 테스트 쪽(시드 기록 포함으로 건수 기대 오류, `moneyKeys`가 `heading_rate_pct`를 금액 키로 오탐, 목록 로드 대기 누락) |
| 정적 | `npm run typecheck` | growth 파일 오류 0(저장소 전체 오류는 병렬 WO-424 파일 몫) |
| 빌드 | `npm run build` | 통과 |
| 사이드바 공유 | `PW_WORKERS=2 PW_PORT=5191 PW_OUTPUT_DIR=../test-results/WO-421 PW_JUNIT_FILE=../reports/junit-fe-WO-421-menu.xml npx playwright test ../tests/frontend/e2e/menu/menu_screen.spec.ts` | **28 통과** |
JUnit에 접속 문자열·비밀번호 없음. `PW_JUNIT_FILE`만 사용(`--reporter` CLI 인자 미사용; 실백엔드 드라이버의 `--reporter=list`는 콘솔용이며 설정 파일의 junit 리포터가 저장). 한도 중단(19:00 리셋) 뒤 재개했고 선실패 JUnit은 중단 전 구현 전 상태에서 확보한 것이다.

## ④ TC 통과표 (13/13, 파일 `tests/frontend/e2e/growth/`)
| TC-ID | 결과 | 테스트(스펙) |
|---|---|---|
| TC-FR-GROW-01-11 (SCREEN: M-01 → 01) | 통과 | `growth_mobile` 입력·저장·사진 → Sidebar → 목록, `growth_screen` Sidebar → 목록(날짜순)·행 → 상세 → 작형 요약 보기 |
| TC-FR-GROW-01-12 (ROLE) | 통과 | `growth_screen` 역할별 1케이스: FARM_OWNER·FARM_MANAGER(전 컨트롤), CONSULTANT(조회만), FIELD_WORKER(PC → 모바일 이동, PC 목록 요청 0), SYS_ADMIN·SALES_MANAGER·ACCOUNT_MANAGER(메뉴 비노출·직접 URL 3종 권한 없음·요청 0) |
| TC-FR-GROW-01-13 (OFFLINE) | 통과 | `growth_mobile` 오프라인 저장 차단·입력 유지·복구 후 1건, 응답 유실 재시도 중복 0 |
| TC-FR-GROW-01-15 (ACCEPT) | 통과 | `growth_mobile` 모바일 입력값이 요청 본문(승인된 필드만)·PC 목록 열에 그대로 |
| TC-FR-GROW-02-04 (SCREEN: 02) | 통과 | `growth_summary` 목록 → 요약 3카드 나란히(서버 값 그대로, 예측·금액 없음), 작형 전환, NULL-safe 2종 |
| TC-FR-GROW-02-05 (ROLE) | 통과 | `growth_screen` FO·FM·CO 카드별 권한(수확·품질 카드 숨김), FW는 모바일로 이동·요약 요청 0 |
| TC-FR-GROW-02-06 (OFFLINE) | 통과 | `growth_summary` — **'해당 없음' 근거는 ⑤-4** |
| TC-FR-GROW-03-04 (SCREEN: M-01) | 통과 | `growth_mobile` 작형·조사일·단계 필수 안내(필드 아래), 측정값 0개 저장 비활성+안내, 형식 오류 |
| TC-FR-GROW-03-05 (ROLE) | 통과 | `growth_screen` FO·FM·FW 저장 가능·금액 필드 없음, CO·SA·SM·AM 막힘·요청 0 |
| TC-FR-GROW-03-06 (OFFLINE) | 통과 | `growth_mobile` 오류 난 입력도 끊긴 동안 유지·복구 후 1건, 화면 이동 후 복귀 시 쓰던 값 복원 — ⑤-4 |
| TC-FR-GROW-04-04 (SCREEN) | 통과 | `growth_mobile` 단계별 필수 배지(잠정)·서버 422(필수 누락·출수율 범위) 필드 옆, `growth_screen` PC 정정 폼에서 같은 규칙 |
| TC-FR-GROW-04-05 (ROLE) | 통과 | `growth_screen` FM(필수 배지·정정 폼), CO(폼·배지 없음), FW(PC 정정 없음, 모바일에서만 배지) |
| TC-FR-GROW-04-06 (OFFLINE) | 통과 | `growth_mobile` 출수기 입력이 끊긴 동안 유지·복구 후 한 번만 전송 — ⑤-4 |

추가 테스트(케이스 없음): 필터(서버/불러온 목록), 정정 본문(변경분만)·변경 없음·측정값 0개 차단, 동시 수정 409, 취소 흐름, 마감 사전 조회 비활성+서버 409 최종, 사진(PC 3장·키·Blob 썸네일·Esc, 모바일 재전송 같은 키·5장), 목록 조회 실패, 터치 목표·글자 크기, FW 금액 키 0, 단위 29건(규칙·본문·초안·정정 권한·파서 NULL-safe·차트 점).

## ⑤ 설계 공백·불일치(가정 포함)
1. **사진 `description` 필수**: 서버(WO-401)는 필수, 화면 명세 M-01 필드표에는 없다. WO-422와 같이 화면이 기본값 `생육조사 현장 사진`을 보낸다(PC는 입력 시 그 값). 명세 개정 또는 서버 선택화 필요(설계 후속).
2. **FIELD_WORKER의 '본인 기록 정정'**: WO 본문은 "모바일에서 본인 기록만 정정", 명세 M-01은 "수정·취소는 SCR-GROW-01 소관", SCR-GROW-01은 "FIELD_WORKER 접근 없음(GG-05)"이라 **모바일 정정 화면의 명세가 없다**. 임의로 만들지 않았고, PC 화면은 FW 전용 사용자를 모바일 입력으로 보낸다. 대신 PC 정정 규칙 함수(`correctionAccess`)에 'FW 역할만 가진 사용자는 본인 작성분만, 아니면 비활성+사유'를 넣고 단위 테스트했다(실제 경로에서는 FW 전용이 PC 화면에 못 들어와 도달하지 않음). 모바일 본인 정정 화면이 필요하면 명세 개정(설계 후속).
3. **측정 항목 수**: 명세 필드표는 '측정값 4종', 서버·ADR-0056은 7종(+등숙상태·도복여부·출수율). 서버·ADR을 따라 7종을 모두 입력 대상으로 했다(명세 v1.7이 추가 필드를 적고 있어 문구만 낡은 것으로 해석).
4. **OFFLINE 골격 케이스(02-06·03-06·04-06·01-13)와 '해당 없음' 근거**: 생육조사는 ADR-0065에 따라 오프라인 큐가 없는 **온라인 전용**이라 "네트워크 불안정 시 입력 보존·재시도·복구 후 전송"만 의미가 있다. 01-13·03-06·04-06은 입력 유지·저장 차단·복구 후 한 번만 전송(중복 0)으로 검증했다. **02-06은 SCR-GROW-02가 PC 조회 화면이고 모바일 입력이 없어(명세 '오프라인: PC 미지원') 입력 보존 대상이 없다** — 이미 불러온 값이 끊겨도 남고, 새로 읽기 실패 시 안내+`다시 조회`, 복구 후 표시, 쓰기·큐 0으로 대체 검증했다. qa 재정의 필요 여부는 qa 판단.
5. **목록 응답 호출 방식**: `GET /growth-observations`는 작형 또는 농가가 필요하므로 진입 시 활성 농가 전체를 읽고, 작형·기간은 서버 조회, 생육단계는 불러온 목록에서 거른다(서버 단계 필터 없음, 화면에 안내). 100건 단위 페이지.
6. **마감 사전 조회**: `close-status`는 CROP_CYCLE_VIEW가 필요해 실패하면 '모름(=막지 않음)'으로 두고 서버 409가 최종이다. 사전 조회는 GROWTH_CREATE 보유자에게만 한다.
7. **품질 현황 보기 링크**: SCR-QUAL-01(WO-424) 라우트 `/quality`가 아직 없을 수 있어, 해석되지 않으면 비활성+사유('품질 화면이 아직 제공되지 않습니다')로 둔다. 라우트가 생기면 자동으로 링크가 된다(WO-429 확인).
8. **저장 뒤 이동**: 명세는 "저장 → SCR-HOME-M-01"이나 사진 추가가 "같은 화면에서 계속"이라 WO-422와 같이 저장 후 같은 화면에서 사진을 올리고 `홈으로`·`새 기록 입력` 버튼을 둔다.
9. **기타 가정**: 조사일 미래 불가, 출수일은 조사일 이후 불가(명세 '조사일 이전'), 출수율 0~100·단계 필수표는 서버 판정(클라이언트는 형식만, 서버 값 `required_fields`로 배지만 표시). 사이드바 표시명은 시드의 '생육 관리'. 취소 시 사진은 서버가 유지(화면은 취소 행에 사진 추가 차단). 새 테이블·엔드포인트·권한 코드·상태 값 도입 없음. 정지 조건 해당 없음.
10. **저장소 위생**: 실백엔드 첫 실행들의 실패 3회는 테스트 쪽 수정으로 해소(⑤ 위 표). 선실패 Playwright 실행은 시간 단축을 위해 `--timeout=12000`을 주었다(결과 판정에 영향 없음, 전부 라우트 부재).

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- `frontend/src/shell`(동결): FIELD_WORKER에게 `SCR-GROW` 메뉴를 숨기려면 route meta의 제외 역할 개념 또는 `nav_menu.permission_code` 사용이 필요(WO-422 ①과 동일). 지금은 `/growth` 진입 시 모바일 화면으로 안내.
- `frontend/src/features/home/pages/MobileHomePage.vue`: `생육조사` 빠른 입력을 `/m/growth/new`로 연결(WO-429 점검, WO-422 ②와 동일).
- 다음: WO-429(Extended 게이트)가 `sidebarRule.ts` 최종 값, 02-06·04-06 'OFFLINE' 해석, SCR-GROW-02 → SCR-QUAL-01 링크를 확인.

## ⑦ Evidence
`reports/junit-first-WO-421.xml`(선실패 108: 실패 100·오류 8), `reports/junit-first-WO-421-unit.xml`, `reports/junit-fe-WO-421.xml`(최종 108 통과), `reports/junit-fe-WO-421-unit.xml`·`junit-fe-WO-421-unit-full.xml`, `reports/junit-fe-real-WO-421-growth_worker.xml`·`junit-fe-real-WO-421-growth_manager.xml`, `reports/junit-fe-WO-421-menu.xml`, 로그 `reports/first-run-WO-421.log`·`run-WO-421.log`·`real-run-WO-421-*.log`. 커밋은 웨이브 종료 시 메인 세션(이 WO는 커밋·푸시·되돌리기 git 0, 운영 DB 쓰기 0).

## ⑧ 남은 일
- qa(WO-429): 매트릭스 FE 층 갱신, OFFLINE 4건 해석 확인, `sidebarRule.ts` 최종 대조.
- 설계 후속: 사진 `description` 필수 여부, FW 모바일 본인 정정 화면 유무, 명세의 측정값 4종 문구, FW의 메뉴 비노출 방식, 홈의 생육조사 진입.
- 실백엔드로 확인한 것은 위 2 스펙의 시나리오뿐이다(FW 입력·422 2종·사진·PC 진입 이동·CO/SM 403, FM 목록·단계 변경 정정 422→저장·취소·요약·마감 월 비활성+409, CO 조회). 다른 시나리오는 모의 서버(실제 응답 형태에 맞춤) 확인이다.
