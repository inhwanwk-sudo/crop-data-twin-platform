# RESULT-WO-408 — 폐기 증빙·승인 (FR-STORE-04)

## ① 요약·판정
**PASS(자기보고, qa 미검증).** BE 케이스 17건(TC-FR-STORE-04-01·02·03·04·05·06·07·08·09·10·11·12·13·14·18·19·20 중 IT) 전부 통과(skip 0) + 승인·반려 IdempotentRoute 5종×2 + 준비 계정·마감 우선·낙관적 잠금·이중 승인 방지·동시 승인 과다차감 방지 추가 테스트. `storage_disposal` 176건 신규, 회귀 포함 **732 통과·0 실패·0 skip**(`reports/junit-it-storage_disposal.xml`: storage_disposal·storage·approvals·disaster·quality_change·tests/backend/db). `ruff`(내 경로·approvals·disaster 테스트) 0, `mypy app/modules/storage_disposal` 0(`app/modules/approvals` 함께 돌리면 타 WO `pest_ai/service.py:255` 오류 1건 — 내 파일 아님). 변이 2종 검출(요청자≠승인자 검사 제거 → 3건 실패, 잔량 부족 검사 제거 → 4건 실패, 원복 확인). 선실패 JUnit `reports/junit-first-WO-408.xml`(176건: 실패 124·오류 48·통과 4).
총괄 보충 3항 반영: `register_stock_evidence_check()`를 패키지 로드 시 1회 호출, 재해 테스트 1건 수정(③·⑤), 공개 함수 서명은 `storage/__init__.py` 문서대로 구현.

## ② 변경 파일 (수정 가능 경로 밖은 WO가 허용한 공유 예외·총괄 보충분만)
- 신규 `backend/app/modules/storage_disposal/`: `__init__.py`(공개 함수 3종·증빙 소유 확인 등록) · `rules.py` · `photos.py` · `gates.py` · `service.py`(`@trace FR-STORE-04`) · `router.py`(4 라우트).
- 신규 `tests/backend/integration/storage_disposal/`: `sd_tcmark.py`, `conftest.py`, `test_disposal_request.py`, `test_disposal_photos.py`, `test_disposal_decide.py`, `test_disposal_pending.py`(팩토리 신규 파일 없음 — 기존 `RowFactory` 재사용).
- **공유 파일 예외**: `backend/app/modules/approvals/sources.py` — import 한 항목(`storage_disposal`)·소스 함수 1개(`_storage_approve`)·`_SOURCES` 항목 1줄. 수정 직전 재읽기, 단일 import 지점 가드(W3 `test_pending*.py`) 유지·통과. KNOWN_TYPES 불변. (이후 WO-403이 `pest_ai` 항목을 같은 파일에 추가한 상태에서도 회귀 통과.)
- **총괄 보충 2항(허용된 재해 테스트 수정)**: `tests/backend/integration/disaster/test_disaster_photos.py::test_evidence_of_other_targets_…` — 시작 시 `_target_checks`의 `inventory_txn` 등록을 pop해 저장하고 종료 시(예외 포함) 복원. 단언 약화 없음. 사유: 이 WO가 로드 시 등록하므로 "미등록이면 403" 전제를 테스트가 직접 만들어야 함. disaster 폴더 **169 통과** 재확인.
- `docs/orchestration/wo/WO-408.md`(진행 로그만), 이 결과서, `reports/junit-first-WO-408.xml`, `reports/junit-it-storage_disposal.xml`. DDL·Core·storage·quality·tests/qa·matrix/test_cases 변경 없음.

