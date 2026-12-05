# QA-WO-229 — W2 게이트: 독립 재실행·실백엔드 E2E·케이스 정정·매트릭스 (2026-11-27)

## 판정
**조건부 PASS.** 백엔드+qa 2930건 첫 실행 2928 통과·1 실패·1 xfail(둘 다 이 게이트가 정리한 `tests/qa` 하네스 문제, 아래 §3), 정리 후 `tests/qa` 66 통과·1 xfail(신규 결함 QA-D-053). 프런트 단위 495/495, typecheck 0, build 성공, 기본 구성 Playwright는 4회 전체 재실행(1158·1158·1158·1160건) 끝에 **1159 통과·0 실패·1 skip(모바일 전용 규칙)**, 앞 3회에는 역할 루프 타임아웃 7건(QA-D-063)이 있었다. 실백엔드 E2E는 WO-223 이월 3건을 두 뷰포트로 통과(데스크톱 4회 반복 포함). **W2 42 FR의 케이스 364건이 전부 최종 통과**(`trace_check` 결함 0, `trace_render --check` 일치). 다만 **34 FR만 Done 후보**이고 8 FR은 보류한다(§9). 신규 결함 QA-D-053~063(Medium 4, Low 4, Info 3), 해소 확인 QA-D-041~052.

## 1. 실행한 명령과 최초 실행 결과 (재시도 없음, 최초 실패는 그대로 기록)
| 명령 | 최초 결과 |
|---|---|
| `python -m pytest tests/backend tests/qa -p no:cacheprovider -q --junitxml=reports/w229/junit-be-first.xml` | **2930건: 2928 통과 · 1 실패 · 1 xfail**, 1627 s. 실패 `tests/qa/test_w2_gate.py::test_field_worker_receives_no_money_key_in_any_w2_response`(FIELD_WORKER 가 단가를 보내 ADR-0176 §2 의 403), xfail 은 QA-D-041 의 낡은 마커. 두 건 모두 수집 시점의 낡은 `tests/qa` 이고 §3 에서 고침 |
| `python -m pytest tests/qa`(정리 후) | **66 통과 · 1 xfail**(QA-D-053), 45 s, `reports/w229/junit-qa-final.xml`. `ruff check backend tests`·`mypy app`(backend)·`mypy backend/app`(루트) 0 |
| `cd frontend && npm test` | 47 파일 **495 통과**, 1.7 s (`reports/w229/junit-fe-unit-first.xml`) |
| `npm run typecheck` / `npm run build` | 오류 0(2회) / 성공 |
| `npx playwright test`(기본 구성, 모의, 8 워커) 1회차 | **1158건: 1153 통과 · 4 실패 · 1 skip**, 13.6 min. 실패 4건 = `work_log_quick.spec.ts` ROLE 7역할 루프(TC-FR-WORK-02-05/03-05/04-05/05-04) 30 s 타임아웃 |
| 같은 명령 2회차 | 1158건: 1156 통과 · **1 실패**(`work_log_admin.spec.ts` TC-FR-WORK-06-14, 역할별 새 컨텍스트 30 s) · 1 skip |
| 같은 명령 3회차(`test.slow()` 일부 추가 후) | 1158건: 1155 통과 · **2 실패**(`equipment_screen.spec.ts` TC-FR-EQUIP-02-05 desktop·mobile, 역할 루프) · 1 skip |
| 같은 명령 4회차(역할 루프 전부 `test.slow()` 후, qa 신규 spec 포함) | **1160건: 1159 통과 · 0 실패 · 1 skip**, 12.6 min. `reports/junit-fe-e2e.xml` = `reports/w229/junit-fe-e2e-final.xml` |
| qa 신규 spec `qa_w2_gate/mobile_halves.spec.ts` | 첫 실행 20건 중 18 통과·**2 실패**(내 테스트 오류: 코드 목록 요청을 `fake.urls` 로 잡으려 했으나 그 가짜는 work-logs 경로만 기록) → 수정 후 22, 마스터 반쪽 추가 후 **24/24** (`junit-fe-qa-halves.xml`) |
| 실백엔드 E2E(아래 §2) | 전부 첫 실행 통과 |
| `python -m app.db.sweep` | **orphan test_* schemas: 0**(실행 후) |
| `trace_check.py --write` → `trace_render.py` → `trace_render.py --check` | 결함 **0**, 일치(§8) |

앞 3회 Playwright 실패는 **앱 결함이 아니다**: 7건 모두 단독·워커 2개로 21.6 s(7케이스)에 통과, 실패 메시지는 `Test timeout of 30000ms exceeded`(로그인 대기)였다. 단 매번 다른 테스트가 걸린 것은 구조 문제이므로 **QA-D-063** 으로 등록했다.

## 2. 실백엔드 E2E (임시 스키마 `test_<hex>`, 대문자 `D:\` 경로, 매 세션 DROP)
| 세션 | 결과 | 확인한 것 |
|---|---|---|
| WO-223 이월 3건(신규 `tests/frontend/e2e/work_log_mobile/real/work_log_mobile.real.ts`), 데스크톱 뷰포트 4회 반복 + 모바일 390×844 1회 | **3/3 ×5회 모두 통과**(첫 실행부터) | ① 온라인 등록: FIELD_WORKER 가 `/m/work/new` 저장 → `POST /work-logs/sync` 200 `SYNCED`, 서버 일지 +1, 응답에 단가·금액 키 없음, axe 0 ② 오프라인 저장→재연결: 임시저장(서버 0건) → 복구 후 자동 전송 서버 +1(SYNCED 1회), **같은 요청 재전송은 `DUPLICATE`·`summary.duplicate=1`·서버 건수 그대로** ③ 충돌: 같은 키·다른 내용이 먼저 서버에 있을 때 `CONFLICT`, 서버 값 유지·`sync_status=SYNC_FAILED`·일지 1건, 폰에는 '관리자 검토 대기'와 로컬/서버 비교 표만 있고 해결·덮어쓰기 버튼 없음 |
| WO-221 작형(`cycle_real.real.ts`) | 5/5 | 등록→서버 합성 식별자·0002 순번·기간/면적 409·FW 배정 작형만·CONSULTANT 읽기 전용 |
| WO-224 작업일지 PC(`work_log_admin.real.ts`) | 3/3 | 정정 이력 전후 값, PC 사진 추가·보기·취소, 마감 월 `CLOSED_PERIOD`, 기록 취소 연쇄(인력 투입), 동기화 충돌 해결, FW 직접 URL 차단·요청 0건 |
| 사이드바 실백엔드(`menu_real.real.ts`) | 8/8 | 아래 §5의 규칙 값이 실제 메뉴와 일치(SYS_ADMIN 18·FIELD_WORKER 17) |
| **미실행** | WO-222(계획)·225(자재)·226(인력)·228(장비)·227(알림) | 실백엔드 스펙이 없다(WO-227 자기보고만 있고 스펙 파일은 `e2e-real/notification_real.spec.ts` — 시드 드라이버가 저장소에 없어 이번에 실행하지 못했다). 백엔드 API 는 tests/backend 로 검증됨. **이월**(§10) |

