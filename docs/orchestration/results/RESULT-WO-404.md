# RESULT-WO-404 — 재해 기록·손실 연계·분류 코드·증빙 사진 (FR-DISASTER-01, 02, 04, 05)

## ① 요약·판정
**PASS(자기보고, qa 미검증).** BE 케이스 32건 전부 통과(TC 32/32, skip 0, 폴더 전체 169 통과·0 실패·0 skip, 4절), `ruff check backend` 0, `mypy app/modules/disaster` 0, `python -m app.db.sweep` 고아 스키마 0(`--drop` 미사용). 구현 전 선실패 JUnit `reports/junit-first-WO-404.xml` 저장(114 실패·54 통과).

다만 **FR-DISASTER-02의 `loss_factors` 배선은 WO-407 몫**이라 TC-02-02·02-07의 "프로필 응답 안의 `loss_factors`" 부분은 이 WO에서 증명하지 못한다. 이 WO가 증명한 것: 손실 합계 공개 함수·엔드포인트, 손실이 `net_profit_amount`를 바꾸지 않음(ADR-0055), `loss_factors`가 객체일 때만 값 일치 조건부 단언. WO-407 완료 뒤 같은 두 케이스를 `loss_factors` 객체 단언으로 다시 확인해야 FR-DISASTER-02가 Done이 된다.

한 줄 판정 근거: 필수·형식 400, 월·시즌 마감 409(마감 우선), FW 금액 403·응답 키 제거, 증빙 1~5장·PC 3장·6번째 409, `end_date` 선택·`end<start` 422, `symptom_detail_id`의 GROWTH_DAMAGE 소속 검증(422), 취소 행 합계 제외, 사진 멱등(같은 `file_id`) 모두 테스트로 고정했고 변이 8종이 전부 검출됐다.

## ② 변경 파일 (수정 가능 경로 밖 0건)
신규(전부 새 파일, 기존 파일 수정 0):
- `backend/app/modules/disaster/` — `__init__.py`(공개 함수·소유자 확인 등록) · `rules.py`(순수 파서·한도) · `codes.py`(원인·증상 코드 검사, `@trace FR-DISASTER-04, 05`) · `service.py`(등록·정정·취소·조회·손실 합계) · `photos.py`(증빙 저급 함수) · `evidence.py`(증빙 추가) · `gates.py`(`log_gate`·`cycle_gate`) · `owner_check.py`(`GET /files` 소유자 확인) · `router.py`(7개 라우트, 자동 등록).
- `tests/backend/integration/disaster/` — `conftest.py` · `disaster_tcmark.py` · `test_disaster_log_write.py` · `test_disaster_photos.py` · `test_disaster_loss_list.py` · `test_disaster_codes.py`.
- `tests/backend/factories/wo404_disaster.py`(자기 WO 이름의 새 팩토리).
- 보관: `reports/junit-first-WO-404.xml`, `reports/junit-it-disaster.xml`. 진행 로그: `docs/orchestration/wo/WO-404.md`(진행 로그 절만 추가).
- 구현 코드 `@trace`: FR-DISASTER-01(라우트·서비스), 02(`disaster_loss_of_cycle`·손실 라우트), 04·05(`codes.py`, 정정 PATCH). FR-DISASTER-04·05는 새 엔드포인트가 없고 Core `/code-details`를 쓴다(명세 §9).

### 엔드포인트 (모두 `/api/v1`)
| 메서드·경로 | 권한 | 요약 |
|---|---|---|
| `POST /disaster-logs` | DISASTER_CREATE | multipart: 텍스트 필드 + `evidence_photos`(또는 `evidence_photos[]`) 파일 1~5개. 201 |
| `PATCH /disaster-logs/{id}` | DISASTER_CREATE | JSON 부분 수정 + `reason` + 선택 `expected_updated_at` |
| `POST /disaster-logs/{id}/cancel` | DISASTER_CREATE | `{reason}`, 패턴 A(`cancelled_*`) |
| `POST /disaster-logs/{id}/evidence-photos` | DISASTER_CREATE | multipart `file`·`description`·`channel`, 선택 `Idempotency-Key` |
| `GET /disaster-logs` | DISASTER_VIEW | `crop_cycle_id`·`ongoing`·`loss_missing`·`disaster_detail_id`·`date_from`·`date_to`·`limit`(기본 100, 최대 500)·`offset`, 응답 `{items,total,limit,offset}` |
| `GET /disaster-logs/{id}` | DISASTER_VIEW | 증빙 목록(`file_id`·`upload_channel`) + `symptom_detail_id`·코드·명칭 |
| `GET /crop-cycles/{id}/disaster-loss` | DISASTER_VIEW | `total_estimated_loss_amount`·`by_disaster_type[]`·`record_count`·`unestimated_count`·`is_estimate=true` |

