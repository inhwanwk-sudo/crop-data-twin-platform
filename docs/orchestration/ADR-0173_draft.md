# ADR-0173 초안 — DDL 25: 알림 재시도 열·중복 방지 유일 제약, 오프라인 동기화 유일 제약, 조회 인덱스

> 상태: **초안(메인 세션이 DECISIONS.md에 등록 요청)**. 사용자 지시(2026-11-19: 구현 중 승인 사항은 권장안으로 자동 승인)에 따라 권장안 그대로 Accepted 처리 후 `database/ddl/025_draft_adr0173.sql`(임시 스키마 검증, 운영 적용은 Gate 5)을 만들면 된다. 번호 0173은 작성 시점 다음 번호이며, 등록 시점에 이미 사용되었다면 그다음 번호를 쓴다. 작성: product-planning-manager, 2026-11-20. **스키마 형태는 기술 승인 대상**이고 계획자는 DDL을 만들지 않는다.
> 근거(사실): W2 계획 중 DDL 001·009~024를 대조해 확인한 공백. ①은 W2 **WO-211(알림·푸시)의 선행**이다. ②~③은 필수는 아니지만 W2 WO-204(동기화 경쟁)·조회 성능(NFR-04~08 측정 전 선제)에 권장한다.

## ADR-0173. DDL 25 — `notification_log` 재시도 열·중복 방지, `work_log` 동기화 유일 제약, 조회 인덱스

- **상태**: Proposed
- **결정일**: 확인 필요
- **결정자**: 확인 필요
- **관련 소스**:
  - `database/ddl/001_create_tables.sql` `notification_log`(1192행~), `work_log`(500행~), 인덱스 절(1282~1358행)
  - `docs/design/영농경영플랫폼_아키텍처_운영설계서_v1.2.docx` §6(알림 발송 재시도 1분·5분·15분 후 FAILED, 지연 계획 알림 중복 방지 유일 제약), §8(동기화 `client_temp_id` 멱등)
- **관련 ADR**: ADR-0018(오프라인 멱등 키: 사용자+작형+작업일+작업유형+임시 ID), ADR-0052·0083·0086(알림·스케줄러·웹 푸시), ADR-0148, ADR-0164(DDL 21 `audit_log.entity_ref`)
- **대체 ADR**: 없음

### 문맥

1. 아키텍처 §6은 알림 발송을 "실패는 1분·5분·15분 재시도 후 FAILED"로, 지연 작업계획 알림을 "예정일이 지났는데 미완료인 계획마다 담당자 알림 1건(중복 방지 유일 제약)"으로 정했다. 그러나 DDL 001의 `notification_log`에는 시도 횟수·다음 시도 시각 열이 없고(`delivery_status`는 `PENDING/SENT/FAILED/READ`) 중복을 막는 유일 제약도 없다(인덱스는 수신자·관련 엔터티 조회용뿐). 구현자가 `related_data` JSONB에 재시도 상태를 몰래 넣거나 앱 수준 검사만으로 중복을 막게 된다.
2. ADR-0018은 동기화 멱등 키를 사용자+작형+작업일+작업유형+임시 ID로 정했다. `work_log`에는 `client_temp_id` 열이 있으나 이 조합의 유일 제약이 없어, 같은 배치가 동시에 두 번 도착하면(재시도·다중 기기) 앱 잠금 없이는 중복 행이 생길 수 있다.
3. W2 조회 패턴(작업일지 작형·일자 필터, 담당자 '오늘 할 일', 알림 발송 큐, 문자열 키 감사 이력 조회)에 맞는 인덱스가 없다. `audit_log`는 DDL 21 이후 `entity_ref`로도 조회되는데 인덱스는 `(entity_type, entity_id)`뿐이다.

### 고려한 선택지

1. **DDL 25로 열·유일 제약·인덱스를 추가**(권장).
2. 앱 수준 잠금·JSONB 상태로 해결하고 DDL 변경 없음 — 다중 프로세스·재시작에서 중복·유실 위험, 아키텍처 §6의 "유일 제약" 문구와 불일치.
3. 알림 재시도를 별도 큐 테이블로 분리 — MVP에는 과하다(구성 요소 최소화 원칙, ADR-0157).

