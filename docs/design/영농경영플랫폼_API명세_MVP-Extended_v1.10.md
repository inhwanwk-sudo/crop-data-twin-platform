# 무안지역 영농경영플랫폼 — API 명세 (MVP-Extended) v1.10

작성기준일: 2026-11-14 (v1.10 개정: ADR-0156 §7 — 재해 기록에 피해증상 `symptom_detail_id` 추가(ADR-0038의 "원인+증상 함께 입력" 구조 보강, DDL 17). Core API 명세 v1.26과 함께 현행화) · 이전: 2026-11-03 (v1.9 개정: ADR-0150 PC 사진 등록 확장 — `observation_photo`·`evidence_photo`에 `upload_channel` 신설(DDL 14), observation_photo 전체 상한 5장 신규 도입, 재해·폐기 PC 채널 업로드 허용·신규 `POST /inventory-txns/{id}/evidence-photos`) · 2026-10-07 (v1.8 개정: 등록부 v0.9 반영, ADR-0103~0107) · 2026-09-29 · 설계 단계 Task 3-B · 범위: **DOM-10~12, DOM-14, DOM-15, DOM-20, DOM-22 (Extended 7개 도메인)** + Extended로 이관된 `FR-SALE-03`(BMD-0018)
기준 문서: Task 1 DDL(`database/ddl/001_create_tables.sql`, 2026-09-29 addendum 12~18 포함), Task 2 Permission 매핑표 v1.5, PRD v1.18, Core API 명세 v1.5.

태그 체계: `[SOURCE]` `[INFERENCE]` `[GAP]` `[CONFLICT]` `[REVIEW_REQUIRED]` `[RECOMMENDATION]`

## 0.0.9 v1.9 대비 변경 사항 (2026-11-14, ADR-0156: FR 문장 대비 설계 공백 보강)

| 변경 | 엔드포인트 | 내용 | 근거 |
|---|---|---|---|
| 정정 | `POST /disaster-logs`, `PATCH /disaster-logs/{id}` | `symptom_detail_id`(선택, `code_detail` — DISASTER_TYPE 중 `GROWTH_DAMAGE` 소속 권장) 추가 → `disaster_log.symptom_detail_id`(DDL 17). `disaster_detail_id`는 원인(기상재해 상세)이고 `symptom_detail_id`는 피해증상이다(예: 원인 TYPHOON + 증상 LODGING). 소속이 `GROWTH_DAMAGE`가 아닌 코드는 `422` | ADR-0038, ADR-0156 §7, FR-DISASTER-01 |
| 정정 | `GET /disaster-logs`, `GET /disaster-logs/{id}` | 응답에 `symptom_detail_id`(및 명칭) 포함. 기존 행은 null | ADR-0156 §7 |
| 정정 | §9 기준정보 코드 관리 | 병해충 상세코드 `ETC`가 병해·해충에 2개라 유일 제약과 충돌 → `ETC_DISEASE`·`ETC_PEST`로 코드 문자열 구분(명칭은 그대로). 시드는 DDL 18 | ADR-0048, ADR-0156 §8 |


## 0.0.8 v1.8 대비 변경 사항 (2026-11-03, ADR-0150: PC 사진 등록 확장 + PhotoReviewModal)

| 변경 | 엔드포인트 | 내용 | 근거 |
|---|---|---|---|
| 정정 | `POST /growth-observations/{id}/photos` | `channel`(`MOBILE`\|`PC`, 필수) 추가 → `observation_photo.upload_channel`(DDL 14). 업무(growth_observation_id)당 전체 최대 5장(신규 상한, 기존엔 없었음), PC 채널 3장 이상이면 `409` | ADR-0150 |
| 정정 | `POST /pest-logs/{id}/photos` | 위와 동일(`observation_photo`, pest_log_id 기준) | ADR-0150 |
| 정정 | `GET /growth-observations/{id}` | 응답 `observation_photo.*`에 `upload_channel` 포함 | ADR-0150 |
| 정정 | `GET /pest-logs/{id}` | 응답 사진 목록에 `upload_channel` 포함 | ADR-0150 |
| 정정 | `POST /disaster-logs/{id}/evidence-photos` | `channel`(`MOBILE`\|`PC`, 필수) 추가 → `evidence_photo.upload_channel`(DDL 14). 전체 5장 상한(기존)은 그대로, PC 채널 3장 이상이면 `409` | ADR-0150 |
| 정정 | `GET /disaster-logs/{id}` | 응답에 `evidence_photo.*`(DDL 11 이후 분리된 테이블, 이 GET 응답 설명이 그동안 갱신되지 않았던 공백) 포함 | ADR-0150 |
| 신규 | `POST /inventory-txns/{id}/evidence-photos` | 폐기(DISPOSAL) 증빙사진 추가. `channel`(`MOBILE`\|`PC`, 필수) → `evidence_photo`(inventory_txn_id, upload_channel). 전체 최대 5장, PC 채널 최대 3장 | ADR-0150. 기존엔 `POST /storage-lots/{id}/disposals` 최초 등록 시에만 첨부 가능했고 추가 경로가 없었다 — `/inventory-txns/{id}/approve`·`reject`와 같은 경로 규칙을 따른다 |
| 정정 | `GET /storage-lots/{id}/transactions` | 응답 `inventory_txn.*`에 각 행의 `evidence_photo.*`(upload_channel 포함) 임베드 — DDL 11로 `evidence_photo_url` 컬럼이 분리된 뒤 이 응답 설명이 갱신되지 않았던 공백 | ADR-0150 |

> SCR-GROW-01·SCR-PEST-01·SCR-DISASTER-01·SCR-STORE-03의 사진 필드가 PhotoReviewModal(CMP-CPX-009, Core 명세 ADR-0150과 동일 패턴)로 전환된다.

## 0.0.7 v1.7 대비 변경 사항 (2026-10-07, 등록부 v0.9 반영 — 묶음 G·H 승인분, ADR-0103~0107)

> 설계 문서 일괄 반영 ②단계. 이 절이 v1.8의 변경 기준이다.

### A. 생육·병해충 (FR-GROW, FR-PEST, ADR-0103)
| 변경 | 엔드포인트 | 내용 | 근거 |
|---|---|---|---|
| 신규 | `GET /growth-stages` | 생육단계 코드 목록(분얼기, 유수형성기, 출수기, 등숙기). 단계별 필수 항목(ADR-0078)과 연결 | GG-01 |
| 정정 | `POST /growth-observations` | 측정 방법(표본 수, 평균 기준)을 `extra_data.measure_method`로 기록 | GG-02 |
| 정정 | `POST /pest-logs/{id}/ai-advice` | **외부 전송 허용 항목만** 보낸다: 작물, 생육단계, 병해충 코드, 발생정도, 발생 월, 피해면적 구간. 필지 식별자·좌표·재무·사용자 정보·조치내용·사진은 보내지 않는다. 요청 번호로 연결 | GG-07, ADR-0103 |
| 정정 | `PATCH /ai-responses/{id}/review` | 요청자 본인 검토는 `403`. REVIEWED 전환은 `source_ref` 필수 | GG-11, GG-12, ADR-0103 |
| 신규 | `GET /ai-responses/{id}/review-history` | 검토 변경 이력(이전·새 상태, 검토자, 사유, 시각) | GG-14 |
| 정정 | `PATCH /ai-responses/{id}/review` | 상태 전이: DRAFT·OFFICIAL_SOURCE_REQUIRED·LOCAL_CENTER_REVIEW_REQUIRED → REVIEWED 가능. REVIEWED에서 그 밖의 상태로 바꾸는 것은 사유와 함께 허용(이력 기록) | GG-13 |

