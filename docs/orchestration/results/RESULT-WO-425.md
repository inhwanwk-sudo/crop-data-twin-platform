# RESULT-WO-425 — 저장·폐기 화면 (SCR-STORE-01·02·03 PC, SCR-STORE-M-01 모바일; FR-STORE-01, 02, 03, 04)

## ① 요약·판정
**PASS(자기보고, qa 미검증).** FE 케이스 12건 전부 통과(skip 0). E2E 77개 테스트 × 데스크톱·모바일(390px) 2프로젝트 = **154건 통과·0 실패**(PW_WORKERS=3, 3회 연속 통과: run3·run4·final), 단위 51건(전체 1,027) 통과, 메뉴 spec 28/28, 실백엔드 2스펙 **11/11**(스펙 파일별 분리 실행), `npm run typecheck` 0, `npm run build` 성공, axe serious·critical 0(주요 화면 상태마다 단언), `python -m app.db.sweep` 고아 0. 선실패 JUnit 3종 저장(E2E 152 전부 오류, 단위 2파일 import 실패, 메뉴 6 실패).

구현 요지
- **잔량은 서버 값**: 로트 목록·상세의 잔량·승인 대기 폐기량은 서버가 사건 합으로 계산한 값을 그대로 표시한다(화면 합산 없음). 승인 대기 폐기량은 별도 열·별도 항목이며 "승인 전이라 잔량에 포함되지 않습니다"를 표기. 폐기 승인 후 목록·손실 카드는 서버 재조회 값으로 바뀐다(`TC-FR-STORE-04-15`, 실백엔드로 대조).
- **사건 불변**: 사건 행에는 수정·삭제·취소 버튼이 없고(단언), 바로잡기는 '상쇄 조정 등록'(반대 부호 ADJUSTMENT 채움)뿐. 입고·감모·조정 행만 활성, 출고·폐기·이동 행은 비활성+사유.
- **폐기 승인·반려 = IdempotentRoute**: 사용자 의도당 Idempotency-Key 1개(`intent.ts`). 응답 유실·타임아웃은 같은 키로 재시도, 4xx는 의도 종료(다음 시도는 새 키). 진행 중 버튼 비활성+더블클릭 1회(요청 1건 단언). `409 IDEMPOTENCY_CONFLICT`·`409 CLOSED_PERIOD`·이미 처리됨 409는 안내 문구(마감은 재오픈 링크), 준비 계정은 사전 비활성+사유.
- **요청자 본인 승인 비활성+사유**('본인 등록 건은 승인할 수 없습니다.')·반려도 동일. 서버는 승인 대기 목록에서 본인 요청을 빼므로(ADR-0056) 딥링크 `?lot=&txn=`(SCR-STORE-02 '폐기 승인 열기')로 열거나 서버가 섞어 보내도 비활성이다. 잔량 부족은 승인 비활성+부족 수량+반려 유도, 서버 409의 부족 수량도 그대로 표시.
- **증빙 사진**: 모바일 1~5장 필수(0장 저장 불가·6번째 차단), `channel=MOBILE` 멀티파트. PC 추가는 `channel=PC`·사진마다 Idempotency-Key(재시도 같은 키)·PC 3장/전체 5장은 비활성+사유·서버 409 안내, PENDING 건만. 설명은 입력 선택(미입력 시 기본값 '폐기 증빙 사진' 전송 — 서버 필수, WO-422와 동일).
- **금액**: 손실액·kg당 생산원가는 `PROFIT_VIEW` 보유자(대표·관리자)에게만 표시. FIELD_WORKER는 표시·전송 없음, 응답에 금액 키가 와도 파서가 버림(방어 단위 테스트·E2E 단언), 네트워크 요청 본문 금액 키 0, 서버 403 확인(실백엔드). 숫자·Decimal 문자열 모두 파싱(`numLike`).
- 온라인 전용(ADR-0065): 오프라인이면 저장 비활성+사유·입력(사진 포함) 유지, 망 오류·응답 유실 뒤 재시도 전에 서버에 저장된 같은 기록을 먼저 찾아 중복을 막는다(로트·사건·이동·폐기 요청).

