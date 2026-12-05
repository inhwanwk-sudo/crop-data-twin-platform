# RESULT-WO-505 — NFR 보안·운영·UX·E2E 13건 + 접근성(axe) 전수 (qa, 2026-12-04)

## ① 요약
**조건부 PASS**: 13 케이스 중 **통과 9**(NFR-09·19·20·21·14·17·WORK-02·DATASRC-01·PEST-01), **사유 기록 skip 4**(NFR-13·15·16·WORK-01 → `nfr_gate` 미통과로 센다, Gate 5/6 이월), 실패 0. `nfr_gate.py`: 19건 중 통과 9, 미통과 10(= 이 WO의 skip 4 + WO-504 소유 PERF·LOAD 6, 아직 미실행). 신규 결함 QA-D-098·099(둘 다 Low). 고아 스키마 0, 운영 public 불변(리허설은 `pg_dump -n <임시 스키마>`, 덤프 목록에 public 테이블 0 확인).

## ② 변경 파일 (수정 가능 경로 밖 0건; 케이스 CSV 1행은 qa 권한)
- `tests/nfr/conftest.py`(공용 픽스처, 이름의 TC-ID → JUnit 속성), `tests/nfr/sec/`(test_route_coverage, test_upload_limit, test_auth_tokens_nfr, test_audit_log_required, test_security_extended, test_upload_body_stream), `tests/nfr/ops/`(backup_tools, live_server, test_ops_rules_unit, test_backup_restore_rehearsal, test_availability_logs_retention), `tests/nfr/e2e_api/test_datasource_and_ai_surfaces.py`
- `tests/frontend/e2e/nfr/`: nfr_pest_ai_surfaces, nfr_datasource_surfaces, nfr_work_offline, nfr_work_input_time, a11y_all_screens.real.ts
- `docs/orchestration/ops_checks/`: availability_checklist, log_retention_checklist, work_log_input_time_checklist, backup_restore_runbook_draft(모두 초안), nfr14_restore_rehearsal_result.json, axe_sweep_{desktop,mobile}-chromium.json
- `docs/orchestration/results/`: QA-WO-505-case-corrections.py, QA-WO-505-axe-real-driver.py, 이 문서, QA-WO-505.md
- `docs/orchestration/DEFECTS.md`(QA-D-098·099 + 보안 확장 점검 결과), `docs/traceability/test_cases.csv`(TC-NFR-09-01 한 행 정정, 원문 보존), WO-505.md 진행 로그

## ③ 실행 명령과 최초 실행
- `python -m pytest tests/nfr -p no:cacheprovider --junitxml=reports/junit-first-WO-505.xml` → **최초 실행 60+1 중 1건 실패**(TC-NFR-19 비밀번호 열 검사가 행 팩토리의 자리표시자 사용자 `user000006`(해시 문구 `password_hash-5`, 로그인 불가)까지 훑음 = qa 하네스 오류, 로그인 가능한 계정으로 한정해 수정). 이후 최종 `reports/junit-nfr-sec-ops.xml`: **60 통과 · 3 skip(NFR-13·15·16) · 5 strict xfail(QA-D-001·002·026·098·099)**.
- 작성 중 반복(자기 하네스 오류 수정): 연월 순서 마감, 복구 리허설 사진 선택, 로그 필터, `from __future__` 때문에 FastAPI가 못 읽는 탐침 라우트, 월 마감 규칙(전월 선행). 구현 코드는 한 줄도 수정하지 않았다.
- Playwright(스펙 파일별 분리, `--reporter` 지정 없이 `PW_JUNIT_FILE`): `junit-fe-qa-WO-505-pest.xml` 12 통과, `-datasrc.xml` 8 통과, `-offline.xml` 10 통과(PW_WORKERS=2, 2회 연속 통과), `-work01.xml` 1 통과(보조 LOCAL)·3 skip(WORK-01 케이스 ×2 프로젝트 + 모바일 전용 보조의 데스크톱 건너뜀). 처음에 `--reporter=line` 을 잘못 써서 JUnit 이 만들어지지 않았고, 규칙대로 지정 없이 재실행해 저장했다. offline 스펙의 최초 실행 4건 실패는 하네스 오류(결과 카드의 "계속 기록하기" 누락, 백오프 대기)로 수정.
- axe 전수(실백엔드 8000, 잠금 규약, 임시 스키마): `python docs/orchestration/results/QA-WO-505-axe-real-driver.py junit-fe-real-WO-505-axe.xml` → 14/14 통과(7역할 × 데스크톱·모바일).

