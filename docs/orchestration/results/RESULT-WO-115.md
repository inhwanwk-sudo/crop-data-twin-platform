# RESULT-WO-115 — 데이터 이용·동의 화면 (SCR-ACCOUNT-01 동의 탭, FR-CONSENT-01~04)

## 1. 요약
**조건부 PASS (자기 보고, qa 독립 검증 전).** WO-112의 탭 확장 지점으로 "데이터 이용 동의" 탭을 추가했다(`features/farm_business/` 미수정). 구성: 데이터 이용 범위(사유 필수 저장) · 익명통계 동의 / AI 학습 동의(별도 항목, 부여·철회는 사유) · 읽기 전용 이력 표. FE 케이스 9건(SCREEN 4·ROLE 4·ACCEPT 1) 전부 통과, skip 0. **모의 API(네트워크 경계 fake)로만 검증했고 실백엔드 E2E는 실행하지 않았다**(§5-8).

## 2. 변경 파일 (수정 가능 경로 밖 0건, 공유 파일 변경 0건)
- `frontend/src/features/consent/`: `account-tabs.ts`, `types.ts`, `rules.ts`, `api.ts`, `README.md`, `components/{ConsentTab,ConsentSection}.vue`
- `tests/frontend/unit/consent/`: `rules.test.ts`, `api_parse.test.ts`
- `tests/frontend/e2e/consent/`: `consent_screens.spec.ts`, `consent_roles.spec.ts`, `support/{fakeConsent,helpers}.ts` (farm_business의 테스트 support를 import만 함)
- 기록: `reports/first-run-wo115-fe-e2e-before-impl.xml`, `reports/junit-fe-wo115-e2e.xml`, 이 파일. (`test-results-wo115*`, `test-results-wo115-*.log`는 임시 산출물)

## 3. 실행 명령과 결과
- **최초(구현 전) 실행**: `PW_PORT=5183 PW_OUTPUT_DIR=../test-results-wo115 PW_JUNIT_FILE=../reports/first-run-wo115-fe-e2e-before-impl.xml npx playwright test consent --project=desktop-chromium` → 40건 중 **20 실패**(탭 없음). 통과 20건은 탭을 볼 수 없는 5개 역할(차단/탭 없음)이 원래 동작대로 통과한 것. 단위 테스트는 `rules.ts`를 먼저 쓴 뒤 작성했다(E2E는 테스트 선행).
- 구현 후 첫 실행 12 실패 → 전부 **테스트 오류**: `getByLabel('데이터 이용 범위')`가 section(aria-labelledby)과 select 둘에 매치(→ combobox role로 변경), 계정 전환 테스트에 두 번째 계정 소속 미설정, 이력 실패 테스트가 정상 로드 전제 헬퍼 사용. 구현 변경 없음, 케이스 약화 없음. 그 뒤 한 번 로그인 타임아웃 6건(Vite 콜드 스타트 부하, 코드 무관)이 있었고 재실행에서 해소.
- 최종: `PW_PORT=5183 PW_OUTPUT_DIR=../test-results-wo115 PW_JUNIT_FILE=../reports/junit-fe-wo115-e2e.xml npx playwright test consent` → **80 passed, 0 failed, 0 skipped**(40건 × PC 1280×800 + 모바일 390×844). 모든 테스트가 axe(wcag2a/2aa/21a/21aa) serious·critical 0을 단언, 판매단가·입금액·손익 요청 0건도 단언.
- `npm test` → 236 passed (consent 단위 17건 포함). `npm run typecheck` → 오류 0. `npm run build` → 성공(`ConsentTab` 지연 청크 13 kB).

## 4. TC 통과표 (E2E, PC+모바일)
| TC | 유형 | 검증 내용 | 결과 |
|---|---|---|---|
| CONSENT-01-06 | SCREEN | 기본 자가 전용 표시, 같은 값·사유 누락은 전송 없이 오류, 사유와 함께 PATCH, 서버 오류 안내 | PASS |
| CONSENT-01-07 | ROLE | 7역할: 이용 범위 저장은 FARM_OWNER만, ACCOUNT_MANAGER 조회 전용, 그 외 차단·SYS_ADMIN 탭 없음·동의 요청 0, 선택 계정 기준 권한, 서버 403 | PASS |
| CONSENT-01-10 | ACCEPT | 저장 후 상태·최종 변경 표시, 다른 계정 전환 후 복귀해도 서버 값 유지 | PASS |
| CONSENT-02-06 | SCREEN | 동의 부여(사유 필수) → 새 이력 행(일시·처리자·사유), 다른 유형 불변 | PASS |
| CONSENT-02-07 | ROLE | 7역할: 부여는 FARM_OWNER만, 이미 동의면 비활성+사유, 이력은 조회자 모두 | PASS |
| CONSENT-03-06 | SCREEN | 철회(사유 필수) → 새 행, 이전 부여 행 그대로, 재부여 가능, 이력 표 읽기 전용(버튼·입력 0, 수정/삭제 없음), 409 안내+재조회 | PASS |
| CONSENT-03-07 | ROLE | 7역할: 철회는 FARM_OWNER만, 이력 표에 조작 요소 없음 | PASS |
| CONSENT-04-05 | SCREEN | 익명통계·AI 학습 별도 섹션, 서로 영향 없음, 제외 규칙 안내, 이력 불러오기 실패·재시도, 계정별 독립 | PASS |
| CONSENT-04-06 | ROLE | 7역할: AI 부여·철회는 FARM_OWNER만 | PASS |
실패 TC 0.

