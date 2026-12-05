-- ============================================================
-- DDL 13 초안 — ADR-0147(실적 작업량 컬럼 신설, CG-09 정식 결정화),
--              ADR-0148(동기화 충돌 PC 해결 파이프라인)
-- 상태: 초안(제안). 설계 승인 전에는 실행하지 않는다. 승인 시 임시 스키마 드라이런 후 BEGIN/COMMIT.
-- 적용 순서: DDL 9 → DDL 10 → DDL 11 → DDL 12 → DDL 13. 이 파일은 DDL 10 적용 후의 app_user 모양
--           (기본키 app_user_id UUID, 로그인 식별자 user_id TEXT UNIQUE)을 전제로 하지 않는다 —
--           work_log은 DDL 10의 영향을 받지 않는 테이블이라(참조 없음) 현재 라이브 DB 모양과 바로 호환된다.
-- 배경: API 명세(v1.17~v1.21, 5개 버전) 전부가 `actual_qty`/`actual_unit`를
--       "CG-09"(화면점검 등록부 코드)만 인용한 채 `POST /work-logs` 요청 필드로 올려 뒀으나,
--       이 결정을 뒷받침하는 ADR이 없고 work_log 테이블에 저장할 컬럼도 없었다(CLAUDE.md
--       "모든 결정은 ADR/BMD에만 존재한다" 원칙 위반 상태로 5개 버전 동안 방치됨). 이 DDL이
--       ADR-0147로 그 결정을 사후에 정식화하고, 비어 있던 컬럼을 채운다.
-- ============================================================

BEGIN;

-- ------------------------------------------------------------
-- [1] ADR-0147: 실적 작업량(계획 대비 실적 비교용) — CG-09
--     선택 입력(모든 작업유형에 수량 개념이 있는 건 아님). 단위는 자유 텍스트로 두고
--     "계획과 같은 단위 권장"을 API 계층에서 안내한다(엄격한 단위 코드 제약은 범위 밖).
-- ------------------------------------------------------------
ALTER TABLE work_log ADD COLUMN IF NOT EXISTS actual_qty NUMERIC;
ALTER TABLE work_log ADD COLUMN IF NOT EXISTS actual_unit TEXT;
ALTER TABLE work_log ADD CONSTRAINT chk_work_log_actual_qty_unit
    CHECK (actual_qty IS NULL OR actual_unit IS NOT NULL);

-- ------------------------------------------------------------
-- [2] ADR-0148: 동기화 충돌 데이터 보관 — SCR-WORK-M-02(모바일, 충돌 안내)와
--     SCR-WORK-01(PC, 해결)이 "같은 로컬/서버 값"을 봐야 하는데, 지금은 서버가
--     충돌을 감지한 순간 거부된 로컬 값을 버리고 sync_status만 'SYNC_FAILED'로
--     바꾼다 — PC 쪽에서 "로컬 값이 뭐였는지" 알 방법이 없었다. 충돌이 난 필드만
--     {필드명: {local, server}} 형태로 임시 보관하고, 해결되면(둘 중 하나 채택) NULL로
--     비운다. 새 테이블을 만들지 않는 이유(ADR-0046 원칙): 집계·시계열 조회 대상이
--     아니고 "해결 전까지만 존재하는 임시 데이터"라 JSONB가 더 맞는다.
-- ------------------------------------------------------------
ALTER TABLE work_log ADD COLUMN IF NOT EXISTS sync_conflict_data JSONB;
-- sync_status='SYNC_FAILED'가 아닌데 충돌 데이터가 남아있는 상태는 모순(해결되면 같이 비워야 함)
ALTER TABLE work_log ADD CONSTRAINT chk_work_log_sync_conflict_requires_failed
    CHECK (sync_conflict_data IS NULL OR sync_status = 'SYNC_FAILED');

COMMIT;

-- ------------------------------------------------------------
-- 검증 쿼리 (적용 후)
-- SELECT column_name FROM information_schema.columns WHERE table_name = 'work_log'
--   AND column_name IN ('actual_qty', 'actual_unit', 'sync_conflict_data');
-- SELECT count(*) FROM work_log WHERE actual_qty IS NOT NULL AND actual_unit IS NULL; -- 0
-- SELECT count(*) FROM work_log WHERE sync_conflict_data IS NOT NULL AND sync_status <> 'SYNC_FAILED'; -- 0
-- ------------------------------------------------------------
