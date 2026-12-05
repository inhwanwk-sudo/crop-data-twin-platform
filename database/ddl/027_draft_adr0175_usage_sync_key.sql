-- ============================================================
-- DDL 27 초안 — ADR-0175: 오프라인 하위 기록 동기화 멱등 키
-- 상태: 초안(미적용). 임시 스키마에서 001·004~027 빌드로 검증, 운영 적용은 Gate 5 별도 승인.
-- ============================================================
BEGIN;
ALTER TABLE input_usage ADD COLUMN client_temp_id TEXT;
ALTER TABLE labor_usage ADD COLUMN client_temp_id TEXT;
ALTER TABLE equipment_usage ADD COLUMN client_temp_id TEXT;
CREATE UNIQUE INDEX uq_input_usage_sync_key ON input_usage(work_log_id, client_temp_id) WHERE client_temp_id IS NOT NULL;
CREATE UNIQUE INDEX uq_labor_usage_sync_key ON labor_usage(work_log_id, client_temp_id) WHERE client_temp_id IS NOT NULL;
CREATE UNIQUE INDEX uq_equipment_usage_sync_key ON equipment_usage(work_log_id, client_temp_id) WHERE client_temp_id IS NOT NULL;
COMMIT;
