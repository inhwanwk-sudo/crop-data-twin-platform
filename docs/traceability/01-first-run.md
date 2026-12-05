# trace_check.py 최초 실행 결과 (dry-run)

- 실행: `python scripts/trace_check.py` (dry-run, `--write` 없음 — `matrix.csv`/`TRACEABILITY_MATRIX.md`는
  건드리지 않았다)
- 실행일: 2026-11-07
- 종료 코드: `0`

## 콘솔 출력

```
[trace_check] rows=164 be_tagged_FRs=0 fe_tagged_FRs=0 ddl_tables=75 junit_testcases=0
[trace_check] defects found: 0
[trace_check] dry-run — 파일을 갱신하려면 --write 를 추가하세요.
```

## 해석

- `be_tagged_FRs=0`, `fe_tagged_FRs=0`, `junit_testcases=0`: 예상된 정상 결과다. `backend/`·`frontend/`
  디렉터리와 테스트 리포트가 이 저장소에 전혀 없는 설계 단계이므로(`CLAUDE.md`: "현재 상태: 이 저장소에는
  아직 애플리케이션 소스 코드가 존재하지 않는다"), `@trace` 태그도 JUnit 리포트도 찾을 수 없는 게 맞다.
- `ddl_tables=75`: `database/ddl/*.sql` 전체(적용 여부와 무관하게 초안 포함)에서 발견한 `CREATE TABLE`
  고유 테이블명 수. `matrix.csv`의 `DB_Tables`는 Stage 2 작성 시 **운영 DB에 실제 적용된** 74개 업무
  테이블만 기준으로 검증했으므로, 이번 스캔의 75개(초안 DDL 4건 — `009`/`011`/`012`/`015` — 이 추가한
  `evidence_photo`, `field_assignment`, `material_safety_stock`, `nav_menu`, `phone_otp`,
  `user_terms_consent_log`, `field_alias` 7개 포함)보다 적다. 이 차이는 결함이 아니라
  **"DDL에 설계됨" vs "운영 DB에 적용됨"**이 서로 다른 질문이라는 걸 보여준다 — `trace_check.py`의
  DB_Status 판정은 전자(설계 존재 여부)를 묻는 게 설계 추적성 목적에 더 맞아서 의도적으로 전체 DDL을
  스캔한다. 이 7개 테이블을 인용하는 FR이 있다면(예: `nav_menu`↔FR-MENU-01, `field_assignment`↔
  FR-WORK 계열) 지금 당장은 통과하지만, DDL 9/10/11/12/15가 운영 DB에 실제 적용되기 전까지는 실무상
  "DB_Status=Done"이 "스키마 설계는 끝났다"는 뜻이지 "이 테이블로 쿼리할 수 있다"는 뜻은 아니라는 점을
  구현 단계 착수 시 다시 확인할 필요가 있다([REVIEW_REQUIRED] — 운영 반영 전 DDL 9/10/11/12/15 각각의
  승인·적용 상태는 `CLAUDE.md`의 문서 지도 표를 보라).
- `defects found: 0`: `DB_Status`가 `Blocked`(즉 `DB_Tables`에 적힌 테이블이 *어떤* DDL 파일에도 없음)인
  행이 하나도 없다는 뜻이다. 이는 Stage 2에서 `DB_Tables`를 이미 74개 운영 테이블 목록과 대조해 걸러낸
  결과이므로 당연한 결과이지만, 자동화 장치가 그 검증을 스스로 재현할 수 있다는 걸 이번 실행으로 확인했다.
- `BE_Status`/`FE_Status`/`Test_Status`는 164건 전부 `Not Started`/`Not Written`으로, `Overall`도 164건
  전부 `Not Started`로 재계산되었다(콘솔에는 요약만 찍고 `--write`를 안 줬으므로 `matrix.csv` 파일 자체는
  그대로다 — 이미 Stage 2에서 동일한 값으로 채워져 있었으므로 내용 변경은 없다).
- Core 결함 0건이므로 CI 게이팅 종료 코드는 `0`(통과)이다.

## 다음 실행 시 기대되는 변화

구현 단계가 시작되어 `backend/`·`frontend/` 코드에 `@trace FR-xxx` 주석이 붙고 테스트가 JUnit XML로
리포트되기 시작하면, 재실행 시 `be_tagged_FRs`/`fe_tagged_FRs`/`junit_testcases`가 0보다 커지고 해당
FR 행들의 Status가 자동으로 `Done`/`Passing` 등으로 바뀐다. `--write`를 주면 그 결과가 `matrix.csv`에
반영된다(이번 실행에서는 의도적으로 `--write` 없이 돌려, 파일이 안전하게 그대로 유지되는지 확인했다).
