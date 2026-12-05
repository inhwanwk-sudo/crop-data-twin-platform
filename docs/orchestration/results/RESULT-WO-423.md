# RESULT-WO-423 — 재해 화면 (SCR-DISASTER-01 PC, SCR-DISASTER-M-01 모바일; FR-DISASTER-01, 02, 04, 05)

## ① 요약·판정
**PASS(자기보고, qa 미검증).** FE 케이스 13건 전부 통과(skip 0). E2E 124건(두 뷰포트, TC 13건 + 보강) 통과·0 실패, 단위 51건 통과, 메뉴 spec 28/28, 실백엔드 4/4, `npm run build` 성공, 타입체크의 disaster 관련 오류 0, axe serious·critical 0(각 화면 상태에서 단언), `python -m app.db.sweep` 고아 0. 선실패 JUnit 저장(E2E 120건 전부 오류·통과 0, 단위 import 실패).

핵심: 증빙 0장 저장 불가·6번째 차단, 재해 종료는 별도 동작(종료일+사유), 피해증상은 GROWTH_DAMAGE 소속만, 손실추정액·합계·미입력 필터는 FARM_OWNER·FARM_MANAGER만이며 FIELD_WORKER에게는 표시·요청·전송이 모두 없음(네트워크 요청·응답 단언), 마감 409는 재오픈 안내(링크는 권한자만), 순이익 재차감 표현 없이 '손실 요인(참고)'·'추정치'만 사용.

실백엔드에서 **계약 불일치 1건을 발견·수정**: `GET /crop-cycles/{id}/disaster-loss`의 금액이 Decimal이라 JSON 문자열("1000")로 오고, 재해 기록의 금액은 숫자다. 모의 서버·파서가 숫자만 가정해 합계 카드가 실패했다 → `types.ts`가 숫자 문자열도 읽도록 수정하고 단위 테스트·모의 응답을 실제 형태로 맞췄다(§5-8).

## ② 변경 파일 (수정 가능 경로 밖 0건; 공유 테스트 파일은 WO 본문 허용)
신규 `frontend/src/features/disaster/`: `routes.ts`(`/disaster`·`/m/disaster/new`) · `types.ts` · `rules.ts` · `api.ts` · `errors.ts` · `disaster.css` · `pages/DisasterPage.vue`(PC) · `pages/DisasterQuickPage.vue`(모바일) · `components/EvidenceModal.vue`(사진 보기·PC 추가). 전부 `@trace FR-DISASTER-*`. 기존 `master/api.ts`의 `listSelectableByGroup`·`close_period`의 `ClosedAwareBanner`를 import만(수정 없음).
신규 테스트: `tests/frontend/e2e/disaster/{disaster_screen,disaster_role,disaster_offline}.spec.ts`, `support/{fakeDisaster,helpers}.ts`, `real/disaster.real.ts`, `tests/frontend/unit/disaster/{rules,types}.test.ts`.
공유 테스트 파일(수정 직전 재읽기, WO-422가 먼저 병합한 값 위에 병합): `tests/frontend/e2e/menu/support/sidebarRule.ts`(`'SCR-DISASTER': 'DISASTER_VIEW'` 행, 스냅샷 SYS_ADMIN 11→10, 주석 한 줄), `tests/frontend/e2e/menu/menu_screen.spec.ts`(`names`에 `'SCR-DISASTER': '재해 관리'` 1건). FARM_OWNER 25·FARM_MANAGER 21·FIELD_WORKER 12는 DISASTER_VIEW 보유라 불변.
JUnit/보관: `reports/junit-first-WO-423.xml`, `…-unit.xml`, `junit-fe-WO-423.xml`, `junit-fe-WO-423-unit.xml`, `junit-fe-WO-423-unit-full.xml`, `junit-fe-WO-423-menu.xml`, `junit-fe-real-WO-423-disaster.xml`, `junit-fe-WO-423-run2-5login-flakes.xml`(부하 flake 이력). 진행 로그: `wo/WO-423.md`.
실백엔드 드라이버(저장소 밖, scratchpad): 임시 스키마 생성 → 사용자 4(OWNER·MANAGER·WORKER(작형 배정)·CONSULT, 무작위 비밀번호, 프로세스 환경변수만) → uvicorn → Playwright → 스키마 DROP.

