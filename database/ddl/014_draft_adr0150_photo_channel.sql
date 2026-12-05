-- ============================================================
-- DDL 14 초안 — ADR-0150(PC 사진 등록 확장 + PhotoReviewModal)
-- 상태: 초안(제안). 설계 승인 전에는 실행하지 않는다. 승인 시 임시 스키마 드라이런 후 BEGIN/COMMIT.
-- 적용 순서: DDL 9 → 10 → 11 → 12 → 13 → 14.
-- 배경: SCR-WORK-M-01에서 추가한 첨부 사진을 PC 어디서 리뷰·관리하는지 사용자가 질문한 데서
--       출발(ADR-0149)해, 플랫폼 전역의 다중 사진 테이블 3개(work_log_photo·observation_photo·
--       evidence_photo)에 "PC에서도 등록 가능 + 어느 채널에서 올렸는지 구분"을 통일 적용한다.
--       레거시 테이블 growth_stage_photo는 대응 FR이 없어(API 명세 Extended v1.8 §레거시 각주)
--       범위에서 제외한다. harvest_log.weighing_slip_photo_url(계근표, 단일 URL 컬럼)도
--       다중 사진 목록이 아니라 범위 밖이다.
-- ============================================================

BEGIN;

-- ------------------------------------------------------------
-- [1] 업로드 채널 구분 — 3개 테이블 공통. 기존 행은 전부 모바일에서 온 것이므로 기본값 'MOBILE'.
--     업무 PK당 전체 상한(모바일+PC 합산)은 기존 그대로 유지한다: work_log_photo·evidence_photo는
--     기존 5장(ADR-0087·ADR-0104/0106), observation_photo는 이번에 처음 5장으로 상한을 신설한다
--     (기존에 상한이 없었다 — ADR-0150 결정). PC 채널 자체의 상한(업무 PK당 최대 3장)은 두 상한
--     모두 API 계층에서 건수 조회로 검사한다(work_log_photo의 5장 상한도 DB CHECK가 아니라 API
--     계층 검사였던 기존 관례와 동일 — DB에는 채널 구분 컬럼만 둔다).
-- ------------------------------------------------------------
ALTER TABLE work_log_photo ADD COLUMN IF NOT EXISTS upload_channel TEXT NOT NULL DEFAULT 'MOBILE';
ALTER TABLE work_log_photo DROP CONSTRAINT IF EXISTS chk_work_log_photo_upload_channel;
ALTER TABLE work_log_photo ADD CONSTRAINT chk_work_log_photo_upload_channel
    CHECK (upload_channel IN ('MOBILE', 'PC'));

ALTER TABLE observation_photo ADD COLUMN IF NOT EXISTS upload_channel TEXT NOT NULL DEFAULT 'MOBILE';
ALTER TABLE observation_photo DROP CONSTRAINT IF EXISTS chk_observation_photo_upload_channel;
ALTER TABLE observation_photo ADD CONSTRAINT chk_observation_photo_upload_channel
    CHECK (upload_channel IN ('MOBILE', 'PC'));

ALTER TABLE evidence_photo ADD COLUMN IF NOT EXISTS upload_channel TEXT NOT NULL DEFAULT 'MOBILE';
ALTER TABLE evidence_photo DROP CONSTRAINT IF EXISTS chk_evidence_photo_upload_channel;
ALTER TABLE evidence_photo ADD CONSTRAINT chk_evidence_photo_upload_channel
    CHECK (upload_channel IN ('MOBILE', 'PC'));

-- 채널별 집계 조회(관리자 검토 큐·PC 추가 가능 여부 계산)에 쓰일 인덱스
CREATE INDEX IF NOT EXISTS idx_work_log_photo_channel ON work_log_photo(work_log_id, upload_channel) WHERE cancelled_at IS NULL;
CREATE INDEX IF NOT EXISTS idx_observation_photo_channel ON observation_photo(growth_observation_id, pest_log_id, upload_channel);
CREATE INDEX IF NOT EXISTS idx_evidence_photo_channel ON evidence_photo(disaster_log_id, inventory_txn_id, upload_channel) WHERE cancelled_at IS NULL;

COMMIT;

-- ------------------------------------------------------------
-- 검증 쿼리 (적용 후)
-- SELECT column_name FROM information_schema.columns WHERE table_name IN
--   ('work_log_photo','observation_photo','evidence_photo') AND column_name = 'upload_channel';
-- SELECT upload_channel, count(*) FROM work_log_photo GROUP BY upload_channel; -- 전부 'MOBILE'이어야 함(마이그레이션 직후)
-- SELECT work_log_id, count(*) FROM work_log_photo WHERE cancelled_at IS NULL GROUP BY work_log_id HAVING count(*) > 5; -- 0행
-- ------------------------------------------------------------
