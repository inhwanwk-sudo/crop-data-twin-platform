# 무안지역 영농경영플랫폼 — API 명세 (MVP-Core) v1.26

작성기준일: 2026-11-14 (v1.26 개정: ADR-0156 — FR 문장 대비 설계 공백 보강. 필지 배수상태·재배구획·소유자 변경, OTP 발송 사업자·위탁 고지 관리, 손익 수익률·보조금 유형별 항목, 로그인 식별자 명칭 정정(user_id), 변경 이력표에만 있던 엔드포인트 6개를 본문 표로 승격) · 이전: 2026-11-04 (v1.25 개정: PRD v1.23이 FR-MENU-01(DOM-23 메뉴·내비게이션 관리)을 정식 등록하고 Permission매핑표 v1.11이 `NAV_MENU_MANAGE`(FARM_OWNER·SYS_ADMIN)를 정식 등재함에 따라, §14.2의 "제안" 상태를 해소 — `nav-menu-items` 4개 엔드포인트의 FR-ID를 `FR-MENU-01`로, Permission을 `NAV_MENU_MANAGE`(정식)로 갱신. 범위 표기에 DOM-23 추가) · 2026-11-03 (v1.24 개정: ADR-0150 PC 사진 등록 확장 — `work_log_photo.upload_channel` 신설(DDL 14), `POST/GET /work-logs/{id}/photos`가 PC 채널도 받는다. 업무(work_log_id)당 PC 채널 최대 3장, 전체(모바일+PC) 최대 5장은 기존과 동일) · 2026-11-03 (v1.23 개정: ADR-0149 작업일지 첨부사진 PC 조회 공백 해소 — `GET /work-logs/{id}/photos` 신설. ADR-0146이 사진을 자재·인력·장비와 같은 "요약만, 상세는 다른 화면" 취급을 한 것이 오류였음을 정정 — 사진은 그 "다른 화면"이 없었다) · 2026-11-03 (v1.22 개정: ADR-0147 실적 작업량 `actual_qty`/`actual_unit` 정식 컬럼화(CG-09 사후 결정), ADR-0148 동기화 충돌 PC 해결 — `POST /work-logs/{id}/resolve-conflict` 신설, `POST /work-logs/sync` 충돌 시 `sync_conflict_data` 기록 동작 명시) · 2026-11-03 (v1.21 개정: ADR-0144 메뉴 내비게이션 DB화 — `GET/POST/PATCH /nav-menu-items` 제안, §14.2 신설. PRD FR 미등록이라 Permission `NAV_MENU_MANAGE`는 "제안" 상태) · 2026-10-18 (v1.20 개정: ADR-0117 계정·초대 관리 화면군 재구성 — GET /farm-businesses, GET /users 신설) · 2026-10-17 (v1.19 개정: ADR-0116 대분류 상세정보에 설명·사용여부 노출, 기존 DDL 열 재사용) · 2026-10-14 (v1.18 개정: ADR-0113 대분류 명칭 수정 API 보강) · 2026-10-07 (v1.17 개정: 등록부 v0.9 반영, ADR-0081~0110 승인 기준) · 2026-10-05 (v1.16 개정(제안): 인증 정책 ADR-0081, 사진 FR-WORK-10·취소 ADR-0087, 파일 제공 ADR-0084, 푸시 설정 ADR-0086. 승인 전 제안)·2026-10-05 (v1.15 개정, 인증 API FR-AUTH-13 명시·재오픈 정정 연결 보완, DDL 8 적용 완료 반영)·2026-10-05 (v1.14 개정, 재오픈 요청 엔드포인트 ADR-0080, 역할 매트릭스 v1.8 ADR-0079)·2026-10-05 (v1.13 개정, 농가 데이터 동의(ADR-0074, BMD-0019), 장비 코드 필수(ADR-0076), 자재 고정 분류·품목 키(ADR-0077), DDL 4~7 적용 상태 정정)·2026-10-05 (v1.12 개정, 정산 잠금 판매일 기준: ADR-0073, 초대 만료 6일·expires_at: ADR-0072)·2026-10-05 (v1.11 개정, 월마감 잠금 판매·입금 확장: ADR-0070, 초대 거절 API: ADR-0071)·2026-10-05 (v1.10 개정, 월마감 농장 단위 확정: ADR-0069)·2026-10-04 (v1.9 개정, 단계 E E3 준비: ADR-0066·0067)·최초 2026-09-28 · 설계 단계 Task 3-A · 범위: **DOM-01~09, DOM-13, DOM-16~19, DOM-23 (15개 도메인, Core만)**
Extended(DOM-10~12, 14, 15, 20, 22)는 Task 3-B에서 다룬다. 기준 문서: Task 1 DDL(`database/ddl/001_create_tables.sql`, 2026-09-28 addendum 포함), Task 2 Permission 매핑표 v1.4, PRD v1.15.

태그 체계: `[SOURCE]` `[INFERENCE]` `[GAP]` `[CONFLICT]` `[REVIEW_REQUIRED]` `[RECOMMENDATION]`

## 0.0.23 v1.25 대비 변경 사항 (2026-11-14, ADR-0156: FR 문장 대비 설계 공백 보강)

| 변경 | 엔드포인트 | 내용 | 근거 |
|---|---|---|---|
| 정정 | `POST /fields`, `PATCH /fields/{id}` | `drainage_type`(GOOD/FAIR/POOR, 선택)·`address`(주소)·`lot_number`(지번) 추가 → `field.drainage_type`·`address`·`lot_number`(DDL 17). 화면 SCR-FIELD-01 필드표에만 있던 주소·지번을 API·DDL에 보강 | ADR-0156 §1, FR-FIELD-01 |
| 정정 | `PATCH /fields/{id}` | `owner_id`(사용자 ID)·`reason` 추가. **소유자 변경은 FARM_OWNER·SYS_ADMIN만**, 새 소유자는 같은 계정의 활성 구성원(아니면 `422`), `audit_log` 전후값, 과거 작형·비용 이력 불변 | ADR-0156 §3, FR-FIELD-03 |
| 신규 | `GET·POST /fields/{id}/plots`, `PATCH /plots/{id}`, `POST /plots/{id}/cancel` | 재배구획 관리 → `field_plot`(DDL 17). 구획 면적 합 ≤ 필지 면적(초과 `422`), 구획 코드는 필지 안에서 유일(`409`), 진행 중 작형이 있는 구획 취소는 `409`. 권한 `FIELD_CREATE`·`FIELD_UPDATE` 재사용 | ADR-0156 §2, FR-FIELD-02 |
| 정정 | `POST /crop-cycles` | `field_plot_id`(선택) 추가. 지정하면 같은 구획 안에서 기간·면적 중복 검증(FR-CYCLE-05), 구획 면적 초과 시 `422`. `crop_cycle_id` 구성은 불변 | ADR-0156 §2, FR-CYCLE-04·05 |
| 정정 | `GET /crop-cycles/{id}/profit-summary` | 응답에 `profit_rate_pct`(순이익÷총매출×100, 총매출 0이면 null+사유 `NO_SALES`)와 `subsidy_breakdown`{`operating_offset_amount`, `income_offset_amount`, `asset_investment_amount`} 추가. 계산식: `total_cost_amount`=비용 합계−운영비 보전형, `순이익`=총매출+소득 보전형(기타수익)−총비용, 자산성 투자 지원은 손익 제외·별도 표시 | ADR-0156 §5·§6, FR-PROFIT-01, FR-COST-04, ADR-0037 |
| 신규 | `GET /auth/otp-provider-notice` | 비로그인. 현재 활성 발송 사업자명·위탁 업무·위탁 고지 문구·고지 버전을 반환(가입 화면 SCR-ACCOUNT-05 표시용) | ADR-0156 §4, FR-AUTH-27 |
| 신규 | `GET·POST /admin/otp-providers`, `PATCH /admin/otp-providers/{id}` | OTP 발송 사업자·위탁 고지 관리 → `otp_provider_config`(DDL 17). 신규 Permission `OTP_PROVIDER_MANAGE`(SYS_ADMIN만). 변경은 새 적용시작일 행 등록 + 직전 행 종료(물리 삭제 없음), 활성 행은 1개 | ADR-0156 §4, FR-AUTH-27 |
| 정정 | `POST /auth/login` | 요청 필드 명칭을 `user_id`, `password`로 정정(ADR-0090 이후에도 "휴대폰번호"로 남아 있던 기재 오류). 휴대폰번호는 가입·OTP 본인 확인에만 쓴다 | ADR-0090 |
| 정정 | `POST /users/{id}/password-reset`, `POST /admin/users/{id}/unlock`, `POST /verifications/{id}/approve`, `POST /verifications/{id}/reject` | 변경 이력표(§0.0.15)에만 있고 §14 엔드포인트 표에 행이 없던 4개를 본문 표로 승격(Permission: `ACCOUNT_PASSWORD_RESET`, `ACCOUNT_UNLOCK`, `ACCOUNT_VERIFY`). 승인·반려는 요청자 본인 승인 금지(`403`), 반려는 사유 필수 | ADR-0091, ADR-0092, FR-AUTH-08, FR-AUTH-28 |
| 정정 | §14.2 안내문 | `NAV_MENU_MANAGE`가 "제안"으로 남아 있던 문구를 정식 등재 상태로 정정(PRD v1.23·Permission매핑표 v1.11 반영 이후 미갱신) | ADR-0144 |
| 정정 | 필드명 명시 | `POST /auth/signup`의 동의 항목을 `terms_agreed`·`privacy_agreed`·`marketing_agreed?`로, `PATCH /farm-businesses/{id}` 본문 필드를 명시(화면 명세와의 명칭 불일치 해소). `POST /auth/otp/verify`의 확인 코드 필드는 `code` | ADR-0156 §9 |
| 기준정보 | 코드 시드 | 기준정보·표준 작업코드(28)·Permission(71)·Data Scope 시드를 DDL 18로 제공. 병해충 상세코드 `ETC`는 `ETC_DISEASE`·`ETC_PEST`로 구분 | ADR-0156 §8 |
| 확정 | §0.5.3 Idempotency-Key | 저장소는 PostgreSQL `idempotency_key`(DDL 19), 보관 48시간. 같은 키+같은 본문은 최초 응답 반환, **같은 키+다른 본문 또는 처리 중 중복은 `409 IDEMPOTENCY_CONFLICT`**, 4xx 검증·권한 오류 응답은 저장하지 않음(같은 키로 수정 후 재시도 가능), 키 없이 호출하면 `400`. 만료 행은 worker `idempotency_key_sweep`이 매일 03:30 삭제 | ADR-0157 |
| 확정 | `GET /files/{file_id}` | `file_id`는 사진 행의 기본키 UUID(`work_log_photo.photo_id`, `observation_photo.photo_id`, `evidence_photo.evidence_photo_id`). 서버가 세 테이블에서 찾아 상위 기록의 조회 권한·데이터 범위를 검사한 뒤 응답. 취소된 사진은 `404`. 레거시 `growth_stage_photo`와 `harvest_log.weighing_slip_photo_url`은 MVP에서 제공하지 않음 | ADR-0157, ADR-0084 |


## 0.0.22 v1.23 대비 변경 사항 (2026-11-03, ADR-0150: PC 사진 등록 확장 + PhotoReviewModal)

| 변경 | 엔드포인트 | 내용 | 근거 |
|---|---|---|---|
| 정정 | `POST /work-logs/{id}/photos` | `channel`(`MOBILE`\|`PC`, 필수) 추가 → `work_log_photo.upload_channel`(DDL 14). `channel='PC'`이면 해당 work_log의 활성 `upload_channel='PC'` 사진이 3장 이상일 때 `409`(PC_PHOTO_LIMIT). 모바일·PC 합산 5장 상한(기존)은 그대로 | ADR-0150 |
| 정정 | `GET /work-logs/{id}/photos` | 응답에 `upload_channel` 포함(v1.23에서 신설한 엔드포인트) | ADR-0150 |

> SCR-WORK-01의 "첨부 사진" 필드가 PhotoReviewModal(CMP-CPX-009, ADR-0150)로 전환된다 — 이 프로젝트에서 처음으로 실제 템플릿에 배선되는 Modal(`docs/design/ui/component_catalog.md` §5).

## 0.0.21 v1.22 대비 변경 사항 (2026-11-03, ADR-0149: 작업일지 첨부사진 PC 조회 공백 해소)

| 변경 | 엔드포인트 | 내용 | 근거 |
|---|---|---|---|
| 신규 | `GET /work-logs/{id}/photos` | → `work_log_photo.*`(취소된 사진 제외) 목록: file_id, description, created_at, created_by | ADR-0149. 지금까지 `POST`(업로드)·`POST .../cancel`만 있었고 목록 조회가 없어, PC가 어떤 사진이 있는지조차 알 방법이 없었다. 응답의 file_id로 `GET /files/{file_id}`를 호출해 실제 파일을 받는다(ADR-0084 그대로) |

> SCR-WORK-01 상세정보(ADR-0146)의 "자재·인력·장비·사진" 통합 요약 필드를 "자재·인력·장비"(요약만, 수정은 각 도메인 화면)와 "첨부 사진"(이 엔드포인트로 목록 조회, 읽기전용 표시)으로 분리한다(ADR-0149).

## 0.0.20 v1.21 대비 변경 사항 (2026-11-03, ADR-0147·ADR-0148: 작업일지 실적·동기화 충돌 해결)

| 변경 | 엔드포인트 | 내용 | 근거 |
|---|---|---|---|
| 정정 | `POST /work-logs` | `actual_qty`/`actual_unit`가 이제 `work_log.actual_qty`/`actual_unit` 실제 컬럼에 저장된다(DDL 13). 이전에는 요청 필드로만 적혀 있었고 저장할 컬럼이 없었다 | ADR-0147(CG-09 사후 결정) |
| 정정 | `POST /work-logs/sync` | 서버가 값 충돌을 감지하면(동일 `work_log_id` 대상 필드가 로컬 제출값과 서버 현재값이 다름) `sync_status='SYNC_FAILED'`로 두는 기존 동작에 더해, 충돌난 필드만 `work_log.sync_conflict_data`에 `{필드명: {local, server}}`로 기록한다(DDL 13). 단순 4xx 검증 실패(필수값 누락 등)는 값 충돌이 아니므로 `sync_conflict_data`를 채우지 않는다 | ADR-0148 |
| 신규 | `POST /work-logs/{id}/resolve-conflict` | `resolution`(`KEEP_LOCAL`\|`KEEP_SERVER`, 필수), `reason`(선택) → `sync_conflict_data`의 각 필드를 택한 쪽 값으로 `work_log`에 반영(`KEEP_SERVER`는 현재 값 유지, 실질적으로 `sync_conflict_data`만 비움), `sync_status='SYNCED'`, `sync_conflict_data=NULL`, 필드별 `work_log_history` 기록(`changed_field`=충돌 필드명, `reason`="동기화 충돌 해결: 로컬/서버 값 유지" 등 자동 문구+관리자 입력 사유) + `audit_log` | ADR-0148. `sync_conflict_data`가 NULL이면(이미 해결됨) `409`. SCR-WORK-01 전용 — ADR-0065가 "해결은 PC에서"로 못 박은 경로를 실제로 채운다 |

## 0.0.19 v1.20 대비 변경 사항 (2026-11-03, ADR-0144: 메뉴 내비게이션 DB화 — 2단계)

> **[v1.26 정정]** 이 절의 엔드포인트는 PRD v1.23의 FR-MENU-01(DOM-23)로 정식 등록되었고 Permission 코드 `NAV_MENU_MANAGE`(FARM_OWNER·SYS_ADMIN)는 Permission매핑표 v1.11부터 정식 등재되어 있다(ADR-0144). 이전 "제안" 문구는 현행화 누락이었다. §14.2에 본문 상세를 둔다.

| 변경 | 엔드포인트 | 내용 | 근거 |
|---|---|---|---|
| 신규(제안) | `GET /nav-menu-items` | 활성 메뉴 트리 조회(그룹→하위메뉴) → `nav_menu.*` | ADR-0144. PC 3개 템플릿의 하드코딩 `GROUPS`를 대체할 목적. 와이어프레임은 정적이라 실제 호출 배선은 구현 단계로 넘긴다 |
| 신규(제안) | `POST /nav-menu-items` | parent_id?, menu_key, icon?, screen_prefix?, sort_order, permission_code? → `nav_menu` 신규 행 | ADR-0144, `NAV_MENU_MANAGE`(제안) |
| 신규(제안) | `PATCH /nav-menu-items/{id}` | 위 필드 중 일부 수정(그룹↔하위메뉴 전환 불가 — parent_id는 수정 불가 필드로 차단) | ADR-0144, `NAV_MENU_MANAGE`(제안) |
| 신규(제안) | `PATCH /nav-menu-items/{id}/deactivate` | reason(필수) → `nav_menu.deactivated_at/by/reason` | ADR-0019/0057 사용중지 패턴, 물리삭제 없음. `NAV_MENU_MANAGE`(제안) |

## 0.0.18 v1.19 대비 변경 사항 (2026-10-18, ADR-0117: 계정·초대 관리 화면군 재구성)

| 변경 | 엔드포인트 | 내용 | 근거 |
|---|---|---|---|
| 신규 | `GET /farm-businesses` | 영농경영계정 목록·검색(q, business_type, verification_status). 데이터 범위로 자동 필터 — SYS_ADMIN은 전체, 그 외는 소속 계정만 | ADR-0117. SCR-ACCOUNT-01(통합, ADR-0115 셸) 좌측 목록 |
| 신규 | `GET /users` | 사용자 계정 검색(user_id, username, phone_number). SYS_ADMIN 전용 | ADR-0117, FR-AUTH-29. SCR-ACCOUNT-06(신규) |