### 공개 서비스 함수 (`app.modules.disaster.__all__`, WO-407이 쓸 것)
- `disaster_loss_of_cycle(conn, crop_cycle_id) -> dict` — **합계만** 반환(순이익에서 빼지 않음, ADR-0055). 키: `crop_cycle_id`, `total_estimated_loss_amount`(Decimal), `is_estimate`(항상 True), `record_count`, `unestimated_count`, `by_disaster_type[{disaster_detail_id, disaster_code, disaster_name, category_code, record_count, estimated_loss_amount}]`. 취소 행 제외·미입력(null) 행은 합계에 0. 금액 권한 판정은 호출자 책임. WO-407 배선 대응: `loss_factors.disaster_estimated_loss_amount = total_estimated_loss_amount`, `disaster_is_estimate = is_estimate`.
- `list_disaster_logs(conn, crop_cycle_id, include_cancelled=False) -> list[dict]`, `get_disaster_log(conn, id) -> dict`.
- `register_evidence_target_check("inventory_txn", fn)` — **WO-408용**(6절). `MONEY_FIELDS` — 이 모듈의 금액 키 집합(FW 응답 제거용).

## ③ 실행 명령과 최초 실행 결과
| 실행 | 명령 | 결과 |
|---|---|---|
| 최초 시도(참고) | `python -m pytest tests/backend/integration/disaster -p no:cacheprovider --tb=short -q --junitxml=reports/junit-first-WO-404.xml` | 모듈이 없어 자동 픽스처가 import 실패 → **168 setup error**(이 JUnit은 다음 실행이 덮어씀) |
| **선실패(저장본)** | 같은 명령(소유자 확인 등록을 `get_file` 호출 시점으로 옮긴 뒤) | **114 실패 · 54 통과 · 0 skip** → `reports/junit-first-WO-404.xml`. 통과 54건은 이미 있던 Core `/code-details` 동작(FR-DISASTER-04·05의 11 케이스 + 거부 케이스)과 "권한 없음 403" 일부 |
| 구현 후 | `python -m pytest tests/backend/integration/disaster -p no:cacheprovider --tb=short --junitxml=reports/junit-it-disaster.xml` | **169 통과 · 0 실패 · 0 skip**(약 19초) |
| 정적 | `ruff check backend` / `mypy app/modules/disaster`(backend에서) | 0 / 0 |
| 회귀(자기 폴더 외) | `pytest tests/qa`(전체) · `tests/backend/unit/core` · `tests/backend/db`(TC-DB-06 포함) | tests/qa 91 통과·2 실패, 나머지 전부 통과. 2 실패는 `test_permission_matrix`의 World.ids 해석기 부재(⑥절; 먼저 `data-sources/{source_id}`, 다음이 이 WO의 `disaster_log_id`) — qa 소유 하네스라 수정하지 않음 |
| 변이 | 가드 하나씩 끄고 폴더 실행(8종) | 8/8 검출 (FW 금액 검사·취소 마감 검사·취소 행 합계·FW 본인 기록·증상 소속·사진 5장 한도·정정 사유·종료<시작) |
| 정리 | `python -m app.db.sweep`(`--drop` 없음) | 고아 0(병렬 WO의 진행 중 스키마 1개는 내 것이 아님을 확인했고 이후 0) |

JUnit에 `password` 문자열 0건. 단일 프로세스 전체 pytest는 하지 않았다(WO-416 몫). 연결 해제는 WO-313 훅·픽스처를 그대로 쓰고 자체 엔진은 세션 픽스처에서 `dispose`한다.