### NFR 측정(W2 시점, 릴리스 판정은 W5)
| NFR | 측정 | 값 |
|---|---|---|
| NFR-WORK-01(모바일 입력 1분, ADR-0009) | 단계 수: `/m/work/new` 에서 필수 입력 3동작(작형·작업코드 선택, 저장), 홈 계획 카드에서는 2동작('작업 완료 기록' + 저장; 작형·작업코드 사전입력). 실서버 저장 응답 시간(저장 클릭→'저장되었습니다') | 데스크톱 146 ms, 모바일 에뮬레이션 128 ms(스크립트 측정이며 사람 입력 시간이 아님) |
| NFR-WORK-02(오프라인) | 연결 복구→서버에 일지 도착 | 150 ms / 143 ms(폴링 100 ms 간격 포함). 중복 0(DUPLICATE 확인), 입력 유실 0 |
사람 기준 1분 측정·저장 공간 한도·실기기는 W5.

## 3. tests/qa 정리 (`tests/qa/test_w2_gate.py`)
- **FIELD_WORKER 금액 헬퍼**: `W2.material/labor/equipment` 가 FW 호출에도 `unit_price_amount`·`unit_rate_amount` 를 보내 ADR-0176 §2 의 403 에 걸렸다. FW 로 부르면 금액 키를 빼도록 `_no_money_for_worker` 추가(FO·FM 은 그대로). → `test_field_worker_receives_no_money_key_in_any_w2_response` 통과.
- **QA-D-041 xfail(strict) 해제**: 같은 테스트를 FW 가 금액을 보내지 않는 방식으로 재작성(비금액 필드 `quantity`/`work_days` 를 바꿔 **실제로 CONFLICT 가 나는지 단언**하고 서버 단가 98765·표준일당 120000 이 응답에 없음을 단언). 통과.
- **신규** `test_field_worker_sending_money_is_refused`(QA-D-047 확인): 자재·인력·장비는 403 `PERMISSION_DENIED`, 동기화는 **200 + 항목별 ERROR(403, `money_not_allowed`)·일지 행 0**, FO 는 같은 본문 201. (프런트 모의 서버는 요청 전체 403 이라 실제와 다르다 → QA-D-061)
- **신규 xfail(strict)** `test_photo_upload_retry_with_the_same_key_stores_one_photo`: QA-D-053 재현(같은 키로 두 번 올리면 사진 2행). 결함이 고쳐지면 이 마커는 반드시 제거(모듈 머리말에 기록).
- 공유 모듈 픽스처가 같은 농가에 `labor_rate_standard` 를 두 테스트가 같은 시작일로 넣어 유일 제약을 위반하는 것을 발견 → 존재 확인 후 삽입.
- 결과: `tests/qa/test_w2_gate.py` 22 통과(+1 xfail), `tests/qa` 전체 66 통과 +1 xfail.

## 4. 케이스 정정·재지정 (`docs/traceability/test_cases.csv` 해당 16행만, 1,570건 불변, CRLF·BOM 유지, `gen_test_cases.py --force` 미사용)
스크립트: `docs/orchestration/results/QA-WO-229-case-corrections.py`(`--dry` 지원), 원문은 부록 A. 사유는 각 행 `Spec_Ref` 끝에 `[재지정|재정의|정정 2026-11-27, WO-229; …]` 로 남겼다.
| TC | 구분 | 내용 |
|---|---|---|
| MATERIAL-07-06, LABOR-07-03, EQUIP-05-04 (E2E) | 재지정(PD-17 SCREEN 보류 해소) | 화면 명세 §1 "관련 FR" 열에 FR 이 없다(설계 공백) → 실제 구현·증명 화면 SCR-MATERIAL-01(투입 이력 탭)·SCR-LABOR-01·SCR-EQUIP-01 로 확정. Expected 불변 |
| WORK-06-15, WORK-07-12, WORK-08-05, PLAN-04-06 (E2E) | 재정의(PD-17 OFFLINE 보류 해소) | 명세 §10 "오프라인: PC 미지원(전용)", ADR-0018/0085(오프라인 큐는 신규 일지 입력만). "저장→복구 후 전송" 대신 **단절 시 입력·사유 보존, 안내, 서버 전송 0건, 복구 후 1회만 반영(이력 1건·취소 1건)**, 이력은 "빈 목록과 구별되는 오류 안내+다시 시도", 계획 조회는 "마지막 계획·KPI 유지 후 재조회". 검증 대상이 줄어든 곳 없음(원래 항목이 PC 화면에는 적용 불가) |
| WORK-05-05 (E2E) | 재지정 | 대상 SCR-WORK-M-01 + SCR-HOME-M-01(받아 둔 계획으로 오프라인 입력). Expected 불변 |
| PLAN-06-06/-07/-08 (E2E) | 재지정 | 대상 화면에 **SCR-NOTIF-M-02** 반영(STATE 메모 65·66: PD-10 보류 해제). 06-06 은 "알림 설정" 링크로 M-02 가 열리는 반쪽 테스트를 qa 가 추가 |
| MATERIAL-03-04, LABOR-02-04, LABOR-03-04, EQUIP-02-04 (E2E) | 재정의(W2/W3 분리) | W2 몫(소유 화면)은 통과, **SCR-COST-01 몫은 W3 WO-321 이 같은 TC-ID 로 증명** 전까지 해당 FR Done 보류(WO-216 의 CYCLE-07-09 선례) |
| WORK-06-11 (IT) | 정정 | "backend 수정 요청(QA-D-044)" 문구 삭제 — WO-209b 로 구현이 ADR-0148·ADR-0176 §4(사유 선택, 빈 문자열 400)와 일치. Status 만 정정 |
**명세·구현 불일치(케이스가 아니라 결함/문서)**: 시각 필드명 `created_at` vs `occurred_at`, id 없는 `DELETE /me/push-subscriptions` 표기 → QA-D-060(Info, 코드·케이스 변경 없음).

