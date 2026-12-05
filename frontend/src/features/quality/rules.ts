// @trace FR-QUAL-01 FR-QUAL-02 FR-QUAL-03 FR-QUAL-04 FR-QUAL-06 FR-AUTH-06
// Pure rules of SCR-QUAL-01 / SCR-QUAL-02 (WO-424): the client check of a registration and a correction (same limits as the server, RESULT-WO-405; the server stays the judge), the request
// bodies (API field names; a correction carries measured values only, never a grade: grades change through the change request, ADR-0056), the grade choices built from the QUALITY_GRADE_SYSTEM
// codes (group = grade system, never a choice; criteria not confirmed are marked, FR-QUAL-06) and the availability of approve / reject / request (requester != approver, preparation account).
import type { ApprovalStatus, GradeChange, GradeType, QualityTest } from './types'

export const UNCONFIRMED = '기준 미확정'
export const SELF_APPROVE = '본인이 요청한 건은 승인할 수 없습니다.'
export const SELF_REJECT = '본인이 요청한 건은 반려할 수 없습니다.'
export const PREP_DECIDE = '준비 계정에서는 승인·반려할 수 없습니다. 정식 계정으로 전환한 뒤 이용해 주세요.'
export const PENDING_SAME_TYPE = '같은 검사·같은 등급 구분에 대기 중인 요청이 있어 새로 요청할 수 없습니다.'
export const CANCELLED_TEST = '취소된 품질검사에는 등급 변경을 요청할 수 없습니다.'

/** Today in Korea (UTC+9), as YYYY-MM-DD. */
export function todayKst(now: Date = new Date()): string {
  return new Date(now.getTime() + 9 * 3600_000).toISOString().slice(0, 10)
}
const isDate = (s: string): boolean => {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(s)) return false
  const d = new Date(`${s}T00:00:00Z`)
  return !Number.isNaN(d.getTime()) && d.toISOString().slice(0, 10) === s
}
/** A plain decimal, or null. */
export function parseNumber(text: string): number | null {
  const t = text.replace(/,/g, '').trim()
  if (!/^-?\d+(\.\d+)?$/.test(t)) return null
  const n = Number(t)
  return Number.isFinite(n) ? n : null
}
/** One decimal and a percent sign; a dash for no value (a rate that cannot be computed is never shown as 0). */
export const formatPct = (n: number | null | undefined): string => (n === null || n === undefined ? '-' : `${n.toFixed(1)}%`)

// ---- registration ---------------------------------------------------------------------------------------------------------
export interface CreateForm {
  harvest_log_id: string
  test_date: string
  moisture_percent: string
  defect_rate: string
  marketable_rate: string
  whole_grain_rate: string
  official_grade_detail_id: string
  buyer_grade_detail_id: string
}
export const CREATE_FIELDS = ['harvest_log_id', 'crop_cycle_id', 'test_date', 'moisture_percent', 'defect_rate', 'marketable_rate', 'whole_grain_rate', 'official_grade_detail_id', 'buyer_grade_detail_id'] as const
const RATE_LABEL: Record<string, string> = { moisture_percent: '수분율', defect_rate: '불량률', marketable_rate: '상품률', whole_grain_rate: '완전미율' }
const RATE_KEYS = ['moisture_percent', 'defect_rate', 'marketable_rate', 'whole_grain_rate'] as const

export function blankCreateForm(today: string): CreateForm {
  return { harvest_log_id: '', test_date: today, moisture_percent: '', defect_rate: '', marketable_rate: '', whole_grain_rate: '', official_grade_detail_id: '', buyer_grade_detail_id: '' }
}
function rateError(key: string, text: string, required: boolean): string {
  if (text.trim() === '') return required ? `${RATE_LABEL[key]}을 입력해 주세요.` : ''
  const n = parseNumber(text)
  return n === null || n < 0 || n > 100 ? `${RATE_LABEL[key]}은 0 이상 100 이하의 숫자여야 합니다.` : ''
}
function dateError(date: string, today: string, harvestDate: string | null): string {
  if (!date) return '검사일을 입력해 주세요.'
  if (!isDate(date)) return '검사일은 YYYY-MM-DD 날짜여야 합니다.'
  if (date > today) return '검사일은 오늘 이후일 수 없습니다.'
  if (harvestDate && date < harvestDate) return `검사일은 수확일(${harvestDate}) 이후여야 합니다.`
  return ''
}
export function validateCreate(f: CreateForm, ctx: { today: string; harvestDate: string | null }): Record<string, string> {
  const e: Record<string, string> = {}
  if (!f.harvest_log_id) e.harvest_log_id = '수확 기록을 선택해 주세요.'
  const d = dateError(f.test_date, ctx.today, ctx.harvestDate)
  if (d) e.test_date = d
  for (const k of RATE_KEYS) {
    const m = rateError(k, f[k], k === 'moisture_percent')
    if (m) e[k] = m
  }
  return e
}
/** POST /quality-tests body: API field names, numbers, empty optionals left out. inspection_org / certificate_no are NOT sent (no DDL column: the server answers 400, RESULT-WO-405). */
export function toCreateBody(f: CreateForm, cropCycleId: string): Record<string, unknown> {
  const b: Record<string, unknown> = { harvest_log_id: f.harvest_log_id, crop_cycle_id: cropCycleId, test_date: f.test_date, moisture_percent: parseNumber(f.moisture_percent) }
  for (const k of ['defect_rate', 'marketable_rate', 'whole_grain_rate'] as const) if (f[k].trim() !== '') b[k] = parseNumber(f[k])
  if (f.official_grade_detail_id) b.official_grade_detail_id = f.official_grade_detail_id
  if (f.buyer_grade_detail_id) b.buyer_grade_detail_id = f.buyer_grade_detail_id
  return b
}