## ② 변경 파일 (수정 가능 경로 밖 0건 — 공유 테스트 2파일은 WO 본문 허용)
신규 `frontend/src/features/storage/`: `routes.ts`(`/storage`, `/storage/lots/:lotId`, `/storage/disposals`, `/m/storage/disposal/new`) · `types.ts` · `rules.ts` · `errors.ts` · `intent.ts` · `api.ts` · `storage.css` · `pages/StoragePage.vue`(SCR-STORE-01) · `pages/LotDetailPage.vue`(SCR-STORE-02) · `pages/DisposalApprovalPage.vue`(SCR-STORE-03) · `pages/DisposalQuickPage.vue`(SCR-STORE-M-01) · `components/EvidenceModal.vue`. 전부 `@trace FR-STORE-*`. 기존 `close_period`의 `ClosedAwareBanner`를 import만(수정 없음). `shell/**`·`src/api/**`·`main.py`·`core/**` 변경 0.
신규 테스트: `tests/frontend/e2e/storage/{storage_screen,storage_role,storage_offline}.spec.ts`, `support/{fakeStorage,helpers}.ts`, `real/{storage_lots,storage_disposal}.real.ts`, `tests/frontend/unit/storage/{rules,types}.test.ts`.
**공유 테스트 파일(수정 직전 재읽기, 병렬 WO-421·424가 먼저 병합한 값 위에 병합)**: `tests/frontend/e2e/menu/support/sidebarRule.ts`(`'SCR-STORE': 'STORAGE_VIEW'` 행, 스냅샷 SYS_ADMIN 7→6·주석 한 줄; FARM_OWNER 25·FARM_MANAGER 21·FIELD_WORKER 10은 STORAGE_VIEW 보유라 불변), `tests/frontend/e2e/menu/menu_screen.spec.ts`(`names`에 `'SCR-STORE': '저장 관리'` 1건). 최종 대조는 WO-429.
`docs/orchestration/wo/WO-425.md`(진행 로그) · 이 결과서 · `reports/` JUnit·로그. matrix/test_cases·backend·tests/backend·tests/qa·DDL 변경 0. 실백엔드 드라이버(`w425_real.py`)는 저장소 밖(scratchpad): 임시 스키마 생성 → 사용자 5(OWNER·MANAGER·WORKER(작형 배정)·CONSULT·WORKER2, 무작위 비밀번호, 프로세스 환경변수 `E2E_USERS_JSON`만) → uvicorn 8000 → Playwright(5195) → 스키마 DROP. 비밀 기록 0(JUnit에 `password` 0건).

