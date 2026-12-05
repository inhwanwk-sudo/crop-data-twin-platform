-- ============================================================
-- DDL 8 초안 — ADR-0080(마감 재오픈 요청 상태)
-- 상태: 적용 완료(2026-10-05, farm_db). 임시 스키마 드라이런 후 BEGIN/COMMIT으로 적용. 001 close_period 정의에도 반영(신규 빌드용).
-- 원칙: 전부 NULL 허용 신규 열. 기존 열 변경·삭제 없음.
-- 요청 상태 판정: reopen_requested_at IS NOT NULL AND reopened_at IS NULL → 대기(REQUESTED)
-- ============================================================

ALTER TABLE close_period ADD COLUMN IF NOT EXISTS reopen_requested_at TIMESTAMPTZ;
ALTER TABLE close_period ADD COLUMN IF NOT EXISTS reopen_requested_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL;
ALTER TABLE close_period ADD COLUMN IF NOT EXISTS reopen_request_reason TEXT;

-- 검증 쿼리(적용 후)
-- SELECT column_name, is_nullable FROM information_schema.columns
--  WHERE table_name = 'close_period' AND column_name IN ('reopen_requested_at','reopen_requested_by','reopen_request_reason');
