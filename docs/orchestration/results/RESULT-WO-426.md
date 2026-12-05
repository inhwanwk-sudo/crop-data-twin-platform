# RESULT-WO-426 — 로트 배분 판매 화면 (FR-SALE-03, FR-SALE-08)

## ① 요약·판정
**PASS(자기보고, qa 미검증).** SCR-SALE-01(판매 등록)의 로트 배분 입력·FIFO 제안과 SCR-SALE-02(판매 상세)의 배분 내역·배분 모드 정정·취소(재고 복원 안내)를 구현했다. FE 케이스 4건 전부 통과(skip 0, 데스크톱·모바일 뷰포트 합 58건), 단위 26건(전체 1,027건) 통과, 실백엔드 E2E 3건 통과(스펙 파일 2개 분리), 메뉴 28/28, 타입체크·빌드 0 오류, axe serious·critical 0, 고아 스키마 0. **W3 판매 e2e 기준선 106건 → 장착 후 106건 통과(감소 0).**
- 선실패: `reports/junit-first-WO-426.xml`(E2E 58건 중 **44건 실패**·14건 통과 — 통과분은 권한 차단 경로처럼 구현 무관 단언). 단위 테스트는 순수 모듈(`types.ts`·`rules.ts`)과 **같은 시점에 작성**했고 별도 선실패 JUnit이 없다(WO-421 선례와 같은 한계, 정직하게 기록).
- 실행 환경: `PW_PORT=5196`, `PW_OUTPUT_DIR=test-results/WO-426`, `PW_JUNIT_FILE=../reports/junit-fe-WO-426.xml`(frontend 기준 상대경로 — `reports/…`로 주면 `frontend/reports`에 저장되므로 `../reports/…` 사용), `PW_WORKERS=3`.

## ② 변경 파일 (수정 가능 경로 밖 0건, 공유 파일 예외 2개만)
신규 `frontend/src/features/sales_lot/`: `types.ts`(엄격 파서: 수량은 숫자 또는 Decimal 문자열) · `rules.ts`(순수 규칙: 1/10000 정수 단위 합계 비교, 로트별 잔량(+정정 시 본인 보유분), 중복 로트, FIFO 제안→입력행, 요청 본문) · `api.ts`(`listLots`·`getSuggestion`·`getAllocations`·`discoverLots`; `ApiClient`만 사용) · `components/LotAllocationSection.vue`(배분 입력 영역 — 등록·정정 공용, 로트 없음/미상이면 W3 비활성 안내를 그대로 렌더) · `components/SaleAllocations.vue`(상세 패널 '배분 내역' 버튼+목록).
신규 테스트: `tests/frontend/e2e/sales_lot/{sales_lot_screen,sales_lot_role}.spec.ts` · `support/{fakeSalesLot,helpers}.ts`(W3 판매 fake 위에 얹은 경계 fake, 실백엔드 WO-409/407 응답 형태) · `real/{sales_lot_owner,sales_lot_roles}.real.ts` · `tests/frontend/unit/sales_lot/{types,rules}.test.ts`.
**공유 파일 예외(`frontend/src/features/sales/`, 장착 지점만)** — 수정 직전 재읽기(미변경 확인), `git diff --numstat`: SaleDetail.vue +18/-6, SaleRegisterPage.vue +20/-14.
- `pages/SaleRegisterPage.vue`: import 2줄(`LotAllocationSection`, `NO_LOT/withAllocations/LotState`) · 상태 3줄(`lot`·`lotError`·`lotReload`) · `shortage`는 로트 모드에서 0, `blocked`에 `lot.active && !lot.ok` 추가 · 작형 변경 시 `lotError` 초기화 · 제출 시 `lotError` 초기화, 로트 모드면 `validateSaleForm`에 `remaining=null`(직접 차감 잔여 검사 생략) · 본문 `withAllocations(saleBody(...), lot)` · 오류 필드 목록에 `'allocations'` 추가와 매핑(`lotError`, 재조회 키, 로트 영역이 없으면 배너로) · Core 직접 차감 문구 `v-if="!lot.active"` · 비활성 `sl-ext` 섹션 블록을 `<LotAllocationSection …/>` 한 줄로 교체(비활성 마크업은 그 컴포넌트가 동일하게 유지).
- `components/SaleDetail.vue`: import 4줄 · 상태 3줄(`lotItems`·`editLot`·`editLotReload`) · `run()`에 `allocations` 오류 시 재조회 키 증가 1줄 · `submitEdit`: 로트 판매면 직접 차감 잔여 검사 생략, 배분만 바뀐 정정은 '수정할 값 없음' 오류 제외, 배분 불가면 전송 안 함, 본문에 `allocations`(항상 전체 배분) · 알려진 오류 필드에 `allocations` · 동작 행의 비활성 '배분 내역' 버튼과 그 아래 사유 문단 2줄을 `<SaleAllocations …/>` 1줄로 교체(비활성+사유 문구는 읽기 실패·미지원일 때 동일 유지) · 정정 폼에 `<LotAllocationSection mode="edit" …/>` 1줄 · 취소 폼에 재고 복원 안내 1줄. **기존 W3 단언 변경 0건.**