## ③ 실행 명령과 최초 실행 결과
| 실행 | 명령(요지) | 결과 |
|---|---|---|
| **선실패 E2E(최초)** | `cd frontend && PW_PORT=5195 PW_OUTPUT_DIR=test-results/WO-425 PW_JUNIT_FILE=../reports/junit-first-WO-425.xml PW_WORKERS=3 npx playwright test ../tests/frontend/e2e/storage/storage_ --timeout=5000`(구현 전, 화면·라우트 없음) | **152 오류·통과 0**·skip 0 → `reports/junit-first-WO-425.xml`(`first-run-WO-425.log`) |
| **선실패 단위** | `npx vitest run tests/frontend/unit/storage` | 2파일 import 실패(테스트 0 실행) → `reports/junit-first-WO-425-unit.xml` |
| **선실패 메뉴** | `…npx playwright test ../tests/frontend/e2e/menu/menu_screen.spec.ts`(공유 파일 병합 후·구현 전) | 28 중 **6 실패**(SYS_ADMIN·FARM_MANAGER·FIELD_WORKER × 2프로젝트: SCR-STORE 링크 없음) → `reports/junit-first-WO-425-menu.xml` |
| 구현 후 첫 E2E | 같은 명령(`--timeout` 없이) | `junit-fe-WO-425-run1.xml`: 152 중 140 통과·**12 실패**(6개 테스트 × 2). 원인: ① 테스트의 `dd` 선택자가 입고량=잔량(500)일 때 2건 일치(strict) → `잔량` 항목을 레이블로 선택하도록 테스트 수정(단언 값 동일) ② 이동 성공 뒤 도착 로트를 비우는 구현 → 연속 이동을 위해 유지하도록 구현 수정 ③ 같은 라우트의 `lotId` 파라미터 변경에 재조회가 없던 구현 결함 → `watch` 추가 ④ 승인 409 뒤 재조회가 안내 배너를 지우던 결함 → 재조회가 배너를 보존. 단언 약화 0 |
| 구현 후 E2E | `PW_WORKERS=3`, 연속 4회 | run2 152/152, run3 154/154, run4 154/154, **final 154/154**(`reports/junit-fe-WO-425.xml`, 마감 월 모바일 테스트 1건 추가 포함) |
| 단위 | `npx vitest run tests/frontend/unit/storage` / `npm test` | 51 통과 / 전체 1,027 통과 → `junit-fe-WO-425-unit.xml`, `junit-fe-WO-425-unit-full.xml` |
| 메뉴 spec | `PW_PORT=5195 … PW_JUNIT_FILE=../reports/junit-fe-WO-425-menu.xml npx playwright test ../tests/frontend/e2e/menu/menu_screen.spec.ts` | 28/28 |
| 정적 | `npm run typecheck` / `npm run build` | 0 오류 / 성공 |
| **실백엔드** | 드라이버 → `real/storage_lots.real.ts`(5건) / `real/storage_disposal.real.ts`(6건), 스펙별 분리 | **5/5**, **6/6** → `reports/junit-fe-real-WO-425-storage_lots.xml`, `…-storage_disposal.xml`. 첫 실행 1건은 테스트 쪽 결함(응답 수집이 Vite 소스 모듈 URL까지 잡음 → `/api/v1/` 한정으로 수정, 단언 동일) |
| 정리 | `cd backend && python -m app.db.sweep` | `orphan test_* schemas: 0`(`--drop` 미사용) |
JUnit 주의: `junit-first-WO-425*.xml`·`junit-fe-WO-425-run1.xml`은 의도된 실패를 담고 있어 `trace_check`가 FR-STORE-01~04를 Failing으로 읽을 수 있다 → qa(WO-429)가 낡은 JUnit 보관 폴더 이동 후 재계산(W3·WO-427 선례).

