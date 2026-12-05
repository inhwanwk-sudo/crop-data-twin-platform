# QA-WO-503 — 핵심 스모크 5 시나리오 전수 · 위험 기반 회귀 5축 · 변이 점검 (qa, 2026-12-04)

범위: 테스트 전략 §6 스모크 5 시나리오(Core+Extended 전체 코드)와 위험 회귀 5축(마감·분리 승인·멱등·오프라인·권한). 대상 FR 없음(신규 FR 0, matrix 상태 열 갱신 0). 기준선: RESULT-WO-429(조건부 PASS). 운영 `farm_db` `public` 은 읽지도 쓰지도 않았고 모든 실행은 임시 스키마 `test_<hex>` 에서만 했다(`python -m app.db.sweep` 종료 시 고아 0).

## 1. 산출물
| 경로 | 내용 |
|---|---|
| `tests/qa/w5_probes.py` | 위험 탐침 21개(수집 안 됨). `W5` 세계 = W4 세계 + DUAL(SALES_MANAGER+ACCOUNT_MANAGER 겸임) + SA(SYS_ADMIN 구성원) |
| `tests/qa/test_w5_risk_regression.py` | 5축 21건(규칙이 살아 있는 코드에서 전부 통과해야 함) |
| `tests/qa/test_w5_mutation.py` | 변이 점검 19건 = 규칙 15종(탐침 19개): 소스 수정 없이 `monkeypatch` 로 규칙을 끄고 **같은 탐침이 AssertionError 로 실패**해야 통과. 각 케이스는 먼저 규칙이 살아 있을 때 탐침이 초록임을 다시 확인 |
| `tests/frontend/e2e/smoke/smoke_w5_chain.real.ts` | 연속 스펙 7 테스트: 가입(OTP 스텁)→준비 계정→필지·작형→전환→…→마감·재오픈을 **한 작형**(`2027-A..-RICE-…-0001`)으로 |
| `tests/frontend/e2e/smoke/real_driver.py` | 실백엔드 구동기(저장소에 신규): 잠금 파일·임시 스키마·시드·OTP 스텁 sink·uvicorn:8000·Playwright·DROP. `W5_MUTATE=distinct|close|replay` 로 규칙을 끈 서버 시험 |

## 2. 스모크 5 시나리오 (실백엔드, 연속 3회 통과 · 이중 처리 0)
| # | 흐름 | 단언 요지(손계산·서버 질의 기준) | 결과 |
|---|---|---|---|
| ① | OTP 오답 거부 → 정답 → 가입 201 → 같은 가입 재시도 거부 → 준비 계정 → 필지·작형 201 → **준비 계정 비용 쓰기 403** → 전환(재전환 409) → **같은 호출 201** → 초대(전화번호)·수락 4역할 → 작형 배정 → 새 대표 사이드바 25 | `crop_cycle_id` 형식·전환 전후 동일 | 통과 |
| ② | 작업계획 → FW 오프라인 동기화(SYNCED) → 재전송 DUPLICATE(로그 1) → 모순 재전송 CONFLICT(로그 1, 덮어쓰기 0) → 작형 PLANNED→IN_PROGRESS(ADR-0010) → 자재·인력·장비 투입 비용 3행 합 = 10×1,500+2×100,000+3×30,000 → 수정 연쇄(노동 3일·자재 20kg, 행 수 불변, 합 421,000) → FW 본문 금액 키 0·비용 API 403 → 비용 화면 | 비용 한 사실 한 행 | 통과 |
| ③ | 수확 3,800 → 초과 판매 거부 → 판매 3,000×2,500 → 같은 키 재생(같은 id)·새 키 409(행 1) → SALES 확정(재확정 409) → **SALES 정산 403**, ACCOUNT 정산 201(= 7,500,000−500,000) → **1원 판매: 대표가 확정하면 대표 정산 403** → 부분 확정 `PARTIALLY_CONFIRMED`(라벨 부분/예상) → 정산 후 `CONFIRMED` → 입금 4,000,000(재생·새 키 409)+3,000,000 → 미수 0 → FW 금액 경로 403 | BMD-0017, FR-PROFIT-07 | 통과 |
| ③′ | **같은 농가 둘째 작형(Extended 변형)**: 로트 800kg → 로트 없는 판매 422 → 배분 판매 300(재생·새 키 409, 재고 500 한 번만) → 확정·정산(재시도 409) → FM 폐기 요청(사진)·요청자 승인 403·FO 승인(재생·새 키 409, 재고 450) → 재해(추정 750,000) → 손익 `loss_factors` **객체** · 순이익 = 매출−비용(재차감 0) → **화면이 한국어·kg/원으로 표시** | ADR-0055, QA-D-088 해소 확인 | 통과 |
| ④ | 손익(현금·경영원가) 서버 값 = 화면, 매출 7,500,002, 경영원가 비용 421,000, 순이익 = 매출−비용, 손익분기 문구, 로트·재해 없는 작형 `loss_factors == []` | | 통과 |
| ⑤ | 화면에서 2027-05 월마감 → 재마감 409 → **7종 쓰기**(작업·투입·비용·판매·정산·입금·오프라인 항목) 409 `CLOSED_PERIOD`+"재오픈" 안내, 건수·합계 불변 → 6월 비용 201(다른 달 영향 0) → Extended(생육) 마감 월 409 → FM 요청 → FM 승인 403 → 화면에서 사유 없이 승인 시 오류·사유 입력 후 승인 → 재승인 409 → 쓰기 201 → 재마감 후 **대표 본인 요청: 승인 버튼 비활성+사유 문구, API 403, 여전히 마감** | ADR-0043·0102 | 통과 |
| 권한 | 최종 사이드바 FM 21·SM 8·AM 10(실로그인) · 타 농가 대표 403·무토큰 401(7개 경로) | | 통과 |