### 결정 (제안)

1. **`notification_log` 재시도**: `attempt_count INTEGER NOT NULL DEFAULT 0`, `next_attempt_at TIMESTAMPTZ`(NULL=즉시 대상), `last_error TEXT`(오류 코드·요약만, 키·구독 값 금지). 발송 대상 판정은 `delivery_status='PENDING' AND (next_attempt_at IS NULL OR next_attempt_at <= now())`이며, 아키텍처의 "QUEUED"는 DDL의 `PENDING`과 같은 뜻으로 쓴다(CHECK 값은 바꾸지 않는다). 실패는 1분·5분·15분 후 재시도하고 3회 실패하면 `FAILED`(앱 규칙).
2. **지연 계획 알림 중복 방지**: 부분 유일 인덱스 `uq_notification_overdue_once ON notification_log(recipient_user_id, related_entity_type, related_entity_id, notification_type) WHERE notification_type = 'WORK_PLAN_OVERDUE'` — 같은 계획에 대해 같은 수신자에게 1건만. 담당자가 재할당되면 새 수신자는 새 1건을 받는다. 기존 행은 모두 이 유형이 없으므로 영향 없음.
3. **동기화 유일 제약**: 부분 유일 인덱스 `uq_work_log_sync_key ON work_log(user_id, crop_cycle_id, log_date, COALESCE(work_code_id, '00000000-0000-0000-0000-000000000000'::uuid), client_temp_id) WHERE client_temp_id IS NOT NULL`. 취소된 행도 같은 키를 점유한다(재전송이 새 행을 만들지 않도록 최초 결과를 돌려주기 위함).
4. **인덱스**: `idx_audit_log_entity_ref ON audit_log(entity_type, entity_ref) WHERE entity_ref IS NOT NULL`, `idx_work_log_cycle_date ON work_log(crop_cycle_id, log_date)`, `idx_work_plan_assignee_date ON work_plan(assignee_id, <예정일 열>)` `[확인 필요: work_plan 예정일 열 이름을 DDL 001과 대조]`, `idx_notification_dispatch ON notification_log(delivery_status, next_attempt_at) WHERE delivery_status = 'PENDING'`.
5. 적용: 임시 스키마(`test_<난수>`)에서 001·004~025 빌드와 TC-DB 케이스(제약 목록 단언)로 검증하고, 운영 `farm_db` public 적용은 Gate 5 별도 승인(ADR-0159·0164와 같은 방식). 적용 전 기존 행이 유일 제약을 위반하면 위반 행을 먼저 보고한다(현재 두 테이블 모두 사용 전이라 0행 예상).

### 결정 이유

- 유일 제약을 DB가 쥐면 다중 프로세스·재시작·재전송에서도 "한 번만"이 지켜지고, 앱 코드는 충돌을 정상 흐름(이미 처리됨)으로 다룰 수 있다.
- 열 3개는 JSONB 우회보다 조회·재시도 판정이 단순하고 마이그레이션 위험이 작다.

### 영향

- DDL 25 초안 추가. WO-211은 이 DDL이 임시 스키마에 있어야 시작한다. WO-204는 DDL 없이도 앱 잠금으로 동작하지만 DDL이 있으면 유일 제약 위반을 멱등 응답으로 변환한다. TC-DB 중 인덱스·제약 목록 단언이 있다면 qa가 기대값을 갱신한다.
- 위험: 부분 유일 인덱스는 `ON CONFLICT` 대상 지정 시 인덱스 조건을 함께 써야 한다(구현 주의).

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 변경 없음
- [x] 데이터 모델 — DDL 25 초안
- [ ] API·화면 문서 — 변경 없음
- [x] 설정·코드 — WO-204·WO-211
- [x] 테스트 — TC-DB 제약 단언

### 검증 방법

임시 스키마에서 001·004~025 빌드 오류 0. 같은 계획 알림 2건 INSERT는 두 번째가 유일 위반, 같은 동기화 키 2건 INSERT는 두 번째가 유일 위반, 취소 행도 키를 점유, 인덱스가 존재하고 `EXPLAIN`에서 작형·일자 조회가 인덱스를 쓴다.
