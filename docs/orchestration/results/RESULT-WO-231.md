# RESULT-WO-231 — W3 사전 공통 FE (ApiClient postForm·getBlob, 역할 루프 분할, fake 정렬, 정정 모드, 사진 키 헤더)

## ① 요약
- **판정: 조건부 PASS** — 1~4항 완료·검증, **5항은 클라이언트 코드·모의 E2E까지만**(WO-230 RESULT 없음 → 실백엔드 검증 이월).
- 1 QA-D-054: `ApiClient.postForm`·`getBlob`(+`RequestOptions.timeoutMs`) 추가, `offline/transport.ts`·`work_log_admin/files.ts`의 직접 `fetch`·토큰 수동 부착 제거.
- 2 QA-D-063: 역할 루프 케이스 분할(단언 불변) + `playwright.config.ts` `timeout` 60 s·`workers` 6. 기본 구성 전체 **재시도 없이 2회 연속 실패 0**.
- 3 QA-D-061: `fakeWork.ts` FW 금액 응답을 실제 백엔드 형태로 정렬(sync = 200 + 항목 ERROR 403 `money_not_allowed`, 직접 호출 403).
- 4 QA-D-058 FE: SCR-WORK-M-01 정정 모드(`/m/work/mine` → `/m/work/:workLogId/edit`). 실백엔드 E2E 통과.
- 5 QA-D-053 FE: 사진 업로드가 `Idempotency-Key = photo_id`를 싣고 재시도는 같은 키. 모의 E2E 통과, 실백엔드 미실행.

## ② 변경 파일 (수정 가능 경로 밖 0건)
- `frontend/src/api/client.ts` — **추가만**: `postForm`·`getBlob`·`RequestOptions.timeoutMs`. 기존 메서드 시그니처·동작 불변(기존 `api_client.test.ts` 17건 그대로 통과). 내부적으로 `request`의 401 갱신 로직을 `execute`로 추출해 공유(JSON 경로의 요청·헤더·재시도 동작 동일).
- `frontend/src/offline/transport.ts`, `frontend/src/features/work_log_admin/files.ts` — `ApiClient` 사용으로 교체.
- `frontend/src/features/work_log_mobile/` — 신규 `correction.ts`·`correctionApi.ts`·`pages/MyWorkLogsPage.vue`·`pages/WorkLogCorrectionPage.vue`, 수정 `routes.ts`(2 라우트)·`pages/WorkLogQuickPage.vue`(정정 진입 링크, `WORK_LOG_UPDATE` 보유 시).
- `frontend/playwright.config.ts` — `timeout: 60_000`, `workers: PW_WORKERS ?? 6`만.
- 테스트: `tests/frontend/unit/api/api_client_form.test.ts`(11), `tests/frontend/unit/work_log_mobile/correction.test.ts`(5), `e2e/work_log_mobile/{work_log_correction,fake_alignment,photo_idempotency}.spec.ts`, `e2e/work_log_mobile/real/work_log_correction.real.ts`, `e2e/work_log_mobile/support/fakeWork.ts`.
- 역할 루프 분할(단언 불변): `work_log_mobile/work_log_quick.spec.ts`(`roleCheck` 7역할→케이스당 1역할), `notification/notification.spec.ts`(7역할 푸시 설정), `equipment/equipment_screen.spec.ts`(`TC-FR-EQUIP-02-05` 5역할), `work_log_admin/work_log_admin.spec.ts`(`TC-FR-WORK-06-14` 6역할+권한 일부 제한 1건). 이름은 `[<역할>]` 접미사만 추가, TC-ID 접두 유지.
- 공유 사이드바 테스트 파일 변경 없음. `docs/**`·`test_cases.csv`·`matrix.csv` 수정 0건.