## ④ TC 통과표 (BE 32건, `reports/junit-it-disaster.xml`)
| TC-ID | 파라미터화 건수 | 판정 |
|---|---|---|
| TC-FR-DISASTER-01-01-IT (GET /files, FO·FM·FW) | 3 | PASS |
| 01-02 (PATCH 정상) · 01-03 (PATCH 400) · 01-04 (사유·audit) | 3 · 12 · 1 | PASS |
| 01-05 (POST 정상) · 01-06 (POST 400) | 3 · 15 | PASS |
| 01-07 (취소 정상) · 01-08 (취소 400) · 01-09 (재취소 409) · 01-10 (취소 audit) | 3 · 5 · 1 · 1 | PASS |
| 01-11 (증빙 추가) · 01-12 (증빙 400) · 01-13 (GET /files 거부) | 3 · 9 · 5 | PASS |
| 01-17 (1~5장·진행 중) · 01-18 (FW 금액) · 01-19 (원인·증상 분리) | 2 · 3 · 1 | PASS |
| 02-01 (disaster-loss) · 02-02 (profit-summary) · 02-03 (거부) · 02-07 (손실 요인 연결) | 3 · 1 · 5 · 1 | PASS(02-02·02-07의 `loss_factors` 객체 부분은 WO-407 대기) |
| 04-01·02·03·04·05·09 | 2·7·2·8·7·2 | PASS |
| 05-01·02·03·04·05·09 | 2·7·2·8·7·1 | PASS |

모든 케이스 이름에 TC-ID가 들어 있고 `pytest.mark.trace`에 FR이 있다.

## ⑤ 설계 공백·불일치(가정 포함)
**공백(DDL·ADR 필요 — 총괄 판단 요청)**
1. **`evidence_photo`에 `description` 열이 없다**(DDL 11·14). 명세·케이스 01-12는 `description` 필수로 적었다. 새 열을 임의로 넣지 않고(정지 조건) `description`을 **필수로 검증하고 `audit_log.after_value.description`에만 기록**, 응답에는 돌려주되 GET 상세에는 나오지 않는다. 설명을 조회에 쓰려면 `evidence_photo.description` 열(DDL 초안)과 ADR이 필요하다. 권장: 후속 DDL로 열 추가(WO-408 재고 증빙도 같은 요구).
2. **케이스 본문 예와 명세의 불일치(정정은 qa, 원문 보존)** — 케이스를 코드에 맞춰 고치지 않고 명세를 따랐다.
   - TC-01-05·01-06: 본문 예가 JSON이지만 명세는 `evidence_photos[]` 다중 파일이라 **POST는 multipart**다. JSON 본문은 400(필드 이름이 있는 표준 오류). 케이스 본문 예를 multipart 필드로 정정해야 한다.
   - TC-01-02·01-03: PATCH 본문 예에 `crop_cycle_id`·`evidence_photos`가 있으나 명세는 "crop_cycle_id 제외"라 **알 수 없는 필드는 400**으로 거부한다. 01-03의 "필수 필드를 하나씩 제거"는 부분 수정(PATCH) 의미와 모순이라 형식 위반(400)만 검증하고, 필드 생략은 변경 없음(200)으로 단언했다(W3 HARV-05 정정 선례와 동일 처리 제안).
   - TC-01-18: "무시/403" → **403 `PERMISSION_DENIED`**, `field_errors[estimated_loss_amount].code=money_not_allowed`(ADR-0176 §2, W4 보충 3). 명세의 422(ADR-0056)와 다름 — 후행 ADR 우선.
   - TC-01-13·02-03(PERM): 허용 역할 "-"·거부 역할 "FO, FM, FW, …"로 생성기 문구가 시드와 모순이다. 시드(DDL 18)는 DISASTER_CREATE·VIEW를 FO·FM·FW에 준다. **거부 = SALES_MANAGER·ACCOUNT_MANAGER·CONSULTANT·SYS_ADMIN(구성원)과 타 농가·무소속·미배정 FW**로 구현·검증했다. 케이스 정정 필요.
   - TC-01-17: "POST → POST evidence-photos 1~5장" 흐름은 ADR-0104 §4(등록 시 1장 이상 필수)와 함께 읽어 **POST가 사진 1~5장을 받고, 이후 `evidence-photos`로 합계 5장까지 추가**하는 것으로 구현했다(POST 0장·6장은 400 `evidence_photos`, 6번째 추가는 409 `PHOTO_LIMIT`).
   - TC-02-02·02-07: `loss_factors` 객체는 WO-407 배선(위 ①).
3. **이미 있던 W3 값**: `GET /crop-cycles/{id}/profit-summary`의 `loss_factors`는 현재 빈 리스트(`[]`)다. 객체 전환은 WO-407이 한다(ADR-0180 §2).