> SCR-ACCOUNT-02(계정정보·자격검증 관리)는 SCR-ACCOUNT-01로 흡수된다(ADR-0117). 관련 엔드포인트(`GET·PATCH /farm-businesses/{id}`, `POST /farm-businesses/{id}/verifications`, `POST /farm-businesses/{id}/convert`, 데이터 이용 동의 엔드포인트)는 그대로이고, 화면 귀속만 SCR-ACCOUNT-01로 바뀐다. SCR-ACCOUNT-03(초대 생성→보내기 2단계)과 SCR-ACCOUNT-04(PC·모바일 용도 분리)는 기존 초대 엔드포인트(`POST /farm-businesses/{id}/invitations`, `GET /farm-businesses/{id}/invitations`, `POST /invitations/{id}/cancel`, `POST /invitations/{id}/accept·decline`)를 그대로 쓴다 — API·DDL 변경 없음.

## 0.0.17 v1.18 대비 변경 사항 (2026-10-17, ADR-0116: SCR-MASTER-01 탭+표준 셸 전환에 필요한 대분류 설명·사용여부 노출)

> `code_category.description`·`is_active`는 DDL(`database/ddl/001_create_tables.sql` L301~311)에 이미 있던 열이다. 신규 DDL 없이 API 요청 바디에만 추가한다.

| 변경 | 엔드포인트 | 내용 | 근거 |
|---|---|---|---|
| 정정 | `POST /code-categories` | 요청 바디에 `description`(선택) 추가 | ADR-0116 |
| 정정 | `PATCH /code-categories/{id}` | 요청 바디에 `description`(선택)·`is_active`(선택, 기본값 유지) 추가 | ADR-0116 |

## 0.0.16 v1.17 대비 변경 사항 (2026-10-14, ADR-0113: SCR-MASTER-01 마스터-디테일 전환에 필요한 대분류 수정 API 보강)

> SCR-MASTER-01을 좌(대분류)·우(상세코드) 2단 구성으로 바꾸면서(ADR-0113) 좌측 "수정" 액션에 쓸 엔드포인트가 기존 명세에 없음을 확인. 삭제가 아닌 사유 불필요 단순 수정(명칭만, 코드 불변)이라 ADR-0047/0057의 기존 CRUD 표준을 기계적으로 확장.

| 변경 | 엔드포인트 | 내용 | 근거 |
|---|---|---|---|
| 신규 | `PATCH /code-categories/{id}` | `category_name`만 수정 가능. `category_group`(코드)는 수정 불가 필드로 차단(생성 후 불변, ADR-0112) | ADR-0113, FR-MASTER-07 |

## 0.0.15 v1.16 대비 변경 사항 (2026-10-07, 등록부 v0.9 반영 — 묶음 A~H 승인분, ADR-0081~0110)

> 설계 문서 일괄 반영 ②단계. 아래 표가 v1.17의 변경 기준이다. 본문 표는 이 절을 우선한다.

### A. 인증·가입 (FR-AUTH-26·27·28, ADR-0090·0091·0092·0093)
| 변경 | 엔드포인트 | 내용 | 근거 |
|---|---|---|---|
| 정정 | `POST /auth/login` | 입력 필드 명칭은 `user_id`(사용자 ID). 실패 문구는 "사용자 ID 또는 비밀번호가 맞지 않습니다" | ADR-0090 개정 |
| 신규 | `POST /auth/signup` | 입력 9개: user_id, username, phone_number(OTP 확인 완료 필요), password, email(선택), 이용약관 동의, 개인정보 동의, 마케팅 동의(선택). 소속 농가는 생기지 않음. 동의는 `user_terms_consent_log`에 약관 버전과 함께 기록. 422/409 | ADR-0092, FR-AUTH-26 |
| 신규 | `POST /auth/otp/send` | 휴대폰번호로 6자리 OTP 발송. 유효 3분, 재발송 1분 간격·하루 5회 | ADR-0093, FR-AUTH-27 |
| 신규 | `POST /auth/otp/verify` | OTP 확인. 실패 5회 시 해당 번호의 OTP 무효. 성공 시 `phone_verified_at` 기록 | ADR-0093, FR-AUTH-27 |
| 신규 | `POST /users/{id}/password-reset` | 농가 대표자가 **구성원** 비밀번호를 임시 발급. 응답은 1회 표시. 최초 로그인 시 변경 강제. 발급 시 리프레시 토큰 전부 폐기. 본인 재설정 엔드포인트는 두지 않음 | ADR-0091, FR-AUTH-28 |
| 신규 | `POST /admin/users/{id}/unlock` | 시스템 관리자(SYS_ADMIN)가 `locked_until` 해제 | ADR-0091 |
| 정정 | 로그인 401·423·429 | ADR-0081 잠금 정책 유지(5회·15분·IP 20회/분). 잠금 해제 수단 추가 | ADR-0081, ADR-0091 |

### B. 계정·구성원·대표자 (FR-AUTH-07·11, ADR-0092·0094)
| 변경 | 엔드포인트 | 내용 | 근거 |
|---|---|---|---|
| 정정 | `POST /farm-businesses` | 생성자는 **대표자**(`representative_user_id`)로 지정하고 `FARM_OWNER`를 자동 부여. 응답에 대표자 이름(`username`)과 연락처(`phone_number`, 참조) 포함. `representative_name` 열은 폐지 | ADR-0094 |
| 신규 | `POST /farm-businesses/{id}/owner-transfer` | **현재 대표자만** 호출. 대표자 속성과 `FARM_OWNER` 역할을 같은 트랜잭션에서 변경. 이전 대표자의 역할 유지 여부를 선택(기본 유지). 대상 사용자는 활성 구성원이어야 함 | ADR-0094 결정 8, B-29 |
| 신규 | `GET /farm-businesses/{id}/invitations` | 보낸 초대 목록(상태 PENDING·ACCEPTED·DECLINED·EXPIRED·CANCELLED, 만료일, 역할) | AF-08 |
| 정정 | `POST /farm-businesses/{id}/invitations` | 초대 대상 본인 확인은 수락 시 로그인 사용자의 **인증된 휴대폰번호** 일치로 판단 | ADR-0092, AF-13 |
| 신규 | `POST /verifications/{id}/approve` | 검증 승인(ACCOUNT_VERIFY, 요청자 본인 승인 금지 403) | AF-03 |
| 신규 | `POST /verifications/{id}/reject` | 검증 반려(사유 필수) | AF-03 |
| 정정 | `GET /users/{id}/external-id` | 조회 시 `audit_log` 기록(EXTERNAL_ID_VIEW) | AF-06, FR-AUTH-14 |
| 정정 | `POST /users/{id}/roles` | `data_scope_code` 필수 | AF-15 |
| 정정 | `POST /users/{id}/roles/{user_farm_role_id}/revoke` | 회수 사유 필수. **대표자 속성 사용자**의 `FARM_OWNER` 회수는 `409`(이양 먼저). 자기 자신 기준 아님 | AF-16, AF-17, ADR-0094 |

### C. 필지·배정·기준정보 (FR-FIELD·FR-PLAN-02, ADR-0108·0096·0041)
| 변경 | 엔드포인트 | 내용 | 근거 |
|---|---|---|---|
| 정정 | `POST /fields` | `farm_business_id` 필수(NULL 불허). `owner_id`는 **사용자 ID** 필수(기본값 대표자) | B-25, B-27, ADR-0094 결정 9 |
| 신규 | `GET /fields/{id}/assignments` | 배정 이력(현재 행 포함) | ADR-0108 |
| 신규 | `POST /fields/{id}/assignments` | 배정 지정(FARM_OWNER·FARM_MANAGER). 대상은 같은 계정의 활성 구성원. 같은 사용자·필지의 현재 배정 중복은 `409` | ADR-0108 |
| 신규 | `POST /field-assignments/{id}/end` | 배정 종료(종료일 기록, 행 삭제 없음) | ADR-0108, ADR-0019 |
| 정정 | `POST /work-plans` | 담당자(`assignee_id`)는 **현재 배정 행**의 FIELD_WORKER·FARM_MANAGER로 제한. 그 밖은 `422` | FR-PLAN-02, ADR-0096 |
| 신규 | `POST /varieties/{id}/cancel` | 품종 사용 종료(사유 필수, 취소 표시) | B-05 |
| 정정 | `PATCH /code-details/{id}`, `PATCH /work-codes/{id}`, `PATCH /data-sources/{id}` | 사용 중지는 `is_active=false`(PATCH). 기존 `GET /history` 오기재 정정 | B-02 |

### D. 작업일지·오프라인 (FR-WORK-03·10, ADR-0095·0085·0087)
| 변경 | 엔드포인트 | 내용 | 근거 |
|---|---|---|---|
| 정정 | `POST /work-logs/sync` | 배치 항목 `work_log[]` 안에 `materials[]`, `labor[]`, `equipment[]` 포함. 각 하위 항목에 `client_temp_id`. 사진은 제외(사진 큐 `POST /work-logs/{id}/photos`로 별도 업로드). 충돌은 작업일지 단위로 `SYNC_FAILED` | ADR-0095 |
| 정정 | `POST /work-logs` | 실적 작업량 `actual_qty`(선택), `actual_unit`(계획과 같은 단위 권장) 추가 | CG-09 |
| 정정 | `POST /work-logs` | 마감된 월의 작업일(`log_date`)은 `409`와 안내(재오픈 링크) | CG-11, ADR-0070 |
| 정정 | `POST /work-logs/sync` 재전송 | 4xx 수정 후 재전송. 멱등 키 `client_temp_id` 유지 | CG-12 |

### E. 자재·비용·장비 (FR-MATERIAL-03·05, FR-COST-01·04·05·06, ADR-0097·0098·0110)
| 변경 | 엔드포인트 | 내용 | 근거 |
|---|---|---|---|
| 정정 | `POST /materials/stock` | `material_type`(4종 고정) 필수, `unit` 필수, `ADJUSTMENT`는 `reason` 필수. **`DISPOSAL`은 거부(422)**. 폐기는 `POST /storage-lots/{id}/disposals`만 | DG-01~04 |
| 정정 | `POST /materials/stock`(PURCHASE) | 구매 지출은 `cost_log`에 `recognition_basis=CASH`로 구매일 기준 기록 | ADR-0097 |
| 정정 | `POST /cost-logs` | `crop_cycle_id` 필수. `equipment_code_id`(장비 세부비용일 때). `recognition_basis` 기본 `MANAGEMENT` | DG-15, DG-17, ADR-0110 |
| 정정 | `POST /cost-logs/allocations` | 대상 작형 목록(2개 이상) + **작형별 배분 금액** 필수. 합계 ≠ 금액이면 `422` | DG-15, DG-16 |
| 정정 | `POST /cost-logs/subsidies` | `subsidy_name` 필수 | DG-18 |
| 정정 | `GET /cost-logs`, 집계 3종 | `basis`(CASH/MANAGEMENT) 필터. 포함 항목은 ADR-0098 표를 따름 | DG-12, DG-14, ADR-0098 |
| 신규 | `GET /equipment-usages` | 장비별 사용 이력(`equipment_code_id`, `period_from`, `period_to`) | DG-10 |

### F. 판매·정산·손익 (FR-SALE-01·04, FR-SETTLE, FR-PROFIT-09, ADR-0099·0100·0101)
| 변경 | 엔드포인트 | 내용 | 근거 |
|---|---|---|---|
| 정정 | `POST /sales-logs` | `sales_channel`은 코드 목록(`DIRECT`, `AUCTION_MARKET`, `WHOLESALE_MARKET`, `ONLINE`, `OTHER`). 필수. 그 밖의 값은 `422`. `OTHER`는 명칭 필수 | ADR-0100, EG-10·14 |
| 정정 | `POST /sales-logs/{id}/confirm` | **판매 등록자 본인 확정 허용**. 정산 확정 분리(BMD-0017, 정산 확정자 ≠ 판매 확정자)는 유지 | ADR-0099 |
| 정정 | `POST /sales-logs/{id}/settlement` | `settlement_amount`는 **서버 계산**(판매금액 − 수수료 − 운송비 − 기타공제). 요청 본문에서 제거하고 응답에 계산식 항목 포함 | EG-17 |
| 정정 | `GET /crop-cycles/{id}/profit-summary` | 응답에 `breakeven_qty_kg`, `breakeven_price_per_kg`, `target_gap`(실적 − 목표), 계산 불가 사유. 기준 `basis`별 계산 | ADR-0101, FR-PROFIT-09 |
| 정정 | `GET /crop-cycles/{id}/profit-summary` | 요청 필드명을 `profit_basis`로 통일(응답 `basis`는 호환 유지) | EG-25 |

### G. 마감·재오픈 (FR-AUTH-20·21·22, ADR-0102·0109)
| 변경 | 엔드포인트 | 내용 | 근거 |
|---|---|---|---|
| 정정 | `POST /crop-cycles/{id}/close-season` | **FARM_OWNER만** 실행(FARM_MANAGER는 `403`) | ADR-0102 |
| 정정 | `POST /close-periods/{id}/reopen` | 승인자는 **요청자와 달라야** 함(같으면 `403`). 승인자가 SYS_ADMIN이면 `reason` 필수. 농장주 단독 계정의 재오픈 경로 | ADR-0102, ADR-0109 |
| 정정 | `POST /farm-businesses/{id}/close-monthly` | 이전 월이 미마감이면 `409`(선행 조건) | AF-20 |
| 정정 | `GET /close-periods/reopen-requests?status=REQUESTED` | 응답에 대상 기간(`period_year_month`) 포함 | AF-22 |

### H. 권한 명칭 (Permission 매핑표 v1.10과 함께 확정)
- 신규 후보: `ACCOUNT_PASSWORD_RESET`(임시 발급, 대표자 한정), `FIELD_ASSIGN`(배정 지정·종료).
- 확정 대상: 시스템 관리자의 재오픈 승인(`CLOSE_PERIOD_REOPEN`, 승인 한정), 잠금 해제(SYS_ADMIN 전용).

## 0.0.14 v1.15 대비 변경 사항 (2026-10-05, 차단 항목 B1·B4·B6·B7 설계 — 제안, 승인 대기)
- **인증 응답 규칙(ADR-0081, 제안)**: 로그인 오류 401 `AUTH_INVALID`(계정 존재 여부와 무관한 같은 문구), 연속 5회 실패 후 423 `ACCOUNT_LOCKED`(15분), IP 분당 20회 초과 429 `RATE_LIMITED`. 리프레시 토큰은 사용 시 회전하며, 재사용되면 401 `REFRESH_REUSED`와 같은 계보 전체를 폐기한다.
- **사진 첨부 FR 명시(ADR-0087, 제안)**: `POST /work-logs/{id}/photos`의 FR-ID를 FR-WORK-10(신규 제안)으로 바꾼다. 파일은 jpeg·png·heic, 10MB 이하(초과 413, 형식 오류 415). 사진 취소 `POST /work-logs/{id}/photos/{photo_id}/cancel`(사유 필수)을 추가한다. 물리 삭제는 없다.
- **파일 제공(ADR-0084, 제안)**: `GET /files/{file_id}`를 추가한다. 연결된 레코드의 권한을 검사한 뒤 응답하며, 정적 공개 경로는 두지 않는다.
- **푸시 설정(ADR-0086, 제안)**: `GET /me/push-config`(VAPID 공개 키)를 추가한다. 구독은 기존 `POST/DELETE /me/push-subscriptions`를 쓴다.
- **필드 표기 정정**: 자재 입력 관련 행에서 `material_name`의 저장 위치를 `material_detail`로 명시한다(`input_usage`에는 없음).
- DDL 9(`009_draft_adr0081_0087.sql`)는 2026-11-04 live `farm_db`에 적용 완료됐다(이 줄은 v1.15 시점의 "미적용" 문구를 현행화한 것).

## 0.0.13 v1.14 대비 변경 사항 (2026-10-05, 점검기 잔여 정정)
- 인증 API 3종(`POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`)을 §14 표에 명시하고 FR-ID를 **FR-AUTH-13**(로그인 인증과 기능 인가 분리)으로 지정했다. 기존에는 본문 문장에만 있었다.
- 정정 API(`PATCH /equipment-usages/{id}`, `PATCH /labor-usages/{id}`)의 화면 연결은 화면설계 Core v1.15 SCR-WORK-01에 명시했다(FR-EQUIP-07, FR-LABOR-05).
- DDL 8(재오픈 요청 상태 열)은 2026-10-05 적용 완료로 바뀌었다.

## 0.0.12 v1.13 대비 변경 사항 (2026-10-05, 역할×권한 매트릭스 v1.8 승인 반영)
- **재오픈 요청 엔드포인트 추가**(ADR-0080, FR-AUTH-22): `POST /close-periods/{id}/reopen-requests`(권한 CLOSE_PERIOD_REOPEN_REQUEST: FARM_MANAGER·FARM_OWNER)와 `GET /close-periods/reopen-requests?status=REQUESTED`를 추가한다. 승인(`POST /close-periods/{id}/reopen`)은 대기 요청(REQUESTED)이 있을 때만 가능하며, 없으면 `409`. 요청 반려·취소는 두지 않는다(2026-09-30 결정 유지).
- 요청 상태는 DDL 8(`close_period.reopen_requested_at·reopen_requested_by·reopen_request_reason`)로 저장한다. DDL 8은 2026-10-05 적용 완료다.
- **역할×권한 매트릭스 v1.8 승인**(ADR-0079): 엔드포인트의 권한 코드는 매트릭스와 일치한다. FIELD_WORKER는 SCR-STORE-03·SALE-02·SETTLE-01·COST-01·HOME-PC-01·PROFIT-01·RISK-01 접근 불가.
- **추적 인용 보완**: FR-MATERIAL-06(상세코드 승격)은 POST-MVP 유예(ADR-0035), FR-EQUIP-04(정비 이력)는 범위 제외(ADR-0025). §6·§8에 명시한다.