### 부분 PASS 판정(여러 WO 증거 합산 — 약화·skip·삭제 없음)
합산 기준은 같은 TC-ID 를 가진 테스트가 모두 통과(`trace_check` "가장 나쁜 결과 우선")하고, **다른 반쪽을 증명하는 테스트가 실제로 존재**하는 것이다. 없던 모바일 반쪽은 qa 가 새로 썼다(`tests/frontend/e2e/qa_w2_gate/mobile_halves.spec.ts`, 12 테스트 × 두 뷰포트 = 24건).
| 케이스 | 반쪽 증거 | 판정 |
|---|---|---|
| PLAN-03-04 / 03-06 | WO-222 홈·계획 화면(`home_mobile`, `plan_screen`) + WO-223 M-01 입력·오프라인(`work_log_offline`) — 같은 TC-ID 3개 스펙 | **PASS**(완결) |
| PLAN-04-06 | WO-222 홈 | **PASS**(재정의 후) |
| LABOR-05-06 | WO-224 SCR-WORK-01 인력 정정(WO-226 은 "미증명"이었으나 WO-224 가 소유 화면에서 증명) | **PASS** |
| EQUIP-01-04 / 01-06 | WO-228 SCR-EQUIP-01 + **qa 신규** M-01 장비 행 저장·오프라인 저장→복구 1회 | **PASS** |
| EQUIP-06-04 | WO-228 SCR-EQUIP-01 선택지 + **qa 신규** M-01 선택지(마스터에서 조회) + **qa 신규** SCR-MASTER-01 장비유형 9행(대분류 2·상세 7) | **PASS** |
| EQUIP-07-06 | WO-228 SCR-EQUIP-01 + WO-224 SCR-WORK-01(같은 TC-ID) | **PASS** |
| MATERIAL-01-04 / 01-06 | WO-225 SCR-MATERIAL-01 + **qa 신규** M-01 자재 행·오프라인 | **PASS** |
| LABOR-01-04 / 01-06 | WO-226 SCR-LABOR-01 안내 + **qa 신규** M-01 인력 행·오프라인 | **PASS** |
| WORK-10-12 / 10-14 / 10-18 | WO-224 PC 모달(사진 보기·PC 3장 한도·채널 배지·PC 단절) + **qa 신규** M-01 사진 구역·오프라인 큐 1장·MOBILE 채널 5장 | **PASS**(단, 서버 멱등 부재 QA-D-053 → FR-WORK-10 Done 보류) |
| WORK-05-03 / 05-07 | WO-223 M-01 계획 대비 실적 + WO-224 SCR-WORK-01 (+SCR-PLAN-01 WO-222) — 같은 TC-ID 2개 스펙 | **PASS** |
| MATERIAL-03-04, LABOR-02-04, LABOR-03-04, EQUIP-02-04 | SCR-COST-01 없음 | W2 몫 PASS, **W3 WO-321 이월**(위 표) |
| PLAN-06-06/-07/-08/-11 | WO-227 + qa 신규(06-06 M-02) | PASS(실기기 푸시는 수동 점검표) |

## 5. 사이드바 (`sidebarRule.ts`·`menu_screen.spec.ts`) 병합 값 대조
병렬 WO 가 각자 끝난 시점의 값을 보고했다(221/222: SYS_ADMIN 22→21, 226: 20/19, 225: 19/18, 224·228: 18/17). **병합된 최종 규칙**은 `ROUTE_PERMISSION_BY_NAV_PREFIX` 12개(SCR-CYCLE·PLAN·WORK·EQUIP·LABOR·MATERIAL 추가)이고 값은 규칙에서 자동 산출된다 — **FARM_OWNER 25, FARM_MANAGER 22, SYS_ADMIN 18, FIELD_WORKER 17**(WO-225 의 19/18, WO-226 의 20/19 는 병합 전 중간값). `W1_SNAPSHOT` 은 이미 18/17 이었고 값을 바꾸지 않았다(규칙 일치). 모의 `menu_screen.spec.ts` 28/28, 실백엔드 `menu_real.real.ts` 8/8 로 실제 메뉴와 대조했다. 값이 실제와 같다는 것을 주석에 남겼다(이름은 `W1_SNAPSHOT` 유지).

## 6. 역할별·접근성·오프라인 반복
- 역할 노출·직접 URL 차단·금액 비노출은 모의 E2E 의 7역할 케이스(WORK-xx-05/06, MATERIAL/LABOR/EQUIP 권한 케이스)가 전부 통과, 응답 본문 기준은 `tests/qa`(FW 금액·IDOR·권한 매트릭스) 통과.
- axe(serious·critical 0)는 모든 화면 스펙이 단언하고 1160건 중 실패 0. 실백엔드 3개 세션도 axe 단언 포함.
- 모바일 오프라인 반복: 실백엔드 `real 2` 데스크톱 4회·모바일 1회 모두 중복 0(`DUPLICATE`), 모의 오프라인 케이스(자재·인력·장비·사진 포함)도 두 뷰포트 통과.

