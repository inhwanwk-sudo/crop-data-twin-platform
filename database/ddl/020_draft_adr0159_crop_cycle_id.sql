-- ============================================================
-- DDL 20 초안 — ADR-0159 crop_cycle_id 형식·불변성의 DB 강제 (ADR-0006/0050 이행, TC-DB-04, PD-23 선택지 1)
-- 상태: 초안(미적용). 임시 스키마에서 001·004~019 이후 순서 빌드로 검증한다. 운영 farm_db 적용은 Gate 5(배포) 시작 시 별도 승인.
-- 범위:
--   1) crop_cycle.crop_cycle_id 형식 CHECK: {재배연도 4자리}-{필지코드}-{작물코드}-{품종코드}-{재배방식코드}-{작형순번 4자리}
--      구성요소는 하이픈을 갖지 않는다(PD-23 결정).
--   2) 구성요소 코드 컬럼에 하이픈 금지 CHECK: field.field_code, crop_variety.variety_code, crop_master.crop_code,
--      crop_cycle.cultivation_type
--   3) crop_cycle_id 와 정체성 핵심 속성(field_id, season_year, crop_id, variety_id, cultivation_type, cycle_seq)의
--      UPDATE 차단 트리거. status 등 비핵심 속성 UPDATE 는 허용한다. 핵심 속성을 바꾸려면 새 crop_cycle_id 를 발급한다.
-- 테이블 추가 없음. 기존 파일은 수정하지 않는다.
-- 참고: crop_cycle.variety_id 의 FK(ON DELETE SET NULL) 동작도 UPDATE 이므로 트리거가 막는다. 사용 중인 품종의
--       물리 삭제가 거부되는 효과는 ADR-0019(물리 삭제 금지)와 같은 방향이다.
-- ============================================================

BEGIN;

-- 사전 검사: 기존 행이 새 규칙을 위반하면 목록을 보고하고 중단한다(트랜잭션 롤백).
DO $$
DECLARE
    bad TEXT;
BEGIN
    SELECT string_agg(crop_cycle_id, ', ') INTO bad
      FROM crop_cycle
     WHERE crop_cycle_id !~ '^[0-9]{4}-[^-]+-[^-]+-[^-]+-[^-]+-[0-9]{4}$' OR cultivation_type LIKE '%-%';
    IF bad IS NOT NULL THEN
        RAISE EXCEPTION 'DDL 20 사전 검사 실패: crop_cycle 위반 행 crop_cycle_id = %', bad;
    END IF;

    SELECT string_agg(field_id::text || ':' || field_code, ', ') INTO bad FROM field WHERE field_code LIKE '%-%';
    IF bad IS NOT NULL THEN
        RAISE EXCEPTION 'DDL 20 사전 검사 실패: field.field_code 에 하이픈이 있는 행 (field_id:field_code) = %', bad;
    END IF;

    SELECT string_agg(variety_id::text || ':' || variety_code, ', ') INTO bad FROM crop_variety WHERE variety_code LIKE '%-%';
    IF bad IS NOT NULL THEN
        RAISE EXCEPTION 'DDL 20 사전 검사 실패: crop_variety.variety_code 에 하이픈이 있는 행 (variety_id:variety_code) = %', bad;
    END IF;

    SELECT string_agg(crop_id::text || ':' || crop_code, ', ') INTO bad FROM crop_master WHERE crop_code LIKE '%-%';
    IF bad IS NOT NULL THEN
        RAISE EXCEPTION 'DDL 20 사전 검사 실패: crop_master.crop_code 에 하이픈이 있는 행 (crop_id:crop_code) = %', bad;
    END IF;
END $$;

-- 1) 구성요소 코드: 하이픈 금지 (crop_cycle_id 구분자와 충돌하지 않게 한다)
ALTER TABLE field         ADD CONSTRAINT chk_field_code_no_hyphen         CHECK (field_code        NOT LIKE '%-%');
ALTER TABLE crop_variety  ADD CONSTRAINT chk_crop_variety_code_no_hyphen  CHECK (variety_code      NOT LIKE '%-%');
ALTER TABLE crop_master   ADD CONSTRAINT chk_crop_master_code_no_hyphen   CHECK (crop_code         NOT LIKE '%-%');
ALTER TABLE crop_cycle    ADD CONSTRAINT chk_crop_cycle_cultivation_type_no_hyphen CHECK (cultivation_type NOT LIKE '%-%');

-- 2) crop_cycle_id 형식 (연도 4자리, 구성요소 4개는 하이픈 없는 1자 이상, 순번 4자리)
ALTER TABLE crop_cycle ADD CONSTRAINT chk_crop_cycle_id_format
    CHECK (crop_cycle_id ~ '^[0-9]{4}-[^-]+-[^-]+-[^-]+-[^-]+-[0-9]{4}$');

-- 3) 정체성 핵심 속성 불변 트리거
CREATE FUNCTION fn_crop_cycle_identity_immutable() RETURNS trigger
LANGUAGE plpgsql AS $fn$
BEGIN
    IF NEW.crop_cycle_id     IS DISTINCT FROM OLD.crop_cycle_id
    OR NEW.field_id          IS DISTINCT FROM OLD.field_id
    OR NEW.season_year       IS DISTINCT FROM OLD.season_year
    OR NEW.crop_id           IS DISTINCT FROM OLD.crop_id
    OR NEW.variety_id        IS DISTINCT FROM OLD.variety_id
    OR NEW.cultivation_type  IS DISTINCT FROM OLD.cultivation_type
    OR NEW.cycle_seq         IS DISTINCT FROM OLD.cycle_seq THEN
        RAISE EXCEPTION 'crop_cycle(%) 의 식별 속성은 변경할 수 없습니다. 새 crop_cycle_id 로 작형을 신규 생성하세요 (ADR-0006/0050/0159).', OLD.crop_cycle_id
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    RETURN NEW;
END
$fn$;

CREATE TRIGGER trg_crop_cycle_identity_immutable
    BEFORE UPDATE ON crop_cycle
    FOR EACH ROW EXECUTE FUNCTION fn_crop_cycle_identity_immutable();

COMMENT ON CONSTRAINT chk_crop_cycle_id_format ON crop_cycle IS
    'ADR-0159: {연도4}-{필지코드}-{작물코드}-{품종코드}-{재배방식코드}-{순번4}, 구성요소는 하이픈 없음(PD-23).';
COMMENT ON TRIGGER trg_crop_cycle_identity_immutable ON crop_cycle IS
    'ADR-0159: crop_cycle_id 및 field_id·season_year·crop_id·variety_id·cultivation_type·cycle_seq UPDATE 차단. 변경은 새 crop_cycle_id 발급.';

COMMIT;