실행: 실백엔드 최초 4회 중 3회는 **테스트 작성 오류**로 실패했고(§6), 이후 통과: Playwright 13.4 s·15.6 s·33.4 s·21.1 s(4회 연속 통과, 이 중 앞의 13.4 s 회차 구동기 포함 벽시계 22 s 측정).

## 3. 회귀 5축 통과표 (`test_w5_risk_regression.py`, 21/21)
| 축 | 새 교차 조합(W1~W4 게이트에 없던 것) | 탐침 | 결과 |
|---|---|---|---|
| 마감 | 6종 금액 쓰기 409+안내+건수 불변+6월 영향 0 | closed_month_refuses_the_six_money_writes… | 통과 |
| 마감 | **Extended 6종**(생육·병해충·재해·시장위험·로트·품질) 마감 월 409, 6월 정상 | closed_month_refuses_every_extended_record… | 통과 |
| 마감 | 시즌 마감은 그 작형만(비용·판매), 다른 작형 영향 0 | a_closed_season_locks_that_cycle_only | 통과 |
| 마감 | 재오픈 요청만으로는 열리지 않음, 승인 후 쓰기 | a_reopened_month_accepts_writes_again… | 통과 |
| 마감 | 마감 409 는 저장되어 같은 키는 같은 409, 재오픈 뒤에는 새 키 필요 | the_closed_answer_is_stored… | 통과 |
| 분리 | FO+FO·**DUAL(SM+AM 겸임)** 1원 판매도 확정자≠정산자, 반쪽은 가능 | nobody_confirms_and_settles… | 통과 |
| 분리 | **폐기 요청자 FO 자기 승인 403, 대기 불변, 제3자(FM) 승인은 한 번만 재고 반영**, 등급 변경 FO 자기 승인 403 | a_requester_cannot_approve_his_own… | 통과 |
| 분리 | 재오픈: FO 요청→FO 승인 403, **SYS_ADMIN 사유 없음/빈칸/공백 400·422(마감 유지)**, 사유 있으면 200+추가 감사 1건 | a_reopen_needs_a_second_identity… | 통과 |
| 분리 | 확정 판매 취소는 FARM_OWNER 만(SM·FM·AM·FW·CO 403) | cancelling_a_confirmed_sale… | 통과 |
| 멱등 | 같은 키 재생 = 같은 응답·행 1·감사 불변, 새 키 409 | a_replayed_key_returns… | 통과 |
| 멱등 | 같은 키+다른 본문 409 `IDEMPOTENCY_CONFLICT`, 행·합계 불변 | the_same_key_with_another_body… | 통과 |
| 멱등 | 4xx 는 저장되지 않아 같은 키로 수정 후 성공 | a_refused_request_is_not_stored… | 통과 |
| 멱등 | **로트 배분 판매 × 새 키 재시도**: 확정·정산 2회째 409, 정산 1건, 재고 불변 | a_new_key_retry_never_double_processes_a_lot_sale… | 통과 |
| 멱등 | 48시간 정리: 만료 행만 삭제·미만료 유지 | the_retention_sweep… | 통과 |
| 오프라인 | 배치 재전송 → 일지 1·투입 3종 1씩·비용 행 불변 | an_offline_batch_sent_twice… | 통과 |
| 오프라인 | 모순 항목: 서버 값 유지·`sync_conflict_data` 보존·SYNC_FAILED | …contradicts_the_server_is_kept… | 통과 |
| 오프라인 | **오프라인 × 마감 월**: 항목별 `CLOSED_PERIOD` 오류+안내, 행·투입·비용 0, 같은 배치의 다른 달은 처리 | …closed_meanwhile… | 통과 |
| 권한 | 타 농가 대표 403(10개 경로, 응답 본문에 자료 id 0)·무토큰 401·타 농가 쓰기 403/404+불변 | another_farm_and_no_token… | 통과 |
| 권한 | FW 응답 **본문**에 금액 키 0(작업일지 5개 경로·투입 생성·비용 목록) | a_field_worker_response_body… | 통과 |
| 손익 | 부분 정산 → `PARTIALLY_CONFIRMED`·"부분" 문구, 전부 정산 → `CONFIRMED` | a_partly_settled_cycle… | 통과 |
| 손익 | 취소 판매는 손익 합계에서 제외(손계산 100×1,000) | a_cancelled_sale_leaves… | 통과 |

