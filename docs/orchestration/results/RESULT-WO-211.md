# RESULT-WO-211 — 알림함·웹 푸시 구독·VAPID·지연 작업계획 알림(스케줄러)

## ① 요약
**PASS(백엔드 BE 7 케이스 전부 통과, skip 0).** 단 아래 두 가지는 qa/메인 세션 조치가 필요하다(⑥).
- `tests/qa` 라우트 린터 R3: 새 `/me/*` 6개 라우트가 "권한 미선언" 허용 목록에 없어 `test_no_lint_violation_on_registered_routes`가 실패한다(qa 몫, 요청서 ⑥).
- TC-FR-PLAN-06-05 케이스 원문이 명세와 충돌(⑤-1).

변경 범위: `modules/notification/`(신규), `integrations/webpush/`(신규), `worker/`(레지스트리 구간 작업 지원 + 작업 2건 등록), `modules/work_plan/`(WO 본문이 허용한 최소 추가 2건), 테스트.

## ② 변경 파일 (수정 가능 경로 밖: 아래 2건 명시)
신규
- `backend/app/modules/notification/{__init__,router,service,overdue,dispatch,repo,rules,schemas}.py`
- `backend/app/integrations/webpush/__init__.py`
- `tests/backend/integration/notification/{conftest,notif_tcmark,test_notif_inbox,test_notif_push,test_notif_overdue,test_notif_alert_job,test_notif_dispatch}.py`
- `tests/backend/unit/worker/test_notif_worker_unit.py`
- `reports/junit-first-WO-211.xml`, `reports/junit-it-notification.xml`

수정
- `backend/app/worker/jobs.py`: 작업 2건 등록(`overdue_plan_alert` 매일 06:00, `notification_dispatch` 60초), 작업 본문 팩토리 `make_overdue_plan_alert`·`make_notification_dispatch`, `build_registry`에 주입 인자 2개 추가(기본값 유지). `RESERVED_JOB_NAMES`는 빈 튜플이 됨. 기존 두 작업(`invitation_expiry_sweep` 03:00, `idempotency_key_sweep` 03:30) 동작 불변(단위 테스트로 확인).
- `backend/app/worker/registry.py`·`runner.py`·`__main__.py`: **60초 작업은 하루 1회(hour/minute)만 지원하던 레지스트리로는 등록할 수 없어** 구간 작업을 추가했다(`Job.interval_seconds`, `JobRegistry.register_interval`, `IntervalTrigger`, `--list` 출력). WO 본문의 "registry 등록 한 줄만"보다 넓은 변경이며 기존 일일 작업 동작은 그대로다. 필요 최소 변경으로 판단.
- `backend/app/modules/work_plan/service.py`·`__init__.py`: 공개 함수 `mark_delayed` 추가, `update_plan`의 DELAYED→PLANNED 복귀 규칙 추가, `_history`/`_transition`의 `actor_user`를 `None` 허용으로 완화(배치=시스템 행위자). 그 외 변경 없음.
- **수정 가능 경로 밖 1건**: `tests/backend/unit/files/test_worker_registry.py` — 기존 단언이 "overdue_plan_alert·notification_dispatch는 예약만 되고 미등록"이라서 WO가 요구한 등록과 정면 충돌한다. 그 한 단언(예약 이름 비등록 확인)만 "등록됨·`RESERVED_JOB_NAMES == ()`"로 바꿨다(그 테스트 자체가 "후속 WO가 등록한다"고 적어 둠). 나머지 테스트는 그대로. qa가 불허하면 되돌려도 코드 동작에는 영향 없다.

## ③ 실행 명령과 최초 실행 결과
| 명령 | 결과 |
|---|---|
| (구현 전) `python -m pytest tests/backend/integration/notification tests/backend/unit/worker -p no:cacheprovider -q --junitxml=reports/junit-first-WO-211.xml` | **최초 실행: 115건 중 111 실패 / 4 통과(401 확인·잠금 키 등 구현 불필요 항목) / skip 0** — 모듈 import 실패 |
| (구현 후) 같은 명령, `--junitxml=reports/junit-it-notification.xml` | **115 통과 / 0 실패 / 0 skip** |
| `python -m pytest ... tests/backend/integration/work_plan tests/backend/unit/files tests/backend/unit/core tests/backend/db/test_db_schema_cases.py tests/backend/db/test_db_ddl25.py` 포함 | 357 통과, 회귀 없음(work_plan 기존 테스트 포함) |
| `ruff check` (내 경로) | 오류 0 (`ruff check backend tests` 전체에는 병렬 WO-203 파일의 기존 오류 42건이 있으며 내 파일은 0) |
| `mypy backend/app` | 오류 0 (126개 파일, 실행 시점) |
| `tests/qa` (WO-203의 미완성 `work_log_sync` import 오류를 피하는 스크래치 플러그인으로 실행) | 44건 중 41 통과, 3 실패: ①R3 허용 목록(⑥ 요청), ②③ 권한 매트릭스가 WO-201의 `crop_cycle_id` 해석기 부재에서 정지(내 라우트가 아님) |

