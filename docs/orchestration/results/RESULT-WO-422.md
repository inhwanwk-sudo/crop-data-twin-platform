# RESULT-WO-422 — 병해충·AI 조언 화면 (SCR-PEST-M-01 · SCR-PEST-01 · SCR-PEST-02)

## ① 요약·판정
**자기보고: PASS(qa 미검증).** FE 케이스 13건 전부 통과(skip 0). 모의 모드 Playwright `tests/frontend/e2e/pest` **140 실행 140 통과**(데스크톱 1280x800 + 모바일 390x844 두 프로젝트), 단위 `tests/frontend/unit/pest` 2파일 59 통과(전체 단위 870 통과), 타입체크(pest 관련 오류 0)·빌드 통과, axe serious·critical 0(스펙 안에서 단언), 실백엔드 E2E 2 스펙 **5 통과**(임시 스키마, 스펙 파일별 분리 실행, `python -m app.db.sweep` 고아 0), 선실패 JUnit 저장.
- **SCR-PEST-M-01 `/m/pest/new`(PEST_DISEASE_CREATE)**: 작형·병해충(PEST_TYPE 상세, 병/충 그룹, `ETC_*` 이름 그대로)·발생일(기본 오늘)·발생정도 3단계(44px+ 라디오 버튼)·피해면적·조치내용, 하단 고정 저장. 저장 뒤에만 사진(카메라 우선, `MOBILE`, 5장, 사진마다 새 `Idempotency-Key`, 네트워크 실패 시 같은 키로 재전송)과 `AI 조언 받기`가 나타난다. 온라인 전용: 오프라인이면 저장·AI 요청 비활성+사유, 입력 유지(메모리+sessionStorage), 큐 없음, 응답 유실 후 재시도는 먼저 기록 존재를 확인해 중복 등록 0.
- **SCR-PEST-01 `/pest`(PEST_DISEASE_VIEW)**: 작형·병해충(서버)·발생정도·기간(불러온 목록) 필터, 최신순 목록(발생일/필지/병해충/발생정도/피해면적/조치내용/AI 조언/작성자/상태), 우측 상세 패널. 생성 버튼 없음. 정정(사유 필수, 바뀐 필드+reason+`expected_updated_at`만 PATCH), `병해충 기록 취소`(사유 필수, 삭제 버튼 없음, 취소 행 회색·`취소됨`), 사진 보기·추가(PC 3장·전체 5장 미리 안내, PhotoReviewModal 패턴), 마감 월 409 → 재오픈 요청 링크가 있는 안내, 동시 수정 409 → `새로 불러오기`. CONSULTANT는 조회만(정정·취소·사진 추가 컨트롤 없음).
- **SCR-PEST-02 `/pest/ai-reviews`**: 검토 대기 목록(`GET /approvals/pending?type=PEST_DISEASE_APPROVE`), `?response_id=`로 직접 열기, 조언 카드, 검토 폼(`PEST_DISEASE_APPROVE` 없으면 폼 자체가 없음), REVIEWED는 `source_ref` 3종+사유 필수(클라이언트에서 요청 전 차단), **요청자 본인은 버튼 비활성+사유**(서버 403도 같은 문구), 검토 이력(`review-history`), 의견(도움됨/도움 안 됨+메모).
- **AI 표면 공통 컴포넌트 `AiAdviceCard`**(모바일 결과·PC 상세·SCR-PEST-02 모두): 고정 배너 `참고용 — 확정 진단·처방이 아닙니다` → 신뢰도 배지(`신뢰도 A/B/C`, 없으면 `신뢰도 확인 불가`) → 검토 상태 배지(아이콘+텍스트) → 면책 문구(서버 값, 없으면 고정 문구) → 조언 본문 순. 접힘·숨김·본문 아래 배치 없음(SSR 단위 테스트로 순서 단언). 미검토 농약·비료 수치는 본문 안에서 `<mark>…(미검토)</mark>`로 표시하고 `확정값 아님` 안내, REVIEWED 후에만 `검토 완료(출처: 기관 · 자료 · 확인일)`.
- **오류 UX**: 503 `AI_UNAVAILABLE`(스텁 모드)·`AI_BUDGET_REACHED` → 안내 + 병해충 기록 그대로 + 카드 없음 + `다시 시도`, 429(분당/일일 서버 문구 그대로, 오류처럼 보이지 않음), 409 진행 중, 마감 409, 네트워크 끊김.
- **요청 본문 제한**: `POST …/ai-advice`는 본문·쿼리 없음(기록 id는 경로뿐) — 자유 텍스트·필지·재무 전송 0(모의·실백엔드 모두 `postData() === null` 단언). 금액 필드는 어디에도 없고 응답에도 금액 키 0.

