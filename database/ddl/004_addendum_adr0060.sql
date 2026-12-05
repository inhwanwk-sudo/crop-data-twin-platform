-- ============================================================
-- DDL 4 addendum — ADR-0060 (승인 대상 항목 중 확정분)
--   1) disaster_log.incident_location geometry(Point, 4326)   재해 발생 지점 (NULL 허용)
--   2) harvest_log.weighing_slip_photo_url TEXT               계근표 사진 1장 (NULL 허용)
--   3) audit_log.actor_role TEXT                              감사 필드 행위자 역할 (NULL 허용, ADR-0058)
-- 원칙: 전부 NULL 허용 신규 컬럼. 기존 컬럼 변경·삭제 없음.
-- 001_create_tables.sql의 해당 테이블 정의에도 같은 컬럼을 반영했다(신규 빌드용).
-- 상태: 적용 대상(2026-10-05 사용자 승인). 실 DB 적용은 임시 스키마 드라이런 후 BEGIN/COMMIT.
-- ============================================================

ALTER TABLE disaster_log ADD COLUMN IF NOT EXISTS incident_location geometry(Point, 4326);
ALTER TABLE harvest_log ADD COLUMN IF NOT EXISTS weighing_slip_photo_url TEXT;
ALTER TABLE audit_log ADD COLUMN IF NOT EXISTS actor_role TEXT;

-- 검증 쿼리(적용 후 세 컬럼이 NULL 허용으로 존재하고, 기존 행 수가 변하지 않아야 함)
-- SELECT table_name, column_name, is_nullable FROM information_schema.columns
--  WHERE (table_name, column_name) IN (('disaster_log','incident_location'),('harvest_log','weighing_slip_photo_url'),('audit_log','actor_role'));
