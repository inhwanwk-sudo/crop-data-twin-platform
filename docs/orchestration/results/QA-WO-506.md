# QA-WO-506 — Gate 4 최종 독립 검증 기록 (2026-12-04)

판정·수치·결함·후속 표는 `RESULT-WO-506.md`, 사용자 전달용 요약은 `FINAL-REPORT-GATE4.md`, 결함 원문은 `DEFECTS.md`(QA-D-105~109 + 110개 분류표). 이 문서는 **검증 방식·독립성·한계와 케이스 정정 원문 보존**을 적는다.

## 1. 독립성과 방법
- 기준은 구현자 자기보고 JUnit 이 아닌 **이 WO 가 처음부터 다시 돌린 결과**다. 시작 전에 `reports/` 의 낡은 중간 JUnit 270개(구현 WO·qa WO 의 중간·최종 보고서, `junit-nfr-perf.xml` 제외)를 `reports/archive-selfreports/pre-WO-506/` 로 옮겨(삭제 아님, `MANIFEST.txt`) 이전 결과가 이번 판정에 섞이지 않게 했다. test-first 증거(`junit-first-*`)는 이동하지 않았고 `trace_check`·감사 스크립트가 원래 제외한다.
- **성능 NFR(`junit-nfr-perf.xml`)만 인용**했다: WO-438 이후 `backend/`·`database/` 가 바뀌지 않았음을 `git diff 94dbe84 0ccda47 -- backend database`(빈 결과)로 확인했고, WO-504 재측정은 WO-438 반영 후 코드로 이루어졌다. 의심이 생기면 `python tests/nfr/perf/run_k6.py --all` 로 재측정(약 1시간 40분).
- 모든 수치는 스크립트 집계다: `QA-WO-506-audit.py`(157 FR·`@trace`·Evidence), `QA-WO-506-catalog-check.py`(카탈로그 정합), `QA-WO-506-defect-class.py`(결함 분류), `scripts/trace_check.py`·`nfr_gate.py`. 손으로 계산한 값은 없다.
- 이 WO 는 새 테스트를 만들지 않았다(감사·집계 WO). 따라서 test-first(`junit-first-WO-506.xml`) 대상이 되는 새 테스트가 없고, 전체 최초 실행의 JUnit 을 `junit-first-WO-506-be.xml`·`-fe-unit.xml`·`-fe-e2e-{A..D}.xml` 사본으로 보존했다(사본은 trace 도구가 제외하므로 현재 판정은 같은 내용의 `junit-be-WO-506.xml` 등이 맡는다).
- 가드 우회·약화 없음: TC-DB-06·라우트 린터·권한 매트릭스·`trace_check` 를 수정하거나 우회하지 않았다. skip/xfail 은 전부 사유가 있고 xfail 4건은 `strict` 라서 결함이 해소되면 XPASS 로 알려준다(이번 실행은 4건 모두 xfail = 결함 재현 유지).

## 2. 확인했지만 이 WO 에서 하지 못한 것(정직한 한계)
- **로컬 단일 호스트**: 성능·복구 리허설·오프라인 시험은 개발 PC 값이다. 운영 크기 데이터·배포 구성(Compose·프록시·로그 회전)·실기기(Android/iOS 푸시·홈 화면 설치)·실사용자 입력 시간은 확인하지 못했다(Gate 5/6).
- **실 LLM·실 SMS·외부 데이터**: 호출 0(스텁·소켓 가드). GitHub Actions 는 한 번도 실행되지 않았다(원격 주소가 의심스럽고 푸시 금지).
- **운영 `farm_db`**: 메타데이터만 조회했다. DDL 19~29 는 임시 스키마에서만 검증(001+004~029 빌드 78 테이블).
- 실백엔드 E2E 의 `cycle_real` 시드는 원 드라이버가 없어 재구성했다(§4). W1·W2 실백엔드 일부의 드라이버가 저장소 밖이다(QA-D-109).
- 브라우저는 Chromium 계열만(데스크톱 1280×800·모바일 390×844). Safari·Firefox 미확인.
- axe 접근성은 WO-505 전수(사이드바 26 라우트+모바일 10) + 이번 전체 Playwright 안의 axe 점검 통과이며 id 가 필요한 상세 화면 일부는 범위 밖이다.

## 3. 사용성 관찰(정확성 결함과 분리 — 새로 측정한 것이 아니라 기존 QA 기록의 인용이며 이 WO 는 UX 를 새로 평가하지 않았다)
- SALES_MANAGER(SCR-HOME 승인 카드 → SCR-SETTLE): "정산 확정 대기" 카드의 링크가 `/forbidden` 으로 간다(SETTLEMENT_VIEW 부재, D-02, QA-WO-329 §9).
- SALES_MANAGER(SCR-SALE-01 로트 배분): `STORAGE_VIEW` 가 없어 로트 목록 대신 제안 조회로 우회, 재고 0 로트만 있는 작형은 "로트 없음" 으로 보인다(D-03, QA-WO-429 §10-2).
- FARM_MANAGER(SCR-CLOSE-01): 월마감 실행 버튼이 숨김+안내인데 화면 명세 표는 실행자를 FARM_MANAGER 로 적어 혼란(D-18, QA-WO-329 §9).
- FARM_OWNER·FARM_MANAGER(PC 목록 화면 전반): 목록이 `limit=500` 한 번만 읽고 페이지 이동 UI 가 없다(D-10).
- FIELD_WORKER(모바일 재해·시장위험·폐기 요청 등록): 진행 중 비활성은 있으나 서버 중복 방어는 없다(D-06, QA-D-083).

