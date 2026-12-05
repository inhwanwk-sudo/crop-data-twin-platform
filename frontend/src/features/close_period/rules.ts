// @trace FR-AUTH-20 FR-AUTH-21 FR-AUTH-22 FR-WORK-09
// Pure UI rules of SCR-CLOSE-01 (month / season close) and SCR-CLOSE-02 (reopen request / approval): the role x state button table, validation, labels.
// Convention of the app (ADR-0057/0061): a role without the permission does not see the action; an action that is not possible now stays visible but
// disabled with the reason. The UI is defence in depth only: the server judges every action (Role ∩ Scope ∩ DataScope ∩ status).
// Permission codes (Permission map v1.12, seed DDL 18): CLOSE_PERIOD_CLOSE (month and season close, FARM_OWNER only, ADR-0178 item 4),
// CLOSE_PERIOD_REOPEN_REQUEST (FARM_MANAGER, FARM_OWNER), CLOSE_PERIOD_REOPEN (FARM_OWNER, SYS_ADMIN).

export interface ClosePerms {
  close: boolean
  request: boolean
  reopen: boolean
}
export interface Action {
  show: boolean
  enabled: boolean
  reason: string
}

export const CLOSED_REASON = '이미 마감된 기간입니다. 다시 열려면 재오픈 요청이 필요합니다.'
export const NOT_SETTLED_REASON = '정산완료(SETTLED) 상태의 작형만 시즌 마감할 수 있습니다'
export const OWN_REQUEST_REASON = '요청자 본인은 같은 요청을 승인할 수 없습니다(다른 대표자 또는 시스템 관리자가 승인합니다).'
export const PREP_REASON = '준비 계정에서는 마감을 처리할 수 없습니다. 정식 계정으로 전환한 뒤 이용해 주세요.'
export const NO_CLOSE_MONTH_NOTE = '월 마감은 농장 대표자(FARM_OWNER)만 실행할 수 있습니다.'
export const NO_CLOSE_SEASON_NOTE = '시즌 마감은 농장 대표자(FARM_OWNER)만 실행할 수 있습니다.'
export const NO_APPROVE_NOTE = '재오픈 승인은 농장 대표자(FARM_OWNER)만 할 수 있습니다. 승인은 요청자와 다른 사람이 합니다.'
export const NO_LIST_NOTE = '재오픈 요청 목록은 요청 권한(농장 관리자·대표자)이 있어야 볼 수 있습니다. 승인 가능한 요청은 농장 대표자 화면에서 확인해 주세요.'

const HIDDEN: Action = { show: false, enabled: false, reason: '' }
const ON: Action = { show: true, enabled: true, reason: '' }
const off = (reason: string): Action => ({ show: true, enabled: false, reason })

/** Month close (farm level, ADR-0069/0070): execute = CLOSE_PERIOD_CLOSE; a closed month offers the reopen request. */
export function monthActions(p: ClosePerms, st: { closed: boolean; periodId: string | null }, ctx: { prep: boolean }): { execute: Action; request: Action } {
  const execute = !p.close ? HIDDEN : st.closed ? off(CLOSED_REASON) : ctx.prep ? off(PREP_REASON) : ON
  const request = !p.request || !st.closed ? HIDDEN : ctx.prep ? off(PREP_REASON) : st.periodId ? ON : off('마감 정보를 확인할 수 없습니다. 조회를 다시 눌러 주세요.')
  return { execute, request }
}

export const cycleStatusLabel = (s: string): string =>
  ({ PLANNED: '계획', IN_PROGRESS: '진행', HARVESTED: '수확완료', SETTLED: '정산완료', CLOSED: '종료', CANCELLED: '취소', FAILED: '실패' })[s] ?? (s || '-')

/** Season close (one crop cycle, ADR-0010 state table): only a SETTLED cycle; a season-closed cycle (closedPeriodId) offers the reopen request. */
export function seasonActions(p: ClosePerms, cycle: { status: string }, closedPeriodId: string | null, ctx: { prep: boolean }): { execute: Action; request: Action } {
  if (closedPeriodId) return { execute: HIDDEN, request: !p.request ? HIDDEN : ctx.prep ? off(PREP_REASON) : ON }
  const execute = !p.close
    ? HIDDEN
    : ctx.prep
      ? off(PREP_REASON)
      : cycle.status === 'SETTLED'
        ? ON
        : off(`${NOT_SETTLED_REASON}(현재: ${cycleStatusLabel(cycle.status)}).`)
  return { execute, request: HIDDEN }
}

/** Approve in the detail panel of SCR-CLOSE-02: CLOSE_PERIOD_REOPEN; the requester cannot approve his own request (ADR-0102, 403 on the server). */
export function approveAction(p: ClosePerms, req: { requested_by: string }, meId: string, ctx: { prep: boolean }): Action {
  if (!p.reopen) return HIDDEN
  if (ctx.prep) return off(PREP_REASON)
  if (req.requested_by === meId) return off(OWN_REQUEST_REASON)
  return ON
}

export const MONTH_FORMAT_ERROR = '연·월을 YYYY-MM 형식으로 입력해 주세요.'
const YM = /^(\d{4})-(0[1-9]|1[0-2])$/
/** '' = valid. Years 2000..2100 like the server (a future month is allowed). */
export function validateMonth(v: string): string {
  const m = YM.exec(v.trim())
  if (!m) return MONTH_FORMAT_ERROR
  const y = Number(m[1])
  return y < 2000 || y > 2100 ? MONTH_FORMAT_ERROR : ''
}

export function validateReason(v: string, label: string): string {
  const t = v.trim()
  if (t === '') return `${label}를 입력해 주세요.`
  if (t.length > 500) return `${label}는 500자 이하로 입력해 주세요.`
  return ''
}

/** Calendar month (YYYY-MM) in Asia/Seoul at `now`. */
export function currentMonthKst(now: Date): string {
  return new Date(now.getTime() + 9 * 3_600_000).toISOString().slice(0, 7)
}

export function periodLabel(r: { close_type: string; period_year_month: string | null; crop_cycle_id: string | null }): string {
  return r.close_type === 'SEASON_CLOSE' ? `${r.crop_cycle_id ?? ''} 시즌 마감` : `${r.period_year_month ?? ''} 월 마감`
}

/** Date and time of an ISO timestamp as Asia/Seoul `YYYY-MM-DD HH:mm`; anything else is shown as received. */
export function formatKst(iso: string | null): string {
  if (!iso) return ''
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  const k = new Date(d.getTime() + 9 * 3_600_000).toISOString()
  return `${k.slice(0, 10)} ${k.slice(11, 16)}`
}