### B. 재해 (FR-DISASTER-01, ADR-0104)
| 변경 | 엔드포인트 | 내용 | 근거 |
|---|---|---|---|
| 정정 | `POST /disaster-logs` | `end_date` **선택**(비우면 진행 중). 입력 시 `start_date` 이후(위반 `422`). `damaged_area_m2` **필수**. 증빙은 1~5장 다중 파일(`evidence_photos[]`) | GG-15, GG-16, ADR-0104 |
| 정정 | `PATCH /disaster-logs/{id}` | 진행 중 재해에 `end_date` 입력(종료). 사유 필수 | ADR-0104 결정 2 |
| 신규 | `POST /disaster-logs/{id}/evidence-photos` | 증빙사진 추가(합계 최대 5장, 6번째 `409`) | ADR-0104, ADR-0106 |
| 정정 | `GET /crop-cycles/{id}/disaster-loss` | 재해유형별 합계 배열 포함 | GG-18 |
| 정정 | `GET /disaster-logs` | 필터: 진행 중(`end_date` 없음), 손실액 미입력, 재해유형, 기간 | GG-17 |

### C. 품질 (FR-QUAL, ADR-0105)
| 변경 | 엔드포인트 | 내용 | 근거 |
|---|---|---|---|
| 정정 | `POST /quality-tests` | `inspection_org`(검사 기관), `certificate_no`(성적서 번호) 선택 필드 추가 | HG-02 |
| 신규 | `GET /quality-grade-changes?status=PENDING` | 승인 대기 등급 변경 목록(요청자, 검사, 등급 구분, 새 등급) | HG-05 |
| 정정 | `POST /quality-grade-changes/{history_id}/approve` | 승인해도 **기존 판매 건의 단가는 바뀌지 않음**(신규 판매부터 적용). 응답에 `affects_existing_sales: false` | HG-06, ADR-0105 |
| 정정 | `GET /crop-cycles/{id}/quality-rates` | 상품화율 기준은 수확 기록 원물(KPI), 검사 상품률은 `sample_rates` 참고값 | HG-03 |

### D. 저장·폐기 (FR-STORE, ADR-0106)
| 변경 | 엔드포인트 | 내용 | 근거 |
|---|---|---|---|
| 정정 | `POST /storage-lots` | `crop_cycle_id` 필수. `lot_code`는 미입력 시 서버 자동 부여, `location` 선택 | HG-07, HG-08 |
| 정정 | `POST /storage-lots/{id}/transfers` | `reason` 필수 | HG-11 |
| 정정 | `POST /storage-lots/{id}/disposals` | 증빙 `evidence_photos[]` **1~5장**(1장 기준 폐지, ADR-0106). 승인 전 재고 미차감 | HG-12, ADR-0106 |
| 신규 | `GET /approvals/pending?type=STORAGE_DISPOSAL` | 승인 대기 폐기 목록 | HG-13 |
| 정정 | `POST /inventory-txns/{id}/approve` | 잔량 부족 `409` 응답에 부족 수량 포함(화면 안내용) | HG-14 |

### E. 시장위험 (FR-RISK-01, ADR-0107)
| 변경 | 엔드포인트 | 내용 | 근거 |
|---|---|---|---|
| 신규 | `GET /crops/{id}/unit-cost` | 작물 단위 내부원가 = Σ(작형별 총비용) ÷ Σ(작형별 상품 수량). 상품 수량 0인 작형은 제외하고 `excluded_cycle_count` 표시 | HG-15, ADR-0107 |
| 정정 | `POST /market-risks` | `price_source_id` **필수**(출처 없는 시장가 저장 불가) | HG-17 |
| 정정 | `GET /market-risks` | 필터 `crop_id`, `risk_level` 명시 | HG-18 |
| 정정 | 알림 수신 규칙 | 시장위험 HIGH 알림 수신 대상에 **FARM_OWNER** 추가(SALES_MANAGER, FARM_MANAGER와 함께) | HG-19 |

### F. 판매·손익 연계 (Extended 영향)
- 판매 채널 코드(ADR-0100)와 정산 서버 계산(Core v1.17 §F)은 Core 명세를 따른다.
- 손실 요인 합계(`loss_factors`)는 저장 손실과 재해 손실을 합산하며, 순이익에서 다시 차감하지 않는다(ADR-0055 유지).

## 0.0.6 v1.6 대비 변경 사항 (2026-10-05, Phase 3 설계 결정 반영)
- **생육 조사 신규 필드**(ADR-0078, §1): `heading_rate_pct`(출수율 0~100), `ripening_status`(`MILKY`·`DOUGH`·`RIPE`, 제안 값), `lodging_yn`(도복여부). DDL 7 적용 완료.
- **생육 단계별 필수 항목**(ADR-0078): 분얼기 `tiller_count`, 유수형성기 `plant_height_cm`·`leaf_color`, 출수기 `heading_date`·`heading_rate_pct`, 등숙기 `ripening_status`·`lodging_yn`. 필수 항목이 없으면 `422`(필드 오류). 활착기·이앙기·수확기 등은 필수 측정이 없으며, 측정값 최소 1개(ADR-0056)는 그대로 적용한다. 출수율 범위 밖은 `422`.
- 판매 로트 추천 조회(§6)는 FR-SALE-08(ADR-0068)로 연결을 명시했다. 확정 시에만 재고가 차감된다.
- DDL 7 적용 완료(2026-10-05). 생육 신규 열은 모두 NULL 허용이다.

## 0.0.5 v1.5 대비 변경 사항 (2026-10-05, 단계 E E5a: 갭 G11)
- G11: `PATCH /ai-responses/{response_id}/review`에 `source_ref`(기관명·자료명·확인일) 추가. `review_status=REVIEWED`일 때 필수. 저장 위치는 `ai_response_log.referenced_entities`의 `review_source`(JSONB, DDL 변경 없음).
- 공식 근거 없이 농약·비료 수치를 확정 표시하지 않는다(FR-PEST-03, BMD-0014). 근거가 없으면 400 `VALIDATION_FAILED`.