## ④ TC 통과표
| TC-ID | 결과 | 근거 |
|---|---|---|
| TC-NFR-09-01(SEC) | **통과** | 7개 업로드 엔드포인트(작업일지·생육·병해충·재해 증빙·재고 증빙·재해 등록·폐기 요청) 모두: 정확히 10MiB 201, +1바이트 413(표준 본문), 형식 오류 415, 거부 시 사진 행·파일·상위 기록 0, 업로드 엔드포인트 목록은 코드에서 추출(새 업로드가 생기면 실패), 읽기는 `MAX_UPLOAD_BYTES+1` 로 한정. 케이스 원문 '거부(400)' → 413 정정(아래 ⑤) |
| TC-NFR-19-01(SEC) | **통과** | Argon2id(64MiB·3·1) 해시, DB 전 테이블·앱 로그에 평문·원문 토큰 0, Access 15분(클레임 4개만)·Refresh 14일 256비트·SHA-256 저장, 주입 시계로 만료(TOKEN_EXPIRED / AUTH_REQUIRED), 로그아웃·회전 폐기, 재사용 시 **같은 계보만** 폐기(다른 기기 유지, ADR-0161), 변조·alg=none·서명 제거·타 키·없는 사용자 401, 비밀번호 변경 시 refresh 전부 폐기. 보조: 변경 전 access 15분 유효(QA-D-026 Open, xfail) |
| TC-NFR-20-01(SEC) | **통과** | 라우트 236개 = 권한 선언 라우트 + 이유가 적힌 제외 목록(독립 OpenAPI 계산과 일치, 줄어들면 실패), 새 무권한 라우트는 완전성 검사와 린터 R3가 둘 다 거부(음성 시험), 거부 호출 전수(역할별 비허용 + 무토큰 401 + 타 농가 403) 후 업무 테이블 행 수 불변 |
| TC-NFR-21-01(SEC) | **통과(대상 4종+3)** | 판매확정(FO, 전후 PENDING→CONFIRMED)·정산확정(AM, 같은 사람의 정산은 거부)·월마감·권한 부여·회수 + 시즌 마감·재오픈 요청·재오픈 승인(요청자≠승인자). 각 행: 행위자·역할·시각·전후값, 사유는 입력이 있는 행위에서 일치 |
| TC-NFR-13-01(OPS) | **skip** | 월 가용성은 운영 모니터링 지표. 보조: 강제 종료 후 재기동 3.2초, `/health`, 워커 잡 4종 복귀 |
| TC-NFR-14-01(OPS) | **통과(로컬 리허설)** | 79테이블·587행·파일 3개: 백업 0.31초, 복원 1.11초, 확인·재개 1.04초, **복구 합계 2.17초**(8시간 기준), 행 수·최신 시각·파일 SHA-256 일치, 백업 이후 쓰기는 복원 후 없음, health·로그인·조회·사진 서빙 정상. 한계: 소규모·단일 PC → 운영 환경 재리허설 Gate 5/6 |
| TC-NFR-15-01(OPS) | **skip** | 02:00 스케줄·14세대 삭제 잡 산출물 없음(Gate 5). 보조 LOCAL-15(통과): 14세대 회전·일 1회 02:00·최악 손실 23시간59분 < 24시간(하루 모든 분 단위 점검) |
| TC-NFR-16-01(OPS) | **skip** | 회전·3개월 보관은 배포 구성. 보조 LOCAL-16(통과): 요청 한 줄 로그(쿼리·본문 없음), 비밀 0, 오류 요청 기록, 워커 4잡 실행 기록·실패 로그 |
| TC-NFR-17-01(OPS) | **통과** | 앱 코드 전체에 audit_log·access_log 삭제·변경 SQL 0, 워커 잡 4개 = 아키텍처 §6 목록(보존 삭제 잡 없음), 시각 열 NOT NULL timestamptz, 모든 잡 실행 뒤 4년 전 행 보존·3년 선택 계산 가능(시간 열은 `performed_at`·`occurred_at`, WO 본문의 `created_at` 이 아님) |
| TC-NFR-WORK-01-01(UX) | **skip** | 현장 5회 측정 필요, `work_log_input_time_checklist.md`. 보조 LOCAL-WORK-01: 최단 경로 3번 조작, 스크립트 0.17초(하한, 사람 시간 아님) |
| TC-NFR-WORK-02-01(E2E) | **통과** | 오프라인 작업량·자재·인력·사진 입력·저장 → 복구 후 1회 동기화·유실 0·중복 0, 3건 연속, 서버 장애 중 저장→새로고침→재로그인 후 IndexedDB 큐 유지→1회 전송, 응답 유실 후 DUPLICATE 1건, 충돌은 덮어쓰지 않고 `sync_conflict_data`+관리자 검토 대기(데스크톱·모바일 10/10). 한계: 오프라인 새로고침은 서비스워커 없는 개발 서버라 불가, iOS 홈 화면 설치·웹 푸시는 `push_manual_checklist.md` |
| TC-NFR-DATASRC-01-01(E2E) | **통과** | API 반쪽(pytest): DDL FK 인벤토리 = {weather_data(엔드포인트·화면 없음), market_risk_log}, 시장위험 POST/GET 단건·목록·PATCH·취소 모두 `source` 4키와 검토 상태(PENDING_REVIEW·RESTRICTED_USE·APPROVED), 역할별 조회, 레지스트리. 화면 반쪽: SCR-RISK-01(목록 행·상세·정정·등록 폼)·SCR-RISK-M-01·SCR-MASTER-04 상시 표시(텍스트, 접힘·aria-hidden 없음), 소스 코드 인벤토리(SourceBadge 외 출처 객체를 그리는 화면 없음) 8/8 |
| TC-NFR-PEST-01-01(E2E) | **통과** | API: 신규·reused=true·DRAFT·검토 후·리뷰 이력·피드백·병해충 상세 요약 응답 전부 `confidence_level`+면책+`is_reference_only`, 503 AI_UNAVAILABLE 은 조언이 없어 신뢰도 대상 아님(근거를 테스트에 기록). 화면: SCR-PEST-M-01 새·재사용·미검토 수치, SCR-PEST-01 상세 요약(초안·검토 완료), SCR-PEST-02 검토 전후 12/12, 조언을 그리는 컴포넌트는 AiAdviceCard 하나 |

