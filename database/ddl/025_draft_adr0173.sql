-- ============================================================
-- DDL 25 초안 — ADR-0173: 알림 재시도·중복 방지, 동기화 유일 제약, 조회 인덱스
-- 상태: 초안(미적용). 임시 스키마에서 001·004~025 순서 빌드로 검증, 운영 적용은 Gate 5 별도 승인.
-- ============================================================
BEGIN;

-- ① notification_log 재시도 열 (아키텍처 §6: 1분·5분·15분 후 FAILED)
ALTER TABLE notification_log ADD COLUMN attempt_count INTEGER NOT NULL DEFAULT 0 CHECK (attempt_count >= 0);
ALTER TABLE notification_log ADD COLUMN next_attempt_at TIMESTAMPTZ;
ALTER TABLE notification_log ADD COLUMN last_error TEXT;
COMMENT ON COLUMN notification_log.last_error IS 'ADR-0173: 오류 코드·요약만(키·구독 값 금지)';

-- ② 지연 계획 알림 중복 방지: 같은 계획·같은 수신자에게 1건
CREATE UNIQUE INDEX uq_notification_overdue_once
    ON notification_log(recipient_user_id, related_entity_type, related_entity_id, notification_type)
    WHERE notification_type = 'WORK_PLAN_OVERDUE';

-- ③ 오프라인 동기화 멱등 유일 제약 (ADR-0018: 사용자+작형+작업일+작업유형+임시 ID), 취소 행도 키를 점유
CREATE UNIQUE INDEX uq_work_log_sync_key
    ON work_log(user_id, crop_cycle_id, log_date,
                COALESCE(work_code_id, '00000000-0000-0000-0000-000000000000'::uuid), client_temp_id)
    WHERE client_temp_id IS NOT NULL;

-- ④ 조회 인덱스
CREATE INDEX idx_audit_log_entity_ref ON audit_log(entity_type, entity_ref) WHERE entity_ref IS NOT NULL;
CREATE INDEX idx_work_log_cycle_date ON work_log(crop_cycle_id, log_date);
CREATE INDEX idx_work_plan_assignee_date ON work_plan(assignee_id, planned_date);
CREATE INDEX idx_notification_dispatch ON notification_log(delivery_status, next_attempt_at) WHERE delivery_status = 'PENDING';

COMMIT;