## 7. 신규 결함 (`docs/orchestration/DEFECTS.md` QA-D-053~063)
| ID | 심각도 | 요약 | 담당 |
|---|---|---|---|
| QA-D-053 | Medium | 사진 업로드 서버 멱등 키 부재(재시도 시 2장 저장, xfail strict 재현) | 설계(ADR)→backend |
| QA-D-054 | Low | 공유 `ApiClient` 의 multipart·Blob 미지원(우회 2곳) | frontend |
| QA-D-055 | Medium | 작업일지 관리자 화면 전용 권한 코드 부재(`WORK_LOG_VIEW`+`WORK_PLAN_UPDATE` 대용) | 기획→backend/frontend |
| QA-D-056 | Low | 마감 월 조회 API 부재(입력 후에야 409; FO·FM, SCR-WORK-01 등) | backend |
| QA-D-057 | Low | "취소 포함" 조회 API 부재(FO·FM, SCR-WORK-01) | backend·설계 |
| QA-D-058 | Medium | FR-WORK-07 현장 작업자 본인 일지 수정 화면 경로 없음(어떤 케이스도 UI 로 증명 안 함) | 기획→frontend |
| QA-D-059 | Low | FARM_MANAGER 하루 환산 시간 조회·저장 불가(LABOR_MANAGE vs ACCOUNT_MANAGE) | 설계 |
| QA-D-060 | Info | 알림 명세 필드명·DELETE 표기·관련 FR 열 드리프트 | 설계 문서 |
| QA-D-061 | Info | 프런트 모의 서버가 FW 금액을 요청 전체 403 으로 답함(실제는 항목별 ERROR) | frontend |
| QA-D-062 | Info | 작형 명세와 구현 3건 불일치(FW 접근·중복 409·전이) | 설계 문서 |
| QA-D-063 | Medium | 기본 구성 Playwright 역할 루프 30 s 타임아웃 재발(3회 매번 다른 테스트) — `test.slow()` 일괄 완화, 구조 개선 요청 | frontend |
해소 확인: QA-D-041~048·050·052 Closed, 049 Open(Info), 051 Info 유지 — 근거는 DEFECTS.md "기존 결함 상태 갱신 (WO-229)".

## 8. 매트릭스·추적성
- `trace_check.py --write`: rows 164, JUnit TC 767, **결함 0**. W2 42 FR: 전부 `Test_Status=Passing`, `Overall=In Progress`(Evidence 없음 — 커밋 전 Done 금지). `trace_render.py --check` 일치. 트레이스 오염 방지로 `reports/junit-fe-WO-221-menu-before.xml`(수정 전 실패 증거인데 이름에 `before-impl` 가 없어 현재 결과로 읽히던 파일, FR-MENU-01 을 Failing 으로 만듦)을 `reports/archive-selfreports/` 로 이동(삭제 아님).
- Done 후보 `docs/orchestration/results/w2_done_candidates.json`: **34 FR**(전 계층 Done·전 TC 통과·보류 사유 없음), 보류 8 FR(excluded 에 사유). Evidence 는 메인이 W2 커밋 후 `python scripts/w2_fill_evidence.py <hash>`.
- W2 42 FR 케이스 통과표(최초/최종). **최초** = 이 WO 의 첫 실행(BE 첫 실행 + Playwright 1회차 + 단위 + qa 신규 spec 첫 실행). Playwright 2·3회차의 첫 실패(WORK-06-14, EQUIP-02-05)는 §1 에 별도 기록.

| FR | 케이스 | 최초 통과 | 최초 실패 | 최초 미실행 | 최종 통과 | 최종 실패 | 최종 미증명 |
|---|---|---|---|---|---|---|---|
| FR-CYCLE-01 | 7 | 7 | 0 | 0 | 7 | 0 | 0 |
| FR-CYCLE-02 | 7 | 7 | 0 | 0 | 7 | 0 | 0 |
| FR-CYCLE-03 | 9 | 9 | 0 | 0 | 9 | 0 | 0 |
| FR-CYCLE-04 | 6 | 6 | 0 | 0 | 6 | 0 | 0 |
| FR-CYCLE-05 | 8 | 8 | 0 | 0 | 8 | 0 | 0 |
| FR-CYCLE-06 | 5 | 5 | 0 | 0 | 5 | 0 | 0 |
| FR-CYCLE-07 | 9 | 9 | 0 | 0 | 9 | 0 | 0 |
| FR-CYCLE-08 | 8 | 8 | 0 | 0 | 8 | 0 | 0 |
| FR-PLAN-01 | 7 | 7 | 0 | 0 | 7 | 0 | 0 |
| FR-PLAN-02 | 13 | 13 | 0 | 0 | 13 | 0 | 0 |
| FR-PLAN-03 | 7 | 7 | 0 | 0 | 7 | 0 | 0 |
| FR-PLAN-04 | 9 | 9 | 0 | 0 | 9 | 0 | 0 |
| FR-PLAN-05 | 9 | 9 | 0 | 0 | 9 | 0 | 0 |
| FR-PLAN-06 | 11 | 11 | 0 | 0 | 11 | 0 | 0 |
| FR-WORK-01 | 9 | 9 | 0 | 0 | 9 | 0 | 0 |
| FR-WORK-02 | 8 | 7 | 1 | 0 | 8 | 0 | 0 |
| FR-WORK-03 | 9 | 8 | 1 | 0 | 9 | 0 | 0 |
| FR-WORK-04 | 9 | 8 | 1 | 0 | 9 | 0 | 0 |
| FR-WORK-05 | 7 | 6 | 1 | 0 | 7 | 0 | 0 |
| FR-WORK-06 | 17 | 17 | 0 | 0 | 17 | 0 | 0 |
| FR-WORK-07 | 13 | 13 | 0 | 0 | 13 | 0 | 0 |
| FR-WORK-08 | 7 | 7 | 0 | 0 | 7 | 0 | 0 |
| FR-WORK-10 | 18 | 18 | 0 | 0 | 18 | 0 | 0 |
| FR-MATERIAL-01 | 8 | 8 | 0 | 0 | 8 | 0 | 0 |
| FR-MATERIAL-02 | 6 | 6 | 0 | 0 | 6 | 0 | 0 |
| FR-MATERIAL-03 | 8 | 8 | 0 | 0 | 8 | 0 | 0 |
| FR-MATERIAL-04 | 8 | 8 | 0 | 0 | 8 | 0 | 0 |
| FR-MATERIAL-05 | 7 | 7 | 0 | 0 | 7 | 0 | 0 |
| FR-MATERIAL-07 | 10 | 10 | 0 | 0 | 10 | 0 | 0 |
| FR-MATERIAL-08 | 13 | 13 | 0 | 0 | 13 | 0 | 0 |
| FR-LABOR-01 | 7 | 7 | 0 | 0 | 7 | 0 | 0 |
| FR-LABOR-02 | 7 | 7 | 0 | 0 | 7 | 0 | 0 |
| FR-LABOR-03 | 7 | 7 | 0 | 0 | 7 | 0 | 0 |
| FR-LABOR-04 | 8 | 8 | 0 | 0 | 8 | 0 | 0 |
| FR-LABOR-05 | 8 | 8 | 0 | 0 | 8 | 0 | 0 |
| FR-LABOR-06 | 13 | 13 | 0 | 0 | 13 | 0 | 0 |
| FR-LABOR-07 | 7 | 7 | 0 | 0 | 7 | 0 | 0 |
| FR-EQUIP-01 | 8 | 8 | 0 | 0 | 8 | 0 | 0 |
| FR-EQUIP-02 | 7 | 7 | 0 | 0 | 7 | 0 | 0 |
| FR-EQUIP-05 | 6 | 6 | 0 | 0 | 6 | 0 | 0 |
| FR-EQUIP-06 | 6 | 5 | 1 | 0 | 6 | 0 | 0 |
| FR-EQUIP-07 | 8 | 8 | 0 | 0 | 8 | 0 | 0 |
| **합계** | 364 | 359 | 5 | 0 | 364 | 0 | 0 |

