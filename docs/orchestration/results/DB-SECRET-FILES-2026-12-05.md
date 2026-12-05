# farm_db 계정·비밀번호가 있는 파일 목록 (2026-12-05, 값은 기록하지 않음)

계정: `farm_db_admin`(DDL·관리용), `farm_app_user`(앱 DML용). 검사 범위: 저장소 전체(추적·미추적·무시 파일), 스크래치 폴더, 백업 폴더, 깃 전체 기록.

## A. 실제 비밀번호가 들어 있는 곳
| 위치 | 파일 | 내용 | 깃 | 조치 |
|---|---|---|---|---|
| 저장소 | `.env` | `DATABASE_URL`(farm_app_user)·`TEST_DB_ADMIN_URL`(farm_db_admin)의 현재 비밀번호 | **제외(.gitignore)** | 정상 위치. 회전 시 이 파일만 갱신 |
| 깃 기록(과거 커밋) | `database/ddl/001_create_tables.sql`, `docs/DECISIONS.md`, `backend/.env.example`, `backend/app/config.py`, `docker-compose.yml`(삭제된 파일) | 옛 비밀번호 원문(**현재도 유효**) | **기록에 남음** | 회전으로 무효화 필요(푸시 전). 현재 작업 폴더의 001·DECISIONS.md는 원문 제거 완료(커밋 7ea8933) |
| 스크래치(저장소 밖 임시폴더) | `mut/{base,m1_cost_prep,m2_cost_dup,m3_sales_dup,m4_pay_dup,m5_reopen_src,m6~m10}/database/ddl/001_create_tables.sql` 11개 | 변이 시험용으로 복사해 둔 옛 001(옛 비밀번호 원문) | 저장소 밖 | 삭제 권장(임시 파일) |
| 백업 | `D:\WKS\backups\farm_db_public_pre_ddl19-29_*.dump` | 비밀번호 없음(`pg_dump -n public`, 역할 정보 제외) | 저장소 밖 | 해당 없음 |

## B. 계정·비밀번호 자리가 있지만 실제 값은 아닌 파일(안전)
- `.github/scripts/db_bootstrap.sh`: CI에서 실행할 때마다 무작위 값을 만들어 `DATABASE_URL`·`TEST_DB_ADMIN_URL`을 구성(변수 `${...}` 참조, 저장소에 값 없음).
- `.env.example`, `backend/.env.example`: 변수 이름만(값 없음/예시).
- `tests/backend/unit/core/test_core_app.py` 외 테스트 설정(`tests/qa/conftest.py`, `tests/nfr/conftest.py` 등): `postgresql://u:pw@h/d` 같은 **가짜 값** 또는 환경변수 이름.
- `reports/*.xml` 20개: 접속 URL처럼 보이는 문자열이 있으나 모두 자리표시자 값(옛 비밀번호 원문 아님, 검사 확인). `reports/`는 깃 제외.
- 스크래치 폴더의 임시 스크립트·시험 복사본 35개: 자리표시자 URL.

## C. 계정 이름만 나오는 파일(비밀번호 없음)
- 추적 파일 약 130개: 설계 문서(`docs/` ADR·명세·Wiki 등 111), `ops/`(적용 스크립트·README 3), `tests/`(4), `backend/`(2), `database/`(001의 GRANT 등 1), `scripts/`(1), `CLAUDE.md`, `.env.example`.
- 운영 DDL 적용 도구 `ops/prod/apply_ddl_prod.py`, 회전 도구 `ops/prod/rotate_db_passwords.py`: 변수 이름·계정 이름만, 값 없음.

## D. 비밀번호 변수 이름·키워드만(약 1,550개, 값 없음)
`DATABASE_URL`, `TEST_DB_ADMIN_URL`, `PGPASSWORD`, `password` 키워드 등 — 코드·테스트·문서·`.mypy_cache`·스크래치. 점검 불필요.

## 요약
- 실제 값이 존재하는 곳: **`.env`(정상) + 깃 과거 커밋 5개 파일(위험) + 스크래치의 옛 001 복사본 11개(정리 대상)**.
- 푸시 전 필요 조치: 비밀번호 회전(`ops/prod/rotate_db_passwords.py`) → 옛 값 무효화 → 푸시.
