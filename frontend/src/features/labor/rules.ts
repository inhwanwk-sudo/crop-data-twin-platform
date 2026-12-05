// @trace FR-LABOR-01 FR-LABOR-03 FR-LABOR-04 FR-LABOR-05 FR-LABOR-06 FR-LABOR-07
// Pure rules of the labor screens (WO-226): rate versions (ADR-0054 pattern C: never edit, add a version; the server closes the
// previous one), action availability (ADR-0057/0061: no permission = hidden, not possible = visible but disabled with the reason),
// DAY / JOB and hours -> days (ADR-0067), usage correction bodies (ADR-0054 pattern B; ADR-0176: FIELD_WORKER never sends money).
// The server is the final judge of every rule; these only guide the screen.
import type { PayBasis, RateRecord, UsageRecord } from './types'

export const RATE_TYPES = ['SELF', 'FAMILY', 'HIRED'] as const
export const LABOR_TYPE_LABEL: Record<string, string> = { SELF: '자가', FAMILY: '가족', HIRED: '고용', CONTRACTED: '외주(도급)' }
export const PAY_BASIS_LABEL: Record<string, string> = { DAY: '일당', JOB: '도급' }
export const DEFAULT_HOURS_PER_DAY = 8
export const laborTypeLabel = (t: string): string => LABOR_TYPE_LABEL[t] ?? t

export interface ActionState {
  visible: boolean
  enabled: boolean
  reason: string
}

// ---- dates and numbers ----------------------------------------------------------------------------------------------
export function todayKst(now: Date = new Date()): string {
  return new Date(now.getTime() + 9 * 3_600_000).toISOString().slice(0, 10)
}
export function isRealDate(d: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(d)) return false
  const t = new Date(`${d}T00:00:00Z`)
  return !Number.isNaN(t.getTime()) && t.toISOString().slice(0, 10) === d
}
export function prevDay(d: string): string {
  return new Date(Date.parse(`${d}T00:00:00Z`) - 86_400_000).toISOString().slice(0, 10)
}
export function formatWon(n: number | null | undefined): string {
  if (n === null || n === undefined) return '-'
  return `${n.toLocaleString('en-US', { maximumFractionDigits: 2 })}원`
}
const trimNum = (n: number): string => String(Math.round(n * 10000) / 10000)

// ---- standard rate versions -----------------------------------------------------------------------------------------
export type RateState = 'current' | 'ending' | 'scheduled' | 'ended'
export const RATE_STATE_LABEL: Record<RateState, string> = { current: '적용 중', ending: '적용 중 (종료 예정)', scheduled: '적용 예정', ended: '종료' }

export function rateState(r: Pick<RateRecord, 'effective_start_date' | 'effective_end_date'>, today: string): RateState {
  if (r.effective_end_date !== null && r.effective_end_date <= today) return 'ended'
  if (r.effective_start_date > today) return 'scheduled'
  if (r.effective_end_date !== null) return 'ending'
  return 'current'
}

export function endAction(r: Pick<RateRecord, 'effective_start_date' | 'effective_end_date'>, today: string, canManage: boolean): ActionState {
  if (!canManage) return { visible: false, enabled: false, reason: '' }
  const s = rateState(r, today)
  if (s === 'current') return { visible: true, enabled: true, reason: '' }
  if (s === 'ended') return { visible: true, enabled: false, reason: '이미 종료된 단가는 바꿀 수 없습니다(과거 기록 보존). 단가를 바꾸려면 단가 추가로 새 적용시작일의 단가를 등록하세요.' }
  if (s === 'ending') return { visible: true, enabled: false, reason: `종료일(${r.effective_end_date})이 이미 정해져 있어 그날 적용이 끝납니다.` }
  return { visible: true, enabled: false, reason: '적용 시작 전의 단가입니다. 시작 전 단가는 종료할 수 없습니다.' }
}

export interface RateForm {
  labor_type: string
  standard_daily_rate: string
  effective_start_date: string
}

