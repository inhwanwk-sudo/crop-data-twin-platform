# RESULT-WO-206 — 자재 재고·안전재고·자재비 요약 (FR-MATERIAL-03·04·08)

## ① 요약
**판정: 조건부 PASS (자기 보고, qa 재검증 전).** BE 케이스 23건(TC-ID 기준) 중 **22건 통과, 1건 의도적 실패(TC-FR-MATERIAL-08-12-IT)**. 통합·단위 90건 중 89건 통과, skip 0.
- **08-12 실패 사유**: "사용으로 기준 미만이 되면 알림"은 WO-205의 `material_usage/router.py`(내 수정 경로 밖, 공유 파일 예외 없음)가 내 공개 함수 `material_stock.notify_after_decrease`를 호출해야 켜진다. 함수·로직·`ADJUSTMENT` 감소 경로는 구현·통과(훅 단위 테스트 `test_shortage_alert_hook_fires_once...` 통과). 호출 한 줄을 임시로 끼워 넣어 같은 시나리오가 통과함을 확인한 뒤 되돌렸다(파일에 남기지 않음). 메인 세션이 아래 패치(§6)를 적용하면 08-12가 초록이 된다. 테스트는 약화·skip하지 않았다.
- **DDL 26 초안**이 필요했다(§5 A-1). 저장소 가드 TC-DB-01이 DDL 목록을 `001+004..025`로 고정하므로 `database/ddl/`에 두지 못하고 `database/ddl/pending/026_draft_adr0077_stock_txn_item_key.sql`에 두고 테스트 픽스처가 임시 스키마에만 적용한다(가드 우회 아님, 승격은 메인 세션).
- 영향 폴더(material_usage·work_log·db 포함) 209건 통과. `ruff check backend`는 내 경로 오류 0(전체는 병렬 WO-210 `work_log_photo` E501 2건), `mypy backend/app/modules/material_stock` 0. `tests/qa` 3건(라우트 린터 R3=WO-211 알림 라우트, 매트릭스=`crop_cycle_id` 해석기 미등록)은 내 라우트와 무관, 내 라우트의 린터 위반 0건 확인.
- 금지 사항 준수: 수정 가능 경로 외 변경은 이 WO 로그·RESULT·`reports/`·DDL 초안 파일뿐, 되돌리기 git 0건, 운영 farm_db public 접근 0건, 커밋·푸시·설치 0건, `.env` 값 비기록.

## ② 변경 파일
코드: `backend/app/modules/material_stock/{__init__,rules,schemas,service,safety,summary,gates,router}.py`.
테스트: `tests/backend/integration/material_stock/{conftest,stk_tcmark,test_stock,test_safety_stock,test_cost_summary}.py`, `tests/backend/unit/material_stock/test_stock_rules.py`.
DDL 초안(미적용): `database/ddl/pending/026_draft_adr0077_stock_txn_item_key.sql`.
기타: `docs/orchestration/wo/WO-206.md` 진행 로그, 이 RESULT, `reports/junit-first-WO-206.xml`·`junit-it-material_stock.xml`·`junit-it-material_stock-regression.xml`.

## ③ 실행 명령과 최초 실행 결과
1. 구현 전: `python -m pytest tests/backend/integration/material_stock tests/backend/unit/material_stock -p no:cacheprovider --junitxml=reports/junit-first-WO-206.xml --continue-on-collection-errors` → 49건 중 **22 failed, 27 errors**(모듈·라우트 없음, 일부는 `farm` 픽스처 로그인 제한).
2. 구현 후 첫 실행: 오류 26건은 테스트 쪽(로그인 RATE_LIMITED — 테스트별 로그인 → 세션 로그인으로 변경; 공유 농가 잔량 중복 → 품목명 분리; 감사 조회 범위). 구현 코드 변경 없음.
3. 검증 명령: `python -m pytest tests/backend/integration/material_stock tests/backend/unit/material_stock -p no:cacheprovider --junitxml=reports/junit-it-material_stock.xml` → **90건: 89 passed, 1 failed(08-12), 0 skipped**.
4. 영향 범위: material_usage 통합·단위 + db + work_log 통합 → 209 passed (`junit-it-material_stock-regression.xml`).
5. `ruff check backend/app/modules/material_stock tests/...material_stock` 오류 0, `mypy backend/app/modules/material_stock` 0.