## 0.0.4 v1.4 대비 변경 사항 (2026-10-05, ADR-0068 판매 FIFO 추천)
- 판매 로트 추천 조회 `GET /sales-logs/allocation-suggestion?crop_cycle_id=&sold_qty=`를 추가한다(읽기 전용, 상태 변경 없음, 재고 차감 없음).
- 추천 기준: 입고일 오래된 순, 같은 입고일이면 로트 식별자 순. 잔량 0 이하 로트와 폐기 승인 대기 로트는 제외.
- DDL 변경 없음.

## 0.0.3 v1.3 대비 변경 사항 (2026-10-04, 단계 D)
- 오프라인 범위: 생육·병해충·재해·폐기 입력은 온라인 전용이다(ADR-0065). 동기화 대상은 작업일지뿐이다.
- 공통 규칙: Core API 명세 v1.7 §0.5(경로 접두사, 표준 오류, Idempotency-Key, updated_at)를 그대로 따른다.
- 엔드포인트 변경은 없다.

## 0.0.2 v1.2 대비 변경 사항 (2026-09-30, ADR-0057)

- 행 단위 취소(D) 엔드포인트 6개 추가(생육·병해충·재해·품질검사·저장로트·시장위험) — Core 명세 §16 DDL 3(2026-09-30 반영 완료)에 의존. **[v1.3]**로 표시.
- 품질등급 변경: 요청자 본인 승인 금지(`403`, ADR-0056 보강).
- 취소 공통 규칙은 Core 명세 §0 "취소(D) 공통 규칙"을 상속한다.

## 0.0.1 v1.1 대비 변경 사항 (2026-09-29, Task 4-B 화면 목록 검토 반영)

- §3 재해: 손실추정액(`estimated_loss_amount`) 입력 주체를 FARM_OWNER·FARM_MANAGER로 한정(ADR-0056 보강, PRD v1.17 FR-DISASTER-01). FIELD_WORKER가 금액을 보내면 `422`. 처음 입력은 사유 없이, 이미 있는 금액의 변경은 정정(사유 필수). 바뀐 행은 **[v1.2]**로 표시한다.
- §8 시장위험: 단건 조회 `GET /market-risks/{id}` 추가(알림에서 상세로 이동, SCR-RISK-M-01).

## 0.0 v1.0 대비 변경 사항 (2026-09-29, 권장안 승인 반영)

v1.0 §11의 발견 사항 16건을 아래 결정으로 해소했다. 새 엔드포인트와 바뀐 행은 **[v1.1]**로 표시한다.

| 결정 | 해소한 v1.0 항목 | 반영 |
|---|---|---|
| ADR-0054 확장(Extended 기록 정정, 로트 판매 출고·정정·취소) | 1, 14 | 정정 엔드포인트 추가(각 절), §6 로트 판매 규칙 |
| ADR-0055(손실 요인 표시, 판매 모델 공존, 품질등급별 판매단가, 상품화율 기준 출처) | 7, 9, 12, 13 | §4, §5, §6, §8.1 |
| ADR-0056(필수값, 발생정도, 사진, AI 조언 검토 권한, 완전미율, 등급변경 승인, 재고 이동, 폐기 승인, 위험등급, 외부데이터 추적) | 2, 3, 4, 5, 6, 8, 10, 11, 15, 16 | 각 절 |
| DDL addendum 12~18 | 2, 6, 8, 9, 10, 11, 15 | 실 PostgreSQL 반영·검증 완료(2026-09-29) |
| Permission 매핑표 v1.5 | 5, 11 | `PEST_DISEASE_APPROVE` 신설, `STORAGE_APPROVE` 역할 확정 |
| PRD v1.16 | 3, 4, 11 | FR-GROW-03·FR-PEST-01·FR-STORE-04 문구 보강 |

## 0. 공통 규칙

- **Core 명세 v1.4 §0의 공통 규칙을 그대로 상속한다**: 인증, 인가 순서(역할 ∩ 계정범위 ∩ Data Scope ∩ 업무상태, ADR-0031), 마감 잠금 `409`(ADR-0043), 업무 기록 DELETE 없음(ADR-0019), 경고 응답 형식(`warnings[]`).
- **정정 공통 규칙(ADR-0054 확장, FR-AUTH-25)** **[v1.1]**: Extended 기록의 PATCH는 모두 `reason`(필수)을 받고, 서버가 `audit_log`(before/after JSONB)를 기록한다. 마감된 기간이면 `409`. FIELD_WORKER는 본인이 작성한(`created_by`=본인) 기록만 고칠 수 있다.
- **Wave 활성화**(BMD-0018): 이 문서의 엔드포인트는 Core 구현·검증 이후 활성화한다. `[RECOMMENDATION]` 활성화 전에는 서버 기능 플래그로 `404`를 반환한다(ADR-0019 "백엔드 재검증").
- **사진·증빙 파일**: Core `POST /work-logs/{id}/photos`와 같은 방식(multipart 업로드 후 서버가 URL 저장). `[INFERENCE]` 파일 저장소 방식은 구현 단계에서 정한다.
- **민감정보 마스킹**(FR-AUTH-04): 금액 필드(`estimated_loss_amount`, `market_price`, `internal_cost_per_kg`, `target_price`, 손실 금액)는 FIELD_WORKER 응답에서 제외한다.

---

### 0.5 단계 D 적용 규칙 (ADR-0058, ADR-0065)
- 경로 접두사 `/api/v1`, 표준 오류 응답, Idempotency-Key와 updated_at 규칙은 Core API 명세 v1.7 §0.5를 따른다. Extended 승인 API(`POST /quality-grade-changes/{history_id}/approve`, `POST /inventory-txns/{id}/approve`)는 Core §0.5.3 목록에 포함한다.
- 오프라인: 생육조사, 병해충, 재해, 폐기 등록은 온라인 전용이다. 연결이 없으면 클라이언트는 저장을 막고 입력을 유지한다. 서버는 `sync`로 이 엔드포인트들을 받지 않는다(ADR-0065).

## 1. DOM-10 생육조사 관리 (GROWTH)

