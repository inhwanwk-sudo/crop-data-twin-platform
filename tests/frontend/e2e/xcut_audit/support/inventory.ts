// WO-502 screen inventory: every SCR of the W5 baseline (Core 42 + Extended 17 = 59, spec Core v1.33 / Extended v1.15) with its correction /
// cancel / end / revoke actions. `api` is the endpoint the frontend calls (frontend/src/features/*/api.ts); `reason` says whether the action
// takes a reason; `driver` links to an audit driver (support/drivers.ts, rules R1..R7 run on it); `proof` names the existing spec whose test
// covers an action that has no driver yet (static entries are reported as such in RESULT-WO-502, never counted as "audited by R1..R7").
// A screen without such an action is listed with the reason ("동작 없음"). The coverage spec (inventory_coverage.spec.ts) compares this table
// with the router, the feature api.ts files and the spec screen list, so a new screen or endpoint cannot be added without a row here.

export type ReasonMode = 'required' | 'optional' | 'none'
export interface InvAction {
  label: string
  kind: 'cancel' | 'correct' | 'end' | 'revoke' | 'reject' | 'deactivate' | 'release' | 'state'
  method: string
  api: string
  reason: ReasonMode
  perm: string
  /** Audit driver id when R1..R7 run on this action. */
  driver?: string
  /** Existing spec (path under tests/frontend/e2e) that proves the action when there is no driver. */
  proof?: string
  note?: string
}
export interface InvScreen {
  scr: string
  name: string
  surface: 'PC' | 'MOBILE' | 'PC+MOBILE'
  route: string
  actions: InvAction[]
  /** Why the screen has no correction / cancel action. */
  none?: string
}

const a = (label: string, kind: InvAction['kind'], method: string, api: string, reason: ReasonMode, perm: string, extra: Partial<InvAction> = {}): InvAction => ({ label, kind, method, api, reason, perm, ...extra })

