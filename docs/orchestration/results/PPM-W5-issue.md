# PPM-W5-issue — W5 WO 발행 기록 (2026-12-04)

## 작성한 파일 (`docs/orchestration/wo/`)
- W5 qa: WO-501, WO-503, WO-504, WO-505, WO-506 (5개)
- W5 프런트: WO-502 (1개)
- 실행 순서·포트·공유 자원: W5_ORDER.md
- 이 기록: `docs/orchestration/results/PPM-W5-issue.md`
- 총 6개 WO(마스터 플랜 §W5 표와 번호·담당·FR·선행 일치, 표에 없는 번호는 만들지 않음). **전부 '발행됨(선행 대기)'** — 모든 WO의 선행에 WO-429(W4 게이트, 진행 중)를 포함했다.
- 수정하지 않음: MASTER_PLAN.md, STATE.md, PRD·ADR·BMD·API명세·화면명세, DDL, matrix/test_cases, 코드.

TC 건수는 `test_cases.csv`(1,620행)에서 집계했고 MASTER_PLAN §W5 표와 **일치**한다(스크립트로 확인): FR-AUTH-05 + FR-AUTH-25 BE 94(AUTH-05 2 + AUTH-25 92: 엔드포인트 23 × HAPPY·VALID·AUDIT 69 + STATE 16 + CLOSED 1 + PERM 1 + UT 1 + ACCEPT 4), FE 4, NFR 19(PERF 5·LOAD 1 = WO-504 6건, SEC 4·OPS 5·UX 1·E2E 3 = WO-505 13건). NFR-01·02·10·12는 케이스가 없는 전제 수치(테스트 전략 §8)로 WO-504 시드 규모에 연결했고, NFR-18은 TC-NFR-15-01이 소유한다.