| Method | Path | FR-ID | Permission | 요청/응답 필드 | 비고 |
|---|---|---|---|---|---|
| POST | `/growth-observations` | FR-GROW-01/03, FR-GROW-04 | GROWTH_CREATE | crop_cycle_id, work_log_id?, growth_stage_detail_id, observed_date, plant_height_cm?, tiller_count?, leaf_color?, heading_date?, heading_rate_pct?, ripening_status?, lodging_yn?, extra_data? → `growth_observation` | **[v1.7]** 단계별 필수 항목과 범위 검증은 아래 표(ADR-0078)를 따른다. 측정값 최소 1개(ADR-0056)는 그대로 적용. | **[v1.7]** 단계별 필수 항목과 범위 검증은 아래 표(ADR-0078)를 따른다.
| PATCH | `/growth-observations/{id}` **[v1.1]** | FR-AUTH-25 | GROWTH_CREATE | 위 측정 필드 + reason(필수) → `growth_observation` + `audit_log` | ADR-0054 확장 패턴 B. 수정 후에도 필수값 규칙 유지 |
| POST | `/growth-observations/{id}/cancel` **[v1.3]** | FR-GROW-01, FR-AUTH-25 | GROWTH_CREATE | reason(필수) → cancelled_at·cancelled_by·cancel_reason + `audit_log` | DDL 3(Core 명세 §16) 반영 완료.  |
| POST | `/growth-observations/{id}/photos` | FR-GROW-01 | GROWTH_CREATE | file, description, channel(`MOBILE`\|`PC`, **[v1.9]** 필수) → `observation_photo`(growth_observation_id, upload_channel) | **[v1.1]** 해소 — ADR-0056 신설 테이블. **[v1.9]** 업무당 전체 최대 5장(신규 상한, ADR-0150), PC 채널 3장 이상이면 `409` |
| GET | `/growth-observations?crop_cycle_id=&from=&to=` | FR-GROW-02 | GROWTH_VIEW | → `growth_observation.*` + 사진 목록 | 날짜순 시계열 |
| GET | `/growth-observations/{id}` | — | GROWTH_VIEW | → `growth_observation.*` + `observation_photo.*`(upload_channel 포함, **[v1.9]**) | |
| GET | `/crop-cycles/{id}/growth-summary` | FR-GROW-02 | GROWTH_VIEW | ← `growth_observation` 시계열 + `harvest_log` 합계 + `quality_test` 요약 | `[INFERENCE]` "수확·품질 예측에 참고자료로 연결"을 같은 작형의 생육·수확·품질 데이터를 나란히 보여주는 조회로 해석. 예측 계산은 PRD 범위 밖 |

**[v1.7] 생육 단계별 필수 조사 항목 (ADR-0078, 제안안, 공식 기준서 검증 전 MVP 기준)**

| 생육단계(ADR-0028 코드) | 필수 측정 | 범위·비고 |
|---|---|---|
| 분얼기·최고분얼기 | `tiller_count` | 0 이상 |
| 유수형성기 | `plant_height_cm`, `leaf_color` | 초장 0 이상 |
| 출수기 | `heading_date`, `heading_rate_pct` | 출수율 0~100 |
| 등숙기 | `ripening_status`, `lodging_yn` | `ripening_status` ∈ {MILKY, DOUGH, RIPE} |
| 활착기·이앙기·수확기·종자육묘기·본답준비기·작형계획기 | 필수 없음 | 측정값 최소 1개(ADR-0056)만 적용 |

- 위반 시 `422 VALIDATION_FAILED`와 `field_errors`(해당 필드, 코드 `REQUIRED_BY_STAGE` 또는 `OUT_OF_RANGE`)를 돌려준다.
- 재검토 조건: 농촌진흥청 표준 조사 기준서를 확인하면 이 표를 검증하고 ADR-0078을 개정한다.

- `[INFERENCE]` `growth_stage_detail_id`의 code_category는 `GROWTH_STAGE`로 가정(DDL 주석에 명시 없음).
- `[RECOMMENDATION]` `leaf_color`는 자유텍스트다. 현장 입력 편의를 위해 선택형이 필요하면 코드 정의가 필요하다(구현 전 현장 확인).
- 레거시 테이블 `growth_stage`, `growth_stage_photo`, `sensor_device`, `sensor_data`, `weather_data`는 대응 FR이 없어 엔드포인트를 만들지 않는다 `[SOURCE]`.

---

## 2. DOM-11 병해충 관리 (PEST_DISEASE)

| Method | Path | FR-ID | Permission | 요청/응답 필드 | 비고 |
|---|---|---|---|---|---|
| POST | `/pest-logs` | FR-PEST-01 | PEST_DISEASE_CREATE | crop_cycle_id, field_id?, work_log_id?, pest_detail_id, occurred_date, severity_level, damaged_area_m2, action_taken → `pest_disease_log` | **[v1.1]** severity_level ∈ LOW/MEDIUM/HIGH(ADR-0056, DB CHECK). field_id 생략 시 crop_cycle.field_id로 채움 `[INFERENCE]` |
| PATCH | `/pest-logs/{id}` **[v1.1]** | FR-AUTH-25 | PEST_DISEASE_CREATE | 위 필드(crop_cycle_id 제외) + reason(필수) → `pest_disease_log` + `audit_log` | ADR-0054 확장 패턴 B |
| POST | `/pest-logs/{id}/cancel` **[v1.3]** | FR-PEST-01, FR-AUTH-25 | PEST_DISEASE_CREATE | reason(필수) → cancelled_at·cancelled_by·cancel_reason + `audit_log` | DDL 3(Core 명세 §16) 반영 완료. 연결된 AI 조언은 유지(참조 이력) |
| POST | `/pest-logs/{id}/photos` | FR-PEST-01 | PEST_DISEASE_CREATE | file, description, channel(`MOBILE`\|`PC`, **[v1.9]** 필수) → `observation_photo`(pest_log_id, upload_channel) | **[v1.1]** 해소 — ADR-0056. **[v1.9]** 업무당 전체 최대 5장(신규 상한, ADR-0150), PC 채널 3장 이상이면 `409` |
| GET | `/pest-logs?crop_cycle_id=&pest_detail_id=` | — | PEST_DISEASE_VIEW | → `pest_disease_log.*` | |
| GET | `/pest-logs/{id}` | — | PEST_DISEASE_VIEW | → `pest_disease_log.*` + 사진(`observation_photo.*`, upload_channel 포함, **[v1.9]**) + 연결된 AI 조언 요약 | |
| POST | `/pest-logs/{id}/ai-advice` | FR-PEST-02 | PEST_DISEASE_CREATE | → `ai_response_log`(feature_code='PEST_ADVICE', crop_cycle_id, prompt_text, response_text, confidence_level, review_status='DRAFT', referenced_entities) 생성 후 `pest_disease_log.ai_response_id` 연결 | BMD-0014 참고용. `[INFERENCE]` 조언 **생성**은 기록을 쓰는 행위라 CREATE(조회는 VIEW) |
| GET | `/ai-responses/{response_id}` | FR-PEST-02/03 | PEST_DISEASE_VIEW | → response_text, confidence_level, review_status, status_tags | FR-PEST-03: review_status가 `REVIEWED`가 아니면 농약·비료 수치에 `is_confirmed_value=false`를 붙이고 화면은 확정값으로 표시하지 않는다 |
| PATCH | `/ai-responses/{response_id}/review` | FR-PEST-03 | **PEST_DISEASE_APPROVE** **[v1.1]** | review_status(OFFICIAL_SOURCE_REQUIRED/LOCAL_CENTER_REVIEW_REQUIRED/REVIEWED) + reason → `ai_response_log` + `audit_log` | 해소 — ADR-0056: FARM_OWNER·FARM_MANAGER(CONSULTANT 제외) **[v1.6]** G11: `source_ref`(기관명·자료명·확인일)는 REVIEWED 전환 시 필수 — `referenced_entities.review_source`에 저장. |
| POST | `/ai-responses/{response_id}/feedback` | — | (본인 인증만) | rating, comment → `ai_feedback` | `[INFERENCE]` 대응 FR 없음. `ai_feedback.response_id`는 FK가 없어 서버가 존재를 검증 |