## 9. Done 보류 FR(8) — 사유
| FR | 사유 |
|---|---|
| FR-CYCLE-07, FR-CYCLE-08 | 케이스의 W3 부분(profit-summary 목표 미설정, 수확·판매·손익 연결)이 같은 TC-ID 로 W3 에서 증명돼야 함(WO-216 재정의, WO-308/316) |
| FR-MATERIAL-03, FR-LABOR-02, FR-LABOR-03, FR-EQUIP-02 | SCR-COST-01 몫이 W3 WO-321 에서 같은 TC-ID 로 증명돼야 함(§4) |
| FR-WORK-07 | QA-D-058: 현장 작업자 본인 수정 화면이 없고 UI 로 증명하는 케이스가 없음(결정 필요) |
| FR-WORK-10 | QA-D-053: 사진 업로드 서버 멱등 부재(케이스 10-14 의 "중복 등록 없음"을 서버가 보장 못 함) |
참고: FR-PLAN-06 은 후보에 남기되 실기기 푸시 수신은 수동 점검표(Gate 5)이며 자동 케이스 범위 밖이다.

## 10. 이월·요청 목록
- **W3 초**: ① 실백엔드 E2E 스펙 추가 — SCR-PLAN-01/02(222), SCR-MATERIAL-01(225), SCR-LABOR-01(226), SCR-EQUIP-01(228), SCR-NOTIF-01/M-02(227) ② `ApiClient.postForm/getBlob`(QA-D-054, `frontend/src/api/` 동결 → 총괄 승인 소규모 WO) ③ `fakeWork.ts` FW 금액 응답을 실제(항목별 ERROR)로 맞춤(QA-D-061) ④ 역할 루프를 케이스당 1역할로 쪼개거나 `playwright.config.ts` 의 `timeout` 상향(QA-D-063; 동결 영역 요청).
- **W3 케이스 인계**: WO-321 이 TC-FR-MATERIAL-03-04·LABOR-02-04·LABOR-03-04·EQUIP-02-04 를 SCR-COST-01 에서 같은 ID 로 증명, WO-308/316 이 CYCLE-07-09·08-07 의 W3 부분 증명.
- **결정 필요(총괄이 PENDING_DECISIONS 에)**: QA-D-053(사진 멱등 키 ADR), QA-D-055(작업일지 관리자 권한 코드), QA-D-058(FW 본인 수정 경로 vs FR 문구), QA-D-059(하루 환산 시간 권한).
- **Gate 5**: DDL 26·27·28 운영 `farm_db` 적용(임시 스키마에서만 검증됨), VAPID·실기기 푸시 점검표, NFR-04~08 실측.
- 공유 파일 변경 요청: `frontend/src/api/`(multipart·Blob), `frontend/playwright.config.ts`(timeout), `backend/app/core/files` `has_owner_check` 공개(WO-210 요청, 이번에는 하지 않음 — 테스트가 비공개 `_checks` 를 읽는 한 결함은 아님).

## 11. 변경 파일 (수정 가능 경로 안)
`tests/qa/test_w2_gate.py` · `tests/frontend/e2e/qa_w2_gate/mobile_halves.spec.ts`(신규) · `tests/frontend/e2e/work_log_mobile/real/work_log_mobile.real.ts`(신규, 실백엔드 반쪽 + NFR 측정) · `tests/frontend/e2e/menu/support/sidebarRule.ts`(주석) · `tests/frontend/e2e/**` 역할 루프 케이스 37곳+`roleCheck` 에 `test.slow()` 한 줄(단언 변경 없음, 파일 목록은 `git diff --stat tests/frontend/e2e`) · `docs/traceability/test_cases.csv`(16행)·`matrix.csv`(상태 열·Test_IDs 파생)·`TRACEABILITY_MATRIX.md`·설계 뷰는 `trace_render` 산출 · `docs/orchestration/DEFECTS.md` · `results/QA-WO-229.md`·`RESULT-WO-229.md`·`QA-WO-229-case-corrections.py`·`w2_done_candidates.json` · `wo/WO-229.md`(진행 로그) · `reports/`(gitignore). 구현 코드·명세·ADR 수정 0건, 운영 DB·DDL 0건. 드라이버(저장소 밖 스크래치): `w229_mobile_real.py`(+WO-221/224/menu 기존 드라이버 재사용).

---
# 부록 A — 정정 전 원문 (변경 전 Title/Preconditions/Steps/Expected/Spec_Ref/Status)

### TC-FR-MATERIAL-07-06(E2E) — 재지정 (자재 투입 정정(FR-MATERIAL-07)은 WO-225 가 SCR-MATERIAL-01 의 "투입 이력" 탭에서 구현·증명(RESULT-WO-225 §5 A-4); 화면설계명세서 Core v1.33 §1 "관련 FR" 열에 이 FR 이 없다(설계 공백, 설계 담당 후속) — 구현·증명 화면은 아래로 확정)
- 변경 전 Title: 화면 흐름 — SCR-MATERIAL-01
- 변경 전 Preconditions: 해당 권한 역할로 로그인, 선행 데이터 준비
- 변경 전 Steps: 화면 진입 → 목록/상세 확인 → 주 Action 수행
- 변경 전 Expected: API 호출·응답이 화면에 반영(성공 메시지·갱신), 실패 시 표준 오류 메시지. FR: 현장 작업자 또는 농장 관리자는 마감 전 작업일지의 자재 사용 기록(수량·단위·단가)을 사유와 함께 정정할 수 있어야 하며, 시스템은 자재비와 재고 차감 수량을 함께 재계산해야 한다. 잘못 추가된…
- 변경 전 Spec_Ref: 화면설계명세서 SCR-MATERIAL-01
- 변경 전 Status: Defined