## 0.0.11 v1.12 대비 변경 사항 (2026-10-05, Phase 3 설계 결정 반영)
- **농가 데이터 동의 엔드포인트 추가**(ADR-0074, BMD-0019, §14.1). 정책 조회·변경, 동의 부여, 철회, 이력 조회. 동의 기록은 기존 `farm_data_policy`·`consent_log`를 쓴다(DDL 변경 없음). 철회는 `revoked_at`을 가진 **새 행**으로 기록하고 부여 행은 고치지 않는다. 익명통계 집계 제외(FR-CONSENT-05·06)는 POST-MVP라 이 버전에 엔드포인트가 없다.
- **신규 Permission 코드 2개**: `CONSENT_VIEW`(조회), `CONSENT_MANAGE`(변경, FARM_OWNER만). Permission 매핑표 v1.7(Phase 6)에서 역할 매핑을 확정한다.
- **장비 투입 코드 필수**(ADR-0076, §8): `equipment_code_id`(EQUIPMENT_TYPE 상세)가 없으면 `422`. `equipment_name`은 직접 입력하지 않고 서버가 코드 명칭으로 채운다. 개별 기계 구분은 `extra_data.unit_label`(선택).
- **자재 대분류 고정 4종**(ADR-0077, §6): `material_type`은 SEED·FERTILIZER·PESTICIDE·OTHER만 허용한다. 그 밖의 값은 `422`. `material_detail_code_id`는 설계에서 입력하지 않는다.
- **안전재고 품목 키**(ADR-0077, §6): 요청은 `material_type`·`material_name`·`unit`을 받고, 서버가 `material_name_key`(공백 제거·소문자·반각 정규화)를 만든다. 같은 키·단위·시작일의 행이 있으면 `409`. 재고 조회 키도 `material_type`·`material_name_key`로 바꾼다.
- **DDL 상태 정정**: DDL 4(2026-10-05), DDL 5(2026-10-04), DDL 6(2026-10-05), DDL 7(2026-10-05)은 모두 실 DB 적용 완료다. "승인 후 유효", "제안 상태" 문구를 적용 완료로 바꿨다. §16에 DDL 4~7 이력을 추가했다.
- 절 번호 정정: 안전재고·자재 입력은 §6, 인력 단가는 §7이다(이전 ADR 본문의 §4 참조는 오기).

## 0.0.10 v1.11 대비 변경 사항 (2026-10-05, ADR-0072 초대 만료, ADR-0073 정산 잠금)
- 정산 확정(`POST /sales-logs/{id}/settlement`)과 정산 취소(`POST /settlements/{id}/cancel`)는 연결된 판매의 `sold_at`이 마감된 연월이면 `409 CLOSED_PERIOD`(ADR-0073). 기준은 판매일. 입금은 ADR-0070대로 입금일 기준 유지.
- 초대는 발송 후 6일 만료. `farm_business_invitation.expires_at`을 추가한다(DDL 6 적용 완료, ADR-0072). 발송 응답에 `expires_at` 포함. `accept`·`decline`은 만료된 `PENDING`에 대해 `status='EXPIRED'`로 바꾸고 `409 INVALID_STATE_TRANSITION`(메시지: 초대가 만료되었습니다). 목록 조회는 만료된 `PENDING`을 `EXPIRED`로 표시하되 행을 바꾸지 않는다. 만료 초대도 `cancel` 가능.
- 갭 G14(초대 만료) 종결.

## 0.0.9 v1.10 대비 변경 사항 (2026-10-05, ADR-0070 판매·입금 잠금, ADR-0071 초대 거절)
- 마감 잠금(ADR-0043)을 월마감 기준으로 확장한다(ADR-0070). 같은 연월에 발생일(`sold_at`, `paid_at`)이 속한 판매·입금 기록의 등록·수정·확정·취소·입금 수정·취소는 `409 CLOSED_PERIOD`. 재오픈하면 다시 쓸 수 있다. 정산(`settlement_log`) 잠금 여부는 확인 대기.
- `POST /invitations/{id}/decline` 추가(ADR-0071). 초대받은 사람만, `PENDING`일 때만. `DECLINED`, `responded_at`, `audit_log`. 소속·역할은 만들지 않는다. DDL 변경 없음(기존 `DECLINED` 상태 사용). 설계 갭 G13 종결.
- 갭 G14(초대 만료 시각 `expires_at` 없음, `EXPIRED` 상태 불가)를 기록한다. 만료 정책과 DDL은 별도 결정.

## 0.0.8 v1.9 대비 변경 사항 (2026-10-05, ADR-0069 월마감 농장 단위)
- 월마감 경로를 `POST /crop-cycles/{id}/close-monthly`에서 `POST /farm-businesses/{id}/close-monthly`로 바꾼다(요청 본문 `period_year_month`). 같은 연월의 농장 내 모든 작형 기록을 한 번에 잠근다(ADR-0043 잠금 범위 그대로).
- 시즌마감(`close-season`)과 재오픈(`/close-periods/{id}/reopen`)은 변경 없음. DDL 변경 없음(`close_period.crop_cycle_id`는 월마감에서 NULL).
- 화면설계 SCR-CLOSE-01의 API 갭 G12를 종결한다.

## 0.0.7 v1.8 대비 변경 사항 (2026-10-04, ADR-0066 안전재고, ADR-0067 인건비 단가 유형)
- 안전재고 기준 조회·등록·변경 엔드포인트 추가(§4). 신규 테이블 `material_safety_stock`은 DDL 5 적용 완료(2026-10-04).
- `GET /materials/stock`에 기준 대비 부족 여부(`safety_status`) 응답 추가.
- 인력 표준 단가는 SELF·FAMILY·HIRED만 대상. CONTRACTED는 거부(ADR-0067).
- 작업일지 인력 투입에 `pay_basis`(DAY·JOB) 추가. 농장 설정에 `labor_hours_per_day` 추가. 두 항목은 DDL 5 적용 완료(2026-10-04).
- DDL 5는 2026-10-04 적용 완료(`005_addendum_adr0066_0067.sql`).

## 0.0.6 v1.7 대비 변경 사항 (2026-10-04, 단계 E 배치 E2: 갭 G9 승인 반영)
- G9: `GET /work-logs`에 `sync_status` 쿼리 추가(`SYNC_FAILED` 등). 관리자 검토 큐(SCR-WORK-01)와 동기화 충돌 강조에 사용. 쿼리 보강만, 엔드포인트·DDL 변경 없음.

## 0.0.5 v1.6 대비 변경 사항 (2026-10-04, 단계 D: 설계 갭 G1·G2·G4·G5·G8 해소, ADR-0058 공통 규칙 적용)
- G1·G4: `GET /work-plans`에 `assignee_id`, `planned_date`, `from`, `to`, `status` 쿼리 추가(홈 "오늘 할 일", 캘린더). `crop_cycle_id`는 선택으로 바뀜.
- G2: `GET /crop-cycles`에 `crop_id` 쿼리 추가.
- G5: `POST /work-logs`에 `complete_plan` 추가, 완료 전이 규칙 확정(ADR-0064). `POST /work-logs/{id}/cancel`의 계획 역전 규칙 추가.
- G8: 현장 입력 오프라인 범위를 작업일지로 한정(ADR-0065). `POST /work-logs/sync` 외 동기화 엔드포인트는 추가하지 않는다.
- ADR-0058 공통 규칙(경로 접두사, 표준 오류, Idempotency-Key, updated_at)을 §0.5에 명세 수준으로 적용.
- ADR-0063 `GET /approvals/pending`은 v1.6 §18에서 반영 완료(변경 없음).

## 0.0.4 v1.4 대비 변경 사항 (2026-09-30, ADR-0057 행 단위 CRUD·취소 규칙)

- 모든 행 데이터 화면에 생성·조회·수정·취소 버튼을 두기로 하면서(ADR-0057), 취소(D) 엔드포인트를 추가했다. 표에서 **[v1.5]**로 표시한다.
- 취소 표시 컬럼이 없던 테이블(작물·필지·임대차·작업일지·비용·수확·입금)은 DDL 3(§16)으로 컬럼을 추가했다(2026-09-30 반영 완료).
- 마감 재오픈 요청은 반려·취소 기능을 두지 않는다(2026-09-30 확정).
- 기존 컬럼으로 처리하는 취소: 작업계획 CANCELLED, 표준단가 적용 종료, 역할 회수(신규 엔드포인트, DDL 불필요).

## 0.0.3 v1.3 대비 변경 사항 (2026-09-28, ADR-0054 2차 회신 반영)

- 정산확정(`SETTLEMENT_CONFIRM`) 역할에 ACCOUNT_MANAGER 추가(§12).
- 자재·인력·장비 사용 기록 정정 엔드포인트 3개 추가(§6~§8) — 자동 생성된 직접비와 자재 재고차감까지 한 트랜잭션에서 함께 갱신.
- 공동비용 배분 단위 재배분 엔드포인트 추가(§9) — `cost_log.allocation_group_id` DDL 변경(§16 DDL 2, 2026-09-29 반영 완료)에 의존.
- PRD v1.15 신규 FR 12건으로 FR-ID 열의 `ADR-0054` 표기를 교체.
- DDL 1(`farm_business_invitation.status`에 `CANCELLED`) 실 PostgreSQL 반영·검증 완료(§16).
- 새 엔드포인트는 **[v1.4]**로 표시한다.

## 0.0.2 v1.2 대비 변경 사항 (2026-09-28, ADR-0054 기록 정정·취소 정책 반영)

Task 4-A 와이어프레임 CRUD 검토에서 "삭제 대신 취소·정정"(ADR-0019) 원칙의 대체 수단이 일부 기록에 정의되지 않은 것을 발견해, ADR-0054로 정책을 확정하고 아래 엔드포인트를 추가했다. 새 엔드포인트는 표에서 **[v1.3]**으로 표시한다.

| 패턴(ADR-0054) | 추가/변경 엔드포인트 | 절 |
|---|---|---|
| A 상태 취소 | `POST /sales-logs/{id}/cancel`, `POST /settlements/{id}/cancel`, `POST /invitations/{id}/cancel` | §11, §12, §14 |
| B 마감 전 수정+감사이력 | `PATCH /sales-logs/{id}`(PENDING만), `PATCH /payments/{id}`, `PATCH /cost-logs/{id}`(수기 등록분만), `PATCH /harvest-logs/{id}` | §9~§12 |
| C 유효기간 버전관리 | `POST /labor/standard-rates` 동작 보강(직전 단가 행 자동 종료) | §7 |
| 입금 초과 | `POST /settlements/{id}/payments`·`PATCH /payments/{id}`: 초과 시 저장 허용 + 경고 + `audit_log` | §12 |

- Permission: `SALES_CANCEL`·`SETTLEMENT_CANCEL` 신설(FARM_OWNER 전용), `SALES_CONFIRM`·`SETTLEMENT_CONFIRM` 역할 배정(FARM_OWNER, SALES_MANAGER) 명시 → Permission 매핑표 v1.3.
- DDL: `farm_business_invitation.status`에 `CANCELLED` 추가 — DDL 1로 적용 완료(§16, 2026-09-28).

## 0.0.1 v1.1 대비 변경 사항 (2026-09-28, Task 4-A 화면 설계 중 발견분 반영)

- §8(DOM-08 장비 관리) `GET /equipment/cost-summary`에 `equipment_code_id`·기간 그룹핑 파라미터 추가 — Task 4-A에서 DOM-08 전용 화면(`SCR-EQUIP-01`, 장비 단위 비용 현황)이 필요해짐에 따른 보강. 스키마·Permission 변경 없음
- FR-EQUIP-03(장비비 세부 구성 집계)의 실제 구현 방법을 ADR-0053으로 확정 — `code_detail` 계층 확장(신규 컬럼 없음)으로 명시

## 0.0 v1.0 대비 변경 사항 (2026-09-28, 확인사항 7건 회신 반영)

1. `code_detail` 이력은 `audit_log` 재사용으로 확정(§1)
2. `FIELD_VIEW` Permission 신설(Permission 매핑표 v1.2), 필지 조회 엔드포인트를 여기로 이관(§2)
3. `work_plan` 예외작업 컬럼 추가 없이 확정 — FR-PLAN-03은 애초에 계획이 없는 작업이라 `work_log.is_exception_work`로 이미 충족됨을 재확인, 참조를 `POST /work-logs`로 정정(§4/§5)
4. `material_stock_txn`(자재 재고), `labor_rate_standard`(인력 표준단가) 2개 테이블을 Task 1 DDL에 addendum으로 추가하고 실제 PostgreSQL에 반영 확인, FR-MATERIAL-04·FR-LABOR-04 엔드포인트 완성(§6/§7)
5. `/me/notifications`를 DOM-19 단일 엔드포인트로 확정(§14)
6. `profit_summary` 재계산을 자동 트리거 방식으로 확정, 수동 엔드포인트는 관리자용 백업으로 재정의(§13)
7. Core 판매 잔여수량은 집계쿼리 방식으로 확정, 저장 컬럼 도입하지 않음(§11)

## 0. 공통 규칙

- 인증: `POST /auth/login`(휴대폰번호+비밀번호) → Access/Refresh Token(ADR-0020) 발급. `POST /auth/refresh`, `POST /auth/logout`. [INFERENCE] 이 3개는 특정 FR이 지정한 엔드포인트가 아니라 ADR-0020/FR-AUTH-13(인증·인가 분리)을 실제로 동작시키는 데 필요한 기반 엔드포인트다.
- 모든 쓰기 요청은 `Authorization` 헤더의 사용자 기준으로 **역할 ∩ 계정범위(farm_business_id) ∩ Data Scope ∩ 업무상태**(ADR-0031) 순으로 인가를 검사한다. 계정범위(자신이 속하지 않은 `farm_business_id`)에서 걸리면 무조건 `403`이며, Data Scope 단계까지 가지 않는다.
- 마감 잠금(ADR-0043): `close_period`에 해당 연월/작형이 잠겨 있으면 쓰기 요청은 `409 Conflict`와 함께 재오픈 절차 안내를 반환한다(FR-WORK-09). 아래 도메인별 표에는 이 공통 동작을 반복 기재하지 않는다. 판매·입금 기록은 발생일(`sold_at`, `paid_at`)이 마감 연월에 속하면 같은 규칙을 따른다(ADR-0070). 정산 확정·취소는 연결된 판매의 판매일(`sold_at`) 기준이다(ADR-0073).
- 삭제(`DELETE`) 엔드포인트는 업무 기록에 대해 존재하지 않는다(ADR-0019/FR-AUTH-05, 예외: 본인 기기 푸시 구독 해제). 모든 "삭제"는 `is_active=false`, 상태값 전환(취소), 마감 전 수정, 유효기간 버전관리 중 하나로 처리한다(ADR-0054).
- 정정 공통 규칙(ADR-0054 패턴 A·B): 요청 본문에 `reason`(필수)을 받고, 서버가 `audit_log`(entity_type=대상 테이블명, action_type=`UPDATE`|`CANCEL`, before_value/after_value JSONB, reason, performed_by)를 자동 기록한다. 마감 잠금 대상이면 `409`. 결과는 `profit_summary` 자동 재계산 대상이다(§13).
- **취소(D) 공통 규칙(ADR-0057)** **[v1.5]**: 취소는 삭제가 아니다. 취소 엔드포인트는 모두 `reason`(필수)을 받고 `audit_log`를 남기며, 마감 기간이면 `409`, 되돌릴 수 없다. 취소된 행은 모든 집계(비용·손익·판매가능수량·재고·KPI)에서 빠지고, 목록 조회는 기본적으로 취소 행을 제외한다(`?include_cancelled=true`로 포함). 권한은 해당 기록의 수정 권한과 같고, FIELD_WORKER는 본인 작성분만 취소한다.
- **기존 엔드포인트로 처리하는 취소(D)** **[v1.5]**: 기준코드·표준작업코드 = `PATCH`로 is_active=false, 품종 = `PATCH`로 review_status=DEPRECATED, 외부데이터 소스 = `PATCH`로 review_status=PROHIBITED, 작형 = `POST /crop-cycles/{id}/transitions`(CANCELLED), 판매·정산·초대 = 각 `/cancel`(ADR-0054), 자재·인력·장비 사용 = 수량·시간 0 정정(ADR-0054), 자재 재고 = ADJUSTMENT 상쇄, 마감 = 재오픈 요청(FR-AUTH-22).
- 경고 응답 형식: 저장은 성공하되 주의가 필요한 경우 `2xx` 응답 본문에 `warnings: [{code, message, detail}]`를 포함한다(예: `PAYMENT_EXCEEDS_SETTLEMENT`).
- 표의 "응답 필드" 열은 Task 1 테이블 컬럼과의 대응을 표시한다. `[GAP]`은 대응되는 컬럼이 없다는 뜻이다.

---

### 0.5 단계 D 공통 규칙 (ADR-0058, ADR-0064, ADR-0065)

**0.5.1 경로 접두사**: 모든 경로는 `/api/v1` 접두사를 가진다. 본 명세는 가독성을 위해 접두사를 생략해 표기한다. 리소스 명칭과 경로는 현행을 유지한다(ADR-0059).

**0.5.2 표준 오류 응답**: 모든 4xx·5xx는 `{"error_code", "message", "field_errors", "correlation_id"}` 형식이다. `field_errors`는 `[{"field", "code", "message"}]`다. 주요 오류 코드: `VALIDATION_FAILED`(400), `PERMISSION_DENIED`(403), `NOT_FOUND`(404), `CLOSED_PERIOD`(409), `INVALID_STATE_TRANSITION`(409), `CONCURRENT_UPDATE`(409), `IDEMPOTENCY_CONFLICT`(409), `INVALID_QUERY`(400). **[v1.26, ADR-0160]** 인증 실패: `AUTH_REQUIRED`(401, 토큰 없음·변조), `TOKEN_EXPIRED`(401, Access Token 만료 — 프런트는 이 코드일 때만 refresh 시도). **[ADR-0165]** `CONFLICT`(409, 일반 충돌·중복), `UNPROCESSABLE`(422, 의미상 처리 불가), `PASSWORD_CHANGE_REQUIRED`(403, 임시 비밀번호 변경 전).

