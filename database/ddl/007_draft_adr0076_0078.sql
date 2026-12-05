-- ============================================================
-- DDL 7 초안 — ADR-0077(안전재고 품목 키), ADR-0078(생육 조사 열)
-- 상태: 적용 완료(2026-10-05, farm_db). 임시 스키마 드라이런 후 BEGIN/COMMIT으로 적용. 001·005 정의에도 반영되어 있다(신규 빌드용).
-- ADR-0076(장비)은 DDL 변경이 없다.
-- 원칙: 전부 NULL 허용 신규 열. 기존 열 변경·삭제 없음.
-- ============================================================

-- ADR-0078: 생육 조사 열 (출수율 0~100, 등숙상태 제안 값 3개, 도복여부)
ALTER TABLE growth_observation ADD COLUMN IF NOT EXISTS heading_rate_pct NUMERIC
    CHECK (heading_rate_pct IS NULL OR (heading_rate_pct >= 0 AND heading_rate_pct <= 100));
ALTER TABLE growth_observation ADD COLUMN IF NOT EXISTS ripening_status TEXT
    CHECK (ripening_status IS NULL OR ripening_status IN ('MILKY', 'DOUGH', 'RIPE'));
ALTER TABLE growth_observation ADD COLUMN IF NOT EXISTS lodging_yn BOOLEAN;

-- ADR-0077: 안전재고 키 (대분류 + 정규화 품목명 + 단위)
ALTER TABLE material_safety_stock ADD COLUMN IF NOT EXISTS material_type TEXT
    CHECK (material_type IS NULL OR material_type IN ('FERTILIZER', 'PESTICIDE', 'SEED', 'OTHER'));
ALTER TABLE material_safety_stock ADD COLUMN IF NOT EXISTS material_name_key TEXT;

-- 검증 쿼리(적용 후)
-- SELECT table_name, column_name, is_nullable FROM information_schema.columns
--  WHERE (table_name, column_name) IN (('growth_observation','heading_rate_pct'),('growth_observation','ripening_status'),
--                                     ('growth_observation','lodging_yn'),('material_safety_stock','material_type'),
--                                     ('material_safety_stock','material_name_key'));