### TC-FR-LABOR-07-03(E2E) — 재지정 (일당(DAY)·도급(JOB) 구분·하루 환산 시간 설정은 WO-226 이 SCR-LABOR-01 에서 구현·증명(RESULT-WO-226); 화면설계명세서 Core v1.33 §1 "관련 FR" 열에 이 FR 이 없다(설계 공백, 설계 담당 후속) — 구현·증명 화면은 아래로 확정)
- 변경 전 Title: 화면 흐름 — SCR-LABOR-01
- 변경 전 Preconditions: 해당 권한 역할로 로그인, 선행 데이터 준비
- 변경 전 Steps: 화면 진입 → 목록/상세 확인 → 주 Action 수행
- 변경 전 Expected: API 호출·응답이 화면에 반영(성공 메시지·갱신), 실패 시 표준 오류 메시지. FR: 시스템은 인력 투입 단가 기준을 일당(DAY)과 도급(JOB)으로 구분하고, 시간 입력은 농장 설정의 하루 환산 시간으로 일수에 환산할 수 있어야 한다. 도급 금액은 현금기준과 경영원가기준이 같으…
- 변경 전 Spec_Ref: 화면설계명세서 SCR-LABOR-01
- 변경 전 Status: Defined

### TC-FR-EQUIP-05-04(E2E) — 재지정 (장비 대분류·상세코드별 조회는 WO-228 이 SCR-EQUIP-01 에서 구현·증명(RESULT-WO-228 §5-3); 화면설계명세서 Core v1.33 §1 "관련 FR" 열에 이 FR 이 없다(설계 공백, 설계 담당 후속) — 구현·증명 화면은 아래로 확정)
- 변경 전 Title: 화면 흐름 — SCR-EQUIP-01
- 변경 전 Preconditions: 해당 권한 역할로 로그인, 선행 데이터 준비
- 변경 전 Steps: 화면 진입 → 목록/상세 확인 → 주 Action 수행
- 변경 전 Expected: API 호출·응답이 화면에 반영(성공 메시지·갱신), 실패 시 표준 오류 메시지. FR: 시스템관리자는 장비를 대분류(장비유형)와 상세코드(개별 장비)로 구분하여 관리할 수 있어야 한다.
- 변경 전 Spec_Ref: 화면설계명세서 SCR-EQUIP-01
- 변경 전 Status: Defined

### TC-FR-WORK-06-15(E2E) — 재정의 (화면설계명세서 Core v1.33 SCR-WORK-01·SCR-WORK-02·SCR-PLAN-01 §10 "오프라인: PC 미지원(전용)", ADR-0018/0085(오프라인 큐는 신규 작업일지 입력만), RESULT-WO-224 §5 A-1·RESULT-WO-222 §5-2)
- 변경 전 Title: 모바일 — 네트워크 불안정 시 입력 보존·재시도
- 변경 전 Preconditions: 모바일 뷰포트, 네트워크 차단/복구
- 변경 전 Steps: 입력 중 네트워크 차단 → 저장 → 복구
- 변경 전 Expected: 입력값 유실 없음, 복구 후 전송, 중복 등록 없음
- 변경 전 Spec_Ref: ADR-0018 · NFR-WORK-02
- 변경 전 Status: Defined

### TC-FR-WORK-07-12(E2E) — 재정의 (화면설계명세서 Core v1.33 SCR-WORK-01·SCR-WORK-02·SCR-PLAN-01 §10 "오프라인: PC 미지원(전용)", ADR-0018/0085(오프라인 큐는 신규 작업일지 입력만), RESULT-WO-224 §5 A-1·RESULT-WO-222 §5-2)
- 변경 전 Title: 모바일 — 네트워크 불안정 시 입력 보존·재시도
- 변경 전 Preconditions: 모바일 뷰포트, 네트워크 차단/복구
- 변경 전 Steps: 입력 중 네트워크 차단 → 저장 → 복구
- 변경 전 Expected: 입력값 유실 없음, 복구 후 전송, 중복 등록 없음
- 변경 전 Spec_Ref: ADR-0018 · NFR-WORK-02
- 변경 전 Status: Defined

### TC-FR-WORK-08-05(E2E) — 재정의 (화면설계명세서 Core v1.33 SCR-WORK-01·SCR-WORK-02·SCR-PLAN-01 §10 "오프라인: PC 미지원(전용)", ADR-0018/0085(오프라인 큐는 신규 작업일지 입력만), RESULT-WO-224 §5 A-1·RESULT-WO-222 §5-2)
- 변경 전 Title: 모바일 — 네트워크 불안정 시 입력 보존·재시도
- 변경 전 Preconditions: 모바일 뷰포트, 네트워크 차단/복구
- 변경 전 Steps: 입력 중 네트워크 차단 → 저장 → 복구
- 변경 전 Expected: 입력값 유실 없음, 복구 후 전송, 중복 등록 없음
- 변경 전 Spec_Ref: ADR-0018 · NFR-WORK-02
- 변경 전 Status: Defined

### TC-FR-PLAN-04-06(E2E) — 재정의 (화면설계명세서 Core v1.33 SCR-WORK-01·SCR-WORK-02·SCR-PLAN-01 §10 "오프라인: PC 미지원(전용)", ADR-0018/0085(오프라인 큐는 신규 작업일지 입력만), RESULT-WO-224 §5 A-1·RESULT-WO-222 §5-2, SCR-HOME-M-01 §10 "네트워크 단절: 마지막으로 받은 계획 표시")
- 변경 전 Title: 모바일 — 네트워크 불안정 시 입력 보존·재시도
- 변경 전 Preconditions: 모바일 뷰포트, 네트워크 차단/복구
- 변경 전 Steps: 입력 중 네트워크 차단 → 저장 → 복구
- 변경 전 Expected: 입력값 유실 없음, 복구 후 전송, 중복 등록 없음
- 변경 전 Spec_Ref: ADR-0018 · NFR-WORK-02
- 변경 전 Status: Defined

