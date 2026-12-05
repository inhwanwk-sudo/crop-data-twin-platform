# DEFECTS — QA 결함 목록

형식: ID · 심각도 · 대상 · 근거(FR/ADR/TC) · 재현 · 담당 · 상태. 심각도: High(출시 차단) / Medium / Low / Info.

## QA-D-001 (Medium, 배포 위험) 로그인 요청 제한이 소켓 IP 기준이라 프록시 뒤에서 전 사용자가 한 버킷을 공유
- 대상: `backend/app/modules/auth/router.py::_ip`, `ratelimit.py`. 근거: ADR-0081 #6("IP당 분당 20회"), ADR-0161 #7(저장소·프록시 규칙은 Gate 5 재검토로 미룸).
- 재현(코드 읽기, 미실행): `request.client.host`만 사용한다. 운영 구성은 web·api 분리(아키텍처 설계서 Compose 4서비스)이므로 web이 api로 프록시하면 모든 사용자의 IP가 같은 내부 IP가 된다. 그 경우 전체 서비스에서 분당 20회를 넘으면 429가 나고, 공격자 1명이 분당 21회 로그인 시도로 모든 사용자의 로그인을 막을 수 있다. 확인 못 한 것: 실제 프록시 구성 기동(Gate 4 범위 밖).
- 담당: backend-developer + 아키텍처(X-Forwarded-For 신뢰 규칙 ADR 필요). 상태: Open(Gate 5 전 해결 권고, 현 WO 차단 아님).

## QA-D-002 (Low, 설계 관찰) 잠금 응답(423)이 계정 존재 오라클이 된다
- 근거: ADR-0081 #5의 의도는 "계정 존재 여부 비노출". 구현은 ADR·API 명세(423 ACCOUNT_LOCKED)대로이며 테스트 `test_unknown_user_ids_are_never_locked_out_of_the_generic_message`가 "없는 계정은 영원히 401"을 고정한다.
- 재현(논리): 임의의 user_id에 틀린 비밀번호로 6회 시도 → 6번째가 423이면 존재하는 계정, 계속 401이면 없는 계정. 같은 방식으로 아는 ID의 계정을 15분 단위로 계속 잠글 수 있다(잠금 DoS).
- 구현 결함은 아님(명세 준수). product-planning-manager가 수용 여부를 ADR로 기록하거나 계정 외에 IP 단위 잠금 병행 여부를 판단. 상태: Open(결정 필요).

## QA-D-003 (Low) JWT 서명 키 강도 검증 없음, 키 누락이 기동이 아니라 요청 시점 500
- 대상: `core/config.py`, `deps.signing_key`. 근거: ADR-0081 #9(시크릿은 환경변수), fail-closed는 확인됨(`test_missing_signing_key_fails_closed` 통과). 길이 검증(HS256은 32바이트 이상 권장)이 없고, 키 없이도 서버가 기동한다.
- 권고: 기동 시 길이 검증·누락 경고. 상태: Open(WO-004 이후 정리해도 무방).

## QA-D-004 (Info) TC-FR-AUTH-13-09 검증 범위가 테스트 전용 라우트에 한정
- 구현자 보고대로 `/_test/farms/{id}/data`로 검증. 케이스 원문은 "농가 데이터 API". 통과로 인정하되 WO-004 이후 실제 농가 데이터 API(또는 TC-06 재정의 케이스)로 재확인해야 한다. 상태: Open(WO-004 이후).

## 실행하지 않은/확인 못 한 항목
- 응답 시간 측정(타이밍 오라클 실측)은 하지 않았다. 코드상 없는 계정·비활성 계정은 `burn_password_check`로 Argon2 검증 1회 시간을 쓰지만, 잠금 중 계정은 검증을 건너뛴다(423로 이미 구분되므로 추가 노출은 없음).
- 실제 uvicorn·.env 기반 기동, 다중 프로세스, 부하(NFR) 측정은 하지 않았다.

## QA-D-005 (Medium, 보안/교집합) 농가 미지정(farm-agnostic) 호출에서 여러 농가의 역할·데이터 범위가 합쳐진다
- 대상: `backend/app/core/permissions.py::evaluate`, `AuthzContext.assigned_fields_only`, `ensure_field_access`, `require_permission`. 근거: ADR-0031(교집합, 합집합 금지), ADR-0041(스코프는 부여 역할 기준), FR-AUTH-04(FIELD_WORKER 민감 필드 비노출), FR-AUTH-18.
- 재현(실행함, 순수 판정 함수): 사용자가 농가 A의 FIELD_WORKER(ASSIGNED_FIELDS)이면서 농가 B의 FARM_OWNER(ALL_FARM). `evaluate(..., permission_code='FIELD_VIEW', farm_business_id=None)` 결과 `roles=[FARM_OWNER, FIELD_WORKER]`, `data_scopes=[ALL_FARM, ASSIGNED_FIELDS]`, `assigned_fields_only=False`, `filter_sensitive(roles, {'unit_price_amount':1})`이 값을 그대로 반환. 같은 사용자가 `farm_business_id=A`를 명시하면 `roles=[FIELD_WORKER]`, `assigned_fields_only=True`(정상).
- 영향: farm 파라미터가 없는 라우트(예: `GET /fields/{field_id}`, `field_param`만 사용)에서 `ensure_field_access`가 농가 B의 ALL_FARM 때문에 행 제한을 풀어, 농가 A의 배정되지 않은 필지를 열람할 수 있다(IDOR). 같은 조건에서 농가 A 행의 판매단가·입금액·손익이 FW인데도 제거되지 않는다. 또 farm 쿼리 파라미터가 선택 입력인 라우트는 값을 생략하는 것만으로 농가 범위 검사가 "소속 하나라도 있으면 통과"로 약해진다(`/role-permissions`의 `farm_business_id` 등). 테스트 `test_multi_role_...`의 FW(A)+FO(B)는 농가를 명시한 경우만 검증해 이 경로를 못 잡는다.
- 제안(수정은 담당자): ensure_field_access/accessible_field_ids가 필드의 농가를 먼저 구해 그 농가로 다시 `authorize`(역할·스코프를 농가별로 재계산)하도록 하고, 농가 미지정 호출에서는 ctx를 농가별로 분리하거나 민감 필드·행 제한을 가장 엄격한 쪽으로 적용. 농가 파라미터 누락 시 400/403으로 거부하는 옵션(`farm_required=True`) 추가. FW(A)+FO(B)로 `field_param`만 있는 라우트의 회귀 테스트 추가.
- 담당: backend-developer. 상태: Open(WO-005 전 해결 권고; 실제 필지 API(WO-107) 이전에 막아야 함).

## QA-D-006 (Low) `filter_sensitive`가 옵트인이라 엔드포인트마다 호출을 잊으면 FW에게 노출
- 근거: FR-AUTH-04, ADR-0031(응답 본문 기준). 현재는 헬퍼만 있고 응답 직렬화 단계의 강제 적용이 없다. 민감 필드 목록(4종)과 이름 충돌(`unit_price_amount`가 자재 단가에도 쓰임)은 RESULT ⑤-5에 이미 공백으로 기록됨.
- 권고: 판매·정산·손익 라우트의 FW 비노출 테스트(응답 본문 기준)를 WO-304/308/309에서 각 엔드포인트에 필수화. 상태: Open(후속 WO 점검 항목).

## QA-D-003 갱신 (2026-11-19, QA-WO-004)
- `Settings.validate_jwt_key()`(최소 32자)는 구현됨. 운영 기동부(`main.py`) 배선이 아직 없어 기동 시 즉시 실패는 미완. WO-005에서 배선 후 재확인. 상태: Open(부분 해결).

## QA-D-004 갱신 (2026-11-19, QA-WO-004)
- TC-06 ①~⑤와 TC-09는 테스트 전용 라우트로 통과. 실제 `PATCH /nav-menu-items/{id}`(WO-009)·필지 API(WO-107) 생성 후 같은 단언으로 재확인 필요. 상태: Open.

## QA-D-007 (Info) SYS_ADMIN도 농가 소속이 있어야 권한 판정을 통과
- 구현자 ⑤-3대로 계정 범위 우회 없음(보수적, 자동 승인됨). 설계에는 SYS_ADMIN의 다른 농가 자원 접근 규칙이 없음(acceptance criteria undefined). `/role-permissions`·`/role-data-scopes`를 소속 없는 SYS_ADMIN이 호출하면 403이 되는 점을 W1(WO-103·104)에서 확인할 것. 상태: Info.

## QA-D-008 (Medium, 견고성) PATCH /nav-menu-items/{id} 에 `menu_key: null` 또는 `sort_order: null` 을 보내면 500 INTERNAL_ERROR
- 대상: `backend/app/modules/nav_menu/router.py::NavMenuUpdate`(menu_key/sort_order 가 `Optional`이라 null 통과). 근거: API 명세 §14.2·TC-FR-MENU-01-03(형식 위반은 400 VALIDATION_FAILED, 데이터 불변), ADR-0058 표준 오류.
- 재현(실행함, 임시 테스트 후 삭제): 활성 그룹 생성 후 `PATCH /api/v1/nav-menu-items/{id}` 본문 `{"menu_key": null}` 및 `{"sort_order": null}` → 둘 다 `500 {"error_code":"INTERNAL_ERROR"}` (NOT NULL 위반이 DB 에서 발생). 기대: 400 + field_errors.
- 영향: FARM_OWNER·SYS_ADMIN 의 잘못된 입력이 500 으로 노출, 데이터 변경은 롤백되어 없음(무결성 영향 없음).
- 담당: backend-developer. 수정: menu_key·sort_order 의 None 거부(검증기 또는 명시 검사), 회귀 테스트(TC-03 확장) 추가. 상태: Open.

## QA-D-009 (Low) 동시 등록/수정 시 활성 menu_key 중복 경쟁 → 500 가능
- `_check_unique` 선검사 후 INSERT/UPDATE 사이 경쟁 시 DDL 12 부분 유니크 인덱스 `uq_nav_menu_active_label` 위반이 처리되지 않아 500 이 될 수 있다(미재현, 코드 리뷰). 최종 무결성은 DB 인덱스가 지킨다. 권고: IntegrityError 를 400 duplicate 로 변환. 상태: Open(낮음).

## QA-D-004 갱신 (2026-11-19, QA-WO-009)
- `PATCH /nav-menu-items/{id}` 실제 API 가 생겼다. TC-FR-AUTH-13-06 의 ①~⑤(소속 없음 403·FW 403·FO 허용·타 농가 403·무토큰 401)는 nav_menu 테스트(TC-13/14)가 FO·SA 허용, 나머지 5역할 403, 무토큰 GET 401 로 실제 API 에서 동일 성격을 검증한다. 다만 "타 농가 소속 사용자 403"·"소속 없음 403"의 nav_menu 직접 단언은 없음(무소속 GET 200만). 13-06 테스트를 실제 라우트로 전환하는 일은 backend 요청 사항. 상태: Open(부분).

## 상태 갱신 (2026-11-19, 메인 세션, RESULT-WO-009b 기준)
- QA-D-003: Fixed (WO-005에서 기동 배선, 약한 키·누락 시 기동 실패).
- QA-D-005·006: Fixed (WO-004b, 재검증은 W1 필지 API WO에서 실제 라우트로 수행).
- QA-D-008: Fixed (PATCH null 400 + 회귀 테스트, WO-009b). QA-D-009: Fixed (IntegrityError→400, 경쟁 테스트 포함).
- QA-D-004: 부분 — TC-FR-AUTH-13-06은 실제 nav-menu PATCH로 전환됨. 필지 API(WO-107)로 ①④ 재확인 필요(Open).

## QA-D-010 (Medium, WO-007 업로드) MPO(멀티 픽처) JPEG 가 415 로 거부된다
- 대상: `backend/app/core/files.py::process_image`(`_STORED` 에 "JPEG"/"PNG"/"HEIF" 만 있음). 근거: ADR-0084/0087·FR-WORK-10 의 사진 형식 jpeg 허용, ADR-0009(모바일 현장 입력).
- 재현(실행함, 합성 데이터): `Image.save(buf, "MPO", save_all=True, append_images=[...])` 로 만든 JPEG(MPF 인덱스에 2장) 를 `process_image` 에 넣으면 `Image.open().format == "MPO"` 라서 `AppError 415`. 확장자·MIME·SOI 바이트는 정상 JPEG.
- 영향: 일부 스마트폰(깊이·HDR 게인맵 등 MPF 를 넣는 기종)의 일반 사진이 업로드 거부될 수 있다. 실제 기종 파일로는 확인하지 못함(합성 재현만). 케이스 없음(acceptance 는 "jpeg 허용"만).
- 제안: "MPO" 를 JPEG 로 취급(첫 프레임만 저장, 메타데이터 제거 동일). 회귀 테스트 추가. 담당: backend-developer. 상태: Open.

## QA-D-011 (Medium, WO-007 보안) 이미지 폭탄 방어 없음 — 10MB 이하 업로드가 수백 MB 메모리를 쓴다
- 대상: `files.py::process_image`(픽셀 수 상한 없음, Pillow 기본값 의존). 근거: ADR-0084(10MB 상한은 바이트 기준), 보안 점검 요청.
- 재현(실행함): 280KB PNG(9400x9400 RGB, 8,836만 화소) → 정상 통과, 프로세스 최대 작업집합 422MB → 1,130MB(+약 700MB, 0.9초). 164KB PNG(13000x13000 L, 1.69억 화소) 도 415 가 아니라 통과하고 `DecompressionBombWarning` 만 발생(Pillow 는 기본 한도의 2배 초과에서만 예외). 동시 업로드 3건이면 GB 단위 메모리.
- 영향: 인증된 임의 사용자가(현장 작업자 포함) 작은 파일로 서버 메모리를 소진시킬 수 있다. 
- 제안: 디코드 전 `src.size` 로 화소 상한(예: 5천만) 검사 후 413/415, `Image.MAX_IMAGE_PIXELS` 명시·경고를 오류로 승격, 업로드 동시 처리 수 제한 검토. 회귀 테스트(상한 초과 PNG 가 디코드 없이 거부). 담당: backend-developer. 상태: Open.

## QA-D-012 (Low, WO-007 프라이버시) JPEG COM(주석) 세그먼트가 재인코딩 후에도 남는다
- 재현(실행함): `comment=b"GPS 34.8123,126.4567 secret-owner-name"` 를 넣은 JPEG → `process_image` 결과 바이트에 문자열 잔존(`COM survives: True`). EXIF 는 비어 있고 XMP 는 제거됨, PNG 텍스트 청크도 제거됨.
- 근거: ADR-0087 4항은 "EXIF 의 GPS 제거·방향 정규화"만 요구하므로 문자 그대로는 충족. 다만 파일 설명·"모든 메타데이터 제거" 의도(RESULT: 다른 EXIF 태그도 전부 제거)와 불일치. 
- 제안: `image.info.pop("comment", None)` 또는 `save(..., comment=b"")`. 상태: Open(낮음).

## QA-D-013 (Medium, FR-MENU-01 / 권한) 농가 소속이 없는 SYS_ADMIN 은 메뉴 관리를 할 수 없다
- 근거: FR-MENU-01("시스템관리자(SYS_ADMIN)·농장주는 … 등록·수정·사용중지"), API 명세 §14.2(NAV_MENU_MANAGE 는 전역 데이터), ADR-0117(SYS_ADMIN 은 전역 관리). QA-D-007 의 구체화.
- 재현(실행함, 임시 테스트 후 삭제): `primary_role_code=SYS_ADMIN` 사용자(농가 소속 없음) 로 `POST /api/v1/nav-menu-items` → `403 PERMISSION_DENIED`; `GET /api/v1/role-permissions` → 403. 기존 WO-009 테스트는 SYS_ADMIN 을 농가 소속(`member("SYS_ADMIN", farm)`)으로만 만들어 이 경로를 못 잡는다.
- 영향: 플랫폼 운영자(농가에 속하지 않는 계정) 가 SCR-MENU-01 에 들어가지 못한다. 프런트는 `/role-permissions` 탐침 결과가 403 이면 `/forbidden` 이므로 같은 결과(WO-010 은 `/auth/me` 확정 전 임시 구현).
- 결정 필요: SYS_ADMIN 소속 없음 허용 여부(설계 공백, QA-D-007). 허용이면 `permissions.authorize` 의 SYS_ADMIN 처리 + nav_menu·role-permissions 테스트 추가. 담당: backend-developer + product-planning-manager. 상태: Open.

## QA-D-014 (Low, WO-006 설계) 재생(replay)이 쿼리 문자열과 현재 권한을 보지 않는다
- 근거: ADR-0157 §1(범위는 사용자·메서드·경로), API 명세 §0.5.3.
- 재현(실행함): 같은 키·같은 본문으로 `POST …/echo?farm_business_id=A` 후 `?farm_business_id=B` 호출 → 두 번째도 200, 핸들러는 1번만 실행, 응답은 A 의 것(쿼리는 해시·범위에 불포함). 또한 재생은 엔드포인트의 권한 검사보다 먼저 일어나므로(코드 읽기) 최초 성공 후 권한이 회수된 사용자도 48시간 안에는 저장된 응답 본문을 다시 받는다.
- 현재 §0.5.3 의 14개 엔드포인트는 쿼리 파라미터로 의미가 바뀌는 것이 없어 잠재적 위험. 
- 제안: 쿼리 문자열을 `request_hash` 에 포함(또는 저장 경로에 포함), 재생 전 권한 재검사 여부를 ADR 로 정함. 상태: Open(결정 필요, 낮음).

## QA-D-015 (Low, WO-006 운영 위험) 완료 기록 실패·프로세스 중단 시 같은 키 재시도가 48시간 409
- 재현(코드 읽기, 미실행): 업무 트랜잭션이 커밋된 뒤 `store.complete` 가 실패(DB 오류)하거나 프로세스가 죽으면 행이 "처리 중" 으로 남고 같은 키 재시도는 409(RESULT §5-1 에 보고된 동작). 클라이언트가 새 키로 재시도하면 이미 처리된 판매·정산이 다시 실행될 수 있어, W3 금전 엔드포인트는 업무 계층의 상태 검사(INVALID_STATE_TRANSITION·중복 방지)로 한 번 더 막아야 한다. `complete` 호출은 try 로 감싸지 않아 실패 시 응답은 500 이지만 업무 변경은 커밋된 상태가 된다.
- 제안: W3 WO(304·306·307·310)에 "새 키로 재시도해도 이중 처리되지 않음" 케이스 추가, W5 에서 처리 중 행 복구 시간 ADR. 상태: Open(W3/W5 점검).

## QA-D-016 (Low, WO-007 품질) 테스트 코드에 ruff 오류 3건
- `ruff check backend tests/backend/unit/files tests/backend/integration/files` → `tests/backend/integration/files/conftest.py`: F401 `io`, F401 `PIL.Image`, RUF100 불필요 `noqa`(3건, 모두 자동 수정 가능). RESULT-WO-007 은 `ruff check backend` 만 실행해 "All checks passed" 로 보고. 담당: backend-developer. 상태: Open.

## QA-D-017 (Medium, WO-007 명세 충돌) `observation_photo` 에는 취소 컬럼이 없어 "취소 사진 404" 를 충족할 수 없다
- 근거: ADR-0157 §2("취소된 사진(`cancelled_at` 존재)은 제공하지 않는다, 404"), DDL 001/014: `observation_photo` 에 `cancelled_at` 없음(work_log_photo·evidence_photo 에만 있음). 구현 `get_file` 은 행에 `cancelled_at` 이 있으면 404 로 처리하는 방식이라 observation_photo 는 현재 무조건 제공됨.
- 영향: 생육·병해충 사진의 사용자 취소 FR(ADR-0087 계열) 이 W4 에서 구현되면 취소해도 `/files/{id}` 로 계속 열람된다. 지금은 업로드 엔드포인트가 없어 노출 없음.
- 제안: W4(WO-401/402) 시작 전에 DDL 21 후보로 `observation_photo.cancelled_at/by/reason` 추가 + 해당 TC. 담당: backend-developer + 설계. 상태: Open(W4 전 해결).

## QA-D-018 (Low, WO-010 FE) 권한 탐침 기반 판정은 임시이며 사용자 전환 외에는 갱신되지 않는다
- `shell/access.ts` 는 `GET /role-permissions`(AUTH_ROLE_GRANT 필요) 응답으로 권한을 추론한다. ADR-0162 `/auth/me` 가 생겼으므로 교체 대상. 현재 한계: (1) 한 번 로드되면 로그아웃 전까지 캐시(역할 회수 후 새로고침 전까지 stale), (2) 다른 농가 FARM_OWNER 겸 이 농가 FARM_MANAGER 인 사용자는 농가와 무관하게 NAV_MENU_MANAGE 가 있다고 추론(서버는 교집합으로 막으므로 UI 숨김 실패만 해당), (3) 네트워크 오류 시 `/forbidden` 으로 안내(일시 장애와 권한 없음이 구분되지 않음). 서버 방어는 WO-009 에서 검증됨(URL 직접 진입·버튼 숨김만으로 방어하지 않음).
- 담당: frontend-developer(WO-003b 반영 시 교체). 상태: Open.

## 실행하지 않은/확인 못 한 항목 (QA-WO-006-007-010)
- 심볼릭링크 탈출: Windows 권한 부족(WinError 1314)으로 직접 재현 못 함. 코드(`resolve()` 후 `root in path.parents`) 는 올바르게 보이나 테스트 없음 → 리눅스 CI 에서 확인 권장.
- 실제 기종 사진(MPO), 실제 HEIC 파일은 사용하지 않음. 부하(NFR) 측정 안 함. 실백엔드 E2E(`menu_real`) 는 재실행하지 않았고 자기 보고 JUnit 만 확인.

## QA-D-019 (Low, 문서-시드 불일치) Permission매핑표 v1.12의 `도메인코드`와 DDL 18 시드의 `permission.domain_code`가 6개 코드에서 다르다 (WO-019)
- 근거: ADR-0040(`{도메인코드}_{동작}`), Permission매핑표 v1.12 마지막 표, DDL 18 `INSERT INTO permission`. 재현(실행함, `tests/qa/test_permission_matrix.py::test_seed_permissions_equal_permission_map_v1_12`): 코드 71개·동작 값은 완전 일치, 도메인코드만 다름 — ACCOUNT_PASSWORD_RESET(문서 ACCOUNT / 시드 ACCOUNT_PASSWORD), AUTH_ROLE_GRANT(AUTH / AUTH_ROLE_GRANT), CLOSE_PERIOD_REOPEN_REQUEST(CLOSE_PERIOD / CLOSE_PERIOD_REOPEN), FIELD_LEASE_MANAGE(FIELD / FIELD_LEASE), NAV_MENU_MANAGE(MENU / NAV_MENU), OTP_PROVIDER_MANAGE(ACCOUNT / OTP_PROVIDER).
- 영향: 현재 어떤 코드도 `permission.domain_code`를 읽지 않아 동작 영향 없음. 시드는 5개에서 `code == domain_action`을 만족하고(AUTH_ROLE_GRANT만 예외, PD-07로 승인), 문서는 코드 접두와 무관한 큰 분류를 쓴다. 어느 쪽이 정답인지는 정의되지 않음(acceptance criteria undefined).
- 처리: 테스트는 6건을 `KNOWN_DOMAIN_CODE_DIFFS`로 고정해 새 차이가 생기면 실패. 담당: 설계(문서 또는 시드 중 하나로 통일, 시드는 운영 적용분이라 문서 정정 권고). 상태: Open.

## QA-D-020 (Low, 추적성) FR-AUTH-16(횡단 규칙)에 백엔드 `@trace FR-AUTH-16` 태그가 없다 (WO-019)
- 근거: CONVENTION §7(횡단 규칙 FR의 BE_Status는 backend 코드의 `@trace`로 Done), matrix.csv FR-AUTH-16(Cross_Cutting=Y). `grep @trace backend/app` 결과 태그가 있는 FR은 AUTH-13·AUTH-18·MENU-01뿐. 구현(`core/permissions.py`)은 독스트링에만 FR-AUTH-16을 적었다. 그래서 BE 케이스 2건(TC-FR-AUTH-16-01·04)이 통과해도 BE_Status가 Not Started다.
- 담당: backend-developer(`require_permission`·`collect_route_permissions` 선언 위에 `# @trace FR-AUTH-16`). 상태: Open.