export function validateRateForm(f: RateForm, existing: RateRecord[]): Record<string, string> {
  const e: Record<string, string> = {}
  if (f.labor_type === 'CONTRACTED') e.labor_type = '외주(도급)는 표준일당 대상이 아닙니다.'
  else if (!(RATE_TYPES as readonly string[]).includes(f.labor_type)) e.labor_type = '인력 유형을 선택해 주세요.'
  const rate = Number(f.standard_daily_rate)
  if (f.standard_daily_rate.trim() === '' || !Number.isFinite(rate) || rate <= 0) e.standard_daily_rate = '0보다 큰 숫자를 입력해 주세요.'
  if (!isRealDate(f.effective_start_date)) e.effective_start_date = '적용시작일을 날짜로 입력해 주세요.'
  else if (existing.some((r) => r.labor_type === f.labor_type && r.effective_start_date === f.effective_start_date)) e.effective_start_date = '같은 인력 유형에 이미 있는 적용시작일입니다. 다른 날짜로 등록해 주세요.'
  return e
}
export function buildRateBody(farmId: string, f: RateForm): Record<string, unknown> {
  return { farm_business_id: farmId, labor_type: f.labor_type, standard_daily_rate: Number(f.standard_daily_rate), effective_start_date: f.effective_start_date }
}

export interface StartNotice {
  kind: 'none' | 'close-prev' | 'bounded' | 'duplicate'
  text: string
}
/** What the server will do with the neighbours of a new version (API spec 7, RESULT-WO-207 B-6). */
export function startNotice(f: Pick<RateForm, 'labor_type' | 'effective_start_date'>, rates: RateRecord[]): StartNotice {
  const none: StartNotice = { kind: 'none', text: '' }
  if (!f.labor_type || !isRealDate(f.effective_start_date)) return none
  const same = rates.filter((r) => r.labor_type === f.labor_type)
  const d = f.effective_start_date
  if (same.some((r) => r.effective_start_date === d)) return { kind: 'duplicate', text: '같은 인력 유형에 이미 있는 적용시작일입니다.' }
  const prev = same.filter((r) => r.effective_start_date < d).sort((a, b) => b.effective_start_date.localeCompare(a.effective_start_date))[0]
  const next = same.filter((r) => r.effective_start_date > d).sort((a, b) => a.effective_start_date.localeCompare(b.effective_start_date))[0]
  if (prev && (prev.effective_end_date === null || prev.effective_end_date >= d)) {
    let text = `직전 단가(${prev.effective_start_date}부터 ${formatWon(prev.standard_daily_rate)})의 적용종료일이 ${prevDay(d)}로 자동 설정됩니다. 과거 인건비는 그대로 둡니다.`
    if (next) text += ` 새 단가는 ${prevDay(next.effective_start_date)}까지 적용됩니다.`
    return { kind: 'close-prev', text }
  }
  if (next) return { kind: 'bounded', text: `다음 단가(${next.effective_start_date}부터)가 있어 새 단가의 적용종료일은 ${prevDay(next.effective_start_date)}로 자동 설정됩니다.` }
  return none
}

export interface EndForm {
  reason: string
  end_date: string
}
export function validateEnd(f: EndForm, rate: Pick<RateRecord, 'effective_start_date'>): Record<string, string> {
  const e: Record<string, string> = {}
  if (f.reason.trim() === '') e.reason = '사유를 입력해 주세요.'
  if (f.end_date.trim() !== '') {
    if (!isRealDate(f.end_date)) e.end_date = '종료일을 날짜로 입력해 주세요.'
    else if (f.end_date < rate.effective_start_date) e.end_date = '종료일은 적용시작일 이후여야 합니다.'
  }
  return e
}
export function buildEndBody(f: EndForm): Record<string, unknown> {
  const body: Record<string, unknown> = { reason: f.reason.trim() }
  if (f.end_date.trim() !== '') body.end_date = f.end_date.trim()
  return body
}

// ---- hours per day (FR-LABOR-07) ------------------------------------------------------------------------------------
export function validateHours(text: string): string {
  const t = text.trim()
  const msg = '1 이상 24 이하로 입력하세요(소수 둘째 자리까지).'
  if (!/^\d+(\.\d{1,2})?$/.test(t)) return msg
  const n = Number(t)
  return n >= 1 && n <= 24 ? '' : msg
}
/** Half a day expressed in hours of the configured day: the same figure the server uses (hours / hours per day, no rounding). */
export function exampleConversion(perDay: number): string {
  return `${trimNum(perDay / 2)}시간 = 0.5일`
}

// ---- usage (FR-LABOR-01/05/07) --------------------------------------------------------------------------------------
export function allowedPayBases(laborType: string): PayBasis[] {
  if (laborType === 'CONTRACTED') return ['JOB']
  if (laborType === 'HIRED') return ['DAY', 'JOB']
  return ['DAY']
}