**0.5.3 Idempotency-Key와 낙관적 잠금 대상**: 아래 금전·승인 API는 `Idempotency-Key` 헤더를 필수로 받고, 같은 키의 재전송은 최초 응답을 그대로 돌려준다. 수정 요청(PATCH·PUT)은 조회 시점의 `updated_at`을 함께 보내야 하며, 값이 다르면 `409 CONCURRENT_UPDATE`를 돌려준다. **[v1.26, ADR-0157]** 키는 클라이언트가 만든 128자 이하 문자열(UUID v4 권장)이며 사용자·메서드·경로와 묶여 `idempotency_key` 테이블에 48시간 보관된다. 같은 키로 본문이 다르거나 처리가 아직 끝나지 않았으면 `409 IDEMPOTENCY_CONFLICT`, 키가 없으면 `400`, 4xx 검증·권한 오류는 저장하지 않아 같은 키로 수정해 다시 보낼 수 있다.

| 구분 | 엔드포인트 |
|---|---|
| 판매 | `POST /sales-logs`, `POST /sales-logs/{id}/confirm`, `POST /sales-logs/{id}/cancel`, `PATCH /sales-logs/{id}` |
| 정산 | `POST /sales-logs/{id}/settlement`, `POST /settlements/{id}/payments`, `POST /settlements/{id}/cancel`, `PATCH /payments/{id}` |
| 마감 | `POST /farm-businesses/{id}/close-monthly`, `POST /crop-cycles/{id}/close-season`, `POST /close-periods/{id}/reopen-requests`, `POST /close-periods/{id}/reopen` |
| 비용 | `POST /cost-logs/allocations`, `PUT /cost-logs/allocations/{allocation_group_id}` |
| Extended 승인(참고) | `POST /quality-grade-changes/{history_id}/approve`, `POST /inventory-txns/{id}/approve` (Extended §0 참조) |

**0.5.4 완료 전이(ADR-0064)**: `POST /work-logs`에 `complete_plan`(boolean, 기본 false)을 둔다. `true`이고 `work_plan_id`가 있으면 계획 상태를 `COMPLETED`로 바꾼다. 허용 시작 상태는 `PLANNED`, `DELAYED`이며, 그 밖의 상태에서는 `409 INVALID_STATE_TRANSITION`을 돌려준다. 상태 변경은 `work_plan_history`와 `audit_log`에 기록한다. `POST /work-logs/{id}/cancel`로 취소할 때, 계획이 이 기록으로 `COMPLETED`였고 같은 계획에 남은 실적이 없으면 계획을 `PLANNED`로 되돌린다.

**0.5.5 오프라인 범위(ADR-0065)**: 오프라인 임시 저장과 동기화는 작업일지(`work_log`)만 대상이다(`POST /work-logs/sync`). 수확·생육·병해충·재해·폐기·비용 입력은 온라인 전용이다.

## 1. DOM-01 기준정보 관리

| Method | Path | FR-ID | Permission | 요청/응답 필드(→ 테이블) | 비고 |
|---|---|---|---|---|---|
| GET | `/code-categories?group=` | FR-MASTER-06/07 | CODE_MASTER_VIEW | → `code_category.*` | group 예: CROP_CATEGORY/COST_CATEGORY/UNIT_TYPE/WORK_AREA/GROWTH_STAGE |
| POST | `/code-categories` | FR-MASTER-07 | CODE_MASTER_MANAGE | category_group, category_code, category_name, description? → `code_category` | description은 선택(ADR-0116) |
| PATCH | `/code-categories/{id}` | FR-MASTER-07 | CODE_MASTER_MANAGE | category_name, description?, is_active? → `code_category` | category_group(코드)은 수정 불가 필드로 차단(ADR-0113). description·is_active는 선택(ADR-0116) |
| GET | `/code-details?category_id=` | FR-MASTER-04/06 | CODE_MASTER_VIEW | → `code_detail.*`(parent_detail_id 포함) | |
| POST | `/code-details` | FR-MASTER-01/07/08/09/10 | CODE_MASTER_MANAGE | category_id, parent_detail_id?, detail_code, detail_name → `code_detail` | detail_code는 생성 후 불변(FR-MASTER-05) |
| PATCH | `/code-details/{id}` | FR-MASTER-01/05 | CODE_MASTER_MANAGE | detail_name, review_status, is_active → `code_detail` | detail_code는 수정 불가 필드로 차단 |
| GET | `/code-details/{id}/history` | FR-MASTER-04 | CODE_MASTER_VIEW | → `audit_log`(entity_type='code_detail') | 확정(2026-09-28): 전용 이력 테이블 신설 없이 `audit_log` 재사용 — 기준정보 수정은 관리자 한정·저빈도라 정정 UX 전용 테이블(ADR-0045류)이 불필요하다고 판단 |
| GET / POST / PATCH | `/work-codes`, `/work-codes/{id}` | FR-MASTER-01, ADR-0047 | CODE_MASTER_MANAGE | work_code, work_area_detail_id, growth_stage_detail_id, work_name → `work_code` | |
| GET / POST / PATCH | `/crops`, `/crops/{id}` | FR-MASTER-01/09 | CODE_MASTER_MANAGE | crop_code, category_detail_id, name → `crop_master` | |
| POST | `/crops/{id}/cancel` **[v1.5]** | FR-MASTER-01, FR-AUTH-25 | CODE_MASTER_MANAGE | reason(필수) → cancelled_at·cancelled_by·cancel_reason + `audit_log` | DDL 3(§16) 반영 완료. 취소되지 않은 작형이 참조하면 `409`. 신규 선택 목록에서 제외 |
| POST | `/varieties/{id}/cancel` **[v1.17]** | FR-MASTER-02/09 | CODE_MASTER_MANAGE | reason(필수) → 품종 사용 종료(취소 표시) | B-05 |
| GET / POST / PATCH | `/crops/{crop_id}/varieties`, `/varieties/{id}` | FR-MASTER-02 | CODE_MASTER_MANAGE | variety_code, confidence_level, review_status, attributes → `crop_variety` | |
| GET | `/data-sources` | FR-MASTER-03 | DATA_SOURCE_MANAGE | → `data_source_registry.*` | `[REVIEW_REQUIRED]` 이 테이블의 홈 도메인은 DOM-20(Extended)이지만 FR-MASTER-03이 Core로 태깅되어 있어 API를 지금 만든다. Task 3-B에서 FR-DATASRC-01/02가 같은 엔드포인트를 재사용한다 |
| POST | `/data-sources` | FR-MASTER-03 | DATA_SOURCE_MANAGE | source_org, source_name, license_type, usage_scope → `data_source_registry` | |

---

## 2. DOM-02 농장·필지 관리

| Method | Path | FR-ID | Permission | 요청/응답 필드 | 비고 |
|---|---|---|---|---|---|
| GET | `/fields?farm_business_id=` | FR-FIELD-01 | FIELD_VIEW | → `field.*` | 확정(2026-09-28): Permission 매핑표 v1.2에 `FIELD_VIEW` 신설, 조회를 `FIELD_UPDATE`에서 분리 |
| POST | `/fields` | FR-FIELD-01/05 | FIELD_CREATE | name, location, address?, lot_number?, area_m2, soil_type, irrigation_type, drainage_type?(GOOD/FAIR/POOR), ownership_type → `field` | `field_code`는 서버가 자동 채번(FR-FIELD-05)해 응답에 포함. **[v1.26]** `drainage_type`(배수상태) 추가 |
| PATCH | `/fields/{id}` | FR-FIELD-02/03 | FIELD_UPDATE | name, location, address?, lot_number?, ownership_type, drainage_type?, owner_id?, reason(owner_id 변경 시 필수) → `field` | farm_business 변경 이력이 과거 crop_cycle에 영향 없음(FR-FIELD-03, 애플리케이션 로직). **[v1.26]** `owner_id` 변경은 FARM_OWNER·SYS_ADMIN만(그 외 `403`), 새 소유자는 같은 계정의 활성 구성원이어야 함(`422`), `audit_log` 전후값 기록 |
| POST | `/fields/{id}/cancel` **[v1.5]** | FR-FIELD-02, FR-AUTH-25 | FIELD_UPDATE | reason(필수) → cancelled_at·cancelled_by·cancel_reason + `audit_log` | DDL 3(§16) 반영 완료. 진행 중 작형(PLANNED/IN_PROGRESS/HARVESTED)이 있으면 `409` |
| GET | `/fields/{id}/plots` **[v1.26]** | FR-FIELD-02, FR-CYCLE-04 | FIELD_VIEW | → `field_plot.*`(취소 제외, `?include_cancelled=true`로 포함) | ADR-0156. FIELD_WORKER는 담당 필지만 |
| POST | `/fields/{id}/plots` **[v1.26]** | FR-FIELD-02 | FIELD_CREATE | plot_code, plot_name?, area_m2 → `field_plot` | 필지 안에서 plot_code 유일(`409`), 구획 면적 합 ≤ 필지 면적(`422`), area_m2 ≤ 0 `400` |
| PATCH | `/plots/{id}` **[v1.26]** | FR-FIELD-02, FR-AUTH-25 | FIELD_UPDATE | plot_name?, area_m2?, reason(필수) → `field_plot` + `audit_log` | plot_code는 수정 불가. 면적을 줄여 소속 작형 면적 합보다 작아지면 `422` |
| POST | `/plots/{id}/cancel` **[v1.26]** | FR-FIELD-02, FR-AUTH-25 | FIELD_UPDATE | reason(필수) → cancelled_at·cancelled_by·cancel_reason + `audit_log` | 진행 중 작형(PLANNED/IN_PROGRESS/HARVESTED)이 있으면 `409`. 취소된 구획 코드는 다시 쓸 수 있음 |
| GET | `/fields/{id}/lease-contracts` | FR-FIELD-04 | FIELD_LEASE_MANAGE | → `field_lease_contract.*` | |
| POST | `/fields/{id}/lease-contracts` | FR-FIELD-04 | FIELD_LEASE_MANAGE | lessor_name, contract_start_date, contract_end_date, rent_amount → `field_lease_contract` | |
| PATCH | `/lease-contracts/{id}` | FR-FIELD-04 | FIELD_LEASE_MANAGE | is_renewed, contract_end_date → `field_lease_contract` | |
| POST | `/lease-contracts/{id}/cancel` **[v1.5]** | FR-FIELD-04, FR-AUTH-25 | FIELD_LEASE_MANAGE | reason(필수) → cancelled_at·cancelled_by·cancel_reason + `audit_log` | DDL 3(§16) 반영 완료. |

---

## 3. DOM-03 작형 관리

| Method | Path | FR-ID | Permission | 요청/응답 필드 | 비고 |
|---|---|---|---|---|---|
| POST | `/crop-cycles` | FR-CYCLE-01/02/04/05/07/08 | CROP_CYCLE_CREATE | field_id, field_plot_id?, season_year, crop_id, variety_id, cultivation_type, target_harvest_qty?, target_revenue_amount? → `crop_cycle` | `crop_cycle_id`는 서버가 ADR-0050 규칙으로 조합·생성(응답에 포함). 순번 중복(FR-CYCLE-02)·기간·면적 중복(FR-CYCLE-05)은 서버 검증 후 `409`. **[v1.26]** `field_plot_id` 지정 시 구획 안에서 중복 검증, 구획 면적 초과 `422`, `crop_cycle.plot_code`는 서버가 구획 코드로 채움 |
| GET | `/crop-cycles?status=&field_id=` | FR-CYCLE-06 | CROP_CYCLE_VIEW | → `crop_cycle.*` | 실패·취소 작형도 상태값으로 조회됨(삭제 없음) **[v1.7]** G2 쿼리 추가: `crop_id`(작물 필터). |
| GET | `/crop-cycles/{id}` | — | CROP_CYCLE_VIEW | → `crop_cycle.*` | |
| PATCH | `/crop-cycles/{id}` | FR-CYCLE-07 | CROP_CYCLE_UPDATE | target_harvest_qty, target_revenue_amount → `crop_cycle` | 계획 확정 전까지만 수정 가능(업무상태 제한) |
| POST | `/crop-cycles/{id}/transitions` | FR-CYCLE-03 | CROP_CYCLE_UPDATE | new_status, reason → `crop_cycle.status` + `crop_cycle_history` 신규 행 | |
| GET | `/crop-cycles/{id}/history` | FR-CYCLE-03 | CROP_CYCLE_VIEW | → `crop_cycle_history.*` | |

---

## 4. DOM-04 작업계획 관리

| Method | Path | FR-ID | Permission | 요청/응답 필드 | 비고 |
|---|---|---|---|---|---|
| POST | `/work-plans` | FR-PLAN-01 | WORK_PLAN_CREATE | crop_cycle_id, work_code_id, planned_date, target_quantity, expected_cost_amount, assignee_id → `work_plan` | 정정(2026-09-28): FR-PLAN-03("계획 없이 발생한 긴급·예외 작업")은 정의상 `work_plan` 행이 없는 케이스라 이 엔드포인트와 무관 — §5 `POST /work-logs`로 참조 이동. 컬럼 추가 없음 |
| GET | `/work-plans?crop_cycle_id=` | — | WORK_PLAN_VIEW | → `work_plan.*` | **[v1.7]** G1·G4 쿼리 확정: `assignee_id`(FIELD_WORKER는 본인 계획만, 생략 시 본인), `planned_date=YYYY-MM-DD`(홈 오늘 할 일), `from`·`to`(캘린더), `status`. `crop_cycle_id`는 선택이며 생략 시 Data Scope 안의 전체를 조회한다. 잘못된 파라미터는 400 `INVALID_QUERY`. |
| PATCH | `/work-plans/{id}` | FR-PLAN-02 | WORK_PLAN_UPDATE | planned_date, target_quantity, expected_cost_amount → `work_plan` + `work_plan_history` 자동 기록 | |
| POST | `/work-plans/{id}/cancel` **[v1.5]** | FR-PLAN-02, FR-AUTH-25 | WORK_PLAN_UPDATE | reason(필수) → `work_plan.status='CANCELLED'` + `work_plan_history`(reason) | 기존 컬럼. COMPLETED면 `409`. 미진행 알림(FR-PLAN-06) 대상에서 제외 |
| POST | `/work-plans/{id}/reassign` | FR-PLAN-05 | WORK_PLAN_REASSIGN | new_assignee_id, reason → `work_plan.assignee_id` + `work_plan_history`(changed_field='assignee_id', reason) | work_log 작성자는 변경하지 않음(ADR-0051) |
| GET | `/work-plans/{id}/history` | FR-PLAN-02/05 | WORK_PLAN_VIEW | → `work_plan_history.*` | |
| GET | `/work-plans/kpi?crop_cycle_id=` | FR-PLAN-04 | WORK_PLAN_VIEW | 작업완료율/지연율/적기준수율 ← `work_plan`+`work_log` 집계 | 파생 지표, 저장 컬럼 없음(쿼리 시 계산) |
| GET | `/work-plans/overdue` | FR-PLAN-06 | WORK_PLAN_VIEW | planned_date < 오늘 AND 대응 work_log 없음 AND status not in (COMPLETED,CANCELLED) | 배치 잡이 이 조건으로 `notification_log` 행 생성 + `push_subscription`으로 발송(ADR-0052). REST 엔드포인트라기보다 배치 트리거 |

---

## 5. DOM-05 모바일 작업일지