## 불확실한 가정 (총괄 확인·처리 필요)
1. **NFR 케이스의 판정 방식(가장 중요)**: 로컬에서 Expected 전체를 확인할 수 없는 케이스는 **통과로 만들지 않고** 사유 기록 `skip`으로 두어 `nfr_gate.py`가 미통과로 세게 했다(ADR-0155 weaken 금지). 대상 4건: NFR-13(월 가용성은 운영 모니터링), NFR-15(백업 스케줄 산출물이 없음 — 복구 시점 계산은 로컬 확인), NFR-16(앱에 로그 회전·3개월 보관 설정이 없고 배포 구성 필요), NFR-WORK-01(현장 사용자 5회 측정). 통과 후보 9건: 09·19·20·21·14·17·WORK-02·DATASRC-01·PEST-01. 따라서 **Gate 4 종료 시 NFR 19건이 전부 초록이 되지는 않는다**(PD-18 권장안 1과 일치: OPS는 배포 환경에서). 대안은 카탈로그를 '로컬 부분/배포 부분'으로 재정의(ADR-0155 §2, 약화가 아니라 분리)하는 것 — 이 발행은 하지 않았고 qa가 제안하면 총괄이 결정한다.
2. **Gate 4 종료 판정의 보수적 기준**(WO-506 표): NFR 중 PERF·LOAD·SEC·E2E 미달은 미완료, OPS·UX 중 배포·실사용자 필요분은 사유 있는 미통과로 Gate 5/6 이월. 이 기준은 MASTER_PLAN에 없는 계획자 가정이다. 사용자가 "NFR 전부 통과 전에는 Gate 4 종료 불가"를 원하면 Gate 4 종료가 Gate 5(배포 환경) 이후로 밀린다.
3. **WO-504 단독 단계(S2)**: MASTER_PLAN L29는 501·503·504·505 병렬이지만 성능 측정은 다른 부하가 있으면 무효라 504를 분리했다(한도 3개와도 맞음). 마스터 플랜 병렬 열 수정은 총괄 몫.
4. **k6 미설치**: 환경 확인 결과 k6·Docker 모두 PATH에 없다(PD-03: 설치는 메인 세션, W5 직전). WO-504는 k6가 없으면 정지·보고하고 대체 도구로 게이트 케이스를 통과시키지 않는다.
5. **성능 측정 한계**: 개발 PC 단일 호스트 기준(PD-18 권장안 1)이며 API 워커 수는 기본 2로 가정(아키텍처 v1.2가 "구현 시 고정"으로 남김, 운영 Linux/Compose 값은 Gate 5). 합격은 3회 반복 모두 기준 충족(보수적). 로그인 제한(분당 20, QA-D-001)은 우회하지 않고 사전 로그인·토큰 갱신으로 대응하며, 그래도 불가능하면 정지·보고.
6. **PRD-vs-설계 공백(NFR-21 '손익확정')**: PRD NFR-21은 판매확정·정산확정·**손익확정**·월마감·권한변경을 감사 대상으로 쓰지만 API 명세 Core v1.26에 손익을 확정하는 행위가 없다(`confirmation_status` 표시만). WO-505는 존재하는 4종만 검증하고 공백을 보고한다. PRD 문구 정리 또는 ADR이 필요(PM 몫, 근거: API 명세 `profit-summary` 절).
7. **WO-505 경로 확장**: MASTER_PLAN 경로는 `tests/nfr/`·`ops_checks/`뿐인데 Playwright `testDir`이 `tests/frontend/e2e`로 고정이라 NFR E2E·UX·axe 스펙은 `tests/frontend/e2e/nfr/`에 두게 했다. WO-501·503·504·505·506에 `docs/orchestration/results/`·`DEFECTS.md`와 `test_cases.csv`(qa 케이스 추가·정정)를 추가했다(W4 qa WO 선례).
8. **케이스-명세 불일치(사전 식별)**: ① `TC-NFR-09-01` Expected '거부(400)' vs 명세(ADR-0087·아키텍처 §7) 413 → 명세를 따르고 qa가 케이스 정정 제안. ② `TC-FR-AUTH-25-01` 등 사전조건 문구의 자리표시자 오타(`권한 권한()`) → 허용·거부 역할은 Permission맵·역할 매트릭스에서 가져옴. ③ `TC-FR-AUTH-25-88`(UT CALC)이 가리키는 순수 함수가 카탈로그에 없음 → 취소 제외 합계 순수 함수를 대상으로 하고 근거를 RESULT에 쓰게 함.
9. **AUTH-25 카탈로그 범위**: 카탈로그는 23개 엔드포인트만 열거하지만 앱에는 판매·정산·자재/인력/장비 사용·마감 계열 등 정정·취소 라우트가 더 있을 수 있다. WO-501이 라우트 인벤토리로 전수 확인하고 카탈로그 외 라우트에 같은 4종 점검 보강 케이스(정식 `TC-` ID)를 추가하게 했다. 건수가 94를 넘는 것은 정상(추가·강화는 자유).
10. **같은 TC-ID 중복 소유**: `growth/test_growth_patch_cancel.py`·`storage/test_storage_lots.py`·`db/test_db_schema_cases.py` 등이 이미 AUTH-25/05 문구를 포함한다(grep). PD-19(마지막 JUnit이 이긴다) 때문에 WO-501이 한 곳으로 소유를 정리하도록 지시(기존 단언 약화 금지).
11. **실백엔드 E2E 단일 자원**: 프런트 프록시가 `127.0.0.1:8000` 고정이라 WO-503→505→502→506이 순차로만 쓴다. 잠금 파일 `reports/real-backend-8000.lock` 규약은 이 발행이 정한 보수적 관례(새 설정 도입 아님, 파일 한 개).
12. **qa·FE WO는 코드를 고치지 않는 구조**: W5 qa·FE WO는 코드를 고치지 않는다. 위반은 후속 수정 WO(아래 표)로 간다. MASTER_PLAN은 "위반 발견 시 수정 WO 발행"이라 적었으나 번호를 정하지 않았다 — 번호는 총괄이 부여한다(이 발행은 표에 없는 번호를 만들지 않음).
13. **GitHub Actions 첫 실행**: 원격 저장소·권한이 필요하고 푸시 금지이므로 W5에서 실행하지 않는다. WO-503은 `ci_select_tests.py` 로컬 드라이런으로 스모크 선택만 확인, 첫 실행은 Gate 5 인계(사용자 몫).
14. **복구 리허설 방식**: 슈퍼유저가 없고 `public` 읽기 금지라 `pg_dump -n <임시 스키마>` → 삭제 → `pg_restore` 방식을 가정했다(`CREATE DATABASE` 가능 여부는 미확인 — 불가 시 한계 기록). 업로드 볼륨 복원도 파일 수·해시 대조.
15. **axe 전수는 PRD NFR이 아님**: ADR-0157이 axe-core를 도구로 확정했고 기존 E2E에 axe 점검이 있어 WO-505에 보조 게이트로 넣었다(serious/critical 0). 정정·취소 다이얼로그는 WO-502 소유로 중복 방지.
16. **WO-503 변이 점검**: 소스 수정 없이 테스트 안 `monkeypatch`로 규칙을 끄는 방식(WO-316·416 선례). 8종 이상.
17. **발행 문서의 한계**: 사유 필드명·오류 코드·산식·권한 코드는 각 WO가 API 명세 Core v1.26·Extended v1.10·ADR·시드를 구현 시 우선 확인하도록 했고 이 문서에서 새로 정하지 않았다. 새 결정이 필요한 경우(새 열·테이블·권한 코드)는 정지·보고 조건으로 막았다.