// ---- correction (measured values only) --------------------------------------------------------------------------------------
export interface FixForm {
  test_date: string
  moisture_percent: string
  defect_rate: string
  marketable_rate: string
  whole_grain_rate: string
}
export const FIX_FIELDS = ['test_date', 'moisture_percent', 'defect_rate', 'marketable_rate', 'whole_grain_rate'] as const
const txt = (n: number | null): string => (n === null ? '' : String(n))
export function fixFormFromTest(t: QualityTest): FixForm {
  return { test_date: t.test_date, moisture_percent: txt(t.moisture_percent), defect_rate: txt(t.defect_rate), marketable_rate: txt(t.marketable_rate), whole_grain_rate: txt(t.whole_grain_rate) }
}
export function validateFix(f: FixForm, today: string): Record<string, string> {
  const e: Record<string, string> = {}
  const d = dateError(f.test_date, today, null)
  if (d) e.test_date = d
  for (const k of RATE_KEYS) {
    const m = rateError(k, f[k], k === 'moisture_percent')
    if (m) e[k] = m
  }
  return e
}
/** PATCH body: the changed measured values + reason + the lock value; null when nothing changed. A cleared optional rate is sent as null. */
export function toPatchBody(t: QualityTest, f: FixForm, reason: string): Record<string, unknown> | null {
  const body: Record<string, unknown> = {}
  if (f.test_date !== t.test_date) body.test_date = f.test_date
  const cur: Record<(typeof RATE_KEYS)[number], number | null> = { moisture_percent: t.moisture_percent, defect_rate: t.defect_rate, marketable_rate: t.marketable_rate, whole_grain_rate: t.whole_grain_rate }
  for (const k of RATE_KEYS) {
    const next = f[k].trim() === '' ? null : parseNumber(f[k])
    if (next !== cur[k]) body[k] = next
  }
  if (Object.keys(body).length === 0) return null
  body.reason = reason.trim()
  if (t.updated_at) body.expected_updated_at = t.updated_at
  return body
}

// ---- grade choices ----------------------------------------------------------------------------------------------------------
export interface CodeLike {
  detail_id: string
  parent_detail_id: string | null
  detail_code: string
  detail_name: string
  review_status: string
}
export interface GradeOption {
  id: string
  code: string
  name: string
  confirmed: boolean
  label: string
}
/** The grades of one system (the group row with the code OFFICIAL or BUYER is the system, never a choice). Not approved = criteria not confirmed (FR-QUAL-06). */
export function gradeOptions(codes: CodeLike[], system: GradeType): GradeOption[] {
  const group = codes.find((c) => c.parent_detail_id === null && c.detail_code === system)
  if (!group) return []
  return codes
    .filter((c) => c.parent_detail_id === group.detail_id)
    .map((c) => {
      const confirmed = c.review_status === 'APPROVED'
      return { id: c.detail_id, code: c.detail_code, name: c.detail_name, confirmed, label: confirmed ? c.detail_name : `${c.detail_name} (${UNCONFIRMED})` }
    })
}

export const GRADE_TYPE_LABEL: Record<GradeType, string> = { OFFICIAL: '공식 등급', BUYER: '거래처 등급' }
export const STATUS_LABEL: Record<ApprovalStatus, string> = { PENDING: '대기', APPROVED: '승인', REJECTED: '반려' }

// ---- approve / reject / request availability --------------------------------------------------------------------------------
export interface ActionState {
  show: boolean
  enabled: boolean
  reason: string
}
const hidden: ActionState = { show: false, enabled: false, reason: '' }
const off = (reason: string): ActionState => ({ show: true, enabled: false, reason })
const on: ActionState = { show: true, enabled: true, reason: '' }

function decideState(c: Pick<GradeChange, 'approval_status' | 'requested_by'>, p: { approve: boolean }, ctx: { me: string | null; prep: boolean }, self: string): ActionState {
  if (!p.approve) return hidden
  if (c.approval_status !== 'PENDING') return off('이미 처리된 요청입니다.')
  if (ctx.prep) return off(PREP_DECIDE)
  if (ctx.me !== null && c.requested_by !== null && c.requested_by === ctx.me) return off(self)
  return on
}
/** 승인(상세 패널 Primary): QUALITY_APPROVE 없으면 숨김, 요청자 본인·준비 계정은 비활성+사유. 최종 판정은 서버(403). */
export const approveState = (c: Pick<GradeChange, 'approval_status' | 'requested_by'>, p: { approve: boolean }, ctx: { me: string | null; prep: boolean }): ActionState => decideState(c, p, ctx, SELF_APPROVE)
export const rejectState = (c: Pick<GradeChange, 'approval_status' | 'requested_by'>, p: { approve: boolean }, ctx: { me: string | null; prep: boolean }): ActionState => decideState(c, p, ctx, SELF_REJECT)

/** 변경 요청: a cancelled test cannot get one; the same test + the same grade type with a pending request cannot get a second (server 409). */
export function requestState(history: GradeChange[], type: GradeType, test: { cancelled: boolean }): ActionState {
  if (test.cancelled) return off(CANCELLED_TEST)
  if (history.some((h) => h.grade_type === type && h.approval_status === 'PENDING')) return off(PENDING_SAME_TYPE)
  return on
}

/** 'YYYY-MM' of a YYYY-MM-DD date (the month the close lock looks at). */
export const monthOf = (date: string | null): string => (date ? date.slice(0, 7) : '')
/** requested / decided time as 'YYYY-MM-DD HH:mm' (Korea time). */
export function formatDateTime(iso: string | null): string {
  if (!iso) return '-'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return new Date(d.getTime() + 9 * 3600_000).toISOString().slice(0, 16).replace('T', ' ')
}
