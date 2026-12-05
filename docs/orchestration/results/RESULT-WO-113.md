# RESULT-WO-113 — 기준정보 화면(SCR-MASTER-01~04)

## 1. 요약
**PASS(자기 보고, qa 독립 검증 전).** SCR-MASTER-01(코드 관리: 대분류·상세코드 탭, 이력), -02(작물·품종), -03(표준작업코드), -04(외부데이터 소스)를 구현했다. 대상 FE 케이스 22건(전부 E2E) 통과, skip 0. 실백엔드(임시 스키마) 6건 통과. 백엔드 WO-101/102와 qa(WO-116) 통과 후 작업했으므로 모의 모드(네트워크 경계 가짜)와 실백엔드 둘 다 실행했다.

## 2. 변경 파일(수정 가능 경로 밖 0건, 공유 파일 변경 0건)
- `frontend/src/features/master/`: `routes.ts`, `types.ts`, `rules.ts`, `api.ts`, `components/{MasterLayout,MasterReasonDialog,FormSelect,ReviewBadge}.vue`, `pages/{CodeManagePage,CropVarietyPage,WorkCodePage,DataSourcePage}.vue`
- `tests/frontend/e2e/master/`: `master_codes.spec.ts`, `master_crops_sources.spec.ts`, `master_roles.spec.ts`, `support/{masterFake,helpers}.ts`, `real/master_real.real.ts`
- `tests/frontend/unit/master/`: `rules.test.ts`(14), `badge.test.ts`(2), `api_routes.test.ts`(4)
- 임시 구성·구동 스크립트는 저장소 밖(scratchpad). 공유 `playwright.config.ts`는 수정하지 않았다.

## 3. 실행 명령과 결과
- **최초(구현 전) 실행**: `reports/first-run-master-fe-e2e-before-impl.xml` — E2E 12건 전부 실패(라우트 없음), `reports/first-run-master-fe-unit-before-impl.xml` — badge 스위트 실패(컴포넌트 없음). 정직한 기록: `rules.ts`·`types.ts`는 테스트보다 먼저 초안을 썼기 때문에 rules 단위 테스트(14)는 첫 실행부터 통과했다. 구현 후 첫 E2E 실행은 12건 중 9건 통과, 3건은 테스트 선택자 오류(범위 밖 첫 쓰기 선택, 닫힌 대화상자의 라벨 중복, 한글 코드명 기대) 수정.
- `cd frontend && npm test` → 16 files, **143 passed**(master 20). `reports/junit-fe-unit.xml`.
- `npm run typecheck` → 오류 0. `npm run build` → 성공.
- E2E(PC 1280×800 + 모바일 390×844, 모의 API): `npx playwright test master` → **164 passed, 0 failed, 0 skipped**(`reports/junit-fe-e2e-master.xml`). 전체 스위트(타 WO 포함) **325 passed, 1 skipped**(WO-008의 기존 모바일 전용 44px skip). axe(wcag2a/2aa/21a/21aa) serious·critical 0은 테스트마다 단언(PC·모바일).
  - 주의: 기본 구성(포트 5174)은 병렬 에이전트(WO-114)가 점유해 같은 구성에 포트 5181만 바꾼 사본(scratchpad)으로 실행했다. 기본 `reports/junit-fe-e2e.xml`은 갱신하지 않았다(메인이 기본 구성으로 재실행 필요).
- 실백엔드: 임시 스키마 생성 → 일회용 사용자 4명(농장 대표·시스템 관리자·농장 매니저·현장작업자) → uvicorn → `master_real.real.ts` **6 passed**(`reports/junit-fe-e2e-master-real.xml`) → 스키마 DROP 확인. 운영 public 접근 없음, 값 비기록.