### 엔드포인트 (`/api/v1`)
| 메서드·경로 | 권한 | 요약 |
|---|---|---|
| `POST /storage-lots/{id}/disposals` | STORAGE_CREATE(FO·FM·FW) | multipart `txn_qty`·`txn_date`·`reason`·`channel`(선택, 기본 MOBILE)·`evidence_photos` **1~5장 필수** → `inventory_txn`(DISPOSAL, PENDING, 양수) + `evidence_photo`. 201. 잔량 불변, 응답에 `balance_qty`·`pending_disposal_qty`·`evidence_photos[{file_id,upload_channel}]`. 감사 1행(`CREATE`, after에 `evidence_photo_ids`) |
| `POST /inventory-txns/{id}/evidence-photos` | STORAGE_CREATE | file·description·channel 필수, PENDING 폐기만(승인·반려·비폐기 409), 합계 5장(6번째 409 `PHOTO_LIMIT`)·PC 3장(409 `PC_PHOTO_LIMIT`), `Idempotency-Key` 선택(같은 키 재전송 = 같은 `file_id`), FW는 본인 건만 |
| `POST /inventory-txns/{id}/approve` | STORAGE_APPROVE(FO·FM) | `IdempotentRoute`·준비 계정 403·마감 우선·요청자≠승인자 403·PENDING만 409·잔량 음수 409(부족 수량 포함)·선택 `expected_updated_at`·감사 `APPROVE` |
| `POST /inventory-txns/{id}/reject` | STORAGE_APPROVE | 같은 가드, `reason` 필수, 잔량 불변, 감사 `REJECT`(사유는 `audit_log.reason`) |
- 승인 대기 소스 `STORAGE_APPROVE`(`GET /approvals/pending`): 승인 가능 농가·데이터 범위 교집합의 PENDING 폐기, 요청자 본인 건·취소 로트 제외, 수량 단위(`amount` 없음).
- **공개 함수(`__all__`)**: `record_disposal_request(conn, ctx, lot_id, qty, txn_date, reason)`, `apply_disposal_decision(conn, ctx, inventory_txn_id, approve, reason, expected_updated_at=None)`, `pending_disposals_for_caller(conn, ctx, *, crop_cycle_id=None)`. 구현은 WO-407이 합의한 서명을 따르되 위치는 `storage_disposal`(storage 수정 불가). 라우터는 `apply_disposal_decision`을 그대로 쓴다.

## ③ 실행 명령과 최초 실행 결과
| 구분 | 명령 | 결과 |
|---|---|---|
| **선실패(저장본)** | `python -m pytest tests/backend/integration/storage_disposal -p no:cacheprovider --tb=short -q --junitxml=reports/junit-first-WO-408.xml` | 176건 **실패 124·오류 48·통과 4·skip 0**(라우트·모듈 없음 404 / ModuleNotFoundError) |
| 구현 후 첫 실행 | 같은 폴더 | 176 중 173 통과·3 실패 — 모두 **테스트 쪽 결함**(저장 로트 취소 API는 폐기가 있으면 409라 DB로 취소 상태를 만듦 1건 선행 수정, `storage-loss` JSON이 Decimal을 문자열로 반환 1건, 테스트 `ctx_of`가 UUID가 아닌 문자열 user_id를 써 공개 함수 테스트 2건). 단언을 약화하지 않고 입력·비교 타입을 고침. 서비스에는 UUID 정규화를 추가 |
| 최종 | `pytest tests/backend/integration/{storage_disposal,storage,approvals,disaster,quality_change} tests/backend/db -p no:cacheprovider --junitxml=reports/junit-it-storage_disposal.xml` | **732 통과·0 실패·0 skip**(약 2분) |
| 정적 | `ruff check backend/app/modules/storage_disposal backend/app/modules/approvals tests/backend/integration/storage_disposal tests/backend/integration/disaster` · `mypy app/modules/storage_disposal`(backend에서) | 0 / 0 |
| qa 하네스 | `pytest tests/qa/test_route_lint.py test_ci_tools.py test_permission_matrix.py` | 205 통과·2 실패(`test_permission_matrix`가 World.ids의 `source_id` 해석기(WO-410) 미등록에서 먼저 멈춤 — WO-416 몫). 내 라우트의 린터 R3·권한 선언은 통과 |
| 정리 | `python -m app.db.sweep`(`--drop` 미사용) | 고아 후보 4개(`test_3b60bbbb`·`test_9e30e074`·`test_a9d5f6e5`·`test_d13fb99a`) — 병렬 WO(403·409) 활성 스키마로 보여 건드리지 않음(총괄이 병렬 종료 후 정리). 내 실행 스키마는 정상 종료 정리 |
JUnit에 접속 문자열·비밀번호 없음(`--tb=short`, 검색 0). 단일 프로세스 전체 pytest는 하지 않았다(WO-416).

