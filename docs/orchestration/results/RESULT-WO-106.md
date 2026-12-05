# RESULT-WO-106 — 사용자 초대 발송·수락·거절·회수·6일 만료 (FR-AUTH-11·24)

## ① 요약: 조건부 PASS (자기 보고, qa 재검증 전)
BE 케이스 17건 중 15건 통과, 2건(TC-FR-AUTH-11-05 문구 일부, TC-FR-AUTH-11-06 문구 일부)은 **케이스 ↔ ADR-0071 충돌**로 사유와 함께 실패로 남김(§5-1, qa 정정 요청). skip/xfail 0, DDL·명세·matrix·케이스·DECISIONS·core·main 수정 0, 커밋·푸시·설치·git 되돌리기 0, public 접근 0(임시 스키마만).

## ② 변경 파일 (수정 가능 경로 밖 0건)
- `backend/app/modules/invitation/{__init__,schemas,service,router}.py` (신규)
- `tests/backend/integration/invitation/{conftest,inv_tcmark,test_invitation_send,test_invitation_respond,test_invitation_cancel}.py` (신규)
- `docs/orchestration/results/RESULT-WO-106.md`

엔드포인트: `POST·GET /farm-businesses/{id}/invitations`(ACCOUNT_INVITE, 농가 필수), `POST /invitations/{id}/accept|decline`(본인 인증만), `POST /invitations/{id}/cancel`(ACCOUNT_INVITE + 발송자). `expire_invitations(conn, now=None)`는 `app/modules/invitation/service.py`에 있음(등록은 §6).

## ③ 실행 결과
- 구현 전 첫 실행(실패 저장): `python -m pytest tests/backend/integration/invitation -x --junitxml=reports/junit-it-invitation-first.xml` → 1 failed(라우트 없음).
- 구현 후 최초 전체 실행: 5 failed / 77 passed → 실패 3건은 내 테스트 오류(응답의 시간대 표기 비교 2, 공유 스키마에서 sweep 건수 정확 일치 1)를 테스트 쪽 비교 방식만 고쳐 해소(케이스 의미 불변). 최종 `python -m pytest tests/backend/integration/invitation -p no:cacheprovider --junitxml=reports/junit-it-invitation.xml` → **80 passed, 2 failed**(아래 문구 충돌 2건). 
- `ruff check backend tests/backend/integration/invitation` 통과(전체 `ruff check`의 남은 1건은 타 WO `tests/backend/integration/field/conftest.py` C408). `mypy backend/app` → Success, 94 files.
- `tests/qa` 동시 실행: 라우트 린터 R3가 accept/decline(권한 코드 없음 라우트)을 미등록으로 보고(§6 요청). 같은 R3에 WO-103b의 `/auth/password/change` 등 타 WO 라우트도 이미 걸려 있음. 이 실패들은 내 코드의 권한 선언 오류가 아니라 qa 허용 목록 미갱신.