## ④ TC 통과표
| TC-ID | 결과 | 비고 |
|---|---|---|
| 03-01 IT / 03-02 IT / 03-08 IT | PASS | FO·FM·AM 허용, FW·SM·CO·SA 403, 타 농가·무소속 403, 미존재 403, 토큰 없음 401 |
| 03-03 UT / 03-06 UT / 03-07 UT | PASS | 순수 규칙(`rules.py`). 03-07은 IT(`TC-FR-MATERIAL-03-07-IT`, 구매 현금 행 = 구매일, 사용 = 경영원가)로도 확인 |
| 04-01 / 04-02 / 04-03 / 04-04 / 04-07 / 04-08 IT | PASS | |
| 08-01 / 08-02 / 08-03 / 08-04 / 08-05 / 08-06 / 08-07 IT | PASS | |
| 08-08 UT | PASS | |
| 08-11 / 08-13 IT | PASS | 08-11은 `material_name_key` 대신 `material_name` 입력(§5 A-3) |
| **08-12 IT** | **FAIL(의도)** | 사용 경로 호출 연결 필요(§6 패치). 훅 단위 테스트는 PASS |

## ⑤ 설계 공백·불일치 (PENDING_DECISIONS에 올릴 것)
### A. 케이스 ↔ 명세 (qa 정정 요청, 원문 보존)
1. **재고 원장 열 부재(DDL 26)**: `material_stock_txn`에 `material_type`·품목 키 열이 없다. API(`POST/GET /materials/stock`)는 대분류·키를 쓴다. nullable 열 2개+인덱스 초안을 `database/ddl/pending/`에 작성(투입 차감 행은 `input_usage.material_type`·이름에서 파생하므로 백필 불필요). 운영 적용·`database/ddl/` 승격·TC-DB-01 목록 갱신은 메인.
2. **TC-04-02/04-03 본문 예**: `material_type: '테스트'`(4종 밖 → 422), `unit` 없음. 명세 §0.0.x E가 `unit` 필수라서 필수로 구현. 04-03 "필수 4종 제거"에 `txn_qty`·`unit`도 포함해 테스트(필수로 정했기 때문).
3. **TC-08-11/08-06 본문**: `material_name_key`를 본문으로 보내는 예가 있으나 명세는 `material_name` 입력, 키는 서버 생성. 본문의 키는 400. `min_qty` 필수(08-06 정상 본문엔 없음), `effective_start_date` 선택(기본 오늘).
4. **TC-08-03 "min_qty=-1 (또는 0)"**: 0은 유효(`min_qty >= 0`, DDL CHECK)이므로 -1만 400.
5. 명세 §6 표의 `txn_type`에 USAGE_DEDUCTION·DISPOSAL이 있으나 §0.0.x E는 DISPOSAL 거부(422), 비고는 USAGE 서버 자동 삽입. 둘 다 `422 UNPROCESSABLE`(`txn_type`)로 구현.
6. WO 본문의 "안전재고 취소" 엔드포인트는 API 명세 §6에 없다 — 만들지 않았다(교체는 PATCH, 새 행+이전 행 종료). 구매 정정·취소 엔드포인트도 명세에 없다(ADR-0097 §5는 구매 비용 연쇄를 말하나 경로 없음): 재고 오류는 부호 있는 ADJUSTMENT 행, 구매 비용 취소·정정은 공백.

