-- ============================================================
-- DDL 6 addendum — ADR-0072(초대 만료 정책: 발송 후 6일, expires_at)
-- ADR-0073(정산 잠금 기준 판매일)은 DDL 변경이 없다.
-- 상태: 적용 완료(2026-10-05, farm_db). 임시 스키마 드라이런 후 BEGIN/COMMIT으로 적용. 001_create_tables.sql에도 반영되어 있다(신규 빌드용).
-- 이미 생성된 DB에는 아래 순서로 적용한다. 실 DB 적용은 승인 후 별도 실행 기록을 남긴다.
-- 적용 전 검증: 임시 스키마에서 전체 빌드 후 적용.
-- ============================================================

-- 1) 컬럼 추가(우선 NULL 허용)
ALTER TABLE farm_business_invitation ADD COLUMN IF NOT EXISTS expires_at TIMESTAMPTZ;

-- 2) 기존 행 백필: 발송 시각 + 6일
UPDATE farm_business_invitation
   SET expires_at = invited_at + interval '6 days'
 WHERE expires_at IS NULL;

-- 3) 새 행은 항상 값이 있어야 한다(신규 INSERT는 서버가 명시 설정, 기본값은 발송 시각 기준 6일 근사)
ALTER TABLE farm_business_invitation ALTER COLUMN expires_at SET DEFAULT (now() + interval '6 days');
ALTER TABLE farm_business_invitation ALTER COLUMN expires_at SET NOT NULL;

-- 검증 쿼리(적용 후 0이어야 함)
-- SELECT count(*) FROM farm_business_invitation WHERE expires_at IS NULL;