**이 WO의 보수적 기본값(자동 승인 정책; 메인이 PENDING_DECISIONS에 올릴 것)**
- A-1 마감 기준일 = `start_date`의 월(+정정으로 옮기는 월) + 작형 시즌 마감, `close_guard`는 상태 검사보다 먼저(ADR-0178 §1). `start_date`가 null인 옛 행은 생성일. 마감 월에서 이미 취소된 로그 취소는 `INVALID_STATE_TRANSITION`이 아니라 `CLOSED_PERIOD`.
- A-2 작형 상태 제한 없음(명세에 없음).
- A-3 `end_date == start_date` 허용, `end_date < start_date`는 422(필드 `end_date`; PATCH는 병합값 기준).
- A-4 PATCH에 `updated_at` 잠금을 **필수로 하지 않고** 선택 `expected_updated_at`(있으면 409 `CONCURRENT_UPDATE`). 이유: 승인·금전 엔드포인트가 아니고 케이스 본문에 잠금 필드가 없다.
- A-5 FW는 **본인이 작성한 기록만** 정정·취소·사진 추가(명세 §0). 취소·정정 대상이 아닌 기록은 403.
- A-6 로그 취소 시 증빙 사진은 유지(기록은 영구 보관, ADR-0019), 그래서 취소 로그 사진도 조회 권한자에게 계속 제공. 개별 사진 취소 엔드포인트는 명세에 없어 만들지 않았다(취소된 사진 행은 `/files`에서 404).
- A-7 코드 참조: 존재하지 않는 id는 400 `invalid_reference`, 존재하나 쓸 수 없음(다른 목록·대분류 자체·사용중지/DEPRECATED·증상이 GROWTH_DAMAGE 아님)은 **422**(명세 0.0.9). 원인은 DISASTER_TYPE의 선택 가능한 상세코드면 되고 WEATHER 소속으로 한정하지 않았다(명세는 "권장"). `field_id`는 작형의 필지가 아니면 422.
- A-8 POST의 `channel`은 선택(기본 MOBILE, DDL 14 기본값), `evidence-photos`의 `channel`은 필수. PC 채널 사진이 POST에 4장 이상이면 409 `PC_PHOTO_LIMIT`.
- A-9 목록 필터 이름은 명세에 없어 `ongoing`·`loss_missing`·`disaster_detail_id`·`date_from`·`date_to`로 정했다(기간은 `[start, end 또는 진행 중]`이 구간과 겹치면 포함). 페이지네이션은 W3 규약(`limit`·`offset`·`total`). FW가 금액 필터(`loss_missing`)를 쓰면 403.
- A-10 사진 멱등(ADR-0177 §1을 Extended 사진 API에 동일 적용, W4 보충 5): 같은 사용자·키·경로·내용 재전송은 새 파일 없이 최초 응답 재생, 같은 키+다른 내용·진행 중 중복 409 `IDEMPOTENCY_CONFLICT`, 실패한 호출은 키를 비움, 키 길이 위반 400. POST /disaster-logs 본문 등록에는 멱등 키를 요구하지 않는다(§0.5.3 대상 아님).
- A-11 오프라인 금지(ADR-0065): `sync` 경로를 만들지 않았다. `POST /work-logs/sync`에 재해 항목을 보내면 항목 단위 `ERROR`(200 + `summary.error=1`)이고 재해 행은 생성되지 않는다 — **W2 sync는 항목 오류를 4xx가 아니라 200+항목 상태로 돌려주므로** WO 문구의 "4xx 거부"는 그대로 성립하지 않아 이 거동을 단언했다. `POST /disaster-logs/sync`·`/batch`는 4xx.
- A-12 FW 금액 키 제거 대상: `estimated_loss_amount`, `total_estimated_loss_amount`, `disaster_estimated_loss_amount`(`rules.MONEY_FIELDS`).

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- 공유 파일 변경 요청: **없음**(동결 파일·`main.py` 미수정, 라우터는 자동 로드).
- **WO-407**: `from app.modules.disaster import disaster_loss_of_cycle`로 `loss_factors`를 채운다(키 대응은 ②). 금액 가시성은 호출 쪽에서 `MONEY_FIELDS`로 처리. Extended 행(재해 로그)이 없으면 W3 동작(빈 리스트) 유지가 ADR-0180 §1 조건이다 — `record_count == 0`일 때를 "행 없음"으로 판단하면 된다. 완료 후 TC-DISASTER-02-02·02-07의 `loss_factors` 단언을 추가해야 한다.
- **WO-408(폐기 증빙)**: `evidence_photo`는 재해와 재고 사건이 **공유**하고 `core.files`는 테이블당 소유자 확인을 하나만 허용한다. 이 모듈이 `evidence_photo`의 확인을 등록하고 `inventory_txn_id` 행은 `register_evidence_target_check("inventory_txn", fn)`으로 위임한다(미등록 시 403, fail closed). WO-408은 `fn(conn, user_id, photo_row) -> bool`을 이 함수로 등록하면 된다. 단 PD-33상 WO-408의 선행에 WO-404가 없으므로 **총괄이 WO-408에 "선행 404 공개 함수 사용" 예외를 허용**해야 한다(대안: `core/files.py`에 테이블당 다중 확인을 허용 — 동결 파일이라 요청).
- **WO-416(qa) — World.ids 해석기 목록**

