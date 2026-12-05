# RESULT-WO-440 — Gate 4 마무리(백엔드) (backend-developer, 2026-12-04)

## 요약
- 목표 1(QA-D-105) 완료, 목표 2(QA-D-106 백엔드분) 완료, 목표 3(개발용 VAPID 회전)은 총괄 결정으로 이번 WO에서 제외하고 사용자 조치로 이관(.env 접근이 권한 분류기에 거부되었고 우회하지 않음).

## 변경 파일
- `backend/requirements.txt`: pillow 12.3.0→13.0.0, pillow_heif 1.8.1→1.9.0
- `backend/requirements.lock`: 위 2종 + cryptography 49.0.0→51.0.1, pyasn1 0.6.4→0.6.5, dnspython 2.8.0→2.9.2, certifi 2026.6.17→2026.11.20; python-jose·ecdsa·rsa 제거(어떤 패키지도 요구하지 않고 코드·테스트·스크립트가 import 하지 않음; 서명은 PyJWT. 수정 버전이 없던 2건 해소)
- `backend/app/modules/dashboard/service.py`: docstring 줄바꿈만(E501)
- `tests/backend/integration/xcut_audit/test_derived_columns.py`: 미사용 `import pytest` 제거(F401)
- 코드 동작 변경·단언 약화 없음. DDL·운영 farm_db·matrix/test_cases 수정 0, 커밋·푸시 0.

## 검증(최초 실행, 재시도 없음)
| 항목 | 결과 |
|---|---|
| 전체 `pytest tests/backend tests/qa tests/nfr/sec tests/nfr/ops`(단일 프로세스, --tb=short) | 7,506 통과 · 3 skip · 4 xfail · 0 실패, 45분 32초. WO-506 기준(7,513건 중 7,506 통과·3 skip·4 xfail)과 동일, 감소 0. `reports/junit-first-WO-440-full.xml`, 로그 `reports/pytest-WO-440-full.log` |
| 의존성 갱신 직전 부분 회귀 | 308 통과·4 xfail (`reports/junit-first-WO-440-before.xml`) |
| 갱신 후 부분 회귀(nfr/sec·files·work_log_photo·disaster·growth·storage_disposal·단위 files/webpush·notification) | 855 통과·4 xfail (`reports/junit-after-WO-440-subset.xml`); 업로드 10MiB 413/415·썸네일·EXIF 포함 |
| `pip-audit -r backend/requirements.lock --no-deps` | 취약점 0건(74 패키지), `reports/pip-audit-WO-440.json`(비밀 없음). 해소 불가 항목 없음 |
| `ruff check`(CI 명령) | 0건 (CI 범위 밖 `tests/nfr` 등은 기존 비필수 37건 그대로) |
| `mypy app` | 319 파일 0건 |
| `python -m app.db.sweep` | 고아 test_* 스키마 0(--drop 0건 삭제) |
참고: 4 xfail 은 기존 strict xfail 이고 이번 변경 전후 동일.

## 목표 3 — 사용자 조치 절차(키 값은 어디에도 출력·기록하지 말 것)
개발용·git-ignored `.env` 의 VAPID 개인키 일부가 WO-506 중 도구 출력에 노출되었다(파일 기록은 없음). 개발 전용이며 운영용 키는 아직 존재하지 않는다.
1. py-vapid 로 새 키쌍을 생성한다(`vapid --gen` 등, 생성 파일·출력은 화면에 공유하지 않는다).
2. `.env` 의 `VAPID_PUBLIC_KEY`·`VAPID_PRIVATE_KEY` 를 사용자가 직접 새 값으로 교체한다(`VAPID_SUBJECT` 유지). 이전 키 파일은 폐기한다.
3. 프런트가 공개키를 빌드 시점에 쓰면 새 공개키로 프런트를 다시 빌드한다.
4. 기존 개발 DB 의 푸시 구독은 무효가 된다(개발 환경이므로 허용; 브라우저에서 재구독).
5. 교체 후 알림·푸시 테스트(`tests/backend/integration/notification`, `tests/backend/unit/webpush`)를 실행해 통과를 확인한다(스텁 기반이라 키 값에 의존하지 않음).
6. 운영용 VAPID 키는 Gate 5 에서 별도로 생성한다(저장소·로그 밖 비밀 저장소).
