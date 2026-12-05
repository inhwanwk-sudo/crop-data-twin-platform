# RESULT-WO-321 — 비용 화면 SCR-COST-01·02 (조회·등록·정정/취소·배분/재배분·보조금·장비 보유비용)

## ① 요약·판정
**PASS (자기 보고, qa 재검증 전).** 대상 FE 케이스 20건 + W2 보류 연계 4건(같은 TC-ID) 모두 통과, skip 0.
- 모의 E2E(desktop+mobile 두 프로젝트) cost 폴더 108건 + 사이드바 공유 스펙(menu) 28건 = **136 passed, 0 failed, 0 skipped** (`reports/junit-fe-wo321-e2e.xml`).
- 단위(Vitest) cost 46건 통과, 전체 56파일 616건 통과(`reports/junit-fe-wo321-unit.xml`).
- **실백엔드 E2E 3건 통과**(임시 스키마 `test_<hex>`, `reports/junit-fe-wo321-real.xml`), 종료 후 `python -m app.db.sweep` → `orphan test_* schemas: 0`. 운영 `farm_db` public 접근 0.
- `npm run build` 통과. `npm run typecheck`: 내 파일 오류 0. 단 병렬 WO(판매)의 `tests/frontend/unit/sales/*` 가 아직 없는 모듈을 가리켜 typecheck 전체는 그 파일들에서 실패한다(내 변경 아님).
- axe(serious·critical) 위반 0(각 화면·탭 점검 포함).
- 조건: 실백엔드는 임차료(농지) 케이스 미실행(시드에 `LAND_RENT_COST` 코드 없음 — RESULT-WO-301 B-2, DDL 29 시드 대기). 이 케이스(COST-06-04)는 모의 서버로만 증명.

## ② 변경 파일 (수정 가능 경로 + 사이드바 공유 테스트 병합만)
- 신규 `frontend/src/features/cost/`: `routes.ts`, `types.ts`, `rules.ts`, `errors.ts`, `intent.ts`, `api.ts`, `cost.css`, `pages/CostPage.vue`(SCR-COST-01), `pages/CostRegisterPage.vue`(SCR-COST-02), `components/CostDetailPanel.vue`, `components/AllocationForm.vue`
- 신규 `tests/frontend/unit/cost/{rules,types,intent_errors}.test.ts`
- 신규 `tests/frontend/e2e/cost/{cost_list,cost_register,cost_roles}.spec.ts`, `support/{fakeCost,helpers}.ts`, `real/cost.real.ts`
- 공유 파일(재읽기 후 병합, WO 본문이 허용): `tests/frontend/e2e/menu/support/sidebarRule.ts`(`'SCR-COST': 'COST_VIEW'` 한 줄 + 스냅샷 SYS_ADMIN 18→17, FIELD_WORKER 17→16; FARM_OWNER 25·FARM_MANAGER 22 불변), `tests/frontend/e2e/menu/menu_screen.spec.ts`(이름표에 `'SCR-COST': '비용 관리'` 한 줄). 수정 직전 두 파일에 다른 WO의 변경이 없음을 확인했다.
- 수정 가능 경로 밖 변경: 위 공유 테스트 2건 외 0. `frontend/src/shell/**`·`src/api/**`·백엔드·DDL·문서·`test_cases.csv`·`matrix.csv` 변경 0. 다른 feature 코드는 읽기·가져오기만(`material/components/CostSummaryView`, `labor/components/LaborCostSummary`, `equipment/rules`, `*/api` 의 getCostSummary).
- 산출물(내 것): `reports/junit-first-WO-321.xml`, `junit-first-WO-321-unit.xml`, `junit-fe-wo321-e2e.xml`, `junit-fe-wo321-unit.xml`, `junit-fe-wo321-real.xml`. 실백엔드 드라이버는 저장소 밖(스크래치패드 `w321_real.py`, W119 드라이버 방식).