### B. 설계 공백(보수적 기본값)
1. **구매 비용의 작형**: ADR-0097 §3은 구매에 작형을 지정한다고 했으나 API 필드가 없다. 선택 필드 `crop_cycle_id`(구매만)를 받아 지정되면 `cost_log`(CASH, DIRECT, `source_table='material_stock_txn'`, 구매일, 상세코드 = WO-205와 같은 대응, OTHER=대분류 MATERIAL)를 만든다. 미지정은 비용 행 없음 + 경고 `COST_NOT_ATTRIBUTED`(`cost_log.crop_cycle_id`가 NOT NULL, 공동비용 배분은 WO-209/W3). 단가 없으면 0원 행 + `UNIT_PRICE_MISSING`. 타 농가·미존재 작형 403, 시즌 마감 409.
2. **마감**: 모든 수동 입고·조정은 `txn_date`의 월 마감(및 지정 작형 시즌 마감)을 검사(`CLOSED_PERIOD`+재오픈 안내).
3. **수량 부호**: PURCHASE·INBOUND > 0, ADJUSTMENT는 부호 있는 0 아님(감소는 `reason` 필수, `note`+감사에 저장). 음수 재고 허용 + `NEGATIVE_STOCK` 경고.
4. **안전재고 "유효 행"·교체**: 목록 = 열린 행 + 오늘이 기간에 든 행. 새 기준 시작일 기본 오늘, 열린 행의 시작일 이하는 409, 같은 키·단위·시작일은 409 `CONFLICT`. PATCH는 오늘부터 새 행, 이전 행은 전날 종료, **오늘(또는 미래) 시작한 행은 다음날부터**(`next_start`). 종료된 행 PATCH는 409. 감사 1건(행위자·역할·사유·전후, 대상 id = 경로 id).
5. **알림**: 수신 = 해당 농가 활성 FARM_OWNER·FARM_MANAGER 각 1건, `trigger_domain='OTHER'`, 유형 `MATERIAL_LOW_STOCK`(ADR-0066 영향절), 본문에 금전어 없음(금전어가 품목명에 걸리면 일반 문구). 알림 중복은 "기준 이상 → 미만 전환 순간"만(이미 부족이면 없음, 재입고 후 다시 하락하면 새 알림).
6. **표준단가 출처 테이블 없음**: 요약은 `input_usage.unit_price_type/amount`에 기록된 값(작성자 입력)만 보고한다(조회·대체 없음). 단가 출처 구분 = ACTUAL / STANDARD / UNKNOWN(단가 입력 없음).
7. **재고 조회 성능**: SQL로 (분류·이름·키·단위·유형) 집계 후 파이썬에서 키 병합(농가 단위 `idx_material_stock_txn_farm_business_id` + DDL 26 인덱스). 대용량 측정은 하지 않았다(소량 테스트 데이터만). 느려지면 ADR-0173 초안 항목으로 보고.
8. **Idempotency**: `POST /materials/stock`은 API §0.5.3 14개 목록에 없다(판매·정산·마감·비용 배분·Extended 승인만) → `IdempotentRoute` 미적용, "새 키 재시도" 케이스 없음. 반복 구매는 실제 두 번째 구매다.
9. 응답 금액 필드(`unit_price_amount`·`cost_amount`·`amount`·`total_amount`·`cost_log_total`·`input_usage_total`)는 `sensitive_response`/`filter_sensitive`로 FW 제거(시드상 FW는 두 권한 모두 없음).

## ⑥ 공유 파일 변경 요청·다음 WO 메모
**(필수, 08-12용) `backend/app/modules/material_usage/router.py` 패치** — 순환 import 없음(라우터가 `material_stock`을 import, `material_stock`은 `material_usage` 패키지의 `__init__`만 사용):
```python
from app.modules.material_stock import notify_after_decrease
# create_material_usage, service.create_usage 직후·conn.commit() 전
notify_after_decrease(conn, farm_business_id=ctx.farm_business_id, material_type=body.material_type,
                      material_name=body.material_name, unit=body.unit, delta=-body.quantity)
# correct_material_usage: 수정 전후 result["stock_qty"] 차이를 delta로(감소일 때만 알림)
```
`WO-209`(작업일지 취소 연쇄)·`WO-204`(동기화 `create_usage` 직접 호출)도 같은 호출이 필요하다. **`database/ddl/pending/026_*.sql`** 을 DDL 목록·TC-DB-01 기대값 갱신과 함께 승격(운영 적용은 Gate 5). 라우트 린터 허용 목록 요청 없음.

