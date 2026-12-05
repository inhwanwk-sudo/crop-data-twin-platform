-- ============================================================
-- DDL 23 초안 — ADR-0167: FIELD_WORKER 에 CODE_MASTER_VIEW 부여(시드 보완)
-- 상태: 초안(미적용). 임시 스키마에서 001·004~023 빌드로 검증, 운영 적용은 Gate 5 별도 승인.
-- 이유: 작업일지·작업계획 입력 화면의 작업코드·작물·품종 선택 목록에 현장작업자가 필요하다.
-- ============================================================
BEGIN;
INSERT INTO role_permission (role_code, permission_id)
SELECT 'FIELD_WORKER', p.permission_id
FROM permission p
WHERE p.permission_code = 'CODE_MASTER_VIEW'
ON CONFLICT DO NOTHING;
COMMIT;
