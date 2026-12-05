# RESULT-WO-007 — 파일 저장·제공(GET /files/{file_id}), 업로드 서비스(형식·크기·EXIF·HEIC), worker 골격

## ① 요약
**PASS(자기 보고, qa 독립 검증 전).** 이 WO는 FR·TC 완료를 주장하지 않는다(테스트 이름에 `TC-` 없음).

| 완료 조건 | 결과 | 근거 |
|---|---|---|
| 업로드 형식(jpeg·png·heic 허용, 그 밖 415) | PASS | 바이트로 판정(신고 타입·파일명 무시), GIF·WEBP·BMP·PDF·SVG·빈 파일·잘린 JPEG 모두 415 |
| 크기(10MB 초과 413, 정확히 10MB 허용) | PASS | 디코드 전 검사(잘못된 형식이어도 413 우선) |
| EXIF GPS 제거·방향 정규화 | PASS | JPEG·HEIC의 GPS IFD 제거, 다른 EXIF 태그도 전부 제거, PNG 텍스트 청크 제거, orientation=6 → 픽셀 회전(40x20 → 20x40) 후 태그 없음 |
| 저장 경로 규칙·상대 키 | PASS | `yyyy/mm/<uuid>.<ext>`(연·월 Asia/Seoul 기준, UTC 2/28 16:00 → 03월 확인), DB·반환값은 상대 키만, 경로 이탈·절대·역슬래시·드라이브·NUL 키 거부, 덮어쓰기 거부 |
| HEIC 처리(`pillow-heif`) | PASS | 설치되어 있음. HEIC → JPEG 변환 저장(가정, ⑤-1) |
| `/files/{id}` 3테이블 조회·권한·취소 404·키 비노출 | PASS | 3테이블 각각 소유자 200, 타 농가 403, 권한 없는 역할 403, 비로그인 401, 취소 404(권한 검사 이전), 조회 순서, 키 비노출, 검사기 미등록 시 403(fail closed) |
| 정적 공개 경로 없음 | PASS | `/uploads`·`/static`·`/media`·`/data/uploads`·`/api/v1/uploads`·`/{key}` 직접 접근 불가, 앱에 Mount 라우트 없음 |
| worker 단일 실행 잠금 | PASS | 스레드 2개·**별도 OS 프로세스 2개** 동시 실행 시 하나만 실행, 다른 작업은 서로 막지 않음, 실패 후에도 잠금 해제 |
| `idempotency_key_sweep` 작업 | PASS | 03:30 Asia/Seoul 등록, 작업이 만료 행만 삭제·커밋(주입한 함수 기준, 아래 주의), 실패 시 롤백 |
| `ruff check backend`, `mypy backend/app/core/files.py backend/app/worker` | PASS | All checks passed / no issues in 7 source files |

주의(확인 못 한 것): WO-006의 실제 `app.core.idempotency.sweep(conn)`은 아직 없어 **실제 sweep과의 연결은 검증하지 못했다**. 작업은 실행 시점에 그 함수를 import하며(없으면 RuntimeError), 테스트는 같은 시그니처의 주입 함수로 호출·커밋 방식만 검증했다. WO-006이 시그니처를 `sweep(conn)`으로 확정했는지 확인 필요.

## ② 변경 파일
신규(수정 가능 경로 안):
- `backend/app/core/files.py` — 업로드 서비스(`process_image`, `check_size`, `store_upload`, `make_relative_key`), 등록형 검사기(`register_file_owner_check`, `clear_file_owner_checks`, `FILE_TABLES`), `GET /files/{file_id}` 라우터(`router`)
- `backend/app/integrations/__init__.py`, `backend/app/integrations/storage/__init__.py`, `backend/app/integrations/storage/local.py` — `LocalStorage`, `StorageError`, `default_upload_root`
- `backend/app/worker/{__init__,__main__,locking,registry,jobs,runner}.py` — `python -m app.worker [--list|--run-once NAME]`
- `tests/backend/unit/files/{test_files_upload_service,test_worker_registry}.py`
- `tests/backend/integration/files/{conftest,files_helpers,test_files_endpoint,test_worker_lock_and_sweep}.py`

수정 가능 경로 밖(최소 변경, 모두 명시):
- `backend/app/main.py`: import 1줄 + `api.include_router(files_router)` 1줄(`/api/v1/files/{file_id}`가 실제 앱에 노출되도록). 병렬 WO(006·009)가 같은 파일을 만질 수 있어 두 줄만 추가함.
- `docs/orchestration/PENDING_DECISIONS.md`: PD-25(설계 공백 7건, 자동 승인 권장안) 추가. 지시에 따른 기록.

DDL·PRD·API·화면·Permission·matrix·test_cases·DECISIONS 수정 0건. `.env` 값 출력·기록 0건. farm_db public 접근 0건(모든 DB 작업은 `test_<hex>` 임시 스키마, 종료 시 DROP). 업로드 파일은 pytest 임시 폴더에만 생성(저장소에 파일 없음), 테스트 이미지는 코드 생성, EXIF 좌표는 가짜 값. 새 패키지 설치 0건. `python -m app.worker --list` 출력: `idempotency_key_sweep 03:30 Asia/Seoul`.