export const INVENTORY: InvScreen[] = [
  { scr: 'SCR-COMMON-01', name: '로그인', surface: 'PC+MOBILE', route: '/login', actions: [], none: '인증 화면 — 정정·취소 대상 데이터 없음' },
  { scr: 'SCR-HOME-PC-01', name: '관리자 홈 대시보드', surface: 'PC', route: '/dashboard', actions: [], none: '조회 전용(집계)' },
  { scr: 'SCR-HOME-M-01', name: '모바일 홈/오늘 할 일', surface: 'MOBILE', route: '/m/home', actions: [], none: '조회·작업 시작 이동만' },
  { scr: 'SCR-NOTIF-01', name: '알림함', surface: 'PC+MOBILE', route: '/notifications', actions: [a('읽음 처리', 'state', 'PATCH', '/me/notifications/{id}/read', 'none', '(본인)', { note: '본인 알림의 읽음 표시 — 정정·취소 아님' })] },
  {
    scr: 'SCR-NOTIF-M-02', name: '푸시 알림 설정', surface: 'MOBILE', route: '/m/notifications/settings',
    actions: [a('기기 해제 / 알림 끄기', 'release', 'DELETE', '/me/push-subscriptions/{id}', 'none', '(본인)', { proof: 'notification/notification.spec.ts', note: '유일한 DELETE 라우트 — 본인 기기 구독 해제(is_active=false, ADR-0086·ADR-0019). 라벨은 삭제가 아닌 "기기 해제"·"끄기"' })],
  },
  { scr: 'SCR-MASTER-01', name: '기준정보 코드 관리', surface: 'PC', route: '/master/codes', actions: [a('사용 중지(대분류·상세코드)', 'deactivate', 'PATCH', '/code-details/{id}', 'required', 'CODE_MASTER_MANAGE', { proof: 'master/master_codes.spec.ts' }), a('대분류 수정', 'correct', 'PATCH', '/code-categories/{id}', 'optional', 'CODE_MASTER_MANAGE', { proof: 'master/master_codes.spec.ts', note: '변경 이력으로 기록' })] },
  {
    scr: 'SCR-MASTER-02', name: '작물/품종 관리', surface: 'PC', route: '/master/crops',
    actions: [a('작물 사용 종료', 'end', 'POST', '/crops/{id}/cancel', 'required', 'CODE_MASTER_MANAGE', { proof: 'master/master_crops_sources.spec.ts' }), a('품종 사용 종료', 'end', 'POST', '/varieties/{id}/cancel', 'required', 'CODE_MASTER_MANAGE', { proof: 'master/master_crops_sources.spec.ts' }), a('작물 수정', 'correct', 'PATCH', '/crops/{id}', 'optional', 'CODE_MASTER_MANAGE', { proof: 'master/master_crops_sources.spec.ts' }), a('품종 수정', 'correct', 'PATCH', '/varieties/{id}', 'optional', 'CODE_MASTER_MANAGE', { proof: 'master/master_crops_sources.spec.ts' })],
  },
  { scr: 'SCR-MASTER-03', name: '표준작업코드 관리', surface: 'PC', route: '/master/work-codes', actions: [a('사용 중지', 'deactivate', 'PATCH', '/work-codes/{id}', 'required', 'CODE_MASTER_MANAGE', { proof: 'master/master_codes.spec.ts' })] },
  { scr: 'SCR-MASTER-04', name: '외부데이터 소스 관리', surface: 'PC', route: '/master/data-sources', actions: [a('사용 중지', 'deactivate', 'PATCH', '/data-sources/{id}', 'required', 'DATA_SOURCE_MANAGE', { proof: 'master/master_crops_sources.spec.ts' })] },
  { scr: 'SCR-MASTER-05', name: 'OTP 발송 사업자 관리', surface: 'PC', route: '/admin/otp-providers', actions: [a('적용 종료', 'end', 'PATCH', '/admin/otp-providers/{id}', 'required', 'OTP_PROVIDER_MANAGE', { proof: 'account/otp_provider.spec.ts' })] },
  {
    scr: 'SCR-FIELD-01', name: '필지 목록/등록/수정', surface: 'PC', route: '/fields',
    actions: [
      a('사용 종료', 'end', 'POST', '/fields/{id}/cancel', 'required', 'FIELD_UPDATE', { driver: 'FIELD-END' }),
      a('필지 수정', 'correct', 'PATCH', '/fields/{id}', 'required', 'FIELD_UPDATE', { driver: 'FIELD-CORRECT' }),
      a('소유자 변경', 'correct', 'PATCH', '/fields/{id}', 'required', 'FIELD_UPDATE', { proof: 'field/field_screen.spec.ts', note: '같은 PATCH, 사유 필수(WO-437)' }),
      a('구획 취소', 'cancel', 'POST', '/plots/{id}/cancel', 'required', 'FIELD_CREATE', { driver: 'PLOT-CANCEL' }),
      a('구획 수정', 'correct', 'PATCH', '/plots/{id}', 'required', 'FIELD_CREATE', { proof: 'field/field_screen.spec.ts' }),
      a('배정 종료', 'end', 'POST', '/field-assignments/{id}/end', 'required', 'FIELD_ASSIGN', { proof: 'field/field_screen.spec.ts' }),
    ],
  },
  {
    scr: 'SCR-FIELD-02', name: '필지 임대차 계약 관리', surface: 'PC', route: '/fields/:fieldId/leases',
    actions: [a('계약 취소', 'cancel', 'POST', '/lease-contracts/{id}/cancel', 'required', 'FIELD_LEASE_MANAGE', { driver: 'LEASE-CANCEL' }), a('계약 수정', 'correct', 'PATCH', '/lease-contracts/{id}', 'required', 'FIELD_LEASE_MANAGE', { driver: 'LEASE-CORRECT' })],
  },
  { scr: 'SCR-CYCLE-01', name: '작형 목록', surface: 'PC', route: '/crop-cycles', actions: [a('상태 전이(중단·실패 등)', 'state', 'POST', '/crop-cycles/{id}/transitions', 'optional', 'CROP_CYCLE_UPDATE', { proof: 'crop_cycle/cycle_screen.spec.ts', note: '상태값으로 남김(삭제 없음)' })] },
  {
    scr: 'SCR-CYCLE-02', name: '작형 등록/상세', surface: 'PC', route: '/crop-cycles/:cycleId',
    actions: [a('작형 목표 수정', 'correct', 'PATCH', '/crop-cycles/{id}', 'required', 'CROP_CYCLE_UPDATE', { proof: 'crop_cycle/cycle_screen.spec.ts', note: '사유 필수(WO-437)' }), a('작형 중단·상태 전이', 'state', 'POST', '/crop-cycles/{id}/transitions', 'optional', 'CROP_CYCLE_UPDATE', { proof: 'crop_cycle/cycle_screen.spec.ts' })],
  },
  {
    scr: 'SCR-PLAN-01', name: '작업계획 목록/캘린더', surface: 'PC', route: '/work-plans',
    actions: [a('계획 취소', 'cancel', 'POST', '/work-plans/{id}/cancel', 'required', 'WORK_PLAN_UPDATE', { driver: 'PLAN-CANCEL' }), a('담당 바꾸기', 'correct', 'POST', '/work-plans/{id}/reassign', 'required', 'WORK_PLAN_REASSIGN', { proof: 'work_plan/plan_screen.spec.ts' })],
  },
  { scr: 'SCR-PLAN-02', name: '작업계획 등록/수정/재할당', surface: 'PC', route: '/work-plans/:id/edit', actions: [a('일정 변경 저장', 'correct', 'PATCH', '/work-plans/{id}', 'required', 'WORK_PLAN_UPDATE', { driver: 'PLAN-EDIT', note: '변경 사유 필수(클라이언트 검증)' })] },
  {
    scr: 'SCR-WORK-M-01', name: '작업일지 빠른입력', surface: 'MOBILE', route: '/m/work/new',
    actions: [
      a('작성 중 행 제거(자재·인력·장비·사진)', 'release', 'LOCAL', '(저장 전 초안, 요청 없음)', 'none', 'WORK_LOG_CREATE', { note: '아직 저장되지 않은 초안 행을 지우는 로컬 동작(레코드 아님). WO-439: 라벨을 행 제거로 바꿔 R1 허용 목록 0건' }),
      a('내 일지 정정', 'correct', 'PATCH', '/work-logs/{id}', 'required', 'WORK_LOG_UPDATE', { proof: 'work_log_mobile/work_log_correction.spec.ts', note: 'change_reason' }),
    ],
  },
  { scr: 'SCR-WORK-M-02', name: '오프라인 동기화 충돌 확인', surface: 'MOBILE', route: '/m/work/conflicts', actions: [a('충돌 처리(관리자 검토)', 'state', 'POST', '/work-logs/{id}/resolve-conflict', 'required', 'WORK_LOG_UPDATE', { proof: 'work_log_mobile/work_log_conflicts.spec.ts' })] },
  {
    scr: 'SCR-WORK-01', name: '작업일지 조회/수정(관리자)', surface: 'PC', route: '/work-logs',
    actions: [
      a('기록 취소', 'cancel', 'POST', '/work-logs/{id}/cancel', 'required', 'WORK_PLAN_UPDATE', { driver: 'WORK-CANCEL' }),
      a('작업일지 정정', 'correct', 'PATCH', '/work-logs/{id}', 'required', 'WORK_PLAN_UPDATE', { driver: 'WORK-CORRECT' }),
      a('사진 취소', 'cancel', 'POST', '/work-logs/{id}/photos/{file_id}/cancel', 'required', 'WORK_LOG_UPDATE', { proof: 'work_log_admin/work_log_admin.spec.ts' }),
      a('자재 투입 정정·취소', 'correct', 'PATCH', '/material-usages/{id}', 'required', 'MATERIAL_CREATE', { proof: 'material/material_screen.spec.ts' }),
      a('인력 투입 정정·취소', 'correct', 'PATCH', '/labor-usages/{id}', 'required', 'LABOR_CREATE', { proof: 'labor/labor_screen.spec.ts' }),
      a('장비 사용 정정·취소', 'correct', 'PATCH', '/equipment-usages/{id}', 'required', 'EQUIPMENT_CREATE', { proof: 'equipment/equipment_screen.spec.ts' }),
    ],
  },
  { scr: 'SCR-WORK-02', name: '작업일지 정정이력', surface: 'PC', route: '/work-logs/:id/history', actions: [], none: '정정 이력 조회 전용' },
  {
    scr: 'SCR-MATERIAL-01', name: '자재 재고 관리', surface: 'PC', route: '/materials',
    actions: [a('투입 정정·취소(수량 0 정정)', 'correct', 'PATCH', '/material-usages/{id}', 'required', 'MATERIAL_CREATE', { proof: 'material/material_screen.spec.ts' }), a('안전재고 수정', 'correct', 'PATCH', '/materials/safety-stocks/{id}', 'optional', 'MATERIAL_MANAGE', { proof: 'material/material_screen.spec.ts' })],
  },
  {
    scr: 'SCR-LABOR-01', name: '인력 표준단가 관리', surface: 'PC', route: '/labor',
    actions: [a('적용 종료', 'end', 'POST', '/labor/standard-rates/{id}/end', 'required', 'LABOR_MANAGE', { driver: 'LABOR-END' }), a('인력 투입 정정', 'correct', 'PATCH', '/labor-usages/{id}', 'required', 'LABOR_CREATE', { proof: 'labor/labor_screen.spec.ts' })],
  },
  { scr: 'SCR-EQUIP-01', name: '장비 사용이력·비용 현황', surface: 'PC', route: '/equipment', actions: [a('사용 정정(0 정정=취소)', 'correct', 'PATCH', '/equipment-usages/{id}', 'required', 'EQUIPMENT_CREATE', { proof: 'equipment/equipment_screen.spec.ts' })] },
  {
    scr: 'SCR-COST-01', name: '비용 현황', surface: 'PC', route: '/cost',
    actions: [
      a('비용 취소', 'cancel', 'POST', '/cost-logs/{id}/cancel', 'required', 'COST_CREATE', { driver: 'COST-CANCEL' }),
      a('비용 수정(정정)', 'correct', 'PATCH', '/cost-logs/{id}', 'required', 'COST_CREATE', { driver: 'COST-CORRECT' }),
      a('배분 취소', 'cancel', 'POST', '/cost-logs/allocations/{group}/cancel', 'required', 'COST_CREATE', { proof: 'cost/cost_list.spec.ts' }),
      a('재배분', 'correct', 'PUT', '/cost-logs/allocations/{group}', 'required', 'COST_CREATE', { proof: 'cost/cost_list.spec.ts' }),
    ],
  },
  { scr: 'SCR-COST-02', name: '비용 등록', surface: 'PC', route: '/cost/new', actions: [], none: '등록 전용(정정·취소는 SCR-COST-01)' },
  { scr: 'SCR-HARV-M-01', name: '수확 기록 입력', surface: 'MOBILE', route: '/m/harvest/new', actions: [], none: '등록 전용(정정·취소는 PC SCR-HARV-01)' },
  {
    scr: 'SCR-HARV-01', name: '수확 현황 조회', surface: 'PC', route: '/harvest',
    actions: [a('수확 취소', 'cancel', 'POST', '/harvest-logs/{id}/cancel', 'required', 'HARVEST_CREATE', { driver: 'HARVEST-CANCEL' }), a('수확 정정', 'correct', 'PATCH', '/harvest-logs/{id}', 'required', 'HARVEST_CREATE', { driver: 'HARVEST-CORRECT' })],
  },
  { scr: 'SCR-SALE-01', name: '판매 등록', surface: 'PC', route: '/sales/new', actions: [], none: '등록 전용(정정·취소는 SCR-SALE-02)' },
  {
    scr: 'SCR-SALE-02', name: '판매 목록/확정', surface: 'PC', route: '/sales',
    actions: [a('판매 취소', 'cancel', 'POST', '/sales-logs/{id}/cancel', 'required', 'SALES_CANCEL', { driver: 'SALE-CANCEL' }), a('판매 수정', 'correct', 'PATCH', '/sales-logs/{id}', 'required', 'SALES_CREATE', { proof: 'sales/sales_screen.spec.ts' })],
  },
  { scr: 'SCR-SALE-03', name: '채널별 순수익 비교', surface: 'PC', route: '/sales/channels', actions: [], none: '조회 전용(집계)' },
  { scr: 'SCR-SETTLE-01', name: '정산 확정', surface: 'PC', route: '/settlements', actions: [a('정산 취소', 'cancel', 'POST', '/settlements/{id}/cancel', 'required', 'SETTLEMENT_CANCEL', { driver: 'SETTLEMENT-CANCEL' })] },
  {
    scr: 'SCR-SETTLE-02', name: '입금기록/미수금 현황', surface: 'PC', route: '/settlements/payments',
    actions: [a('입금 취소', 'cancel', 'POST', '/payments/{id}/cancel', 'required', 'SETTLEMENT_CANCEL', { driver: 'PAYMENT-CANCEL' }), a('입금 정정', 'correct', 'PATCH', '/payments/{id}', 'required', 'SETTLEMENT_CREATE', { proof: 'settlement/settlement_screen.spec.ts' })],
  },
  { scr: 'SCR-PROFIT-01', name: '작형별 손익 상세', surface: 'PC', route: '/profit', actions: [], none: '조회 전용(재계산 POST는 정정·취소 아님)' },
  {
    scr: 'SCR-ACCOUNT-01', name: '영농경영계정 관리', surface: 'PC', route: '/account/farm-businesses',
    actions: [
      a('역할 회수', 'revoke', 'POST', '/users/{id}/roles/{row}/revoke', 'required', 'AUTH_ROLE_GRANT', { driver: 'ROLE-REVOKE' }),
      a('자격 검증 반려', 'reject', 'POST', '/verifications/{id}/reject', 'required', 'ACCOUNT_VERIFY', { proof: 'farm_business/account_screens.spec.ts' }),
      a('계정 정보 수정', 'correct', 'PATCH', '/farm-businesses/{id}', 'optional', 'ACCOUNT_MANAGE', { proof: 'farm_business/account_screens.spec.ts' }),
      a('데이터 이용 동의 철회', 'revoke', 'POST', '/farm-businesses/{id}/consents/revoke', 'required', 'CONSENT_MANAGE', { proof: 'consent/consent_screens.spec.ts', note: '철회는 새 이력 행(삭제 없음)' }),
      a('데이터 이용 범위 변경', 'correct', 'PATCH', '/farm-businesses/{id}/data-policy', 'required', 'CONSENT_MANAGE', { proof: 'consent/consent_screens.spec.ts', note: '저장 시 사유 필수, 이력 행 추가' }),
    ],
  },
  { scr: 'SCR-ACCOUNT-02', name: '(폐지·흡수됨 — SCR-ACCOUNT-01, ADR-0117)', surface: 'PC', route: '(없음)', actions: [], none: '폐지(ADR-0117) — 화면 없음' },
  { scr: 'SCR-ACCOUNT-03', name: '사용자 초대 관리', surface: 'PC', route: '/account/invitations', actions: [a('초대 취소', 'cancel', 'POST', '/invitations/{id}/cancel', 'required', 'ACCOUNT_INVITE', { driver: 'INVITATION-CANCEL' })] },
  { scr: 'SCR-ACCOUNT-04', name: '초대 현황 감독·초대 수락', surface: 'PC+MOBILE', route: '/invitations/:id', actions: [a('초대 거절(수신자)', 'reject', 'POST', '/invitations/{id}/decline', 'optional', '(본인)', { proof: 'invitation/invitation_screen.spec.ts' })] },
  { scr: 'SCR-AUTHROLE-01', name: '역할/권한 관리', surface: 'PC', route: '/authority/roles', actions: [a('역할 회수', 'revoke', 'POST', '/users/{id}/roles/{row}/revoke', 'required', 'AUTH_ROLE_GRANT', { driver: 'ROLE-REVOKE', note: '같은 API·같은 패널(구성원·역할 탭은 SCR-ACCOUNT-01 상세)' })] },
  { scr: 'SCR-CLOSE-01', name: '월마감/시즌마감 처리', surface: 'PC', route: '/close', actions: [], none: '마감 실행·재오픈 요청 진입 — 정정·취소 아님(재오픈 요청은 SCR-CLOSE-02)' },
  {
    scr: 'SCR-CLOSE-02', name: '마감 재오픈 요청/승인', surface: 'PC', route: '/close/reopen',
    actions: [a('재오픈 요청', 'state', 'POST', '/close-periods/{id}/reopen-requests', 'required', 'CLOSE_PERIOD_REOPEN_REQUEST', { proof: 'close_period/close_screen.spec.ts' }), a('재오픈 승인', 'state', 'POST', '/close-periods/{id}/reopen', 'required', 'CLOSE_PERIOD_REOPEN', { proof: 'close_period/close_screen.spec.ts', note: '반려·취소 버튼 없음(2026-09-30 결정)' })],
  },
  { scr: 'SCR-ACCOUNT-05', name: '사용자 회원가입', surface: 'PC+MOBILE', route: '/signup', actions: [], none: '가입 화면 — 정정·취소 대상 없음' },
  { scr: 'SCR-ACCOUNT-06', name: '사용자 계정 관리(SYS_ADMIN, 조회전용)', surface: 'PC', route: '/admin/users', actions: [], none: '조회 전용 — 임시 비밀번호 발급·잠금 해제는 계정 복구 동작(정정·취소 아님)' },
  { scr: 'SCR-MENU-01', name: '메뉴 관리', surface: 'PC', route: '/settings/menu', actions: [a('사용중지', 'deactivate', 'PATCH', '/nav-menu-items/{id}/deactivate', 'required', 'NAV_MENU_MANAGE', { proof: 'menu/menu_screen.spec.ts' }), a('메뉴 수정', 'correct', 'PATCH', '/nav-menu-items/{id}', 'optional', 'NAV_MENU_MANAGE', { proof: 'menu/menu_screen.spec.ts' })] },
  { scr: 'SCR-GROW-M-01', name: '생육조사 입력', surface: 'MOBILE', route: '/m/growth/new', actions: [], none: '등록 전용(정정·취소는 PC SCR-GROW-01)' },
  {
    scr: 'SCR-GROW-01', name: '생육조사 현황·정정', surface: 'PC', route: '/growth',
    actions: [a('생육조사 취소', 'cancel', 'POST', '/growth-observations/{id}/cancel', 'required', 'GROWTH_CREATE', { driver: 'GROWTH-CANCEL' }), a('생육조사 정정', 'correct', 'PATCH', '/growth-observations/{id}', 'required', 'GROWTH_CREATE', { driver: 'GROWTH-CORRECT' })],
  },
  { scr: 'SCR-GROW-02', name: '작형별 생육·수확·품질 요약', surface: 'PC', route: '/growth/summary', actions: [], none: '조회 전용(요약)' },
  { scr: 'SCR-PEST-M-01', name: '병해충 발생 입력·AI 조언', surface: 'MOBILE', route: '/m/pest/new', actions: [], none: '등록 전용(정정·취소는 PC SCR-PEST-01)' },
  { scr: 'SCR-PEST-01', name: '병해충 발생 현황·정정', surface: 'PC', route: '/pest', actions: [a('병해충 기록 취소', 'cancel', 'POST', '/pest-logs/{id}/cancel', 'required', 'PEST_DISEASE_CREATE', { driver: 'PEST-CANCEL' }), a('병해충 정정', 'correct', 'PATCH', '/pest-logs/{id}', 'required', 'PEST_DISEASE_CREATE', { driver: 'PEST-CORRECT' })] },
  { scr: 'SCR-PEST-02', name: 'AI 조언 검토', surface: 'PC', route: '/pest/ai-reviews', actions: [a('AI 조언 검토 결과 기록', 'state', 'PATCH', '/ai-responses/{id}/review', 'optional', 'PEST_DISEASE_APPROVE', { proof: 'pest/pest_ai.spec.ts' })] },
  { scr: 'SCR-DISASTER-M-01', name: '재해 발생 입력', surface: 'MOBILE', route: '/m/disaster/new', actions: [], none: '등록 전용(정정·취소는 PC SCR-DISASTER-01)' },
  {
    scr: 'SCR-DISASTER-01', name: '재해 현황·정정·손실', surface: 'PC', route: '/disaster',
    actions: [
      a('재해 기록 취소', 'cancel', 'POST', '/disaster-logs/{id}/cancel', 'required', 'DISASTER_CREATE', { driver: 'DISASTER-CANCEL' }),
      a('재해 정정·재해 종료', 'correct', 'PATCH', '/disaster-logs/{id}', 'required', 'DISASTER_CREATE', { driver: 'DISASTER-CORRECT', note: '재해 종료 폼은 기존 spec 증명. ADR-0056 예외: 손실추정액 첫 입력은 사유 없이' }),
    ],
  },
  { scr: 'SCR-QUAL-01', name: '품질검사 등록·현황·정정', surface: 'PC', route: '/quality', actions: [a('품질검사 취소', 'cancel', 'POST', '/quality-tests/{id}/cancel', 'required', 'QUALITY_CREATE', { driver: 'QUALITY-CANCEL' }), a('측정값 정정', 'correct', 'PATCH', '/quality-tests/{id}', 'required', 'QUALITY_CREATE', { proof: 'quality/quality_screen.spec.ts' })] },
  { scr: 'SCR-QUAL-02', name: '품질등급 변경 요청·승인', surface: 'PC', route: '/quality/grade-changes', actions: [a('등급 변경 반려', 'reject', 'POST', '/quality-grade-changes/{id}/reject', 'required', 'QUALITY_APPROVE', { proof: 'quality/quality_screen.spec.ts' })] },
  { scr: 'SCR-STORE-01', name: '저장로트 목록·입고·손실 현황', surface: 'PC', route: '/storage', actions: [a('저장 로트 취소', 'cancel', 'POST', '/storage-lots/{id}/cancel', 'required', 'STORAGE_CREATE', { driver: 'STORAGE-LOT-CANCEL' }), a('로트 정정', 'correct', 'PATCH', '/storage-lots/{id}', 'required', 'STORAGE_CREATE', { proof: 'storage/storage_screen.spec.ts' })] },
  { scr: 'SCR-STORE-02', name: '로트 상세·재고사건·이동', surface: 'PC', route: '/storage/lots/:lotId', actions: [], none: '재고 사건 기록(입고·감모·조정)만 — 이력은 삭제 불가·새 행 추가(화면 안내문)' },
  { scr: 'SCR-STORE-M-01', name: '폐기 등록(증빙 촬영)', surface: 'MOBILE', route: '/m/storage/disposal/new', actions: [], none: '폐기 승인 요청 등록 전용' },
  { scr: 'SCR-STORE-03', name: '폐기 승인', surface: 'PC', route: '/storage/disposals', actions: [a('폐기 반려', 'reject', 'POST', '/inventory-txns/{id}/reject', 'required', 'STORAGE_APPROVE', { proof: 'storage/storage_screen.spec.ts' })] },
  { scr: 'SCR-RISK-01', name: '시장위험 기록·판매의사결정', surface: 'PC', route: '/market-risk', actions: [a('기록 취소', 'cancel', 'POST', '/market-risks/{id}/cancel', 'required', 'MARKET_RISK_CREATE', { driver: 'RISK-CANCEL' }), a('기록 정정', 'correct', 'PATCH', '/market-risks/{id}', 'required', 'MARKET_RISK_CREATE', { proof: 'market_risk/risk_screen.spec.ts' })] },
  { scr: 'SCR-RISK-M-01', name: '시장위험 알림 상세', surface: 'MOBILE', route: '/m/market-risks/:riskId', actions: [], none: '조회 전용(알림 상세)' },
]