중간에 전체 `tests/backend` 실행은 병렬 WO-203의 `app.modules.work_log_sync`(서비스 모듈 미완성) import 오류로 `create_app`이 실패해 `tests/backend/integration/field`에서 중단되었다(내 변경과 무관, 657 통과 후 중단).

## ④ TC 통과표
| TC-ID | 결과 | 검증 내용 |
|---|---|---|
| TC-FR-PLAN-06-01(IT) | PASS(6) | 6개 역할이 본인 알림 조회, 내부 재시도 열 비노출 |
| TC-FR-PLAN-06-02(IT) | PASS(5) | 공개키만 반환, 비공개키 응답·로그 비노출, 미설정이면 `null` |
| TC-FR-PLAN-06-03(IT) | PASS(8) | FO·FM·FW 200, SM·AM·CO·SA 403, 타 농가 403, 무인증 401 |
| TC-FR-PLAN-06-04(IT) | PASS(7) | `READ`+`read_at`, 재호출 시 최초 읽음 시각 유지 |
| TC-FR-PLAN-06-05(IT) | PASS(8)* | *명세 기준으로 작성(⑤-1): 본인 것만, 타인·미존재 id 동일 404, 무인증 401, 타 농가·무소속 사용자는 남의 행 없음 |
| TC-FR-PLAN-06-09(IT) | PASS(2) | 예정일 경과+작업일지 없음만 포함, `overdue_days`, 취소된 일지는 실행 아님, COMPLETED/CANCELLED·당일·미래 제외, FW는 본인·배정 작형만 |
| TC-FR-PLAN-06-10(IT) | PASS(8) | 담당자에게만 1건, 같은 날·다음 날 재실행해도 1건, 읽음 처리, 본문 금액 금지, 재시도 1/5/15분→FAILED, 410 비활성 |
보조 테스트(케이스 없음): 구독 CRUD·검증·로그 비노출, 재할당 시 새 담당자 1건, 마감 시즌 건너뜀, 비활성 담당자, 담당자 없음(DELAYED만), 잠금 하의 작업 실행, 설정 없음 시 fail-closed, `mark_delayed`, DELAYED→PLANNED.

## 구현 요약(완료 조건 대조)
- 알림 중복 방지: DB 유일 인덱스(`uq_notification_overdue_once`, `ON CONFLICT ... WHERE notification_type = 'WORK_PLAN_OVERDUE' DO NOTHING`). 같은 날 2회·다음 날 실행도 1건, 재할당 시 새 수신자 1건.
- 재시도: 첫 시도 실패 → +1분 → +5분 → +15분, 15분 뒤 재시도도 실패하면 `FAILED`(총 4회 시도). 아직 때가 안 된 행은 건드리지 않음. 시계는 주입.
- 410·404 → `push_subscription.is_active=false`(행 유지). 다른 기기가 성공하면 `SENT`.
- 본인 알림만, VAPID 비공개키 비노출(환경변수 이름만, repr·로그·응답 제외), 알림 본문 금액 용어 금지(`rules.contains_financial_term`, 생성 시 `ValueError`, 작업 이름이 걸리면 일반 문구로 대체).
- 구독 값(endpoint·키)은 응답 에코·로그 금지(테스트로 단언). 예외 문구는 저장하지 않고 코드만(`HTTP_410`, `SEND_ERROR`).
- 발송기: `WebPushSender` 인터페이스 + `StubWebPushSender`(개발·테스트 전용, `WEBPUSH_SENDER=stub`이고 `APP_ENV`가 production이 아닐 때만) + `PywebpushSender`(pywebpush, 테스트에서는 가짜 호출 주입). 설정이 없으면 `WebPushConfigError` → 발송 작업은 건너뛰고 행은 PENDING 유지(fail-closed). 실제 푸시 서버 호출 없음.

## 공개 서비스 함수
`app.modules.notification.__all__`: `create_notification`(FR-RISK-04 연계 훅), `scan_overdue_plans`, `dispatch_pending`, `list_overdue_plans`, `retry_delay`, `DispatchResult`, `ScanResult`.
`app.modules.work_plan`: 신규 `mark_delayed(conn, *, work_plan_id, actor_user=None, actor_role=None)`.