| Method | Path | FR-ID | Permission | 요청/응답 필드 | 비고 |
|---|---|---|---|---|---|
| POST | `/work-logs` | FR-WORK-01/02, FR-PLAN-03 | WORK_LOG_CREATE | crop_cycle_id, work_plan_id?, work_code_id, log_date, is_exception_work, details, actual_qty?, actual_unit?, client_temp_id → `work_log` | 정정(2026-09-28): 예외작업(FR-PLAN-03)은 `work_plan_id`를 NULL로 두고 `is_exception_work=true`로 등록 — 기존 컬럼으로 충족, 스키마 변경 없음 **[v1.7]** ADR-0064: `complete_plan`(기본 false). `true`이고 `work_plan_id`가 있으면 계획을 `COMPLETED`로 전이(PLANNED·DELAYED만 허용, 그 밖은 409). 현장 "작업 완료 기록"은 `true`, "계획 없이 작업 기록"과 중간 기록은 `false`. **[v1.22]** `actual_qty`/`actual_unit`은 선택, 계획(`work_plan.target_quantity`/`target_unit`)과 같은 단위 권장(CG-09) — DDL 13 적용 전까지는 저장할 컬럼이 없었다(ADR-0147이 사후 정식화) |
| POST | `/work-logs/sync` | FR-WORK-03/04 | WORK_LOG_CREATE | work_log[] (client_temp_id 포함 배치) → `work_log` bulk upsert | user+crop_cycle+work_date+work_type+client_temp_id 기준 중복 검증, 충돌 시 `sync_status='SYNC_FAILED'`로 저장 후 관리자 검토 큐로 이동 **[v1.7]** ADR-0065: 오프라인 동기화 대상은 작업일지뿐이다. **[v1.22]** ADR-0148: 값 충돌(필드가 로컬 제출값과 서버 현재값이 다름)이면 그 필드만 `work_log.sync_conflict_data`에 `{필드명:{local,server}}`로 기록한다(DDL 13). 단순 4xx 검증 실패는 값 충돌이 아니므로 기록하지 않음 |
| GET | `/work-logs?crop_cycle_id=&log_date=&sync_status=` | FR-WORK-05 | WORK_LOG_VIEW | → `work_log.*` (work_plan_id로 계획 대비 실적 조인) | **[v1.8]** G9: `sync_status`(예: `SYNC_FAILED`) 쿼리 추가 — 관리자 검토 큐. **[v1.22]** SCR-WORK-01 필터에 실제 배선(ADR-0146) |
| GET | `/work-logs/{id}` | — | WORK_LOG_VIEW | → `work_log.*`(actual_qty/actual_unit/sync_conflict_data 포함) | |
| PATCH | `/work-logs/{id}` | FR-WORK-06(관리자)/FR-WORK-07(본인) | WORK_LOG_UPDATE | details, category, extra_data + change_reason(필수) → `work_log` + `work_log_history` | Data Scope=ALL_FARM(FARM_OWNER/MANAGER)은 제한 없음, ASSIGNED_FIELDS(FIELD_WORKER)는 `created_by=현재사용자` 추가 검증(Task 2 §2.2 해석B). 마감된 기간이면 `409`(FR-WORK-09). `actual_qty`/`actual_unit`은 이 엔드포인트의 수정 대상이 아니다 — 충돌 중인 값은 `resolve-conflict`로만 바뀐다(ADR-0148) |
| POST | `/work-logs/{id}/resolve-conflict` **[v1.22]** | FR-WORK-06(관리자) | WORK_LOG_UPDATE | resolution(`KEEP_LOCAL`\|`KEEP_SERVER`, 필수), reason? → `sync_conflict_data`의 필드를 택한 값으로 `work_log`에 반영, `sync_status='SYNCED'`, `sync_conflict_data=NULL` + 필드별 `work_log_history` + `audit_log` | ADR-0148. `sync_conflict_data`가 이미 NULL이면 `409`. 관리자 전용(SCR-WORK-01) — ADR-0065 "해결은 PC에서"를 실제로 채우는 엔드포인트 |
| POST | `/work-logs/{id}/cancel` **[v1.5]** | FR-WORK-06/07, FR-AUTH-25 | WORK_LOG_UPDATE | reason(필수) → cancelled_at·cancelled_by·cancel_reason + `audit_log` | DDL 3(§16) 반영 완료. 한 트랜잭션: 소속 사용기록에서 생긴 `cost_log`(DIRECT) 취소 + 자재 재고차감 ADJUSTMENT(+) 복원. FIELD_WORKER는 본인 작성분만 **[v1.7]** ADR-0064 역전: 계획이 이 기록으로 COMPLETED였고 같은 계획에 취소되지 않은 실적이 없으면 PLANNED로 복귀, 이력·감사 기록. |
| GET | `/work-logs/{id}/history` | FR-WORK-08 | WORK_LOG_VIEW | → `work_log_history.*` | |
| POST | `/work-logs/{id}/photos` **[v1.16]** | FR-WORK-10(신규 제안, ADR-0087) | WORK_LOG_CREATE(본인 작성분, 마감 전) | file(jpeg·png·heic, 10MB 이하), description, channel(`MOBILE`\|`PC`, **[v1.24]** 필수) → `work_log_photo`(file_url은 상대 키, ADR-0084; upload_channel, DDL 14). 작업일지당 전체 최대 5장 | **[v1.16]** 6번째 사진은 409. 10MB 초과 413, 형식 오류 415. 기존 `[INFERENCE]` 표기(FR 없음)는 FR-WORK-10으로 해소. **[v1.24]** channel='PC'이고 활성 PC 채널 사진이 이미 3장이면 `409 PC_PHOTO_LIMIT`(ADR-0150). PC는 마감 전 기록이면 본인 작성분 제한 없이 등록 가능(관리자 화면이므로) |
| GET | `/work-logs/{id}/photos` **[v1.23]** | FR-WORK-10 | WORK_LOG_VIEW | → `work_log_photo.*`(취소 제외) 목록: file_id, description, upload_channel(**[v1.24]**), created_at, created_by | ADR-0149. SCR-WORK-01이 이 목록을 그려 PC에서 사진을 조회한다(PhotoReviewModal, ADR-0150). 실제 파일은 응답의 file_id로 `GET /files/{file_id}` 재호출 |
| POST | `/work-logs/{id}/photos/{photo_id}/cancel` **[v1.16]** | FR-WORK-10 | WORK_LOG_CREATE(본인 작성분, 마감 전) | reason(필수) → `work_log_photo.cancelled_at`·`cancelled_by`·`cancel_reason`(DDL 9) + `audit_log` | ADR-0087. 물리 삭제 없음(ADR-0019). 마감된 기간은 `409`. 취소된 사진은 목록에서 제외 |
| GET | `/files/{file_id}` **[v1.16]** | 연결 레코드의 FR(예: FR-WORK-10, FR-GROW-01, FR-DISASTER-01) | 연결 레코드의 조회 권한 | → 파일 바이너리. 권한 없으면 403 또는 404 | ADR-0084. 정적 공개 경로 없음. 상대 키는 응답에 노출하지 않음. **[v1.26, ADR-0157]** file_id = 사진 행 기본키 UUID(작업일지·관찰·증빙 사진 3개 테이블에서 조회), 취소된 사진은 404 |
| GET | `/me/push-config` **[v1.16]** | FR-PLAN-06 | (본인) | → `vapid_public_key` | ADR-0086. 비공개 키는 서버 밖으로 나가지 않음 |

---

## 6. DOM-06 자재 투입 관리

> **[v1.14] 추적 인용**: FR-MATERIAL-06(상세코드 채번·Seed 확정)은 POST-MVP 유예다(ADR-0035). 자재 상세는 자유텍스트이며 대분류는 고정 4종이다(ADR-0077). 이 절에 엔드포인트는 두지 않는다.

| Method | Path | FR-ID | Permission | 요청/응답 필드 | 비고 |
|---|---|---|---|---|---|
| POST | `/work-logs/{id}/materials` | FR-MATERIAL-01/02, FR-MATERIAL-05 | MATERIAL_CREATE | material_type(SEED·FERTILIZER·PESTICIDE·OTHER 고정), quantity, unit, unit_price_type, material_name(자유텍스트) → `input_usage`+`material_detail`(+`fertilizer_detail`/`pesticide_detail`) | **[v1.13]** `material_type`이 4종 밖이면 `422`(ADR-0077). `material_detail_code_id`는 입력하지 않는다. 자재비(`total_cost_amount`)는 서버가 계산 후 `cost_log` 행 자동 생성(FR-MATERIAL-03) |
| GET | `/work-logs/{id}/materials` | — | MATERIAL_VIEW | → `input_usage.*`+`material_detail.*` | |
| PATCH | `/material-usages/{id}` **[v1.4]** | FR-MATERIAL-07 | MATERIAL_CREATE | quantity, unit, unit_price_type, unit_price_amount + reason(필수) → `input_usage`(total_cost_amount 재계산) + 연결 `cost_log`(source_table='input_usage') 금액 + `material_stock_txn`(USAGE_DEDUCTION, related_input_usage_id) 수량 + `audit_log` | 한 트랜잭션. 수정 범위는 상위 작업일지 규칙(FR-WORK-06/07: FIELD_WORKER는 본인 작성 작업일지만). 품목 자체가 틀린 행은 quantity=0으로 정정 후 올바른 행을 새로 추가(ADR-0054). 자재 품목·유형은 수정 불가 |
| GET | `/materials/cost-summary?crop_cycle_id=` | FR-MATERIAL-03 | MATERIAL_VIEW | ← `input_usage`+`cost_log` 집계 | |
| GET | `/materials/stock?farm_business_id=&material_type=&material_name_key=` | FR-MATERIAL-04 | MATERIAL_MANAGE | 잔여재고=Σtxn_qty ← `material_stock_txn` 집계(txn_type별 합산, 저장 컬럼 아님) | 해결(2026-09-28): Task 1 DDL addendum으로 `material_stock_txn` 신설, 실제 PostgreSQL 반영 확인 완료 **[v1.9]** ADR-0066: 응답에 기준 대비 부족 여부 `safety_status`(OK·LOW·UNIT_CHECK) 포함. 기준이 없으면 `NO_BASELINE`. |
| GET | `/materials/safety-stocks?farm_business_id=&material_type=` | ADR-0066, FR-MATERIAL-08 | MATERIAL_MANAGE | → `material_safety_stock.*` 유효 행(material_type, material_name, material_name_key, unit, min_qty) | DDL 5·7 적용 완료 |
| POST | `/materials/safety-stocks` | ADR-0066, FR-MATERIAL-08, ADR-0077 | MATERIAL_MANAGE | farm_business_id, material_type(4종 고정), material_name(자유텍스트), unit, min_qty, effective_start_date → `material_safety_stock`(material_name_key 서버 생성) | **[v1.13]** 같은 키(material_type+material_name_key+unit)의 직전 행 effective_end_date 자동 종료(ADR-0054 C 패턴). 같은 시작일 중복은 `409`. DDL 5·7 적용 완료 |
| PATCH | `/materials/safety-stocks/{id}` | ADR-0066, FR-MATERIAL-08 | MATERIAL_MANAGE | min_qty, reason(필수) → 새 행 생성 + 이전 행 종료. 기존 행은 수정하지 않는다 | `audit_log` 기록. 품목 키는 바꿀 수 없다(바꾸려면 새 기준 등록). DDL 5·7 적용 완료 |
| POST | `/materials/stock` | FR-MATERIAL-04 | MATERIAL_MANAGE | farm_business_id, material_type(4종 고정), material_name, txn_type(PURCHASE/INBOUND/USAGE_DEDUCTION/ADJUSTMENT/DISPOSAL), txn_qty, unit_price_amount, txn_date → `material_stock_txn` | `input_usage` 생성 시 서버가 `USAGE_DEDUCTION` 행을 자동 삽입해 `related_input_usage_id`로 연결 |

---

## 7. DOM-07 인력 관리

| Method | Path | FR-ID | Permission | 요청/응답 필드 | 비고 |
|---|---|---|---|---|---|
| POST | `/work-logs/{id}/labor` | FR-LABOR-01 | LABOR_CREATE | worker_id?, labor_type, paid_yn, work_hours, work_days, unit_rate_amount → `labor_usage` | 현금/경영원가 이중산출(FR-LABOR-03)은 서버가 `cash_cost_amount`/`management_cost_amount` 동시 계산 **[v1.9]** ADR-0067: `pay_basis`(DAY 기본, JOB=도급). JOB이면 `unit_rate_amount`를 도급 금액으로 보고 현금·경영원가에 같은 금액을 쓴다. DDL 5 적용 완료(2026-10-04). |
| GET | `/work-logs/{id}/labor` | — | LABOR_VIEW | → `labor_usage.*` | |
| PATCH | `/labor-usages/{id}` **[v1.4]** | FR-LABOR-05 | LABOR_CREATE | labor_type, paid_yn, work_hours, work_days, unit_rate_amount + reason(필수) → `labor_usage`(cash/management_cost_amount 재계산) + 연결 `cost_log` + `audit_log` | 한 트랜잭션. FR-WORK-06/07 준용. 잘못 추가된 행은 work_hours/work_days=0으로 정정 |
| GET | `/labor/cost-summary?crop_cycle_id=` | FR-LABOR-02/03 | LABOR_VIEW | ← `labor_usage` 집계 | |
| GET | `/labor/standard-rates?farm_business_id=&labor_type=` | FR-LABOR-04 | LABOR_MANAGE | → `labor_rate_standard.*` | 해결(2026-09-28): Task 1 DDL addendum으로 `labor_rate_standard` 신설, 실제 PostgreSQL 반영 확인 완료. `farm_business_id`가 NULL인 행은 플랫폼 공통 기본값(FARM_STARTUP_PREP 시뮬레이션용, ADR-0032) |
| POST | `/labor/standard-rates` | FR-LABOR-04/06 | LABOR_MANAGE | farm_business_id?, labor_type, standard_daily_rate, effective_start_date → `labor_rate_standard` | 유효기간 겹침 시 `409`(같은 farm_business_id+labor_type+effective_start_date 유니크 제약). **[v1.3]** 기존 행은 수정하지 않는다 — 새 단가 등록 시 서버가 같은 farm_business_id+labor_type의 직전 행 `effective_end_date`를 (새 effective_start_date − 1일)로 자동 설정한다(ADR-0054 패턴 C). 과거 작업일지에 쓰인 단가는 보존된다 **[v1.9]** ADR-0067: `labor_type`은 SELF·FAMILY·HIRED만 허용. CONTRACTED는 400 `VALIDATION_FAILED`. |
| POST | `/labor/standard-rates/{id}/end` **[v1.5]** | FR-LABOR-06, FR-AUTH-25 | LABOR_MANAGE | end_date?(기본 오늘), reason(필수) → `labor_rate_standard.effective_end_date` + `audit_log` | 기존 컬럼. 이 행의 D(취소) = 적용 종료. 과거 작업의 인건비는 유지 |

---

## 8. DOM-08 장비 관리

> **[v1.14] 추적 인용**: FR-EQUIP-04(정비 이력)는 범위 제외다(ADR-0025). 장비 분류·상세는 code_detail(EQUIPMENT_TYPE) 단일 원천이다(ADR-0076).

| Method | Path | FR-ID | Permission | 요청/응답 필드 | 비고 |
|---|---|---|---|---|---|
| POST | `/work-logs/{id}/equipment` | FR-EQUIP-01, FR-EQUIP-05, FR-EQUIP-06 | EQUIPMENT_CREATE | equipment_code_id(필수, code_category='EQUIPMENT_TYPE' 상세), ownership_type, usage_hours, usage_area_m2, rate_basis, unit_rate_amount, extra_data.unit_label? → `equipment_usage`(equipment_name은 서버가 코드 명칭으로 채움) | **[v1.13]** ADR-0076: `equipment_code_id`가 없거나 EQUIPMENT_TYPE이 아니면 `422`. 장비명 직접 입력 불가. 대분류(COMMON·RICE_SPECIFIC)는 `parent_detail_id`로 상위 집계 |
| GET | `/work-logs/{id}/equipment` | — | EQUIPMENT_VIEW | → `equipment_usage.*` | |
| PATCH | `/equipment-usages/{id}` **[v1.4]** | FR-EQUIP-07 | EQUIPMENT_CREATE | ownership_type, usage_hours, usage_area_m2, rate_basis, unit_rate_amount + reason(필수) → `equipment_usage`(total_cost_amount 재계산) + 연결 `cost_log` + `audit_log` | 한 트랜잭션. FR-WORK-06/07 준용. 잘못 추가된 행은 사용시간·면적=0으로 정정 |
| GET | `/equipment/cost-summary?crop_cycle_id=` | FR-EQUIP-02 | EQUIPMENT_VIEW | ← `equipment_usage` 집계(작형 단위, 보유/임차 구분) | |
| GET | `/equipment-usages` **[v1.17]** | FR-EQUIP-03 | EQUIPMENT_VIEW | equipment_code_id, period_from, period_to → `equipment_usage` 목록 | DG-10. 집계가 아닌 사용 이력 |
| GET | `/equipment/cost-summary?equipment_code_id=&period_from=&period_to=` | FR-EQUIP-03 | EQUIPMENT_VIEW | ← `equipment_usage`(장비 단위 사용량) + `cost_log`(cost_detail_code_id=DEPRECIATION_COST/FUEL_COST/REPAIR_COST/INSURANCE_COST/EQUIPMENT_RENTAL_COST 집계) | 신규(2026-09-28, ADR-0053): 작형이 아니라 **장비 단위·기간 단위**로 조회 — Task 4-A `SCR-EQUIP-01` 전용. 감가상각비 등 5종 세부항목은 `equipment_usage`가 아니라 `cost_log`에서 집계(§9 참고) |

---

## 9. DOM-09 비용 관리

| Method | Path | FR-ID | Permission | 요청/응답 필드 | 비고 |
|---|---|---|---|---|---|
| GET | `/cost-logs?crop_cycle_id=` | FR-COST-01 | COST_VIEW | → `cost_log.*` | `input_usage`/`labor_usage`/`equipment_usage` 생성 시 서버가 `cost_origin='DIRECT'`로 자동 삽입(FR-COST-02) |
| POST | `/cost-logs/allocations` | FR-COST-03 | COST_CREATE | cost_category, cost_detail_code_id, amount, allocation_basis, target_crop_cycle_ids[] → `cost_log`(cost_origin='ALLOCATED') N행 | 필지·농장·장비 공동비용을 배분기준으로 나눠 여러 작형에 생성  **[v1.4]** 생성된 N행에 같은 `allocation_group_id`를 부여(DDL 2) |
| PUT | `/cost-logs/allocations/{allocation_group_id}` **[v1.4]** | FR-COST-09 | COST_CREATE | amount, allocation_basis, target_crop_cycle_ids[] + reason(필수) → 같은 `allocation_group_id`의 `cost_log` 전체 재계산 + `audit_log` | DDL 2(§16) 반영 완료. 한 트랜잭션: 빠진 작형의 행은 amount=0으로 정정(삭제 안 함), 추가된 작형은 행 추가. 대상 작형 중 하나라도 마감이면 전체 `409`. 배분 행의 개별 PATCH는 불가 |
| POST | `/cost-logs/allocations/{allocation_group_id}/cancel` **[v1.5]** | FR-COST-09, FR-AUTH-25 | COST_CREATE | reason(필수) → 같은 묶음의 `cost_log` 전체 취소 표시 + `audit_log` | DDL 3(§16) 반영 완료. 대상 작형 중 하나라도 마감이면 전체 `409` |
| POST | `/cost-logs/subsidies` | FR-COST-04/07 | COST_CREATE | subsidy_type_code, subsidy_name, amount → `cost_log`(subsidy_type_code 포함) | |
| POST | `/cost-logs` | FR-COST-05/06, FR-EQUIP-03 | COST_CREATE | cost_category, cost_detail_code_id, amount, incurred_date → `cost_log` | VAT 등 정밀 세무처리 제외(FR-COST-05, 원칙상 필드 없음). 장비 감가상각비/연료비/수리비/보험료/임차료(ADR-0053)도 이 엔드포인트로 수기 등록 — `equipment_usage.total_cost_amount`(사용시간 기반 변동비)와는 별개 |
| PATCH | `/cost-logs/{id}` **[v1.3]** | FR-COST-08 | COST_CREATE | cost_detail_code_id, amount, incurred_date + reason(필수) → `cost_log` + `audit_log` | 수기 등록분(`source_table IS NULL` AND `cost_origin='DIRECT'`, 보조금 포함)만 수정 가능. 자재·인력·장비 사용에서 자동 생성된 행과 배분(`ALLOCATED`) 행은 `409` — 원천 기록(§6~§8 사용기록 PATCH) 또는 배분(`PUT /cost-logs/allocations/{allocation_group_id}`)을 고쳐야 한다 |
| POST | `/cost-logs/{id}/cancel` **[v1.5]** | FR-COST-08, FR-AUTH-25 | COST_CREATE | reason(필수) → cancelled_at·cancelled_by·cancel_reason + `audit_log` | DDL 3(§16) 반영 완료. 수기 등록분만. 자동 생성분(DIRECT)·배분분(ALLOCATED)은 `409` — 원천 기록 또는 배분 묶음 취소 |

