-- ============================================================
-- DDL 26 초안 — ADR-0077 자재 품목 키를 재고 원장(material_stock_txn)에도 둔다 (WO-206)
-- 상태: 초안(미적용). 임시 스키마에서 001·004~026 순서 빌드로 검증, 운영 적용은 Gate 5 별도 승인.
-- 근거: POST /materials/stock 은 material_type(4종 고정)·material_name 을 받고 GET /materials/stock 은
--       material_type·material_name_key 로 조회한다(API 명세 Core v1.26 §6). material_stock_txn 에는 두 값을
--       담을 열이 없었다(WO-205 RESULT §5 B-6). 모든 변경은 NULL 허용 열 추가 + 인덱스이며 기존 행은 바꾸지 않는다.
--       투입 차감(USAGE_DEDUCTION) 행은 related_input_usage_id → input_usage.material_type 으로 분류를 읽고,
--       키는 이름에서 서버가 같은 규칙(ADR-0077 §4)으로 다시 만든다 — 그래서 백필이 필요 없다.
-- ============================================================
BEGIN;

ALTER TABLE material_stock_txn ADD COLUMN material_type TEXT
    CHECK (material_type IS NULL OR material_type IN ('FERTILIZER', 'PESTICIDE', 'SEED', 'OTHER'));
ALTER TABLE material_stock_txn ADD COLUMN material_name_key TEXT;
COMMENT ON COLUMN material_stock_txn.material_type IS 'ADR-0077: 수동 입력 행(구매·입고·조정)의 대분류. 투입 차감 행은 NULL(input_usage.material_type 로 판별)';
COMMENT ON COLUMN material_stock_txn.material_name_key IS 'ADR-0077 §4: 정규화 품목 키(NFKC·소문자·공백 제거). 수동 입력 행에 서버가 채움';

CREATE INDEX idx_material_stock_txn_item
    ON material_stock_txn(farm_business_id, material_type, material_name_key, unit);

COMMIT;