## ② 변경 파일 (수정 가능 경로 밖: 사이드바 공유 테스트 2건·WO 문서 1건뿐, 모두 WO 본문이 허용)
- 신규 `frontend/src/features/pest/`: `routes.ts`, `types.ts`, `rules.ts`, `errors.ts`, `api.ts`, `pest.css`, `components/AiAdviceCard.vue`·`PestFields.vue`·`PestPhotoModal.vue`, `pages/PestQuickPage.vue`·`PestPage.vue`·`PestReviewPage.vue`
- 신규 `tests/frontend/e2e/pest/`: `support/fakePest.ts`·`support/helpers.ts`, `pest_mobile.spec.ts`·`pest_screen.spec.ts`·`pest_ai.spec.ts`·`pest_codes.spec.ts`, `real/pest_worker.real.ts`·`real/pest_review.real.ts`
- 신규 `tests/frontend/unit/pest/`: `rules.test.ts`, `ai_card.test.ts`
- 공유 테스트(수정 직전 재읽기, 병렬 WO 값 보존): `tests/frontend/e2e/menu/support/sidebarRule.ts`(`'SCR-PEST': 'PEST_DISEASE_VIEW'` 행 + 주석; `W1_SNAPSHOT.SYS_ADMIN` 12→11, FARM_OWNER 25·FARM_MANAGER 21·FIELD_WORKER 12 불변 — 모두 PEST_DISEASE_VIEW 보유. 이후 WO-423·427이 같은 파일에 병합한 행·값은 그대로 두었다), `tests/frontend/e2e/menu/menu_screen.spec.ts`(`names`에 `'SCR-PEST': '병해충 관리'`)
- `docs/orchestration/wo/WO-422.md`(상태·진행 로그만), 이 결과서, `reports/` 하위 JUnit·로그. `frontend/src/shell`·`src/api`·`main.py`·`backend/`·`tests/backend`·`tests/qa`·DDL·matrix/test_cases.csv 변경 없음. 실백엔드 구동 스크립트(`w422_real.py`)는 저장소 밖(scratchpad).

## ③ 실행 명령과 최초 실행 결과
| 구분 | 명령 | 결과 |
|---|---|---|
| **선실패(구현 전 최초)** Playwright | `PW_PORT=5192 PW_OUTPUT_DIR=../test-results/WO-422 PW_JUNIT_FILE=../reports/junit-first-WO-422.xml PW_WORKERS=4 npx playwright test ../tests/frontend/e2e/pest` | **140 실행 전부 실패**(실패 119·오류 21·skip 0; `/pest`·`/m/pest/new` 라우트 없음) → `reports/junit-first-WO-422.xml`, 로그 `reports/first-run-WO-422.log` |
| **선실패** 단위 | `npx vitest run ../tests/frontend/unit/pest` | 2파일 수집 실패(모듈 없음) → `reports/junit-first-WO-422-unit.xml` |
| 구현 후 1차 | 같은 명령, `PW_JUNIT_FILE=../reports/junit-fe-WO-422.xml` | 126 통과·14 실패(= 7 케이스×2 프로젝트). 원인: 모의 서버가 서버처럼 신뢰도를 C로 낮추지 않음, 병해충 상세 요약에 `review_source`가 없어 REVIEWED 출처 표시 불가(→ 화면이 상세를 열 때 전체 조언을 1회 조회하도록 수정), 테스트 `Buffer` 직렬화, 코드 조회 URL 미기록, 사진 alt 정규식 오타. 단언은 약화하지 않았다 |
| **최종** Playwright | 같은 명령 | **140 통과·0 실패·0 skip**(`reports/junit-fe-WO-422.xml`) |
| 단위 | `npx vitest run ../tests/frontend/unit/pest`(→ `reports/junit-fe-WO-422-unit.xml` 복사), 전체 `npx vitest run`(→ `junit-fe-WO-422-unit-full.xml` 복사) | pest 59 통과, 전체 870 통과 |
| 실백엔드 | 드라이버: 임시 스키마 `test_<hex>` 생성 → 일회용 사용자(FO·FM·FW·CO)·농가·필지·작형·FW 배정·병해충/AI 응답 행 시드(비밀번호는 프로세스 환경변수 `E2E_USERS_JSON`만) → uvicorn(스텁 LLM, 외부 호출 0) → 스펙 파일 1개 → 종료 후 스키마 DROP. `pest_worker.real.ts`: 2 통과(`reports/junit-fe-real-WO-422-worker.xml`), `pest_review.real.ts`: 3 통과(`reports/junit-fe-real-WO-422-review.xml`). 각 실행 후 `python -m app.db.sweep` → **orphan test_* schemas: 0**. 운영 `farm_db` public 접근 없음 |
| 정적 | `npm run typecheck`의 두 tsc(앱·테스트) 중 pest 파일 오류 | 0(저장소 전체 오류는 병렬 WO 파일 몫) |
| 빌드 | `npm run build` | 통과 |
| 사이드바 공유 | `PW_WORKERS=2 PW_PORT=5192 PW_OUTPUT_DIR=../test-results/WO-422 PW_JUNIT_FILE=../reports/junit-fe-WO-422-menu.xml npx playwright test ../tests/frontend/e2e/menu/menu_screen.spec.ts` | **28 통과**(최종, 병렬 WO 423·427 행 병합 후 상태). 중간 실행의 실패는 ⑤-6의 병합 시차와 부하 중 로그인 지연(워커 2로 재실행) |
JUnit에 접속 문자열·비밀번호 없음. `PW_JUNIT_FILE`만 사용(Playwright `--reporter` CLI 인자 미사용, 첫 시도에서 CLI 인자를 잘못 줘 JUnit이 안 써진 실행 1회는 폐기하고 구현 전 상태에서 다시 실행).