## ③ 실행 명령과 최초 실행 결과
| 실행 | 명령(요지) | 결과 | JUnit |
|---|---|---|---|
| W3 판매 e2e 기준선 | `npx playwright test ../tests/frontend/e2e/sales`(PW_*·workers 3) | **106 통과** | `reports/junit-fe-WO-426-baseline-sales.xml` (+`baseline-WO-426-sales*.log`; 첫 실행은 `--reporter` CLI 인자를 써 JUnit이 안 남아 재실행) |
| **최초(선실패)** | `…playwright test ../tests/frontend/e2e/sales_lot` | **58건 중 44 실패·14 통과·0 skip** | `reports/junit-first-WO-426.xml` |
| 구현 후 | 같은 폴더 | 52 통과·6 실패(a11y `label-content-name-mismatch`: '행 빼기' 버튼의 aria-label이 보이는 글자를 포함하지 않음 → 수정, 테스트 구현 오류 1건: 시드 판매와 같은 구매처명 → 수정) | `run1-WO-426.log` |
| 재실행 | 같은 폴더 | 56 통과·2 실패(전체 첫 로드 타임아웃, 해당 2건 단독 재실행 4/4 통과 = 부하·콜드 스타트 flake) | `run2-WO-426.log`, `junit-fe-WO-426-rerun.xml` |
| **최종** | `…playwright test ../tests/frontend/e2e/sales_lot ../tests/frontend/e2e/sales` | **164 통과**(내 58 + W3 106), skip 0, Vue 경고 0 | `reports/junit-fe-WO-426.xml` |
| 단위(전체) | `npm test` | **1,027 통과**(84 파일); sales_lot+sales 59 통과 | `junit-fe-WO-426-unit-full.xml`, `junit-fe-WO-426-unit.xml`(공유 `junit-fe-unit.xml`을 실행 직후 복사) |
| 메뉴 spec | `…playwright test ../tests/frontend/e2e/menu` | 28/28 통과 | `junit-fe-WO-426-menu.xml` |
| 실백엔드 | 드라이버(저장소 밖, 임시 스키마 `test_<hex>` 생성→사용자·농가·작형·수확 4,000·로트 2개(API) 시드→uvicorn→스펙 1개→DROP) | `sales_lot_owner.real.ts` 1/1, `sales_lot_roles.real.ts` 2/2 통과 | `junit-fe-real-WO-426-sales_lot_owner.xml`, `…-sales_lot_roles.xml`(roles 첫 실행은 테스트 오류로 실패: `page.goto`가 세션을 잃음 → 앱 내 재로그인으로 수정 후 통과) |
| 정적 | `npm run typecheck` / `npm run build` | 0 오류 / 성공 | — |
| 정리 | `cd backend && python -m app.db.sweep` | **orphan test_* schemas: 0** | — |
JUnit·로그에 접속 문자열·비밀번호 없음(사용자 자격은 프로세스 환경변수만). 운영 `farm_db` public 접근·DDL 0.