---

## 3. DOM-12 재해·기상 리스크 관리 (DISASTER)

| Method | Path | FR-ID | Permission | 요청/응답 필드 | 비고 |
|---|---|---|---|---|---|
| POST | `/disaster-logs` | FR-DISASTER-01 | DISASTER_CREATE | crop_cycle_id, field_id?, disaster_detail_id, symptom_detail_id?, start_date, end_date?, damaged_area_m2, estimated_loss_amount?, evidence_photos[](1~5장) → `disaster_log` + `evidence_photo`(DDL 11) | end_date 선택(비우면 진행 중), 입력 시 start_date 이후(위반 422, ADR-0104). **[v1.2]** estimated_loss_amount는 FARM_OWNER·FARM_MANAGER만 보낼 수 있고 FIELD_WORKER가 보내면 `422`(ADR-0056). **[v1.9]** 이 본문 행이 그동안 ADR-0104(단일 사진→1~5장 전환, GG-15/16) 반영 전 상태로 남아 있던 걸 지금 정정한다 | **[v1.10]** `symptom_detail_id`(피해증상, 선택)는 `GROWTH_DAMAGE` 소속 코드만 허용(아니면 `422`). 원인은 `disaster_detail_id`, 증상은 `symptom_detail_id`로 분리(ADR-0038).
| PATCH | `/disaster-logs/{id}` **[v1.1]** | FR-DISASTER-01, FR-AUTH-25 | DISASTER_CREATE | 위 필드(crop_cycle_id 제외) + reason → `disaster_log` + `audit_log` | ADR-0054 확장 패턴 B. **[v1.2]** 관리자가 손실추정액을 처음 입력(값 없음→값)할 때는 reason 없이 가능, 그 외 변경은 reason 필수. FIELD_WORKER는 금액 필드를 보낼 수 없음 | **[v1.10]** `symptom_detail_id`도 수정 대상.
| POST | `/disaster-logs/{id}/cancel` **[v1.3]** | FR-DISASTER-01, FR-AUTH-25 | DISASTER_CREATE | reason(필수) → cancelled_at·cancelled_by·cancel_reason + `audit_log` | DDL 3(Core 명세 §16) 반영 완료. 손실 요인(ADR-0055) 합계에서 제외 |
| POST | `/disaster-logs/{id}/evidence-photos` **[v1.8]** | FR-DISASTER-01 | DISASTER_CREATE | file, description, channel(`MOBILE`\|`PC`, **[v1.9]** 필수) → `evidence_photo`(disaster_log_id, upload_channel) | ADR-0104·ADR-0106. 합계 최대 5장, 6번째 `409`. **[v1.9]** PC 채널 3장 이상이면 `409`(ADR-0150). 이 행이 그동안 변경 이력(§0.0.7)에만 있고 본문 표에 없었던 걸 지금 반영한다 |
| GET | `/disaster-logs?crop_cycle_id=` | — | DISASTER_VIEW | → `disaster_log.*` | estimated_loss_amount는 FIELD_WORKER 제외 |
| GET | `/disaster-logs/{id}` | — | DISASTER_VIEW | → `disaster_log.*` + `evidence_photo.*`(upload_channel 포함) | **[v1.9]** 응답에 증빙사진 목록이 빠져 있던 걸 정정(DDL 11로 `evidence_photo_url` 컬럼이 분리된 뒤 이 설명이 갱신되지 않았었다) |
| GET | `/crop-cycles/{id}/disaster-loss` | FR-DISASTER-02 | DISASTER_VIEW | ← Σ`estimated_loss_amount`, 재해유형별 합계, `is_estimate=true` | **[v1.1]** 해소 — ADR-0055: 손익에는 순이익 차감이 아니라 "손실 요인"으로 표시(§8.1) |

- FR-DISASTER-03(보험·보조사업 증빙 출력)은 POST-MVP라 제외.

---

## 4. DOM-14 품질 관리 (QUALITY)

| Method | Path | FR-ID | Permission | 요청/응답 필드 | 비고 |
|---|---|---|---|---|---|
| POST | `/quality-tests` | FR-QUAL-01/02 | QUALITY_CREATE | harvest_log_id, crop_cycle_id, test_date, official_grade_detail_id?, buyer_grade_detail_id?, moisture_percent, defect_rate, marketable_rate, **whole_grain_rate** → `quality_test`(graded_by=현재사용자) | **[v1.1]** 완전미율 해소(ADR-0056). crop_cycle_id가 harvest_log의 작형과 다르면 `422`. defect_rate·marketable_rate는 "검사 표본 기준" 값(ADR-0055) |
| PATCH | `/quality-tests/{id}` **[v1.1]** | FR-AUTH-25 | QUALITY_CREATE | test_date, moisture_percent, defect_rate, marketable_rate, whole_grain_rate + reason(필수) → `quality_test` + `audit_log` | 측정값만. 등급 필드가 오면 `422` — 등급은 아래 변경요청으로만(ADR-0054 확장) |
| POST | `/quality-tests/{id}/cancel` **[v1.3]** | FR-QUAL-01, FR-AUTH-25 | QUALITY_CREATE | reason(필수) → cancelled_at·cancelled_by·cancel_reason + `audit_log` | DDL 3(Core 명세 §16) 반영 완료. 대기 중 등급 변경 요청이 있으면 `409` |
| GET | `/quality-tests?crop_cycle_id=&harvest_log_id=` | — | QUALITY_VIEW | → `quality_test.*` | |
| GET | `/quality-tests/{id}` | — | QUALITY_VIEW | → `quality_test.*` | |
| GET | `/crop-cycles/{id}/quality-rates` | FR-QUAL-03 | QUALITY_VIEW | 상품화율 = Σmarketable_qty ÷ Σraw_harvest_qty, 불량률 = Σnon_marketable_qty ÷ Σraw_harvest_qty ← `harvest_log` | **[v1.1]** 해소 — ADR-0055: KPI 기준 출처는 `harvest_log`, 분모는 원물. 응답에 품질검사 표본 기준값을 별도 필드(`sample_rates`)로 참고 표시 |
| POST | `/quality-tests/{id}/grade-changes` | FR-QUAL-04 | QUALITY_CREATE | grade_type(OFFICIAL/BUYER), new_grade_detail_id, reason(필수) → `quality_test_history`(grade_type, previous_grade_detail_id, new_grade_detail_id, previous_grade_code, new_grade_code, reason, approval_status='PENDING', changed_by) | **[v1.1]** 해소 — ADR-0056. 같은 검사·같은 grade_type에 PENDING 요청이 이미 있으면 `409`. 코드 텍스트 컬럼은 서버가 detail에서 채움 |
| GET | `/quality-grade-changes?status=PENDING` **[v1.8]** | FR-QUAL-04 | QUALITY_APPROVE 또는 QUALITY_VIEW | → 승인 대기 등급 변경 목록(요청자, 검사, 등급 구분, 새 등급) | HG-05 |
| POST | `/quality-grade-changes/{history_id}/approve` | FR-QUAL-04 | QUALITY_APPROVE | → history.approval_status='APPROVED', approved_by, approved_at + `quality_test`의 해당 등급 갱신 | **[v1.1]** PENDING일 때만, 아니면 `409` **[v1.3]** 요청자(changed_by)와 승인자가 같으면 `403`(ADR-0056 보강) |
| POST | `/quality-grade-changes/{history_id}/reject` **[v1.1]** | FR-QUAL-04 | QUALITY_APPROVE | reason → history.approval_status='REJECTED', approved_by, approved_at | quality_test 등급은 그대로 |
| GET | `/quality-tests/{id}/history` | FR-QUAL-04 | QUALITY_VIEW | → `quality_test_history.*` | |