export function correctionAction(a: { canEdit: boolean; closedMonth: boolean; cancelled: boolean }): ActionState {
  if (!a.canEdit) return { visible: false, enabled: false, reason: '' }
  if (a.closedMonth) return { visible: true, enabled: false, reason: '마감된 월의 기록은 정정할 수 없습니다. 마감 관리에서 재오픈을 요청한 뒤 다시 시도하세요(재오픈 요청 절차).' }
  if (a.cancelled) return { visible: true, enabled: false, reason: '취소 정정된 투입은 다시 정정할 수 없습니다. 필요하면 새 투입을 등록하세요.' }
  return { visible: true, enabled: true, reason: '' }
}

export interface CorrectionForm {
  labor_type: string
  pay_basis: string
  paid_yn: boolean
  work_hours: string
  work_days: string
  unit_rate_amount: string
  reason: string
}
export function toCorrectionForm(u: UsageRecord): CorrectionForm {
  return {
    labor_type: u.labor_type,
    pay_basis: u.pay_basis,
    paid_yn: u.paid_yn,
    work_hours: u.work_hours === null ? '' : String(u.work_hours),
    work_days: u.work_days === null ? '' : String(u.work_days),
    unit_rate_amount: u.unit_rate_amount === null || u.unit_rate_amount === undefined ? '' : String(u.unit_rate_amount),
    reason: '',
  }
}
const isNum = (t: string) => t.trim() !== '' && Number.isFinite(Number(t)) && Number(t) >= 0

export function buildCorrectionBody(f: CorrectionForm, o: UsageRecord, canSeeAmounts: boolean): Record<string, unknown> {
  const body: Record<string, unknown> = {}
  if (f.labor_type !== o.labor_type) body.labor_type = f.labor_type
  if (f.pay_basis !== o.pay_basis) body.pay_basis = f.pay_basis
  if (f.paid_yn !== o.paid_yn) body.paid_yn = f.paid_yn
  if (isNum(f.work_hours) && Number(f.work_hours) !== o.work_hours) body.work_hours = Number(f.work_hours)
  if (isNum(f.work_days) && Number(f.work_days) !== o.work_days) body.work_days = Number(f.work_days)
  if (canSeeAmounts) {
    const before = o.unit_rate_amount === null || o.unit_rate_amount === undefined ? '' : String(o.unit_rate_amount)
    if (f.unit_rate_amount.trim() !== before) body.unit_rate_amount = f.unit_rate_amount.trim() === '' ? null : Number(f.unit_rate_amount)
  }
  body.reason = f.reason.trim()
  if (o.updated_at) body.expected_updated_at = o.updated_at
  return body
}
export function validateCorrection(f: CorrectionForm, o: UsageRecord, canSeeAmounts: boolean): Record<string, string> {
  const e: Record<string, string> = {}
  if (f.reason.trim() === '') e.reason = '정정 사유를 입력해 주세요.'
  if (f.work_hours.trim() !== '' && !isNum(f.work_hours)) e.work_hours = '0 이상의 숫자를 입력해 주세요.'
  if (f.work_days.trim() !== '' && !isNum(f.work_days)) e.work_days = '0 이상의 숫자를 입력해 주세요.'
  if (canSeeAmounts && f.unit_rate_amount.trim() !== '' && !isNum(f.unit_rate_amount)) e.unit_rate_amount = '0 이상의 숫자를 입력해 주세요.'
  if (!allowedPayBases(f.labor_type).includes(f.pay_basis as PayBasis)) e.pay_basis = `${laborTypeLabel(f.labor_type)}은(는) ${allowedPayBases(f.labor_type).map((b) => PAY_BASIS_LABEL[b]).join('·')}만 가능합니다.`
  if (Object.keys(e).length === 0 || (Object.keys(e).length === 1 && e.reason)) {
    const changed = Object.keys(buildCorrectionBody(f, o, canSeeAmounts)).filter((k) => k !== 'reason' && k !== 'expected_updated_at')
    if (changed.length === 0) e._form = '변경한 값이 없습니다.'
  }
  return e
}
export function isCancelCorrection(f: Pick<CorrectionForm, 'work_days'>): boolean {
  return f.work_days.trim() !== '' && Number(f.work_days) === 0
}

/** Cash-basis figure of a usage: unpaid own/family day labour is 0 won in cash (FR-LABOR-03); a hidden figure is a dash. */
export function cashBasisText(u: Pick<UsageRecord, 'paid_yn' | 'pay_basis' | 'cash_cost_amount'>): string {
  if (u.cash_cost_amount === null || u.cash_cost_amount === undefined) return '-'
  if (!u.paid_yn && u.pay_basis === 'DAY' && u.cash_cost_amount === 0) return '0원 (무급)'
  return formatWon(u.cash_cost_amount)
}