## 부록 A — `test_cases.csv` 주석 1행의 원문 (`QA-WO-506-case-corrections.py`)
### TC-NFR-21-01(SEC)
- 사유: PRD NFR-21 의 감사 대상에 '손익확정'이 있으나 API 명세 Core v1.26 에 손익을 확정하는 행위가 없다(`profit-summary` 는 조회·표시). WO-505 가 존재하는 행위(판매확정·정산확정·월마감·권한 부여/회수 + 시즌 마감·재오픈 요청/승인)만 검증했고 공백을 보고했다. 이 케이스의 범위를 행에 적어 초록 결과가 '손익확정 감사'의 증거로 읽히지 않게 한다. **Title·Preconditions·Steps·Expected 는 변경하지 않았다**(약화 아님).
- 원문 Spec_Ref: `PRD v1.23 NFR`
- 원문 Status: `Defined`
- 원문 Expected: `행위마다 audit_log 1건 이상(행위자·역할·사유·전후값)` (변경 없음)
- 새 Spec_Ref: 원문 + `[범위 주석 2026-12-04, WO-506 qa; …]` · 새 Status: `Annotated(WO-506; 범위 주석 — PRD NFR-21 손익확정 공백, 원문 Status=Defined)`
- 정정 전 파일 전체: git `HEAD` 의 `docs/traceability/test_cases.csv`.

## 부록 B — 케이스 정정 이력의 원문 보존 위치(점검 결과)
W5 전체에서 정정·재정의된 행은 330(Corrected 186·Redefined 144)이고 모두 아래 문서에 원문이 있다. 이 WO 는 이를 다시 확인했을 뿐 새로 바꾸지 않았다(위 부록 A 1행 제외).
| 문서 | 내용 |
|---|---|
| QA-WO-116·216·316·416 | PD-17 재지정(SCREEN/ROLE 골격)·명세 불일치 정정, 부록 A/B 에 원문 |
| QA-WO-119·229·232 | W1·W2 정정·재정의 |
| QA-WO-429 | OFFLINE 골격 20행 재정의(ADR-0065, 원문 부록 A-1)·추가 2행 |
| QA-WO-501 | AUTH-25 정정 10행(부록 A)·보강 136행 추가 |
| QA-WO-505 | `TC-NFR-09-01(SEC)` 400→413(Expected 원문은 문서·`Spec_Ref` 에 보존) |
| QA-WO-329 | 케이스 추가 10행(원문 없음, 추가) |
`NEW-*` 구 제안 ID 는 카탈로그·JUnit 이름에 0, 소스의 7줄은 옛→새 ID 매핑 docstring(QA-D-074 종결 확인).

## 부록 C — 이번 실행에서 내가 만든 오류(제품 결함 아님) 기록
1. 실백엔드 최초 실행에서 labor·material·equipment·work_log_admin·profit(폴더 공유)·cycle_real·w1 account 가 실패한 것은 **내가 스펙에 맞지 않는 드라이버를 골랐거나 드라이버 사본이 낡았기 때문**이다(RESULT §③ 표). 최초 실행 JUnit 은 `junit-first-WO-506-real-*-harness.xml` 로 보존했다.
2. work_log_admin 1차 재실행도 w233 드라이버라서 같은 이유로 실패(WO-224 전용 드라이버로 통과) — 로그 `rerun-WO-506-real-work_log_admin.log` 는 그 1차의 것이다.
3. `cycle_real` 시드 재구성 1·2차 실패(필지 면적 99,999 기본값·20,000)는 면적 값 선택 오류(`attempt1`·`attempt2` 로그 보존), 12,500㎡ 에서 통과.
4. `.env` 확인 중 여러 줄 PEM 값이 도구 출력에 노출됨(어떤 파일에도 기록하지 않음, RESULT §⑤-8).
5. `trace_check` 는 JUnit 이 비어 있으면 '결함 0' 을 내므로(archive 이동 직후 junit 6건) 그 값은 판정에 쓰지 않고 전체 실행 후 값만 썼다.

## 부록 D — 재현 방법
```
python docs/orchestration/results/QA-WO-506-audit.py          # 157 FR 감사표(w5_final_audit.csv, w5_done_candidates*.json)
python docs/orchestration/results/QA-WO-506-catalog-check.py  # 케이스 카탈로그 정합(--json 으로 상세)
python docs/orchestration/results/QA-WO-506-defect-class.py --md   # 결함 110개 분류표
python scripts/trace_check.py ; python scripts/trace_render.py --check ; python scripts/nfr_gate.py
```
실백엔드 드라이버(저장소 밖): 스크래치 `q506/chain506.sh`(46세션) + 재실행 드라이버 — 저장소로 옮기는 것이 QA-D-109 의 권고다.