- FR-QUAL-05/06(등급 대분류·4단계 코드)은 기준정보 코드 관리로 처리 → §9.

---

## 5. DOM-15 저장·재고 관리 (STORAGE)

재고 잔량 = Σ`inventory_txn.txn_qty`(저장 컬럼 아님, ADR-0003). 부호: INBOUND +, OUTBOUND·LOSS·DISPOSAL −, ADJUSTMENT ±, TRANSFER는 출발 − / 도착 +. **DISPOSAL은 `approval_status='APPROVED'`인 행만 잔량에 반영한다**(ADR-0056) **[v1.1]**.

| Method | Path | FR-ID | Permission | 요청/응답 필드 | 비고 |
|---|---|---|---|---|---|
| POST | `/storage-lots` | FR-STORE-01 | STORAGE_CREATE | crop_cycle_id, lot_code, location, initial_qty, unit, stored_at → `storage_lot` + `inventory_txn`(INBOUND, txn_qty=initial_qty) 자동 생성 | **[v1.1]** 입고 한도 = Σmarketable_qty − Core 방식으로 판매된 수량(취소 제외) − 기존 로트 입고량. 넘으면 `409`(ADR-0055). 이 작형의 신규 판매는 이후 로트 배분 필수(§6) |
| PATCH | `/storage-lots/{id}` **[v1.1]** | FR-AUTH-25 | STORAGE_CREATE | lot_code, location + reason(필수) → `storage_lot` + `audit_log` | 수량(initial_qty)은 수정 불가 — 잔량 정정은 ADJUSTMENT로만(ADR-0054 확장) |
| POST | `/storage-lots/{id}/cancel` **[v1.3]** | FR-STORE-01, FR-AUTH-25 | STORAGE_CREATE | reason(필수) → cancelled_at·cancelled_by·cancel_reason + `audit_log` | DDL 3(Core 명세 §16) 반영 완료. INBOUND 외 재고 사건이나 판매 배분이 있으면 `409`. 취소된 로트는 잔량·입고 한도 계산에서 제외 |
| GET | `/storage-lots?crop_cycle_id=` | FR-STORE-02 | STORAGE_VIEW | → `storage_lot.*` + 잔량 + 승인대기 폐기량(별도 표시) | |
| GET | `/storage-lots/{id}/transactions` | FR-STORE-02 | STORAGE_VIEW | → `inventory_txn.*` + 행별 `evidence_photo.*`(DISPOSAL만, upload_channel 포함) | **[v1.9]** DDL 11로 `evidence_photo_url` 컬럼이 분리된 뒤 이 응답 설명이 갱신되지 않았던 걸 정정 |
| POST | `/storage-lots/{id}/transactions` | FR-STORE-02 | STORAGE_CREATE | txn_type(INBOUND/LOSS/ADJUSTMENT), txn_qty, txn_date, reason → `inventory_txn` | 잔량이 음수가 되면 `409`. OUTBOUND는 판매 배분(§6), DISPOSAL·TRANSFER는 아래 전용 엔드포인트에서만. `inventory_txn`은 불변 — 잘못 기록한 사건은 ADJUSTMENT(사유 필수)로 상쇄(ADR-0054 확장) |
| POST | `/storage-lots/{id}/transfers` **[v1.1]** | FR-STORE-02 | STORAGE_CREATE | target_storage_lot_id, txn_qty, txn_date, reason → `inventory_txn` 2행: 출발(TRANSFER, −qty, counterpart=도착 로트) + 도착(TRANSFER, +qty, counterpart=출발 로트) | 해소 — ADR-0056. 한 트랜잭션. 두 로트가 같은 작형이 아니면 `422` `[INFERENCE]` |
| POST | `/storage-lots/{id}/disposals` | FR-STORE-04 | STORAGE_CREATE | txn_qty, txn_date, reason(필수), evidence_photos[](1~5장, 필수) → `inventory_txn`(DISPOSAL, approval_status='PENDING') + `evidence_photo`(DDL 11) | ADR-0014 증빙. 승인 전에는 잔량에서 빼지 않음. **[v1.9]** 1장 기준(evidence_photo_url)이던 이 행을 ADR-0106의 1~5장 다중 전환에 맞춰 정정(그동안 변경 이력에만 반영돼 있었다) |
| POST | `/inventory-txns/{id}/approve` | FR-STORE-04 | STORAGE_APPROVE | → approval_status='APPROVED', approved_by | **[v1.1]** 해소 — ADR-0056: FARM_OWNER·FARM_MANAGER. **등록자(created_by)=승인자면 `403`**. 승인 시 잔량이 음수가 되면 `409` |
| POST | `/inventory-txns/{id}/reject` **[v1.1]** | FR-STORE-04 | STORAGE_APPROVE | reason → approval_status='REJECTED', approved_by + `audit_log` | PENDING일 때만 |
| POST | `/inventory-txns/{id}/evidence-photos` **[v1.9]** | FR-STORE-04 | STORAGE_CREATE | file, description, channel(`MOBILE`\|`PC`, 필수) → `evidence_photo`(inventory_txn_id, upload_channel) | ADR-0150 신규. 기존엔 `POST /storage-lots/{id}/disposals` 최초 등록 시에만 첨부 가능했고 추가 경로가 없었다. 합계 최대 5장, PC 채널 3장 이상이면 `409`. 승인·반려된 건은 `409`(마감 전 PENDING만) |
| GET | `/crop-cycles/{id}/storage-loss` | FR-STORE-03 | STORAGE_VIEW | ← 손실수량 = Σ(LOSS + 승인된 DISPOSAL), 손실액 = 손실수량 × kg당 생산원가 | **[v1.1]** 해소 — ADR-0055. kg당 생산원가 = profit_summary.total_cost_amount ÷ Σmarketable_qty(분모 0이면 금액 null). 손실액은 FIELD_WORKER 제외 |

---