---

## 10. DOM-13 수확 관리

| Method | Path | FR-ID | Permission | 요청/응답 필드 | 비고 |
|---|---|---|---|---|---|
| POST | `/harvest-logs` | FR-HARV-01/03 | HARVEST_CREATE | crop_cycle_id, harvest_date, raw_harvest_qty(>0 필수, FR-HARV-04), dried_qty?, processed_qty?, marketable_qty?, non_marketable_qty?, moisture_percent → `harvest_log` | `raw_harvest_qty<=0`이면 `422`(FR-HARV-04) |
| GET | `/harvest-logs?crop_cycle_id=` | FR-HARV-02 | HARVEST_VIEW | → `harvest_log.*`, 기간=MIN~MAX(harvest_date) | 동일 작형 내 여러 날짜 기록 허용 |
| PATCH | `/harvest-logs/{id}` **[v1.3]** | FR-HARV-05 | HARVEST_CREATE | harvest_date, raw_harvest_qty, dried_qty, processed_qty, marketable_qty, non_marketable_qty, moisture_percent + reason(필수) → `harvest_log` + `audit_log` | `raw_harvest_qty<=0`이면 `422`(FR-HARV-04). 수정 후 작형의 Σmarketable_qty가 취소되지 않은 Σsales_log.sold_qty보다 작아지면 `409`(FR-SALE-06 한도 역전 방지) |
| POST | `/harvest-logs/{id}/cancel` **[v1.5]** | FR-HARV-05, FR-AUTH-25 | HARVEST_CREATE | reason(필수) → cancelled_at·cancelled_by·cancel_reason + `audit_log` | DDL 3(§16) 반영 완료. 취소 후 Σmarketable_qty가 취소되지 않은 판매량(+저장 입고량)보다 작아지면 `409` |

---

## 11. DOM-16 판매 관리 (MVP-Core 단순모델)

| Method | Path | FR-ID | Permission | 요청/응답 필드 | 비고 |
|---|---|---|---|---|---|
| POST | `/sales-orders` | FR-SALE-02 | SALES_CREATE | crop_cycle_id, buyer_name, ordered_qty, order_price_amount, order_date → `sales_order` | 선택적 |
| POST | `/sales-logs` | FR-SALE-01/06 | SALES_CREATE | crop_cycle_id, sales_order_id?, sold_qty, unit_price_amount, buyer_name, sales_channel, sold_at → `sales_log` | **Core 단순모델(FR-SALE-06)**: `storage_lot`/`sales_lot_allocation` 미사용, `sold_qty` ≤ (Σharvest_log.marketable_qty − Σ기존 sales_log.sold_qty) 검증만 수행. 확정(2026-09-28): 잔여수량은 저장 컬럼을 두지 않고 매 요청마다 집계쿼리로 계산하는 방식 유지(파일럿 규모에서 조기 최적화 불필요, 후속 트래픽 증가 시 재검토) |
| GET | `/sales-logs?crop_cycle_id=` | — | SALES_VIEW | → `sales_log.*` | |
| POST | `/sales-logs/{id}/confirm` | FR-SALE-04 | SALES_CONFIRM | → `sales_log.approval_status='CONFIRMED'`, approved_by=현재사용자 | **[v1.3]** `SALES_CONFIRM` 배정 역할: FARM_OWNER, SALES_MANAGER(ADR-0054, Permission 매핑표 v1.3) |
| PATCH | `/sales-logs/{id}` **[v1.3]** | FR-SALE-07 | SALES_CREATE | sold_qty, unit_price_amount, buyer_name, sales_channel, sold_at + reason(필수) → `sales_log`(sales_amount 재계산) + `audit_log` | `approval_status='PENDING'`일 때만 가능, 아니면 `409`. 등록자 본인 또는 `SALES_CONFIRM` 보유자. sold_qty는 잔여 판매가능수량(본 건 제외) 이하(FR-SALE-06) |
| POST | `/sales-logs/{id}/cancel` **[v1.3]** | FR-SALE-07 | SALES_CREATE(PENDING) / SALES_CANCEL(CONFIRMED) | reason(필수) → `sales_log.approval_status='CANCELLED'` + `audit_log` | PENDING: 등록자 본인 또는 `SALES_CONFIRM` 보유자. CONFIRMED: `SALES_CANCEL`(FARM_OWNER 전용)만 가능, 연결된 `settlement_log`가 CONFIRMED면 `409`(정산 취소가 먼저). 취소 건은 잔여수량·손익 집계에서 제외. 되돌릴 수 없음 |
| GET | `/sales-logs/channel-summary?crop_cycle_id=` | FR-SALE-05 | SALES_VIEW | ← `sales_log` 채널별 집계 | |

---

## 12. DOM-17 정산 관리

| Method | Path | FR-ID | Permission | 요청/응답 필드 | 비고 |
|---|---|---|---|---|---|
| POST | `/sales-logs/{id}/settlement` | FR-SETTLE-01/04 | SETTLEMENT_CONFIRM | commission_amount, transport_cost_amount, other_deduction_amount, settlement_amount → `settlement_log` | 서버가 `settlement_log`를 생성한 사용자 ≠ 해당 `sales_log.approved_by`인지 검증, 같으면 `403`(BMD-0017)  **[v1.3]** `SETTLEMENT_CONFIRM` 배정 역할: FARM_OWNER, SALES_MANAGER, ACCOUNT_MANAGER(**[v1.4]** 추가) | **[v1.12]** 연결 판매의 `sold_at`이 마감 연월이면 `409 CLOSED_PERIOD`(ADR-0073).
| POST | `/settlements/{id}/payments` | FR-SETTLE-02/06 | SETTLEMENT_CREATE | paid_amount, paid_at, payment_method → `payment_log` | **[v1.3]** Σpaid_amount가 settlement_amount를 넘어도 저장은 허용하고 `201` + `warnings:[{code:'PAYMENT_EXCEEDS_SETTLEMENT', detail:{over_amount}}]` 반환, `audit_log`(action_type='OVERPAYMENT_WARNING') 기록(ADR-0054) |
| PATCH | `/payments/{id}` **[v1.3]** | FR-SETTLE-06 | SETTLEMENT_CREATE | paid_amount, paid_at, payment_method + reason(필수) → `payment_log` + `audit_log` | 초과 입금 시 POST와 동일하게 경고+`audit_log` |
| POST | `/payments/{id}/cancel` **[v1.5]** | FR-SETTLE-06, FR-AUTH-25 | SETTLEMENT_CREATE | reason(필수) → cancelled_at·cancelled_by·cancel_reason + `audit_log` | DDL 3(§16) 반영 완료. 미수금 재계산. 정산 취소 조건(입금 0건)은 취소되지 않은 입금 기준 |
| POST | `/settlements/{id}/cancel` **[v1.3]** | FR-SETTLE-05 | SETTLEMENT_CONFIRM(PENDING) / SETTLEMENT_CANCEL(CONFIRMED) | reason(필수) → `settlement_log.approval_status='CANCELLED'` + `audit_log` | CONFIRMED 취소는 `SETTLEMENT_CANCEL`(FARM_OWNER 전용)만, 연결된 `payment_log`가 1건이라도 있으면 `409`. 취소 후 같은 판매 건에 새 정산 등록 가능 | **[v1.12]** 연결 판매의 `sold_at`이 마감 연월이면 `409 CLOSED_PERIOD`(ADR-0073).
| GET | `/settlements/{id}` | FR-SETTLE-03 | SETTLEMENT_VIEW | settlement_amount, Σpaid_amount, 미수금=settlement_amount−Σpaid_amount ← `settlement_log`+`payment_log` | |

---

## 13. DOM-18 손익분석·대시보드

| Method | Path | FR-ID | Permission | 요청/응답 필드 | 비고 |
|---|---|---|---|---|---|
| GET | `/crop-cycles/{id}/profit-summary?basis=CASH|MANAGEMENT` | FR-PROFIT-01/02/04/06/07/08/09, FR-COST-04 | PROFIT_VIEW | → `profit_summary.*` + `profit_rate_pct` + `subsidy_breakdown`{operating_offset_amount, income_offset_amount, asset_investment_amount} (confirmation_status로 "예상손익(부분확정)" 표시) | 비용/판매 데이터 없으면 `200`+안내 메시지(FR-PROFIT-06, 빈 결과 아님). **[v1.26]** `total_cost_amount`=비용 합계−운영비 보전형 보조금, `순이익`=총매출+소득 보전형(기타수익)−총비용, 자산성 투자 지원은 손익에서 제외하고 `asset_investment_amount`로 별도 표시(ADR-0037). `profit_rate_pct`=순이익÷총매출×100(소수 1자리), 총매출 0이면 null+`NO_SALES`(ADR-0156) |
| POST | `/crop-cycles/{id}/profit-summary/recalculate` | — | PROFIT_VIEW | → `profit_summary` upsert | 확정(2026-09-28): 기본 동작은 **자동 트리거**다 — `cost_log`/`sales_log`/`settlement_log`/`payment_log`에 쓰기가 발생할 때마다 서버가 해당 `crop_cycle_id`의 `profit_summary`를 즉시 재계산한다. 이 엔드포인트는 관리자용 수동 강제갱신 백업 수단으로만 남긴다(정상 흐름에서는 호출 불필요) |
| GET | `/dashboard/metrics?scope=field|crop|farm_business&period=` | FR-PROFIT-03/05 | PROFIT_VIEW | → `dashboard_metric.*` | 응답 필드는 역할별로 달라짐(FR-PROFIT-05) — FIELD_WORKER는 판매단가/입금액/손익 필드 자체를 응답에서 제외(FR-AUTH-04) |

---

## 14. DOM-19 인증·권한·감사 관리 (ACCOUNT / AUTH / CLOSE_PERIOD)

| Method | Path | FR-ID | Permission | 요청/응답 필드 | 비고 |
|---|---|---|---|---|---|
| POST | `/auth/login` | FR-AUTH-13 | (비로그인) | user_id, password → Access/Refresh Token(ADR-0020) | **[v1.15]** 로그인 성공은 특정 영농경영계정의 데이터 접근권한을 의미하지 않는다(FR-AUTH-13). 기능 접근은 계정·역할 검사로 별도 판단. **[v1.16, ADR-0081 제안]** 오류: 401 `AUTH_INVALID`(계정 존재 여부와 무관), 423 `ACCOUNT_LOCKED`(연속 5회 실패 후 15분), 429 `RATE_LIMITED`(IP 분당 20회). 접속기록 `access_log` 기록 | **[v1.26]** 요청 필드 명칭을 `user_id`, `password`로 정정(ADR-0090). **[ADR-0161]** 성공 응답 `{access_token, refresh_token, token_type:"Bearer", expires_in:900}`, `user_id` 형식 `^[a-z0-9]{4,20}$`, 로그아웃은 본문 `refresh_token`으로 계보 폐기 후 `204`, 재사용 감지 시 같은 계보 전체 폐기.
| POST | `/auth/signup` **[v1.17]** | FR-AUTH-26 | (비로그인) | user_id, username, phone_number, password, email?, terms_agreed, privacy_agreed, marketing_agreed? → `user` + `user_terms_consent_log` | ADR-0092. 소속 농가 없음. 422/409 |
| POST | `/auth/otp/send` **[v1.17]** | FR-AUTH-27 | (비로그인) | phone_number → OTP 발송 | ADR-0093. 유효 3분, 재발송 1분 간격·하루 5회 |
| POST | `/auth/otp/verify` **[v1.17]** | FR-AUTH-27 | (비로그인) | phone_number, code → `user.phone_verified_at` | ADR-0093. 실패 5회 시 무효 |
| GET | `/auth/otp-provider-notice` **[v1.26]** | FR-AUTH-27 | (비로그인) | → provider_name, entrusted_task, entrustment_notice, notice_version | ADR-0156. 활성 사업자가 없으면 `404`. 가입 화면(SCR-ACCOUNT-05)이 개인정보 처리 위탁 고지를 표시하는 데 쓴다. 캐시 가능 |
| POST | `/auth/refresh` | FR-AUTH-13 | (유효한 Refresh Token) | refresh_token → 새 Access Token | **[v1.15]** 인증 갱신. 인가 판단은 매 요청마다 수행. **[v1.16, ADR-0081 제안]** 사용한 토큰은 폐기되고 새 토큰을 받는다(회전). 이미 사용된 토큰이면 401 `REFRESH_REUSED`와 같은 계보 전체를 폐기 |
| GET | `/auth/me` | FR-AUTH-13 | (로그인 사용자 본인) | → `{user:{app_user_id,user_id,display_name,status}, memberships:[{farm_business_id, farm_name, role_code, data_scope, permissions:[코드…]}]}` | **[ADR-0162]** 권한은 요청 시점 DB 계산(교집합), 토큰에 역할 미포함. 비활성·제거된 소속 제외, 소속 없으면 빈 배열. 민감 업무 값 없음 **[ADR-0170·0171]** `user`에 `primary_role_code`(표시용, 권한 판정에 쓰지 않음)·`must_change_password` 포함, 응답 최상위에 `global_permissions`(primary_role_code가 SYS_ADMIN인 활성 사용자의 전역 권한 코드, 그 외 빈 배열) |
| POST | `/auth/password/change` | FR-AUTH-28 | (로그인 사용자 본인) | current_password, new_password → 204 | **[ADR-0165]** 새 비밀번호 8자 이상·현재와 달라야 함. 성공 시 `must_change_password` 해제·모든 Refresh Token 폐기. `must_change_password`가 TRUE인 사용자는 `/auth/me`·`/auth/password/change`·`/auth/logout`·`/auth/refresh` 외 모든 보호 API에서 `403 PASSWORD_CHANGE_REQUIRED` |
| POST | `/auth/logout` | FR-AUTH-13 | (로그인 사용자) | refresh_token 폐기 | **[v1.15]** 세션 종료 |
| POST | `/farm-businesses` | FR-AUTH-07/23 | ACCOUNT_CREATE | business_name, business_type → `farm_business` + `user_farm_role`(FARM_OWNER 자동부여) | 최초 가입 흐름 |
| GET | `/farm-businesses` **[v1.20]** | FR-AUTH-07/09 | ACCOUNT_MANAGE | 선택 쿼리: q(영농경영체명), business_type, verification_status → `farm_business.*` 목록 | ADR-0117. 데이터 범위로 자동 필터 — `SYS_ADMIN`은 전체, 그 외 역할은 `user_farm_business`로 소속된 계정만(N:M, ADR-0030). SCR-ACCOUNT-01 좌측 목록 |
| GET/PATCH | `/farm-businesses/{id}` | FR-AUTH-06/07/09 | ACCOUNT_MANAGE | PATCH 본문: business_name?, business_type?, location?, labor_hours_per_day?, representative_user_id?(대표자 이양, 현재 대표자만·새 대표자는 활성 FARM_OWNER), reason → `farm_business.*` | FARM_STARTUP_PREP 유형은 판매·정산 관련 엔드포인트 접근 시 서버가 별도 차단(FR-AUTH-06) **[v1.9]** ADR-0067: `labor_hours_per_day`(기본 8) 설정 필드 추가. DDL 5 적용 완료(2026-10-04). |
| POST | `/farm-businesses/{id}/verifications` | FR-AUTH-08/10/17 | ACCOUNT_VERIFY | verification_type, external_id_value(마스킹 저장) → `farm_business_verification` | 비법인조직은 자기신고 후 시스템관리자 수동승인(BMD-0016) |
| POST | `/farm-businesses/{id}/invitations` | FR-AUTH-11 | ACCOUNT_INVITE | invited_phone_number, invited_role_code → `farm_business_invitation`(`expires_at` = 발송 시각 + 6일, 서버 설정) | ADR-0072. 같은 번호의 대기(`PENDING`) 초대가 있으면 `409`. |
| POST | `/invitations/{id}/accept` | FR-AUTH-11 | (본인 인증만 필요, 별도 Permission 없음) | → `user_farm_business`+`user_farm_role` 생성 | `PENDING`이고 `expires_at` 경과 → `status='EXPIRED'` 저장 후 `409 INVALID_STATE_TRANSITION`(ADR-0072). |
| POST | `/invitations/{id}/cancel` **[v1.3]** | FR-AUTH-24 | ACCOUNT_INVITE | → `farm_business_invitation.status='CANCELLED'`, responded_at + `audit_log` | `status='PENDING'`일 때만, 아니면 `409`. **DDL 보강 필요**(§16) |
| POST | `/invitations/{id}/decline` **[v1.11]** | FR-AUTH-11 | (본인 인증만 필요, 본인 휴대폰번호 = invited_phone_number) | reason(선택) → `farm_business_invitation.status='DECLINED'`, responded_at + `audit_log`. 소속·역할 미생성 | `status='PENDING'`일 때만(만료 경과 시 `EXPIRED` 전환 후 `409`, ADR-0072), 아니면 `409 INVALID_STATE_TRANSITION`. 다른 번호는 `403`. ADR-0071. 거절된 번호는 재초대 가능 |
| POST | `/farm-businesses/{id}/convert` | FR-AUTH-15 | ACCOUNT_CONVERT | → `farm_business.business_type` 전환 | 준비계정→정식계정 |
| GET | `/users` **[v1.20]** | FR-AUTH-29 | (SYS_ADMIN 전용, 역할로 게이트, 별도 Permission 코드 없음) | 선택 쿼리: user_id, username, phone_number → `app_user.*` 목록(전화번호 마스킹(ADR-0165)) | ADR-0117. SCR-ACCOUNT-06. 세 조건은 모두 부분일치 OR 결합, 미입력 시 빈 결과(전체 사용자 나열 방지) |
| GET | `/users/{id}/external-id` | FR-AUTH-14 | ACCOUNT_VERIFY | 마스킹된 값 반환 + `audit_log`(entity_type='EXTERNAL_ID_VIEW') 자동 기록 | 관리자 조회 시 이력 필수(FR-AUTH-14) |
| POST | `/users/{id}/password-reset` **[v1.26 표 승격]** | FR-AUTH-28 | ACCOUNT_PASSWORD_RESET | (본문 없음) → 임시 비밀번호(응답에 1회 표시) | ADR-0091. 농가 대표자가 같은 농가 구성원에게만. 최초 로그인 시 변경 강제, 발급 시 기존 refresh token 전부 폐기. 본인 재설정 엔드포인트는 두지 않음 |
| POST | `/admin/users/{id}/unlock` **[v1.26 표 승격]** | FR-AUTH-28 | ACCOUNT_UNLOCK | (본문 없음) | ADR-0091. SYS_ADMIN만. `locked_until`·`failed_login_count` 초기화, `audit_log` |
| POST | `/verifications/{id}/approve` **[v1.26 표 승격]** | FR-AUTH-08/10/17 | ACCOUNT_VERIFY | (본문 없음) → `farm_business_verification.verification_status='APPROVED'`, verified_by·verified_at | 요청자 본인 승인 `403`(AF-03). 이미 처리된 건 `409` |
| POST | `/verifications/{id}/reject` **[v1.26 표 승격]** | FR-AUTH-08/10/17 | ACCOUNT_VERIFY | reason(필수) → `verification_status='REJECTED'` | 사유 없으면 `400`. 이미 처리된 건 `409` |
| GET | `/admin/otp-providers` **[v1.26]** | FR-AUTH-27 | OTP_PROVIDER_MANAGE | → `otp_provider_config.*`(현재·과거 행, 적용기간 순) | ADR-0156. SYS_ADMIN만 |
| POST | `/admin/otp-providers` **[v1.26]** | FR-AUTH-27 | OTP_PROVIDER_MANAGE | provider_name, entrusted_task?, entrustment_notice, notice_version, effective_start_date → `otp_provider_config` | 직전 활성 행의 effective_end_date·is_active를 같은 트랜잭션에서 종료(ADR-0054 패턴 C). 적용시작일이 직전 시작일보다 빠르면 `422` |
| PATCH | `/admin/otp-providers/{id}` **[v1.26]** | FR-AUTH-27 | OTP_PROVIDER_MANAGE | entrustment_notice?, notice_version?, effective_end_date?, reason(필수) → `otp_provider_config` + `audit_log` | provider_name은 수정 불가(사업자 변경은 새 행). 종료일 입력 시 is_active=false |
| POST | `/users/{id}/roles` | FR-AUTH-01 | AUTH_ROLE_GRANT | role_code, farm_business_id → `user_farm_role` | |
| POST | `/users/{id}/roles/{user_farm_role_id}/revoke` **[v1.5]** | FR-AUTH-01, FR-AUTH-25 | AUTH_ROLE_GRANT | reason(필수) → `user_farm_role.revoked_at/revoked_by` + `audit_log` | 기존 컬럼. 계정의 마지막 FARM_OWNER는 회수 불가(`409`) `[INFERENCE]` |
| GET | `/role-permissions`, `/role-data-scopes` | FR-AUTH-18 | AUTH_ROLE_GRANT | → `role_permission.*`, `role_data_scope.*` | ADR-0041이 이미 고정한 매핑이라 대부분 조회 전용, 쓰기는 SYS_ADMIN 한정 |
| — | (엔드포인트 아님) | FR-AUTH-02/03/04/05/12/13/16/19 | AUTH_ROLE_GRANT | — | 이 FR들은 독립 리소스가 아니라 **모든 엔드포인트에 적용되는 인가 미들웨어 로직**이다(§0 공통 규칙 참고). 개별 엔드포인트를 만들지 않는다 |
| POST | `/farm-businesses/{id}/close-monthly` | FR-AUTH-20 | CLOSE_PERIOD_CLOSE | period_year_month(YYYY-MM, 필수) → `close_period`(close_type='MONTHLY_CLOSE', farm_business_id 채움, crop_cycle_id NULL). 같은 연월의 농장 내 모든 작형 작업일지·투입·비용 잠금 | ADR-0069(농장 단위). 이미 마감된 연월은 409 |
| POST | `/crop-cycles/{id}/close-season` | FR-AUTH-21 | CLOSE_PERIOD_CLOSE | → `close_period`(close_type='SEASON_CLOSE') + `crop_cycle.status='CLOSED'` | |
| POST | `/close-periods/{id}/reopen` | FR-AUTH-22 | CLOSE_PERIOD_REOPEN | reason(필수) → `close_period.reopened_at/reopened_by` + `audit_log` | 대표자(FARM_OWNER) 승인 필수. **[v1.14]** 대기 요청(REQUESTED)이 없으면 `409`(ADR-0080) |
| POST | `/close-periods/{id}/reopen-requests` **[v1.14]** | FR-AUTH-22 | CLOSE_PERIOD_REOPEN_REQUEST | reason(필수) → `close_period.reopen_requested_at`·`reopen_requested_by`·`reopen_request_reason`(DDL 8 제안) + `audit_log` | ADR-0080. 마감된 기간만 요청 가능, 같은 기간에 대기 요청이 있으면 `409`. 요청 반려·취소 없음. DDL 8 적용 완료 |
| GET | `/close-periods/reopen-requests?status=REQUESTED` **[v1.14]** | FR-AUTH-22 | CLOSE_PERIOD_REOPEN_REQUEST 또는 CLOSE_PERIOD_REOPEN | → 대기 요청 목록(기간, 요청자, 사유, 요청 시각) | SCR-CLOSE-02 요청 상태 표시. DDL 8 적용 완료 |
| GET | `/me/notifications` | FR-PLAN-06, FR-RISK-04 | (본인 것만, 별도 Permission 없음) | → `notification_log.*`(recipient_user_id=본인) | 확정(2026-09-28): DOM-19 공통 단일 엔드포인트 유지 — WORK_PLAN·MARKET_RISK 두 트리거 도메인의 알림이 한 인박스에 섞여 조회된다(`trigger_domain` 필드로 구분 가능). 도메인별 분리 엔드포인트는 만들지 않음 |
| PATCH | `/me/notifications/{id}/read` | FR-PLAN-06, FR-RISK-04 | (본인 것만) | → `notification_log.delivery_status='READ', read_at` | |
| POST/DELETE | `/me/push-subscriptions` | ADR-0052/ADR-0009 | (본인 것만) | endpoint, p256dh_key, auth_key → `push_subscription` | `[INFERENCE]` 대응 FR 없음, 푸시 채널 결정(ADR-0052)을 실제로 동작시키는 데 필요 |
| GET | `/me/push-subscriptions` **[v1.17]** | ADR-0086 | (본인 것만) | → 본인 구독 기기 목록(기기명, 등록일, 최근 사용) | NOTIF-M-02 기기 목록(A-13) |
| DELETE | `/me/push-subscriptions/{id}` **[v1.17]** | ADR-0086 | (본인 것만) | 구독 식별자 `id`로 해당 기기 해제 | A-13. 기존 DELETE /me/push-subscriptions(식별자 없음) 정정 |