## 실행하지 않은/확인 못 한 항목 (WO-019)
- GitHub Actions 워크플로는 YAML 문법과 구조만 로컬에서 검증했다(실행 증거 없음). `postgis/postgis:15-3.4` 태그는 Docker Hub API로 존재(amd64) 확인했으나 컨테이너를 내려받아 부팅하지는 않았다. `db_bootstrap.sh`는 `bash -n` 구문 검사만 했고 실제 PostGIS에서 실행하지 않았다(Linux·root 아닌 `postgres` 슈퍼유저 가정, `farm_db_admin`이 CREATE EXTENSION 없이 DDL을 빌드하는지는 CI 첫 실행에서 확인 필요).
- 실백엔드 E2E(`frontend/playwright.real.config.ts`, `tests/frontend/e2e/menu/real`)는 이번 게이트에서 재실행하지 않았다(개발 스키마·서버·사용자 필요). 이전 자기 보고 JUnit은 보관 폴더로 옮겼고 매트릭스 판정에 쓰지 않았다.
- 심볼릭링크 탈출(QA-WO-006-007-010)은 Windows에서 여전히 미검증 — CI(Linux) 첫 실행에서 확인 대상.

---
# WO-116 (W1 백엔드 독립 검증, 2026-11-19) — QA-D-021 ~ QA-D-030
구분: **[재현]** = 코드를 실행해 재현함(`scratchpad/wo116_probes.py`와 임시 테스트, 실행 후 삭제, 앱 코드 변경 0). **[리뷰]** = 코드 읽기 추정(미재현). 근거 없는 기준은 "acceptance criteria undefined"로 표시.

## QA-D-021 (Low, 하네스) 서비스 계층 인라인 권한 검사 라우트는 라우트 린터·권한 매트릭스에 보이지 않는다
- 대상: `POST /users/{id}/password-reset`(`authorize()` 직접 호출), `GET /users`(`primary_role_code=SYS_ADMIN` 직접 검사). 둘 다 `require_permission` 의존성이 없어 R3가 실패했고 매트릭스 테스트의 대상이 아니었다(`require_permission`+`permission_code` 속성이 없으면 NFR-20 점검 사각).
- 처리(qa, tests/qa): 두 라우트를 `NO_PERMISSION_ROUTES`에 사유와 함께 올리고 `test_inline_guarded_routes_deny_everyone_else`로 7역할·타 농가를 직접 검증(GET /users는 SA만 200, 나머지 6역할 403 / password-reset은 FM·FW·SM·AM·CO·타 농가 403, FO 200+`no-store`). 권고(backend): 인라인 판정에도 `permission_code` 속성을 단 의존성 래퍼를 써서 린터가 보게 할 것. 상태: Fixed(하네스).

## QA-D-022 (High, 보안·테넌트 격리) 농가 A 대표가 임시 비밀번호 재설정으로 다른 농가 소유자의 계정을 탈취할 수 있다 [재현]
- 근거: ADR-0031(교집합·테넌트 격리), ADR-0091 #2(대표자→자기 농가 구성원 재설정), FR-AUTH-28. 구현은 ADR-0091 문구대로이지만 결과가 격리 원칙을 깬다.
- 재현(실행함): 사용자 X = 농가 B의 FARM_OWNER이면서 농가 A에는 CONSULTANT 구성원. 농가 A의 FARM_OWNER가 `POST /users/{X}/password-reset` → **200 + 임시 비밀번호**. 그 값으로 X 로그인 → `POST /auth/password/change` 204(현재 비밀번호=임시값) → 새 비밀번호로 재로그인 200 → `GET /auth/me`의 memberships에 **농가 B(소유자)** 포함. 즉 A의 대표가 B 농가 데이터 전체(판매·정산 포함)에 접근하는 계정을 영구 탈취한다. 재설정 대상 판정(`issue_temporary_password`)은 "대상이 caller 농가의 ACTIVE 구성원인가"만 보고, 대상이 다른 농가에도 소속인지·권한이 더 높은지 보지 않는다.
- 영향: 컨설턴트·겸직 사용자(여러 농가에 소속되는 것이 정상 운영)가 있는 모든 배포에서 악의적 농가 대표 1명이 타 농가를 침해 가능. 완화: 다음 로그인 때 사용자가 변경하라고 강제하지만 공격자가 먼저 변경하면 끝.
- 제안(결정 필요: PD로): 재설정 대상은 caller 농가에만 소속(또는 대상의 모든 활성 소속이 caller가 FARM_OWNER인 농가)인 계정으로 한정 + 다른 농가 소속이 있으면 SYS_ADMIN 경로만 허용 / 또는 재설정 방식을 "대상자에게 재설정 링크(SMS) 발송"으로 바꿔 대표가 비밀번호를 알 수 없게. 담당: product-planning-manager(ADR-0091 개정) → backend. 상태: Open(**FE 계정 화면 WO-111·112 전에 결정 권고**).

## QA-D-023 (Medium, 보안) OTP 확인이 세션에 묶이지 않아 제3자가 확인된 번호로 먼저 가입할 수 있다(번호 선점) [재현]
- 근거: FR-AUTH-26/27, ADR-0093, ADR-0164(확인 후 30분 가입 가능). 가입(`signup`)은 "그 번호의 확인된 미사용 OTP 행이 최근 30분 안에 있는가"만 본다. 확인을 한 클라이언트와 가입하는 클라이언트가 같은지는 보지 않는다.
- 재현(실행함): 피해자 클라이언트가 번호 P를 send+verify(200). 별도 클라이언트(공격자)가 코드를 모른 채 `POST /auth/signup`(phone=P, 임의 user_id) → **201**. 이어 피해자가 같은 번호로 가입하면 **422 phone_not_verified**(OTP 소비됨), 재확인 후에는 409 duplicate_phone. 
- 영향: 공격자가 피해자 번호로 확인된(`phone_verified_at`) 계정을 만든다. 초대 수락은 "확인된 번호 = 초대 번호"로 판정(ADR-0092)하므로, 이후 그 번호로 오는 농가 초대를 공격자가 수락할 수 있다. 필요 조건: 피해자 번호를 알고, 피해자의 확인~가입 사이 30분 창을 노릴 것. 
- 제안: verify 응답에 1회용 `signup_token`(번호·만료 묶음, 서버 저장 해시)을 주고 signup이 그것을 요구. 담당: backend(+ADR-0164 보완). 상태: Open.

## QA-D-024 (Medium, 권한 상승) ACCOUNT_MANAGER가 초대로 자기에게 없는 FARM_MANAGER 권한을 나눠줄 수 있다 [재현]
- 근거: ADR-0031/ADR-0041(권한은 부여자 범위 안), 역할 직접 부여는 `AUTH_ROLE_GRANT`(FO·SA만, DDL 18). PD-106(자동 승인)이 초대 가능 역할을 5종으로 승인했으나 "발송자 역할 ≥ 초대 역할" 제약은 없다.
- 재현(실행함): ACCOUNT_MANAGER(`ACCOUNT_INVITE` 보유)가 `POST /farm-businesses/{id}/invitations` {invited_role_code:"FARM_MANAGER"} → **201**. 수락자는 FARM_MANAGER(ALL_FARM, FIELD_CREATE/UPDATE/ASSIGN 등)를 얻는다. AM 자신은 필지 권한이 없다. 직접 역할 부여는 FO만 가능하므로 초대 경로가 우회로다.
- 제안(결정 필요): 초대 가능 역할을 발송자 역할 기준으로 제한(AM → CONSULTANT·ACCOUNT_MANAGER 등), 또는 FARM_MANAGER·SALES_MANAGER 초대는 FO만. 담당: product-planning-manager → backend. 상태: Open.

## QA-D-025 (Medium, 비용·남용) `POST /auth/otp/send`·`/verify`에 호출자(IP) 단위 제한이 없다 — 번호를 바꿔가며 SMS를 무제한 발송 [재현]
- 근거: ADR-0081 #6(로그인은 IP당 분당 20회), ADR-0093(번호당 1분 간격·일 5회). OTP 발송은 번호 단위 제한뿐이다.
- 재현(실행함): 한 클라이언트가 서로 다른 30개 번호에 연속 `send` → **30건 모두 200**(발송기 호출). 제한(429) 없음.
- 영향: 비로그인 공개 API라 문자 발송 비용을 외부에서 소진시킬 수 있다(SMS pumping). 실 발송 어댑터는 Gate 5(PD-12)이므로 출시 전 해결 권고. 같은 이유로 verify 추측 시도도 IP 제한이 없다(번호당 5회 무효화·일 5건으로 25회/일 한도라 위험은 낮음).
- 제안: 기존 `SlidingWindowLimiter`를 send/verify에도 IP 키로 적용(QA-D-001의 프록시 IP 규칙과 같이 결정). 담당: backend. 상태: Open(Gate 5 전).

## QA-D-026 (Low) 비밀번호 변경·임시 비밀번호 발급 후에도 이미 발급된 access token은 만료(15분)까지 유효 [재현]
- 근거: ADR-0081(JWT 15분, 상태 비저장). 재현(실행함): 로그인 → `password/change` 204 → 이전 access token으로 `GET /auth/me` **200**, 이전 refresh는 401(정상). 임시 비밀번호 발급은 `must_change_password`가 있어 변경 강제 가드가 이전 token도 막는다(확인: 가드는 요청마다 DB 조회). 즉 일반 변경 후 유출 token 15분 잔존만 해당.
- 제안: `password_changed_at` > 토큰 `iat`이면 401(이미 열이 있음). 담당: backend. 상태: Open(낮음, 수용 가능 시 ADR로 기록).

## QA-D-027 (Low, 감사) 회원가입이 `audit_log`에 행을 남기지 않는다 [리뷰]
- `signup/service.py`는 `app_user`·`user_terms_consent_log`·`access_log(SIGNUP_COMPLETED)`만 쓴다. 다른 생성 경로(농가·필지·초대 등)는 모두 `audit_log` CREATE를 남긴다. 가입 감사 요건은 FR-AUTH-26 케이스에 정의가 없다(acceptance criteria undefined). 권고: 계정 생성도 `audit_log`(entity `app_user`, action CREATE, 비밀·번호 제외)에 남길지 설계 확인. 상태: Open(결정 필요).

## QA-D-028 (Low, 추적성 도구) `trace_check.py`가 모든 `junit*.xml`을 합쳐 TC당 마지막 파싱 파일이 이긴다 + test_cases.csv에 따옴표 없는 쉼표 행 2건
- (a) `scan_junit_results`는 `**/junit*.xml` 전체를 순서 없이 읽고 같은 TC-ID는 마지막이 덮어쓴다. 구현자 자기 보고 JUnit 17개가 `reports/`에 남아 있어, 최신 실패가 과거 통과 파일에 가려질 수 있다. qa 조치: 구현자 자기 보고 17개를 `reports/archive-selfreports/selfreport-*.xml`로 옮겨 판정에서 제외했고(삭제 아님), 증거는 `reports/junit-qa116-first.xml`(+FE) 하나로 한정했다. 권고(도구 담당): 최신 mtime만 쓰거나 TC당 "하나라도 fail이면 fail"로 병합.
- (b) 이전 정정이 만든 `TC-FR-AUTH-16-04(IT)`·`TC-DB-01(IT)` 행의 Spec_Ref에 따옴표 없는 쉼표가 있어 열이 밀렸다(14·15열). 이번 정정 때 해당 두 셀을 올바른 열로 복원하고 CSV를 다시 썼다(다른 행의 바이트는 동일, 줄바꿈 CRLF·BOM 유지). 상태: Fixed.

## QA-D-029 (Info) 대표자 휴대폰 번호 노출 방식이 API마다 다르다
- `GET /farm-businesses[/{id}]`는 대표자 `phone_number`를 마스킹 없이 반환(FO·AM·SA, ADR-0094 연락처 참조), `GET /users`·초대·감사는 마스킹. 기준 정의 없음(acceptance criteria undefined) — 화면(SCR-ACCOUNT-01)이 연락처 전체를 요구하는지 확인 후 통일 여부 결정.

## QA-D-030 (Low) 필지코드 서버 채번 상한 A01~Z99(농가당 2,574건) — 소진 시 422
- FR-FIELD-05 문장("시스템관리자가 코드를 부여")과 PD-30의 서버 채번 관계는 RESULT-WO-107 ⑤-A3에 보고됨. 케이스 FIELD-05-06은 이번에 재정의. 상한은 실제 필지 수에 비해 충분해 결함은 아니나 소진 시 대안(자릿수 확장)이 정의되어 있지 않다(acceptance criteria undefined). 상태: Info.

## 기존 결함 상태 갱신 (WO-116)
- QA-D-004: **Closed** — 실제 필지 라우트(WO-107 회귀)와 이번 매트릭스(`test_cross_farm_object_ids_are_never_reachable_through_the_callers_own_farm`: 타 농가 객체 id를 자기 농가 쿼리로 호출해도 2xx 없음)로 ①④ 재확인. 음성 대조(정당한 소유자가 같은 호출이면 2xx 발생)로 탐지기가 실제로 반응함을 확인.
- QA-D-005: **Closed** — `test_field_worker_is_limited_to_assigned_fields_even_with_another_farms_owner_role`: FW(농가 A)+FO(농가 B)가 농가 파라미터 없이/있이 A의 미배정 필지를 요청해도 403.
- QA-D-017: 임시 스키마에서 DDL 21 포함 확인(tests/backend/db 통과). W4 WO-401/402 전 운영 DDL 적용 필요는 유지.
- QA-D-019: 6건 고정 유지(변경 없음, 새 불일치 없음). QA-D-020: `FR-AUTH-16` @trace 상태는 RESULT-WO-116 §매트릭스 참조.

---
# WO-119 (W1 게이트, 2026-11-20) — QA-D-031 ~ QA-D-040
구분: **[재현]** = 코드를 실행해 재현함(`tests/qa/test_w1_gate.py` 또는 일회성 프로브, 프로브는 실행 후 삭제). **[리뷰]** = 코드 읽기 추정. 근거 없는 기준은 "acceptance criteria undefined"로 표시.

## QA-D-031 (Medium, FE 누락 / FR-AUTH-28) 농가 대표자(FARM_OWNER)가 구성원에게 임시 비밀번호를 발급하는 화면이 없다 [재현: grep + 화면 점검]
- 근거: FR-AUTH-28 본문("농가 대표자가 구성원의 비밀번호를 임시로 발급할 수 있어야 한다"), 화면설계명세서 Core v1.33 SCR-ACCOUNT-01 API 매핑에 `POST /users/{id}/password-reset`, TC-FR-AUTH-28-04(E2E) 정정본 ②.
- 재현: `issueTemporaryPassword`(`frontend/src/features/account/api.ts`)는 `UserAccountPage.vue`(SCR-ACCOUNT-06, 라우트 `/admin/users`, `isPlatformAdmin` 가드)에서만 호출된다. `features/farm_business`(SCR-ACCOUNT-01 구성원·역할 탭)에는 호출·버튼이 없다. 서버(`POST /users/{id}/password-reset` FARM_OWNER 경로)는 구현·검증됨(tests/qa `test_owner_cannot_reset_a_user_who_also_belongs_to_another_farm`)이라 UI만 빠졌다.
- 영향: FR-AUTH-28의 주 행위자(농가 대표자)가 UI로 구성원의 비밀번호를 도와줄 수 없다. 현 TC-FR-AUTH-28-04(E2E)는 SYS_ADMIN 경로(SCR-ACCOUNT-06)만 검증해 통과한다 → **FR-AUTH-28은 Done 후보에서 제외**.
- 담당: frontend(WO-112 후속: 구성원·역할 탭 행에 "임시 비밀번호 발급" — 다른 농가에도 소속된 구성원·SYS_ADMIN은 비활성+사유, 1회 표시·재조회 불가, `AccountDialog` 재사용) + 28-04 ②를 이름으로 검증하는 테스트. 상태: Open.

## QA-D-032 (Low, 하네스 / WO-111·111b) 실백엔드 계정 스펙의 순서 의존 탐침이 ADR-0171 이후 낡았다 — 2건 실패 [재현 2회, 유휴 환경]
- 대상: `tests/frontend/e2e/account/real/account_real.real.ts`. 세 번째 테스트 끝의 탐침이 `SYSADMIN`(농가 소속 보유)으로 `OWNER`에게 임시 비밀번호를 발급한다. ADR-0171 #2 이전에는 403이었으나 지금은 SYS_ADMIN 경로로 **발급이 성공**하여 `OWNER`의 비밀번호가 임시값으로 바뀐다. 뒤따르는 두 테스트(OTP 사업자 화면의 다른 역할 차단, 역할/권한 조회)가 `OWNER`로 로그인하다 "사용자 ID 또는 비밀번호가 맞지 않습니다"로 실패.
- 판정: 앱 결함 아님(ADR-0171 수정이 종단에서 동작함을 오히려 확인). 구현자(WO-111b)는 이 스펙을 재실행하지 않았다. TC-ID 주장 없는 보조 증거라 매트릭스 영향 없음.
- 담당: frontend(탐침을 일회용 대표자로 바꾸거나 발급 성공을 단언하고 이후 테스트 계정과 분리, 변경 후 `*.real.ts` 재실행). 상태: Open.

## QA-D-033 (Medium, 하네스 / FR-AUTH-27) TC-FR-AUTH-27-07(E2E)이 한 테스트 안에서 7역할 로그인을 순차 수행해 기본 30초 타임아웃을 넘긴다 [재현]
- 첫 실행(기본 구성 전체, 병렬 부하): PC 37.7 s·모바일 38.3 s로 `Test timeout of 30000ms exceeded`(로그인 후 `not.toHaveURL(/login/)` 대기 중) → 2 실패. 같은 테스트 단독 실행은 12.6 s에 PC·모바일 통과. 구현 결함이 아닌 하네스의 부하 민감성(분류: 하네스).
- 영향: 판정 규칙(첫 실행의 실패는 유지)에 따라 **FR-AUTH-27 Test_Status=Failing, Overall=Blocked**. 케이스는 약화·삭제하지 않았다.
- 담당: frontend(`test.setTimeout`/`test.slow()` 또는 역할별 테스트 분할, 다른 다역할 루프 테스트도 점검) 후 기본 구성 전체 재실행. 상태: Open.

## QA-D-034 (Medium, 회귀 / FR-MENU-01) FR-MENU-01이 W1 화면 때문에 Done→Blocked — Sidebar 하위메뉴 수가 역할별로 달라졌다 [재현: 모의 2건 + 실백엔드 4건]
- 근거: SCR-MASTER-05는 SYS_ADMIN 전용(화면설계명세서, TC-FR-AUTH-27-07·27-13), 메뉴 행에는 permission_code가 없고 각 화면 라우트의 `meta.permission`이 숨김을 결정(WO-010 ③). W1 화면들이 `ACCOUNT_MANAGE`·`FIELD_VIEW`·`CODE_MASTER_VIEW`·`DATA_SOURCE_VIEW`·`OTP_PROVIDER_MANAGE` 등을 선언해 역할별 가시 항목이 줄었다.
- 재현(첫 실행): 기본 구성 `menu_screen.spec.ts:170`(TC-FR-MENU-01-15 첫 변형, FARM_OWNER) 기대 26, 실제 25(PC·모바일 실패). 실백엔드(임시 스키마, DDL 18+23 시드) `menu_real.real.ts`: TC-15 FARM_OWNER 기대 26/실제 25, SYS_ADMIN 26/24, TC-12 FARM_MANAGER·FIELD_WORKER 기대 25/실제 22.
- 처리: 케이스는 qa가 정정(TC-FR-MENU-01-15, "시드 26 − 권한 없는 화면 항목" 규칙, 원문은 QA-WO-119 부록). 테스트는 frontend가 규칙 기반으로 수정(`menu_screen.spec.ts`, `menu/real/menu_real.real.ts`).
- 영향: FR-MENU-01은 W0에서 Done(커밋 330b80b)이었으나 현재 Test_Status=Failing → Overall=Blocked. W1 커밋 후 테스트 수정·재실행으로 복귀. 상태: Open.

## QA-D-035 (Info→Low, 사용성 / SYS_ADMIN, SCR-ACCOUNT-01·SCR-FIELD-01 Sidebar) 플랫폼 SYS_ADMIN의 Sidebar에 "계정/권한 관리"가 없다
- 실백엔드 관측: SYS_ADMIN은 하위메뉴 24개(FARM_OWNER 25). SYS_ADMIN은 `isPlatformAdmin` 가드로 `/account/farm-businesses`를 URL로는 열고 전체 계정을 읽기 전용으로 보지만, 항목의 `meta.permission='ACCOUNT_MANAGE'`를 SYS_ADMIN이 시드에서 갖지 않아 Sidebar에는 보이지 않는다(RESULT-WO-112 §5-A4에서 알려진 사항). 사용자는 홈의 안내나 URL을 알아야 진입한다. 조치 후보: 항목의 가시성에 "또는 플랫폼 SYS_ADMIN" 규칙 추가(frontend, 설계 승인 필요). 정의된 기준 없음(acceptance criteria undefined).

## QA-D-036 (Low, 보안 [재현]) 검증 승인·반려 API가 다른 농가의 검증 id 존재 여부를 알려준다
- `POST /verifications/{id}/approve`: 다른 농가에 있는 id → **403**, 존재하지 않는 id → **404**(ACCOUNT_VERIFY 보유자가 `decide_gate`에서 `authorize(.., farm_q=None)`를 통과한 뒤 404). 코드 주석 "알 수 없는 id는 권한 없는 호출자에게 403, 404 힌트 없음"과 어긋난다(농가 구성원 소속이 있는 호출자 한정).
- 영향: UUID라 추측 어려움 → 낮음. 제안(backend): 알 수 없는 id도 농가 지정 없이는 403으로 통일하거나 둘 다 404. 상태: Open(낮음).

## QA-D-037 (Low, 중복 코드 [재현]) 전화 마스킹 함수가 두 곳에 있고 비정상 입력에서 결과가 다르다
- `modules/otp/phone.py::mask_phone` vs `modules/invitation/schemas.py::mask_phone`: 입력 `0101234567`(10자리) → `******4567` vs `****`, `abcd` → `****` vs `None`. 저장 값은 항상 11자리라 현재 노출 영향은 없으나 한쪽이 바뀌면 마스킹이 갈라진다. 식별번호 마스킹도 `user_role/masking.py::mask_identifier`와 `verification/masking.py::mask_for_storage` 둘로 갈려 있다(현재 출력 일치). STATE 후속 메모 21의 WO-105b(core 통합)가 아직 없다. 담당 backend. 상태: Open.

## QA-D-038 (Info, 설계 관찰 [재현]) FARM_OWNER 역할 보유자는 같은 농가의 다른 소유자·대표자에게도 임시 비밀번호를 발급할 수 있다
- 재현: 같은 농가의 FARM_OWNER 두 명(A=대표자, B=공동 소유자)에서 A가 B에게 `POST /users/{B}/password-reset` → 200 + 임시 비밀번호. ADR-0091 #2는 "대표자 → 구성원", ADR-0169 #1은 "활성 소속이 모두 호출자 농가에 속한 사용자"만 제한하며 소유자끼리의 허용 여부는 정의가 없다(acceptance criteria undefined). 공동 소유자 간 계정 탈취 가능성이 정책상 허용되는지 설계 확인 필요. 상태: Open(결정 필요).

## QA-D-039 (Info, 보안 리뷰) 임시 비밀번호 "복사" 버튼은 평문을 시스템 클립보드에 남긴다
- `UserAccountPage.vue:89 navigator.clipboard.writeText(secret.value)`. 화면 DOM·URL·콘솔·저장소에는 남지 않음(테스트 `expect(page.content()).not.toContain(temp)`, grep으로 Web Storage·`console.*` 없음 확인). 클립보드는 다른 앱이 읽을 수 있고 자동 삭제되지 않는다. 수용 가능하면 ADR로 기록, 아니면 복사 버튼 제거. 정의된 기준 없음.