## ③ 실행 명령과 최초 실행 결과
| 구분 | 결과 | JUnit/로그 |
|---|---|---|
| **구현 전 최초 실행** — 단위 | 11건 전부 실패 | `reports/junit-first-fe-WO-231-unit.xml` |
| **구현 전 최초 실행** — E2E(신규 3 스펙 × 2 프로젝트) | 28건 중 26 실패(24 failure + 2 error), 2 통과(대조군 `QAD061-owner`) | `reports/junit-first-fe-WO-231-e2e.xml` |
| `cd frontend && npm test` | 49 파일 511 통과 | `reports/junit-fe-unit.xml` |
| `npm run typecheck`, `npm run build` | 통과 | — |
| 신규 3 스펙 구현 후 | 28/28 통과 | `reports/junit-fe-wo231-e2e.xml` |
| **기본 구성 전체 Playwright 1회차**(재시도 없음) | 1282건 중 **1281 통과·1 skip(모바일 전용 규칙, 조건부)·실패 0**, 14.0분 | `reports/junit-fe-wo231-e2e-run1.xml`, `reports/wo231-playwright-run1.log` |
| **2회차**(연속) | 동일: 1281 통과·1 skip·실패 0, 14.1분 | `reports/junit-fe-wo231-e2e-run2.xml`, `reports/wo231-playwright-run2.log` |
| 실백엔드 정정 E2E(임시 스키마 `test_6712b663`, 종료 시 DROP) | 2/2 통과 | `reports/junit-fe-wo231-real.xml` |
- 환경: `PW_PORT=5181`, `PW_OUTPUT_DIR=../test-results-wo231`, `PW_JUNIT_FILE=../reports/junit-fe-wo231-e2e*.xml`. 실백엔드 포트는 5185(드라이버 스크래치 `w231_real.py`, 저장소 밖; 운영 `farm_db` public 접근 0).
- `python -m app.db.sweep`: 내 스키마 잔존 0. 목록에 남은 `test_d9103ec4`·`test_ea03d18f`·`test_fcf9f050`은 병렬 WO-230 소유로 보이는 활성 스키마라 건드리지 않았다(`--drop` 미사용).
- `src/api/` diff: `client.ts` 1개 파일, +57/−10. 추가: `RequestOptions.timeoutMs`, `ApiClient.postForm`·`getBlob`, 내부 `RawMode`·`execute`(기존 `request` 본문의 401 갱신부를 이동). 다른 파일 변경 없음.

## ④ TC 통과표
| 케이스 | 근거 |
|---|---|
| TC-FR-WORK-07-10 (FW 본인 정정 흐름: 목록→선택→사유·메모→저장, 사유 필수, 변경 없음, 마감 월 409, 오프라인 비활성, 동시 수정 409) | `work_log_correction.spec.ts` 5건 × 2 프로젝트 통과, 실백엔드 `real 정정 1` 통과 |
| TC-FR-WORK-07-11 (타인 일지·마감 월 타인 일지 차단, 권한 없음 직접 URL 차단, 금액 요청·표시 0) | 같은 스펙 4건 × 2 통과, 실백엔드 `real 정정 2`(서버 PATCH 403/404 확인) |
| TC-FR-WORK-10-12~14 (사진 업로드·오프라인 재시도) | 기존 `work_log_offline.spec.ts` 회귀 통과 + `QAD053-key`/`QAD053-two`(키 전송·재시도 동일 키) |
| QAD061 (fake 정렬) | `fake_alignment.spec.ts` 3건 × 2 통과 |
| TC-FR-WORK-02-05/03-05/04-05/05-04/01-05, TC-FR-EQUIP-02-05, TC-FR-WORK-06-14, TC-FR-PLAN-06-07 | 분할 후 케이스당 1역할로 통과(전체 2회) |
카탈로그 외 신규 케이스는 `QAD053-*`·`QAD061-*` 이름과 `@trace`로 표기(`test_cases.csv` 미수정, 행 추가는 WO-232).