## ④ TC 통과표 (13/13, 파일 `tests/frontend/e2e/pest/`)
| TC-ID | 결과 | 테스트(스펙) |
|---|---|---|
| TC-FR-PEST-01-10 (SCREEN: M-01 → 01) | 통과 | `pest_mobile` 입력·저장·사진 → Sidebar → 목록, `pest_screen` Sidebar → 목록·필터 → 상세·AI 조언 보기 |
| TC-FR-PEST-01-11 (ROLE) | 통과 | `pest_screen` 역할별 1케이스: FARM_OWNER, FARM_MANAGER(전 컨트롤), CONSULTANT(조회만), FIELD_WORKER(PC 진입 → 모바일, PC 목록 요청 0), SYS_ADMIN·SALES_MANAGER·ACCOUNT_MANAGER(메뉴 비노출·직접 URL 3종 권한 없음·요청 0), 금액 키 0 |
| TC-FR-PEST-01-12 (OFFLINE) | 통과 | `pest_mobile` 오프라인 저장 차단·입력 유지·복구 후 1건, 응답 유실 재시도 중복 0 |
| TC-FR-PEST-01-15 (ACCEPT) | 통과 | `pest_mobile` 모바일 입력값이 요청 본문(승인된 필드만)·PC 목록 열에 그대로 |
| TC-FR-PEST-02-05 (SCREEN: M-01 → 02) | 통과 | `pest_ai` 저장 → AI 조언(본문 없음) → 카드 → SCR-PEST-02 같은 조언 |
| TC-FR-PEST-02-06 (ROLE) | 통과 | `pest_ai` FARM_OWNER·FARM_MANAGER(검토 영역·대기 목록), CONSULTANT(조회만), FIELD_WORKER(SCR-PEST-02 막힘·모바일 카드), SYS_ADMIN·SALES_MANAGER·ACCOUNT_MANAGER(권한 없음) |
| TC-FR-PEST-02-07 (OFFLINE) | 통과 | `pest_ai` 오프라인 조언 요청 비활성+사유·복구 후 1건, 요청 중 끊김 → 다시 시도 후 조언 1건 |
| TC-FR-PEST-03-06 (SCREEN: M-01 → 02) | 통과 | `pest_ai` 미검토 수치 표시 → SCR-PEST-02, 검토 대기 → REVIEWED(출처 필수) → 확정 표시·이력, 본인 요청 비활성·서버 403, 마감 409 |
| TC-FR-PEST-03-07 (ROLE) | 통과 | `pest_ai` FARM_OWNER·FARM_MANAGER(요청자만 비활성), CONSULTANT(검토 UI·PATCH 없음), FIELD_WORKER(검토 요소 없음) |
| TC-FR-PEST-03-08 (OFFLINE) | 통과 | `pest_ai` 받아 둔 카드의 모든 표시가 오프라인에서도 유지, 의견만 막힘, 복구 후 1회 전송 |
| TC-FR-PEST-04-06 (SCREEN, qa 보류 행) | 통과 | `pest_codes` M-01·PC 필터가 병/충 그룹의 사용 가능 상세 코드만(selectable=true, `ETC_*` 이름 그대로, 폐기 제외), 정식화된 새 코드가 목록에 나타남 — ⑤-3 |
| TC-FR-PEST-04-07 (ROLE) | 통과 | `pest_codes` FARM_OWNER·FARM_MANAGER·CONSULTANT·FIELD_WORKER 화면에 코드 추가·수정·정식화·사용중지 컨트롤 없음 |
| TC-FR-PEST-04-08 (OFFLINE, qa 보류 행) | 통과 | `pest_mobile` — **'해당 없음' 근거는 ⑤-3** |

