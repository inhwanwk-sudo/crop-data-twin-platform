# 추적성 자동화를 위한 코드/테스트/커밋 표기 규칙 (CONVENTION)

이 문서는 `docs/TRACEABILITY_MATRIX.md` / `docs/traceability/matrix.csv`의 BE_Status·FE_Status·
Test_Status·Overall을 **사람이 손으로 고치지 않고** `scripts/trace_check.py`가 코드·테스트 산출물을
스캔해 자동으로 갱신할 수 있도록, 앞으로 작성되는 코드/테스트/커밋이 지켜야 할 최소 표기 규칙이다.

구현 단계(Gate 4) 시작 전까지는 적용 대상 코드가 없으므로 전부 미래형 규칙이다. 지금 이 문서를 먼저
확정해 두는 이유는, 구현 단계에서 "추적 태그 없이 코드부터 작성" → "나중에 매트릭스와 코드가 다시
벌어짐" (CLAUDE.md가 경고하는, 과거에 이미 한 번 일어난 문제의 재발)을 막기 위해서다.

## 1. 코드 주석 — `@trace FR-xxx`

백엔드(FastAPI)·프론트엔드(Vue) 코드에서, 특정 FR을 구현하는 함수/엔드포인트/컴포넌트 선언 바로 위
한 줄에 다음 형식의 주석을 단다. 한 선언이 여러 FR을 구현하면 쉼표로 나열한다.

```python
# @trace FR-WORK-05, FR-WORK-08
@router.patch("/work-logs/{id}")
def update_work_log(...):
    ...
```

```vue
<!-- @trace FR-MASTER-01 -->
<script setup lang="ts">
```

- FR-ID는 `matrix.csv`에 실제로 존재하는 ID만 쓴다. 매트릭스에 없는 ID를 새로 지어 붙이지 않는다
  (새 FR이 필요하면 먼저 PRD에 등록하고 ADR/BMD로 근거를 만든 뒤에 FR-ID가 생긴다 — CLAUDE.md의
  "모든 결정은 ADR/BMD가 먼저" 규칙과 동일한 순서).
- 한 FR이 여러 파일/여러 계층(API+화면)에 걸쳐 구현되면, 각 파일에 동일한 FR-ID로 `@trace`를 반복해서
  단다. `trace_check.py`는 BE_Status는 백엔드 디렉터리에서, FE_Status는 프론트엔드 디렉터리에서 각각
  독립적으로 태그를 찾는다.

## 2. 테스트 이름/태그 — TC-ID 내재화

`matrix.csv`의 `Test_IDs` 컬럼은 `TC-{FR_ID}-01(IT)` / `TC-{FR_ID}-02(E2E)` 같은 `[PROPOSED]` 패턴을
쓴다(단위 테스트는 `UT`). 실제 테스트 코드에서는 이 TC-ID를 테스트 이름에 그대로 포함시킨다.

- pytest: 테스트 함수 이름 또는 마커에 TC-ID를 넣는다.
  ```python
  @pytest.mark.trace("TC-FR-WORK-05-01-IT")
  def test_work_plan_actual_comparison():
      ...
  ```
- Vitest/Playwright(E2E): `test()`의 title 문자열 맨 앞에 TC-ID를 넣는다.
  ```ts
  test("TC-FR-MASTER-01-02-E2E: 코드 마스터 생성 화면", async () => { ... });
  ```
- JUnit XML로 테스트 리포트를 뽑을 때(`pytest --junitxml=...`, `vitest --reporter=junit`) 테스트
  이름/마커에 박힌 TC-ID가 그대로 `<testcase name="...">`에 남아야 `trace_check.py`가 파싱할 수 있다.

## 3. 커밋 메시지 — FR-ID 내재화

구현 단계에서 하나의 FR을 구현/수정하는 커밋은 제목 또는 본문에 `FR-xxx` 토큰을 그대로 적는다
(여러 FR을 한 커밋에서 다루면 전부 나열).

```
feat(work-log): 계획 대비 실적 비교 API 추가 (FR-WORK-05)

fix(cost): 비용 귀속 로직 수정, 작업일지 수정이력 보강 (FR-COST-02, FR-WORK-08)
```

`trace_check.py`는 커밋 메시지는 1차 자동화 대상에 포함하지 않는다(코드/테스트 스캔만으로 BE/FE/
Test_Status를 판단) — 커밋 메시지 규칙은 사람이 PR 리뷰·릴리스 노트를 쓸 때 FR을 역추적하기 위한
보조 규칙으로 남겨 둔다.

## 4. 상태 판정 규칙 (trace_check.py가 적용하는 규칙)

| 컬럼 | Done 판정 | Blocked 판정 |
|---|---|---|
| BE_Status | `backend/` 아래 코드에 해당 FR의 `@trace` 태그가 1개 이상 있고, 그 파일이 구문 오류 없이 import 가능 | 태그는 있는데 import 실패 |
| FE_Status | `frontend/` 아래 코드에 해당 FR의 `@trace` 태그가 1개 이상 | — |
| DB_Status | `DB_Tables`에 적힌 모든 테이블이 `database/ddl/*.sql` 중 하나에 `CREATE TABLE`로 정의되어 있음(이미 매트릭스 작성 시 1회 확인했지만, DDL이 추가될 때마다 재확인) | 적힌 테이블 중 하나라도 어떤 DDL에도 없음 |
| Test_Status | 최신 JUnit XML 리포트에 해당 FR의 모든 `Test_IDs`가 `<testcase>`로 존재 + 전부 통과 | 하나라도 존재하는데 실패(failure/error) |
| Overall | 위 네 층(N/A 제외) 전부 Done + 모든 Test_ID Passing + `Evidence`(커밋/PR 등) 존재 | 네 층 중 가장 늦은 상태를 그대로 반영 |