## ④ TC 통과표 (12건, `reports/junit-fe-WO-425.xml`; 건수 = 데스크톱·모바일 합산 테스트 수, 전부 PASS)
| TC-ID | 유형 | 검증 내용 요지 | 건수 |
|---|---|---|---|
| TC-FR-STORE-01-08 | SCREEN (SCR-STORE-01) | 사이드바 '저장 관리' 진입·작형 필수(전엔 조회 0·폼 비활성+사유)·열 7개·잔량/대기 폐기량 분리·잔량 있는 로트 필터 / 입고 등록(코드 비움→서버 부여 안내·본문에 lot_code 없음·검증 3종·서버 코드 표시·중복 코드 409) / 입고 한도 409(남은 수량 필드 옆·입력 유지) / 첫 로트 확인창(돌아가기=전송 없음) / 정정(코드·위치·사유만·수량 비활성+안내·바뀐 것만 전송·사유 필수·중복 409) / 저장 로트 취소(사유 필수·입고 외 사건 409 안내·입고만 있는 로트 취소) / 마감 월 안내+재오픈 링크 | 14 |
| TC-FR-STORE-01-09 | ROLE | FO·FM·FW·CO 메뉴·목록·삭제 버튼 0 / FO·FM·FW 입고 폼·정정·취소(FW는 본인 로트만, 나머지 비활성+사유)·폐기 승인 링크는 승인 권한자만 / CO 조회 전용(쓰기 요청 0) / SM·AM·SA 메뉴 비노출·직접 URL 차단·저장 API 0 | 22 |
| TC-FR-STORE-01-10 | OFFLINE | 연결 없음: 저장 비활성+사유·입력 유지·복구 후 1회 / 망 오류·응답 유실: 입력 유지·재시도해도 로트 1개(POST 2건) | 4 |
| TC-FR-STORE-02-10 | SCREEN (SCR-STORE-02) | 6유형 이력(유형·수량 부호·승인 상태·증빙 사진 모달·관련 판매건 링크)·잔량/대기 별도·수정·삭제·취소 버튼 0 / 상쇄 조정(활성·비활성+사유·반대 수량 채움·조정 사유 필수·음수 허용·0 거부) / 감모(사유 필수·음수 거부·잔량 초과 409 부족 수량 필드 옆) / 이동(같은 작형만·사유 필수·잔량 감소·서버 422·409 안내) / 마감 월·없는 로트 안내 | 10 |
| TC-FR-STORE-02-11 | ROLE | FO·FM·FW 사건·이동 폼(FW 조정은 본인 로트만 비활성+사유)·CO 조회 전용·승인 권한자만 '폐기 승인 열기'·SM·AM·SA 차단 | 18 |
| TC-FR-STORE-02-12 | OFFLINE | 사건·이동: 연결 없음 차단+입력 유지+복구 후 각 1회 / 오류 재시도 동일 본문·응답 유실 이동도 2행 한 번 | 4 |
| TC-FR-STORE-03-04 | SCREEN (SCR-STORE-01 손실 현황) | 손실수량=감모+승인 폐기(180=150+30)·승인 대기 폐기량 별도(725)·손실액·kg당 생산원가 서버 값·순이익 재차감 없음 문구·손익 화면 링크 / 상세에서 감모 기록 뒤 목록 복귀 시 서버 재계산(200kg) | 4 |
| TC-FR-STORE-03-05 | ROLE | FO·FM 금액 표시, FW·CO 금액 없음(FW는 응답·요청 금액 키 0, 서버가 새어 보내도 화면 0), SM·AM·SA 차단 | 16 |
| TC-FR-STORE-03-06 | OFFLINE | 조회 중 끊김: 마지막 목록·카드 유지+다시 조회 복구 / 처음부터 끊김: 안내+다시 조회 | 2 |
| TC-FR-STORE-04-15 | SCREEN (SCR-STORE-M-01, SCR-STORE-03) | 모바일: 잔량 있는 로트만·작형 맥락·멀티파트 MOBILE·재고 불변·홈 복귀 / 검증(0장·6번째·잔량 이하·사유)·서버 409 부족 수량 / 마감 월 안내 / 승인(키 UUID v4 1개·잔량·손실 서버 값)·반려(사유 필수) / 잔량 부족 비활성+사유·서버 409 부족 수량 / 본인 요청 비활성+사유 / 더블클릭 1회 / 응답 유실 같은 키·4xx 뒤 새 키 / IDEMPOTENCY_CONFLICT·이미 처리됨·마감 안내 / 준비 계정 / 사진 PC 추가·3장·5장 비활성+사유 / 빈 목록·조회 실패 | 26 |
| TC-FR-STORE-04-16 | ROLE | FO·FM·FW 모바일 폐기 등록(금액 0)·CO·SM·AM·SA 차단 / FO·FM 승인 화면(본인 요청 비활성·타인 요청 승인·반려 활성)·FW·CO·SM·AM·SA 차단·승인 대기 요청 0 | 28 |
| TC-FR-STORE-04-17 | OFFLINE | 모바일: 연결 없음 차단(aria-describedby 사유)+입력·사진 유지+복구 후 1회 / 오류·응답 유실 후 폐기 요청 1건 / 승인 화면 반려 사유 유지·같은 키 재시도 | 6 |
추가(케이스 외) 증빙: 단위 51건(`rules`·`types`: 금액 키 제거·Decimal 문자열·6유형·승인 차단 규칙·부족 수량 파싱), 실백엔드 11건(대표 로트 입고(확인창·서버 코드)→입고 한도 409→이동→감모→잔량 초과 409→상쇄 조정→정정→취소 409/성공→손실 카드 96,750원·1,075원 서버 대조, 작업자 금액 0·본인 로트만·서버 403, 컨설턴트 조회 전용, 작업자 폐기 요청(사진)·재고 불변·승인 403, 대표 본인 요청 비활성+서버 403, 관리자 승인 키 1개·재전송 동일 응답·차감 1회, PC 사진 추가·반려·재승인 409, 승인 후 잔량 900·손실 100).