## ④ TC 통과표 (FE 4건; 두 뷰포트 합산)
| TC-ID | 유형 | 판정 | 대표 테스트(전부 통과, `junit-fe-WO-426.xml`) |
|---|---|---|---|
| TC-FR-SALE-03-08(E2E) | SCREEN (SCR-SALE-01·02) | 통과 | 등록 흐름(로트 선택·중복 로트 제외·행별 잔량·합계 ±·행 빼기·등록→배분 내역), 로트 없는/목록 실패 시 Core 모드 유지+서버 422 안내, 서버 422 합계 필드 표시+새 키, 병렬 판매 409 안내+잔량 재조회, 마감 월 재오픈 안내·응답 유실 같은 키·1건, 더블클릭 1회, Decimal 문자열, 정정(본인 보유분 가산·PATCH 본문·`expected_updated_at`·409·CONCURRENT_UPDATE·마감), 취소(사유 필수·재고 복원 안내), 배분 없는 판매 비활성+사유 |
| TC-FR-SALE-03-09(E2E) | ROLE (7역할, 역할당 1건) + 준비 계정 | 통과 | FO·FM·SM 입력 가능(SM은 로트 목록 403→제안 조회로 로트 확인), AM 배분 내역 조회만(수정·취소 없음, 로트·제안 요청 0), FW·CO·SA 직접 URL 차단·요청 0·금액 본문 0, 준비 계정 입력 비활성+사유 |
| TC-FR-SALE-08-04(E2E) | SCREEN (SCR-SALE-01) | 통과 | 제안은 입력란만 채움(POST 0, 재고 불변)·FIFO 순서·수정 후 등록, 부족 수량 표시+등록 닫힘, 배분 가능 로트 없음 안내, 제안 실패 시 입력 유지 |
| TC-FR-SALE-08-05(E2E) | ROLE (7역할) + 준비 계정 | 통과 | FO·FM·SM 제안 버튼·조회만, AM 등록 화면 없음(제안 요청 0), FW·CO·SA 차단·요청 0, 준비 계정 제안 비활성+사유(요청 0) |
모바일 OFFLINE 골격: 이 4건에는 OFFLINE 유형 행이 없다. 판매 화면은 PC 전용(명세 Core v1.33 SCR-SALE-01/02 '모바일 화면 없음', '오프라인: PC 미지원', ADR-0009)이라 **해당 없음**. 같은 케이스를 데스크톱·모바일 뷰포트 둘 다에서 실행해 반응형(1열 폼·표 줄임)은 확인했다.