구현 코드·테스트가 전혀 없는 현재 시점에는 전부 "Not Started/Not Written"이 정상이며, 이는 버그가
아니라 설계 단계의 당연한 결과다(`TRACEABILITY_MATRIX.md` 서두에도 동일하게 명시).

## 5. 이 규칙의 적용 범위

이 CONVENTION은 지금부터 작성되는 코드에만 적용을 "요구"한다. 과거에 존재했던 삭제된 백엔드 코드
(`backend/app/*.py` 등, 이번 git status에서 D로 표시된 파일들)는 이미 삭제되어 추적 대상이 아니다 —
구현 단계가 다시 시작되면 이 CONVENTION을 따르는 새 코드로 작성된다.

## 6. CI 연결 시점 [결정, 2026-11-10 사용자 확인]

`scripts/trace_check.py`는 지금(설계 단계) CI에 연결하지 않는다. **구현 단계(Gate 4) 시작 시점에
연결한다.** 이유: 이 저장소에는 아직 `backend/`·`frontend/`·테스트·CI 설정 자체가 없어, 지금 CI에
연결해도 실행할 CI 파이프라인이 없다 — 연결은 실제 코드가 생기는 시점에 의미가 생긴다.

구현 단계를 시작하는 사람이 할 일(지금은 하지 않음, 기록만 남김):
1. CI 설정(GitHub Actions 등)에 `python scripts/trace_check.py` 단계를 추가한다.
2. `--write` 없이 dry-run으로 돌려 콘솔 출력만 보고, Core 결함이 있으면(`exit 1`) 빌드를 실패시킨다.
3. 필요하면 `--write`로 `matrix.csv`를 실제로 갱신하는 별도 스텝(예: main 브랜치 머지 후)을 추가한다.

## 7. 횡단 규칙 FR (`Cross_Cutting`) [결정, 2026-11-12 사용자 확인]

별도 엔드포인트가 아니라 공통 규칙으로 구현되는 FR(마감 기간 409, 입력 검증, 권한 교집합, 삭제 금지 등)은
`matrix.csv`의 `Cross_Cutting=Y`로 표시하고 `Applies_To`에 규칙이 적용되는 엔드포인트·공통 규칙을 적는다.

- `API` 열이 비어 있어도 BE_Status는 N/A가 아니라 `Not Started`로 시작한다. `backend/` 코드에 `@trace FR-xxx`가 있으면 `Done`.
- 횡단 규칙 FR은 검증 테스트(`Test_IDs`)가 필수다. Test_Status가 `Passing`이어야 Overall=Done이 되며, `Test_IDs`가 없으면 결함으로 보고한다.
- `Applies_To`가 비어 있으면 결함으로 보고한다.
- Overall=Done은 위 조건에 더해 `Evidence`(커밋/PR)가 비어 있지 않아야 한다. 없으면 `In Progress`.

## 8. 도구 (2026-11-12)

- `python scripts/trace_check.py [--write]` — 상태 재계산·결함 보고. Core 결함(API/화면 미연결, 횡단 규칙 미충족, 테스트 실패 등)이 있으면 exit 1.
- `python scripts/trace_render.py [--check]` — `matrix.csv`에서 `TRACEABILITY_MATRIX.md`의 표 구간을 재생성(`--check`는 차이 여부만 확인). `--write`는 CSV 갱신 후 이 도구를 호출한다.
- Test_ID 표기: 매트릭스는 `TC-FR-X-01(IT)`, JUnit은 `TC-FR-X-01-IT`를 쓰며 `trace_check.py`가 같은 키로 정규화한다.
- Overall의 In Progress 판정은 BE·FE·Test 중 하나 이상이 Done/Passing일 때만이다. DB_Status=Done은 스키마 설계 존재를 뜻할 뿐이므로 진척으로 세지 않는다.

## 9. 케이스 정의와 구현 완료 정의 [결정, ADR-0155, 2026-11-14]

- 케이스 정의의 원본은 `docs/traceability/test_cases.csv`다. 매트릭스의 `Test_IDs`는 거기서 파생되며(`trace_check.py`가 갱신), 직접 고치지 않는다.
- 위 §4의 Test_Status·Overall 판정은 다음으로 구체화된다: **그 FR의 정의된 케이스 전부**가 통과해야 Passing, 하나라도 실패하면 Failing, 일부가 없거나 skip이면 Not Written(skip은 결함으로도 보고). Overall=Done은 BE·FE·DB·Test가 모두 충족 + Evidence가 있을 때만이다.
- `test_cases.csv`에 케이스가 없는 MVP FR, 정의되지 않은 TC-ID로 실행된 테스트는 결함이다.
- TC-ID 표기: FR `TC-{FR-ID}-{NN}({UT|IT|E2E})`, DB `TC-DB-{NN}(IT)`, NFR `TC-{NFR-ID}-01({PERF|LOAD|SEC|OPS|UX|E2E})`. JUnit에는 괄호 없이 `TC-FR-X-01-IT` 형태로 적어도 같은 키로 인식한다.
- 전체 전략은 `docs/design/영농경영플랫폼_테스트전략_v1.0.md`를 따른다.