추가 테스트(케이스 없음): 필수·형식 오류, 44px/16px/하단 고정, 정정 본문(변경분만)·동시 수정 409, 취소, 마감 409(+재오픈 링크), 사진(PC 3장·키·Blob 썸네일·Esc), 호출 제한 429·503·진행 중 409·응답 지연·재사용(200 reused)·의견, 검토 규칙, N+1 없음, **NFR-PEST-01 지원 증거 4건**(`pest_ai` 마지막 describe: 모든 AI 표면 상시 표시, 응답에 면책·신뢰도가 빠져도 고정 문구로 보완 — 케이스 ID는 붙이지 않았다, 릴리스 게이트 행 `TC-NFR-PEST-01-01`은 qa·W5), SSR 단위 17건(상태 4×신뢰도 3 조합).

## ⑤ 설계 공백·불일치(가정 포함)
1. **[실백엔드 발견] 사진 `description` 필수**: 서버(WO-402 PEST-01-08)는 `description`을 필수로 요구하지만 화면 명세 M-01 필드표에는 없다(모의 서버가 이를 빠뜨려 실백엔드 1차 실패로 발견). 1분 입력 예산을 지키려고 화면이 기본값 `병해충 현장 사진`을 보낸다(PC는 입력 시 그 값). 명세 개정 또는 서버 선택화 필요(설계 후속).
2. **[발견] 병해충 상세의 `ai_advice` 요약에는 `review_source`와 값별 태그가 없다**: REVIEWED 출처와 본문 속 값 표시를 위해 상세를 열 때 `GET /ai-responses/{id}`를 1회 추가 호출(실패 시 요약으로 대체, 같은 고정 표시). 목록 행마다 AI 호출은 하지 않는다(행에는 `AI 조언 있음(참고용)`만 — 목록 응답에 신뢰도가 없다).
3. **FR-PEST-04**: 별도 화면이 없고 Core 코드 엔드포인트 재사용(API Extended §9, SCR-MASTER-01). qa가 보류한 04-06/04-08은 이렇게 해석했다 — 04-06: 병해충 화면들이 사용 가능한 `PEST_TYPE` 상세만 병/충 그룹으로 제공(정식화 반영), 04-07: 병해충 화면에 코드 관리 컨트롤 없음, **04-08(OFFLINE) 해당 없음 근거**: 모바일 병해충 화면은 코드를 고르기만 하고 입력·관리 대상이 아니며 등록은 ADR-0065로 온라인 전용(오프라인 큐 없음)이라 "네트워크 불안정 시 입력 보존·재시도"는 PEST-01-12와 같은 동작으로만 의미가 있다. 테스트는 '불러 둔 코드 목록은 오프라인에서도 선택되고 저장만 막힌다·재조회 0·관리 컨트롤 없음'을 단언한다. qa 재정의 필요 여부는 qa 판단.
4. **FIELD_WORKER와 PC 화면(GG-10 "접근 없음")**: 사이드바 항목은 route `meta.permission`(PEST_DISEASE_VIEW, FW 보유)로만 판정되고 shell은 동결이라 FW에게 `병해충 관리` 메뉴가 보인다. 대신 FW(역할이 FIELD_WORKER뿐인 사용자)가 `/pest`·`/pest/ai-reviews`로 들어오면 권한 없음 대신 **자기 화면 `/m/pest/new`로 이동**시키고 PC 목록·검토 요청은 0이다. 메뉴 자체를 숨기려면 shell의 역할 제외 규칙(공유 파일 변경 요청 ①)이 필요하다. 관리자 역할을 함께 가진 사용자는 PC 화면을 쓴다.
5. **피드백 `rating` 값**: 서버는 1~40자 문자열만 요구(값 집합 없음), WO 본문은 "별점·코멘트", 화면 명세는 `도움됨 / 도움 안 됨`. 명세를 따라 `HELPFUL` / `NOT_HELPFUL`(+PC는 메모)로 보낸다 — 값 집합은 설계 후속(RESULT-WO-403 ⑤와 같은 항목).
6. **사이드바 공유 테스트와 병렬 WO**: 내 행 병합 후 `menu_screen.spec.ts`를 돌렸을 때 실패는 모두 **같은 단계 병렬 WO(423·427)의 라우트가 규칙 행보다 먼저 올라온 순간의 불일치**였다(1차: SYS_ADMIN 잎 11 기대/10 실제 = WO-423의 `SCR-DISASTER` 행 대기 중, 이후 두 WO의 행이 병합됨). 최종 대조는 WO-429. 이 WO의 영향은 `SCR-PEST` 행과 SYS_ADMIN −1뿐이다. 최종 재실행은 28/28 통과.
7. **홈 화면의 '병해충 기록' 진입**: `features/home`의 모바일 홈(`MobileHomePage.vue`)에는 병해충 기록이 "Extended 단계에서 활성화" 자리표시로 남아 있다. 실제 진입(`+기록` 탭 → `/m/pest/new`)은 허용 경로 밖이라 바꾸지 않았다(공유 파일 변경 요청 ②, WO-429가 일괄 점검).
8. **기타 가정**: 발생일은 미래 불가(명세 PastOnly), 목록은 100건 단위 페이지(이전/다음), `발생정도`·`기간` 필터는 서버 필터가 없어 불러온 페이지 안에서 거름(화면에 안내 문구), 작성자 열은 API가 id만 주므로 본인은 `나`·그 밖은 `다른 작성자`, 필지 이름은 `GET /fields`(권한 없으면 `-`). 면책·신뢰도·검토 상태는 서버 값을 쓰고 비어 있을 때만 고정 문구로 보완. 새 테이블·엔드포인트·권한 코드·상태 값 도입 없음. 서버 응답 필드(면책 문구·신뢰도 등) 누락으로 정지한 건 없음.
9. **저장소 위생**: 첫 실행에서 `--reporter` CLI 인자로 인해 JUnit이 쓰이지 않은 1회(구현 전)는 결과에서 제외하고 같은 조건(구현 전)에서 다시 실행했다.

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- ① `frontend/src/shell`(동결): 사이드바에서 역할 제외(FIELD_WORKER에게 `SCR-PEST` 숨김)가 필요하면 route meta에 제외 역할 개념 또는 `nav_menu.permission_code` 사용 결정이 필요(ADR). 지금은 /pest 진입 시 모바일 화면으로 안내.
- ② `frontend/src/features/home/pages/MobileHomePage.vue`: `병해충 기록` 빠른 입력을 `/m/pest/new`로 연결(WO-429 점검 항목).
- 서버 계약 메모 반영 확인(QA-WO-416 §11-10): 폐기·부족 수량·등급변경은 이 WO 밖. ⑥ AI 연타 보호(60초 내 재사용 `reused=true`, 진행 중 409, 429)는 모두 화면에서 안내한다.
- 다음: WO-429(Extended 게이트)가 `sidebarRule.ts` 최종 값과 `TC-NFR-PEST-01-01`(릴리스 게이트) 증거로 `pest_ai.spec.ts`의 NFR 지원 describe를 참조할 수 있다.