## ③ 실행 명령과 최초 실행 결과
1. 테스트 선작성 후 구현 전 **최초 실행**
   - 단위: `npx vitest run ../tests/frontend/unit/cost` → **3 파일 전부 실패**(모듈 없음) — `reports/junit-first-WO-321-unit.xml`.
   - E2E: `PW_PORT=5191 PW_OUTPUT_DIR=../test-results-wo321 PW_JUNIT_FILE=../reports/junit-first-WO-321.xml npx playwright test ../tests/frontend/e2e/cost --timeout=5000 --workers=6` → **108 failed, 0 passed, 0 skipped**(라우트 없음) — `reports/junit-first-WO-321.xml`.
2. 구현 후 1차: 93 passed / 15 failed. 원인 분류 — 테스트 쪽 오류 5(목록 행 수 10을 11로 셈, 장비 라벨이 표 aria-label 과 충돌→표 라벨 변경, AM 이 메뉴를 보는 정당한 상태를 헬퍼가 막음, 같은 금액의 시드 행 중복 계수, 이상 4는 로그인 부하 시간 초과), 구현 쪽 0. 케이스·단언 약화 없음(수정은 행 수·선택자·대기 순서 정정뿐).
3. 2차(workers=3): 107/108, 1건은 요청 URL 단언이 화면 표시보다 먼저 실행되는 타이밍 문제 → 단언 순서만 변경.
4. 실백엔드 1차: 1 passed / 1 failed. **구현 결함 발견**: 실제 백엔드는 보조금 행의 `cost_detail_code_id` 를 `null` 로 응답(RESULT-WO-302 B-5, 비용 항목 선택)하는데 파서가 필수로 요구해 "네트워크 오류"로 보였다(저장은 서버에서 성공). `CostRow.cost_detail_code_id` 를 nullable 로 고치고 단위 케이스·모의 서버를 실제 응답 형태로 맞춤. 재실행 3/3 통과.
5. 최종: `npx playwright test ../tests/frontend/e2e/cost ../tests/frontend/e2e/menu --workers=3` → **136 passed**. `python <driver>` 실백엔드 → 3 passed(33 s). `npm run build` 통과.
- 실패 시 재현: 각 실행은 `PW_PORT=5191`, 출력·JUnit 경로를 WO 고유값으로 사용.