## ④ TC 통과표 (BE 17/17)
| TC-ID | 판정 | 검증 테스트(파일) |
|---|---|---|
| STORE-04-01 (HAPPY) · 04-20 (ACCEPT) | 통과 | test_disposal_pending: 승인자 FO·FM이 타인 요청 조회(항목 키·`amount` 없음), 본인 건 제외, 결정된 건 퇴장, 오래된 순·페이지네이션, 취소 로트·타 농가 비노출, 유형 필터 |
| STORE-04-02 (HAPPY) | 통과 | test_disposal_decide: FO↔FM↔FW 요청 교차 승인·잔량 차감·감사, 잔량 부족 409(부족 수량)·정확히 0 허용·후속 LOSS로 부족·낙관적 잠금, 역할·농가·준비 계정 403, IdempotentRoute 5종×2 |
| STORE-04-03 (STATE) | 통과 | 재승인·반려 후 승인 409, 비폐기 409, 취소 로트 409, 마감 월·시즌 `CLOSED_PERIOD` 우선 |
| STORE-04-04 (HAPPY) · 05 (VALID) · 06 (CLOSED) | 통과 | test_disposal_photos: FO·FM·FW 정상(본인 건), 필수 3종 누락·형식 10종 400, 5장·PC 3장·병렬 업로드, 마감 월·시즌 409(상태 검사보다 먼저), 결정된 건 409, 멱등 키, GET /files 소유 확인(FO·FM·FW·CO 200, SM·AM·SA·타 농가·미배정 403, 취소 사진 404) |
| STORE-04-07 (HAPPY) · 08 (VALID) · 09 (STATE) · 10 (AUDIT) | 통과 | test_disposal_decide: 반려 4조합·잔량 불변·증빙 유지, 사유 위반 7종·본문 없음 400, 재반려·승인 후 반려 409, 감사 행(행위자·역할·사유·before/after), 사유 없으면 감사 0 |
| STORE-04-11 (HAPPY) · 12 (VALID) · 13 (AUDIT) | 통과 | test_disposal_request: 역할 FO·FM·FW 정상·잔량 불변, 필수 누락 4종·형식 위반 13종·서버 소유 필드 거부 400·변경 0, 감사 1행 |
| STORE-04-14 (PERM) | 통과(해석 ⑤-2) | 목록: SALES_VIEW 없는 FW·CO·SA 403, SM·AM은 200 빈 목록, 타 농가·무소속 비노출 |
| STORE-04-18 (ACCEPT) | 통과 | 1·2·5장 허용, 0·6장 거부, 승인 전 재고 불변·로트 목록 `pending_disposal_qty` 별도 표시 |
| STORE-04-19 (ACCEPT) | 통과 | 요청자 승인·반려 403(FO·FM 각각, 두 역할 보유자도 동일), FM이 FW 건 승인 → 차감, 반려 불변, 승인 폐기가 `storage-loss`에 반영·PENDING/반려는 미반영(교차 확인) |

추가 테스트(케이스 없음, W4 보충 4항): 승인·반려 각각 ① 같은 키+같은 본문 재생·감사 1회·부수효과 1회 ② 같은 키+다른 본문 409 `IDEMPOTENCY_CONFLICT` ③ 키 없음 400 ④ 새 키 재시도 409 `INVALID_STATE_TRANSITION`·차감 1회, 병렬 새 키 4건 중 200 1건 ⑤ 준비 계정 403, 4xx·잔량부족 409 미저장 후 같은 키 재전송, 서로 다른 두 폐기 병렬 승인 시 잔량 음수 불가, 오프라인 `sync` 거부, 공개 함수 롤백·모듈 import 가드.