## ③ 실행 명령과 최초 실행 결과
| 실행 | 명령(요지) | 결과 |
|---|---|---|
| **선실패(E2E)** | `PW_PORT=5193 PW_OUTPUT_DIR=test-results/WO-423 PW_JUNIT_FILE=../reports/junit-first-WO-423.xml npx playwright test ../tests/frontend/e2e/disaster/disaster_ --timeout=5000`(frontend에서; 구현 전) | **120 오류·0 통과**(화면 없음) → `reports/junit-first-WO-423.xml` |
| **선실패(단위)** | `npx vitest run tests/frontend/unit/disaster` | 2파일 import 실패(테스트 0 실행) → `reports/junit-first-WO-423-unit.xml` |
| 구현 후 E2E | 같은 명령, `PW_WORKERS=3` | **124 통과·0 실패·0 skip**, 3회 연속(`reports/junit-fe-WO-423.xml`은 3회째). 6워커 첫 전체 실행은 로그인 헬퍼 단계 5건이 부하로 실패(`…-run2-5login-flakes.xml` 보관), 같은 파일 단독 재실행 10/10 |
| 구현 후 단위 | 위 단위 명령 / `npm test`(전체) | 51 통과 / 829 통과·2파일 실패(**타 WO**: `unit/market_risk`가 구현 전 — WO-427 진행 중) |
| 메뉴 spec | `PW_PORT=5193 … npx playwright test ../tests/frontend/e2e/menu/menu_screen.spec.ts` | 28/28 |
| 정적 | `npm run typecheck` / `npm run build` | disaster 오류 0(타 WO 신규 테스트의 미해결 import 오류는 그 WO 소관) / 성공 |
| **실백엔드** | 드라이버 → `disaster.real.ts`(단일 스펙 파일, 대문자 `D:\` 경로) | **4/4 통과**, `reports/junit-fe-real-WO-423-disaster.xml`(1차 실행은 계약 불일치로 실패 → 수정 후 재실행), `python -m app.db.sweep` 고아 **0** |

## ④ TC 통과표 (13건, `reports/junit-fe-WO-423.xml`; 각 케이스는 두 뷰포트·여러 시나리오로 구현)
| TC-ID | 유형 | 검증 내용 요지 | 판정 |
|---|---|---|---|
| 01-14 SCREEN | 모바일 등록 멀티파트 1건(채널 MOBILE, 증빙 3장, 금액 키 없음) → 홈 복귀 / 증빙 0장·면적 없음 오류·6번째 차단 / 기간·면적 검증 / PC 목록(Sidebar 진입, 진행 중 배지, 손실액 미입력, 생성 버튼 없음) / 필터 5종 서버 전달 / 손실액 입력(첫 입력 무사유) / 정정(사유 필수) / 재해 종료(종료일+사유, 시작일 이전 차단) / 재해 기록 취소(사유, 취소됨 표시, 합계 제외, 삭제 버튼 0) / 마감 409 안내(모바일·PC) / 금액 누출 방어 / 조회 오류 | PASS |
| 01-15 ROLE | FO·FM·FW 메뉴·목록·쓰기 버튼(손실액 입력은 FO·FM만 존재), SM·AM·CO·SA 메뉴 비노출·직접 URL 차단(PC·모바일)·재해 API 0, 조회 전용(쓰기 숨김·사진 읽기 전용) | PASS |
| 01-16 OFFLINE | 연결 없음: 입력·사진 유지, 저장 비활성+사유, 복구 후 1회 전송 / 저장 중 오류·응답 유실: 재시도해도 1건(저장본 탐색) | PASS(§5-4) |
| 01-20 ACCEPT | 손실추정액 입력칸은 FO·FM에게만(모바일 입력 화면엔 누구에게도 없음), 사진 보기 모달(Blob 이미지·채널 배지·5/3장 안내)·PC 추가(channel=PC, 설명 필수, Idempotency-Key UUID v4)·PC 3장·전체 5장 비활성+사유·서버 409 안내 | PASS |
| 02-04 SCREEN | 작형 손실 합계 카드(서버 합계, 재해유형별, `추정치` 배지, `손실 요인(참고)`, 순이익 재차감 문구 없음, 손익 화면 링크), 손실 입력 뒤 서버 재조회 | PASS |
| 02-05 ROLE | 손실 칸·카드·미입력 필터: FO·FM 표시, FW 없음 + `/disaster-loss`·`loss_missing` 요청 0 + 응답 금액 키 0, FW 등록·정정 본문에 금액 0, FW는 본인 기록만(타인 기록 비활성+사유) | PASS |
| 02-06 OFFLINE | 손실액 저장 중 오류: 입력 유지·재전송 동일 본문 1회 반영, 조회 중 끊김: 마지막 목록 유지+다시 조회 | PASS |
| 04-06 SCREEN | 재해유형 5종(원인)·피해증상(도복만)이 따로 선택, 같은 요청 / 증상 미선택 시 필드 생략 | PASS |
| 04-07 ROLE | CREATE 보유 역할만 입력 화면, 조회 전용·비허용 역할 차단(코드·재해 요청 0) | PASS |
| 04-08 OFFLINE | 오프라인에서도 원인·증상 선택 유지, 복구 후 1회 | PASS |
| 05-06 SCREEN | 대분류(기상재해·생육장해)는 구분 제목일 뿐 선택지 아님, 서버 422(증상 소속)를 필드 옆에 표시·입력 유지 | PASS |
| 05-07 ROLE | 정정 폼의 원인(5종)·증상(도복) 선택은 CREATE 보유 역할(본인 기록), 비허용 역할 차단 | PASS |
| 05-08 OFFLINE | 사진 추가 중 오류/응답 유실: 파일·설명 유지, 같은 Idempotency-Key로 재전송해 1장만 증가 | PASS |

## ⑤ 설계 공백·불일치(가정 포함)
1. **PC 화면의 등록 vs 명세**: WO 본문은 SCR-DISASTER-01에 '등록'을 두었으나 명세 v1.15는 "목록 헤더: 생성 버튼 없음(입력은 모바일 SCR-DISASTER-M-01)". **명세를 따랐다**: PC에는 생성 버튼이 없고 안내문과 `모바일 입력 화면 열기` 링크만 둠. 등록·`channel=MOBILE`·증빙 1~5장은 모바일 화면. PC에서는 사진 추가만 `channel=PC`.
2. **'재해 종료' 동작**: 명세 PC 화면 행 작업 표에는 없고 API 명세 §0.0.7 B(PATCH `end_date`+사유)에 있다. 상세 패널의 별도 동작으로 구현(WO 본문과 동일).
3. **모바일 '+기록 > 재해' 진입점**: `features/home`의 MobileHomePage가 '재해 기록'을 Extended 비활성 버튼으로 둔다 → **공유 파일 변경 요청**(⑥). 현재는 `/m/disaster/new`로 직접 진입. 저장 뒤 토스트 → 1.2초 후 `/m/home` 이동(WORK_PLAN_VIEW 보유 시).
4. **OFFLINE 골격 케이스의 '해당 없음' 근거**: 재해 등록은 온라인 전용(ADR-0065; 오프라인 큐·동기화 경로 없음 — BE도 `sync`를 만들지 않음). 따라서 케이스 문구의 "복구 후 전송"은 **큐 전송이 아니라** ① 연결 없음 → 저장 차단+사유+입력(사진 포함) 보존 ② 망 오류·응답 유실 → 입력 보존+다시 시도 ③ 재시도해도 중복 없음(저장본 탐색·사진 멱등 키)으로 해석해 같은 TC-ID로 단언했다. 모바일 입력 화면이 없는 FR-02·04·05의 OFFLINE 3건(`02-06`·`04-08`·`05-08`)은 해당 FR의 실제 쓰기 화면(손실액 저장·원인/증상 선택·사진 추가)에서 같은 성질을 증명했다. 의미 모호성은 QA-WO-416 §8과 동일 — qa 재정의 대상(원문 유지).
5. **작성자 열**: 명세는 '작성자'인데 API는 `created_by`(id)만 주고 이름 조회 API가 없다 → '본인'/'다른 사용자'로 표시(가정).
6. **FW 권한**: 대표·관리자(FARM_OWNER·FARM_MANAGER) 보유 여부로 금액 표시를 판단, 그렇지 않으면 FW 규칙(본인 기록만, 금액 비노출·미요청). 서버가 최종 판정(403). `/auth/me`의 `sensitive_roles`에 해당하는 값이 없어 역할 코드로 판단.
7. **미구현·후속**: 사진 설명은 서버가 `description`을 필수로 요구하되 조회 열이 없다(DDL 29 초안, BE RESULT-404 §5-1) — 모달은 설명을 입력만 받고 표시하지 않는다. 사진 개별 취소는 API에 없어 만들지 않음.
8. **실백엔드 계약 정정(발견)**: `GET /crop-cycles/{id}/disaster-loss`의 `total_estimated_loss_amount`·`by_disaster_type[].estimated_loss_amount`는 **문자열**, 기록 목록·상세의 `estimated_loss_amount`·`damaged_area_m2`는 **숫자**. API 명세 Extended 개정 목록(QA-WO-416 §11-5)에 '금액 직렬화 형식(Decimal=문자열)'을 추가할 것을 권장. FE는 둘 다 읽는다.
9. **QA-D-083(등록 POST 중복 제출)**: FE는 진행 중 저장 버튼 비활성+망 오류 뒤 '저장본 탐색' 후 재전송으로 대응(서버 키 도입 여부는 설계 후속).
10. **사이드바**: 최종 대조는 WO-429. 이 WO 병합값은 SYS_ADMIN 10(WO-422 병합 11 위에서 -1).
11. **조회 범위**: 목록은 농가 단위(`farm_business_id`)로 부르고 작형 필터는 서버 조건으로 전달. 손실 합계 카드는 작형이 선택됐을 때만 `disaster-loss`를 호출(작형별 API).
12. **mock 부하 flake**: 6워커 동시 실행에서 로그인 헬퍼 단계가 간헐 실패(타 WO와 포트·CPU 경합). 단언 변경 없이 `PW_WORKERS=3`으로 3회 연속 124/124. 실패 JUnit 이력은 보관.

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- **`frontend/src/features/home/pages/MobileHomePage.vue`(WO-422·423 공통 후보)**: EXTENDED 배열의 '재해 기록' 비활성 버튼을 `DISASTER_CREATE` 보유 시 `/m/disaster/new` 링크로 활성화(동시에 '병해충 기록'은 WO-422 몫). 홈 테스트 `home_mobile.spec.ts:60`("재해 기록 비활성" 단언)도 함께 갱신 필요 — 총괄이 소유 WO를 지정.
- `ProfitPage`의 '재해 손실 보기' 비활성 버튼(`features/profit`)은 이 화면(`/disaster?…`)으로 연결 가능 — 요청만 기록.
- WO-429: 사이드바 최종값 대조(SCR-DISASTER 행).
- qa(WO-429): 재해 FE 13건 통과 확인 후 matrix FE·Test 층 갱신(구현자는 수정하지 않음).

## ⑦ Evidence
`reports/junit-first-WO-423.xml`(120 오류) · `…-unit.xml`(2 실패) · `junit-fe-WO-423.xml`(124 통과) · `junit-fe-WO-423-unit.xml`(51 통과) · `junit-fe-WO-423-menu.xml`(28) · `junit-fe-real-WO-423-disaster.xml`(4 통과). 커밋은 웨이브 종료 시 메인 세션(이 WO는 커밋·푸시·되돌리기 git 0, matrix·test_cases 수정 0, 운영 `farm_db` public 접근·DDL 0, 비밀 기록 0 — JUnit에 `password` 문자열 0).

## ⑧ 남은 일
- 모바일 홈의 '재해 기록' 진입점 활성화(⑥).
- API 명세 Extended 금액 직렬화 형식 문구(⑤-8)와 사진 `description` 조회(DDL 29 적용 후 모달에 표시).
- qa 검증·matrix 상태 갱신(WO-429).