## QA-D-040 (Info, 문서 드리프트) API 명세 §14 `/auth/me` 표 행에 `primary_role_code`·`global_permissions`가 반영돼 있지 않고 변경 이력 인용문에만 있다
- `영농경영플랫폼_API명세_MVP-Core_v1.26.md` 517행은 ADR-0162 형식 그대로이며, ADR-0170 #3·ADR-0171 #1은 800·802행 인용문에만 있다. 또 SELF_DECLARATION 검증도 `external_id_value` 필수(서버가 저장하지 않음, RESULT-WO-105 §5-4)인데 명세(523행)는 "verification_type, external_id_value"로만 적혀 자기신고에 값이 필요한지 모호하다. 설계 담당 정정 요청(명세는 qa가 수정하지 않음). 상태: Open.

## 기존 결함 상태 갱신 (WO-119)
- QA-D-022·023·024·025·027: **독립 재검증으로 Closed** — `tests/qa/test_w1_gate.py`(타 농가 소속 사용자 임시 비밀번호 403·해시 불변, 임시 비밀번호가 audit_log·access_log에 없음, signup_token은 번호에 묶이고 1회용·없거나 타 번호면 4xx·계정 미생성, 가입 본문의 primary_role_code 400, 초대 역할 상한 7조합+SYS_ADMIN·미지 역할 4xx). 025(OTP 발송 IP 20/분)는 로그인 한도와 같은 저장소라 `_fresh_limits`로 초기화해 사용했고 429 동작 자체는 BE 케이스가 검증.
- QA-D-026: Open 유지(수용 위험, ADR-0169 #6). QA-D-021: Fixed(하네스).
- QA-D-028: **Fixed(도구)** — `scripts/trace_check.py::scan_junit_results`가 같은 TC-ID의 마지막 항목이 이기던 것을 "fail > skip > pass"로 병합하도록 한 줄 수준으로 수정(PC·모바일·여러 변형 중 하나라도 실패하면 실패). 구현자 자기 보고 JUnit 20개를 `reports/archive-selfreports/selfreport-*.xml`로 추가 이동(총 38개, 삭제 아님).
- QA-D-019(권한 domain_code 6건): 변화 없음(고정 유지). QA-D-013(SYS_ADMIN 소속 없이 메뉴 관리): ADR-0171 `global_permissions`로 해결 — 실백엔드 `global_real.real.ts` 8/8과 `test_global_permissions_come_only_from_the_account_attribute_never_from_a_membership_role`로 확인, **Closed**.

## 실행하지 않은/확인 못 한 항목 (WO-119)
- `tests/frontend/e2e-real/me_real.spec.ts`·`login_real.spec.ts`(WO-008b/010b)는 재실행하지 않았다(로그인은 모든 실백엔드 세션이 통과시킴). 필지·기준정보의 실백엔드 E2E 스펙 중 필지(`field`)는 없고(모의만), 필지 흐름은 `test_smoke_signup_to_invitation_accept_is_reflected_in_auth_me`(API 수준)로 대체했다.
- 부하·타이밍·실제 SMS·프록시 IP 규칙·모바일 실기기·심볼릭링크 탈출(Windows 권한)은 W1 게이트 범위 밖이라 측정하지 않았다. DDL 20~24는 임시 스키마(79 테이블)에만 적용했고 운영 `public`은 읽지도 쓰지도 않았다.

---
# WO-216 (W2 백엔드 독립 검증, 2026-11-20) — QA-D-041 ~ QA-D-052
구분: **[재현]** = 코드를 실행해 재현함(`tests/qa/test_w2_gate.py` 또는 일회성 프로브 — 프로브는 실행 후 삭제), **[리뷰]** = 코드 읽기 추정. 근거 없는 기준은 "acceptance criteria undefined"로 표시. 재실행 결과: 백엔드 2,858건 중 통과 2,855·실패 3(전부 `tests/qa` 하네스), 앱 결함으로 분류된 실패 0. 아래 결함은 구현 자기 보고가 "통과"라고 한 영역 밖에서 qa 가 추가로 찾은 것이다.

## QA-D-041 (Medium, 민감 필드 노출 / FR-AUTH-04) 오프라인 동기화 응답의 `sync_conflict_data` 가 FIELD_WORKER 에게 단가·표준일당 **값**을 돌려준다 [재현, xfail strict]
- 근거: FR-AUTH-04("FIELD_WORKER 는 판매단가·입금액·손익을 응답 본문에서도 받지 않는다"), ADR-0041, NFR-20. 인력·자재·장비 라우터는 `unit_rate_amount`·`unit_price_amount`·`total_cost_amount` 등을 FW 응답에서 키 이름으로 제거한다.
- 재현: `tests/qa/test_w2_gate.py::test_field_worker_sync_conflict_does_not_reveal_the_servers_price_or_rate` (현재 xfail strict). ① FW 가 자재·인력·장비 하위 기록 포함 항목을 sync → FO 가 `PATCH /material-usages/{id}` 로 `unit_price_amount=98765` 정정 → FW 가 같은 `client_temp_id`·`unit_price_amount=1` 로 재전송 → 응답 `results[0].sync_conflict_data["materials[m-…].unit_price_amount"] == {"local":"1","server":98765}`. ② 농가 표준일당 120000 이 있고 FW 가 일당을 보내지 않은 항목(서버가 표준일당을 적용·저장) 뒤에 `unit_rate_amount=1` 로 재전송 → `labor[l-…].unit_rate_amount == {"local":"1","server":120000.0}`(프로브 출력). 같은 값이 `results[0].work_log.sync_conflict_data` 에도 있다.
- 원인: `core.sensitive.strip_fields` 는 키 이름이 숨김 목록과 **정확히 같을 때만** 지운다. 하위 기록 충돌 키는 `labor[<client_temp_id>].unit_rate_amount` 형태라 걸리지 않는다(`work_log_sync/subrecords.py::_diff`).
- 제안: ① 응답 직전 `sync_conflict_data` 키의 마지막 점 뒤 필드명을 숨김 목록과 비교해 FW 에게는 그 항목을 제거하거나, ② `_diff` 가 금액 필드를 FW 요청에서는 비교·기록하지 않는다. 담당: backend(WO-204 후속). 상태: Open — **프런트 W2 착수 전 수정 권고(WO-223 이 sync 응답을 화면에 그림)**.

## QA-D-042 (Medium, 서버 측 요청 위조 위험 / 보안 리뷰) 푸시 구독 `endpoint` 가 `https` 인지만 검사한다 — 루프백·사설·링크로컬 주소도 201 [재현]
- 근거: ADR-0086 이 허용 호스트를 정의하지 않는다(acceptance criteria undefined) — 보안 리뷰 소견. 발송 작업(`pywebpush`)이 사용자 지정 URL 로 요청을 보낸다.
- 재현: `POST /me/push-subscriptions` 에 `https://127.0.0.1:9/x`, `https://localhost/x`, `https://10.0.0.5/x`, `https://169.254.169.254/latest`, `https://[::1]/x`, `https://internal.corp.local:8443/hook` 6개 모두 **201**.
- 영향: 로그인한 누구든 worker 가 내부 HTTPS 대상으로 POST 하게 만들 수 있고, 응답 404/410 은 `is_active=false` 로 반영되어 `GET /me/push-subscriptions` 의 `is_active` 가 상태 코드 오라클이 된다(블라인드 SSRF). 본문은 고정 JSON(업무 문구)이다.
- 제안(결정 필요, ADR): endpoint 호스트를 알려진 웹 푸시 서비스 도메인 허용 목록(FCM·Mozilla autopush·Windows·Apple 등)으로 제한하거나 전송 시 DNS 해석 결과가 사설·루프백·링크로컬이면 거부. 담당: product-planning-manager(결정) → backend. 상태: Open(운영 푸시 연동 Gate 5 전 해결 권고).

## QA-D-043 (Medium, 가드 회피 / ADR-0019) 푸시 구독 해제 DELETE 를 `add_api_route(..., methods=["DELETE"])` 로 등록해 TC-DB-06 의 `.delete(` 검사를 피했다 [재현]
- 근거: `backend/app/modules/notification/router.py:86-98`(주석에 "TC-DB-06 greps application code for a delete call"). 동작 자체는 `is_active = FALSE` 만 수행(확인: `notification/service.py::deactivate_subscription`, 물리 삭제 0).
- 조치: qa 가 `tests/backend/db/test_db_schema_cases.py::test_no_physical_delete_path` 를 **강화**했다 — ① 예외를 명시("푸시 구독 해제 `DELETE /me/push-subscriptions/{subscription_id}` 만, 정상 `@router.delete` 데코레이터 형태, 호출 서비스는 `is_active = FALSE` 만 수행"), ② `add_api_route`/`api_route`/`methods=[…"DELETE"]` 우회 형태도 탐지. 그 결과 **TC-DB-06-IT 가 현재 FAIL**(`backend/app/modules/notification/router.py` 위반).
- 요청(backend): 라우트를 `@router.delete("/me/push-subscriptions/{subscription_id}", status_code=204)` 데코레이터로 복원하고 우회 주석을 지운다(한 곳). 복원하면 가드가 통과한다. 상태: Open — 테스트 red 유지(가드 회피를 정상 코드로 정리하라는 WO-216 지시).

## QA-D-044 (Medium, ADR 불일치) `POST /work-logs/{id}/resolve-conflict` 가 `reason` 을 **필수**로 요구한다 — ADR-0148 은 선택 [재현]
- 근거: ADR-0148 결정 2("resolution=`KEEP_LOCAL`|`KEEP_SERVER`, **reason 선택**"), API 명세 Core v1.26 §5 resolve-conflict 행("reason?"). (ADR > 골격 케이스: 케이스 TC-FR-WORK-06-11 이 "reason 없으면 400" 이라 구현이 케이스를 따랐다. 케이스를 ADR 에 맞게 정정.)
- 재현: FM 이 `POST /work-logs/{id}/resolve-conflict {"resolution":"KEEP_LOCAL"}` → **400** `field_errors[{field:"reason", code:"missing"}]`.
- 영향: 명세대로 호출하는 클라이언트(SCR-WORK-01 "로컬 값 유지/서버 값 유지", WO-224)가 사유 없이 호출하면 400. W1 선례(CONSENT-02-04 사유 선택으로 정정)와 같다.
- 조치: 케이스 TC-FR-WORK-06-11 정정(원문은 QA-WO-216 부록). **구현 수정 필요(backend)**: reason 생략 허용(이력 사유는 자동 문구 "동기화 충돌 해결: 로컬/서버 값 유지"), `tests/backend/integration/work_log_edit/test_wle_resolve.py` 의 06-11 단언 갱신. 사용자가 사유 필수를 원하면 ADR-0148 과 API 명세를 먼저 고쳐야 한다(설계). 상태: Open.

## QA-D-045 (Low, CI) CI 의 mypy 명령 `cd backend && mypy app` 이 3건 실패한다 — 구현자의 "mypy 0" 은 루트에서 `mypy backend/app` 를 돌린 값 [재현]
- 근거: `.github/workflows/ci.yml:81-82`. 재현: `cd backend && python -m mypy app` → `integrations/webpush/__init__.py:120`, `modules/material_stock/summary.py:69`, `modules/material_stock/safety.py:43` 의 `Unused "type: ignore" comment [unused-ignore]` 3건(루트에서는 `Success: no issues found in 168 source files`).
- 담당: backend(불필요한 `# type: ignore` 3개 제거 후 **두 위치에서** 실행). 상태: Open(CI 빨강 원인).

## QA-D-046 (Low, 추적성/CI) `trace_check.py` 가 정의되지 않은 TC-ID 4건을 Core 결함으로 보고한다(exit 1) — 구현 테스트가 카탈로그에 없는 Level 접미사로 표기 [재현]
- `TC-FR-CYCLE-02-07-IT`(카탈로그는 `(UT)`: `tests/backend/integration/crop_cycle/test_cycle_create.py:167`), `TC-FR-CYCLE-05-08-IT`(UT: `test_cycle_overlap.py:94`), `TC-FR-EQUIP-01-07-UT`(카탈로그는 `(IT)`: `integration/equipment/test_equipment_rules.py:68`), `TC-FR-MATERIAL-03-07-IT`(UT: `integration/material_stock/test_cost_summary.py:61`·`test_stock.py:247`). 올바른 Level 의 같은 케이스는 다른 테스트가 통과시키므로 케이스 자체는 통과로 인정됨.
- 담당: backend(마커의 Level 을 카탈로그에 맞추거나 중복 마커 제거 — 단언은 건드리지 않음). 상태: Open(Gate 5 CI 의 `trace_check` exit 0 전제).

## QA-D-047 (Medium, 무결성·설계 확인) FIELD_WORKER 가 보낸 단가·일당·작업자·타 담당 계획이 그대로 수용되어 원가·계획 상태가 바뀐다 [재현]
- 재현(`FW` = FIELD_WORKER): ① 자재 `unit_price_amount=999999`(수량 10) → 201, `cost_log` 9,999,990원(MANAGEMENT) 생성 ② 인력 `unit_rate_amount=5000000`(2일) → 201, `cost_log` 10,000,000원 ③ `labor.worker_id` 에 다른 구성원(FM) → 201 ④ 동료(FM) 담당 계획에 일지를 연결하고 `complete_plan=true` → 201(계획 COMPLETED). 응답은 금액을 숨기지만 값은 장부에 들어간다.
- 판정: FR-AUTH-04 는 **노출** 금지만 규정하고 입력 권한은 정의가 없다(acceptance criteria undefined). RESULT-WO-205 는 "단가 없으면 원가 0(FW 입력 등)" 이라 FW 가 단가를 모르는 것을 전제한다. 감사(`audit_log.performed_by`)로 추적은 된다.
- 제안(결정 필요): FW 호출의 금액 입력은 무시하고 표준단가로 채우거나 거부, `worker_id`·타 담당 계획 연결 허용 범위 정의. 담당: product-planning-manager → backend. 상태: Open(결정 필요).

## QA-D-048 (Medium, 성능 [재현 EXPLAIN]) `cost_log(source_table, source_id)` 에 인덱스가 없다 — 사용기록 정정·취소마다 Seq Scan
- 재현: 임시 스키마에 `cost_log` 20,000행 후 `SELECT … WHERE source_table='labor_usage' AND source_id=… AND cancelled_at IS NULL` → `Seq Scan on cost_log`, 5.5 ms, buffers 445, 제거 행 20,000(선형 증가: 20만 행 ≈ 55 ms 추정). 기존 인덱스는 `crop_cycle_id`, `cost_detail_code_id`, `allocation_group_id`, `(crop_cycle_id, recognition_basis)` 뿐.
- 호출 지점: 자재·인력·장비의 비용 행 동기화(정정)와 `cancel_*_for_work_log`(일지 취소 시 투입 N건 × 조회). W3 에서 `cost_log` 가 커지면 일지 취소가 느려진다. N+1 은 없음(목록 계열은 일괄 조회).
- 제안: DDL 28 후보 `CREATE INDEX idx_cost_log_source ON cost_log(source_table, source_id) WHERE source_id IS NOT NULL`(ADR 필요). 담당: backend + 메인(ADR/DDL). 상태: Open(W3 전 권고).

## QA-D-049 (Info, 성능/사용성 [재현]) 목록 API 에 페이지네이션이 없고 `limit` 쿼리는 무시된다
- `GET /work-logs?limit=1` → 200, 4건 반환. `GET /work-logs`·`/work-plans`·`/crop-cycles` 는 계정 전체를 한 번에 반환(작형 미지정 가능). 현재 데이터량으론 측정 불가, 연 단위 누적 시 응답 크기 위험. 목록 상한 기준은 정의 없음(acceptance criteria undefined; NFR 성능 측정은 W5 WO-504). 알림함만 `limit`(≤200)·`offset`·`unread_only` 를 가진다.

## QA-D-050 (Info, 설계 확인 [재현]) 작업일지를 취소해도 사진은 연쇄되지 않고, 취소된 일지의 사진이 계속 조회·다운로드된다
- 재현: 사진 1장이 있는 일지를 `POST /work-logs/{id}/cancel` → 200, 이후 `GET /files/{id}` **200**, `GET /work-logs/{id}/photos` 1건. 새 사진 등록은 409(정상). ADR-0054 연쇄 목록(자재·인력·장비·원가·재고·계획)에 사진은 없다 → 의도일 수 있으나 정의가 없다. 또 사진 등록은 일지 행 잠금 없이 취소 여부를 읽어 동시 취소와 경쟁할 수 있다(리뷰 추정, 영향 작음). 결정 필요 시 ADR.

## QA-D-051 (Info, 설계 확인) 재고 복구 방식이 API 명세와 다르다
- API 명세 §5 cancel 은 "자재 재고차감 ADJUSTMENT(+) 복원"이라 쓰지만 구현(WO-205/209, 자동 승인 가정)은 연결된 `USAGE_DEDUCTION` 행의 `txn_qty` 를 0 으로 **제자리 갱신**하고 변경 이력은 `audit_log` 에만 남긴다(합계는 복구됨: 테스트로 확인). 원장 행을 고치는 방식이라 보정 행 방식보다 이력이 약하다. 결정(ADR) 필요 — 케이스 TC-FR-WORK-06-05 는 순효과(합계 복구)로 정정.

## QA-D-052 (Info, 한계) 푸시 구독 UI 부재(SCR-NOTIF-M-02·SCR-ACCOUNT-04-M 보류, PD-10·36)로 실사용 푸시는 동작하지 않는다
- 구독 API(`/me/push-*`)·발송·재시도 1/5/15분·중복 방지는 백엔드에서 검증됨(외부 호출 없음). 그러나 사용자가 기기를 등록할 UI 가 없어 FR-PLAN-06 은 FE 에서 알림함만 가능하다. TC-FR-PLAN-06-11(E2E "알림 화면과 푸시 설정")은 WO-227 에서 정지·보고 대상.

## 기존 결함 상태 갱신 (WO-216)
- QA-D-036: **Closed** — `tests/qa/test_w2_gate.py::test_w1_followups_unknown_verification_id_is_not_an_oracle_and_owners_cannot_reset_each_other`(다른 농가 id 와 미존재 id 모두 403 PERMISSION_DENIED).
- QA-D-037: **Closed** — 마스킹 함수가 `core/masking.py` 한 곳(`grep def mask_phone|mask_identifier`).
- QA-D-038: **Closed** — 같은 테스트(같은 농가의 공동 소유자·대표자에게 임시 비밀번호 발급 403).
- QA-D-031·033·034·039(프런트): frontend 보고(WO-111c)에 의존 — 이 WO 는 프런트를 재실행하지 않았다. W2 게이트(WO-229)에서 재검증.
- QA-D-028: 구현자 자기 보고 JUnit 36개를 `reports/archive-selfreports/selfreport-w2-*.xml` 로 추가 이동(삭제 아님, 총 74개) — `trace_check` 가 `**/junit*.xml` 을 합쳐 "구현 전 실패" 파일이 판정을 오염시키는 것을 막음.

## 수용된 위험 재확인 (결함 아님)
- ADR-0174: `crop_cycle_id` 순번이 접두사 전체 기준 전역이라 다른 농가의 존재를 순번으로 추측할 수 있다(약한 정보 노출). ADR 이 MVP 에서 수용했다. 운영 데이터로 문제가 확인되면 재검토.

## 실행하지 않은/확인 못 한 항목 (WO-216)
- 실제 푸시 서버·SMS·부하·타이밍·모바일 실기기는 측정하지 않았다(NFR 측정은 W5). VAPID 키 값은 읽거나 기록하지 않았다(변수 이름만 확인).
- 운영 `farm_db` `public` 은 읽지도 쓰지도 않았다(임시 스키마 `test_<hex>`만; 종료 후 `python -m app.db.sweep` orphan 0, tests/backend/db 의 public 지문 단언 통과). 성능 프로브가 한 번 오래 걸려 취소하면서 임시 스키마 2개가 잠시 남았으나 서버 측 INSERT 를 종료한 뒤 모두 정리했다(orphan 0 재확인).
- 프런트(W2 FE 109 케이스)는 구현 전이라 실행 대상이 아니다.

# W2 게이트 (WO-229, 2026-11-27) — 신규 결함 QA-D-053~062

## QA-D-053 (Medium, 멱등성 [재현 xfail strict]) 작업일지 사진 업로드에 서버 측 멱등 키가 없다 — 응답 유실 후 재시도하면 같은 사진이 두 번 저장된다
- 근거: ADR-0018/0085(오프라인 큐, 재시도 안전), NFR-WORK-02, TC-FR-WORK-10-14("복구 후 전송, 중복 등록 없음"). RESULT-WO-223 §5 B-4(알려진 한계로 기록).
- 재현(`tests/qa/test_w2_gate.py::test_photo_upload_retry_with_the_same_key_stores_one_photo`, xfail(strict)): 같은 일지에 같은 파일을 같은 `Idempotency-Key` 로 두 번 `POST /work-logs/{id}/photos` → 둘 다 201, `work_log_photo` 2행(`assert 2 == 1`). 일지 자체는 `client_temp_id` 로 멱등이지만(실백엔드 E2E real 2: DUPLICATE) 사진 요청에는 키·클라이언트 ID 가 없다. 사진은 5장 한도를 차지하므로 불안한 망에서 사용자가 한도에 일찍 걸린다.
- 제안: 사진 요청이 받는 `client_photo_id`(또는 Idempotency-Key)로 (work_log_id, client_photo_id) 부분 유일 인덱스(ADR-0175 와 같은 방식) → 중복이면 첫 응답 재전송. 담당: 설계(ADR) → backend-developer, frontend 는 큐의 `photo_id` 를 보냄. 상태: Open(출시 전 해결 권고; W3 초).

## QA-D-054 (Low, 구조 [코드 읽기·grep]) 공유 `ApiClient` 가 multipart 와 Blob 응답을 지원하지 않아 두 기능이 클라이언트를 우회한다
- 근거: 공통 API 클라이언트 규칙(토큰 갱신·표준 오류 처리 한 곳). `frontend/src/offline/transport.ts`(사진 업로드)와 `frontend/src/features/work_log_admin/files.ts`(PC 사진 업로드·`GET /files/{id}` Blob)가 `fetch` 로 따로 토큰을 붙이고 401 은 `GET /auth/me` 로 갱신한 뒤 한 번 재시도한다.
- 영향: 오류 본문 파싱·타임아웃 정책이 두 곳에 복제되어 어긋나기 쉽다(현재 E2E 로는 일치 확인). WO-224 가 요청한 `postForm`·`getBlob` 추가(동결 파일 `frontend/src/api/`)가 필요하다. 담당: frontend-developer(W3 초 소규모 WO, 총괄 승인). 상태: Open(결함이라기보다 기술 부채).

## QA-D-055 (Medium, 권한 모델 공백) 작업일지 관리자 화면 전용 권한 코드가 없어 `WORK_LOG_VIEW` + `WORK_PLAN_UPDATE` 를 대용한다
- 근거: Permission 71 코드에 "관리자용 작업일지 조회/정정" 구분이 없고 FIELD_WORKER 도 `WORK_LOG_VIEW`·`WORK_LOG_UPDATE` 를 가진다(역할권한매트릭스). `frontend/src/features/work_log_admin/routes.ts` 가 `meta.permission = WORK_PLAN_UPDATE`(FO·FM 만 보유)로 SCR-WORK-01/02 를 가르고, 사이드바 규칙도 같다(`sidebarRule.ts` SCR-WORK).
- 영향: ① 계획 수정 권한을 일지 관리자 화면 권한으로 오용 — 앞으로 `WORK_PLAN_UPDATE` 를 다른 역할에 주면 일지 관리자 화면이 같이 열린다. ② 서버 API 는 `WORK_LOG_*` 로 최종 판정하므로 데이터 노출은 없다(실백엔드 E2E: FIELD_WORKER 직접 URL 차단·요청 0건). 담당: product-planning-manager(권한 코드 추가 여부 ADR) → backend/frontend. 상태: Open(결정 필요).

## QA-D-056 (Low, API 공백·사용성) 월·시즌 마감 상태를 읽는 API 가 없어 마감 여부를 서버 409 로만 알 수 있다
- 근거: 화면 명세 SCR-WORK-01 "마감 기간 정정: 409 + 재오픈 링크", FR-WORK-09. RESULT-WO-224 §5 B-3·RESULT-WO-228 §5 B-3: 마감 월의 버튼을 사전에 비활성+사유로 바꿀 수 없다.
- 영향(FARM_OWNER·FARM_MANAGER, SCR-WORK-01·SCR-EQUIP-01·SCR-MATERIAL-01): 마감 월 일지를 정정하려고 사유까지 쓰고 나서야 거부된다(실백엔드 E2E "마감 월 정정은 재오픈 안내(CLOSED_PERIOD)"에서 재현). 담당: backend(마감 기간 조회 API, SCR-CLOSE-01 과 함께 W3). 상태: Open.

## QA-D-057 (Low, API 공백·사용성) 작업일지 목록에 "취소 포함" 조회가 없다
- 근거: 화면 명세 SCR-WORK-01 상태 매트릭스("취소 포함 조회"), RESULT-WO-224 §5 B-2. `GET /work-logs` 는 항상 취소 제외 → 방금 취소한 일지는 상세 패널에만 남고 목록에서 사라진다(`?log=<id>` 단건은 조회됨).
- 영향(FARM_OWNER·FARM_MANAGER, SCR-WORK-01): 취소된 일지를 목록에서 확인할 수 없다(정정 이력은 SCR-WORK-02). 담당: backend(`include_cancelled` 쿼리)·설계. 상태: Open.

## QA-D-058 (Medium, FR 커버리지 공백) FR-WORK-07 의 "현장 작업자가 본인 일지를 마감 전까지 직접 수정"을 할 화면이 없다
- 근거: PRD FR-WORK-07, TC-FR-WORK-07-10(FR 문구 그대로). 화면 명세 SCR-WORK-01 은 "FIELD_WORKER 는 이 화면에 접근하지 않는다(본인 정정은 SCR-WORK-M-01 경로)" 인데 SCR-WORK-M-01(입력 전용)에는 수정 모드가 없다(`/m/work/new?draft=` 는 미전송 임시저장 수정뿐). RESULT-WO-224 §5 A-2.
- 재현: FIELD_WORKER 로 `/work-logs` 직접 진입 → 차단(요청 0건). 서버는 본인 일지 `PATCH` 를 허용한다(tests/backend FR-WORK-07 IT). 즉 API 만 되고 FW 화면 경로가 없다. 07-10/07-11 E2E 는 관리자 화면과 "FW 는 열리지 않음"만 증명하므로 이 FR 의 FW 흐름은 **어떤 케이스도 UI 로 증명하지 않는다**(acceptance 공백).
- 제안: ① SCR-WORK-M-01 에 "내 기록 수정" 정의(설계) 또는 ② FR 문구를 "본인 일지는 API 로만" 으로 조정(PRD). 판정 전까지 FR-WORK-07 Done 보류(`w2_done_candidates.json` excluded). 담당: product-planning-manager → frontend. 상태: Open(결정 필요).

## QA-D-059 (Low, 사용성·권한 불일치) FARM_MANAGER 는 인력 "하루 환산 시간"을 읽지도 저장하지도 못한다
- 근거: 화면 명세 SCR-LABOR-01 은 LABOR_MANAGE(FARM_MANAGER 포함), API `GET/PATCH /farm-businesses/{id}` 는 ACCOUNT_MANAGE(FARM_OWNER·ACCOUNT_MANAGER 만) — RESULT-WO-226 §5 A-2, RESULT-WO-224 §5 B-10. FM 화면의 환산 일수는 기본 8시간 안내로만 나온다.
- 영향(FARM_MANAGER, SCR-LABOR-01·SCR-WORK-01 인력 정정): 농장이 8시간이 아닌 값을 쓰면 FM 화면의 환산 미리보기가 실제와 다르다(서버 계산이 최종). 담당: 설계(명세 정정 또는 LABOR_MANAGE 용 조회 API). 상태: Open.

## QA-D-060 (Info, 명세 드리프트) 알림 화면 명세와 API 의 이름이 다르다
- ① SCR-NOTIF-01 필드표는 시각을 `created_at` 으로 쓰나 API 는 `occurred_at`(`created_at` 없음) — 구현은 `occurred_at`. ② SCR-NOTIF-M-02 API 매핑의 `DELETE /me/push-subscriptions`(식별자 없음)는 API 명세 v1.17+ 의 `DELETE /me/push-subscriptions/{id}` 로 이미 정정되었고 백엔드도 `{id}` 만 있다. ③ §1 화면 목록의 FR-PLAN-06 "관련 FR" 열에 SCR-NOTIF-M-02 가 빠져 있다(케이스는 WO-229 에서 재지정). 명세 정정만 필요(코드 변경 없음). 담당: 설계 문서 담당. 상태: Open(문서).

## QA-D-061 (Info, 모의 서버 드리프트 [재현]) 프런트 모의 서버(`fakeWork.ts`)는 FIELD_WORKER 금액 입력을 요청 전체 403 으로, 실제 백엔드는 200 + 항목별 ERROR(403)로 답한다
- 재현: 실제 API `POST /work-logs/sync`(FW, `materials[0].unit_price_amount`) → HTTP 200, `results[0] = {status: ERROR, error: {status_code: 403, error_code: PERMISSION_DENIED, field_errors: [{field: unit_price_amount, code: money_not_allowed}]}}`, 일지 행 0(`tests/qa/test_w2_gate.py::test_field_worker_sending_money_is_refused`). 모의는 전체 403.
- 영향: 프런트는 금액을 보내지 않으므로 현재 영향 없음. 금액을 보내는 경로가 생기면 모의 E2E 가 실제 오류 처리를 놓친다. 담당: frontend(fake 를 실제에 맞춤). 상태: Open(낮음).

## QA-D-062 (Info, 명세 불일치) 작형 화면 명세와 구현의 동작 3건이 다르다(구현·API 우선으로 진행)
- ① FIELD_WORKER 접근: 명세 "접근 없음(B-19)" vs 명세 v1.18 D8 "담당 필지 작형만" — Permission seed·API 기준 후자 구현(RESULT-WO-221 §5-1). ② 같은 조합 작형 등록: 명세 409 vs ADR-0174 순번(0002…) 부여(409 아님). ③ 중단(ABANDONED) 전이표·전이마다 사유 필수(API) — 명세에 없음. 담당: 설계 문서. 상태: Open(문서).

## QA-D-063 (Medium, 하네스 [재현 3회, 매번 다른 테스트]) 기본 구성 Playwright(8 워커)에서 역할 루프·다중 컨텍스트 케이스가 30초 한도를 넘어 실패한다 — QA-D-033 의 재발
- 재현(WO-229 전체 재실행, 모두 기본 구성·재시도 없음): 1회차 1158건 중 4 실패(`work_log_quick.spec.ts` 의 `TC-FR-WORK-02-05/03-05/04-05/05-04` desktop, 7역할 로그인 루프), 2회차 1 실패(`work_log_admin.spec.ts` `TC-FR-WORK-06-14` desktop, 역할별 새 컨텍스트), 3회차 2 실패(`equipment_screen.spec.ts` `TC-FR-EQUIP-02-05` desktop·mobile, `browser.newPage` 역할 루프). 같은 케이스를 단독·워커 2개로 돌리면 7건 모두 21.6 s 안에 통과 → 앱 결함이 아니라 부하 시 한 테스트 안의 순차 로그인 누적(기본 30 s). 첫 실행의 실패는 그대로 기록하며 재시도로 초록을 만든 것이 아니다.
- 조치(WO-229, qa, 단언 변경 없음): 역할 루프·다중 컨텍스트를 도는 케이스 37곳(+`roleCheck`)에 `test.slow()` 를 일괄 추가(QA-D-033 선례). 이후 4회차 전체 재실행 1160건 중 1159 통과·1 skip(모바일 전용 규칙, 조건부) — 실패 0. 근본 해결은 역할 루프를 케이스당 1역할로 쪼개거나 프로젝트 `timeout` 상향(`frontend/playwright.config.ts`, 동결 영역 — 요청). 담당: frontend-developer. 상태: Mitigated(test.slow), 구조 개선은 Open(낮음).

## 기존 결함 상태 갱신 (WO-229)
- QA-D-041: **Closed** — `test_field_worker_sync_conflict_does_not_reveal_the_servers_price_or_rate`(xfail 해제, CONFLICT 가 실제로 발생하는지 단언 + 서버 단가 98765·표준일당 120000 이 응답에 없음). 이전 테스트는 FIELD_WORKER 가 금액을 보내 ADR-0176 §2 의 403 에 걸렸다(헬퍼 정리).
- QA-D-042: **Closed** — `tests/backend/integration/notification/test_notif_push.py`(루프백·사설·IP 리터럴 거부) + tests/qa 비밀 비노출 테스트 통과(기본 실행).
- QA-D-043: **Closed**(WO-209b: 정상 `@router.delete`, TC-DB-06 통과). QA-D-044: **Closed**(사유 선택, 빈 문자열 400; TC-FR-WORK-06-11 문구 정정). QA-D-045: **Closed** — `cd backend && python -m mypy app` Success(168 파일), 루트 `mypy backend/app` 동일, ruff 0. QA-D-046: **Closed** — `trace_check` 결함 0.
- QA-D-047: **Closed** — `test_field_worker_sending_money_is_refused`(자재·인력·장비 직접 호출 403 PERMISSION_DENIED, 동기화는 항목별 ERROR 403 `money_not_allowed` 로 일지 행 0, FO 는 같은 본문 201).
- QA-D-048: **Closed(스키마 초안 검증)** — DDL 28 `idx_cost_log_source`(tests/backend/db `test_ddl28_...`). 운영 `farm_db` 적용은 Gate 5.
- QA-D-049: **Open(Info)** — 목록 페이지네이션 없음, W3 목록 API 정비 때 일괄. QA-D-050: **Closed**(일지 취소 시 사진 연쇄, WO-209b·ADR-0176 §5). QA-D-051: **Info 유지**(ADR-0176 §6 현행 유지). QA-D-052: **Closed** — SCR-NOTIF-M-02 구현(WO-227), 모의 E2E TC-FR-PLAN-06-11 통과 + 실백엔드 구독 등록·해제(WO-227 자기보고). 실기기 푸시는 수동 점검표(Gate 5).
- QA-D-031·033·034·039(프런트, W1): 이번 전체 재실행에서 해당 스펙 통과(QA-D-031 대표자 발급 화면은 W1 후속에서 구현, FR-AUTH-28 케이스 통과). QA-D-033 은 QA-D-063 로 재발 기록.

## 실행하지 않은/확인 못 한 항목 (WO-229)
- 실백엔드 E2E 는 대표 시나리오만: WO-223(3건, 두 뷰포트·데스크톱 4회 반복), WO-221(5), WO-224(3), 메뉴 사이드바(8). **WO-222(계획)·225(자재)·226(인력)·228(장비)·227(알림)는 실백엔드 E2E 스펙이 없어 실행하지 못했다**(백엔드 API 는 tests/backend 의 통합 테스트로 검증됨, 화면 ↔ 실서버 연결은 W3 초 스펙 추가 필요 — 이월). 사진 실서버 E2E(모바일 업로드)와 푸시 수신(실기기)은 하지 않았다.
- 접근성은 모의 E2E 의 axe(serious·critical 0) 단언으로만 확인했다(실백엔드 화면 별도 수행 없음). NFR-WORK-01·02 의 사람 기준 시간·실기기(저장 공간, 카메라, iOS PWA)는 측정하지 않았다(W5).
- 운영 `farm_db` `public` 은 읽지도 쓰지도 않았다(임시 스키마 `test_<hex>` 만; 모든 세션 후 DROP, `python -m app.db.sweep` orphan 0 확인).

# W3 사전 QA (WO-232, 2026-11-27) — QA-D-053~063 종결 판정, 신규 QA-D-064·065

## QA-D-064 (Medium, 화면↔API 불일치 [재현 실백엔드 E2E]) SCR-LABOR-01 은 FARM_MANAGER 에게 하루 환산 시간을 보여 주지도 저장하게 하지도 않는다 — WO-230 으로 API 는 열렸다
- 근거: ADR-0177 결정 5(LABOR_MANAGE 로 정렬, FARM_MANAGER 포함), 화면 명세 SCR-LABOR-01(LABOR_MANAGE), TC-FR-LABOR-07-08(IT, API 는 통과).
- 재현(`tests/frontend/e2e/labor/real/labor.real.ts` 3번째 테스트, `test.fail()` 로 예상 실패 표시): FARM_MANAGER 로 `/labor` 진입 → 단가 추가는 보이나 하루 환산 시간 입력란이 없다(WO-226 화면이 `GET /farm-businesses/{id}`(FM 403)와 ACCOUNT_MANAGE 판정을 그대로 쓴다). 같은 사용자가 `GET /farm-businesses/{id}/labor-settings`·`PATCH`(hours 단독)는 200(같은 파일 2번째 테스트).
- 영향(FARM_MANAGER, SCR-LABOR-01·SCR-WORK-01 인력 정정): 환산 미리보기가 기본 8시간으로 표시되어 실제 설정과 다를 수 있다.
- 담당: frontend-developer(소유 WO-226 화면: 읽기를 `/labor-settings`, 저장 권한을 LABOR_MANAGE 로, 환산 안내 문구). 고쳐지면 3번째 테스트가 통과해 Playwright 가 `test.fail` 위반으로 알리므로 그때 마커를 제거. 상태: Open.

## QA-D-065 (Low, 하네스) `tests/qa` 권한 매트릭스가 병렬 WO-301 의 새 라우트 `PATCH /cost-logs/{cost_log_id}` 의 경로 변수를 해석하지 못해 2건 실패한다
- 재현: `python -m pytest tests/qa/test_permission_matrix.py` → `test_every_guarded_route_allows_exactly_the_seeded_roles`, `test_farm_outsider_is_refused_on_every_guarded_route`: "add a resolver for ['cost_log_id'] to World.ids". WO-232 의 최초 전체 실행에서 발견(W2·WO-230·231 변경과 무관).
- 담당: WO-301 완료 시 qa(World.ids 에 비용 행 시드 추가). 상태: Open(WO-301 종료 후 확인).

## 기존 결함 종결 판정 (WO-232, 독립 재실행 근거)
- QA-D-053: **Closed** — `tests/qa/test_w2_gate.py::test_photo_upload_retry_with_the_same_key_stores_one_photo` xfail(strict) 해제(최초 전체 실행에서 XPASS=strict 실패로 확인), 같은 file_id·새 키·다른 내용 409 단언으로 보강, 신규 TC-FR-WORK-10-19(IT) 통과. 실백엔드: API 재전송 동일 file_id, 키 형식(UUID, 128자 이하) 수용, 129자 400, 그리고 응답 유실을 흉내낸 UI 흐름(서버 저장 후 응답 끊김 → 같은 `Idempotency-Key` 재시도 → 사진 1장, file_id 일치) = TC-FR-WORK-10-20(E2E) 통과.
- QA-D-054: **Closed** — `frontend/src` 에 `fetch(` 직접 호출 없음(`api/index.ts` 의 주입된 전송 함수 1곳뿐, `ApiClient` 가 사용), `offline/transport.ts`·`work_log_admin/files.ts` 는 `postForm`·`getBlob` 사용.
- QA-D-056: **WO-310 이월(Open, Low)** — close-status API 는 WO-310 소관.
- QA-D-057: **Closed(BE)** — TC-FR-WORK-06-18(IT) 통과. 화면의 '취소 포함' 연결은 후속 소규모 FE WO(Open, Info).
- QA-D-058: **Closed** — 실백엔드 FW 정정 모드 2건 통과(본인 일지 정정·사유·이력 / 남의 일지 폼 없음·서버 403), 금액 키는 400 거부·미변경(TC-FR-WORK-07-14(IT), "거부·미변경"으로 정렬). 명세 본문 보강은 설계 후속(Info).
- QA-D-059: **API 종결, 화면은 QA-D-064 로 이월** — TC-FR-LABOR-07-08(IT) 통과(FO·FM 읽기/저장, 다른 역할 403, AUTH-06-04 불변).
- QA-D-061: **Closed** — 같은 3개 요청을 실제 API 에 보내 모의(fake_alignment)와 같은 형태 확인(sync 200+항목 ERROR 403 money_not_allowed, 직접 403, 대조군 SYNCED).
- QA-D-063: **Closed(구조 개선 확인)** — 기본 구성 전체 Playwright 2회 연속 결과는 `results/QA-WO-232.md` 표 참조(재시도 없음).

# W3 백엔드 게이트 (WO-316, 2026-11-29) — 신규 QA-D-066~071, 기존 056·065 종결, 057·064 상태

## QA-D-066 (Low, 명세 충돌 [재현 코드 읽기 + 통합 테스트]) `GET /approvals/pending` 이 판매 권한 없는 역할에 403 — ADR-0063 항목 4 는 "승인 권한이 없으면 빈 목록(403 아님)"
- 근거: ADR-0063 항목 4, API 명세 Core v1.26 §18(권한 "로그인 사용자"), 라우트 린터 R3(NFR-20: 모든 라우트는 권한을 선언). 구현(WO-305)은 `SALES_VIEW` 를 선언해 FW·CO·SA 와 범위 밖 계정이 403, FM·AM 은 빈 목록 200.
- 재현: FIELD_WORKER 토큰으로 `GET /approvals/pending?farm_business_id=<소속 농가>` → 403 PERMISSION_DENIED(ADR 은 200 + 빈 목록). 정보 노출은 없다(403 이 더 엄격).
- 영향(FIELD_WORKER·CONSULTANT, 홈 승인 카드 SCR-HOME-PC-01·모바일 홈): 홈 화면이 승인 대기 호출을 역할 구분 없이 하면 403 을 오류로 표시할 수 있다 → WO-325 가 역할로 호출을 건너뛰거나 403 을 빈 상태로 처리해야 한다.
- 처리: 케이스 SALE-04-05·AUTH-22-13·SETTLE-01-05 를 현행(403 vs 빈 목록 명시)으로 정정하고 이 불일치는 설계 결정 대기. 선택지 (a) ADR-0063 항목 4 를 "판매 권한 없는 역할 403"으로 개정 (b) 라우트를 인라인 권한(NO_PERMISSION_ROUTES 사유 등재, W1 선례)으로 바꿔 빈 목록. 담당: product-planning-manager(결정) → backend-developer. 상태: Open(결정 대기).

## QA-D-067 (Low, 성능 [재현 `tests/qa/test_w3_gate.py::test_profit_summary_statement_count_is_flat_in_the_number_of_sales`]) 손익 요약이 판매 1건당 SQL 2건을 더 보낸다(N+1)
- 근거: QA 헌장(FR-PROFIT-03 롤업의 N+1 점검), `backend/app/modules/profit/service.py` 의 판매 목록 루프 안 `settlement_status_of_sale(conn, sales_log_id)` — 호출마다 판매 범위 조회 1 + 정산 상태 조회 1.
- 재현(측정): 작형 1개에 판매 3건 → profit-summary SQL 21건, 판매 43건 → 101건(판매 40건 추가에 +80). 같은 방식으로 `/cost-logs`, `/cost-logs/summary`, `/sales-logs`, `/harvest-logs`, `/approvals/pending`, `/dashboard/metrics` 는 행 수에 상관없이 일정(±1).
- 영향: 벼 작형의 판매 건수는 보통 수십 건이라 체감은 작으나 작형·필지 롤업(FR-PROFIT-03)을 이 함수로 반복하면 곱해진다. 상한: 판매 N건 × 2.
- 담당: backend-developer(정산 상태를 판매 목록 조회와 한 번에 `LEFT JOIN`/`ANY(:ids)` 로). 고치면 위 xfail(strict) 가 XPASS 로 실패하므로 마커를 제거. 상태: Open.

## QA-D-068 (Medium, CI 게이트 [재현 `python scripts/trace_check.py`]) `trace_check` Core 결함 15건: 낡은 중간 JUnit 3개 + 레벨 접미사가 틀린 TC-ID 10개
- 근거: `scripts/trace_check.py` 는 `reports/**/junit*.xml` 중 이름에 `first`·`before-impl` 이 없고 `/archive` 아래가 아닌 모든 파일을 읽고 "최악 결과 우선"으로 합친다(QA-D-028). W3 구현 WO 가 수정 전 중간 실행을 `first` 없는 이름으로 남겼다.
- 원인 A(5건, FR-WORK-09·AUTH-21·SETTLE-01·04·05 "일부 Failing"): 낡은 중간 실행 `reports/junit-it-close_period.xml`·`junit-it-close_period-only.xml`(WO-310, WO-312 로 고쳐지기 전의 시즌 마감 7건 실패)·`junit-it-settlement-run1.xml`(WO-306 최초 실행). 현재 코드는 같은 테스트가 통과한다(WO-316 최종 실행 `reports/junit-be-final-w3.xml`).
- 원인 B(10건, "정의되지 않은 TC-ID"): WO-308 테스트의 TC-ID 레벨 접미사가 케이스 정의와 다르다 — 케이스는 `PROFIT-01-04(UT)`·`01-07(UT)`·`01-09(UT)`·`04-06(UT)`·`08-06(UT)`·`09-06(UT)`·`06-05(IT)`·`07-05(IT)`·`08-07(IT)`·`09-08(IT)`. 통합 테스트(`tests/backend/integration/profit/test_profit_get.py` 193·216·234·243·268·286·315·330·339·357·370행)는 `-IT` 접미사로 UT 케이스를, 단위 테스트(`tests/backend/unit/profit/test_profit_rules_unit.py` 89·103·112·141·150·164·185·195행)는 `-UT` 접미사로 IT 케이스를 가리킨다.
- 담당: ① 메인 세션(수정 가능 경로 밖): 낡은 JUnit 3개를 `reports/archive-selfreports/` 로 이동(`mv reports/junit-it-close_period.xml reports/junit-it-close_period-only.xml reports/junit-it-settlement-run1.xml reports/archive-selfreports/`) ② backend-developer(WO-308 후속 한 줄 수정): 두 파일의 TC-ID 접미사를 케이스 정의 레벨에 맞춤(케이스 ID 는 불변). 상태: Open — 위 두 조치 후 결함 0 이 되는 것을 qa 가 재계산으로 확인(QA-WO-316 §6: 보정 가정 계산 0건).

## QA-D-069 (Low, 코드 품질 [재현 `ruff check .`]) 저장소 전체 ruff 238건 — W3 테스트(결제·정산) 스타일 규칙 위반 포함
- 재현: `ruff check .` → 238건(`scripts/gen_test_cases.py` 30, `scripts/trace_render.py` 15, 오래된 `docs/**/results/QA-*.py` 일회성 스크립트, `tests/backend/integration/payment` 42·`settlement` 24 의 FURB157(`Decimal("...")` 장황한 표기)·RUF059(쓰지 않는 풀기 변수)·RUF100(불필요 noqa)). `ruff check backend` 와 `tests/qa` 는 0, `mypy app` 0.
- 영향: 기능 영향 없음. `ruff check .` 를 CI 게이트로 삼으면 실패한다(구현 WO 들은 `ruff check backend <자기 테스트 경로>` 를 보고).
- 담당: backend-developer(결제·정산 테스트 파일 `--fix`), 나머지는 일회성 스크립트라 CI 대상에서 제외하는 설정 결정(Gate 5 CI 구성). 상태: Open.

## QA-D-070 (Low, 결합도 [재현 `grep`]) Core 모듈이 Extended 테이블을 필수 조회한다
- 근거: BMD-0018(Core 우선 구현), WO-316 작업 순서 5. `harvest/service.py::committed_quantity` 가 `sales_lot_allocation`·`storage_lot`·`inventory_txn` 을, `sales/service.py`(판매 등록) 가 `storage_lot` 을 `SELECT` 한다(ADR-0055: 저장 로트 있는 작형은 로트 배분 판매). 쓰기·FK·JOIN 의존은 없고, Extended 행 0 이면 합계 0·"로트 없음"으로 정상 동작한다(전 W3 테스트가 이 상태).
- 실패 조건: DDL 001 은 77개 테이블을 한 번에 만들므로 Extended 테이블이 "없는" 배포는 지금 없다. 테이블이 없으면 수확 정정·판매 등록이 42P01 로 실패한다. (이 조건은 임시 스키마가 아니라 `search_path=<schema>,public` 때문에 실제로는 public 테이블로 폴백해 재현할 수 없다 — QA-WO-316 §4 참조.)
- 담당: 없음(수용 가능). Core 만 따로 배포하는 방안이 생기면 `to_regclass` 가드나 Extended 확인 함수로 감쌀 것. 상태: Info/수용.

## QA-D-071 (Info, 설계 관찰) 손익의 순이익은 정산 공제(수수료·운송비·기타공제)를 빼지 않는다
- 근거: FR-PROFIT-01 예시 "총매출 − 총비용 = 순이익", `profit_summary`: 판매 3,000×2,500 = 7,500,000, 정산금액 7,000,000(공제 500,000), 비용 1,000,000 → 순이익 6,500,000(공제 미반영), 받을 금액·입금은 7,000,000. 실현 단가·손익분기만 공제를 반영(ADR 4931행).
- 판단: 명세 문장대로라 결함 아님. 다만 농가가 실제 손에 쥔 금액(정산금액−비용 = 6,000,000)과 순이익이 500,000 다르다. 수수료·운송비를 비용으로 볼지는 설계 결정 필요(product-planning-manager). 상태: Open(결정 대기, Info).

## 기존 결함 종결·갱신 (WO-316, 독립 재실행 근거)
- QA-D-056: **Closed** — `GET /farm-businesses/{id}/close-status` 구현(WO-310), 최종 실행 `close_period` 전 케이스 통과, 마감 월 잠금 20셀 독립 재현(`tests/qa/test_w3_gate.py`) 통과.
- QA-D-065: **Closed** — `tests/qa` 권한 매트릭스에 W3 경로 변수 7종(`cost_log_id`·`allocation_group_id`·`harvest_log_id`·`sales_log_id`·`settlement_log_id`·`payment_log_id`·`close_period_id`) 해석기와 `Idempotency-Key`·close-monthly 본문을 등록, W3 라우트 39개 모두 포함·통과.
- QA-D-057(FE '취소 포함' 연결)·QA-D-064: WO-233 자기보고(모의 E2E·실백엔드 labor 3/3). 이 WO 는 백엔드 게이트라 화면 확인은 WO-329 로 이월(Open→검증 대기). 케이스 LABOR-04-06·07-04 는 ADR-0177 §5 에 맞춰 재지정(정당성 확인: 승인된 결정에 의한 계약 변경이며 비허용 역할 차단 단언은 유지).

## QA-D-072 (Medium, 하네스·CI [재현 2회, 격리 실행] ) 백엔드 전체를 한 프로세스로 실행하면 PostgreSQL 연결이 100개에 도달해 뒤쪽 976건이 설정 오류로 끝난다
- 근거: ADR-0155 정의 완료 기준("최신 JUnit 보고서에서 통과"), WO-316 `pytest tests/backend tests/qa` 전체 실행, 테스트 전략 §10 CI. 이 실행이 한 번에 끝나지 않으면 CI 단일 잡이 W3 이후 항상 빨간색이다.
- 재현: `python -m pytest tests/backend tests/qa -p no:cacheprovider`(다른 DB 사용 없음, 서버 `max_connections=100`) → 약 70% 지점(`settlement` 통합 테스트의 병렬 4요청)부터 `psycopg2.connect` 가 서버의 한국어 오류 메시지(연결 슬롯 소진)를 디코딩하지 못해 `UnicodeDecodeError: 'utf-8' codec can't decode byte 0xb8` 로 실패. 결과 1회차 `reports/junit-first-WO-316.xml`: 3980 통과·3 실패·965 오류, 2회차(`reports/junit-be-final-w3.xml`, 나의 신규 11건 포함): 3981 통과·3 실패·1 xfail·976 오류. 오류가 난 폴더는 두 번 모두 같다(`signup`~`work_plan`, `tests/qa` 일부).
- 관찰: 실행 중 `pg_stat_activity` 가 47 → 59 → 65 개로 단조 증가(앱 계정 약 70%, 관리자 계정 약 30%). 폴더마다 세션 범위 `world` 픽스처가 엔진·관리자 연결을 세션 끝까지 들고 있기 때문으로 추정. 3건 실패(`test_settlement_idempotency` 병렬 새 키 3종, 응답 [409, 409, 500, 500])도 같은 소진 상태에서 나온 500 이며 격리 실행에서는 통과한다.
- 가려지는 것: 연결 오류 메시지가 한국어(cp949) 라 원인이 `UnicodeDecodeError` 로 보인다. 진짜 원인(`too many clients`)을 보려면 `PGCLIENTENCODING`·`lc_messages` 설정이 필요하다. 또 `--tb=auto` 는 실패 프레임의 `kwargs` 를 출력해 **관리자 계정 비밀번호가 JUnit 에 그대로 기록**된다(1회차 파일에서 1,014건 발견·삭제 후 `REDACTED` 로 치환, 이후 실행은 `--tb=short`).
- 영향: 구현자 자기보고는 폴더별 실행이라 통과하지만 Gate 4 전체 재실행·CI 가 실패한다. 병렬 WO 가 늘수록 악화.
- 해결 권고(수정 가능 경로 밖 — backend-developer/메인): ① 폴더 단위 세션 `world` 의 `engine.dispose()`·관리자 연결 닫기를 해당 폴더의 마지막 테스트 뒤에 수행하거나 `pytest -p xdist` 없이 `pytest tests/backend/integration/<폴더>` 를 CI 매트릭스로 쪼갠다 ② 앱 엔진 `pool_size`·`max_overflow` 를 테스트 설정에서 1~2 로 제한 ③ `psycopg2` 접속 실패 메시지가 UTF-8 이 아닐 때의 `UnicodeDecodeError` 를 `RuntimeError("DB connection failed")` 로 바꿔 원인을 보이게 ④ CI JUnit 에는 `--tb=short` 또는 `--no-showlocals` 만 사용(비밀번호 노출 방지; 이전 WO 의 JUnit 도 같은 노출이 있는지 확인 필요 — W3 `first` 파일 외에는 발견하지 못했다). 상태: Open.
- 증거 대체: 이 WO 는 오류가 난 폴더를 별도 프로세스로 다시 실행해(`reports/junit-be-final-w3-b1..b5.xml`) 폴더별 결과를 확보했다(QA-WO-316 §1).

## 종결 기록 (WO-313, 2026-11-30, 자기보고·qa WO-329에서 재확인)
- QA-D-067: 해결(`settlement_statuses_of_sales` 일괄 조회, strict xfail 표식만 제거·단언 유지).
- QA-D-072: 해결(폴더 그룹 전환 시 엔진·관리자 연결 해제, `DB_POOL_SIZE`/`DB_MAX_OVERFLOW`, 연결 실패 메시지 보호). 단일 프로세스 4961 통과.
- QA-D-069: 부분 해결(tests/backend 85건). 잔여 154건은 scripts/·docs/…tools/·ops 일회성 스크립트 — CI 제외 경로 설정으로 처리(자동 승인, 후속).
- 신규 Low: material_stock 테스트가 모듈 상수 TODAY에 의존해 자정 경과 시 실패 → 호출 시점 날짜로 변경(약화 금지), WO-329 qa에서 처리.


## QA-D-073 (Low, 낡은 테스트 [재현 `profit.real.ts` 실백엔드]) WO-327 의 로그인 후 자동 랜딩 변경이 `profit.real.ts`(WO-325)의 두 곳을 깼다 — 홈 `/` 에 "홈 대시보드 열기" 링크가 더는 없다
- 근거: WO-327 은 로그인 직후 PROFIT_VIEW·WORK_LOG_VIEW 보유자를 `/dashboard` 로 보낸다(RESULT-WO-327 §5-5). 같은 WO 는 기존 모의 spec 4개를 고쳤지만 실백엔드 spec `tests/frontend/e2e/profit/real/profit.real.ts` 는 실행하지 않았다("실백엔드 미실행").
- 재현(WO-329, 임시 스키마): `loginAs(page, 'OWNER', '/')` 다음 `page.getByRole('link', { name: '홈 대시보드 열기' }).click()`(25행, 현장작업자 130행)이 90초 대기 후 시간 초과 — 대표·현장작업자 케이스 2건 실패(관리자·회계 케이스는 선행 실패로 미실행).
- 제품은 정상: qa 사본 `tests/frontend/e2e/smoke/smoke_profit.real.ts`(두 줄만 `loginAs(..., '/dashboard')` 로 교체, 나머지 원문 그대로) 4/4 통과(대시보드 수치=API, 분리 승인 카드, FW 금액 요청 0).
- 담당: frontend-developer(WO-325 소유 spec: 두 줄을 `'/dashboard'` 로 바꾸고 클릭 제거; 그러면 사본은 삭제해도 됨). 상태: Open.

## QA-D-074 (Low, 추적성 [재현 `python scripts/trace_check.py`]) WO-314·330 이 제안한 케이스 ID(`NEW-…`)에 `TC-` 접두사가 없어 trace_check 가 세지 못한다
- 근거: ADR-0155(모든 케이스가 JUnit 에서 통과, 테스트 이름에 TC-ID), `scripts/trace_check.py` 의 `TC_ID_RE`(TC-FR-…-NN(UT|IT|E2E)만 인식).
- 현상: `NEW-SETTLE-LIST-01~11`·`NEW-ME-BT-01~03`(백엔드 pytest 마커·함수 이름)·`NEW-SETTLE-LIST-FE-01~04`·`NEW-PREP-FE-01~04`(Playwright 제목)는 통과하지만 어떤 FR 의 케이스로도 집계되지 않는다.
- 조치(WO-329): `test_cases.csv` 에 정식 ID 22행 추가 — 매핑은 아래. 구현 테스트의 이름 변경(수정 가능 경로 밖)은 후속이며, 그때까지 이 22케이스는 "Not Written" 으로 읽혀 FR-SETTLE-03·FR-AUTH-06·FR-AUTH-13 의 Test 상태가 Passing 이 아니다(정직한 상태; 이름만 바꾸면 Passing 으로 바뀐다).
  - `NEW-SETTLE-LIST-01..11` → `TC-FR-SETTLE-03-08..18(IT)` · `NEW-ME-BT-01..03` → `TC-FR-AUTH-13-11..13(IT)` · `NEW-SETTLE-LIST-FE-01..04` → `TC-FR-SETTLE-03-19..22(E2E)` · `NEW-PREP-FE-01..04` → `TC-FR-AUTH-06-09..12(E2E)`
- 담당: backend-developer(`tests/backend/integration/payment/test_settlement_list.py`, `tests/backend/integration/auth/test_auth_me_business_type.py`: 마커와 함수 이름을 TC-ID 로), frontend-developer(`tests/frontend/e2e/settlement/settlement_list.spec.ts` 제목). 상태: Open.

## QA-D-075 (Low, 하네스·CI) 구현자 자기보고 JUnit `junit-fe-WO-327-matrix.xml`(수정 전 중간 실행)이 trace_check 에서 FR-AUTH-04·FR-AUTH-12 를 Failing 으로 만든다
- 근거: `trace_check` 는 이름에 `first`·`before-impl` 이 없는 모든 JUnit 을 "최악 결과 우선"으로 합친다(QA-D-028·068 과 같은 종류). 이 파일의 `TC-FR-AUTH-04-02-E2E`·`TC-FR-AUTH-12-02-E2E` 는 WO-327 이 `page.goto` 세션 끊김을 고치기 전 실행이며, 같은 테스트는 `junit-fe-WO-327-full.xml` 과 WO-329 최초 실행(전체 2121 통과)에서 통과한다.
- 조치 요청(수정 가능 경로 밖, 메인 세션): `mv reports/junit-fe-WO-327-matrix.xml reports/archive-selfreports/` (WO-316 때와 같은 절차). 이 파일을 제외하면 trace_check Core 결함 0(QA-WO-329 §5 계산).
- 상태: Open(메인 세션 이동 대기).

## QA-D-076 (Low, 라우트 중복 [재현 `pytest` 경고 + 코드 읽기]) `GET /equipment/cost-summary` 가 두 모듈에 중복 등록되어 `equipment` 쪽 핸들러가 닿지 않는다
- 근거: WO-329 전체 실행 말미의 FastAPI 경고 "Duplicate Operation ID equipment_cost_summary_api_v1_equipment_cost_summary_get" — `backend/app/modules/cost/router.py:186`(`@trace FR-EQUIP-02, FR-EQUIP-03`, 필터 `equipment_code_id`·`period_from/to`)와 `backend/app/modules/equipment/router.py:75`(`@trace FR-EQUIP-02`, `crop_cycle_id` 필수 검사)가 같은 경로·메서드. `register_module_routers` 가 모듈 이름순으로 포함하므로 `cost` 가 먼저 매칭되어 `equipment` 쪽은 죽은 코드다.
- 영향: 기능 영향은 지금 없음(두 핸들러 모두 `EQUIPMENT_VIEW`, 전체 4990건 통과). 다만 ① 두 본문이 서로 다른 검증(`crop_cycle_id` 누락 시 400 은 equipment 쪽에만)을 가져 어느 쪽이 맞는지 정의가 둘이 되었고 ② OpenAPI 가 중복 operationId 를 내며 ③ 모듈 이름이 바뀌면 동작이 조용히 바뀐다.
- 담당: backend-developer(한 쪽 삭제·통합, 라우트 린터에 "같은 경로·메서드 중복 금지" 규칙 추가 권장 — 가드 우회 없이 정상 구현). 상태: Open.

## QA-D-077 (Low, 추적성 [재현 `python scripts/trace_check.py`]) 횡단 권한 FR(AUTH-03·04·12·19)은 케이스가 모두 통과하지만 운영 코드에 `@trace` 가 없어 BE·FE 가 Not Started 로 남는다
- 근거: ADR-0155(`@trace FR-xxx`, TC-ID, 증거), `trace_check` 는 `backend/`·`frontend/` 소스의 `@trace` 로 BE·FE 상태를 정한다(테스트 폴더는 보지 않음). FR-AUTH-03(별도 승인 권한)·04(현장작업자 금액 비노출)·12(권한 교집합)·19(분리 승인) 는 `tests/**` 에만 태그가 있다(WO-327 `authz_xcut`, 백엔드 `tests/qa`).
- 현상: 케이스 4·5·5·5건 전부 통과(Test=Passing)인데 Overall 이 In Progress 에서 못 나온다(FR-AUTH-03: BE·FE Not Started, 04: BE, 12: BE·FE, 19: BE·FE).
- 조치 제안(코드 수정이라 qa 는 하지 않음): 집행 지점에 한 줄 주석 — 권한 교집합 `backend/app/core/authz*`(AUTH-12), 민감 필드 필터 `backend/app/core/sensitive.py`(AUTH-04), 판매 확정≠정산 확정 판정(AUTH-03·19, `modules/settlement`·`sales`), FE 가드 `frontend/src/shell/access.ts`·`features/*/routes.ts`(AUTH-03·12·19). 동결 파일(`core/**`, `shell/**`)은 메인 세션 승인 후. 상태: Open.

## 갱신 기록 (WO-329, 2026-11-30, 독립 재실행 근거)
- **QA-D-064: Closed** — `labor.real.ts` 3/3 실백엔드 통과(`test.fail` 마커 없음), FARM_MANAGER 가 화면에서 하루 환산 시간을 읽고 저장(WO-233).
- **QA-D-057: Closed** — API(WO-233) + 화면 연결(`work_log_admin/api.ts` `include_cancelled`): 모의 E2E 전체 통과, 실백엔드 `work_log_admin.real.ts` 3/3.
- **QA-D-067: Closed** — `test_profit_summary_statement_count_is_flat_in_the_number_of_sales` 가 strict xfail 이 아닌 정상 테스트로 통과(WO-313, 변이 없이 독립 실행 4990 통과).
- **QA-D-072: Closed** — `pytest tests/backend tests/qa` 단일 프로세스 4990 통과·0 실패·0 오류(52분 38초), 연결 소진 없음(오류 0; 점검 시점 `pg_stat_activity` 7~9개). `--tb=short` 로 실행해 JUnit·로그에 연결 문자열·비밀번호가 없음을 문자열 검색으로 확인(`postgresql://`·`JWT_SECRET`·`DATABASE_URL=` 0건).
- **QA-D-069: Partial 유지** — `ruff check tests/qa`·`ruff check backend` 0. 잔여는 일회성 스크립트(`scripts/`, `docs/**/results/QA-*.py`)라 CI 제외 경로 결정(Gate 5).
- **QA-D-068: Closed(조건)** — `trace_check` 결함 0(낡은 JUnit `junit-fe-WO-327-matrix.xml` 제외 시; QA-D-075 로 이관).
- **QA-D-049: Open(Info) 갱신** — W3 목록 API 는 `limit`(기본 100, 최대 500)·`offset`·`total` 을 가진다(정산 목록 독립 확인 `test_w3_final_gate`: 501 은 400/422). W2 목록(`/work-logs`·`/work-plans`·`/crop-cycles`)은 여전히 한도 없음, 화면(비용 등)은 `limit=500` 한 번만 읽고 500건 초과 시 `total` 과 달라진다(W5 부하 점검 WO-504 에서 확인).
- **QA-D-055: Open 유지** — 작업일지 관리자 화면 전용 권한 코드 없음(사이드바 규칙 `SCR-WORK` = `WORK_PLAN_UPDATE` 대용). W3 에서 같은 대용이 늘지 않았음(SCR-COST·SALE·SETTLE·PROFIT·CLOSE·HARV 는 각자 전용 권한 코드).
- **QA-D-066: Open(설계 결정 대기)**, **QA-D-071: Open(설계 결정 대기)** — 서버 값 그대로 화면 표시(WO-325), 화면 변경 없이 결정 후 서버만 바뀜.
- **QA-D-070: Info/수용** 유지.


## QA-D-078 (Low, 설계 결합 [재현 `tests/qa/test_w4_static.py::test_core_code_imports_an_extended_module_only_where_the_allow_list_says`]) Core `approvals/sources.py` 가 Extended 모듈 3개를 import 한다 — ADR-0180 §1 의 예외 2건에 없다
- 근거: ADR-0180 §1 "Core→Extended 의존 예외는 두 건만 허용(① sales 로트 훅 ② profit·dashboard loss_factors)", BMD-0018(Core 는 Extended 없이 완결), WO-416 필수 점검 1. W4_ORDER 의 '공유 파일 예외'(406→408→403, `sources.py` 에 소스 함수 1개+`_SOURCES` 1줄)는 이 import 를 허용했지만 ADR 의 허용 목록에는 오르지 않았다.
- 현상: `backend/app/modules/approvals/sources.py:17` 이 `from app.modules import close_period, pest_ai, quality_change, sales_confirm, settlement, storage_disposal` 로 모듈 로드 시점에 Extended 3개를 가져온다. sales·profit·dashboard·harvest 는 훅이라 Extended import 가 0 이지만(정적 확인), approvals 는 3개 패키지가 없으면 앱이 기동하지 않는다 — 데이터(행 0) 수준의 NULL-safe 는 성립(전체 Core 테스트가 Extended 행 0 스키마에서 통과)하나 코드 수준의 "Core 단독 기동"은 아니다.
- 영향: Low. 앱은 항상 전 모듈을 싣고(라우터 자동 로드) 단일 import 지점 가드(`test_the_approval_list_has_a_single_import_point…`)가 한 파일로 가둔다. 문서와 현실이 다른 점이 위험이다.
- 권고(설계 후속, 메인 세션): ADR-0180 §1 에 '③ approvals 승인 소스 3건(허용 목록 = 이 3개 패키지, 단일 import 지점)' 을 추가하거나, 훅 방식(`register_approval_source`)으로 바꿔 Core 의 import 를 0 으로 만든다. 현재 정적 검사는 허용 목록을 정확히 이 3개로 고정해, 4번째가 늘면 실패한다. 상태: Open(Info/Low).

## QA-D-079 (Medium, 회귀 [재현 최초 실행 `reports/junit-first-WO-416-be.xml`]) WO-412(DDL 29) 가 `TC-FR-MASTER-08-06` 을 깼다 — 비용 항목 시드가 14 → 15(LAND_RENT_COST)
- 근거: ADR-0155(정의 완료 = 모든 케이스 통과, 빨강은 빨강), ADR-0181(DDL 29 가 `LAND_RENT_COST` 코드 1행 추가), WO-412 §③(자기보고: "변경 단언 3곳 — `test_db_schema_cases` 만 수정", 폴더 회귀 목록에 `master_code` 없음).
- 재현: `python -m pytest tests/backend/integration/master_code/test_master_code_details.py -k test_seed_has_10_rice_growth_stages_and_14_cost_items` → `assert len(items) == 14` 가 `15 == 14`(`tests/backend/integration/master_code/test_master_code_details.py:369`). 임시 스키마는 001+004~029 를 모두 적용하므로(`migrate.apply_all`) 항상 15.
- 영향: Core FR-MASTER-08 의 Test 가 Failing 으로 바뀌어 `trace_check` 가 Core 결함을 보고한다(Done 이던 FR 의 상태가 내려간다). 운영 `farm_db` 에는 DDL 29 가 아직 없으므로(Gate 5) 제품 결함이 아니라 테스트 기대값의 낡음이다 — 단언을 15 로 올리는 것이 아니라 "시드 14 + DDL 29 의 LAND_RENT_COST 1" 임을 주석으로 남겨 갱신해야 한다(약화 아님, ADR-0181).
- 담당/조치: backend-developer(소규모 WO). qa 는 `tests/backend` 를 고치지 않는다(WO-416 수정 가능 경로 밖). 고친 뒤 `master_code` 폴더 재실행 → `trace_check --write` 로 Test 복구. 상태: Open.

## QA-D-080 (Medium, 회귀 [재현 최초 실행]) WO-413(승인 대기 목록 소속 구성원 200) 이 `authz_xcut` 교차 테스트를 깼다 — `TC-FR-AUTH-12-01`·`TC-FR-AUTH-12-04`
- 근거: ADR-0063 항목 4·ADR-0180 §3(비권한자의 `GET /approvals/pending` 은 빈 목록), RESULT-WO-413 §③(수정한 기존 단언 6곳)·§④.
- 재현: `python -m pytest tests/backend/integration/authz_xcut/test_xcut_intersection.py::test_every_w3_route_allows_exactly_the_roles_the_seed_grants` → `FIELD_WORKER|CONSULTANT|SYS_ADMIN GET /api/v1/approvals/pending: expected 403 PERMISSION_DENIED, got 200`(`test_xcut_intersection.py:71`). WO-413 은 같은 폴더의 `test_xcut_fw_sensitive.py` 는 고쳤지만 `test_xcut_intersection.py` 는 놓쳤고, 자기보고 "회귀 1,502 통과" 의 실행 범위에 `authz_xcut` 이 없었다.
- 영향: Core FR-AUTH-12(권한 교집합) 의 Test Failing. 이 라우트는 권한 매트릭스의 `MEMBERSHIP_ONLY` 예외(tests/qa, WO-416 에서 등재)와 같은 규칙으로 판정해야 한다: 소속 구성원 7역할은 200+빈 목록, 타 농가·무소속 403.
- 담당/조치: backend-developer(같은 소규모 WO). 기대 목록에서 이 라우트를 "소속 구성원 200" 으로 옮기고, 타 농가 403 단언은 유지. qa 대체 증거: `tests/qa/test_permission_matrix.py`·`test_w4_gate.py::test_the_pending_list_is_membership_only…` 통과. 상태: Open.

## QA-D-081 (Medium, 하네스·추적성 [재현 최초 실행]) `authz_xcut` 의 현장작업자 금액 키 전수 검사가 W4 라우트를 해석하지 못해 실패한다 — `TC-FR-AUTH-04-01`·`TC-FR-AUTH-04-04`
- 근거: FR-AUTH-04(현장작업자 응답에 판매단가·입금액·손익 없음, 응답 본문 재귀 검사), ADR-0176, WO-416 필수 점검 6. 이 테스트는 "시드가 FIELD_WORKER 에 허용하는 모든 라우트"를 호출하는데 경로 파라미터를 `fw_scene` 해석기로 채운다.
- 재현: `…/test_xcut_fw_sensitive.py::test_no_route_a_field_worker_may_call_returns_a_money_key` → `add resolvers: [GET /api/v1/disaster-logs/{disaster_log_id}, … growth-observations/{observation_id}, pest-logs/{pest_log_id}, storage-lots/{storage_lot_id}, inventory-txns/{inventory_txn_id}, ai-responses/{response_id} …]`(W4 라우트 약 20개, `tests/backend/integration/authz_xcut/xcut_fixtures.py` 의 해석기가 W3 까지만 있음).
- 영향: FR-AUTH-04 의 횡단 증명이 W4 이후 빨강이고, W4 라우트의 FW 금액 비노출은 이 케이스로는 증명되지 않는다. 대체: `tests/qa/test_w4_gate.py::test_field_worker_gets_no_money_key_from_any_w4_endpoint_and_is_refused_when_sending_money`(독립 재귀 검사, 통과) — 케이스 대체가 아니라 임시 증거이며 `TC-FR-AUTH-04-01/04` 는 해석기 추가 후 통과해야 한다.
- 담당/조치: backend-developer(QA-D-079·080 과 같은 소규모 WO): W4 경로 파라미터 해석기 추가(각 RESULT-WO-401~411 §⑥ 레시피; FW 본인 기록은 `created_by`=FW). 상태: Open.

## QA-D-082 (Low, 명세-구현 불일치 [재현 `test_w4_gate.py::test_the_pending_list_is_membership_only…`]) 폐기 승인 대기 항목의 `type` 값이 `STORAGE_APPROVE` 다 — API 명세 Extended·ADR-0180 §3 은 `STORAGE_DISPOSAL`
- 근거: ADR-0180 §3("승인 대기 type 은 명세 값"), API 명세 Extended v1.10 §10(`type=STORAGE_DISPOSAL`), W4_ORDER 불일치 5(기존 값 우선·별칭 허용 — 후행 ADR 와 충돌).
- 현상: 쿼리 필터 `type=STORAGE_DISPOSAL`·`DISPOSAL`·`STORAGE_APPROVE` 는 모두 받아들이지만(WO-413 별칭), 응답 항목의 `type` 은 `STORAGE_APPROVE` 이고 `QUALITY_APPROVE`·`PEST_DISEASE_APPROVE` 와 같은 접미사 규칙을 따른다.
- 영향: Low(WO-425 FE 가 값을 그대로 쓰면 영향 없음). 문서만 맞추면 되는 문제 — API 명세 Extended 에 응답 값이 `STORAGE_APPROVE` 임을 쓰거나(권장: 승인 대기 `type` 6값은 ADR-0063 항목 2 와 일치) ADR-0180 §3 문구를 정정. 상태: Open(설계 후속).

## QA-D-083 (Info, 사용성·중복 제출 [재현 임시 프로브, `reports/` 미보관]) 확장 모듈의 등록 POST 는 같은 본문을 두 번 보내면 두 건이 생기고, 시장위험 HIGH 는 알림도 두 번 나간다
- 근거: API 명세 Core §0.5.3·ADR-0059(Idempotency-Key 는 금전·승인 API 만), ADR-0065(생육·병해충·재해·폐기 등록은 온라인 전용 — 오프라인 재전송 없음). 즉 현재 설계가 막는 일이 아니다.
- 현상(최초 확인): 같은 본문 연속 2회 → 생육조사 201·201, 병해충 201·201, 재해 등록(사진 multipart)은 확인하지 않음, 폐기 요청 201·201(승인 대기 2건), 시장위험(HIGH) 201·201 + 알림 3건×2.
- 영향(모바일 현장작업자·SCR-GROW-M-01·SCR-PEST-M-01·SCR-DISASTER-M-01·SCR-STORE-M-01): 불안정 망에서 응답 유실 후 재탭하면 중복 기록, 폐기 요청은 승인자가 두 건을 따로 본다(승인 시 잔량 재검사로 과다 차감은 막힘 — `test_parallel_approvals_never_double_process…`), 시장위험은 SM·FM·FO 가 같은 알림을 두 번 받는다.
- 제안(결정 필요 — 설계 후속, FE WO-421~427 이 먼저 반영할 수 있음): ① 화면 저장 버튼 진행 중 비활성(FE 즉시 가능) ② 폐기 요청·시장위험 등록에 `Idempotency-Key` 적용(ADR-0059 §0.5.3 확장) ③ 동일 내용 단시간 중복 방어(판매 10분 규칙과 같은 방식). 합격 기준이 정의되어 있지 않아 결함이 아니라 후속 설계 항목이다. 상태: Open(Info).

## QA-D-084 (Info, 합격 기준 미정의 [코드 읽기 `data_source_ext/service.py::assert_selectable`]) 검토 대기(PENDING_REVIEW)·제한 사용(RESTRICTED_USE) 출처도 시장가 출처로 선택할 수 있다
- 근거: ADR-0002(라이선스 제한 외부 데이터는 출처·검토 상태 표시, MVP 시장가는 수기 입력), FR-DATASRC-02·FR-RISK-03, 케이스 `TC-FR-DATASRC-02-07`("사용 금지 출처는 선택 목록에서 제외").
- 현상: `assert_selectable` 은 PROHIBITED 만 400 으로 막고 PENDING_REVIEW·RESTRICTED_USE·APPROVED 는 통과(`test_only_a_prohibited_source_cannot_be_chosen…` 가 현 동작을 고정). RESTRICTED_USE 의 정의("개발·제한 활용만 가능")와 PENDING_REVIEW 의 운영 사용 가능 여부는 ADR·PRD 어디에도 합격 기준이 없다.
- 확인한 것: 자동 수집 경로는 없다 — Extended 모듈 전체와 `data_source` 가 HTTP 클라이언트·소켓·스케줄러를 import 하지 않음(정적 검사 통과), 가격은 수기 입력(`price_source` 문자열 + `price_source_id`)뿐.
- 권고(제품 기획/사용자 결정): 운영 데이터에 RESTRICTED_USE 를 쓸 수 있는지, PENDING_REVIEW 출처의 시장가 기록에 경고 배지를 강제할지 정의. 정의 전까지 FE 는 `source.review_status` 배지를 항상 표시(DATASRC-02-07). 상태: Open(Info).

## QA-D-085 (Low, 성능 [재현 `tests/qa/test_w4_gate.py::test_the_four_known_n_plus_one_lists_become_flat`, strict xfail]) 생육조사·병해충·재해·시장위험 목록이 반환 행마다 SELECT 를 1건씩 실행한다(N+1)
- 근거: QA 헌장(성능 — N+1 은 "느리다" 라고 하기 전에 원인을 지목), W3 선례(QA-D-067 profit-summary 판매당 SQL, WO-313 에서 해결), 테스트 전략 §NFR(목록 응답 시간은 W5 WO-504 에서 측정).
- 재현: 작형 1개에 각 기록 2건 → 42건으로 늘려 목록 호출의 SQL 문 수를 센다(`sqlalchemy before_cursor_execute`): `GET /growth-observations` 12 → 52, `GET /pest-logs` 11 → 51, `GET /disaster-logs` 11 → 51, `GET /market-risks` 12 → 52 — 행 40개 증가에 문 40개 증가(행당 정확히 1건). 같은 조건에서 품질·로트·사건·승인 대기·손익·대시보드 등 나머지 12개 목록·집계는 평탄(+1 이내).
- 원인(코드): `growth/service.py:527` `items = [_present(_view_row(conn, i)) for i in ids]`, `pest/service.py:354`·`disaster/service.py:334` 같은 형태(id 목록을 먼저 뽑고 행마다 `_view_row` 로 다시 SELECT), `market_risk/service.py:222` `_present` 가 행마다 `source_object(conn, price_source_id)` 를 호출. 사진은 일괄 조회(`photos.live_by_observation`)라 문제가 아님.
- 영향: 기본 `limit` 100(최대 500)이라 한 화면 호출이 최대 약 100~500 문장 — 모바일(SCR-GROW-01·SCR-PEST-01·SCR-DISASTER-01·SCR-RISK-01 의 PC 목록) 지연 요인. 정확한 시간은 W5(WO-504)에서 측정해야 하며 정확성 결함은 아니다.
- 권고(backend-developer): 목록 SQL 에서 `_VIEW_SQL` 을 `WHERE id = ANY(:ids)` 한 번으로 실행하고 출처 4키는 `data_source_ext` 에 일괄 조회 공개 함수(`source_objects(conn, ids)`)를 추가해 한 번에 가져온다. 고치면 위 strict xfail 의 표식을 제거(strict 라 예기치 않은 통과는 실패로 알려줌, ADR-0155). 상태: Open(Low).

## QA-D-086 (Low, 린트 회귀 [재현 `ruff check backend tests`]) W4 구현 파일 3곳이 `ruff` 위반이다 — 구현자 자기보고 "ruff 0" 이후에 생긴 변경
- 근거: WO-401~411 검증 명령 `ruff check .`(자기보고는 변경 모듈·폴더 범위), ADR-0155.
- 현상: `backend/app/modules/market_risk/service.py:132` E501(124 > 120 자; WO-412 의 DDL 29 열 기준 변경 구간), `tests/backend/integration/storage/test_storage_transactions.py:405` RUF015, `:634` I001(import 정렬). mypy 는 319 파일 0.
- 영향: Low(동작 없음). CI 린트가 붉어진다.
- 조치(backend-developer, QA-D-079~081 소규모 WO 에 함께): 한 줄 분리·`next(...)`·import 정렬(`ruff --fix` 1건). qa 는 허용 경로 밖이라 고치지 않았다. 상태: Open.

## 갱신 기록 (WO-416, 2026-12-03, 독립 재실행 근거)
- **QA-D-066: Closed** — `GET /approvals/pending`: 소속 구성원(FW·CO·SA 포함) 200+빈 목록, 타 농가·무소속 403, 무토큰 401(`test_the_pending_list_is_membership_only…`, 권한 매트릭스 `MEMBERSHIP_ONLY`, 변이 M13 탐지). 케이스 5행(SALE-04-05·AUTH-22-13·SETTLE-01-05·QUAL-04-13·STORE-04-14)을 같은 문구로 정정. 단 이 변경이 `authz_xcut` 교차 테스트를 깬 것은 QA-D-080 으로 따로 추적.
- **QA-D-070: Info/수용 유지** — Core SQL 이 Extended 테이블을 읽는 곳은 2곳(harvest `committed_quantity`·sales `_has_live_lot`)으로 고정(정적 테스트), 쓰기 0.
- **QA-D-071: Open(설계 결정 대기)** 유지(W4 와 무관). **QA-D-055: Open 유지**(W4 에서 대용 권한 코드 증가 없음: GROWTH·PEST·DISASTER·QUALITY·STORAGE·MARKET_RISK·DATA_SOURCE 모두 전용 코드).
- **QA-D-072: 계속 Closed** — 단일 프로세스 7,096건(최초)·7,138건(최종) 모두 연결 소진·설정 오류 0(오류 0). `--tb=short`, JUnit·로그에 `postgresql://`·`JWT_SECRET`·`DATABASE_URL=` 0건.
- **QA-D-077: Open 유지**(횡단 권한 FR 의 `@trace`, W4 범위 밖).
- **QA-D-074: 신규 발생 없음** — W4 구현 테스트에 `NEW-*` 이름 없음(W3 의 낡은 docstring 2건만).
- **QA-D-069: Partial 유지** — `ruff check tests/qa` 0, `ruff check backend tests` 는 W4 구현 파일 3건(QA-D-086), 저장소 전체 `ruff check .` 의 나머지는 일회성 스크립트(`scripts/`·`docs/**/QA-*.py`).

## QA-D-087 (Low, 추적성 [재현 `python scripts/trace_check.py --write` 후 FR-QUAL-05·06 의 BE_Status]) FR-QUAL-05·FR-QUAL-06 의 구현에 `@trace` 태그가 없어 BE 가 Not Started 로 남는다
- 근거: ADR-0155(`@trace FR-xxx`·TC-ID·증거), `trace_check` 는 `backend/` 소스의 `@trace` 로 BE 상태를 정한다(QA-D-077 과 같은 유형).
- 현상: WO-405 의 케이스 FR-QUAL-05(6건)·FR-QUAL-06(7건)은 전부 통과(`TC-FR-QUAL-05-*`·`06-*`)인데 `backend/app/modules/quality/` 에 `@trace FR-QUAL-05`·`FR-QUAL-06` 줄이 없어(본문에 FR 번호 언급만 있음) 매트릭스 BE 가 Not Started, Overall Not Started. 나머지 Extended 27 FR 은 BE Done(In Progress).
- 조치(backend-developer, 주석 1~2줄): 상품화율·불량률 KPI(FR-QUAL-05)·등급 기준 DRAFT 확정 전 판정 미사용(FR-QUAL-06)의 집행 지점(`quality/service.py` KPI 계산·`rules.py` 등급 검증)에 `@trace FR-QUAL-05`·`@trace FR-QUAL-06` 한 줄씩. 상태: Open.

## QA-D-088 (Medium, 화면-서버 형태 불일치 [재현 `tests/qa/test_w4_smoke.py::test_s2_*`(서버 응답 형태) + `frontend/src/features/profit/types.ts::parseLoss` 에 같은 키를 넣은 계산]) SCR-PROFIT-01 의 손실 요인 표시가 서버의 실제 `loss_factors` 객체를 읽지 못한다 — 영문 키 이름이 그대로 보이고 수량에 "원"이 붙는다
- 근거: FR-DISASTER-02(재해 기록을 손익분석 손실 요인으로 연결)·FR-STORE-03(감모·폐기 수량 손실로 손익 반영)·ADR-0055(`loss_factors` 는 표시만, 순이익 불변)·ADR-0180 #1(WO-407 이 손익에 배선)·WO-429 보충 4 항("SCR-PROFIT-01 의 `loss_factors` 표시가 어느 W4 FE WO 에도 없다 — 케이스·명세 대비 표시 여부 확인").
- 현상: 서버(WO-407 `storage.loss_factors_for_profit`)는 활성 로트 또는 재해 기록이 있으면 `loss_factors` 를 **객체** `{storage_loss_qty, storage_loss_amount, unit_cost_per_kg, disaster_estimated_loss_amount, disaster_is_estimate}` 로 보낸다(없으면 `[]`; qa 가 `test_w4_smoke.py` s2 에서 `isinstance(lf, dict)` 와 `disaster_estimated_loss_amount == 750000`·`disaster_is_estimate is True` 로 확인). 화면(`ProfitPage.vue` + `types.ts::parseLoss`)은 이 객체를 `Object.entries` 로 풀어 키 이름을 라벨로 쓴다. 같은 5개 키를 `parseLoss` 에 넣은 결과: `[{label:"storage_loss_qty",amount:50},{label:"storage_loss_amount",amount:90000},{label:"unit_cost_per_kg",amount:1800},{label:"disaster_estimated_loss_amount",amount:750000},{label:"disaster_is_estimate",amount:null}]` → 화면은 "storage_loss_qty 50원"(수량이 원 단위), "disaster_is_estimate"(값 없는 불리언 키)를 보여 준다. 또 안내 문구는 여전히 "저장·재해 손실은 Extended 단계에서 활성화됩니다"이고 '저장 손실 보기' 버튼은 항상 비활성이다(WO-428 은 '재해 손실 보기' 링크만 연결).
- 모의 테스트가 못 잡은 이유: `fakeProfit.ts`·`profit_screen.spec.ts` 는 서버가 보내지 않는 **목록 형태**(`[{type,label,amount}]`)만 쓴다. 모든 모의 케이스가 통과하고 실백엔드 profit 스펙(`smoke_profit.real.ts`)은 로트·재해가 없는 작형이라 `[]` 만 본다.
- 영향: 로트·재해를 기록한 모든 작형의 손익 화면(FARM_OWNER·FARM_MANAGER·SALES_MANAGER·ACCOUNT_MANAGER). 순이익 값은 서버 그대로라 금액 오류는 없지만 FR-DISASTER-02·FR-STORE-03 의 "손익분석에 연결" 인수 기준을 화면에서 충족하지 못하고, 수량이 원으로 표시되는 오표시가 있다. 현장작업자는 PROFIT_VIEW 가 없어 영향 없음.
- 담당/조치: frontend-developer(features/profit: `parseLoss` 를 5개 알려진 키 → 한국어 이름·단위(kg/원)·추정 표시로 바꾸고 목록 형태도 계속 허용, 안내 문구 갱신, 객체 형태 모의 응답 케이스 추가) + 설계 후속(API 명세 Core·Extended 의 `loss_factors` 응답 형태를 객체로 확정 — 현재 Core v1.26 예시와 구현 형태 불일치 가능). qa 가 케이스 2건을 추가(`TC-FR-DISASTER-02-08(E2E)`·`TC-FR-STORE-03-08(E2E)`, 의도적으로 테스트 없음 → 두 FR 은 FE 가 통과시킬 때까지 Done 불가). 상태: Open.

## QA-D-089 (Info, 추적성·증거 공백 [확인 `reports/junit-first-WO-4*.xml`]) 일부 W4 WO 의 구현 전 실패(test-first) 증거가 부분적이다 — 수용
- 근거: ADR-0155(테스트 먼저, 구현 전 실패 JUnit), WO-429 qa 공통(`junit-first-WO-42x.xml` 존재·실제 실패 확인).
- 현상: FE WO-421~428 은 E2E 선실패 JUnit 이 모두 있고 실제로 실패했다(WO-421 108건 중 108 실패·오류, 422 140 중 140, 423 120 중 120(오류), 424 166 중 166(오류), 425 152 중 152(오류), 426 58 중 44, 427 134 중 124, 428 284 중 19). 단위 선실패 JUnit 은 421~425·427 에 있으나(실패 1~3건 규모) **WO-426·WO-428 은 단위 선실패 JUnit 이 없다**(WO-428 RESULT 는 E2E 선실패로 대체한다고 기록). 백엔드는 WO-416 §1 에 기록된 대로 WO-412(DDL 29)에 선실패 JUnit 이 없고 WO-414 는 N+1 건만 있다.
- 영향: Info(구현 약화 없음, 케이스는 최종 JUnit 에서 모두 통과). 상태: 수용(WO-416 §1 과 같은 판정).

## WO-429 종결·상태 갱신 (2026-12-04, 독립 재실행)
- **QA-D-079: Closed** — `TC-FR-MASTER-08-06` 포함 단일 프로세스 최초 실행 7,141건 중 실패 1건(아래), 이 항목 통과.
- **QA-D-080·081: Closed** — `authz_xcut` `TC-FR-AUTH-04-01/04`·`AUTH-12-01/04` 통과.
- **QA-D-082: Closed(구현·qa 정정)** — 승인 대기 응답 `type` 은 `STORAGE_DISPOSAL`(ADR-0180 §7). `tests/qa/test_w4_gate.py:637` 의 기대(`STORAGE_APPROVE`)가 최초 실행의 유일한 실패였고 qa 가 `STORAGE_DISPOSAL` 로 정정(입력 별칭 3종 수용 단언은 그대로, 원문은 QA-WO-429 부록). 남은 문서 정렬(ADR-0063·Core 명세 표기)은 설계 후속.
- **QA-D-083: Open(설계 후속)** — FE 쪽 완화: 전 Extended 폼에 진행 중 비활성이 있고 생육·병해충 모바일은 더블탭 1회 테스트가 있다(`growth_mobile.spec.ts`·`pest_mobile.spec.ts`). 재해·시장위험 등록·폐기 요청 모바일에는 더블탭 테스트가 없다 — 서버 중복 방어(Idempotency-Key 확장) 결정 전까지 FE 더블탭 케이스 추가를 권고.
- **QA-D-084: Open(합격 기준 미정의)** — FE 는 PENDING_REVIEW·RESTRICTED_USE 출처를 선택 가능+안내 문구로 구현(SourceBadge 가 검토 상태를 상시 표시). 기준 정의 전에는 결함으로 판정하지 않음.
- **QA-D-085: Closed** — strict xfail 표식 제거 후 `test_the_four_known_n_plus_one_lists_become_flat` 통과.
- **QA-D-086: Closed** — `ruff check backend tests` 0건, `mypy app` 319 파일 0건(`reports/first-run-WO-429-ruff.log`·`mypy.log`).
- **QA-D-087: matrix 확인은 `trace_check --write` 결과(QA-WO-429 §5)에 기록** — 코드에 `@trace FR-QUAL-05/06` 반영 여부.
- **QA-D-078: Closed** — `test_w4_static.py` 11건 통과(ADR-0180 §6 보완: approvals/sources.py 가 단일 import 허용 지점).
- **QA-D-066: Closed 유지**, **QA-D-072: 계속 Closed** — 단일 프로세스 7,141건(최초)·최종 재실행 모두 연결 소진·설정 오류 0, JUnit·로그에 접속 문자열·`JWT_SECRET` 0건(문자열 검색).
- **WO-414 이후 남은 3건의 판정**: ① `test_w4_gate.py:637` = 위 QA-D-082 후속(qa 정정 완료) ② `test_w2_gate` 의 `/files` FW 403 2건 — **단일 프로세스 전체 실행(최초·최종)에서 재현되지 않았다**. 원인은 코드 읽기에 의한 가설이며 재현으로 확인하지 못했다: 전역 파일 소유 확인 등록부(`core/files.py::register_file_owner_check`)를 `tests/backend/integration/files/conftest.py:81-83` 과 `work_log_photo/test_work_log_photo.py:432` 가 `clear_file_owner_checks()` 로 비우므로, 그 뒤 등록이 복원되지 않은 순서에서는 소유 확인 없이 `/files/{id}` 가 "서빙 안 함"으로 응답한다(`core/files.py` 모듈 설명). 폴더 부분 실행 순서에서만 나타나는 **테스트 격리 위험(Info)** 으로 기록하고 결함 번호는 부여하지 않는다 — 권고: 해당 conftest 가 종료 시 등록부를 원상 복원(backend-developer, 소규모).

## WO-501 결함 (2026-12-04, 삭제 금지·정정/취소 사유 전수 — 코드는 수정하지 않음, 모두 strict xfail 로 고정, 최초 실패는 `reports/junit-first-WO-501.xml`(`--runxfail`)에 보존)
- **삭제 금지 판정(릴리스 차단 항목)**: 변경 라우트 140개 중 DELETE 는 `DELETE /me/push-subscriptions/{id}` 1건(ADR-0086·0019, `is_active=false` 만 기록, 행 유지 확인)뿐이다. 앱 코드의 `DELETE FROM`·`.delete(` 는 `core/idempotency.py` 의 `idempotency_key` 2곳(ADR-0157)뿐이고 DB 권한도 `idempotency_key` 1개 테이블에만 DELETE 가 있다. **위반 없음** — High 삭제 결함 0건.

## QA-D-090 (Medium, 명세 내부 충돌 [재현 `tests/backend/integration/xcut_audit/test_corrections_extra.py::test_correction_without_reason_is_400`, strict xfail]) 정정 4개 라우트가 사유 없이 200 으로 정정된다
- 근거: FR-AUTH-25("업무 기록의 모든 정정·취소에 사유 입력 필수, 변경 전/후 값을 감사이력에 기록")·API 명세 Core v1.26 §0 "정정 공통 규칙: 요청 본문에 `reason`(필수)" vs 같은 명세의 엔드포인트 표 행(`PATCH /lease-contracts/{id}`·`PATCH /work-plans/{id}`·`PATCH /crop-cycles/{id}`·`PATCH /fields/{id}`(소유자 변경 외))에는 `reason` 이 없다 → 두 문장이 충돌해 합격 기준이 하나로 정해지지 않았다.
- 현상: 네 라우트 모두 `reason` 없이 호출하면 200 이고 데이터가 바뀐다(`TC-FR-AUTH-25-196`(임대차)·`-197`(작업계획)·`-200`(작형 목표)·`-201`(필지)). 임대차는 `audit_log` 를 남기되 `reason=NULL` 로 기록한다(`field/service.py::update_lease`). 작업계획은 `work_plan_history` 에만 남고 사유 열이 없다.
- 영향: FARM_OWNER·FARM_MANAGER, SCR-FIELD-01/02·SCR-PLAN-01/02·SCR-CYCLE-01·임대차 화면. 정정 사유 추적(FR-AUTH-25)이 이 4종에서는 비어 있다. 금액·수량 필드는 아니다.
- 담당/조치: **PPM·사용자 결정**(권장안 A: 명세 표 4행에 `reason(필수)` 추가 + 구현 — FR 문구 그대로; 대안 B: FR-AUTH-25 의 대상에서 계획·계약 속성 정정을 제외하는 명시). 결정 후 backend-developer 수정 WO(B-3) 가 `reason` 필수화 + 감사 사유 기록, 이 strict xfail 4건의 표식 제거. 상태: Fixed(WO-436, 2026-12-04; ADR-0182 결정 1 권장안 A — 서비스 맨 앞 `require_reason`, 임대차 PATCH 에 `reason` 추가, 감사에 사유 기록, xfail 4건 통과, 기존 W1·W2 테스트 PATCH 본문에 reason 추가(RESULT-WO-436 기록)). qa 재검증 대기. 프런트 4폼 사유 입력은 WO-437.

## QA-D-091 (Medium, 미구현 교체 [재현 `tests/backend/integration/xcut_audit/test_derived_columns.py` 의 strict xfail 4건]) DDL 29 열 4개가 만들어졌지만 W3 코드는 여전히 파생·대체 방식을 쓴다
- 근거: ADR-0181 결정 2("기존 파생 방식은 DDL 29 적용 후 열 기준으로 교체하되 별도 WO 에서, 회귀 포함")·결정 3(`evidence_photo.description` 서비스 반영), ADR-0178 §5. PPM-W5-issue 후속 표 B-1.
- 현상(임시 스키마 001+004~029, 열은 존재): ① 입금 정정·취소 후 `payment_log.updated_at` 이 갱신되지 않고 `updated_by` 는 NULL(응답 토큰은 감사 시각 파생) ② `sales_log.sales_channel_name` 은 저장되지 않아 POST 응답에만 나오고 목록 조회에는 `null` ③ `POST /cost-logs` 의 `equipment_code_id` 는 `cost_log.equipment_code_id` 열이 비고 `source_table='equipment_code'` 로 대체 ④ 재해 증빙 사진 `description` 은 `evidence_photo.description` 에 저장·조회되지 않음. 현재 동작(응답 토큰 필요·낡은 토큰 409·OTHER 채널 명칭 필수·응답에 장비 id·증빙 업로드)은 회귀 방지용 일반 테스트 4건으로 고정했다.
- 영향: 기능 오류 아님(대체 동작이 명세 결과를 만든다). 단 기존 값 호환·집계가 열 기준으로 바뀌면 회귀 위험이 있어 테스트를 먼저 고정했다.
- 담당/조치: backend-developer — 후속 BE WO **B-1**(ADR 불필요). 완료 시 xfail 4건 표식 제거. 운영 DDL 29 적용은 Gate 5. 상태: Fixed(WO-436, 2026-12-04; ADR-0182 결정 4 — 입금 `updated_at/updated_by` 열 잠금, `sales_log.sales_channel_name`, `cost_log.equipment_code_id`(과거 `source_table='equipment_code'` 행은 읽기 호환), `evidence_photo.description`; xfail 4건 통과). **운영 farm_db 는 DDL 29 미적용이므로 이 코드는 Gate 5 에서 DDL 29 적용 후에만 배포 가능.** qa 재검증 대기.

## QA-D-092 (Medium, 명세 위반 [재현 `tests/backend/integration/xcut_audit/test_acceptance.py::test_include_cancelled_true_lists_the_cancelled_row`, strict xfail 5건]) 취소 행을 보는 `?include_cancelled=true` 가 5개 목록에서 무시된다
- 근거: API 명세 Core v1.26 §0 "취소(D) 공통 규칙 — 목록 조회는 기본적으로 취소 행을 제외한다(`?include_cancelled=true`로 포함)", Extended v1.10 §0 "취소 공통 규칙은 Core §0 을 상속", TC-FR-AUTH-25-93(취소 행은 집계에서 제외).
- 현상: 기본값 제외는 10개 목록 모두 맞다(`TC-FR-AUTH-25-93` 통과). 포함 옵션은 비용·작업일지·병해충·품질검사 목록은 동작하지만 `GET /disaster-logs`·`/growth-observations`·`/harvest-logs`·`/storage-lots`·`/market-risks` 는 파라미터를 조용히 무시해 취소한 행이 다시 조회되지 않는다(응답 `items: []`).
- 영향: FARM_OWNER·FARM_MANAGER(감사·정정 이력 확인), 해당 목록 화면의 "취소 포함 보기". 취소 행은 DB 에 있고 감사 로그에도 남아 있어 데이터 손실은 없다.
- 담당/조치: backend-developer(B-3, 5개 라우터에 쿼리 파라미터 추가) 또는 명세에서 해당 목록의 포함 옵션을 제외한다고 명시(PPM). `work-plans` 목록은 `status` 필터가 있어 이 점검에서 제외. 상태: Fixed(WO-436, 2026-12-04; ADR-0182 결정 3 — 5개 목록에 `include_cancelled`, 기본 제외·합계는 살아 있는 행만, xfail 5건 통과). qa 재검증 대기.

## QA-D-093 (High, 권한 규칙 위반 [재현 `tests/backend/integration/xcut_audit/test_correction_endpoints.py::test_a_field_worker_can_not_correct_or_cancel_someone_elses_record[TC-FR-AUTH-25-208·214]`, strict xfail]) 현장작업자가 다른 사람이 쓴 수확 기록을 정정·취소할 수 있다
- 근거: API 명세 Core v1.26 §0 "FIELD_WORKER는 본인 작성분만 취소한다", ADR-0057(행 단위 CRUD, 같은 문장), ADR-0054 패턴 B(+FR-WORK-07 같은 소유자 검증). 같은 규칙을 생육·병해충·재해·저장 로트·작업일지는 지킨다(`assert_may_write_record`, 같은 시나리오 통과).
- 재현: 작형에 배정된 FIELD_WORKER 가 대표자가 만든 `harvest_log` 에 `POST /harvest-logs/{id}/cancel` → 200(취소됨), `PATCH /harvest-logs/{id}`(수확량) → 200. 기대: 403 PERMISSION_DENIED, 데이터 불변. 원인(코드 읽기): `harvest/service.py::cancel_harvest`·정정 경로에 `assert_may_write_record(ctx, created_by)` 호출이 없다.
- 영향: FIELD_WORKER(작형 배정 범위 안), 수확량은 판매 가능 수량·손익 분모를 정한다. 금액 필드는 아니고 감사 로그에는 남는다.
- 담당/조치: backend-developer(B-3): 두 경로에 소유자 검증 추가(관리자 FO·FM 은 제외), 완료 시 xfail 2건 표식 제거. 상태: Fixed(WO-436, 2026-12-04; ADR-0182 결정 2 — `harvest/service.py` 정정·취소에 FIELD_WORKER 본인 작성분 검사, 타인 403; 선실패 `reports/junit-first-WO-436.xml`; 기존 harvest 테스트 9건은 FW 본인 작성 기록으로 정정). qa 재검증 대기.

## QA-D-094 (Low, 추적성 [재현 `grep -rn "@trace FR-AUTH-0[5]\|@trace FR-AUTH-25" backend`]) FR-AUTH-05·FR-AUTH-25 를 구현한 운영 코드에 `@trace` 태그가 없다
- 근거: ADR-0155(`@trace FR-xxx`), QA-D-077·087 선례. 현상: 횡단 규칙의 집행 지점(`backend/app/core/cancel.py` 사유·취소 헬퍼, `core/audit.py`, `core/close_guard.py`, 푸시 구독 해제 라우트 `modules/notification/router.py`)에 두 FR 의 태그가 없어 매트릭스 BE 는 Not Started 로 남는다(프런트는 태그 있음).
- 조치(backend-developer, 주석 한 줄씩): `core/cancel.py`·`core/audit.py`·`core/close_guard.py` 에 `@trace FR-AUTH-25`, `modules/notification/router.py` DELETE 라우트에 `@trace FR-AUTH-05`. 상태: Fixed(WO-436, 2026-12-04; 주석 4곳). qa 재검증·Evidence 대기.

## QA-D-095 (Info, 설계 확인 요청 [재현 `test_perm_denied_roles_other_farm_and_no_token_leave_data_untouched[TC-FR-AUTH-25-114]`·`[…-182]`·`[…-194]` 의 타 농가 단계를 건너뛴 이유]) 기준정보(작물·품종)·메뉴를 어느 농가의 FARM_OWNER 든 전역으로 정정·취소·사용중지할 수 있다
- 근거: Permission매핑표 v1.12 가 `CODE_MASTER_MANAGE`·`NAV_MENU_MANAGE` 를 FARM_OWNER 에 부여(시드 그대로 동작) — 결정과 일치하므로 결함이 아니다. 다만 다른 농가 대표가 `POST /crops/{id}/cancel`·`POST /varieties/{id}/cancel`·`PATCH /nav-menu-items/{id}/deactivate` 로 모든 계정이 공유하는 기준정보·메뉴를 사용중지할 수 있어 계정 간 격리(ADR-0031)와의 관계가 합격 기준으로 정의되어 있지 않다("정의 없음").
- 조치: PPM·사용자 확인(작물·품종·메뉴 관리를 SYS_ADMIN 전용으로 좁힐지, 현행 유지할지). 현행 유지 시 아무 조치 없음. 상태: Open(설계 확인).

## QA-D-096 (Info, 명세 누락 [재현 `test_state_second_call_is_409_...[TC-FR-AUTH-25-62]`]) `POST /payments/{id}/cancel` 은 §0.5.3 의 금전·승인 API 표에 없어 같은 키 재전송이 재생이 아니라 409 이다
- 근거: 명세 §0.5.3 표에 `POST /payments/{id}/cancel` 이 없고 `route_lint.IDEMPOTENT_ROUTES` 에도 없다(비용 취소 라우트는 WO-316 에서 추가됨). 현상: 같은 키로 재전송하면 첫 응답 재생이 아니라 409 INVALID_STATE_TRANSITION — 새 키 재시도도 409 이고 입금이 이중 취소되거나 감사가 이중으로 남지 않는다(이중 처리 0 확인).
- 영향: 네트워크 재시도 UX 뿐(데이터 영향 없음). 조치: PPM — 표에 추가할지 결정(추가 시 `IdempotentRoute` 적용, 라우트 린터 목록 갱신). 상태: Open(설계 후속).

## QA-D-097 (Medium, 프로세스·CI [재현 `grep -n "Smoke E2E" .github/workflows/ci.yml` + `python scripts/ci_select_tests.py backend/app/modules/sales/service.py`]) PR 단계의 "스모크 E2E" 가 테스트 전략 §6의 5 시나리오가 아니다 — `login_smoke shell_me` 두 스펙뿐이고, 실백엔드 흐름을 돌릴 하네스는 저장소에 없었다
- 근거: 테스트 전략 §6("핵심 업무 흐름 스모크 시나리오(E2E, 모든 PR에서 실행)": ① 가입~작형 등록 ② 작업·투입·비용 ③ 수확~입금 ④ 손익·손익분기 ⑤ 월마감·재오픈), §10 표("PR: UT 전부 + 변경된 FR의 IT + 스모크 E2E, PR 병합 조건"), WO-503 작업 순서 5.
- 현상: `.github/workflows/ci.yml` e2e 잡의 PR 단계는 `npx playwright test login_smoke shell_me`(모의 API, 로그인·셸) 하나다. `scripts/ci_select_tests.py` 는 백엔드 통합 테스트 경로만 고른다(`backend/app/modules/sales/service.py` → `tests/backend/integration/sales`, `backend/app/core/**` → 전체 통합). 5 시나리오 중 어느 것도 PR에서 실행되지 않는다(지금까지는 `*.real.ts` 가 임시 스키마·uvicorn·사용자 시드를 만드는 구동기가 저장소 밖에 있어 실행 자체가 불가능했다). 그 결과 PR이 `crop_cycle_id` 한 줄기 흐름을 깨도 병합 조건이 잡지 못한다(`tests/qa`의 API 수준 게이트가 UT 단계에서 일부 보완).
- 이번 WO가 한 일: 구동기를 저장소에 넣었다 — `tests/frontend/e2e/smoke/real_driver.py`(임시 스키마 생성·시드·OTP 스텁 파일 sink·uvicorn:8000·Playwright·DROP·잠금 파일, 비밀은 프로세스 환경에만) + 연속 스펙 `smoke_w5_chain.real.ts`(① → ⑤ 한 작형, 3회 연속 통과, 22~33초). 같은 구동기로 규칙을 끈 서버 3종(분리 승인·마감·멱등 재생)에서 스펙이 실패함을 확인했다(탐지 3/3).
- 영향: 개발자 전원(병합 조건이 약속한 회귀 방어선이 비어 있음). 데이터 영향 없음.
- 담당/조치: 메인 세션(CI 워크플로 `.github/**` 는 W5 qa 수정 금지) — e2e 잡에 PostgreSQL 서비스(임시 스키마 권한: `TEST_DB_ADMIN_URL`)와 `python tests/frontend/e2e/smoke/real_driver.py smoke_w5_chain.real.ts junit-fe-real-smoke.xml` 단계를 PR 조건으로 추가(GitHub Actions 첫 실행은 원격 저장소·푸시가 필요해 사용자 몫). 상태: Open(설계·운영 후속, 코드 결함 아님).

## QA-D-097 (Low, 불안정 테스트 [재현 WO-501 최초 전체 실행 `tests/qa/test_w2_gate.py::test_field_worker_sending_money_in_an_own_log_correction_is_refused_and_nothing_changes[TC-FR-WORK-07-14-IT]`]) 응답 전체 문자열에서 "777" 부재를 단언해 무작위 correlation_id 와 우연히 겹치면 실패한다
- 현상: 단일 프로세스 7,436건 중 1건 실패, 본문이 `...8c338b7a34777d83` 인 correlation_id 에 "777" 이 포함됨. 제품 결함 아님(금액 에코 없음). 최초 실행의 실패는 유효하게 기록한다.
- 조치(qa, 이 WO 에서 수정): correlation_id 를 제외한 본문에서 검사(약화 아님: 금액 키 에코 검사 범위는 동일). 원문 `assert "777" not in r.text`. 단독 재실행 통과. 상태: Closed.

## QA-D-098 (Low, 보안·캐시 [재현 `tests/nfr/sec/test_security_extended.py::test_LOCAL_SEC_token_responses_are_not_cacheable`, strict xfail]) `POST /auth/login`·`/auth/refresh` 응답에 `Cache-Control: no-store` 가 없다
- 근거: RFC 6749 §5.1(토큰 응답은 캐시 금지), 같은 앱의 password-reset 응답은 이미 `no-store` 를 보낸다. NFR-19(토큰 보안)의 보조 점검, WO-505.
- 재현(실행함): 로그인 200 응답 헤더 `cache-control` 이 비어 있다(액세스·리프레시 토큰이 본문에 있음). 공유 프록시·브라우저 캐시가 토큰 응답을 저장할 여지.
- 제안: 두 응답에 `Cache-Control: no-store` 추가(backend, 소규모). 해소되면 테스트의 xfail 표식 제거. 담당: backend. 상태: Fixed(WO-436, 2026-12-04; login·refresh 응답에 `Cache-Control: no-store`+`Pragma: no-cache`, xfail 표식 제거, 신규 테스트 1건). qa 재검증 대기.

## QA-D-099 (Low, 자원 소모 [재현 `tests/nfr/sec/test_upload_body_stream.py::test_LOCAL_SEC_09_unauthenticated_oversized_upload_is_refused_without_taking_the_whole_body`, strict xfail]) 인증 전에 업로드 본문 전체(60 MiB)를 받은 뒤에야 401 을 돌려준다 — 10MB 제한이 본문 수신 뒤에 적용된다
- 근거: NFR-09(파일당 10MB), 아키텍처 §7. FastAPI 가 multipart 본문을 파싱한 뒤에 인증 의존성을 실행한다.
- 재현(실행함): 실서버(uvicorn 8105) 에 토큰 없이 60 MiB multipart 를 소켓으로 전송 → 서버는 본문 전체를 받은 뒤 401(응답까지 약 2.3초), 서버 메모리 증가는 14.4 MiB(임시 파일로 저장되어 메모리는 본문 크기에 비례하지 않음). 인증된 호출의 10MB+1 은 413·저장 0(TC-NFR-09-01 통과).
- 영향: 비로그인 사용자가 디스크·대역폭을 소모시킬 수 있다(Gate 5의 웹 프록시 `client_max_body_size` 로 완화 가능). 
- 제안: 프록시 본문 한도(배포) 또는 ASGI 미들웨어의 Content-Length 사전 검사. 담당: backend/배포. 상태: Open(Low, Gate 5 전 권고 — 2026-12-04 총괄 결정: WO-436 에서 변경하지 않고 Gate 5 프록시 크기 제한으로 이월).

## WO-505 보안 확장 점검 결과 (2026-12-04, 독립 재실행 `tests/nfr/sec/test_security_extended.py`)
- QA-D-001: **Open**(프록시 뒤 한 버킷은 재현 불가·규칙 ADR 필요; 로컬에서는 X-Forwarded-For 회전으로 제한을 우회할 수 없음을 통과 확인).
- QA-D-002: **Open**(423 vs 401 차이 재현, strict xfail). QA-D-026: **Open**(비밀번호 변경 후 기존 액세스 토큰 15분 유효, strict xfail).
- QA-D-010(MPO)·011(압축 폭탄 413)·012(EXIF·COM 제거): **Fixed 확인**(통과). QA-D-014(멱등 해시에 쿼리 문자열): **Fixed 확인**(다른 쿼리 + 같은 키 = 409). QA-D-024(초대 역할 상한 ADR-0169): **Fixed 확인**. QA-D-025(OTP 발송 호출자 제한): **Fixed 확인**(30개 번호 연속 발송에서 429).
- 푸시 endpoint 허용 도메인(SSRF): https 공개 호스트만 허용, 사설·로컬·http·file·자격증명 포함 URL 10종 모두 거부(통과). CORS: 교차 출처 요청에 허용 헤더 없음(통과). 오류 본문에 스택·SQL 노출 없음(통과).

## WO-504 NFR 성능·부하 측정 결과 (2026-12-04, 개발 PC 단일 호스트 기준, k6 v2.4.0, API 워커 2, 시드 사용자 500·농가 200·작형 1,195(한 농가 200))

## QA-D-100 (High, 릴리스 차단 [재현 `python tests/nfr/perf/run_k6.py --only dashboard`, `TC-NFR-07-01-PERF`]) `GET /dashboard/metrics`(작형 200개 농가)가 동시 20명에서 p95 60초(타임아웃)로 NFR-07(3초)을 크게 넘는다
- 근거: PRD NFR-07(대시보드 3초), API 명세 Core v1.26 §13, 아키텍처 §11. 3회 반복 p95 60,001·60,001·60,001 ms, 요청 중 60~79 %가 k6 60초 타임아웃(5xx/연결 오류로 집계). **가상 사용자 1명일 때도 p95 3.2초(baseline) → 한도 초과**, 진단 호출 1건 2.2~3.1초.
- 원인 근거(실행함, 진단 스크립트로 SQLAlchemy 문장 수 계측): 요청 1건이 **SQL 3,406문장**을 실행한다 — 작형 200개마다 `list_profit_summaries`가 `get_profit_summary`를 호출하고(요청당 문장 약 17, 그중 `profit_summary` INSERT…ON CONFLICT **2문장**) 거기에 작형별 `list_cycle_plans`·`list_sales_of_cycle`·정산 상태 조회가 더해진다(합계 400 쓰기 문장). 즉 읽기 요청이 쓰기 트랜잭션이며 사전 집계를 읽지 않는다(`dashboard_metric` 표는 쓰는 코드가 없고, `profit_summary`는 매 읽기마다 재계산·덮어쓴다). 같은 요청 8건을 동시에 보내면 소요가 2.6·5.9·9.2·…·25.2초로 정확히 직렬(요청당 약 3.2초 가산)이고 DB 대기 이벤트는 관측되지 않아 병목은 파이썬 쪽 CPU(문장 3,400개의 왕복·변환)다. 워커 1/2/4 짧은 비교(축소 실행)에서도 개선이 없었다(p95 42.5·24.8·43.8초; 참고값).
- 수정 요청(B-4 후보, 이 WO는 하지 않음): ① 대시보드가 `profit_summary` 저장본(또는 `dashboard_metric` 사전집계)을 한 번의 집계 SQL로 읽고, 쓰기는 비용·판매·정산·입금 쓰기 시점 또는 별도 재계산 작업으로 이동(읽기 경로의 UPSERT 제거 — 아키텍처 §11 설계), ② 작형별 계획·판매 조회를 농가 단위 일괄 조회로 교체(N+1 제거), ③ 필요 시 `sales_log(crop_cycle_id)`·`cost_log(crop_cycle_id)`·`work_plan(crop_cycle_id)` 인덱스 점검(DDL이면 ADR). 재측정은 같은 스크립트(`run_k6.py --only dashboard`)로.
- 담당: backend-developer(+DDL 30 초안은 메인 세션). 상태: Open(High).

## QA-D-101 (High, 릴리스 차단 [재현 `python tests/nfr/perf/run_k6.py --only load`, `TC-NFR-03-01-LOAD`]) 혼합 부하 20명·10~20 TPS 30분이 미달 — 대시보드 p95 60초·누락 반복 378·손익 p95 2.4초로 악화
- 근거: PRD NFR-03·11, TC-NFR-03-01(오류율 < 1%, NFR-04~08 충족). 결과: 요청 26,686건, 전체 5xx/타임아웃률 0.55 %(기준 < 1 % 충족, 단 대시보드 클래스는 30 %), 반복 누락 378(도착률 유지 실패), refresh 호출 p95 106 ms·실패 0. 클래스 p95(워밍업 제외): 읽기 228 ms, 쓰기 124 ms, 코드 93 ms, 손익 2,391 ms, **대시보드 60,001 ms**. 단계별 읽기 p95 179→193→266 ms, 쓰기 53→63→177 ms로 20 TPS 구간에서 완만히 증가.
- 원인: QA-D-100의 대시보드 요청(5 %, 약 1 TPS)이 서버 CPU를 점유해 다른 클래스도 영향을 받는다(손익 p95가 단독 측정 50 ms → 혼합에서 2.4초, 단위원가 `R25` p95 2.5초로 읽기 한도에 근접). 대시보드를 제외하면 읽기·쓰기·코드는 여유가 크다(단, 로컬 단일 호스트 기준).
- 조치: QA-D-100 수정 후 재측정. 담당: backend-developer. 상태: Open(High).

## QA-D-102 (Medium, 확장성 [재현 `GET /work-logs?farm_business_id=…`·`/work-plans?limit=500`·`/harvest-logs`·`/work-plans/overdue`, 시드 대농가]) 4개 목록이 `limit`을 적용하지 않고 농가 전체 행을 반환한다
- 근거: QA-WO-329 §9(목록 500행 상한)·API 명세의 목록 규약. 현상: `limit=500`을 보내도 `/work-plans` 3,000건, `/work-logs` 8,000건(농가 전체), `/harvest-logs` 600건, `/work-plans/overdue` 1,200건이 한 번에 내려온다(해당 라우트에 limit/offset 파라미터 없음; 쿼리 파라미터는 조용히 무시됨). 응답 시간은 현재 규모에서 `work-logs` p95 약 430 ms(혼합 부하)로 한도 안이지만 월 50만 건 요청 규모의 장기 누적 시 행 수에 비례해 커진다(합격 기준에 해당 행 상한이 정의되어 있지 않으므로 'Medium·정의 없음').
- 조치: PPM·backend — 상한(예: 500)과 `total`·`offset` 적용 여부 결정. 상태: Open.

## QA-D-103 (Low, 측정 하네스 — qa 소유 [WO-504 최초 시도 기록]) 첫 측정 시도에서 PATCH 값이 같아 400("수정할 내용 없음")으로 되돌아와 쓰기 p95가 과소 측정될 뻔했다
- 현상: 같은 값으로 반복 PATCH → 400이라 `unexpected_status` 18~21 %. 쓰기 PERF 1회 완료 시점에 발견해 측정을 중단·삭제하고 값이 매번 달라지게 고친 뒤 시드부터 전부 다시 측정(최종 결과는 전부 두 번째 시도). 러너는 이후 5xx가 아닌 예상 밖 상태가 1 %를 넘으면 합격이 아니라 무효(error)로 처리한다. 상태: Closed(qa, `tests/nfr/perf/k6/lib.js`·`run_k6.py`).

## QA-D-104 (Info, 측정 한계 [재현 `reports/perf/env.json` 의 `processes_start`]) 측정 중 사용자 브라우저(Edge·Chrome)·MCP node 프로세스가 유휴로 떠 있었고 PostgreSQL은 기본 설정(`shared_buffers` 128MB)이다
- 근거: WO-504 측정 격리 규칙. python·uvicorn·k6·pytest·playwright 프로세스는 시작·종료 시점 모두 러너 자신 외에 없었음(러너가 확인, 있으면 무효 처리). 브라우저·node는 유휴였으나 CPU 사용을 계측하지 않았다. 따라서 수치는 '개발 PC 단일 호스트 기준'이며 Gate 5/6 배포 환경 재측정이 최종 판정이다. 상태: Info.

## WO-504 재측정 결과 (2026-12-04 11:21~12:14, WO-438·ADR-0183 반영 후, 시드·서버 새로 구성, 워커 2, 3회 반복)
- QA-D-100: **Closed**(qa 독립 재측정) — 대시보드 p95 262·291·258 ms(한도 3,000), 5xx·타임아웃 0, 1 VU 기준선 121 ms(이전 3,206 ms). 응답 동일성: 대농가 200작형 CASH·MANAGEMENT 두 기준 모두 대시보드 합계(총비용·매출·순이익·기타수입·자산투자)가 작형별 `profit-summary` 합과 소수점까지 일치, 대시보드 호출 전후 `profit_summary`(2,390행) 해시 불변.
- QA-D-101: **Closed** — 혼합 20명 30분 통과: 5xx·타임아웃·예상 밖 상태 0 %, 누락 반복 0, 요청 27,069건(15.0 req/s), refresh p95 16 ms. 클래스 p95: 읽기 76 ms, 쓰기 37 ms, 코드 13 ms, 손익 46 ms(이전 2,391 ms), 대시보드 125 ms. 단계 10/15/20 TPS 읽기 57/64/95 ms.
- QA-D-102(Medium)·QA-D-104(Info)은 그대로 Open(104: 이번에도 Edge·Chrome 등 유휴 프로세스 존재, 시작 시 CPU 사용률 약 27 %).


## WO-506 결함 (2026-12-04, Gate 4 최종 감사 — 전체 독립 재실행, 코드는 수정하지 않음)

## QA-D-105 (Medium, 보안·공급망 [재현 격리 venv(저장소 밖)에서 `pip-audit -r backend/requirements.lock --no-deps`, 원자료 `reports/pip-audit-WO-506.json`]) 파이썬 의존성 7개 패키지에 알려진 취약점 55건
- 근거: NFR-19(보안)·WO-506 판정 기준 "데이터 무결성·보안 Medium 이상 Open 0"·총괄 보충 5(`pip-audit`·`npm audit --omit=dev` 실행·보고). 결과: pillow 12.3.0 **42건**(수정 13.0.0) · pyasn1 0.6.4 4건(0.6.5) · cryptography 49.0.0 2건(50.0.0) · dnspython 2.8.0 2건(2.9.2) · certifi 2026.6.17 2건(2026.10.18) · ecdsa 0.19.2 1건·python-jose 3.5.0 1건(둘 다 **수정 버전 없음**). `npm audit --omit=dev` 는 0건.
- 관련: pillow 는 `backend/requirements.txt` 의 직접 의존이고 사진 업로드 디코딩(NFR-09 경로)에 쓰인다. python-jose·ecdsa 는 `requirements.txt` 에 없고 `pip show` 상 어떤 패키지도 요구하지 않으며(Required-by: 없음) 앱 코드는 `jose`·`ecdsa` 를 import 하지 않는다(grep 0건; 서명은 PyJWT) → 잠금 파일에서 제거 가능해 보인다(확인 필요).
- 확인 못 한 것: 각 권고가 이 앱의 업로드·인증 경로에서 실제로 악용 가능한지(업로드에는 크기 10MiB·이미지 폭탄·형식·EXIF 방어가 있다 — QA-D-010~012 Fixed). 따라서 심각도는 Medium(미확인 노출)로 두었다.
- 조치: backend-developer — pillow 13.0.0·pyasn1·cryptography·dnspython·certifi 갱신 + 업로드·HEIF·인증 전체 회귀, python-jose·ecdsa 제거 가능 여부 확인, 재실행 `pip-audit` 0건 확인(Gate 5 G-15). 상태: Open(릴리스 차단 후보, Gate 5 전 해결 권고).

## QA-D-106 (Low, CI 게이트 [재현 `ruff check backend tests/backend tests/qa scripts/ci_select_tests.py scripts/nfr_gate.py` 와 `cd frontend && npm run typecheck`]) 첫 원격 CI 실행에서 린트·프런트 타입체크 2단계가 실패한다
- 근거: `.github/workflows/ci.yml` 의 `Lint (ruff)`·프런트 `npm run typecheck` 단계, 이전 게이트 기준(WO-429: ruff 0건). 현상: ① ruff 2건 — `backend/app/modules/dashboard/service.py:7` E501(121자 > 120, WO-438) · `tests/backend/integration/xcut_audit/test_derived_columns.py:18` F401(WO-436 이 strict xfail 을 풀면서 `pytest` import 가 남음) ② `npm run typecheck` 의 둘째 `tsc`(`tests/frontend/tsconfig.json`) 11건 — `tests/frontend/e2e/nfr/a11y_all_screens.real.ts`·`nfr_datasource_surfaces.spec.ts`·`nfr_pest_ai_surfaces.spec.ts`(`node:fs`·`node:path`·`process` TS2591, 타입 정의 없음)·`nfr_work_input_time.spec.ts`(TS2559)·`smoke/smoke_w5_chain.real.ts`(TS2591). 첫 `tsc`(앱 소스)는 0건, `vite build` 통과. 보조: `ruff check backend tests`(CI 명령 밖의 `tests/nfr`) 는 기본 규칙 위반 37건(RUF100·I001·F401 등, 비필수).
- 영향: 로컬 테스트는 전부 통과하지만 CI 가 처음 돌 때 두 단계가 빨갛게 되어 `smoke-real`·`trace` 잡 확인 전에 막힌다. 담당: backend-developer(E501·F401) + frontend-developer/qa(`@types/node`·tsconfig `types`, TS2559). 상태: Open(Gate 5 첫 원격 실행 전 수정).

## QA-D-107 (Low, 낡은 테스트 [재현 실백엔드 `settlement.real.ts`·`master_real.real.ts` 최초 실행, 임시 스키마]) 실백엔드 스펙 2개가 이후의 승인된 변경을 따라가지 못했다 — 제품 결함 아님
- ① `tests/frontend/e2e/settlement/real/settlement.real.ts:214-215` 가 현장작업자의 `GET /approvals/pending?type=SETTLEMENT_CONFIRM` 에 **403** 을 기대하지만 서버는 소속 구성원에게 200+빈 목록을 준다 — QA-D-066 종결(WO-413·ADR-0063 항목 4, BE 단언 `test_the_pending_list_is_membership_only…` 통과). 이 스펙은 W3(WO-324/330) 이후 재실행된 적이 없었다. ② `tests/frontend/e2e/master/real/master_real.real.ts:125-132`(SCR-MASTER-04 데이터 소스 등록)가 `이용범위`·`확인일` 입력 없이 저장해 "등록했습니다" 를 기대하지만 WO-427 이 두 필드를 필수로 만들었다(화면 명세 v1.15; 모의 모드 master 스펙은 WO-427 이 같이 고침). 화면은 `이용범위를 입력해 주세요.`·`확인일을 입력해 주세요.` 오류를 표시했다(스냅샷).
- 영향: 두 스펙 모두 TC-ID 를 쓰지 않아(`no TC-ID claimed`) 매트릭스·케이스 판정에는 영향이 없다. 실백엔드 최초 실행 결과 156 통과·3 실패(= 이 두 스펙 3건). 담당: frontend-developer — ① 기대를 200+빈 목록(금액 키 없음)으로, ② 두 필수 필드 입력 추가(테스트 소유 수정, qa 는 수정 가능 경로 밖). 상태: Open.

## QA-D-108 (Low, 추적성 [재현 `python docs/orchestration/results/QA-WO-506-audit.py` → FR-AUTH-05 `FE Not Started; no @trace in frontend/src`]) 운영 프런트 코드에 `@trace FR-AUTH-05` 가 없어 FR-AUTH-05 가 Done 후보가 되지 못한다
- 근거: ADR-0155(코드에 `@trace FR-xxx`)·CONVENTION. FR-AUTH-05(삭제 금지·상태 변경으로 취소)의 FE 케이스 `TC-FR-AUTH-05-02(E2E)`·`-03(E2E)` 는 전 구간 통과, BE(`notification/router.py:85`)와 DB 는 Done, Test Passing 이지만 `frontend/src` 에 태그가 한 곳도 없어 `FE_Status=Not Started`. (FR-AUTH-25 는 태그가 있어 후보로 올라갔다.)
- 조치: frontend-developer — 초대 취소·역할 회수 등 SCR-ACCOUNT-01·03 컴포넌트에 `// @trace FR-AUTH-05` 한 줄 추가(동작 변경 없음) 후 `trace_check --write`. 이 WO 는 프런트 소스를 수정하지 않는다. 상태: Open(FR-AUTH-05 완료 조건).

## QA-D-109 (Info, 재현성 [재현 WO-506 실백엔드 최초 실행 기록 `reports/first-run-WO-506-real.status.first`]) 실백엔드 E2E 드라이버가 저장소 밖 스크래치에 흩어져 있어 최초 실행 46세션 중 7세션이 시드 부족으로 실패했다 — 제품 결함 아님
- 현상: `labor`·`material`·`equipment`·`work_log_admin`·`profit`(profit_loss 와 같은 폴더)·`cycle_real`·`w1 account` 는 W2 게이트·WO-221·WO-224·WO-233·WO-119 의 전용 드라이버(시드가 다름)가 필요한데 한 드라이버(w329)로 먼저 돌려 실패했다(`junit-first-WO-506-real-*-harness.xml` 보존). 올바른 드라이버로 재실행해 20건 통과(`junit-fe-rerun-WO-506-*.xml`). `cycle_real` 의 WO-229 게이트 드라이버는 보존되지 않아 시드(필지 A01 면적 12,500㎡·품종 신동진·작형 2·FW 배정 1)를 재구성했다 — 이 재구성은 qa 하네스 가정이다. 보조: Playwright JUnit 은 `test.skip` 의 사유(`skip-reason` 어노테이션)를 담지 않는다(소스에만 있음).
- 조치: 실백엔드 드라이버를 `ops/` 의 표준 스크립트로 옮겨(QA-WO-429 §10-21 과 같은 권고) 스펙별 시드를 스펙 옆에 두고 JUnit 경로를 통일. 상태: Open(Info).

## WO-506 최종 상태 갱신 (독립 재실행 근거: `reports/junit-be-WO-506.xml` 등, 상세 `results/QA-WO-506.md`)
- QA-D-090·091·092·093·094·098: **Fixed 확인** — WO-436 이 풀어 둔 strict xfail 15+1건이 이번 최초 단일 프로세스 실행(7,513건)에서 모두 통과(실패·xfail 0, 남은 xfail 4건은 QA-D-001·002·026·099 뿐). QA-D-093(High): `TC-FR-AUTH-25-208`·`-214` 통과.
- QA-D-001·002·026·099: **Open 유지** — strict xfail 4건이 이번에도 xfail(= 결함 재현 유지). QA-D-097(첫째, CI): Open(첫 원격 실행 전). QA-D-102·104: Open 유지.
- QA-D-073: **Closed** — `profit.real.ts` 수정 확인(이번 실백엔드 4/4). QA-D-032: **Closed** — w1 account 5/5(REP3 시드 보강 후). QA-D-100·101: Closed 유지(성능은 WO-504 값 인용, 이후 백엔드 코드 변경 없음 — `git diff 94dbe84 0ccda47 -- backend database` 비어 있음).
- 번호 주의: `QA-D-097` 이 두 항목(Medium CI 구성 / Low 불안정 테스트)에 쓰였다. 아래 표는 둘째를 `097b` 로 구분한다(원문 번호는 바꾸지 않음).

## WO-506 최종 분류표 (전 결함 QA-D-001~109, 분류 F 종결 · A 수용 후보 · C 릴리스 차단 후보 · G Gate 5 이월 · D 설계 후속 · Q 수정 WO 요청 — 근거 한 줄과 담당)

| ID | 심각도 | 분류 | 근거(한 줄) | 담당 |
|---|---|---|---|---|
| QA-D-001 | Medium | G | 로그인 제한이 소켓 IP 기준 — 프록시 뒤 한 버킷은 배포 구성 의존, 로컬은 XFF 회전 무력(통과)·구분 규칙은 strict xfail(이번 실행 xfail 유지) | backend + 아키텍처(ADR), 운영 |
| QA-D-002 | Low | D | 423 vs 401 차이 재현(strict xfail) — 제품 결정(ADR) | PPM |
| QA-D-003 | Low | F | 기동 배선 WO-005, 메인 세션 갱신 2026-11-19 | — |
| QA-D-004 | Info | F | WO-116 실제 필지 라우트로 재확인 | — |
| QA-D-005 | Medium | F | WO-116 FW+타 농가 대표 시험 | — |
| QA-D-006 | Low | F | WO-004b(메인 세션 갱신 2026-11-19), WO-116 재검증 | — |
| QA-D-007 | Info | A | SYS_ADMIN 소속 요구 — 전역 권한은 ADR-0171 로 해결, 잔여는 Info(재검증 안 함) | backend |
| QA-D-008 | Medium | F | WO-009b | — |
| QA-D-009 | Low | F | WO-009b | — |
| QA-D-010 | Medium | F | WO-505 Fixed 확인(MPO 통과) | — |
| QA-D-011 | Medium | F | WO-505 Fixed 확인(압축 폭탄 413) | — |
| QA-D-012 | Low | F | WO-505 Fixed 확인(EXIF·COM 제거) | — |
| QA-D-013 | Medium | F | ADR-0171 global_permissions, WO-119 Closed | — |
| QA-D-014 | Low | F | WO-505 Fixed 확인(같은 키+다른 쿼리 409) | — |
| QA-D-015 | Low | A | 처리 중 중단 시 같은 키 48시간 409 — ADR-0157 설계, 수용 위험(RESULT-WO-230 가정 3) | backend |
| QA-D-016 | Low | F | 테스트 ruff 3건 — 이번 ruff 에서 해당 파일 위반 0(CI 명령 범위 2건은 다른 파일, QA-D-106) | — |
| QA-D-017 | Medium | F | DDL 21 observation_photo 취소 열 — 임시 스키마 001+004~029 빌드 통과(TC-DB-01). 운영 DDL 적용은 Gate 5(G-01) | 운영 |
| QA-D-018 | Low | F | 권한 탐침 판정 코드 없음(frontend/src grep), /auth/me 권한 사용 | — |
| QA-D-019 | Low | D | Permission매핑표 domain_code 6건 vs 시드 — 문서 개정(D-23) | PPM |
| QA-D-020 | Low | F | @trace FR-AUTH-16 존재(core/permissions.py), 감사 스크립트 Done | — |
| QA-D-021 | Low | F | 하네스 | — |
| QA-D-022 | High | F | WO-119 독립 재검증 Closed | — |
| QA-D-023 | Medium | F | WO-119 Closed | — |
| QA-D-024 | Medium | F | WO-119·WO-505 확인 | — |
| QA-D-025 | Medium | F | WO-119·WO-505(30개 번호 429) | — |
| QA-D-026 | Low | A | 비밀번호 변경 후 access token 15분 유효 — 수용 위험(ADR-0169 #6), strict xfail 유지 | backend |
| QA-D-027 | Low | F | WO-119 Closed | — |
| QA-D-028 | Low | F | trace_check worst-wins (WO-119) | — |
| QA-D-029 | Info | A | 대표자 휴대폰 노출 방식 API 별 상이(Info, 재검증 안 함) | backend |
| QA-D-030 | Low | A | 필지코드 A01~Z99 상한 — PD-30 권장안 수용 | — |
| QA-D-031 | Medium | F | WO-229 확인(대표자 발급 화면) | — |
| QA-D-032 | Low | F | 이번 재실행: w1 account 실백엔드 5/5(REP3 시드 보강 후; 최초 실행 실패는 하네스 — QA-WO-506 §5) | — |
| QA-D-033 | Medium | F | QA-D-063 구조 개선으로 대체 | — |
| QA-D-034 | Medium | F | FR-MENU-01 Done 복구, 메뉴 실백엔드 8/8 | — |
| QA-D-035 | Info→Low | A | SYS_ADMIN 사이드바에 계정/권한 관리 없음(Low 사용성) — 이번 WO 재검증 안 함, 설계 결정 | PPM |
| QA-D-036 | Low | F | WO-216 | — |
| QA-D-037 | Low | F | WO-216 | — |
| QA-D-038 | Info | F | WO-216 | — |
| QA-D-039 | Info | F | 코드에 클립보드 복사 없음(ADR-0172 #3, 주석 확인) | — |
| QA-D-040 | Info | D | API 명세 §14 /auth/me 행 드리프트(D-23) | PPM |
| QA-D-041 | Medium | F | WO-229 | — |
| QA-D-042 | Medium | F | WO-229 | — |
| QA-D-043 | Medium | F | WO-209b, TC-DB-06 통과 | — |
| QA-D-044 | Medium | F | WO-229 | — |
| QA-D-045 | Low | F | mypy 0(이번 319 파일) | — |
| QA-D-046 | Low | F | trace_check 결함 0 | — |
| QA-D-047 | Medium | F | WO-229 | — |
| QA-D-048 | Medium | F | DDL 28 인덱스(스키마 검증); 운영 적용 Gate 5 | 운영 |
| QA-D-049 | Info | A | 목록 limit — QA-D-102 로 이어짐(W3 목록은 limit·offset·total) | backend |
| QA-D-050 | Info | F | WO-209b | — |
| QA-D-051 | Info | A | ADR-0176 §6 현행 유지 | — |
| QA-D-052 | Info | F | WO-227 구현, 실기기 푸시는 Gate 5(G-11) | 사용자·현장 |
| QA-D-053 | Medium | F | WO-232 | — |
| QA-D-054 | Low | F | WO-232 | — |
| QA-D-055 | Medium | D | 작업일지 관리자 화면 전용 권한 코드 없음 — Permission 개정+시드(D-19) | PPM |
| QA-D-056 | Low | F | close-status API(WO-310) | — |
| QA-D-057 | Low | F | WO-329 | — |
| QA-D-058 | Medium | F | WO-232 | — |
| QA-D-059 | Low | F | WO-232 API 종결, 화면은 064 | — |
| QA-D-060 | Info | D | 알림 명세 필드명·DELETE 표기(D-23) | PPM |
| QA-D-061 | Info | F | WO-232 | — |
| QA-D-062 | Info | D | 작형 명세 3건 불일치(D-23) | PPM |
| QA-D-063 | Medium | F | WO-232 구조 개선 | — |
| QA-D-064 | Medium | F | WO-329 labor 실백엔드 | — |
| QA-D-065 | Low | F | WO-316 | — |
| QA-D-066 | Low | F | WO-416·429 | — |
| QA-D-067 | Low | F | WO-313 | — |
| QA-D-068 | Medium | F | trace_check 결함 0(이번) | — |
| QA-D-069 | Low | A | Partial — 잔여 ruff 는 일회성 스크립트(CI 제외 경로 결정, Gate 5) | 메인 세션 |
| QA-D-070 | Low | A | Info/수용 — Core SQL 이 Extended 테이블을 읽는 곳 2곳 고정(정적 테스트 통과) | — |
| QA-D-071 | Info | D | 순이익이 정산 공제를 빼지 않음(D-01) | PPM |
| QA-D-072 | Medium | F | 이번 단일 프로세스 7,513건 연결 소진·설정 오류 0 | — |
| QA-D-073 | Low | F | profit.real.ts 수정 확인(이번 재실행 4/4) | — |
| QA-D-074 | Low | F | NEW-* 잔존 0(이번 catalog check) | — |
| QA-D-075 | Low | F | 중간 JUnit archive/pre-WO-506 로 이동 | — |
| QA-D-076 | Low | F | GET /equipment/cost-summary 선언 1곳(cost 모듈) | — |
| QA-D-077 | Low | F | 횡단 FR AUTH-03·04·12·19 @trace 존재(감사 스크립트 Done) | — |
| QA-D-078 | Low | F | test_w4_static 통과 | — |
| QA-D-079 | Medium | F | WO-429 | — |
| QA-D-080 | Medium | F | WO-429 | — |
| QA-D-081 | Medium | F | WO-429 | — |
| QA-D-082 | Low | F | WO-429(문서 정렬은 D-23) | — |
| QA-D-083 | Info | D | 확장 POST 중복 제출 서버 방어 — ADR-0059 §0.5.3 확장(D-06); FE 완화는 WO-437·502 확인 | PPM |
| QA-D-084 | Info | D | PENDING_REVIEW·RESTRICTED_USE 출처 선택 합격 기준 미정의(D-07) | PPM |
| QA-D-085 | Low | F | WO-429 | — |
| QA-D-086 | Low | F | WO-429 (이후 신규 2건은 QA-D-106) | — |
| QA-D-087 | Low | F | matrix BE Done | — |
| QA-D-088 | Medium | F | WO-434, 실서버 profit_loss 3/3(이번) | — |
| QA-D-089 | Info | A | 수용(test-first 증거 일부 공백) | — |
| QA-D-090 | Medium | F | WO-436 — 이번 최초 실행에서 해당 strict xfail 0·통과 | — |
| QA-D-091 | Medium | F | WO-436 동일 | — |
| QA-D-092 | Medium | F | WO-436 동일 | — |
| QA-D-093 | High | F | WO-436(High) — 이번 최초 실행 AUTH-25-208·214 통과 | — |
| QA-D-094 | Low | F | WO-436 — 감사 스크립트 BE @trace Y | — |
| QA-D-095 | Info | D | 기준정보·메뉴 전역이라 타 농가 단계 제외 — 설계 확인(Info) | PPM |
| QA-D-096 | Info | D | 입금 취소가 §0.5.3 표에 없음 — 명세 후속(Info) | PPM |
| QA-D-097 | Medium | G | CI smoke-real 잡 — 첫 원격 실행 통과 후 종결(WO-435, G-09) | 사용자 |
| QA-D-097(둘째 항목) | Low | F | 무작위 id "777" 포함 — WO-501 정정 | — |
| QA-D-098 | Low | F | WO-436 — xfail 표식 제거, 이번 통과 | — |
| QA-D-099 | Low | G | 프록시 본문 크기 제한(G-14), strict xfail 유지 | 운영 |
| QA-D-100 | High | F | WO-438·504 재측정 | — |
| QA-D-101 | High | F | WO-438·504 재측정 | — |
| QA-D-102 | Medium | D | 4개 목록 limit 미적용 — ADR-0183 §5 현행 유지(D-10) | PPM + backend |
| QA-D-103 | Low | F | qa 하네스 | — |
| QA-D-104 | Info | A | 측정 환경 한계(Info) — Gate 5/6 재측정(G-10) | qa |
| QA-D-105 | Medium | C | 의존성 취약점 55건/7 패키지(신규, 아래) — Gate 5 전 갱신·회귀 필요 | backend |
| QA-D-106 | Low | G | CI 린트·타입체크 단계 2종이 로컬에서 실패(신규) — 첫 원격 실행 전 수정 | backend + frontend |
| QA-D-107 | Low | Q | 낡은 실백엔드 스펙 2개 — settlement.real.ts·master_real.real.ts(신규) | frontend |
| QA-D-108 | Low | Q | frontend/src 에 @trace FR-AUTH-05 없음 → FR-AUTH-05 FE Not Started(신규) | frontend |
| QA-D-109 | Info | A | 실백엔드 E2E 드라이버가 저장소 밖(신규, Info) | 메인 세션 |

집계(스크립트 `results/QA-WO-506-defect-class.py`): 110개 항목 = F 종결 78 · A 수용 후보 13 · C 릴리스 차단 후보 1(QA-D-105) · G Gate 5 이월 4(001·097·099·106) · D 설계 후속 12 · Q 수정 WO 요청 2(107·108). Open 합계(F 제외) 32 = Medium 5 · Low 11 · Info 16, **High Open 0**. Medium Open 5건 = QA-D-001(G)·097(G, CI)·055(D)·102(D)·105(C).