## ⑤ 설계 공백·불일치(가정 포함) — PENDING_DECISIONS 후보
1. **승인 대기 `type` 별칭 미구현(공유 파일 변경 요청)**: WO·불일치 5는 기존 `STORAGE_APPROVE`를 따르고 명세 값 `STORAGE_DISPOSAL`(케이스 20은 `DISPOSAL`)을 별칭으로 허용하라 했으나, 별칭은 `approvals/router.py`의 `type_ not in KNOWN_TYPES` 검증 앞에서만 가능하고 그 파일은 수정 불가이며 KNOWN_TYPES 변경도 금지다. 현재 `type=STORAGE_DISPOSAL|DISPOSAL`은 400 `INVALID_QUERY`. (ADR-0180 §3은 명세 값이라 했으나 WO 본문이 우선.) 요청: 라우터에 별칭 매핑 `{"STORAGE_DISPOSAL","DISPOSAL"}→"STORAGE_APPROVE"`.
2. **STORE-04-14**(비권한자 403)·**04-01**(승인 권한 없으면 빈 목록)은 서로 모순(04-14 거부 역할에 FO·FM 포함 = 생성 결함 추정, WO-406과 동일). 기존 W3 동작 불변: SALES_VIEW 없는 FW·CO·SA·범위 밖 계정 403(라우터), SM·AM은 빈 목록. QA-D-066은 이번에도 미반영(라우터 수정 불가) — 총괄 결정 후 별도.
3. **`inventory_txn.updated_at` 없음**: 낙관적 잠금은 선택 `expected_updated_at`을 **로트의 `updated_at`**과 비교(승인이 로트 `updated_at`을 바꾸지 않음). 이력 행 기준 잠금이 필요하면 DDL+ADR(설계 후속). 실질 이중 처리 방지는 로트·폐기 행 `FOR UPDATE`+PENDING 상태 검사.
4. **요청 시 수량 검사(A-3)**: 요청 수량 > 요청 시점 잔량이면 409(부족 수량 포함). 여러 PENDING 요청의 합은 제한하지 않고 승인 시마다 재검사.
5. **검사 순서(A-1/A-2)**: 마감(`txn_date` 월·작형 시즌)이 맨 먼저 → 폐기·PENDING 상태(409) → 요청자≠승인자(403) → 로트 취소(409) → 작형 상태·낙관적 잠금 → 잔량(409). 비폐기 이벤트 id는 403이 아니라 409. 작형 상태는 IN_PROGRESS·HARVESTED·SETTLED(다른 재고 사건과 동일, 승인 시에만 재검사).
6. **증빙 설명**: `evidence_photo.description`은 DDL 29(ADR-0181 #3, 운영 미적용)에만 있어 검증 후 감사 행에만 저장(WO-404와 동일). DDL 29 적용 후 서비스 반영은 별도 후속.
7. **반려 사유 위치**: `audit_log.reason`(DDL에 열 없음), `inventory_txn.reason`은 요청 사유 유지. 승인 의견(`comment`)도 감사 사유.
8. **FW**: 등록은 배정된 작형에서 가능, 증빙 추가는 본인이 쓴 폐기만(명세 §0). 금액 키(`MONEY_FIELDS`)를 보내면 FW 403 `money_not_allowed`, 그 외 역할은 400 알 수 없는 필드. 이 엔드포인트들은 응답에 금액 필드가 없다.
9. **생성 엔드포인트 멱등**: `POST .../disposals`는 §0.5.3 목록 밖이라 `Idempotency-Key`를 요구하지 않는다(보수적 가정). 사진 추가만 선택 키(ADR-0177). 응답 유실 후 재전송은 중복 PENDING을 만들 수 있으나 각 요청이 승인 시 잔량 재검사·사람 승인을 거친다(필요하면 ADR로 키 요구).
10. **저장 로트 취소 규칙(W3 WO-407)**: 폐기가 하나라도 있으면 로트 취소가 409(`입고 외 이벤트`). 취소 로트의 PENDING 폐기는 API로 만들 수 없어 테스트는 DB로 상태를 만들었다.
11. **WO-407 보충 3항(WO-407 ⑤-3)**: 증빙 소유 확인 등록은 이 WO가 패키지 로드 시 1회(`register_stock_evidence_check`, 멱등). WO-407의 `storage` 폴더 테스트가 자체 pop하므로 단일 프로세스 실행에서는 테스트 쪽 `get_file` 픽스처가 등록을 다시 확인한다(내 테스트).

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- **`backend/app/modules/approvals/router.py`**: ⑤-1의 type 별칭 매핑, 비권한자 빈 목록(QA-D-066)은 총괄 결정 후.
- **WO-403**: `approvals/sources.py`에 이미 병합됨(수정 직전 재읽기 후 한 줄 추가 방식 유지).
- **World.ids 해석기 목록(WO-416이 등록)**

| 경로 파라미터 | 사용 라우트 | 테스트 데이터 생성 방법 |
|---|---|---|
| `storage_lot_id` | `POST /storage-lots/{id}/disposals` | WO-407 해석기와 동일(로트 + INBOUND). 본문은 **multipart**: `data={"txn_qty":"1","txn_date":"2027-05-11","reason":"x","channel":"MOBILE"}`, `files=[("evidence_photos",("a.jpg",<JPEG>,"image/jpeg"))]`(1~5장). 요청마다 잔량 이내, FW는 작형 배정 필요 |
| `inventory_txn_id` | `/inventory-txns/{id}/evidence-photos`·`approve`·`reject` | `RowFactory.insert("inventory_txn", storage_lot_id=<로트>, txn_type="DISPOSAL", txn_qty=1, txn_date=<날짜>, reason="x", approval_status="PENDING", created_by=<**호출자와 다른** 사용자 app_user_id>)` + 로트에 INBOUND 100 이상. **상태를 바꾸므로 호출마다 새 행**; `created_by`가 호출자 본인이면 approve·reject 403(권한 아님), evidence-photos의 FW는 본인(created_by) 건만 |
| 본문·헤더 | approve·reject | `Idempotency-Key` 필수(`IDEMPOTENT_ROUTES`에 `POST /inventory-txns/{}/approve`·`/reject` 필요), reject 본문 `{reason:"x"}`, approve 본문 선택. evidence-photos는 multipart `file`·`channel`·`description` |
- 권한 매트릭스 기대(시드 DDL 18): `STORAGE_CREATE`(disposals·evidence-photos) FO·FM·FW, `STORAGE_APPROVE`(approve·reject) FO·FM. SM·AM·CO·SA·무소속·타 농가는 거부.
- **케이스 추가 제안(catalog는 qa)**: ① 승인·반려 IdempotentRoute 5종×2 ② 마감 월·시즌 우선(요청·사진·승인·반려) ③ 준비 계정 승인·반려 403 ④ 취소 로트·비폐기 409 ⑤ 잔량 부족 409(요청 시·승인 시)·병렬 승인 과다차감 방지 ⑥ 사진 5장·PC 3장·병렬·멱등 키 ⑦ FW 본인 건만 사진·금액 키 403 ⑧ 공개 함수 3종·롤백 ⑨ `storage-loss` 반영(승인만) ⑩ 오프라인 sync 거부 ⑪ GET /files 소유 확인 ⑫ `expected_updated_at`(로트 기준).
- **WO-416**: 위 해석기 등록, STORE-04-14/01 케이스 정정(⑤-2), 별칭 요청(⑤-1) 처리 확인, `approvals`→`storage_disposal` import는 `sources.py` 한 곳뿐임을 정적 검사(내 테스트 `test_approvals_source_is_registered…`가 이미 단언).
- **WO-425(FE 저장·폐기 화면)** 참고: 응답에 `balance_qty`·`pending_disposal_qty`·`evidence_photos[{file_id,upload_channel}]`, 부족 수량은 409 `field_errors[insufficient_stock]`·메시지, 승인 불가 사유(본인 요청 403·마감 409·이미 처리 409)가 서버에서 오며 승인·반려는 `Idempotency-Key` 필수, 사진 파일은 `GET /files/{file_id}`.

## ⑦ Evidence
`reports/junit-first-WO-408.xml`(선실패 176건: 실패 124·오류 48·통과 4), `reports/junit-it-storage_disposal.xml`(732 통과). 커밋은 웨이브 종료 시 메인 세션(이 WO는 커밋·푸시·작업 트리 되돌리기 git 0).

## ⑧ 남은 일
- 총괄: ⑤-1 type 별칭(라우터)·QA-D-066 결정, 병렬 WO 종료 후 고아 스키마 4개 확인·`sweep --drop`.
- WO-416: World.ids 해석기 등록(위 표), 케이스 정정·추가, 권한 매트릭스 2건 재확인.