## 6. DOM-16 판매 관리 — Extended 확장 (FR-SALE-03 저장로트 배분판매)

**판매 모드(ADR-0055)** **[v1.1]**: 작형에 `storage_lot`이 1건이라도 있으면 그 작형의 신규 판매는 **로트 배분 필수**, 없으면 Core 직접차감(FR-SALE-06). 로트가 있는 작형에 배분 없이 판매를 등록하면 `422`, 로트가 없는 작형에 배분을 보내면 `422`.

| Method | Path | FR-ID | Permission | 요청/응답 필드 | 비고 |
|---|---|---|---|---|---|
| POST | `/sales-logs` (배분 모드) | FR-SALE-03 | SALES_CREATE | Core 필드 + quality_grade_detail_id? + allocations[{storage_lot_id, allocated_qty}] → `sales_log` + `sales_lot_allocation` N행 + `inventory_txn`(OUTBOUND, related_sales_log_id) N행 | **[v1.1]** 출고는 **등록(PENDING) 시점**(ADR-0054 확장). Σallocated_qty = sold_qty, 각 로트 잔량 이하가 아니면 `409`. quality_grade_detail_id는 품질등급별 판매단가(ADR-0055), Core 모드에서도 선택 입력 가능 |
| PATCH | `/sales-logs/{id}` (배분 모드) **[v1.1]** | FR-SALE-07 | SALES_CREATE | Core 필드 + allocations[] + reason(필수) | PENDING만. 서버가 로트별 차이를 계산해 `sales_lot_allocation.allocated_qty` 갱신(빠진 로트는 0, 행 유지) + 차이만큼 OUTBOUND(추가) 또는 ADJUSTMENT(+, 복원) 행을 related_sales_log_id와 함께 기록 |
| POST | `/sales-logs/{id}/cancel` (배분 모드) **[v1.1]** | FR-SALE-07 | Core와 동일(PENDING: SALES_CREATE, CONFIRMED: SALES_CANCEL) | reason(필수) | Core 취소 규칙 + 서버가 배분된 로트마다 ADJUSTMENT(+) 행을 related_sales_log_id와 함께 기록해 재고 복원. 배분 행은 이력으로 남음 |
| GET | `/sales-logs/{id}/allocations` | FR-SALE-03 | SALES_VIEW | → `sales_lot_allocation.*` + 로트 정보 | |
| GET | `/sales-logs/allocation-suggestion?crop_cycle_id=&sold_qty=` | FR-SALE-03, FR-SALE-08 (ADR-0068) | SALES_VIEW | → 추천 로트 목록(순서, 추천 배분량, 부족 수량). 상태 변경 없음 | 읽기 전용. 확정·차감은 `POST /sales-logs`에서만 일어남 |

- `[INFERENCE]` 의사결정(market_risk_log.decision_action)과 그 결과인 판매를 잇는 컬럼은 없다. MVP에서는 기록 목적(ADR-0016)이라 필수는 아니다.

---

## 7. DOM-20 외부데이터·라이선스 관리 (DATA_SOURCE)

Core §1(FR-MASTER-03)의 `/data-sources` 리소스를 확장한다.

| Method | Path | FR-ID | Permission | 요청/응답 필드 | 비고 |
|---|---|---|---|---|---|
| POST | `/data-sources` | FR-DATASRC-01(+FR-MASTER-03) | DATA_SOURCE_MANAGE | source_org, source_name, source_url, license_type, usage_scope, checked_at, restriction_note, review_status? → `data_source_registry` | **[v1.1]** review_status 기본값 PENDING_REVIEW(ADR-0056). Extended부터 checked_at·usage_scope·restriction_note 필수 `[INFERENCE]` |
| PATCH | `/data-sources/{id}` | FR-DATASRC-01 | DATA_SOURCE_MANAGE | license_type, usage_scope, checked_at, restriction_note, review_status(PENDING_REVIEW/RESTRICTED_USE/APPROVED/PROHIBITED) + reason → `data_source_registry` + `audit_log` | 라이선스 재확인 결과 기록(ADR-0002) |
| GET | `/data-sources`, `/data-sources/{id}` | FR-DATASRC-02 | DATA_SOURCE_VIEW | → `data_source_registry.*` | 출처 표시는 일반 사용자도 봐야 하므로 조회는 VIEW |

- **[v1.1]** 해소 — FR-DATASRC-02 출처·검토상태 표시: 외부데이터를 쓰는 기록의 조회 응답에 `source` 객체(source_name, license_type, review_status)를 붙인다. 현재 연결 대상은 `market_risk_log.price_source_id`(§8)이고, `weather_data.source_id`도 스키마에 추가되었지만 weather_data는 대응 FR이 없어 엔드포인트가 없다.
- `[RECOMMENDATION]` review_status가 PROHIBITED인 출처는 신규 기록에 선택할 수 없게 막는다(ADR-0002 "조건 미충족 시 제거·대체").
- FR-DATASRC-03(상업 전환 전 재검토)은 POST-MVP라 제외.

---

## 8. DOM-22 시장위험·판매의사결정 지원 (MARKET_RISK)

| Method | Path | FR-ID | Permission | 요청/응답 필드 | 비고 |
|---|---|---|---|---|---|
| GET | `/crop-cycles/{id}/unit-cost` | FR-RISK-01 | MARKET_RISK_VIEW | internal_cost_per_kg = profit_summary.total_cost_amount ÷ Σmarketable_qty | 입력 화면에 내부 원가를 미리 채움 `[INFERENCE]`. 금액이라 FIELD_WORKER 제외 |
| POST | `/market-risks` | FR-RISK-01/02/04 | MARKET_RISK_CREATE | crop_cycle_id?, crop_id, observed_date, market_price, price_source, **price_source_id?**, internal_cost_per_kg, target_price, risk_type, risk_level, decision_action?, note → `market_risk_log` | **[v1.1]** risk_level은 **사용자 선택**(ADR-0056). 응답에 시장가 대비 원가·목표가 차이율을 참고값(`reference_gap`)으로 포함. FR-RISK-03: market_price 수동입력만. risk_level='HIGH'면 `notification_log`(trigger_domain='DOM-22', notification_type='MARKET_RISK_ALERT') 생성 후 해당 계정의 SALES_MANAGER·FARM_MANAGER에게 푸시(FR-RISK-04, ADR-0052) |
| PATCH | `/market-risks/{id}` **[v1.1]** | FR-RISK-02, FR-AUTH-25 | MARKET_RISK_CREATE | risk_level, decision_action, note, market_price, price_source_id + reason(필수) → `market_risk_log` + `audit_log` | v1.0의 `/decision` 전용 엔드포인트를 일반 정정으로 통합(ADR-0054 확장). risk_level이 HIGH로 **바뀌면** 알림 생성 |
| POST | `/market-risks/{id}/cancel` **[v1.3]** | FR-RISK-01, FR-AUTH-25 | MARKET_RISK_CREATE | reason(필수) → cancelled_at·cancelled_by·cancel_reason + `audit_log` | DDL 3(Core 명세 §16) 반영 완료. 이미 발송된 알림은 유지 |
| GET | `/market-risks?crop_cycle_id=&crop_id=&risk_level=` | FR-RISK-01/02 | MARKET_RISK_VIEW | → `market_risk_log.*` + `source`(price_source_id 연결 시) | 가격·원가 필드는 FIELD_WORKER 제외 |
| GET | `/market-risks/{id}` **[v1.2]** | FR-RISK-04 | MARKET_RISK_VIEW | → `market_risk_log.*` + `source` + reference_gap | 푸시 알림(related_entity_id)에서 상세로 바로 여는 조회. Task 4-B 모바일 알림 상세 화면(SCR-RISK-M-01)에 필요해 추가. 가격·원가 필드는 FIELD_WORKER 제외 |