**World.ids 해석기 목록** (qa, WO-216)
| 경로 파라미터 | 방법 |
|---|---|
| `material_safety_stock_id` (`PATCH /materials/safety-stocks/{id}`) | `rf.insert("material_safety_stock", farm_business_id=<하네스 농가>, material_name="x", unit="kg", min_qty=1, effective_start_date=date(2026,1,1))["material_safety_stock_id"]`. 본문 `{}`는 400. 허용: FO·FM만. |
| (경로 아님) `GET /materials/cost-summary?crop_cycle_id=` | 하네스 작형 id를 쿼리로 전달. 파라미터 없으면 FO·FM·AM은 400(권한 후), 나머지 403. |
| `GET·POST /materials/stock`, `…/safety-stocks` | 경로 파라미터 없음. `?farm_business_id=` 수용, POST는 본문 farm 이 쿼리와 다르면 403. |

**공개 서비스 함수(`app.modules.material_stock.__all__`)**: `get_stock_balance(conn, farm_business_id, material_type, material_name, unit)`, `notify_after_decrease(conn, *, farm_business_id, material_type, material_name, unit, delta, today=None)`, `list_stock(conn, farm, material_type, name_key, today)`, `cost_summary(conn, crop_cycle_id)`. 모두 커밋하지 않는다.

## ⑦ Evidence
커밋은 메인 세션. JUnit: `reports/junit-first-WO-206.xml`(22 실패+27 오류), `reports/junit-it-material_stock.xml`(90건, 1 실패=08-12), `reports/junit-it-material_stock-regression.xml`(209 통과).

## ⑧ 남은 일
- 메인: §6 패치 적용 → 08-12 재실행(초록 확인), DDL 26 승격, B-1~B-6 PENDING_DECISIONS 기록.
- qa(WO-216): A-1~A-5 케이스 문구 정정, 해석기 등록.
- WO-209: 작업일지 취소 시 재고 알림 호출·구매 비용 정정/취소 경로(명세 공백) 결정.

## WO-206b (§6 요청 승인 후 적용)
**판정: PASS.** TC-FR-MATERIAL-08-12-IT가 초록이 되었다(재고·투입·작업일지·동기화·db 영향 폴더 **409 passed, 0 failed, 0 skipped**, `reports/junit-it-material_stock-206b.xml`).
- ① `backend/app/modules/material_usage/router.py`: 투입 등록 직후 `notify_after_decrease(delta=-quantity)`, 정정은 수정 전후 `stock_qty` 차이를 delta로 하고 **감소(delta<0)이며 단위가 같을 때만** 호출. 커밋 전 같은 트랜잭션. 순환 import 없음(라우터→`material_stock`→`material_usage` 패키지 `__init__`, 확인: 앱 로드·전체 테스트 통과). material_usage 기존 테스트 회귀 없음. 정정 경로 테스트 추가(`test_a_usage_correction_that_lowers_stock_below_the_baseline_alerts_once`: 55→40 알림 2건, 사용량 감소·0 정정은 알림 없음). WO-209·WO-204가 `create_usage`/취소 연쇄를 직접 호출할 때는 같은 호출이 여전히 필요하다.
- ② DDL 26 승격: `database/ddl/026_draft_adr0077_stock_txn_item_key.sql`(내용 불변, 머리말의 검증 문구만 "001·004~026 순서 빌드"로 정정), `database/ddl/pending/` 삭제. `tests/backend/db/test_db_schema_cases.py`: TC-DB-01 기대값(001·004~026, `range(4, 27)`), TC-DB-08 강제 재적용에 DDL 26(`error_rolled_back`+스키마·행 수 불변) 추가, DDL 26 제약 테스트 추가(열 2개 nullable, `material_type` CHECK 3종 위반 거부, NULL·SEED 허용, 인덱스 `idx_material_stock_txn_item` 열 순서). 재고 테스트 픽스처의 pending 적용 코드 제거. 운영 적용 없음(Gate 5).
- ③ `ruff check`(material_stock·material_usage·tests material_stock·db)·`mypy`(material_stock·material_usage) 오류 0. 병렬 WO-210 경로는 건드리지 않았다.