## ⑤ 설계 공백·불일치(가정 포함)
- A-1 (가정) 정정 모드 라우트: 총괄 지정 없음 → `/m/work/:workLogId/edit`(+ 목록 `/m/work/mine`). 둘 다 `meta.screenPrefix = SCR-WORK-M-01`, `permission = WORK_LOG_UPDATE`. 화면명세 v1.33에는 정정 모드 필드표가 없어 구성은 ADR-0177 §4와 API(`PATCH /work-logs/{id}`: details·category·extra_data + reason + expected_updated_at)에 맞췄다. **정정 대상은 작업 내용(메모) 한 필드와 사유**로 한정(작업량은 `PATCH` 대상 아님 — ADR-0148; 자재·인력·장비는 FW 금액 금지·별도 API라 이 화면에서 제외, 화면에 "관리자에게 요청" 안내). 분류(`category`)는 자유 텍스트 규칙이 불명이라 제외.
- A-2 (가정) 목록은 `GET /work-logs?farm_business_id=`을 받아 클라이언트에서 `user_id == 내 app_user_id`·미취소로 한 번 더 거른다(서버가 FW 범위를 이미 제한하지만 방어선). 서버 쪽 "내 일지만" 필터 파라미터는 API에 없다.
- A-3 마감 월: 서버 409 `CLOSED_PERIOD`일 때만 안내("농장 관리자에게 요청")하고 재오픈 링크는 두지 않았다(FW는 재오픈 권한 없음). 사전 비활성화는 `close-status` API(WO-310, QA-D-056) 이후 후속.
- A-4 정정은 온라인 전용: `outbox.online`이 false면 저장 버튼 비활성 + 사유 문구, 입력값은 화면에 유지. 오프라인 큐에 정정을 쌓지 않는다(API §0.5.5).
- B-1 (불일치) 화면명세 SCR-WORK-M-01에 정정 모드 정의 없음(QA-D-058의 ① 설계안은 ADR-0177 §4로 채택됐으나 명세 본문 반영은 설계 후속). 명세 보강 필요.
- B-2 `timeoutMs`는 응답 **헤더 도착까지**만 적용한다(본문 스트림 중 정지는 감지하지 않음). 사진 60 s 기본. 필요하면 후속에서 본문 읽기까지 확장.
- B-3 `playwright.config.ts` `workers` 6은 이 PC에서 8워커 시 관찰된 부하 실패(QA-D-063)를 줄이기 위한 값. 다른 PC에서는 `PW_WORKERS`로 조정. 나머지 `test.slow()`(account·auth·farm_business·field·home·invitation·master·menu·shell_me, labor·material·crop_cycle·work_plan 일부)는 **수정 가능 경로 밖이거나 단일 케이스 안 순차 비교라 분할하지 않고 유지**했다(단언 불변, 전체 2회 통과). labor·material·crop_cycle·work_plan 등 허용 경로 안의 나머지 루프 분할은 손대지 않았다 — 전체 2회 실패 0이라 필요성이 증명되지 않았고 단언 보존 위험이 더 커서다.

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- 없음(동결 파일은 WO가 허용한 `src/api/client.ts` 추가분만).
- **5항 이월 (WO-230 RESULT 생성 후)**: ① 실백엔드에서 같은 `photo_id` 키로 재전송 시 새 `work_log_photo` 없이 최초 응답(같은 `file_id`)이 오는지, ② 키 형식 제약(UUID v4, 128자 이하)이 `photo_id`와 맞는지 확인, ③ `real/` 스펙에 사진 업로드 재시도 1건 추가. 클라이언트는 이미 `Idempotency-Key: <photo_id>`를 보내며, 헤더가 없을 때의 서버 동작은 ADR-0177 §1대로 현행 유지라 WO-230 이전에도 회귀 없음(전체 E2E 통과).
- WO-232(qa): 카탈로그에 `QAD053`·`QAD061`·정정 모드 케이스 행 추가 검토. 07-10/07-11 현재 행의 대상 화면이 SCR-WORK-01/02 중심이라 SCR-WORK-M-01 정정 모드 재지정 필요(QA-D-058 acceptance 공백 해소).
- 사이드바: 정정 모드는 사이드바 항목이 아니다(SCR-WORK-M-01 접두 재사용). `sidebarRule.ts`·`menu_screen.spec.ts` 변경 불필요.

## ⑦ Evidence
- 커밋·푸시 미수행(메인 세션이 웨이브 종료 시 수행). 대상 FR: FR-WORK-07, FR-WORK-10, FR-WORK-02~05, FR-AUTH-04.

## ⑧ 남은 일
- 5항 실백엔드 검증(WO-230 PASS 후, 위 ⑥).
- QA-D-054(해결, QA 확인 대기), QA-D-058 FE(구현 완료, 카탈로그 재지정은 WO-232), QA-D-061(해결), QA-D-063(구조 개선 부분 해결: 핵심 루프 분할 + 한도 상향, 2회 연속 실패 0; 잔여 `test.slow()`는 유지).
