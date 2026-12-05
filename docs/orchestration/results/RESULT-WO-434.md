# RESULT-WO-434 — SCR-PROFIT-01 loss_factors 객체 파싱 수정 (QA-D-088)
**PASS(자기보고, qa 미검증).** 수정: `frontend/src/features/profit/types.ts`(parseLoss), `pages/ProfitPage.vue`(값 표시), `profit.css`(.pf-note). backend/·tests/backend·tests/qa 무변경.

## 동작
- 서버 객체 5키 -> 한국어 행: 저장 손실 수량(kg, "원" 없음) / 저장 손실 금액(원) / kg당 생산원가(원/kg) / 재해 손실 추정액(원, `disaster_is_estimate=true`이면 "추정값" 표시, 플래그는 별도 행 아님). 숫자·Decimal 문자열 모두 파싱, 숫자가 아닌 값은 오류(0으로 숨기지 않음).
- 서버가 null(판매 가능 수량 0)을 보내면 "산출 불가" 표시. 부분 객체는 있는 키만. `[]`·누락·null -> 목록 숨김, 안내만. 기존 목록 형태 `[{label, amount}]`도 그대로(W3 단위 테스트 무수정 통과).
- "참고용 — 순이익에서 다시 차감하지 않습니다" 문구·Extended 비활성 버튼·재해 손실 링크(WO-428) 유지.

## 테스트 (선작성·선실패 후 통과)
| 항목 | 선실패 | 최종 |
|---|---|---|
| 단위 `tests/frontend/unit/profit/loss_factors.test.ts` (6) | `reports/junit-first-WO-434-unit.xml` 6 실패 | `junit-fe-WO-434-unit.xml` 통과; 전체 단위 1039/1039(`junit-fe-WO-434-unit-full.xml`) |
| E2E 모의 `e2e/profit/profit_loss_factors.spec.ts` (7 케이스 x 2 뷰포트=14) | `junit-first-WO-434.xml` 10 실패(나머지 4 = FW·상담역 차단) | `junit-fe-WO-434.xml` 14/14 |
| 실백엔드 `e2e/profit/real/profit_loss.real.ts` (3) | - | `junit-fe-real-WO-434-profit-loss.xml` 3/3: 로트·재해 있는 작형(서버 객체를 API로 읽어 화면과 대조, 순이익=서버값), 없는 작형(`[]`), FW 403·화면 차단 |
| 회귀 profit 디렉터리 E2E | - | 188/188(`junit-fe-WO-434-regress.xml`, 신규 14 포함 -> 기존 174 감소 0); 메뉴 30/30(`junit-fe-WO-434-menu.xml`) |
`PW_PORT=5191`, `PW_WORKERS=3`. `npm run build` 성공. sweep 고아 0(실백엔드 2회 실행 후 포함). JUnit에 password·E2E_USERS 0건.

## TC 증명 (test_cases.csv 문구 무수정)
- `TC-FR-DISASTER-02-08(E2E)`: 테스트 이름에 `TC-FR-DISASTER-02-08-E2E`, `@trace FR-DISASTER-02`. 한국어 이름·원 단위·추정값 표시, 영문 키·불리언 텍스트 없음, 순이익 카드 값이 loss_factors 유무와 동일, 빈 배열이면 목록 숨김·안내만.
- `TC-FR-STORE-03-08(E2E)`: 이름에 `TC-FR-STORE-03-08-E2E`. 수량 kg(원 없음)·금액 원·kg당 원가 원/kg, 영문 키 없음, 순이익 불변, FIELD_WORKER·CONSULTANT 는 /forbidden·손익 요청 0·금액 키 0.
- 두 케이스는 "실백엔드 또는 서버와 같은 형태의 응답" 조건에 따라 서버 형태 모의로 TC-ID 를 주장하고, 실백엔드 스펙은 같은 형태를 실서버로 확인하는 보조 증거(TC-ID 미주장). 테스트 파일 `@trace FR-DISASTER-02 FR-STORE-03` 포함.
- 메인/qa: 이 TC 가 JUnit 에서 통과하면 FR-DISASTER-02·FR-STORE-03 이 7/8 -> 8/8 Done 후보. 해당 JUnit: `reports/junit-fe-WO-434.xml`.

## 자동 승인한 결정 (권장안)
1. LossFactor 에 선택 필드 `unit`·`note`·`unavailable` 추가(목록 형태 결과는 기존과 동일해 W3 단언 유지).
2. 모의 `fakeProfit.lossFactors` 타입을 `unknown`(기본 `[]`)으로 넓히고 서버 형태 상수 `LOSS_OBJECT` 추가. 기존 profit_screen 단언은 수정 0.
3. 대시보드 `extended.loss_factors` 위젯은 이 WO 범위 밖(손익 화면만) — 표시 UI 가 없어 무변경.
4. 실백엔드 드라이버(임시 스키마·무작위 비밀번호·환경변수 전달·DROP): `docs/orchestration/results/RESULT-WO-434-real-driver.py`(참고용, 비밀 없음).

운영 farm_db public 쓰기·DDL 0, 커밋·푸시·되돌리기 git 0, matrix/test_cases 수정 0. 진행 로그: `wo/WO-434.md`.