## 후속 수정 WO 후보 (번호 미부여 — 총괄이 발행 요청, 각 WO 본문·W5_ORDER와 연결)
W3·W4 설계 후속 목록 중 **구현 범위 안의 소규모 정합**과 W5 발견 위반을 처리하는 후보다. 해당 WO(501~505)는 테스트를 먼저 고정(strict xfail)하고, 구현은 아래 후보가 한다.

| 후보 | 내용 | 수정 가능 경로(제안) | ADR/결정 전제 | 선행·단계 |
|---|---|---|---|---|
| B-1(BE) | **W3 파생 방식 교체**(DDL 29 반영 후): ① `payment_log.updated_at/by`를 낙관적 잠금 토큰으로 사용(현재 감사 시각 파생) ② `sales_log.sales_channel_name`(채널 OTHER 명칭) 저장·응답 ③ `cost_log.equipment_code_id` 설정과 장비 비용 집계(현재 `source_table='equipment_code'` 대체) ④ `evidence_photo.description` 서비스 반영(ADR-0181 결정 3) + 회귀 | `backend/app/modules/payment`·`sales`·`cost`·`equipment`·`disaster`·`storage_disposal` 해당 부분, 각 테스트 폴더(기존 단언 약화 금지) | **없음** — ADR-0178 §5, ADR-0181 결정 2("별도 WO에서, 회귀 포함")·3이 이미 Accepted. 운영 DDL 29 적용은 Gate 5 | WO-501 별첨 A 후, S3. 임시 스키마는 001+004~029 빌드 |
| B-2(FE) | 등록 POST 중복 제출 방지(저장 버튼 진행 중 비활성) — QA-D-083 ① | `frontend/src/features/{growth,pest,disaster,storage,market_risk,…}` 등록 화면 | **없음**(FE 즉시 가능). ② 폐기 요청·시장위험에 `Idempotency-Key` 확장, ③ 동일 내용 단시간 중복 방어는 **ADR 필요**(ADR-0059 §0.5.3 확장) → 이번 후보에서 제외, WO-506 설계 후속 | WO-502 점검 후, S3 |
| B-3(BE/FE) | WO-501·502가 찾은 삭제 금지·사유·감사 위반 수정 | 위반 위치에 따라 | 위반 내용에 따라 | WO-501/502 후, S3 |
| B-4(BE, DDL 가능) | WO-504 미달 시 인덱스·사전집계·쿼리 정리 | 해당 모듈 + (DDL 30 초안은 메인 세션) | 아키텍처 §11 설계, DDL이면 ADR 필요 | WO-504 FAIL 후, S2 직후 |
| B-5(FE) | WO-505 axe 위반·출처/AI 표시 누락 수정 | 해당 화면 | 없음 | WO-505 후, S3 |

**ADR이 필요해 W5에서 구현하지 않는 항목(WO-506 설계 후속 표로 이월, 임의 구현 금지)**: SALES_MANAGER의 `STORAGE_VIEW`(로트 배분 판매 화면 접근) 부여 — Permission매핑표·역할 매트릭스 개정과 시드(DDL) 변경이 필요하고 현재 동작은 테스트가 단언 중, SALES_MANAGER `SETTLEMENT_VIEW`·QA-D-071(순이익의 정산 공제 반영)·QA-D-078·082·084, `inspection_org`/`certificate_no`(DDL+ADR 또는 명세 삭제), 폐기 요청·시장위험 멱등 확장, API 명세 Core v1.27/Extended v1.11 개정, ADR-0078 생육 필수 항목 검증, 계량표 사진 업로드 API, 목록 500행 상한 페이징 UI. 모두 기본값은 "현행 유지 + 보고"이며 권장안은 사용자 최종 보고에 모아 자동 승인 이력으로 남긴다.

## 총괄이 WO 발행(착수) 전에 처리할 것
W5_ORDER.md의 "총괄이 WO 착수 전에 처리할 것" 1~7항과 같다. 핵심: WO-429 PASS 확인, WO-504 전 k6 설치(PD-03), `pg_dump`/`pg_restore` 권한 확인, 후속 수정 WO(B-1~B-5) 필요 시 PPM에 발행 요청, Gate 5(운영 DDL 19~29 적용·배포·AI 실호출·실 SMS·CI 첫 실행)는 W5에 포함되지 않으며 별도 승인임을 사용자 최종 보고에 명시.