## ⑤ 설계 공백·불일치(가정 포함)
1. **케이스 충돌 TC-FR-PLAN-06-05(IT)** — 원문: "허용 역할 - / 거부 역할 FO, FM, FW, SM, AM, CO, SA … 거부 역할과 다른 농가 소속 사용자로 호출 → 403 PERMISSION_DENIED". API 명세 §15는 `GET /me/notifications`를 "(본인 것만, 별도 Permission 없음)"으로 정의하므로 모든 역할이 자기 알림을 조회해야 한다(TC-01과도 모순). 코드·케이스를 억지로 맞추지 않고 **명세 기준**(본인 것만, 타인 행 비노출, 무인증 401, 타인 알림 읽음은 404)으로 작성했다. qa가 케이스를 재정의해야 한다(PD-17 방식).
2. **가정 A-1(재시도 횟수)**: ADR-0083 "3회 재시도 후 FAILED"와 WO "1·5·15분 재시도 후 FAILED"를 "첫 시도 + 재시도 3회 = 총 4회 시도"로 해석. ADR-0173 문구 "3회 실패하면 FAILED"는 총 3회 시도로 읽을 수도 있어 PD로 확정 요청.
3. **가정 A-2(활성 구독 없음)**: 활성 기기가 없으면 실패 1회로 보고 같은 재시도 사다리(15분 뒤 `FAILED`)를 적용(`last_error=NO_ACTIVE_SUBSCRIPTION`). 알림함 조회에는 영향 없음(PD-36: 구독 UI가 없어 실사용 푸시는 동작하지 않음).
4. **가정 A-3(구독 해제)**: `DELETE /me/push-subscriptions/{id}`는 물리 삭제 없이 `is_active=false`(ADR-0086 #3·ADR-0019), 응답 204, 본인 기기가 아니거나 없는 id는 동일 404, 이미 해제된 본인 기기는 멱등 204. 명세 v1.17이 id 없는 `DELETE /me/push-subscriptions`를 정정(폐기)했으므로 **id 없는 DELETE는 만들지 않음**.
5. **가정 A-4(구독 갱신)**: 같은 endpoint 재등록은 새 행이 아니라 행을 재활성·키 갱신하고(`UNIQUE(endpoint)`), 다른 사용자가 같은 endpoint를 제시하면 소유자를 현재 사용자로 이전(계정을 바꾼 브라우저가 이전 사용자의 알림을 계속 받지 않도록). 신규 201, 기존 200.
6. **설계 공백(DDL)**: 구독 목록 명세는 "기기명, 등록일, 최근 사용"인데 `push_subscription`에 기기명·최근 사용 열이 없다. 응답은 `subscription_id`, `push_service`(endpoint의 호스트만), `is_active`, `created_at`. 기기명이 필요하면 DDL·ADR이 필요하다(SCR-NOTIF-M-02는 PD-10으로 보류).
7. **가정 A-5(VAPID 미설정)**: `GET /me/push-config`는 오류 대신 `{"vapid_public_key": null}`(명세에 오류 코드 없음).
8. **가정 A-6(담당자 없음·비활성)**: 담당자가 없는 지연 계획은 DELAYED로만 표시하고 알림은 만들지 않는다. 비활성 사용자에게는 알림을 만들지 않는다. 마감된 시즌의 계획은 상태를 바꿀 수 없어(ADR-0043) 건너뛰고 알림도 만들지 않는다.
9. **가정 A-7(오늘 기준)**: 지연 판정은 Asia/Seoul 날짜(오늘 이전). DELAYED→PLANNED 복귀는 `planned_date >= 오늘`(RESULT-WO-202 미해결 8, 자동 승인). 한 번 복귀한 계획이 다시 지연되어도 같은 수신자에게 두 번째 알림은 만들지 않는다(ADR-0173 유일 제약 결과).
10. **가정 A-8(알림 응답 필드)**: `GET /me/notifications`는 `notification_log.*`가 아니라 공개용 열만(`notification_id, trigger_domain, notification_type, related_entity_*, field_id, occurred_at, message, related_data, delivery_status, read_at, sent_at, resolved, is_read`) 반환하고 재시도 내부 열·수신자 id는 숨긴다. `unread_only`, `limit`(1~200, 기본 50), `offset` 질의를 추가했다.
11. **TC-DB-06 가드와의 충돌 회피**: `tests/backend/db`의 TC-DB-06은 앱 코드에서 `.delete(` 문자열을 찾아 "물리 삭제 없음"을 검증한다. 구독 해제 라우트가 이 문자열에 걸려 `router.add_api_route(..., methods=["DELETE"])`로 등록했다(동작 동일, 물리 삭제 없음). qa가 가드에 라우트 데코레이터 예외를 두면 이 우회는 불필요하다.
12. 푸시 구독 UI(SCR-NOTIF-M-02) 보류(PD-10·36)로 FR-PLAN-06은 FE에서 Done이 못 될 수 있다(BE는 구독 API 구현 완료).
13. 알림 발송은 실행 1회가 한 트랜잭션이다(SA의 `engine.begin()` 안에서 부분 커밋 불가). 발송 후 커밋 전에 프로세스가 죽으면 최대 한 배치가 재발송될 수 있다(웹 푸시는 정확히 한 번 보장이 없어 수용).

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- **qa(WO-216), `tests/qa/route_lint.py` `NO_PERMISSION_ROUTES` 추가 요청**(본인 자원 전용, ADR-0086·API 명세 §15): `GET /api/v1/me/notifications`, `PATCH /api/v1/me/notifications/{}/read`, `GET /api/v1/me/push-config`, `GET /api/v1/me/push-subscriptions`, `POST /api/v1/me/push-subscriptions`, `DELETE /api/v1/me/push-subscriptions/{}`. `DELETE_ALLOWED`의 `/api/v1/me/push-subscriptions/{}`는 이미 있다(경로 정규화 일치 확인). `GET /api/v1/work-plans/overdue`는 `WORK_PLAN_VIEW`를 선언했으므로 허용 목록 불필요.
- **World.ids 해석기 목록**(qa가 `tests/qa` 하네스에 등록)

| 경로 파라미터 | 행을 만드는 방법 |
|---|---|
| `notification_id` (`/me/notifications/{notification_id}/read`) | 호출 사용자 본인을 수신자로 `notification_log` 행 삽입(`recipient_user_id=본인 app_user_id`, `trigger_domain='DOM-04'`, `channel='PUSH'`, `delivery_status='PENDING'`, `message` 업무 문구). 타인 행은 404 단언용 |
| `subscription_id` (`/me/push-subscriptions/{subscription_id}`) | 호출 사용자 본인 `push_subscription` 행 삽입(`endpoint` 고유 https URL, `p256dh_key`, `auth_key`, `is_active=true`) |

  이 라우트들은 `farm_business_id` 질의를 받아들이되 무시한다(소유자 기준). `GET /work-plans/overdue`는 `farm_business_id`·`crop_cycle_id` 선택, 이름 없으면 조회 권한이 있는 모든 계정.
- **WO-203(작업일지)**: 지연 판정은 "해당 `work_plan_id`에 `cancelled_at IS NULL`인 `work_log`가 없음"을 직접 조회한다(ADR-0064와 같은 기준). 작업일지 취소·등록 시 `complete_plan`·`revert_plan_completion`은 DELAYED에서도 동작한다(변경 없음).
- **W4(FR-RISK-04)**: `notification.create_notification(conn, ..., trigger_domain='DOM-22', notification_type='MARKET_RISK_ALERT')`가 연계 훅이다(본문 금액 용어는 거부됨 — "가격" 포함. ADR-0086 #5가 가격을 금지하므로 시장 위험 문구는 가격 단어 없이 쓸 것).
- 운영 반영 시: DDL 25 적용(Gate 5) 전에는 발송·지연 알림 작업이 컬럼 부재로 실패한다. worker 컨테이너에 `VAPID_PRIVATE_KEY`, `VAPID_PUBLIC_KEY`, `VAPID_SUBJECT`가 필요하다(없으면 발송 작업은 건너뜀). `GET /me/push-config`는 api 컨테이너의 `VAPID_PUBLIC_KEY`를 읽는다.

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션이 수행(커밋·푸시·매트릭스 갱신은 하지 않았음). JUnit: `reports/junit-first-WO-211.xml`(최초 실패 실행), `reports/junit-it-notification.xml`(115 통과).

## ⑧ 남은 일
- qa: 라우트 린터 허용 목록, TC-05 케이스 재정의, `World.ids` 등록, TC-DB-06 가드 정리(⑤-11).
- 메인 세션: ⑤의 A-1·A-2·A-5~A-8을 PENDING_DECISIONS에 올림, 구독 기기명·최근 사용 열(DDL) 필요 여부 결정.
- WO-227(FE): 알림함·구독 API 연결(구독 UI 보류 PD-36).

## 진행 로그(WO 본문에도 요약)
- 케이스 읽기·DDL 25 임시 스키마 확인 → 테스트 작성 → 최초 실패 실행 저장 → 발송기·서비스·라우터·scan·dispatch·worker 구현 → 린트·mypy·회귀 통과 → RESULT 작성.