## 5. 설계 공백·불일치(가정 포함)
1. **사유 필수 범위(가정)**: 화면 명세는 "변경 사유 필수", API는 동의 부여·철회의 `reason?`를 선택으로 정의(WO-108 §5-1, qa 정정 완료). 화면은 보수적으로 **부여·철회·이용 범위 변경 모두 사유를 필수로 받고** 항상 전송한다(API가 허용하는 범위 안, 서버 규칙 변경 아님).
2. **표시 일시 KST**: 서버는 UTC 오프셋 ISO를 준다. 화면은 `Asia/Seoul` 고정 표시(명세에 형식 없음).
3. **조회 전용 안내**: ACCOUNT_MANAGER(CONSENT_VIEW만)에게는 변경 컨트롤을 두지 않고 "대표자만 변경" 안내 문구만 표시(권한 없으면 비노출, ADR-0061). 명세 문구가 아닌 보수적 추가 문구.
4. **후속 기능 안내**: "익명통계 집계 제외와 AI 학습 실행 기능은 이 화면에 없습니다(후속 단계)" 한 줄(명세 §화면 구성: 실행 기능 없음 근거).
5. **SYS_ADMIN**: CONSENT_* 시드가 없어 탭이 보이지 않고 동의 API도 호출하지 않는다(WO-108 §5-9와 일치).
6. **다른 WO 자산 재사용**: `ReasonBox`·`SelectField`·`fb-*` CSS·`describeError/validateReason`을 `features/farm_business`에서 import(수정 없음). 해당 폴더 구조가 바뀌면 영향받는다 → 공용 컴포넌트 승격 검토.
7. **케이스↔명세 충돌**: 없음. 케이스 Spec_Ref가 SCR-ACCOUNT-01로 일치(폐지된 SCR-ACCOUNT-02 아님).
8. **실백엔드 E2E 미실행**: 시간상 `ops/dev/README.md` 절차(임시 개발 스키마·uvicorn)의 실연동 실행은 하지 않았다. 모의 fake는 WO-108 RESULT(상태 판정·409·400·201 본문, 목록 `items`/`current`)에 맞췄다. 후속으로 실연동 1회 필요(WO-119 또는 별도).
9. **이력 처리자 표시**: API의 `processed_by`(로그인 user_id)를 그대로 표시, 철회 행의 처리자는 audit 조인 값(WO-108 §5-2).

## 6. 공유 파일 변경 요청·다음 WO 메모
- 공유 파일 변경 요청 없음. `playwright.config.ts` 미수정(환경변수 격리 사용).
- 기본 구성 보고서 `reports/junit-fe-e2e.xml`은 갱신하지 않았고 `reports/junit-fe-unit.xml`은 `npm test` 마지막 실행으로 덮어써졌다(공유). 메인이 전체 재실행 필요.
- **메인 세션 확인 요청**: 작업 중 조정자 메시지로 "ADR-0171 반영(`/auth/me` `global_permissions`, `POST /users/{id}/password-reset` SYS_ADMIN 경로, RESULT-WO-112b 추가)"이 전달되었다. 이는 백엔드 작업(`backend/app/modules/auth/**`)이며 WO-115의 수정 가능 경로 밖이고 frontend-developer 소관이 아니라 **수행하지 않았다**. backend-developer에게 별도 발행이 필요하다. (프런트 영향: `global_permissions`가 생기면 SYS_ADMIN 화면 진입 가드가 role 힌트 대신 이 값을 쓸 수 있음 — WO-112 RESULT §5 A-4.)

## 7. Evidence
커밋 없음(웨이브 종료 시 메인). 매트릭스 상태 갱신은 qa. JUnit: `reports/junit-fe-wo115-e2e.xml`(80/0/0), 구현 전: `reports/first-run-wo115-fe-e2e-before-impl.xml`.

## 8. 남은 일
qa 독립 검증, 실백엔드 E2E 1회(§5-8), 위 §6 ADR-0171 백엔드 작업 발행.