W4 가 만든 `authz_xcut` 금액 키 전수·`test_s9`(사이드바 규칙 FO 25·FM 21·FW 8·SA 6, SM 8·AM 10·CO 9) 는 `tests/qa` 전체 실행에서 그대로 통과(§5). 이 WO 이후 W5 신규 라우트 없음 확인: 라우트 린터·권한 매트릭스 테스트(`test_route_lint`·`test_permission_matrix`) 통과.

## 4. 변이 탐지 15/15 규칙 (탐침 19/19)
| ID | 끈 규칙 | 근거 | 탐지 지점(첫 실패 단언) |
|---|---|---|---|
| M01·M01b·M01c | `close_guard.assert_open` 제거(금액·Extended·오프라인 세 탐침) | ADR-0043, ADR-0178 §1 | `work log 201`·`growth 201`·오프라인 SYNCED |
| M02 | 시즌 잠금 무시 | ADR-0069 | `cost in a closed season 201` |
| M03 | 재오픈해도 계속 잠금 | FR-AUTH-22 | 재오픈 후 쓰기 409 |
| M04·M04b·M04c | `require_distinct_actors` 제거(판매·정산 / 폐기·등급 / 재오픈) | BMD-0017, ADR-0056·0102 | 자기 정산·승인 200/201 |
| M05 | 멱등 재생 제거 | ADR-0058·0157 | 같은 키 재전송이 새 처리(409/다른 id) |
| M06 | 요청 해시 상수화(다른 본문 충돌 없음) | ADR-0157 | 409 대신 첫 응답 재생 |
| M07 | 거절된 요청이 키를 계속 점유 | ADR-0157(4xx 비저장) | 수정 후 같은 키가 `IDEMPOTENCY_CONFLICT` |
| M08 | FW 금액 필터 제거(`strip_fields`·`must_hide_sensitive`) | FR-AUTH-04, NFR-20 | `FW usage create` 본문의 `unit_price_amount` 등 |
| M09 | 타 농가 범위 검사 제거 | ADR-0031 | 타 농가 `close-status` 200 |
| M10 | 오프라인 중복 키 무시 | ADR-0018 | 재전송이 DUPLICATE 아님 |
| M11 | 오프라인 충돌 보존 제거 | ADR-0148 | `sync_status`·`sync_conflict_data` 기대 불일치 |
| M12 | 부분 정산을 확정으로 표시 | FR-PROFIT-07 | `PARTIALLY_CONFIRMED` 기대 불일치 |
| M13 | 취소 판매를 집계에 포함 | ADR-0057 | `total_sales_amount` 불일치 |
| M14 | 정리 잡이 미만료 키까지 삭제 | ADR-0157 48 h | 신선한 키 사라짐 |
| M15 | SYS_ADMIN 재오픈 추가 감사 누락 | ADR-0109 | 감사 건수 1 기대 |
탐지 못 한 변이 0. 실서버 3종(`W5_MUTATE`): `distinct`(③에서 실패), `close`(⑤에서 실패), `replay`(③에서 실패) = 3/3.

## 5. 독립 재실행·기준선 비교
| 명령 | 최초 | 최종 |
|---|---|---|
| `pytest tests/qa -p no:cacheprovider` | **190 통과·0 실패**(140 s, `reports/junit-qa-WO-503.xml`; 병렬 WO-501 의 `test_w5_calc_unit.py` 포함) | — |
| `pytest test_w5_risk_regression.py test_w5_mutation.py` | 회귀 21: 18 통과·**3 실패(작성 오류)** → `reports/junit-first-WO-503.xml` | 40 통과(18.5 s, `junit-be-final-WO-503.xml`) |
| 실백엔드 `smoke_w5_chain.real.ts` | `junit-first-WO-503-real-chain.xml` 1 실패(작성 가정 오류) | 7/7 ×3(`junit-fe-real-WO-503-smoke_w5_chain-*.xml`) |
기준선(WO-429): 통과 수 감소 0(이 WO 가 `tests/qa` 의 기존 파일을 수정하지 않았다).