### TC-FR-WORK-05-05(E2E) — 재지정 (계획 연결 작업일지는 모바일 SCR-WORK-M-01 에서 입력(RESULT-WO-223 §4), FR-WORK-05 의 SCR-WORK-01 은 PC 미지원 조회; 화면설계명세서 Core v1.33 §1 "관련 FR" 열에 이 FR 이 없다(설계 공백, 설계 담당 후속) — 구현·증명 화면은 아래로 확정)
- 변경 전 Title: 모바일 — 네트워크 불안정 시 입력 보존·재시도
- 변경 전 Preconditions: 모바일 뷰포트, 네트워크 차단/복구
- 변경 전 Steps: 입력 중 네트워크 차단 → 저장 → 복구
- 변경 전 Expected: 입력값 유실 없음, 복구 후 전송, 중복 등록 없음
- 변경 전 Spec_Ref: ADR-0018 · NFR-WORK-02
- 변경 전 Status: Defined

### TC-FR-PLAN-06-06(E2E) — 재지정 (STATE 후속 메모 65(PD-10 보류 해제: SCR-NOTIF-M-02 를 FR-PLAN-06 의 푸시 구독 UI 로 연결)·66, RESULT-WO-227 §5-1, 화면설계명세서 SCR-NOTIF-M-02(푸시 알림 설정))
- 변경 전 Title: 화면 흐름 — SCR-NOTIF-01, SCR-HOME-M-01, SCR-PLAN-01
- 변경 전 Preconditions: 해당 권한 역할로 로그인, 선행 데이터 준비
- 변경 전 Steps: 화면 진입 → 목록/상세 확인 → 주 Action 수행
- 변경 전 Expected: API 호출·응답이 화면에 반영(성공 메시지·갱신), 실패 시 표준 오류 메시지. FR: 시스템은 예정일이 지났으나 대응하는 작업일지가 등록되지 않은 작업계획을 미진행으로 판단하고, 할당된 작업자에게 푸시 알림을 제공할 수 있어야 한다.
- 변경 전 Spec_Ref: 화면설계명세서 SCR-NOTIF-01, SCR-HOME-M-01, SCR-PLAN-01 · [재지정 2026-11-20, PD-17/WO-216: 원문 대상 화면 SCR-PLAN-01, SCR-PLAN-02, SCR-HOME-M-01 중 이 FR 과 관련 없는 화면 제외·누락 화면 보완; 화면설계명세서 Core v1.33 §1 화면 목록 "관련 FR" 열과 각 화면 절의 FR 표기 기준으로 재지정]
- 변경 전 Status: Redefined(PD-17; 대상 화면 재지정)

### TC-FR-PLAN-06-07(E2E) — 재지정 (STATE 후속 메모 65(PD-10 보류 해제: SCR-NOTIF-M-02 를 FR-PLAN-06 의 푸시 구독 UI 로 연결)·66, RESULT-WO-227 §5-1, 화면설계명세서 SCR-NOTIF-M-02(푸시 알림 설정))
- 변경 전 Title: 화면 권한 — 권한 없는 역할은 메뉴·버튼이 숨겨지거나 사유와 함께 비활성
- 변경 전 Preconditions: 허용 역할 / 비허용 역할 각각 로그인
- 변경 전 Steps: 같은 화면 진입 후 Action 확인
- 변경 전 Expected: 비허용 역할: 메뉴 비노출 또는 버튼 비활성+사유(CLAUDE 행 단위 CRUD 규칙), 직접 URL 진입도 차단. 민감정보(판매단가·손익)는 FIELD_WORKER 에 미노출
- 변경 전 Spec_Ref: 화면설계명세서 · ADR-0061
- 변경 전 Status: Defined

### TC-FR-PLAN-06-08(E2E) — 재지정 (STATE 후속 메모 65(PD-10 보류 해제: SCR-NOTIF-M-02 를 FR-PLAN-06 의 푸시 구독 UI 로 연결)·66, RESULT-WO-227 §5-1, 화면설계명세서 SCR-NOTIF-M-02(푸시 알림 설정), 명세 SCR-NOTIF-M-02 §10 "오프라인: 토글 변경 저장 대기", SCR-NOTIF-01 "오프라인: 마지막으로 받은 목록 표시")
- 변경 전 Title: 모바일 — 네트워크 불안정 시 입력 보존·재시도
- 변경 전 Preconditions: 모바일 뷰포트, 네트워크 차단/복구
- 변경 전 Steps: 입력 중 네트워크 차단 → 저장 → 복구
- 변경 전 Expected: 입력값 유실 없음, 복구 후 전송, 중복 등록 없음
- 변경 전 Spec_Ref: ADR-0018 · NFR-WORK-02
- 변경 전 Status: Defined

### TC-FR-MATERIAL-03-04(E2E) — 재정의 (RESULT-WO-225 §5 A-3 / RESULT-WO-226 §5 A: SCR-COST-01 화면은 W3 WO-321 소관(MASTER_PLAN §W3). W2 는 소유 화면(SCR-MATERIAL-01)에서 같은 TC-ID 로 증명했고, WO-321 이 같은 TC-ID 로 SCR-COST-01 쪽을 증명하기 전에는 FR-MATERIAL-03 의 Done 을 보류한다)
- 변경 전 Title: 화면 흐름 — SCR-COST-01
- 변경 전 Preconditions: 해당 권한 역할로 로그인, 선행 데이터 준비
- 변경 전 Steps: 화면 진입 → 목록/상세 확인 → 주 Action 수행
- 변경 전 Expected: API 호출·응답이 화면에 반영(성공 메시지·갱신), 실패 시 표준 오류 메시지. FR: 시스템은 자재비를 실제 거래단가와 표준단가를 구분해 자동 계산할 수 있어야 한다. 자재 구매 지출은 현금 기준에서 구매일에, 사용분 원가는 경영원가 기준에서 사용일에 비용으로 인식한다.
- 변경 전 Spec_Ref: 화면설계명세서 SCR-COST-01 · [재지정 2026-11-20, PD-17/WO-216: 원문 대상 화면 SCR-MATERIAL-01, SCR-COST-01 중 이 FR 과 관련 없는 화면 제외·누락 화면 보완; 화면설계명세서 Core v1.33 §1 화면 목록 "관련 FR" 열과 각 화면 절의 FR 표기 기준으로 재지정]
- 변경 전 Status: Redefined(PD-17; 대상 화면 재지정)