## ⑦ Evidence
`reports/junit-first-WO-422.xml`(선실패 140: 실패 119·오류 21), `reports/junit-first-WO-422-unit.xml`, `reports/junit-fe-WO-422.xml`(최종 140 통과), `reports/junit-fe-WO-422-unit.xml`·`junit-fe-WO-422-unit-full.xml`, `reports/junit-fe-real-WO-422-worker.xml`·`junit-fe-real-WO-422-review.xml`, `reports/junit-fe-WO-422-menu.xml`, 로그 `reports/first-run-WO-422.log`·`run-WO-422.log`. 커밋은 웨이브 종료 시 메인 세션(이 WO는 커밋·푸시·되돌리기 git 0, 운영 DB 쓰기 0).

## ⑧ 남은 일
- qa(WO-429): 매트릭스 FE 층 갱신, 04-06/04-08 보류 행 처리, `sidebarRule.ts` 최종 대조, NFR-PEST-01 릴리스 게이트 행.
- 설계 후속: 사진 `description` 필수 여부, 상세 `ai_advice` 요약에 `review_source` 포함 여부, 피드백 `rating` 값 집합, FW의 메뉴 비노출 방식, 홈의 병해충 진입.
- 모의 모드는 실제 응답 형태에 맞췄으나(RESULT-WO-402/403·QA-WO-416 §11-10), 실백엔드로 확인한 것은 위 2 스펙의 시나리오뿐이다(FM의 정정·취소·검토·이력, FW의 등록·사진·AI 스텁 응답·의견, 요청자 403, CONSULTANT 조회/403).