---

### 14.1 DOM-21 농가 데이터 이용 동의 (BMD-0019, ADR-0074, FR-CONSENT-01~04)

| Method | Path | FR-ID | Permission | 요청/응답 필드 | 비고 |
|---|---|---|---|---|---|
| GET | `/farm-businesses/{id}/data-policy` | FR-CONSENT-01 | CONSENT_VIEW | → `farm_data_policy.data_use_scope`(없으면 기본 `FARM_ONLY`), updated_at, updated_by | 정책 행이 없으면 기본값을 응답하고 행을 만들지 않는다 |
| PATCH | `/farm-businesses/{id}/data-policy` | FR-CONSENT-01 | CONSENT_MANAGE(FARM_OWNER) | data_use_scope(`FARM_ONLY`·`ANONYMOUS_STATISTICS_OPT_IN`), reason(필수) → `farm_data_policy` 갱신 + `audit_log`(before/after) | 기본값은 FARM_ONLY(opt-in). 변경은 대표자만 |
| GET | `/farm-businesses/{id}/consents` | FR-CONSENT-02·03 | CONSENT_VIEW | → `consent_log.*` 이력 + 유형별 현재 상태(마지막 행 기준: granted_at 있고 이후 revoked 없으면 `GRANTED`, 그 밖은 `REVOKED` 또는 `NONE`) | 이력은 물리 삭제·수정하지 않는다 |
| POST | `/farm-businesses/{id}/consents` | FR-CONSENT-02·04 | CONSENT_MANAGE(FARM_OWNER) | consent_type(`ANONYMOUS_STATISTICS`·`AI_TRAINING`), reason? → `consent_log`(granted_at 설정, 새 행) + `audit_log` | 두 유형은 별도 행. AI_TRAINING 부여는 대표자만. 이미 `GRANTED`면 `409` |
| POST | `/farm-businesses/{id}/consents/revoke` | FR-CONSENT-03 | CONSENT_MANAGE(FARM_OWNER) | consent_type, reason? → `consent_log`(revoked_at 설정, granted_at NULL인 새 행) + `audit_log` | 철회는 새 행으로 기록한다. 현재 `GRANTED`가 아니면 `409`. 한 유형을 철회해도 다른 유형은 바뀌지 않는다(FR-CONSENT-04) |

- **동의 상태 판정**: 유형별로 가장 마지막 행을 본다. 부여 행(granted_at)과 철회 행(revoked_at)이 번갈아 쌓이며, 부여→철회→재부여는 3행이다.
- **POST-MVP(이 버전 범위 밖)**: 익명통계 집계에서 동의하지 않은 농가 제외(FR-CONSENT-05), 철회 농가 데이터의 이후 집계 제외(FR-CONSENT-06), AI 학습 데이터셋 구성. 기록 기능이 먼저 나가고, 집계·학습 기능은 BMD-0015 검증 조건 충족 후 추가한다.
- **신규 Permission 코드**: `CONSENT_VIEW`, `CONSENT_MANAGE`. Permission 매핑표 v1.7에서 역할 매핑을 추가한다(Phase 6).

### 14.2 메뉴 내비게이션 관리 (FR-MENU-01, DOM-23 — ADR-0144, PRD v1.23)

> 2026-11-04 정식화: PRD v1.23이 DOM-23(메뉴·내비게이션 관리)·FR-MENU-01을 신설하고, Permission매핑표 v1.11이 `NAV_MENU_MANAGE`(FARM_OWNER·SYS_ADMIN)를 정식 등재했다 — 더 이상 "제안" 상태가 아니다. 화면 `SCR-MENU-01`(기준정보관리 MASTER 계열과는 별도의 자리, "설정" 그룹)의 백엔드다.

| Method | Path | FR-ID | Permission | 요청/응답 필드 | 비고 |
|---|---|---|---|---|---|
| GET | `/nav-menu-items` | FR-MENU-01 | (전체 공개 — 메뉴는 로그인 사용자 누구나 조회) | → `nav_menu.*` 트리(그룹→하위메뉴, 사용중지 제외) | ADR-0144. Sidebar가 호출할 조회 전용 엔드포인트. 정적 와이어프레임은 호출하지 않는다 |
| POST | `/nav-menu-items` | FR-MENU-01 | `NAV_MENU_MANAGE` | parent_id?, menu_key, icon?, screen_prefix?, sort_order, permission_code? → `nav_menu` 신규 행 | ADR-0144. 그룹(parent_id NULL)과 하위메뉴(parent_id 필수)는 같은 엔드포인트, 모양 검증은 DDL 12 CHECK로 |
| PATCH | `/nav-menu-items/{id}` | FR-MENU-01 | `NAV_MENU_MANAGE` | menu_key?, icon?, screen_prefix?, sort_order?, permission_code? → 수정 | ADR-0144. `parent_id`는 수정 불가 필드(그룹↔하위메뉴 전환 금지) |
| PATCH | `/nav-menu-items/{id}/deactivate` | FR-MENU-01 | `NAV_MENU_MANAGE` | reason(필수) → `nav_menu.deactivated_at/by/reason` | ADR-0019/0057 사용중지 패턴. 물리 삭제 없음. 하위메뉴가 남아 있는 그룹은 사유에 포함하되 차단하지 않음(사용자 혼란 방지는 UI 경고로) |

- **공식화 전까지의 경계**: 위 Permission 코드는 Permission 매핑표 v1.10·역할권한매트릭스 v1.9에 아직 없다. 이 절은 설계 의도를 기록하는 용도이며, 실제 역할 매핑·FR 번호는 product-planning-manager의 PRD 반영과 사용자 승인 이후 확정한다(ADR-0144).

## 15. 전체 순환 고리 완결성 점검 ("계획→실행→비용→수확→판매→정산→손익")

Task 3-A 요구사항에 따라 Core 14개 도메인 API만으로 이 순환이 끊기지 않는지 확인했다.

| 구간 | 연결 지점 | 확인 결과 |
|---|---|---|
| 계획→실행 | `work_plan_id` → `work_log.work_plan_id` | `[SOURCE]` 끊김 없음 (FR-WORK-05) |
| 실행→비용 | `input_usage`/`labor_usage`/`equipment_usage` → `cost_log`(자동생성) | `[SOURCE]` 끊김 없음. 자재재고(§6)·인력표준단가(§7) 마스터 테이블 부재 문제는 Task 1 addendum(`material_stock_txn`, `labor_rate_standard`)으로 해결 완료(2026-09-28) |
| 비용→수확 | 독립 이벤트, 둘 다 `crop_cycle_id`로 손익에 합류 | `[SOURCE]` 끊김 없음 |
| 수확→판매 | `harvest_log.marketable_qty`(quality_test 없이도 직접 입력, FR-HARV-03) → `sales_log`(FR-SALE-06 직접차감) | `[SOURCE]` **명시적으로 확인**: Extended 전용인 `quality_test`를 거치지 않아도 Core 판매가 가능하다 — Wave 분리가 실제로 유효함을 검증 |
| 판매→정산 | `sales_log.approval_status='CONFIRMED'` → `settlement_log` | `[SOURCE]` 끊김 없음. BMD-0017 분리승인(다른 사용자)도 §12에서 서버 검증으로 명시 |
| 정산→손익 | `settlement_log`+`payment_log`+`cost_log` → `profit_summary` | `[SOURCE]` 확정(2026-09-28): 자동 트리거 방식으로 확정되어 순환이 끊기지 않고 항상 최신 상태를 유지한다(§13) |

**결론: MVP-Core 14개 도메인 API만으로 전체 순환이 끊기지 않는다.** v1.0에서 보고했던 이슈 7건은 모두 이번 개정(v1.1)에서 해결했다.

---

## 16. DDL 변경 (ADR-0054)

### DDL 1 — `farm_business_invitation.status`에 `CANCELLED` 추가 (완료)

| 항목 | 내용 |
|---|---|
| 상태 | 2026-09-28 승인 → `001_create_tables.sql` 반영(CREATE TABLE 정정 + 헤더 10번 항목에 기존 DB용 ALTER 문) → 실 PostgreSQL(`farm_db`) 반영 |
| 검증 | 제약 정의 변경 확인, `CANCELLED` 삽입 성공, 정의되지 않은 값(`REVOKED`) 거부 확인, 테스트 행 롤백(잔여 0건). 스크립트 전체 67개 CREATE TABLE·괄호 균형 이상 없음 |

### DDL 2 — `cost_log.allocation_group_id` 추가 (완료)

| 항목 | 내용 |
|---|---|
| 대상 | `cost_log` |
| 변경 | `allocation_group_id UUID NULL` 컬럼 추가 + 인덱스. `POST /cost-logs/allocations` 1회 호출로 생성된 N개 행에 같은 값을 부여한다. 배분이 아닌 행은 NULL |
| 필요 이유 | FR-COST-09(배분 단위 재배분)는 "같은 배분에서 나온 행들"을 식별해야 하는데 현재 이를 나타내는 컬럼이 없다. `source_table`/`source_id`에 가상의 값을 넣는 방법은 원천 레코드가 실재한다는 기존 의미를 흐리므로 쓰지 않는다 |
| 별도 배분 테이블을 두지 않는 이유 | 배분 총액·기준은 이미 각 행(`amount`, `allocation_basis`)에 있고, 묶음 식별만 없으면 된다. 테이블 신설은 과하다 `[RECOMMENDATION]` |
| 영향 | 신규 테이블 없음. 기존 ALLOCATED 행은 NULL로 남아 재배분 대상이 아니다(파일럿 전이므로 실데이터 없음) |
| 상태 | 2026-09-29 승인 → `001_create_tables.sql` 반영(CREATE TABLE 컬럼 + 인덱스 + 헤더 11번 항목에 기존 DB용 ALTER 문) → 실 PostgreSQL(`farm_db`) 반영 |
| 검증 | 컬럼(uuid, NULL 허용)·인덱스 생성 확인. 3개 작형 배분 → 1개 작형 제외 재배분 시뮬레이션: 3행 유지·합계 300,000 불변·제외 행 금액 0, 묶음 조회가 새 인덱스를 사용함(EXPLAIN). 테스트 데이터 롤백(잔여 0건). 스크립트 전체 67개 CREATE TABLE·괄호 균형 이상 없음 |

---

### DDL 3 — 취소 표시 컬럼 추가 (ADR-0057, 완료)

| 항목 | 내용 |
|---|---|
| 대상 13개 테이블 | Core 7: `crop_master`, `field`, `field_lease_contract`, `work_log`, `cost_log`, `harvest_log`, `payment_log` / Extended 6: `growth_observation`, `pest_disease_log`, `disaster_log`, `quality_test`, `storage_lot`, `market_risk_log` |
| 추가 컬럼(각 테이블 동일) | `cancelled_at TIMESTAMPTZ NULL`, `cancelled_by UUID NULL`(app_user FK, ON DELETE SET NULL), `cancel_reason TEXT NULL` |
| 제약 | `CHECK (cancelled_at IS NULL OR cancel_reason IS NOT NULL)` — 취소하면 사유 필수 |
| 인덱스 | 집계 성능용 부분 인덱스는 구현 단계에서 필요 시 추가 `[RECOMMENDATION]` |
| 필요 이유 | 이 13개 테이블에는 상태·비활성 컬럼이 없어 행 단위 취소(D)를 표현할 수 없다(ADR-0057) |
| 영향 | 기존 컬럼 변경·삭제 없음, 파일럿 전이라 기존 데이터 영향 없음. 집계 쿼리는 `cancelled_at IS NULL` 조건이 추가된다 |
| 상태 | 2026-09-30 승인 → `001_create_tables.sql` 반영(13개 CREATE TABLE + 헤더 19번 항목) → 실 PostgreSQL(`farm_db`) 반영 |
| 검증 | 전체 스크립트를 임시 스키마에 새로 생성해 실 DB와 비교: 테이블 68=68, 컬럼·제약 차이 0건. 제약 동작: 취소+사유 허용, 사유 없는 취소 거부(23514), 존재하지 않는 취소자 거부(23503). 테스트 데이터 롤백(잔여 0) |

