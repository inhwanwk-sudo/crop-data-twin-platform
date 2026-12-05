-- ============================================================
-- DDL 29 초안 — ADR-0181 (ADR-0178 §5 포함): market_risk_log 농장 열, W3 보강 열·시드, evidence_photo.description
-- 상태: 초안(미적용). 임시 스키마에서 001·004~029 순서 빌드로 검증, 운영 적용은 Gate 5 별도 승인.
-- 성격: 순수 추가(열 추가·NULL 허용 또는 DEFAULT, 시드 1행). 기존 동작을 바꾸지 않는다.
--       유일한 NOT NULL 승격은 market_risk_log.farm_business_id이며, 백필 후 남는 행이 있으면 중단한다(가드).
-- ============================================================
BEGIN;

-- ① market_risk_log.farm_business_id (ADR-0181 결정 1: 작형 없는 기록의 데이터 격리, ADR-0031)
ALTER TABLE market_risk_log
    ADD COLUMN farm_business_id UUID REFERENCES farm_business(farm_business_id) ON DELETE RESTRICT;
-- 백필 1: 작형이 있는 행은 작형의 농장(crop_cycle.farm_business_id, 없으면 필지의 농장)
UPDATE market_risk_log m
   SET farm_business_id = COALESCE(cc.farm_business_id, f.farm_business_id)
  FROM crop_cycle cc LEFT JOIN field f ON f.field_id = cc.field_id
 WHERE cc.crop_cycle_id = m.crop_cycle_id AND m.farm_business_id IS NULL;
-- 백필 2: 작형이 없는 행은 작성자의 소속 농장이 정확히 하나일 때만 채운다(모호하면 비워 두어 아래 가드가 막는다)
UPDATE market_risk_log m
   SET farm_business_id = x.farm_business_id
  FROM (SELECT user_id, min(farm_business_id::text)::uuid AS farm_business_id
          FROM user_farm_business GROUP BY user_id HAVING count(DISTINCT farm_business_id) = 1) x
 WHERE m.farm_business_id IS NULL AND m.crop_cycle_id IS NULL AND x.user_id = m.created_by;
-- 가드: 백필되지 않은 행이 있으면 중단(빈 테이블이면 trivially 통과). 수동 매핑 후 재실행한다.
DO $$
DECLARE n BIGINT;
BEGIN
    SELECT count(*) INTO n FROM market_risk_log WHERE farm_business_id IS NULL;
    IF n > 0 THEN
        RAISE EXCEPTION 'DDL 29: % market_risk_log row(s) have no determinable farm_business_id; map them by hand first', n;
    END IF;
END $$;
ALTER TABLE market_risk_log ALTER COLUMN farm_business_id SET NOT NULL;
CREATE INDEX idx_market_risk_log_farm ON market_risk_log(farm_business_id, observed_date DESC);
COMMENT ON COLUMN market_risk_log.farm_business_id IS
    'ADR-0181: 기록이 속한 영농경영계정. 작형이 있으면 작형의 농장과 같아야 한다(서비스가 검증, 400).';

-- ② payment_log.updated_at / updated_by (ADR-0178 §5: 낙관적 잠금용)
ALTER TABLE payment_log ADD COLUMN updated_at TIMESTAMPTZ NOT NULL DEFAULT now();
ALTER TABLE payment_log ADD COLUMN updated_by UUID REFERENCES app_user(app_user_id) ON DELETE SET NULL;
-- 백필: 기존 행의 최종 갱신 시각은 취소 시각, 없으면 생성 시각
UPDATE payment_log SET updated_at = COALESCE(cancelled_at, created_at);

-- ③ sales_log.sales_channel_name (ADR-0178 §5: 판매채널 OTHER의 명칭)
ALTER TABLE sales_log ADD COLUMN sales_channel_name TEXT;

-- ④ cost_log.equipment_code_id (ADR-0178 §5: 장비 비용 연결, code_category='EQUIPMENT_TYPE')
ALTER TABLE cost_log ADD COLUMN equipment_code_id UUID REFERENCES code_detail(detail_id) ON DELETE SET NULL;

-- ⑤ LAND_RENT_COST 비용 상세 코드 시드(FR-COST-06; ETC 대분류 아래), 이미 있으면 건너뜀
INSERT INTO code_detail (category_id, parent_detail_id, detail_code, detail_name, review_status)
SELECT p.category_id, p.detail_id, 'LAND_RENT_COST', '임차료(농지)', 'APPROVED'
  FROM code_detail p JOIN code_category c ON c.category_id = p.category_id
 WHERE c.category_group = 'COST_CATEGORY' AND c.category_code = 'COST_CATEGORY' AND p.detail_code = 'ETC'
   AND NOT EXISTS (SELECT 1 FROM code_detail d WHERE d.category_id = p.category_id AND d.detail_code = 'LAND_RENT_COST');

-- ⑥ evidence_photo.description (ADR-0181 결정 3: 재해·재고 증빙 사진 설명, NULL 허용)
ALTER TABLE evidence_photo ADD COLUMN description TEXT;

COMMIT;