| 경로 파라미터 | 값 만들기 | 비고 |
|---|---|---|
| `disaster_log_id` | `rf.insert("disaster_log", crop_cycle_id=<작형>, field_id=<작형의 field_id>, disaster_detail_id=<DISASTER_TYPE의 TYPHOON detail_id>, start_date=<날짜>, damaged_area_m2=100, created_by=<호출 역할 사용자 app_user_id>)` | **FW 호출분(PATCH·cancel·evidence-photos)은 로그를 그 FW가 작성(created_by)** 해야 한다(본인 기록 규칙, W2 `own_photo` 방식과 동일). FW는 작형 배정 필요. |
| `crop_cycle_id` | 기존 값 | `/crop-cycles/{id}/disaster-loss`는 기존 해석기로 충분 |
| `file_id` | `rf.insert("evidence_photo", disaster_log_id=<로그>, file_url=<저장소에 쓴 상대 키>)`의 `evidence_photo_id` | `GET /files/{}`는 NO_PERMISSION 목록에 이미 있음 |
| 본문 | `POST /disaster-logs`는 multipart(JSON `{}`는 400, 권한 거부와 구분됨), PATCH `{"damaged_area_m2": 1, "reason": "x"}`, cancel `{"reason": "x"}`, evidence-photos multipart | 허용 역할의 일반 호출이 403·5xx가 아니어야 함 |

- 라우트 린터 R2·R3: 모든 라우트가 `require_permission`/게이트의 `permission_code`를 달고 있다(코드 DISASTER_CREATE·DISASTER_VIEW, DDL 18 시드, 신규 코드 0). `tests/qa/test_permission_matrix.py` 2건은 현재 `GET /data-sources/{source_id}`(WO-410)의 해석기가 없어 먼저 실패한다 — 이 WO의 `disaster_log_id`도 위 표대로 등록해야 통과한다(qa 소유라 수정하지 않았다).
- **케이스 추가 제안**(catalog 추가는 qa): 본 WO가 추가한 테스트 중 TC-ID가 없는 것 — ① 종료일<시작일 422·같은 날 허용 ② 원인·증상 코드 규칙(대분류·타 목록·미존재·DEPRECATED) ③ `field_id`는 작형의 필지 ④ 생성 시 계정·배정·타 농가 403 ⑤ 월·시즌 마감 409(등록·정정·취소·사진, 마감 우선) ⑥ FW 본인 기록만 ⑦ 첫 손실추정액 무사유·변경은 사유 ⑧ `expected_updated_at` 409 ⑨ 합계 5장·PC 3장·POST 시 PC 4장 409 ⑩ 사진 `Idempotency-Key`(재생·409·실패 후 재사용) ⑪ 목록 필터·페이지네이션·FW 금액 필터 403 ⑫ 오프라인 sync 거부 ⑬ 공개 함수 3종 ⑭ 취소 사진 404·취소 로그 사진 조회 ⑮ JSON 본문 400(500 아님).

## ⑦ Evidence
`reports/junit-first-WO-404.xml`(선실패 114/54), `reports/junit-it-disaster.xml`(169 통과). 커밋은 웨이브 종료 시 메인 세션이 한다(이 WO는 커밋·푸시 안 함, 작업 트리 되돌리기 git 0).

## ⑧ 남은 일
- WO-407이 `loss_factors`를 배선한 뒤 FR-DISASTER-02의 02-02·02-07 `loss_factors` 단언 추가(qa 또는 407).
- WO-408이 `register_evidence_target_check`로 재고 증빙 소유자 확인을 등록(위 예외 승인 필요).
- WO-416이 World.ids 해석기(`disaster_log_id` 등)와 케이스 정정(01-02·01-03·01-05·01-06·01-13·01-18·02-03)을 반영.
- DDL 판단: `evidence_photo.description` 열(⑤-1). 승인되면 `evidence.py`가 열에 쓰고 GET 상세에 포함하도록 한 줄 변경.
- 설계 후속(참고): 케이스 TC-01-17의 "POST 후 사진 추가" 문구 정리.