## ⑤ 설계 공백·불일치(가정 포함)
1. **SALES_MANAGER에게 로트 목록 권한 없음**: 명세는 로트 존재를 `GET /storage-lots`로 판단하라고 하지만 시드상 SALES_MANAGER(SCR-SALE-01 주 역할)는 STORAGE_VIEW가 없어 403이다. 가정: 403이면 제안 조회(SALES_VIEW)에 최대 수량을 보내 재고가 있는 로트를 알아낸다. **한계**: 재고 0인 로트만 있는 작형은 로트 없음으로 보여 Core 모드가 되고, 서버가 422(`allocations` 필요)로 답하면 그 안내와 함께 로트를 다시 읽는다. 후속 제안: SALES_MANAGER에 STORAGE_VIEW 부여 또는 판매 쪽에 로트 조회 제공(권한 결정은 메인 세션).
2. **잔량 초과 상태 코드**: 케이스 정정·ADR-0180 §3에 따라 로트 잔량 초과는 409 CONFLICT, 합계 불일치·중복·무효 로트는 422로 구현·검증(둘 다 `allocations` 필드 오류로 영역에 표시). 서버 답이 오면 잔량을 다시 읽는다.
3. **품질등급 선택**(`quality_grade_detail_id`, 명세 SCR-SALE-01/02 확장 필드)은 이 WO의 목표·케이스에 없고 선택 입력이며 코드 마스터 조회가 필요해 **구현하지 않았다**. WO-429(qa) 설계 후속 목록에 넣을 것(서버는 허용).
4. 명세의 '추천 적용' 문구는 WO 지시대로 버튼명 '오래된 입고분부터 제안'. '추천 무시(수동 배분)'는 입력 수정으로 충족. 제안은 작형 로트 전체를 기준으로 하므로 정정 폼에는 제안 버튼을 두지 않았다(정정은 본인 보유분을 더해 수동 입력).
5. 배분 모드 정정은 PATCH에 **항상 전체 `allocations`**를 보낸다(서버가 로트별 차이만 계산, 수량만 바꾼 PATCH는 서버 422). 판매 확정(`/confirm`)은 W3 그대로.
6. 마감 사전 조회(`close-status`)는 쓰지 않았다(W3 판매 화면과 동일하게 서버 409가 최종 기준, 안내는 `ClosedAwareBanner` 재사용).
7. 로트 작형의 `remaining_sellable_qty`(수확 − 살아있는 판매) 안내는 W3 정의 그대로 남는다. 로트 모드의 검증은 로트 재고 기준이다(서버 RESULT-WO-409 ⑤-4와 일치).
8. W3 fake는 `/storage-lots`·`/allocations`를 몰라 W3 테스트에서는 vite 프록시 오류(502)를 받는다. 그 경우 '로트 미상 → Core 모드·비활성 안내 유지'로 처리해 W3 단언이 그대로 통과한다(기준선 106 → 106).
9. 금액: 배분 영역은 단가·금액을 읽거나 보내지 않는다(수량만). FIELD_WORKER는 판매 권한이 없어 화면 자체가 차단되고 어떤 판매·로트·배분 요청도 나가지 않음을 모의·실백엔드(API 403, 본문 금액 키 0)로 확인.
10. '삭제' 용어: 입력 행 제거 버튼은 레코드 삭제가 아니라 입력 편집이므로 '행 빼기'로 명명.

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- 동결 파일(`shell`·`api`·`core`·`main.py`) 변경 요청 없음. `sidebarRule.ts`·`menu_screen.spec.ts` 미수정(새 사이드바 항목 없음).
- WO-429(qa): ⑤-1(SM 로트 가시성)·⑤-3(품질등급 선택) 설계 후속, `/sales` 라우트의 W4 연동은 `features/sales`에 장착 지점만 있음(변경 줄 목록은 ②). 실백엔드 스펙은 `tests/frontend/e2e/sales_lot/real/`(스펙 파일별 분리 실행).
- 총괄: 실백엔드 드라이버는 저장소 밖(`scratchpad/w426_real.py`, w425 드라이버 파생) — 포트 8000을 쓰므로 다른 실백엔드 실행과 겹치지 않게 직렬로 실행했다.

## ⑦ Evidence
`reports/junit-first-WO-426.xml`(선실패 44F) · `junit-fe-WO-426.xml`(164 통과) · `junit-fe-WO-426-baseline-sales.xml`(106) · `junit-fe-WO-426-unit.xml`·`-unit-full.xml` · `junit-fe-WO-426-menu.xml` · `junit-fe-real-WO-426-sales_lot_owner.xml`·`-sales_lot_roles.xml` · `junit-fe-WO-426-rerun.xml`(콜드 스타트 flake 재실행). 커밋·푸시·작업 트리 되돌리기 git 0, matrix·test_cases 수정 0, `backend/`·`tests/backend`·`tests/qa` 수정 0.

## ⑧ 남은 일
- qa: FR-SALE-03·08의 FE 층 판정(BE는 WO-416에서 완료), TC 통과표 대조, matrix 상태 갱신(qa만).
- 설계 후속: ⑤-1·⑤-3, W4 케이스 SALE-03-03/04 문구는 WO-416 정정 완료분 기준으로 이 WO에서 변경 없음.