## ⑤ 설계 공백·불일치(가정 포함) — PENDING_DECISIONS 후보
1. **모바일 증빙 사진 수**: 화면설계명세서 SCR-STORE-M-01 필드표·상태 매트릭스는 '증빙사진 1장 필수(ADR-0014)'인데 API Extended v1.10 §0.0.7 D·ADR-0106·WO는 **1~5장**. 후자를 따랐다(1~5장, 0장 저장 불가). 명세서 정정 대상.
2. **승인 대기 응답에 상세 필드 없음**: `GET /approvals/pending`의 STORAGE_DISPOSAL 항목은 `target_id`(=inventory_txn_id)·`title`·`crop_cycle_id`·`requested_at`·`requested_by`뿐이라 로트 id·수량·사유·사진이 없다. 화면은 `title`("재고 폐기 승인 대기 - {로트코드} {수량}kg")에서 로트코드·수량을 읽고, 사유·사진·잔량은 목록 로드 뒤 `GET /storage-lots`·`/transactions`로 보충 조회한다(작형 수 + 대기 있는 로트 수만큼 읽기). 요청: 항목에 `storage_lot_id`·`txn_qty`·`txn_date`·`reason`·`evidence_photo_count` 추가(설계 후속, 대기 건이 많아지면 N회 조회가 비용).
3. **본인 요청은 승인 대기 목록에 없음**: 서버가 본인 요청을 빼므로(ADR-0056, 케이스 STORE-04-01) '본인 승인 비활성' 상태는 목록에서는 볼 수 없다. 화면은 ① SCR-STORE-02 대기 폐기 행의 '폐기 승인 열기'(`/storage/disposals?lot=&txn=`) 딥링크로 본인 건을 열어 비활성+사유를 보이고 ② 서버가 섞어 보내도 비활성으로 처리한다(방어). 명세서의 '행 승인 비활성'과의 차이는 설계 후속에 기록.
4. **입고 가능 수량 사전 표시 불가**: 명세 SCR-STORE-01 구성요소 "입고 가능 수량 표시(판매가능수량 − Core 판매분 − 기존 입고)"에 해당하는 읽기 API가 없다(입고 한도는 서버가 `POST /storage-lots`에서만 판정). 임의 도입 금지로 규칙 안내 문구 + 초과 시 서버 409 문장(남은 입고 가능 수량 포함)을 필드 옆에 표시한다. 요청: `GET /crop-cycles/{id}/storage-entry-limit` 또는 `storage-loss` 응답에 `entry_limit_qty` 추가.
5. **사유 필수 범위**: 명세 SCR-STORE-02 필드표 사유는 '조건부(감모·조정 필수)'인데 API(RESULT-WO-407)는 입고(INBOUND) 포함 세 유형 모두 `reason` 필수 → API를 따라 세 유형 모두 필수(HG-10 문구 정정 대상).
6. **단위 선택**: 명세 '단위(CODE_MASTER)'지만 단위 코드 API가 없고 서버는 단위 라벨과 무관하게 수량을 kg로 본다(RESULT-WO-407 A-7). 선택지는 `kg` 하나로 두었다(후속: 단위 코드 마스터).
7. **금액 표시 기준**: 손실액·kg당 생산원가는 `PROFIT_VIEW` 보유(FARM_OWNER·FARM_MANAGER)일 때만 표시. 서버는 FIELD_WORKER에게만 금액 키를 지우므로 CONSULTANT 응답에는 금액이 올 수 있으나 화면은 표시하지 않는다(보수적 가정; 명세 SCR-STORE-01은 FW 비노출만 규정). 컨설턴트에 대한 서버 응답 정책(ADR-0176 §2 확장) 확인 요청.
8. **상쇄 조정 대상 유형**: 명세는 행 작업 '상쇄 조정 등록'만 있고 대상 유형이 없다. 입고·감모·조정 행만 활성(반대 부호 ADJUSTMENT를 채워 줌), 출고(판매 정정·취소), 폐기(반려/조정), 이동(반대 이동)은 비활성+사유로 안내했다.
9. **사진 설명**: 서버는 `description`을 필수로 요구하나 명세 필드 없음 → 비워 두면 기본값 '폐기 증빙 사진' 전송(WO-422와 동일 규칙). 설명 조회 열은 DDL 29 미적용이라 표시하지 않는다(QA-D-084 계열 후속).
10. **로트 상세 메타**: `GET /storage-lots/{id}`가 없어 상세 화면은 농가 로트 목록(limit 500)에서 로트를 찾는다. 취소된 로트·권한 밖은 '로트를 찾을 수 없습니다'(403/404 동일 안내).
11. **등록 POST 중복 제출(QA-D-083)**: `POST /storage-lots`·`/transactions`·`/transfers`·`/disposals`는 Idempotency-Key API가 아니다. 진행 중 버튼 비활성 + 망 오류 뒤 재시도 때 **먼저 저장된 같은 기록을 찾는다**(로트: 내용 일치·내가 만든 새 id, 사건·이동·폐기: 같은 유형·수량·일자·사유·내가 만든 새 id). 서버 키 도입 여부는 설계 후속. 승인·반려는 서버 IdempotentRoute이므로 키를 쓴다.
12. **낙관적 잠금 미사용**: 승인·반려의 선택 `expected_updated_at`(로트 `updated_at` 기준, RESULT-WO-408 ⑤-3)은 보내지 않았다. 동시 처리는 서버 PENDING 검사·로트 잠금이 막고 화면은 409를 새로고침 안내로 처리한다.
13. **사이드바**: nav_menu 시드에 'SCR-STORE'(저장 관리) 한 항목뿐이라 '폐기 승인'(SCR-STORE-03)은 별도 메뉴 항목이 없다 — SCR-STORE-01·02의 링크로 진입(명세의 좌측 메뉴 '폐기 승인'·SCR-HOME-PC-01 승인대기 목록 연결은 후속). 라우트 가드로 STORAGE_APPROVE 없는 역할은 직접 URL도 `/forbidden`.
14. **OFFLINE 골격 케이스 '해당 없음' 근거**: 케이스 문구 "모바일 — 네트워크 불안정 시 입력 보존·재시도, 복구 후 전송"은 오프라인 큐(outbox)를 전제하지만 재고 사건·이동·폐기 요청은 온라인 전용이다(ADR-0065, 명세 SCR-STORE-01·02 '오프라인: PC 미지원', M-01 '온라인 전용'; BE도 `sync` 경로 없음). 따라서 `STORE-01-10`·`02-12`·`03-06`·`04-17`은 큐 전송이 아니라 ① 연결 없음 → 저장 차단+사유+입력(사진 포함) 보존 ② 망 오류·응답 유실 → 입력 보존+다시 시도 ③ 재시도해도 중복 없음으로 해석해 **같은 TC-ID로** 단언했다(해당 FR의 실제 쓰기 화면: 입고 폼·사건/이동 폼·손실 현황 조회·모바일 폐기 요청, 04-17은 승인 화면 반려 재시도 포함). 모바일 큐 테스트는 '해당 없음'. 문구 모호성은 QA-WO-416 §8과 동일 — qa 재정의 대상(원문 유지).
15. **FIELD_WORKER의 PC 저장 화면**: FW는 STORAGE_VIEW·STORAGE_CREATE를 가져 PC `/storage`·`/storage/lots/:id`에 들어올 수 있다(명세 보조 역할 FW). FW 쓰기 규칙(서버): 정정·취소·조정은 본인이 등록한 로트만(화면은 비활성+사유), 금액 키 전송 403(화면은 금액 필드 자체가 없음), 폐기 승인 불가(라우트 차단).
16. **관련 판매건 링크**: `/sales?crop_cycle_id=&sales_log_id=`(SCR-SALE-02가 작형을 알면 해당 판매를 연다). SALES_VIEW 없는 역할은 링크 대신 '판매건 있음' 텍스트.
17. **실백엔드 미실행 항목**: 승인 시 잔량 부족 409(부족 수량)·마감 월 409는 모의 서버로만 확인(실백엔드는 입고 한도 409·감모 잔량 초과 409·재승인 409·본인 승인 403까지 확인). 모의 서버는 RESULT-WO-407·408의 오류 본문 형태를 따랐다.