- 알림 조회는 Core `GET /me/notifications`를 그대로 쓴다.
- `[INFERENCE]` 알림 기준 "일정 기준 이상" = HIGH(DDL 주석 근거).

### 8.1 Core 손익 조회 응답 확장 (ADR-0055) **[v1.1]**

| Method | Path | FR-ID | Permission | 추가 응답 필드 | 비고 |
|---|---|---|---|---|---|
| GET | `/crop-cycles/{id}/profit-summary` (Core §13) | FR-STORE-03, FR-DISASTER-02 | PROFIT_VIEW | `loss_factors`: { storage_loss_qty, storage_loss_amount, unit_cost_per_kg, disaster_estimated_loss_amount, disaster_is_estimate: true } | Extended 활성 시에만 포함. **`net_profit_amount` 계산에는 넣지 않는다**(이중 차감 방지, ADR-0055). `profit_summary`에 컬럼 추가 없이 조회 시 계산 |

---

## 9. Extended 기준정보 코드 FR → Core 코드 관리 엔드포인트 재사용

| FR-ID | 대상 code_category | Permission | 비고 |
|---|---|---|---|
| FR-PEST-04 | PEST_TYPE (병/충 2 + 상세 9, ADR-0048) | CODE_MASTER_MANAGE | 후보코드 RICE-DISEASE-*/RICE-PEST-*를 상세코드로 정식화 |
| FR-DISASTER-04/05 | DISASTER_TYPE (WEATHER/GROWTH_DAMAGE + 상세 5, ADR-0038) | CODE_MASTER_MANAGE | |
| FR-QUAL-05/06 | QUALITY_GRADE_SYSTEM (공식 4단계, ADR-0039) | CODE_MASTER_MANAGE | FR-QUAL-06의 "TODO: FIELD_VALIDATION_REQUIRED"는 `code_detail.review_status`='DRAFT'로 표현 `[INFERENCE]` |

---

## 10. 순환 고리 점검 (v1.1 재점검)

### 10.1 Core 순환에 대한 영향

Extended API는 Core 경로를 대체하지 않고 옆에 붙는다. 판매 모드가 작형 단위로 고정되고(ADR-0055), 입고 한도가 Core 판매분을 뺀 값이라, 한 작형 안에서 두 판매 모델이 수량을 이중으로 잡을 수 없다. **Core 순환은 끊기지 않는다** `[SOURCE]`.

### 10.2 Extended 확장 경로("수확→품질→저장→판매(로트배분)→정산→손익")

| 구간 | 연결 지점 | v1.0 | v1.1 |
|---|---|---|---|
| 수확→품질 | `quality_test.harvest_log_id` | 연결 | 연결 |
| 품질→판매단가 | `sales_log.quality_grade_detail_id` | `[GAP]` 끊김 | **연결**(ADR-0055, DDL 17) |
| 수확→저장 | `storage_lot.crop_cycle_id` + 입고 한도 | 연결(추론) | 연결 — 한도 규칙 확정(ADR-0055) |
| 저장→판매 | `sales_lot_allocation` + OUTBOUND(`related_sales_log_id`) | 출고·취소 규칙 미정 | **연결** — 등록 시 출고, 정정·취소 시 복원(ADR-0054 확장, DDL 16) |
| 판매→정산→손익 | Core와 동일 | 연결 | 연결 |
| 저장손실→손익 | `loss_factors` | `[GAP]` 끊김 | **연결** — 손실 요인으로 표시(ADR-0055) |

### 10.3 보조 경로

| 구간 | v1.1 확인 결과 |
|---|---|
| 병해충→방제 작업 | `pest_disease_log.work_log_id`로 방제 작업일지와 연결, 방제 자재비는 Core 경로로 비용 반영 `[SOURCE]` |
| 재해→손익 | **연결** — `loss_factors.disaster_estimated_loss_amount`(추정 표시, ADR-0055) |
| 시장위험→판매 의사결정 | 기록으로만 연결(decision_action). 실제 판매와의 추적 연결은 없음 `[INFERENCE]` — MVP 범위에서 필요 없음 |
| 외부데이터→사용처 | **연결** — `market_risk_log.price_source_id`(ADR-0056, DDL 18) |

**결론: v1.0에서 끊겼던 3곳(품질→판매단가, 저장손실→손익, 재해→손익)이 모두 연결되었다.**

---

## 11. 남은 사항

v1.0 §11의 16건은 모두 해소했다(§0.0). 새로 결정이 필요한 항목은 없다. 아래는 구현 단계에서 확인할 추론·권고다.

| # | 태그 | 내용 |
|---|---|---|
| 1 | `[INFERENCE]` | 생육단계 코드 대분류(`GROWTH_STAGE`) 가정, 조언 생성 Permission(CREATE), 재고 이동은 같은 작형 로트 간만 허용, HIGH 알림 기준 |
| 2 | `[RECOMMENDATION]` | `leaf_color` 코드화(현장 확인 후), PROHIBITED 출처 선택 차단 |
| 3 | `[INFERENCE]` | 사진·증빙 파일 저장소 방식은 Core와 함께 구현 단계에서 결정 |

## 다음 Task 진행 전 확인이 필요한 사항

없음(DDL 3 반영 완료).

## §9.1 v1.8 변경 요약 (2026-10-07, 등록부 v0.9)

| 구분 | 건수 | 비고 |
|---|---|---|
| 신규 엔드포인트 | 6 | 생육단계 목록, 검토 이력, 재해 증빙 추가, 승인 대기 등급 변경, 폐기 승인 대기, 작물 단위 원가 |
| 정정 엔드포인트 | 17 | 재해 종료일·증빙, 폐기 증빙 1~5장, AI 외부 전송, 검토 요청자 금지, 시장위험 출처 필수 |

DDL 변경(DDL 17, 2026-11-14 live 적용 완료, ADR-0156): `disaster_log.symptom_detail_id`(NULL 허용 FK → `code_detail`). Core API 명세 v1.26 §16 참조.

DDL 변경 예정(DDL 11): `disaster_evidence_photo`와 `evidence_photo`를 통합. 승인 후 dry-run 적용.