### TC-FR-LABOR-02-04(E2E) — 재정의 (RESULT-WO-225 §5 A-3 / RESULT-WO-226 §5 A: SCR-COST-01 화면은 W3 WO-321 소관(MASTER_PLAN §W3). W2 는 소유 화면(SCR-LABOR-01)에서 같은 TC-ID 로 증명했고, WO-321 이 같은 TC-ID 로 SCR-COST-01 쪽을 증명하기 전에는 FR-LABOR-02 의 Done 을 보류한다)
- 변경 전 Title: 화면 흐름 — SCR-COST-01
- 변경 전 Preconditions: 해당 권한 역할로 로그인, 선행 데이터 준비
- 변경 전 Steps: 화면 진입 → 목록/상세 확인 → 주 Action 수행
- 변경 전 Expected: API 호출·응답이 화면에 반영(성공 메시지·갱신), 실패 시 표준 오류 메시지. FR: 시스템은 인건비를 작업시간(또는 작업일수)과 인력단가를 기준으로 자동 계산할 수 있어야 한다.
- 변경 전 Spec_Ref: 화면설계명세서 SCR-COST-01 · [재지정 2026-11-20, PD-17/WO-216: 원문 대상 화면 SCR-LABOR-01, SCR-COST-01 중 이 FR 과 관련 없는 화면 제외·누락 화면 보완; 화면설계명세서 Core v1.33 §1 화면 목록 "관련 FR" 열과 각 화면 절의 FR 표기 기준으로 재지정]
- 변경 전 Status: Redefined(PD-17; 대상 화면 재지정)

### TC-FR-LABOR-03-04(E2E) — 재정의 (RESULT-WO-225 §5 A-3 / RESULT-WO-226 §5 A: SCR-COST-01 화면은 W3 WO-321 소관(MASTER_PLAN §W3). W2 는 소유 화면(SCR-LABOR-01)에서 같은 TC-ID 로 증명했고, WO-321 이 같은 TC-ID 로 SCR-COST-01 쪽을 증명하기 전에는 FR-LABOR-03 의 Done 을 보류한다)
- 변경 전 Title: 화면 흐름 — SCR-COST-01, SCR-LABOR-01
- 변경 전 Preconditions: 해당 권한 역할로 로그인, 선행 데이터 준비
- 변경 전 Steps: 화면 진입 → 목록/상세 확인 → 주 Action 수행
- 변경 전 Expected: API 호출·응답이 화면에 반영(성공 메시지·갱신), 실패 시 표준 오류 메시지. FR: 시스템은 무급 자가·가족노동에 대해 현금기준 비용(0원 처리 가능)과 경영원가기준 비용(표준단가 적용)을 각각 산출할 수 있어야 한다.
- 변경 전 Spec_Ref: 화면설계명세서 SCR-COST-01, SCR-LABOR-01 · [재지정 2026-11-20, PD-17/WO-216: 원문 대상 화면 SCR-LABOR-01 중 이 FR 과 관련 없는 화면 제외·누락 화면 보완; 화면설계명세서 Core v1.33 §1 화면 목록 "관련 FR" 열과 각 화면 절의 FR 표기 기준으로 재지정]
- 변경 전 Status: Redefined(PD-17; 대상 화면 재지정)

### TC-FR-EQUIP-02-04(E2E) — 재정의 (RESULT-WO-228 §4: SCR-COST-01/02 가 없어 "비용 추가" 는 비활성+사유로만 증명; SCR-COST-01 화면은 W3 WO-321 소관(MASTER_PLAN §W3). W2 는 소유 화면(SCR-EQUIP-01)에서 같은 TC-ID 로 증명했고, WO-321 이 같은 TC-ID 로 SCR-COST-01 쪽을 증명하기 전에는 FR-EQUIP-02 의 Done 을 보류한다)
- 변경 전 Title: 화면 흐름 — SCR-EQUIP-01, SCR-COST-01
- 변경 전 Preconditions: 해당 권한 역할로 로그인, 선행 데이터 준비
- 변경 전 Steps: 화면 진입 → 목록/상세 확인 → 주 Action 수행
- 변경 전 Expected: API 호출·응답이 화면에 반영(성공 메시지·갱신), 실패 시 표준 오류 메시지. FR: 시스템은 장비비를 사용시간·작업면적·임차단가 중 선택한 기준으로 자동 계산할 수 있어야 한다.
- 변경 전 Spec_Ref: 화면설계명세서 SCR-EQUIP-01, SCR-COST-01
- 변경 전 Status: Defined

### TC-FR-WORK-06-11(IT) — 정정 (QA-D-044 해소(WO-209b, ADR-0176 결정 4: 사유 선택, 사유 없으면 자동 문구, 빈 문자열은 400) — 구현과 케이스가 일치하므로 "backend 수정 요청" 문구를 삭제)
- 변경 전 Title: POST /work-logs/{id}/resolve-conflict — 사유는 선택이고 audit_log 에 전후값이 남는다
- 변경 전 Preconditions: 권한 보유 역할
- 변경 전 Steps: reason 없이 / 있이 호출 후 audit_log·work_log_history 조회
- 변경 전 Expected: reason 없어도 2xx(이력 사유에는 자동 문구 "동기화 충돌 해결: 로컬/서버 값 유지"), audit_log(행위자·역할·before/after) 1건 기록. reason 이 있으면 audit_log.reason 과 이력 사유에 포함. reason 이 문자열이 아니거나 빈 문자열이면 400, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core POST /work-logs/{id}/resolve-conflict · [정정 2026-11-20, WO-216; ADR-0148 결정 2("reason 선택")·API명세 Core §5 resolve-conflict "reason?" 이 우선(ADR > 골격 케이스). 구현은 사유 필수라 결함 QA-D-044]
- 변경 전 Status: Corrected(WO-216; reason 은 선택 — 구현(필수)은 ADR-0148 과 달라 QA-D-044 로 backend 수정 요청)