## ③ 실행 명령과 결과
- 최초 실행(구현 전): `python -m pytest tests/backend/integration/files tests/backend/unit/files -p no:cacheprovider -q --junitxml=reports/first-run-files-before-impl.xml` → **31 failed, 34 errors, 0 passed**(모듈 없음).
- 최종: `python -m pytest tests/backend/integration/files tests/backend/unit/files -p no:cacheprovider --junitxml=reports/junit-files.xml` → **66 passed, 0 failed, 0 skipped**.
- 전체 회귀: `python -m pytest tests/backend/unit tests/backend/integration -p no:cacheprovider --junitxml=reports/junit-wo007-all.xml` → **330 passed**(다른 병렬 WO 테스트 포함, 실패 0).
- `ruff check backend` → All checks passed. `mypy backend/app/core/files.py backend/app/worker` → no issues(apscheduler는 타입 스텁이 없어 import 두 줄에 `# type: ignore[import-untyped]`).

중간에 고친 것(구현 결함 아님): 테스트 헬퍼가 `exif=None`을 Pillow에 넘겨 실패 → 헬퍼 수정. 비교 시 UUID/str 타입 불일치 → 테스트 수정. 케이스 약화 없음(TC 케이스가 아님).

## ④ TC 통과표
해당 없음(공통 기반 WO, TC 주장 없음).

## ⑤ 설계 공백·불일치 (PD-25로 기록, 보수적 기본값으로 진행)
1. HEIC 저장 형식 미정 → JPEG 변환 저장(원본 HEIC 미보관).
2. 413/415의 error_code가 명세 0.5.2에 없음 → 새 코드 없이 `HTTP_ERROR` + 상태 413/415.
3. **`observation_photo`에는 취소 컬럼(`cancelled_at`)이 DDL에 없음**(work_log_photo·evidence_photo에만 있음). "취소 사진 404"는 현재 두 테이블에만 적용된다. 코드는 행에 `cancelled_at`이 있으면 404로 처리하므로 DDL에 열이 추가되면 그대로 적용된다. 생육·병해충 사진 취소 필요 여부는 W4에서 확인(DDL 21 후보).
4. 상위 기록 권한 검사 규칙이 ADR·명세에 "연결 레코드의 조회 권한·데이터 범위" 이상 없음 → 등록형으로 구현, **검사기 미등록 테이블은 제공하지 않음(403)**. 정지 조건("임의 규칙 금지")에 해당하지 않도록 규칙 자체는 만들지 않았고 도메인 WO에 위임함.
5. `invitation_expiry_sweep`(03:00)은 문서에 시각이 있으나 범위 밖이라 예약 이름만. `overdue_plan_alert`·`notification_dispatch`는 주기 문서 없음.
6. 정지 조건 3건(pillow-heif 미설치 / PK 이름 불일치 / 권한 검사 미정) 중 해당 없음: pillow-heif 설치됨, PK 이름은 ADR-0157 §2와 DDL이 일치(`photo_id`, `photo_id`, `evidence_photo_id`).

## ⑥ 공유 파일 변경 요청 / 다음 WO 메모
- 공유 파일 변경은 위 `main.py` 2줄뿐. 요청 없음. (`backend/pyproject.toml`에 apscheduler mypy 예외를 넣는 편이 깔끔하나 수정 가능 경로 밖이라 인라인 ignore로 처리함.)
- **WO-006**: `app.core.idempotency.sweep(conn)`(반환: 삭제 행 수)을 제공하면 worker가 그대로 호출한다. 시그니처가 다르면 `backend/app/worker/jobs.py`의 `_load_idempotency_sweep` 한 곳만 맞추면 된다.
- **WO-210(작업일지 사진)**: 업로드 엔드포인트는 `files.store_upload(await file.read(), storage=files.get_storage(request))`로 상대 키를 받아 `work_log_photo.file_url`에 저장하고, `files.register_file_owner_check("work_log_photo", fn)`을 앱 시작 시 한 번 호출해야 한다(`fn(conn, user_id, photo_row) -> bool`, 안에서 `permissions.authorize(conn, user_id, "WORK_LOG_VIEW", farm_id)` 사용 권장). 호출하지 않으면 사진이 403이 된다. 5장·채널 한도·사유 취소는 해당 WO 몫. 업로드 요청 크기는 서버 앞단(프록시) 제한도 10MB 이상으로 맞춰야 413이 앱에서 표준 본문으로 나간다.
- **W4(WO-401/402/404/408)**: 각자 `observation_photo`/`evidence_photo` 검사기 등록. 재해·폐기(evidence_photo)는 `disaster_log_id`/`inventory_txn_id` 중 하나로 상위 기록을 찾는다.
- worker 배포: Compose의 worker 서비스 명령은 `python -m app.worker`(작업 디렉터리 `backend`). `DEV_SCHEMA`/`DATABASE_URL` 설정을 api와 같이 쓴다.
- WO-019: `files.py`에는 DELETE가 없고 `/files/{id}`는 GET 전용(다른 메서드 405)이라 라우트 린터와 충돌 없음.

## ⑦ Evidence
커밋 없음(PD-05, 웨이브 종료 시 메인 세션). JUnit: `reports/junit-files.xml`(66건), `reports/first-run-files-before-impl.xml`, `reports/junit-wo007-all.xml`(330건).

## ⑧ 남은 일
qa 독립 검증, WO-006과의 `sweep(conn)` 시그니처 확인, PD-25 확인(특히 HEIC→JPEG 변환, observation_photo 취소 컬럼), 도메인 WO의 검사기 등록, 실제 업로드 엔드포인트(WO-210 등)에서 바이트 수신 후 `store_upload` 호출. 바이러스 검사는 MVP 제외(아키텍처 §7)로 구현하지 않았다.