소유 정리: W4의 상시 표시 전용 테스트는 NFR TC-ID 를 쓰지 않으므로 중복 소유 없음. NFR TC-ID 는 이 WO가 `tests/nfr/`·`tests/frontend/e2e/nfr/` 에서만 소유(이관 목록 없음).

## ⑤ 설계 공백·불일치(가정 포함)
1. **케이스-명세 불일치(NFR-09)**: 케이스 '거부(400)' vs ADR-0084 결정 3·아키텍처 §7 `413`. 구현·명세를 따르고 케이스를 정정(`QA-WO-505-case-corrections.py`, 원문은 Spec_Ref 에 보존, Status `Corrected`).
2. **PRD-vs-설계 공백(NFR-21 '손익확정')**: API 명세 Core v1.26에 손익을 확정하는 행위가 없음(`profit-summary` 는 조회). 대상에서 임의로 만들지 않았다. PRD 문구 정리 또는 ADR 필요(총괄 몫).
3. WO 본문 `created_at` 표현은 실제 열 이름 `performed_at`(audit_log)·`occurred_at`(access_log) 와 다르다 — 의미(3년 계산용 기록 시각 유지)는 충족.
4. 판매확정·정산확정·월마감에는 사유 입력이 없어 사유 NULL 이 설계상 정상(필수 사유는 취소·회수·재오픈). 감사 사유 검증은 입력이 있는 행위에 한정.
5. 준비 계정(FARM_STARTUP_PREP) 거부는 이 WO가 반복하지 않고 기존 `tests/qa/test_w3_gate.py`(FR-AUTH-06)를 근거로 한다(중복 소유 회피).
6. 카탈로그 재정의 제안(PD-18·ADR-0155 §2, 총괄 자동 승인 후 qa 정정): NFR-13·15·16·WORK-01 을 '로컬 부분 / 배포·실사용자 부분'으로 분리(약화 아님, 로컬 부분은 이미 LOCAL-* 로 통과).
7. 개선 관찰(결함 아님): `/health` 는 DB를 건드리지 않는 생존 확인뿐(DB 장애 비감지); 크롭 사이클의 `variety_review_status` 는 코드 검토 상태이지 외부데이터 출처 아님(인벤토리에서 제외 근거).
8. **내 오판 철회**: "워커 잡이 실행 기록을 남기지 않는다"는 추정은 4개 잡 모두 로그를 남겨 틀렸고(테스트가 XPASS 로 알려 줌) 결함으로 올리지 않았다.

