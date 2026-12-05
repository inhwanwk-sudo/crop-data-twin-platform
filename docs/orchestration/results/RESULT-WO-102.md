# RESULT-WO-102 — 품종(신뢰등급)·외부데이터 소스·기준정보 이력 (FR-MASTER-02/03/04/09)

## ① 요약
**PASS.** 대상 BE 케이스 41건 전부 구현·통과(skip 0). ruff·mypy 오류 0. DDL·명세·케이스 수정 0, 커밋·푸시·설치 0, 운영 farm_db public 접근 0(임시 스키마만), `core/**`·`main.py` 변경 0(라우터는 `register_module_routers`가 자동 등록).

## ② 변경 파일 (허용 경로 내)
- `backend/app/modules/variety/{__init__,schemas,router}.py` — 품종 GET/POST/PATCH/cancel, `GET /code-details/{id}/history`.
- `backend/app/modules/data_source/{__init__,router}.py` — `GET/POST /data-sources`.
- `tests/backend/integration/variety/{conftest,var_tcmark,test_variety_api}.py`, `tests/backend/integration/data_source/{conftest,ds_tcmark,test_data_source_api}.py`.
- 같은 동작이라 케이스 ID를 병기한 기존 파일(WO-101b 경로): `tests/backend/integration/master_code/test_master_code_{crops,details}.py`에 09-01~09-07·09-12·04-02.
- 산출물: `reports/junit-it-variety.xml`(variety+data_source), `reports/junit-all-be-wo102.xml`(전체).

## ③ 실행 명령과 결과
- `python -m pytest tests/backend/integration/variety tests/backend/integration/data_source -p no:cacheprovider --junitxml=reports/junit-it-variety.xml` → **첫 실행 112 passed, 2 failed**(이력 테스트의 `LIKE '%…%'`를 psycopg2가 포맷 문자로 해석한 테스트 코드 오류, 정규식 `~`로 수정) → 재실행 **114 passed, 0 failed, 0 skipped**.
- 전체(`unit+integration+db`) 1131 passed, 23 failed — 실패는 모두 타 WO 소관(상세는 RESULT-WO-101b ④).
- 테스트-우선: 테스트를 구현 전에 작성했으나 구현 없는 상태의 실패 실행은 따로 남기지 못했다(구현 직후 첫 실행). 정직하게 기록.

## ④ TC 통과표 (PASS)
- FR-MASTER-02: 02-01·02·03·04·05·06·07·08·09·10·13·14·15
- FR-MASTER-03: 03-01·02·03·04·07·08
- FR-MASTER-04: 04-01·02(master_code 테스트에 병기)·03·06·07
- FR-MASTER-09: 09-01~07(master_code 병기)·08·09·10·11·12(master_code 병기)·15·16
추가: 하이픈 거부(앱 400 + DB CHECK 직접 SQL), 품종코드 동결, 중복 400, 읽기·쓰기 권한 분리, 무토큰 401.

## ⑤ 설계 공백·불일치·가정
- **B1 읽기 권한**: 명세는 품종 GET을 `CODE_MASTER_MANAGE`, `/data-sources`를 `DATA_SOURCE_MANAGE`로 적었다. ADR-0166과 케이스 03-08("조회는 DATA_SOURCE_VIEW")·04-01/04-03(VIEW)에 맞춰 **GET은 `CODE_MASTER_VIEW`/`DATA_SOURCE_VIEW`**, 쓰기는 MANAGE로 했다(품종은 ADR-0166의 선택 목록 근거를 확장 적용 — 메인 세션 승인 필요). 시드상 VIEW는 6역할(FIELD_WORKER 제외, RESULT-WO-101b ③).
- **B2 충돌 케이스(qa 정정)**: 02-01·02-10(허용 FO·SA / 거부 FM·SM·AM·CO), 03-01·03-04(동일 패턴), **03-08("FIELD_WORKER GET → 200")은 시드(FW에 DATA_SOURCE_VIEW 없음)와 모순** → 코드는 시드를 따라 FW GET 403. 테스트는 시드 기준, 주석에 사유.
- **B3 PATCH 필수 필드 제거 단계**(02-05): PATCH는 부분 수정이라 해당 단계 미구현(ADR-0166이 확인). POST 02-03은 케이스대로 variety_code·confidence_level·review_status·attributes 모두 필수(+ DDL NOT NULL인 variety_name 필수).
- **B4 품종**: `variety_name`은 명세 필드 목록에 없으나 DDL NOT NULL이고 케이스 02-13이 사용. 생성 시 `review_status`는 DRAFT/REVIEWED/APPROVED만, DEPRECATED는 cancel 경로로만(PATCH도 400). 사용 종료된 품종 수정은 409. `variety_code`는 하이픈 400, 작형이 참조하면 변경 409(crop_code와 같은 가드). 중복 코드는 400(`code=duplicate`). 취소된 작물에 등록은 409. 취소 품종은 기본 목록에서 제외(`?include_cancelled=true`로 포함), 단건 조회는 가능, 물리 삭제 없음.
- **B5 PATCH 경로**: 케이스 문구의 `PATCH /crops/{crop_id}/varieties`는 명세의 `PATCH /varieties/{id}`로 구현.
- **B6 09-15**: 시드(DDL 18)가 이미 ONION·GARLIC·SWEETPOTATO·PEPPER를 등록해 두어 "각각 201"은 재현 불가. 4종 존재 + 재등록 400을 검증하고 201 경로는 master_code의 신규 코드 등록 테스트로 갈음. 케이스 문구 정정 요청.
- **B7 data-sources**: Core 필수 = source_org·source_name·source_url·license_type(케이스 03-03), 나머지 선택(`checked_at`은 날짜 또는 ISO 일시를 받아 날짜만 저장). `review_status` 기본 PENDING_REVIEW, 등록 시 4값 지정 가능(명세 `review_status?`). PATCH·상태 전이·자동 연동은 만들지 않음(명세 Core에 없음). PROHIBITED 별도 규칙은 명세에 없어 저장만.
- **B8 이력**: `GET /code-details/{id}/history`는 `audit_log`(entity_type='code_detail')를 오래된 순으로 반환, 코드 상세가 없으면 404. 전용 이력 테이블 없음(테스트로 확인). 생성·수정·비활성(CANCEL) 행이 WO-101에서 이미 남는다.

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- 공유 파일 변경 없음. 헬퍼(하이픈 검사·중복 변환)는 모듈마다 작은 복사본을 두었다 — 공용화가 필요하면 `core/`에 요청.
- WO-201(작형): 품종·작물 선택 목록은 VIEW 권한이며 시드 때문에 FIELD_WORKER는 403. `crop_variety.variety_code`·`crop_master.crop_code`는 하이픈 불가(DB CHECK 있음), `cultivation_type`(CULTIVATION_TYPE 상세코드)은 DB CHECK가 `crop_cycle`에만 있어 작형 생성 시 하이픈 검증이 필요.

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션. 매트릭스 미갱신(qa 전용).

## ⑧ 남은 일
qa의 케이스 정정(B2·B3·B5·B6), 메인의 B1·시드 FIELD_WORKER 결정. 확인 못 한 것: 실서버 기동·프런트 연동·부하.
