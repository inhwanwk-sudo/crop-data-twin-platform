# QA-WO-505 — 독립 검증 기록 (2026-12-04)

- 기준: 구현자 자기보고가 아닌 qa 독립 재실행. 이 WO는 테스트·문서만 만들었고 코드·DDL·ADR·명세는 수정하지 않았다(`git diff` 로 코드 변경 0 확인 대상 경로: backend/, frontend/src, database/ddl).
- 판정: 13 케이스 = 통과 9 · 사유 기록 skip 4 · 실패 0. 최종 `reports/junit-nfr-sec-ops.xml` 60 통과·3 skip·5 strict xfail; Playwright 31 통과(4 파일)·3 skip; axe 14/14(위반 0).
- 최초 실행(`junit-first-WO-505.xml`): 1건 실패 = 하네스 오류(행 팩토리 자리표시자 사용자 해시), 수정 후 통과. 그 외 반복 수정은 RESULT ③.
- 가드 우회·약화 없음: TC-DB-06·라우트 린터·권한 매트릭스 파일 미수정(NFR-20 은 새 파일 `tests/nfr/sec/test_route_coverage.py` 로 완전성 증명), skip 은 모두 사유 문자열 기록, xfail 은 전부 strict 이며 결함 ID·해소 조건 명시.
- 케이스 정정 부록(원문 보존): `TC-NFR-09-01(SEC)` Expected 원문 `허용 / 거부(400)` → 정정 후 413 상세(Spec_Ref 에 원문 포함). 근거 ADR-0084 결정 3, 아키텍처 v1.2 §7.
- 정직한 한계: 복구 리허설은 소규모·단일 PC(운영 소요 시간의 증거 아님), 오프라인 시험은 모의 API(네트워크 경계 가짜)이고 새로고침은 서버 장애로 대체, 현장 입력 시간은 사람이 측정하지 않았음, axe 는 사이드바 경로 중심.
- 위생: `python -m app.db.sweep` 고아 0, 8000 잠금 파일 해제 확인, 운영 farm_db public 접근 없음(스키마 한정 덤프), 비밀 값 파일·로그 기록 없음(접속 문자열은 환경변수로만 전달, JWT 키는 실행마다 난수).
