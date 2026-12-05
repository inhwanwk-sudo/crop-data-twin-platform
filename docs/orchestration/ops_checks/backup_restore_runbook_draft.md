# 백업·복구 런북 (초안 — 운영 적용은 Gate 5)

근거: 아키텍처 v1.2 §4(`pg_dump` 매일 02:00, 14세대, uploads 일 1회 아카이브, RTO 8시간, RPO 24시간, 복구 훈련 월 1회). 이 문서는 WO-505의 **로컬 리허설**(`tests/nfr/ops/test_backup_restore_rehearsal.py`)에서 검증한 절차이며, 배포 산출물(스케줄·스크립트)은 아직 없다.

## 로컬 리허설 결과 (개발 PC 단일 호스트, PostgreSQL 15 클라이언트 도구)
`nfr14_restore_rehearsal_result.json` 에 마지막 실행값이 있다. 최근 실행: 79개 테이블·587행·사진 파일 3개, DB 백업 0.31초, DB 복원 1.11초, 업로드 복원 0.01초, 복원 후 확인·서비스 재개(health·로그인·조회·사진 서빙) 1.04초, **복구 합계 2.17초**(RTO 8시간 대비 충분).
한계: 데이터가 작고(수백 행) 같은 PC 안의 복원이며 네트워크 복사·운영 크기·Compose 재기동 시간이 없다 → 운영 환경 재리허설은 Gate 5/6에서 반드시 다시 한다.

## 절차 (스키마 한정 — 운영 `public` 을 읽거나 쓰지 않는다)
1. 백업: `pg_dump -Fc --no-owner -n <스키마> -f farm_YYYYMMDD_0200.dump` (접속 정보는 PGHOST/PGPORT/PGUSER/PGPASSWORD/PGDATABASE 환경변수로 전달, 명령줄에 쓰지 않는다).
2. 파일: uploads 볼륨을 `tar czf uploads_YYYYMMDD.tar.gz uploads`.
3. 회전: 가장 최신 14세대만 남기고 삭제(순수 규칙 `generations_to_delete`, 단위 검증 완료).
4. 복구: (장애 상황) 스키마 삭제 → `pg_restore --no-owner --exit-on-error -d <DB> farm_….dump` → uploads 압축 해제.
5. 권한: 앱 계정에 스키마 사용·테이블 권한 재부여(리허설에서는 `grant_app_user` 와 같은 효과의 단계).
6. 검증: 테이블별 행 수, 최신 시각(audit_log·work_log·sales_log·access_log·work_log_photo), 업로드 파일 SHA-256 대조 → `/health`, 로그인, 대표 조회 API, 사진 서빙.
7. 기록: 단계별 소요 시간과 합계, 복구 시점(백업 시각), 손실 범위.

## RPO
백업은 02:00 하루 1회이므로 최악의 손실은 백업 직전까지 약 23시간 59분(< 24시간). 리허설에서 백업 이후에 쓴 행이 복원 후 없음을 확인했다(손실 범위 = 백업 이후 쓰기).

## 아직 없는 것 (Gate 5 산출물)
- 02:00 스케줄(워커 잡 또는 호스트 스케줄러), 백업 스크립트, 외부 복사, 14세대 삭제 잡, 월 1회 복구 훈련 달력.
- 안티바이러스는 MVP 제외(아키텍처 §7). 