## ④ TC 통과표 (모두 PASS, 모의 서버 기준)
| TC-ID | 증명 위치(cost_*.spec.ts) |
|---|---|
| COST-01-04 / 01-05 | list: Sidebar→조회·기준 탭(관리원가/현금)·단일 행+배지·필터·보조금 별도 / roles: FO·AM·FW |
| COST-02-02 / 02-03 | register: 기타 비용 직접 귀속·인건비·자재비 항목 비노출·멱등(같은 키/새 키/더블클릭) / roles: FM·CONSULTANT |
| COST-03-06 / 03-07 | register: 공동배분(≥2 작형, 작형별 금액, 합계 불일치 저장 비활성, 더블클릭 1회, 응답 유실 재시도 같은 키) / roles: FM·AM(URL 차단) |
| COST-04-05 / 04-06 | register: 보조금 3유형·유형별 안내·별도 표시 / roles: FO·FM(비활성+사유)·FW |
| COST-05-04 / 05-05 | list·register: 부가세 필드 없음·0 이하·소수 3자리 거절·현금/경영원가 병행 / roles: AM·FW(요청·응답 0) |
| COST-06-04 / 06-05 | register: 임차료(농지) 임대 필지만(서버 422 필드 아래) / roles: FM·SALES_MANAGER |
| COST-07-04 / 07-05 | register: 유형·명칭 필수, 명칭 자유 입력(트림) / roles: FO·SYS_ADMIN |
| COST-08-09 / 08-10 | list: 정정(사유 필수·전송 0)·자동 행 비활성+원천 작업일지·취소(사유·합계 제외·취소 포함 조회)·마감 월 409 재오픈 안내+비활성 / roles: FM·AM |
| COST-09-14 / 09-15 | list: 재배분(묶음 구성·합계 불일치 비활성·더블클릭 PUT 1회·expected_updated_at)·대상 추가·배분 취소·409 CONCURRENT_UPDATE / roles: FM·AM·CONSULTANT |
| EQUIP-03-07 / 03-08 | list: 보유 장비 비용(보유 4항목과 임차료 구분·장비/기간별) + register: 장비 세부비용+장비 선택, `item` 미리 선택 / roles: FO·AM·FW |
| W2 보류 연계(같은 TC-ID) | **TC-FR-MATERIAL-03-04-E2E**(자재비 요약 SCR-COST-01), **TC-FR-LABOR-02-04-E2E**, **TC-FR-LABOR-03-04-E2E**, **TC-FR-EQUIP-02-04-E2E** — `cost_list.spec.ts` |
- 케이스 이름은 `TC-FR-…-NN-E2E`(+ 역할·변형 접미사 `[...]`). SCREEN 케이스 중 다른 화면 몫(COST-04-05의 SCR-PROFIT-01, EQUIP-03-07의 SCR-EQUIP-01 비용 추가 진입)은 WO-325 / WO-228 영역이며 이 WO는 SCR-COST-01·02 절반을 증명한다.
- 역할 케이스는 케이스당 1역할로 분할(QA-D-063). FIELD_WORKER: 메뉴 비노출·직접 URL `/forbidden`·비용 API 요청 0·응답 0 단언.
- 실백엔드(`cost.real.ts`, 증거용·TC 미주장): ① 등록→정정(사유 필수)→취소→마감 월 재오픈 안내(합계는 서버 요약과 일치) ② 공동배분(더블클릭 POST 1건)→재배분(PUT, 묶음 구성이 서버 값)→배분 취소, 보조금은 합계 0 유지·별도 표시 ③ FM 보조금 탭 비활성+서버 403, AM 조회 전용, FW 화면 차단·API 403·금액 키 0.