## 6. 최초 실행 실패 6건의 정직한 분류(구현 결함 0)
1. `settled_chain(qty=20)` 공제 합계 150,000 > 판매액 20,000 → 422: 내 탐침 입력 오류(공제 규칙이 옳음).
2. FM 이 FO 의 폐기 요청을 승인하면 403 일 것이라는 가정 → 실제 FM 은 `STORAGE_APPROVE` 보유(DDL 18) 라 200: 가정 오류, 탐침을 "제3자 승인은 한 번만 재고 반영"으로 정정.
3. `GET /sales-logs/{id}` 라우트는 없음(405) → `/allocations` 로 교체.
4. 실백엔드 ①: 준비 계정의 **조회**가 403 일 것이라는 가정 → 200. 기준(FR-AUTH-06·ADR-0176)은 쓰기만 말한다 → 단언 삭제·`<500` 로 두고 §7 에 기록(합격 기준 미정의).
5. 실백엔드 ③: 수확 단계 수량 순서 위반(400 `above_previous_stage`), ③′: PLANNED 작형에 로트 불가(409) → 시나리오 데이터·전이 보정. 둘 다 서버 규칙이 옳다.

## 7. 관찰(결함 아님·기준 미정의·설계 메모)
- 준비 계정(FARM_STARTUP_PREP)의 **읽기**(비용 목록 등) 허용 여부: 기준이 쓰기만 말함 → 현행 200 유지(합격 기준 미정의).
- 마감 409 는 저장되어 **같은 키 재전송은 재오픈 뒤에도 같은 409** 를 받는다(ADR-0157, 의도). 프런트 `close_period/intent.ts` 는 4xx 를 확정 응답으로 보고 새 키를 쓰므로 문제 없음. 다른 FE 화면이 같은 원칙인지는 이 WO 가 전수하지 않았다.
- 로트가 있는 작형은 Core 직접 차감 판매가 막힌다(ADR-0055) → "같은 작형에서 로트 변형 1건" 은 **같은 농가의 둘째 작형**으로 구성(가정).
- 현행 순이익은 정산 공제를 빼지 않는다(QA-D-071 설계 결정 대기) → ④ 는 현행 규칙(순이익 = 매출−비용)을 단언, 결정이 바뀌면 이 단언도 같이 바꿔야 한다.
- 브라우저의 IndexedDB 오프라인 큐 자체는 실백엔드 연속 스펙에서 구동하지 못했다(모의 모드 WO-423 계열 스펙이 소유). 연속 스펙의 오프라인은 큐가 보내는 동기화 API 의 재전송·충돌·마감 월 시나리오다.
- SYS_ADMIN 재오픈 승인은 pytest 탐침(API)으로만 검증, 화면 연속 스펙에는 SA 로그인이 없다(SA 사이드바 6 은 `test_s9` 규칙 재계산).

## 8. W4 후속 항목 현재 상태(작업 순서 6)
| 항목 | 현재 상태 | 근거 |
|---|---|---|
| QA-D-088 `ProfitPage` `loss_factors` 표시 | **해소 확인** — 실서버 객체를 한국어·kg/원·"추정값" 으로 표시, 영문 키 노출 0 | ③′ 실백엔드 단계 통과(commit 266471f, WO-434 이후) |
| QA-D-083 등록 POST 중복 제출 | Open 유지(B-2). 서버 방어 결정 전 | 이 WO 에서 재시험하지 않음(코드·이전 결과 인용) |
| QA-D-084 PENDING_REVIEW 출처 선택 | 합격 기준 미정의 유지 | |
| QA-D-071 순이익과 정산 공제 | 설계 결정 대기 유지 | ④ 가 현행 규칙을 단언 |
| QA-D-055·077 | Open 유지(이 WO 범위 밖) | |
→ strict xfail 로 표시한 단계 0(미해결인 항목이 이 WO 시나리오 경로에 없음).

## 9. PR 스모크 선택·소요 시간(작업 순서 5)
- `scripts/ci_select_tests.py` 드라이런: `modules/sales|close_period|work_log_sync|storage_disposal` 변경 → 해당 `tests/backend/integration/<모듈>` 4개만; `backend/app/core/**` → 통합 전체; 프런트 경로만 변경 → 빈 출력. **어느 경우에도 5 시나리오는 선택되지 않는다.** 이는 선택기가 백엔드 통합만 다루기 때문이고 CI e2e 잡의 PR 단계는 `login_smoke shell_me` 뿐이다 → **QA-D-097**.
- 5 시나리오 소요: 연속 스펙 Playwright 13~33 s(구동기 포함 벽시계 22 s 1회 측정), API 수준 5축+변이 40건 18.5 s, `tests/qa` 전체 140 s.
- GitHub Actions 첫 실행은 원격 설정·푸시가 필요해 이 WO 범위 밖 — **사용자 몫**.