---

### DDL 4 — 재해 발생 위치, 계근표 사진, 감사 역할 (완료, ADR-0060)

| 항목 | 내용 |
|---|---|
| 변경 | `disaster_log.incident_location geometry(Point,4326)`, `harvest_log.weighing_slip_photo_url TEXT`, `audit_log.actor_role TEXT` (모두 NULL 허용) |
| 상태 | 2026-10-05 승인 → `004_addendum_adr0060.sql` → 실 DB 적용(임시 스키마 드라이런 후) |

### DDL 5 — 안전재고, 인력 단가 기준, 하루 환산 시간 (완료, ADR-0066·0067)

| 항목 | 내용 |
|---|---|
| 변경 | `material_safety_stock` 신설, `labor_usage.pay_basis`, `farm_business.labor_hours_per_day` (NULL 허용) |
| 상태 | 2026-10-04 승인 → `005_addendum_adr0066_0067.sql` → 실 DB 적용 |

### DDL 6 — 초대 만료 시각 (완료, ADR-0072)

| 항목 | 내용 |
|---|---|
| 변경 | `farm_business_invitation.expires_at TIMESTAMPTZ NOT NULL`(기본값 now()+6일), 기존 행 백필 |
| 상태 | 2026-10-05 승인 → `006_addendum_adr0072_0073.sql` → 실 DB 적용 |

### DDL 7 — 생육 조사 열, 안전재고 품목 키 (완료, ADR-0077·0078)

| 항목 | 내용 |
|---|---|
| 변경 | `growth_observation.heading_rate_pct`(0~100), `ripening_status`(MILKY·DOUGH·RIPE, 제안 값), `lodging_yn`; `material_safety_stock.material_type`(4종), `material_name_key` (모두 NULL 허용) |
| 상태 | 2026-10-05 승인 → `007_draft_adr0076_0078.sql` → 임시 스키마 드라이런 → 실 DB 적용 |

### DDL 8 — 재오픈 요청 상태 열 (완료, ADR-0080)

| 항목 | 내용 |
|---|---|
| 변경 | `close_period`에 `reopen_requested_at TIMESTAMPTZ`, `reopen_requested_by UUID`, `reopen_request_reason TEXT` 추가(NULL 허용) |
| 상태 | 2026-10-05 승인 → `008_draft_adr0080.sql` → 임시 스키마 드라이런 → 실 DB 적용 |
| 영향 | 재오픈 요청 엔드포인트(§14)가 이 열을 사용한다. 기존 `reopened_at`·`reopened_by`·`reopen_reason`은 승인 처리에 그대로 쓴다 |

### DDL 9 — 인증 잠금·리프레시 토큰·접속기록·사진 취소 (완료, 2026-11-04 적용, ADR-0081~0087)

| 항목 | 내용 |
|---|---|
| 변경 | `app_user`에 `failed_login_count`, `locked_until` 추가. 신규 테이블 `auth_refresh_token`, `access_log`. `work_log_photo`에 `cancelled_at`, `cancelled_by`, `cancel_reason` 추가(NULL 허용) |
| 근거 | ADR-0081(인증), ADR-0082(접속기록 보관), ADR-0087(사진 취소) |
| 상태 | `database/ddl/009_draft_adr0081_0087.sql` — 2026-11-04 live `farm_db` 적용 완료 |

### DDL 12 — 메뉴 내비게이션 테이블 신설 (완료, 2026-11-04 적용, ADR-0144)

| 항목 | 내용 |
|---|---|
| 변경 | 신규 테이블 `nav_menu`(parent_id 자기참조로 그룹→하위메뉴 2단 구조, menu_key/icon/screen_prefix/sort_order/is_active/permission_code, ADR-0019/0057 사용중지 트리플) |
| 근거 | ADR-0144(2단계) — 1단계 ADR-0143이 3개 PC 템플릿에 통일한 `GROUPS` 하드코딩을 DB로 옮기기 위함 |
| 상태 | `database/ddl/012_draft_adr0144_navmenu.sql` — 2026-11-04 live `farm_db` 적용 완료 |
| 영향 | §14.2의 `nav-menu-items` 4개 엔드포인트가 이 테이블을 쓴다. 초기 데이터로 ADR-0143의 7개 그룹·25개 하위메뉴를 그대로 옮긴다 |

### DDL 13 — 작업일지 실적 작업량·동기화 충돌 데이터 (완료, 2026-11-04 적용, ADR-0147·ADR-0148)

| 항목 | 내용 |
|---|---|
| 변경 | `work_log`에 `actual_qty NUMERIC`, `actual_unit TEXT`(ADR-0147), `sync_conflict_data JSONB`(ADR-0148) 추가. 둘 다 NULL 허용 |
| 근거 | ADR-0147(CG-09를 사후 정식 결정화 — API 명세 v1.17~v1.21이 저장 컬럼 없이 5개 버전 동안 인용만 해 온 상태를 해소), ADR-0148(SCR-WORK-M-01/WORK-01/WORK-M-02/WORK-02 4개 화면 합동 점검에서 발견된 충돌 해결 파이프라인 공백) |
| 상태 | `database/ddl/013_draft_adr0147_0148_worklog_actual.sql` — 2026-11-04 live `farm_db` 적용 완료 |
| 영향 | §5(DOM-05)의 `POST /work-logs`·`POST /work-logs/sync`·신규 `POST /work-logs/{id}/resolve-conflict`가 이 컬럼들을 쓴다. SCR-WORK-01 상세정보(ADR-0146)의 "실적 작업량"·DiffViewer가 이 데이터를 그린다 |

### DDL 14 — 사진 업로드 채널 구분 (완료, 2026-11-04 적용, ADR-0150)

| 항목 | 내용 |
|---|---|
| 변경 | `work_log_photo`·`observation_photo`(Extended)·`evidence_photo`(Extended)에 각각 `upload_channel TEXT NOT NULL DEFAULT 'MOBILE' CHECK (IN MOBILE/PC)` 추가. `observation_photo`는 이번에 처음 업무당 전체 최대 5장 상한도 신설(기존엔 상한 자체가 없었음) |
| 근거 | ADR-0150 — "SCR-WORK-M-01에서 추가한 사진을 PC 어디서 리뷰·관리하는지" 질문에서 시작해, 플랫폼 전역의 다중 사진 테이블 3개(레거시 `growth_stage_photo`는 대응 FR 없어 제외)에 PC 등록 능력을 통일 적용 |
| 상태 | `database/ddl/014_draft_adr0150_photo_channel.sql` — 2026-11-04 live `farm_db` 적용 완료 |
| 영향 | 이 문서의 `work-logs/{id}/photos` 2개 엔드포인트, Extended API 명세(observation_photo·evidence_photo 관련)가 이 컬럼을 쓴다. SCR-WORK-01·SCR-GROW-01·SCR-PEST-01·SCR-DISASTER-01·SCR-STORE-03의 PhotoReviewModal(CMP-CPX-009)이 upload_channel로 MOBILE/PC 배지를 그린다 |

## 17. 후속 과제 처리 현황

| # | v1.3 과제 | v1.4 처리 |
|---|---|---|
| 1 | 자재·인력·장비 사용 기록 수정 경로 없음 | 해결 — §6~§8 PATCH 3개(FR-MATERIAL-07, FR-LABOR-05, FR-EQUIP-07) |
| 2 | 공동비용 배분 행 정정 방법 없음 | 해결 — §9 PUT(FR-COST-09), DDL 2 반영 완료 |
| 3 | PRD에 정정·취소 FR 없음 | 해결 — PRD v1.15에 FR 12건 추가 |

---

## 이번 개정(v1.1)으로 해결된 사항 요약

| # | v1.0 이슈 | 해결 내용 |
|---|---|---|
| 1 | `code_detail` 이력 테이블 없음 | `audit_log` 재사용 확정 |
| 2 | `FIELD_VIEW` 권한 없음 | Permission 매핑표 v1.2에 신설, §2 반영 |
| 3 | `work_plan` 예외작업 컬럼 없음 | 컬럼 추가 불필요 — FR-PLAN-03 참조를 `POST /work-logs`로 정정 |
| 4 | 자재재고·인력표준단가 마스터 테이블 없음 | Task 1 DDL addendum(`material_stock_txn`, `labor_rate_standard`) 추가, 실제 PostgreSQL 반영 확인(68개 테이블) |
| 5 | `/me/notifications` 위치 미정 | DOM-19 단일 엔드포인트로 확정 |
| 6 | `profit_summary` 재계산 방식 미정 | 자동 트리거로 확정, 수동 엔드포인트는 백업 용도로 재정의 |
| 7 | Core 판매 잔여수량 계산 방식 미정 | 집계쿼리 방식 유지로 확정 |

## 다음 단계 진행 전 확인이 필요한 사항

ADR-0057 관련 API·DDL 미결 사항은 없다.

## §18. 승인 대기 통합 조회 (ADR-0063, v1.6 신설)

| 메서드 | 경로 | FR | Permission | 요청·응답 | 비고 |
|---|---|---|---|---|---|
| GET | `/approvals/pending?type=&crop_cycle_id=` | FR-SALE-04, FR-SETTLE-01, FR-QUAL-04, FR-STORE-04, FR-AUTH-22, FR-PEST-02 | 로그인 사용자(응답은 승인 Permission·Data Scope로 필터) | 응답 항목: `type`, `target_id`, `title`, `crop_cycle_id`, `amount`(금액 권한 없으면 생략), `requested_at`, `requested_by` | 조회 전용. 승인·반려는 기존 Action API 사용(ADR-0059). 요청자 본인 건 제외(ADR-0056). 승인 권한이 없으면 빈 목록(403 아님) |

- `type` 값: `SALES_CONFIRM`, `SETTLEMENT_CONFIRM`, `QUALITY_APPROVE`, `STORAGE_APPROVE`, `PEST_DISEASE_APPROVE`, `CLOSE_PERIOD_REOPEN`
- 표준 오류(ADR-0058): 잘못된 `type` → 400 `INVALID_QUERY`
- 사용 화면: SCR-HOME-PC-01(승인 목록), SCR-SALE-02(확정 대기), SCR-SETTLE-01(정산 대기)
- 검증: §0 공통 규칙(`/api/v1`, 표준 오류, 감사 필드)을 따른다. 상태를 바꾸지 않으므로 Idempotency-Key와 updated_at은 필요 없다.

## §19. 단계 D 변경 요약 (v1.7)

| 갭 | 내용 | 반영 위치 | 근거 |
|---|---|---|---|
| G1 | 홈 "오늘 할 일" 담당자·날짜 조회 | §4 `GET /work-plans` | 쿼리 보강 |
| G2 | 작형 목록 작물 필터 | §3 `GET /crop-cycles` | 쿼리 보강 |
| G4 | 캘린더 기간 조회 | §4 `GET /work-plans` | 쿼리 보강 |
| G5 | 작업 완료 기록과 계획 상태 연동 | §0.5.4, §5 `POST /work-logs`·`cancel` | ADR-0064 |
| G8 | 현장 입력 오프라인 범위 | §0.5.5, §5 `sync` | ADR-0065 |
| G9 | 관리자 검토 큐(동기화 실패 기록) 조회 | §5 `GET /work-logs` | 쿼리 보강(승인 2026-10-04) |
| 공통 | 경로 접두사, 표준 오류, Idempotency-Key, updated_at | §0.5.1~0.5.3 | ADR-0058 |

- DDL 변경은 없다. 완료 여부는 `work_plan.status`와 `work_plan_history`로 판단한다.
- 신규 엔드포인트는 없다(§18 `GET /approvals/pending`은 v1.6에서 반영됨).
- 확인 필요: 현장 통신 조건과 현장 입력 흐름은 현장 검증이 필요하다(ADR-0065 [REVIEW_REQUIRED]).

## §20. 단계 E E3 준비 변경 요약 (v1.9)

| 항목 | 내용 | 근거 | 상태 |
|---|---|---|---|
| 안전재고 조회·등록·변경 | §6 `/materials/safety-stocks` 3종 | ADR-0066 | DDL 5·7 적용 완료 |
| 재고 응답 부족 여부 | `GET /materials/stock` 응답 `safety_status` | ADR-0066 | 계산 필드, 승인 불필요 |
| 인력 단가 대상 | SELF·FAMILY·HIRED만 | ADR-0067 | 검증 규칙 |
| 도급 입력 | `labor_usage.pay_basis`(DAY·JOB) | ADR-0067 | DDL 5 적용 완료(2026-10-04) |
| 하루 환산 시간 | `farm_business.labor_hours_per_day`(기본 8) | ADR-0067 | DDL 5 적용 완료(2026-10-04) |

## §21. v1.17 변경 요약 (2026-10-07, 등록부 v0.9)

| 구분 | 건수 | 비고 |
|---|---|---|
| 신규 엔드포인트 | 13 | 가입·OTP·임시 비밀번호·잠금 해제, 대표자 이양, 초대 목록, 검증 승인·반려, 배정 3종, 품종 사용 종료, 장비 사용 이력 |
| 정정 엔드포인트 | 27 | 로그인 명칭, 생성자 대표자, 배정 기준 담당자, 자재 DISPOSAL 거부, 비용 작형·배분, 판매 채널 코드, 정산 서버 계산, 마감 권한 |

### DDL 17·18 — FR 문장 대비 설계 공백 보강 (완료, 2026-11-14 적용, ADR-0156)

| 항목 | 내용 |
|---|---|
| 변경(DDL 17) | `field.drainage_type`(GOOD/FAIR/POOR, NULL 허용), 신규 `field_plot`(구획, 활성 행 기준 필지 내 plot_code 유일·취소 컬럼), `crop_cycle.field_plot_id`(NULL 허용 FK), 신규 `otp_provider_config`(활성 1행 유일 인덱스), `profit_summary`에 `operating_offset_amount`·`other_income_amount`·`asset_investment_amount`(기본 0)·`profit_rate_pct`(NULL 허용), `disaster_log.symptom_detail_id`(NULL 허용 FK), `nav_menu` 1행(SCR-MASTER-05) |
| 변경(DDL 18, 시드) | 기준정보 12개 그룹(상세 106행), `crop_master` 5, `work_code` 28, `permission` 71, `role_permission` 189, `role_data_scope` 7 |
| 상태 | `database/ddl/017_draft_adr0156_gap_fill.sql`, `018_seed_adr0156_master_data.sql`(및 016 동의 훅) — 2026-11-14 임시 PostgreSQL 15.18 빌드 검증 후 **live `farm_db`에 적용 완료**(적용 전 백업, 적용 후 건수·컬럼 확인) |
| 영향 | §2 필지·구획, §3 작형, §13 손익, §14 인증·OTP 사업자. 신규 Permission `OTP_PROVIDER_MANAGE`(Permission매핑표 v1.12) |


### DDL 19 — Idempotency-Key 저장소 (초안, 승인 대기, ADR-0157)

| 항목 | 내용 |
|---|---|
| 변경 | 신규 `idempotency_key`(사용자·키·메서드·경로 유일, 요청 해시, 응답 상태·본문, 48시간 만료) |
| 상태 | 초안 `database/ddl/019_draft_adr0157_idempotency.sql`. 임시 PostgreSQL 15.18에서 001·004~019 빌드와 제약(유일·메서드 CHECK·만료 기본값) 확인. **운영 DB에는 미적용** — 승인 후 적용 |
| 영향 | §0.5.3 금전·승인 API 14개의 중복 요청 방지. worker `idempotency_key_sweep` 작업(ADR-0083) |

DDL 변경 예정(DDL 11, 드라이런 후 승인 적용): `field_assignment`, `cost_log.recognition_basis`, `user_terms_consent_log`, `evidence_photo`(폐기·재해 증빙 통합), DDL 9·10 재작성 반영.

> **[ADR-0169, 2026-11-19]** `POST /auth/otp/verify` 성공 응답에 1회용 `signup_token`(유효 30분)이 포함되고, `POST /auth/signup`·비밀번호 재설정(본인) 요청은 `signup_token`을 필수로 보낸다. 임시 비밀번호 발급(`POST /users/{id}/password-reset`)은 대상의 활성 소속이 모두 호출자 농가에 속할 때만 가능하다. 초대(`POST /invitations`)의 역할은 FARM_OWNER·SYS_ADMIN만 5종 전부, 그 외 ACCOUNT_INVITE 보유 역할은 FIELD_WORKER·CONSULTANT만 가능하다. `POST /auth/otp/send`에는 IP당 분당 20회 제한(429)이 있다.

> **[ADR-0170, 2026-11-20]** 추가 조회 API: `GET /farm-businesses/{id}/members`(구성원·역할 목록, 전화번호 마스킹), `GET /farm-businesses/{id}/verifications`(자격검증 목록, 식별번호 원문 없음), `GET /verifications?status=PENDING`(SYS_ADMIN 전역 승인 대기 목록). `GET /auth/me`의 `user`에 `primary_role_code` 추가(표시용).

> **[ADR-0171, 2026-11-20]** `GET /auth/me`에 `global_permissions`(primary_role_code가 SYS_ADMIN인 활성 사용자의 전역 권한 코드, 그 외 빈 배열) 추가. `POST /users/{id}/password-reset`은 호출자가 SYS_ADMIN이면 농가 소속과 무관하게 SYS_ADMIN 경로(대표자에게만 발급)로 처리한다.