## ⑤ 설계 공백·불일치·가정 (메인이 PENDING_DECISIONS 에 올려 주세요)
1. **인식 기준 입력란 없음(명세 필드표에 없음)**: SCR-COST-02 필드표에 `recognition_basis` 가 없어 등록 폼에 두지 않았다(서버 기본 MANAGEMENT). 목록은 행마다 인식 기준 배지로 표시. 현금 지출(예: 임차료 현금 지급)을 CASH 로 등록하는 경로가 화면에 없다 → 필드 추가 여부 결정 필요(ADR-0110).
2. **배분 묶음 조회 API 없음**: 재배분 폼의 현재 구성은 농가의 모든 작형에 대해 `GET /cost-logs` 를 호출해 `allocation_group_id` 가 같은 행을 모아 만든다(작형 수만큼 호출). 총액은 그 행 금액의 합(서버 값의 단순 합, 입력란 기본값용). `GET /cost-logs/allocations/{id}` 가 있으면 대체 권고(WO-302 B-10과 같은 지적). 재배분 시 작형별 금액은 사용자가 직접 입력한다(명세 "작형별 배분 금액 필수").
3. **보조금 행의 비용 항목**: 서버가 `cost_detail_code_id=null` 로 응답 → 파서가 nullable 로 처리(실백엔드에서 발견·수정).
4. **준비 계정(FARM_STARTUP_PREP)**: `/auth/me` 에 계정 유형이 없어 사전 비활성이 불가능하다. 서버의 403(준비 계정 메시지)을 받으면 "정식 계정으로 전환" 안내를 보여 준다(사전 비활성+사유는 미구현). 계정 유형을 `/auth/me` 에 싣는 결정 필요.
5. **재오픈 요청 링크**: 마감 월 409 시 문구로 재오픈 요청 절차를 안내하지만, SCR-CLOSE-02 경로가 아직 없어(WO-326) 링크는 두지 않았다. WO-326 이후 링크 연결 요청.
6. **임차료(농지) 코드 시드 없음**(WO-301 B-2): 실백엔드에서 항목 목록에 나타나지 않는다. 항목은 마스터 코드(`COST_CATEGORY`)에서 읽으므로 DDL 29 시드가 들어가면 자동으로 선택된다.
7. **항목 선택**: SCR-COST-02 는 자재비·인건비 분류와 하위 항목이 있는 부모 항목(예: `EQUIPMENT_COST`)을 선택지에서 뺀다(명세 §1 "인건비·자재비는 여기서 등록하지 않는다", ADR-0053 5종은 포함). 서버는 두 분류의 수기 등록을 허용하므로 화면 제약일 뿐이다.
8. **SCR-COST-01 의 FW 경로**: 명세·권한(COST_VIEW)대로 FIELD_WORKER 는 화면·메뉴·직접 URL 모두 차단(요청 0). 화면의 금액 비노출 방어는 파서에서 금액 키 부재를 허용(undefined → '-')하는 수준.
9. 목록은 `limit=500` 한 번만 읽는다(페이지 이동 UI 없음, 작형 하나의 비용 행 수 가정). 500건을 넘으면 `total` 과 달라지므로 W5 부하 점검에서 확인.
10. 명세 "상세 패널 취소" 라벨은 업무명(ADR-0061)에 따라 **비용 취소 / 배분 취소**로 표기.

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- **WO-228 후속(`features/equipment/pages/EquipmentPage.vue`, 다른 WO 소유)**: SCR-EQUIP-01 의 "비용 추가" 버튼은 아직 비활성 자리표시다. 이제 `/cost/new?crop_cycle_id=<작형>&item=<detail_code, 예: FUEL_COST>` 로 연결할 수 있다(COST_CREATE 보유 시). 같은 TC(EQUIP-03-07)의 SCR-EQUIP-01 절반 증명이 필요하면 그 WO 에서 연결.
- **WO-325(손익)**: COST-04-05 의 SCR-PROFIT-01 절반 — `subsidy_breakdown` 3유형이 손익 화면에서 유형별로 처리되는지 증명. 이 화면의 별도 표시 문구는 "손익 화면에서 처리"로 안내.
- **WO-326(마감)**: 재오픈 요청 화면 경로가 정해지면 `features/cost/errors.ts` 의 `CLOSED_PERIOD_GUIDE` 와 패널 사유에 링크 추가(수정 가능 경로 안).
- **WO-329(qa)**: `ROUTE_PERMISSION_BY_NAV_PREFIX` 에 `SCR-COST` 추가에 따른 스냅샷(SYS_ADMIN 17, FIELD_WORKER 16)을 최종 병합 시점에 다시 대조.
- 백엔드 후속(참고): 배분 묶음 GET, `cost_log.equipment_code_id` 열(WO-301 B-1), `LAND_RENT_COST` 시드.

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션. 보고서: `reports/junit-first-WO-321.xml`(최초 108 실패), `junit-first-WO-321-unit.xml`(최초 단위 실패), `junit-fe-wo321-e2e.xml`(136 통과), `junit-fe-wo321-unit.xml`, `junit-fe-wo321-real.xml`(3 통과).

## ⑧ 남은 일
- qa: TC-ID 20건 + W2 연계 4건(MATERIAL-03-04, LABOR-02-04, LABOR-03-04, EQUIP-02-04) 독립 재실행, FR-MATERIAL-03·LABOR-02·LABOR-03·EQUIP-02 Done 보류 해제 판단, ⑤ 1·2·4·5 설계 결정 반영.
- 메인: ⑤ 항목 PENDING_DECISIONS 등록, WO-228 후속 연결 요청, 커밋.