## 4. TC 통과표(모의 E2E, PC+모바일 각 1회; ROLE은 역할별 7개)
| TC | 유형 | 대상 | 결과 |
|---|---|---|---|
| MASTER-01-20 | SCREEN | -01, -03 | PASS |
| 01-21 | ROLE | -01·03 (7역할) | PASS |
| 01-25 | ACCEPT | 상세 등록→수정→사용 중지(-01), 작물(-02) | PASS |
| 02-11 / 02-12 | SCREEN / ROLE | -02 | PASS |
| 03-05 / 03-06 | SCREEN / ROLE | -04 (현장작업자 403·URL 차단) | PASS |
| 04-04 / 04-05 | SCREEN / ROLE | -01 이력 | PASS |
| 05-04 / 05-05 | SCREEN / ROLE | -01 불변 코드·표시명 | PASS |
| 06-04 / 06-05 | SCREEN / ROLE | -01 대분류 1:N | PASS |
| 06-07 | ACCEPT | 계층 들여쓰기 | PASS |
| 07-09 / 07-10 | SCREEN / ROLE | -01 대분류 등록·수정 | PASS |
| 08-04 / 08-05 | SCREEN / ROLE | 생육단계 10·비용항목 14 | PASS |
| 09-13 / 09-14 | SCREEN / ROLE | -02 확장 작물 4종 | PASS |
| 10-04 / 10-05 | SCREEN / ROLE | 재배방식 잠정·하이픈 | PASS |
실패 TC 0. 잠정 배지: 단위 `badge.test.ts` + E2E(10-04, 02-11, 실연동).

## 5. 설계 공백·불일치(가정, 메인이 PENDING_DECISIONS에 올릴 것)
1. **PATCH /data-sources/{id} 없음**(Core 백엔드 GET/POST만, PATCH는 Extended FR-DATASRC-01). 화면 명세의 수정·사용 금지는 **비활성 + 사유 표기**로 구현. 잠정 판단, Extended WO에서 활성화.
2. **-04 필드표 불일치**: API는 `source_url`·`license_type` 필수인데 명세는 source_url 없음·license_type 선택 → 둘 다 필수 입력으로 추가. Extended 필드(이용범위·확인일·제한사항)는 비활성 표시·미전송(ADR-0075).
3. **-02**: API 품종 생성에 `variety_name`·`attributes` 필수인데 명세 필드표에 없음 → 품종명 입력 추가, attributes는 `{}` 전송. 작물 생성은 `name`·`category_detail_id`(작물 대분류) 필요 → 입력 추가. 작물코드는 명세대로 5종만 허용(클라이언트 검증)·수정 시 잠금.
4. **-03**: 명세 생육단계 "선택"이나 API 필수 → 필수로 처리.
5. **-01**: 대분류 생성 API는 `category_code`도 요구하나 명세엔 대분류 코드 1개 → 시드 관례(group = code)로 같은 값 전송. 대분류 "사유 없는 사용여부 편집"(명세) vs API(미사용 시 사유 필수) → **API 우선**, 미사용 선택 시 사유란 조건부 노출. 상세코드 `confidence_level`은 API가 쓰기를 받지 않아 읽기 전용 표시.
6. **주 역할 표기**: -02·-03 명세의 "FARM_MANAGER"는 오기(ADR-0112)로 보고 권한 코드(CODE_MASTER_MANAGE)만 사용. 쓰기 권한 없음 = 버튼 숨김 + "조회 전용" 안내(ADR-0057/0061). 권한 확인은 `/auth/me`.
7. **내비게이션**: `nav_menu`에는 SCR-MASTER(-01)만 있고 -02~04 행이 없음 → 각 화면의 "기준정보 화면" 링크 줄로 이동(권한 없는 링크 비노출). 관리자가 SCR-MENU-01에서 `SCR-MASTER-02/03/04` 접두사 행을 추가하면 Sidebar에도 연결된다(라우트 meta 지정됨).
8. 테스트 fixture: 공유 `seedPermissions.ts`(DDL 18)엔 현장작업자의 CODE_MASTER_VIEW가 없어(ADR-0167·DDL 23) master 가짜 백엔드에서 국소 보정. 공유 파일은 수정하지 않았다. DDL 23 포함 임시 스키마에서 실백엔드 현장작업자 조회 통과로 확인.
9. 케이스↔명세 충돌 없음(PD-17 재지정 행 기준으로 구현).

## 6. 공유 파일 변경 요청·다음 WO 메모
- 공유 파일 변경 없음. 메인: 기본 구성으로 전체 E2E 재실행해 `reports/junit-fe-e2e.xml` 갱신 필요(포트 충돌 때문).
- 변경 이력은 상세코드만 API 제공(`GET /code-details/{id}/history`). 작물·작업코드·품종 이력 API는 없음(명세 -02/-03의 "변경 이력"은 미구현으로 남음 → 필요하면 BE 요청).

## 7. Evidence
커밋 없음(웨이브 종료 시 메인). 매트릭스 상태 갱신은 qa.

## 8. 남은 일
qa 독립 검증, 위 가정 1~7 승인, Extended에서 데이터 소스 수정·금지 연결.
