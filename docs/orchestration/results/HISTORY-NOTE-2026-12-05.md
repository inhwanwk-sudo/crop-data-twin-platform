# 공개 저장소 이력 정리 안내 (2026-12-05)

GitHub 공개 저장소에는 **현재 파일 기준의 커밋 1개**만 올렸다. 과거 커밋에 DB 계정 비밀번호 원문이 남아 있어(`database/ddl/001_create_tables.sql`, `docs/DECISIONS.md`, 옛 `backend/.env.example`·`backend/app/config.py`·`docker-compose.yml`) 사용자 지시로 과거 이력을 올리지 않았다.

- 원래의 전체 커밋 이력(21개)은 **로컬에만** 보관한다: 브랜치 `backup/full-history-20261205`, 번들 `D:\WKS\backups\crop-data-twin-platform_full_history_20261205.bundle`(저장소 밖). 이 이력에는 옛 비밀번호가 들어 있으므로 **절대 푸시하지 않는다**.
- `docs/traceability/matrix.csv`의 Evidence 열과 STATE·WORKLOG·RESULT 문서가 가리키는 커밋 해시(예: `ed8e46a`, `3824d8d`, `fb4ea69`)는 위 로컬 백업 이력의 해시이며, 공개 저장소에는 존재하지 않는다.
- 현재 소스에는 DB 비밀번호가 없다(`.env`는 깃에서 제외). `.env`의 현재 비밀번호는 과거 이력의 값과 같다 — 공개된 적은 없지만 이력이 어디에도 노출되지 않았는지 확인한 뒤, 필요하면 `ops/prod/rotate_db_passwords.py`로 회전한다.