보안 확장 점검 표(DEFECTS.md 에도 기록):
| 항목 | 상태 | 재현 |
|---|---|---|
| QA-D-001 프록시 뒤 IP 버킷 | Open(Gate 5, ADR 필요) | XFF 회전은 무력(통과), 프록시 구분 규칙은 없음(xfail) |
| QA-D-002 잠금 응답 오라클 | Open | 423 vs 401 차이(xfail) |
| QA-D-010·011·012 MPO·압축 폭탄·EXIF/COM | Fixed | 통과 |
| QA-D-014 멱등 해시 쿼리 | Fixed | 같은 키+다른 쿼리 409 |
| QA-D-024 초대 역할 상한 | Fixed | AM 의 FARM_MANAGER·SALES_MANAGER·ACCOUNT_MANAGER 초대 거부 |
| QA-D-025 OTP 발송 제한 | Fixed | 30개 번호 중 429 발생 |
| QA-D-026 비밀번호 변경 후 access 유효 | Open(Low) | xfail |
| 푸시 endpoint(SSRF) | 안전 | 사설·로컬·http·file·자격증명 10종 거부 |
| 응답 헤더·CORS·오류 본문 | CORS·오류 본문 안전 / **QA-D-098** 토큰 응답 no-store 없음 | |
| 업로드 본문 | **QA-D-099** 인증 전 60MiB 전체 수신 후 401 | 서버 메모리 +14MiB(임시 파일) |
`npm audit --omit=dev`: 이 환경에서 이번 실행에는 하지 않음(레지스트리 접근 필요) — 아래 ⑥. `pip-audit` 미설치.

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- 동결 파일 변경 요청: QA-D-098(auth 라우터 응답 헤더)·QA-D-099(본문 한도, 배포 프록시 또는 미들웨어) — 후속 수정 WO 후보 B-3.
- 설치 필요 보고(설치는 메인 세션): `pip-audit`(Python 의존성 점검). `npm audit --omit=dev` 는 메인 세션이 네트워크 가능할 때 실행 권고.
- 후속 FE(B-5): axe 위반 0이라 해당 없음, 표시 누락 0.
- axe 한계: 사이드바로 닿는 고유 경로 26개(역할 합산 데스크톱 87 방문)+모바일 정적 경로 10개(모바일 107 방문)만 대상, id 가 필요한 상세 화면·정정·취소 다이얼로그(WO-502)·사이드바에 없는 하위 경로는 제외.
- Gate 5/6 로 넘길 목록: NFR-13 월 가용성 모니터링, NFR-15 02:00 백업 스케줄·14세대 잡 산출물, NFR-16 로그 회전·3개월 보관 구성, NFR-WORK-01 현장 5회 측정, 운영 환경 복구 재리허설, 안티바이러스(MVP 제외), 프록시 본문 한도·XFF 규칙(QA-D-001·099), iOS 홈 화면·웹 푸시 수동 점검.
- 병렬 WO 영향 없음: 백엔드 전체 pytest·`sweep --drop` 미실행, 8000 잠금은 axe 실행 동안만 보유 후 해제.

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션. JUnit: `reports/junit-first-WO-505.xml`, `reports/junit-nfr-sec-ops.xml`, `reports/junit-fe-qa-WO-505-{pest,datasrc,offline,work01}.xml`, `reports/junit-fe-real-WO-505-axe.xml`(드라이버가 생성). matrix 는 FR 이 아니므로 갱신 없음, `trace_check.py` 는 dry-run 만(FR-AUTH-25 skip 3건은 WO-501 소유).

## ⑧ 남은 일
없음(이 WO 범위). skip 4건은 Gate 5/6, 수정 WO 후보 B-3(QA-D-098·099).
