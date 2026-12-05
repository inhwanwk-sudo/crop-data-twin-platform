# QA-WO-232 — W3 사전 QA: 이월 실백엔드 E2E + 사전 WO(230·231) 독립 검증 (2026-11-27)

## 판정
**조건부 PASS.** 신규 실백엔드 E2E 19건(5개 화면 + 사진 재시도 + fake 정렬 + FW 정정 재실행) 통과(예상 실패 1건 = 결함 QA-D-064). QA-D-053·054·057(BE)·058·061·063 종결, 059 는 API 종결·화면 QA-D-064 로 이월, 056 은 WO-310 이월. `trace_check` 결함 0, render 일치, sweep 고아 0.

## 1. 최초 실행 결과 (재시도 없음)
| 명령 | 최초 결과 |
|---|---|
| `pytest tests/backend tests/qa` (전체, 1795 s) | 2999건: 2996 통과 · 3 실패(`reports/junit-first-WO-232.xml`). ① `test_photo_upload_retry_with_the_same_key_stores_one_photo` — xfail(strict) 가 XPASS 가 되어 실패 = 결함이 고쳐졌다는 기대된 신호(QA-D-053) ② ③ `test_permission_matrix` 2건 — 병렬 WO-301 의 새 라우트 `PATCH /cost-logs/{cost_log_id}` 경로 변수 해석기 없음(QA-D-065, W2·230·231 과 무관) |
| `npm test` / `typecheck` / `build` | 511 통과 / 0 오류 / 성공 |
| 기본 구성 Playwright 전체 1회차 (`PW_PORT=5183`, 재시도 없음) | **1282건: 1281 통과 · 0 실패 · 1 skip**(모바일 전용 규칙, 조건부), 15.2 분 — `reports/junit-fe-wo232-e2e-run1.xml` |
| 같은 명령 2회차 연속 | **1281 통과 · 0 실패 · 1 skip**, 14.5 분 — `…-run2.xml` (QA-D-063 종결 근거) |
| 실백엔드 신규 스펙 최초 실행 | 작성 중 최초 실행에서 스펙 오류 4건을 고쳤다(내 가정 오류, 앱 결함 아님): 지연 배지 문구("기한 경과"), 후보 select 비동기 로딩 대기, 완료 계획 재할당 화면은 읽기 전용(폼 없음), 재로드는 토큰이 메모리뿐이라 로그아웃. 로그인 20/분 제한(ADR-0081 #6)에 걸린 429 는 토큰 캐시·세션 분리로 해소. 결합 실행 1회는 제한 때문에 2건 실패(`ratelimited`)했고 세션을 둘로 나눠 재실행 |
| 실백엔드 최종 | 세션 A 17건 통과(예상 실패 1건 포함) `reports/junit-fe-wo232-real.xml`, 세션 B(WO-231 정정 모드 재실행) 2건 통과 `…-real-correction.xml` |
| `trace_check --write` → `trace_render` → `--check` | 결함 **0**, 일치, catalog 1575(+5 행) |
| `python -m app.db.sweep` | 고아 0 (임시 스키마는 드라이버가 자기 것만 DROP, 병렬 WO 활성 스키마 미접촉) |

## 2. 실백엔드 E2E (임시 스키마, 대문자 `D:\`, 드라이버는 저장소 밖)
| 화면(WO) | 스펙 | 확인 |
|---|---|---|
| SCR-PLAN-01/02 (222) | `work_plan/real/work_plan.real.ts` 2 | 등록(담당자 후보 = 작형 배정자 2명만), 담당 바꾸기(이전 담당자 제외·이력 사유), KPI 표시값 = 서버 응답, 완료 계획은 재할당 불가·서버도 거절·일지 작성자 불변(ADR-0051), axe 0 |
| SCR-HOME-M-01 (222) | `home/real/home_mobile.real.ts` 1 | 390x844, 오늘 할 일·지연(7일)·KPI, 작업 완료 기록 링크 = plan_id, 금액·판매 요청 0 |
| SCR-MATERIAL-01 (225) | `material/real/material.real.ts` 2 | 입고→화면 잔량 = `balance_qty`, 안전재고 500 → 부족 표시·서버 min_qty, 투입 이력 15,000원(10×1,500), FW: 화면 차단·재고 API 403·금액 키 전송 403·본인 일지 자재 응답 금액 키 0 |
| SCR-LABOR-01 (226) | `labor/real/labor.real.ts` 3 | 표준일당 추가→직전 단가 자동 종료(2027-06-30)·값 보존, 같은 시작일 거절·쓰기 0, 적용 종료(사유 필수·오늘 날짜), 하루 환산 시간 저장(FO). FM 은 API 로 읽기·저장 200·다른 필드 403·FW/AM 403(통과). **FM 화면은 입력란 없음 → QA-D-064(예상 실패)** |
| SCR-NOTIF-01/M-02 (227) | `notification/real/notification.real.ts` 2 | 알림함 조회·읽음, 푸시 구독 등록·해제(브라우저 API 스텁, 외부 푸시 호출 0), 남의 알림함 비어 있음·남의 알림 읽음 처리 거절 |
| SCR-EQUIP-01 (228) | `equipment/real/equipment.real.ts` 2 | 요약 90,000원 → 사유 필수 정정(3h→4h) → 120,000원 재계산·요약 갱신, AM 요약 열람, FW 화면 차단·cost-summary 403·단가 전송 403·응답 금액 키 0 |
| 사진 재시도 (231 이월) | `qa_w2_gate/real/photo_retry.real.ts` 2 | API: 같은 키 = 같은 file_id, 새 키 = 새 사진, 129자 키 400. UI: 서버는 저장·응답 유실을 흉내 → 같은 키로 재시도 → 사진 1장, file_id 일치(TC-FR-WORK-10-20) |
| QA-D-061 | `qa_w2_gate/real/fake_vs_real.real.ts` 3 | 실제 응답 형태가 모의와 같음 |
| FW 정정 모드 (231) | `work_log_mobile/real/work_log_correction.real.ts` 2 (WO-231 스펙을 내 드라이버로 독립 재실행) | 통과 |
접근성(axe, serious·critical)은 위 실백엔드 화면 전부에서 0.

## 3. 사전 WO 검증
- 사진 xfail 해제(`tests/qa/test_w2_gate.py`) + 보강, 신규 qa IT 4건: TC-FR-WORK-07-14·06-18·10-19·LABOR-07-08 (모두 첫 실행 통과).
- QA-D-054: `grep "fetch("` — `frontend/src` 에 직접 호출 없음(주입 전송 1곳).
- QA-D-063: 위 2회 연속 실패 0.

## 4. 케이스 정정·추가 (`test_cases.csv` 7행 변경만, 1,570→1,575, CRLF·BOM 유지, `gen_test_cases --force` 미사용)
스크립트 `results/QA-WO-232-case-corrections.py`(`--dry` 지원). 사유는 각 행 Spec_Ref 끝 `[재지정|추가 2026-11-27, WO-232; …]`.
- 재지정: TC-FR-WORK-07-10(E2E), 07-11(E2E) — 대상 화면에 SCR-WORK-M-01 정정 모드 추가, 기존 기대 결과 유지(+정정 모드 기대 문장 추가). TC-FR-AUTH-06-04 불변.
- 추가: TC-FR-WORK-07-14(IT, FW 금액 키 PATCH = 거부·미변경, 400/403), 06-18(IT), 10-19(IT), 10-20(E2E, 실백엔드), LABOR-07-08(IT).
- 원문(변경 전) 보존은 부록 A.

## 5. 보류 FR 재판정(matrix 상태 열은 `trace_check --write` 가 산출, 구조 열 불변)
| FR | Test_Status | 판정 |
|---|---|---|
| FR-WORK-07, FR-WORK-10 | Passing(전 케이스) | 보류 사유(QA-D-058·053) 해소 → 웨이브 종료 커밋 후 Evidence 기록으로 Done 가능 |
| FR-MATERIAL-03, LABOR-02, LABOR-03, EQUIP-02 | Passing | SCR-COST-01 몫이 WO-321 소관 — 보류 유지 |
| FR-CYCLE-07·08 | Passing | 이번 범위 밖(기존 보류 사유 유지) |
| FR-LABOR-07 | Done 유지 | 단, FM 화면 갭은 QA-D-064 로 등록 |

## 6. 실행하지 않은/확인 못 한 항목
실기기 푸시·카메라·사람 기준 1분 측정(W5), WO-224·223 실백엔드 스펙 재실행(WO-229 에서 통과, 이번 변경 없음), 기존 `e2e-real/notification_real.spec.ts` 는 수정 불가 경로라 복사본으로 실행. 운영 `farm_db` public 은 읽지도 쓰지도 않았다.

## 부록 A. 정정 전 원문
### TC-FR-WORK-07-10(E2E) — 재지정 (ADR-0177 결정 4(현장작업자 본인 일지 수정 = SCR-WORK-M-01 정정 모드), RESULT-WO-231 §5 A-1(/m/work/mine, /m/work/:workLogId/edit), QA-D-058; 기존 관리자 화면 대상·기대 결과는 유지하고 대상 화면을 추가)
- 변경 전 Title: 화면 흐름 — SCR-WORK-01, SCR-WORK-02
- 변경 전 Preconditions: 해당 권한 역할로 로그인, 선행 데이터 준비
- 변경 전 Steps: 화면 진입 → 목록/상세 확인 → 주 Action 수행
- 변경 전 Expected: API 호출·응답이 화면에 반영(성공 메시지·갱신), 실패 시 표준 오류 메시지. FR: 현장 작업자는 본인이 작성한 작업일지를 해당 월이 마감되기 전까지 직접 수정할 수 있어야 한다.
- 변경 전 Spec_Ref: 화면설계명세서 SCR-WORK-01, SCR-WORK-02 · [재지정 2026-11-20, PD-17/WO-216: 원문 대상 화면 SCR-WORK-01, SCR-WORK-02, SCR-WORK-M-01 중 이 FR 과 관련 없는 화면 제외·누락 화면 보완; 화면설계명세서 Core v1.33 §1 화면 목록 "관련 FR" 열과 각 화면 절의 FR 표기 기준으로 재지정]
- 변경 전 Status: Redefined(PD-17; 대상 화면 재지정)

### TC-FR-WORK-07-11(E2E) — 재지정 (ADR-0177 결정 4(현장작업자 본인 일지 수정 = SCR-WORK-M-01 정정 모드), RESULT-WO-231 §5 A-1(/m/work/mine, /m/work/:workLogId/edit), QA-D-058; 기존 관리자 화면 대상·기대 결과는 유지하고 대상 화면을 추가)
- 변경 전 Title: 화면 권한 — 권한 없는 역할은 메뉴·버튼이 숨겨지거나 사유와 함께 비활성
- 변경 전 Preconditions: 허용 역할 / 비허용 역할 각각 로그인
- 변경 전 Steps: 같은 화면 진입 후 Action 확인
- 변경 전 Expected: 비허용 역할: 메뉴 비노출 또는 버튼 비활성+사유(CLAUDE 행 단위 CRUD 규칙), 직접 URL 진입도 차단. 민감정보(판매단가·손익)는 FIELD_WORKER 에 미노출
- 변경 전 Spec_Ref: 화면설계명세서 · ADR-0061
- 변경 전 Status: Defined