## ⑥ 공유 파일 변경 요청·다음 WO 메모
1. **`frontend/src/features/home/pages/MobileHomePage.vue`(WO-422·423·427 공통 후보 → WO-428)**: 하단 '+기록' 탭의 '폐기' 항목을 `STORAGE_CREATE` 보유 시 `/m/storage/disposal/new`로 연결(현재 모바일 홈에 폐기 진입점 없음, 직접 URL만). 홈 테스트 단언 동시 갱신 필요 — 소유 WO는 총괄 지정.
2. **PC 승인 대기 목록 연결(WO-428 또는 후속)**: `features/dashboard`(SCR-HOME-PC-01) 승인대기 목록에서 `STORAGE_DISPOSAL` 항목을 `/storage/disposals?lot=&txn=`로 연결(현재 응답에 로트 id 없음 → ⑤-2 확장 후).
3. **`features/profit` 손실 요인 표시**: 손실 카드가 `/profit?crop_cycle_id=`로 링크한다. SCR-PROFIT-01의 `loss_factors`(저장 손실 객체) 표시 여부는 WO-429 설계 공백 점검 몫.
4. **WO-429(qa)**: 사이드바 최종값 대조(이 WO 병합값 SYS_ADMIN 6, FIELD_WORKER 10 — 병렬 WO가 더 병합할 수 있음), FE 12건 통과 확인 후 matrix FE·Test 층 갱신, 낡은 JUnit 보관, 케이스 정정·추가.
5. **케이스 추가·정정 제안(qa)**: `NEW-STORE-IDEM-FE-01`(승인·반려 의도당 키 1개·재시도 같은 키·4xx 뒤 새 키·더블클릭 1회), `NEW-STORE-SELF-FE-01`(본인 요청 승인·반려 비활성+딥링크), `NEW-STORE-SHORT-FE-01`(잔량 부족 비활성+서버 409 부족 수량), `NEW-STORE-IMMUTABLE-FE-01`(사건 행 수정·삭제 0·상쇄 조정), `NEW-STORE-RETRY-FE-01`(응답 유실 후 재시도 1건), `STORE-04-01`·`04-14` 문구 정정은 WO-416에서 처리됨. OFFLINE 골격 4건 문구는 ⑤-14 근거로 qa 재정의.
6. **설계 후속(PENDING 등록 대상)**: ⑤-1(명세서 증빙 1장→1~5장), ⑤-2(승인 대기 응답 필드 확장), ⑤-3(본인 건 노출 정책), ⑤-4(입고 가능 수량 읽기 API), ⑤-5(사유 필수 범위), ⑤-6(단위 코드), ⑤-7(컨설턴트 금액 응답), ⑤-11(QA-D-083 서버 키).
7. 재사용 가능: `features/storage/intent.ts`(의도당 Idempotency-Key — settlement·sales의 동일 패턴), `EvidenceModal`(폐기 증빙 PC 추가·사진 보기).

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션(이 WO는 커밋·푸시·작업 트리 되돌리기 git 0, matrix·test_cases 수정 0, 운영 `farm_db` public 접근·DDL 0, 비밀 기록 0).
- 선실패: `reports/junit-first-WO-425.xml`(152 오류), `reports/junit-first-WO-425-unit.xml`(2 실패), `reports/junit-first-WO-425-menu.xml`(6 실패), 로그 `reports/first-run-WO-425.log`·`first-run-WO-425-menu.log`.
- 통과: `reports/junit-fe-WO-425.xml`(154), `junit-fe-WO-425-run2.xml`·`run3`·`run4`(152/154/154), `junit-fe-WO-425-run1.xml`(12 실패 이력), `junit-fe-WO-425-unit.xml`(51)·`junit-fe-WO-425-unit-full.xml`(1,027), `junit-fe-WO-425-menu.xml`(28), `junit-fe-real-WO-425-storage_lots.xml`(5)·`junit-fe-real-WO-425-storage_disposal.xml`(6).

## ⑧ 남은 일
- qa(WO-429): FE 12건 통과 확인·matrix FE/Test 층 갱신·낡은 JUnit(`junit-first-WO-425*`·`run1`) 보관 이동·사이드바 최종값 대조.
- 총괄: ⑥-1 모바일 홈 '+기록 > 폐기' 연결, ⑥-2 승인 대기 목록 연결(WO-428), ⑥-6 PENDING 등록.
- 이 WO 범위 밖(미구현): 낙관적 잠금 `expected_updated_at`(⑤-12), 입고 가능 수량 수치 사전 표시(⑤-4), 사진 설명 조회 표시(DDL 29 적용 후), 별도 '폐기 승인' 메뉴 항목(⑤-13).