## ④ TC 통과표
| TC | 결과 |
|---|---|
| 11-01(발송 FO·AM, 번호 정규화, 중복 PENDING 409) | PASS |
| 11-02(필수·형식·SYS_ADMIN/FARM_OWNER 역할 거부 16 변형) | PASS |
| 11-03(수락: 소속·역할 생성, `/auth/me` 반영, primary_role_code 불변) | PASS |
| 11-04(거절) | PASS |
| 11-05 | 형식 위반(빈값·공백·비문자·501자·여분 필드) PASS / **"reason 제거 → 400" 문구 FAIL(충돌)** |
| 11-06 | 사유 있을 때 audit 1건(행위자·역할·사유·전후) PASS / **"reason 없으면 400" 문구 FAIL(충돌)** |
| 11-07(FM·FW·SM·CO·SA 403, 타 계정·무인증) | PASS |
| 11-10(발송→수락/거절→목록) | PASS |
| 11-11(5일23:59 수락 가능, 정확히 6일 가능, 6일 1초 후 409+EXPIRED 기록, 거절도 동일, 목록은 쓰지 않고 EXPIRED 표시, sweep 동일 결과) | PASS |
| 11-12(다른 번호 403, 미인증 번호 403) | PASS |
| 24-01, 24-02, 24-03, 24-04, 24-07, 24-08 | PASS |
추가 검증: 수락 동시 2회 → 200+409, 제거된 소속·회수된 역할 재활성, 역할이 SYS_ADMIN인 행 수락 403(PD-27 #4).

## ⑤ 설계 공백·불일치(가정 포함)
1. **충돌(qa 정정 요청)**: TC-FR-AUTH-11-05 "정상 본문 {reason}에서 필수 필드를 하나씩 제거(reason) … 400", TC-FR-AUTH-11-06 "reason 없으면 400, 있으면 audit_log 1건". 그러나 ADR-0071 결정 1("본문은 선택 항목 reason")·API 명세 §14 decline 행("reason(선택)")이 사유를 **선택**으로 정함. ADR 기준으로 구현하고, 문구 그대로의 테스트 `test_decline_without_reason_is_400_literal_case_text`, `test_decline_audit_requires_reason_literal_case_text`를 실패로 남김. 정정안: 11-05는 "reason='' 또는 형식 위반만 400, 제거는 200", 11-06은 "reason 없이 200·audit reason NULL, 있으면 audit에 사유".
2. 초대 대상 식별은 휴대폰번호(명세 §14). 형식 `010-XXXX-XXXX`(하이픈 선택), 숫자만 저장.
3. [가정] 초대 가능 역할: FARM_MANAGER·FIELD_WORKER·SALES_MANAGER·ACCOUNT_MANAGER·CONSULTANT. 명세에 목록이 없어 SYS_ADMIN(PD-27 #4)·FARM_OWNER(역할 API로만 부여) 제외. 수락 시에도 재검증.
4. [가정] 중복 PENDING 409는 같은 농가·같은 번호 기준, 오류 코드 `CONFLICT`(ADR-0165 #6). 만료된 PENDING·거절·취소는 세지 않음.
5. [가정] 회수는 **발송자 본인**(WO·FR-AUTH-24 문구)이며 ACCOUNT_INVITE 필요. 같은 농가의 다른 ACCOUNT_INVITE 보유자는 403. ADR-0054 표는 "발송 권한 보유자"라 FARM_OWNER가 타인 초대를 회수하게 하려면 결정 필요. 회수 사유 필수(케이스 24-03, 명세에 사유 열 없음).
6. [가정] 만료된 초대 회수: 저장 상태 PENDING 또는 EXPIRED 모두 CANCELLED 허용(명세 0.0.10 "만료 초대도 cancel 가능", 지연 전환 시점과 무관한 결과).
7. [가정] 응답·감사에는 마스킹 번호만. 수락/거절 감사의 actor_role은 초대된 역할(수락 전 소속 역할이 없음).
8. 수락 시 만료는 `now > expires_at`일 때만(정확히 6일은 수락 가능).
9. sweep(`expire_invitations`)은 행위자가 없어 감사 행을 쓰지 않음(상태만 변경, 커밋은 호출자).
10. **공백**: 초대받은 사람이 자기 앞 초대 id를 알아낼 목록 API(`SCR-ACCOUNT-04-M` 받은 초대)가 명세에 없음. SYS_ADMIN 감독용(SCR-ACCOUNT-04 PC) 조회도 ACCOUNT_INVITE 미부여라 불가. 임의 도입하지 않음 — 설계 결정 필요.

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- qa: `tests/qa/route_lint.py` `NO_PERMISSION_ROUTES`에 `("POST","/api/v1/invitations/{}/accept")`, `("POST","/api/v1/invitations/{}/decline")`(본인 인증만, ADR-0071 #6) 추가.
- WO-007 소유: `worker/jobs.py`의 `build_registry`에 `invitation_expiry_sweep`(매일 03:00) 등록, 핸들러는 `app.modules.invitation.service.expire_invitations(conn)` 호출 후 커밋.
- 케이스 정정: §5-1.

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션. JUnit: `reports/junit-it-invitation.xml`(82건: 80 passed, 2 failed).

## ⑧ 남은 일
qa 케이스 정정·허용 목록 갱신, 워커 등록, §5-5·§5-10 결정.

---
## 추가(WO-106b): 워커 등록과 전체 회귀
- `backend/app/worker/jobs.py`(WO-007 소유, 이번에 한해 허용): `invitation_expiry_sweep`을 매일 03:00 Asia/Seoul로 `build_registry`에 등록(`make_invitation_expiry_sweep`, 핸들러는 `expire_invitations(conn)` 호출·로그, 커밋은 `run_locked`의 트랜잭션이 담당). `RESERVED_JOB_NAMES`에서 해당 이름 제거. 주입용 인자 `invitation_expire_fn` 추가.
- 테스트: `tests/backend/unit/files/test_worker_registry.py`(예약 이름 기대값 갱신 + 03:00 등록·스케줄러 케이스 추가), `tests/backend/integration/invitation/test_invitation_worker_job.py`(실행·커밋·만료 대상만 변경, 잠금 중 두 번째 실행 불가). 관련 10건 통과.
- `PENDING_DECISIONS.md`에 PD-106 기록(보류 3건: FARM_OWNER의 타인 초대 회수, SYS_ADMIN 감독 조회, 받은 초대 목록 API).
- 전체 `python -m pytest tests/backend/unit tests/backend/integration tests/backend/db` → **1487 passed, 16 failed**(1121 s, `reports/junit-be-wo106b-all.xml`). 실패 16건: 본 WO의 문구 충돌 2건(11-05·11-06 literal) + WO-103b의 literal_case_text 14건(signup 26-03 ×7, otp 27-05 ×7, qa 정정 대기). 그 외 실패 0.
- `ruff check backend tests/backend` → 1건(타 WO `tests/backend/integration/field/conftest.py:157` C408), 내 파일 0건. `mypy backend/app` → Success, 94 files.
- `tests/qa` 미수정(허용 목록 갱신은 qa).
