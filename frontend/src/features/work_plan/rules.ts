// @trace FR-PLAN-01 FR-PLAN-02 FR-PLAN-04 FR-PLAN-05
// Pure rules of SCR-PLAN-01/02 (kept in .ts so tsc checks them): form modes (ADR-0142), validation with API field names,
// request bodies, which action is available (ADR-0057/0061), overdue test, calendar grid and KPI text.
// The server stays the final judge of every rule; nothing here decides a permission.
import type { PlanRecord } from './types'

export type FormMode = 'register' | 'edit' | 'reassign'

/** ADR-0142: which fields a mode may edit. Everything else is shown read-only (and never sent). */
export const EDITABLE_FIELDS: Record<FormMode, string[]> = {
  register: ['crop_cycle_id', 'work_code_id', 'planned_date', 'target_quantity', 'target_unit', 'expected_cost_amount', 'assignee_id'],
  edit: ['planned_date', 'target_quantity', 'reason'],
  reassign: ['new_assignee_id', 'reason'],
}

export const STATUS_LABEL: Record<string, string> = {
  PLANNED: '예정',
  DELAYED: '지연',
  COMPLETED: '완료',
  CANCELLED: '취소',
  IN_PROGRESS: '진행',
}
export const statusLabel = (s: string): string => STATUS_LABEL[s] ?? s
/** Status filter of SCR-PLAN-01 (the list hides cancelled plans unless CANCELLED is asked for). */
export const STATUS_FILTER: Array<[string, string]> = [
  ['', '취소 제외 전체'],
  ['PLANNED', '예정'],
  ['DELAYED', '지연'],
  ['COMPLETED', '완료'],
  ['CANCELLED', '취소'],
]

export const isOpen = (status: string): boolean => status === 'PLANNED' || status === 'DELAYED'

const MS_DAY = 86_400_000
/** The Asia/Seoul calendar day of a moment (the server counts overdue by this day, RESULT-WO-209). */
export function todayKst(now: Date = new Date()): string {
  return new Date(now.getTime() + 9 * 3_600_000).toISOString().slice(0, 10)
}

/** An open plan whose day has passed: the KPI counts it as delayed even before the batch marks it DELAYED. */
export function isOverdue(plan: Pick<PlanRecord, 'status' | 'planned_date'>, today: string): boolean {
  return isOpen(plan.status) && plan.planned_date < today
}

// ---- forms ------------------------------------------------------------------------------------------------------------

export interface RegisterForm {
  crop_cycle_id: string
  work_code_id: string
  planned_date: string
  target_quantity: string
  target_unit: string
  expected_cost_amount: string
  assignee_id: string
}
export interface EditForm {
  planned_date: string
  target_quantity: string
  reason: string
}
export interface ReassignForm {
  new_assignee_id: string
  reason: string
}
export type FormErrors<T> = Partial<Record<keyof T, string>>

export const emptyRegisterForm = (cycle = ''): RegisterForm => ({ crop_cycle_id: cycle, work_code_id: '', planned_date: '', target_quantity: '', target_unit: '', expected_cost_amount: '', assignee_id: '' })
export const editFormOf = (p: PlanRecord): EditForm => ({ planned_date: p.planned_date, target_quantity: p.target_quantity === null ? '' : String(p.target_quantity), reason: '' })

const NUM_RE = /^\d+(\.\d+)?$/
/** Number of a text field: only plain non-negative decimals; anything else is NaN. */
export function parseAmount(text: string): number {
  const t = text.trim().replace(/,/g, '')
  return NUM_RE.test(t) ? Number(t) : Number.NaN
}

export function isValidDate(text: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(text)) return false
  const d = new Date(`${text}T00:00:00Z`)
  return !Number.isNaN(d.getTime()) && d.toISOString().slice(0, 10) === text && d.getUTCFullYear() >= 2000 && d.getUTCFullYear() <= 2100
}

export function validateRegister(f: RegisterForm): FormErrors<RegisterForm> {
  const e: FormErrors<RegisterForm> = {}
  if (f.crop_cycle_id.trim() === '') e.crop_cycle_id = '작형을 선택해 주세요.'
  if (f.work_code_id.trim() === '') e.work_code_id = '작업코드를 선택해 주세요.'
  if (f.planned_date.trim() === '') e.planned_date = '예정일을 입력해 주세요.'
  else if (!isValidDate(f.planned_date)) e.planned_date = '예정일은 YYYY-MM-DD 형식의 올바른 날짜여야 합니다.'
  const q = parseAmount(f.target_quantity)
  if (f.target_quantity.trim() === '') e.target_quantity = '목표작업량을 입력해 주세요.'
  else if (!(q > 0)) e.target_quantity = '목표작업량은 0보다 큰 숫자여야 합니다.'
  if (f.expected_cost_amount.trim() !== '' && !(parseAmount(f.expected_cost_amount) >= 0)) e.expected_cost_amount = '예상비용은 0 이상의 숫자여야 합니다.'
  if (f.assignee_id.trim() === '') e.assignee_id = '담당자를 선택해 주세요.'
  return e
}

export function validateEdit(plan: PlanRecord, f: EditForm): FormErrors<EditForm> {
  const e: FormErrors<EditForm> = {}
  if (f.planned_date.trim() === '') e.planned_date = '예정일을 입력해 주세요.'
  else if (!isValidDate(f.planned_date)) e.planned_date = '예정일은 YYYY-MM-DD 형식의 올바른 날짜여야 합니다.'
  if (f.target_quantity.trim() === '' || !(parseAmount(f.target_quantity) > 0)) e.target_quantity = '목표작업량은 0보다 큰 숫자여야 합니다.'
  if (f.reason.trim() === '') e.reason = '변경 사유를 입력해 주세요.'
  if (!e.planned_date && !e.target_quantity && Object.keys(buildPatchBody(plan, f)).length === 0 && !e.reason) e.planned_date = '예정일 또는 목표작업량을 바꿔 주세요.'
  return e
}

export function validateReassign(plan: PlanRecord, f: ReassignForm): FormErrors<ReassignForm> {
  const e: FormErrors<ReassignForm> = {}
  if (f.new_assignee_id.trim() === '') e.new_assignee_id = '새 담당자를 선택해 주세요.'
  else if (f.new_assignee_id === plan.assignee_id) e.new_assignee_id = '현재 담당자와 다른 사람을 선택해 주세요.'
  if (f.reason.trim() === '') e.reason = '재할당 사유를 입력해 주세요.'
  return e
}

export function buildCreateBody(f: RegisterForm): Record<string, unknown> {
  const body: Record<string, unknown> = {
    crop_cycle_id: f.crop_cycle_id,
    work_code_id: f.work_code_id,
    planned_date: f.planned_date.trim(),
    target_quantity: parseAmount(f.target_quantity),
  }
  if (f.target_unit.trim() !== '') body.target_unit = f.target_unit.trim()
  if (f.expected_cost_amount.trim() !== '') body.expected_cost_amount = parseAmount(f.expected_cost_amount)
  if (f.assignee_id.trim() !== '') body.assignee_id = f.assignee_id
  return body
}

/** Edit mode sends only what changed (+ the reason); an unchanged form sends nothing. The assignee is never part of it (ADR-0051). */
export function buildPatchBody(plan: PlanRecord, f: EditForm): Record<string, unknown> {
  const body: Record<string, unknown> = {}
  if (f.planned_date.trim() !== '' && f.planned_date.trim() !== plan.planned_date) body.planned_date = f.planned_date.trim()
  const q = parseAmount(f.target_quantity)
  if (!Number.isNaN(q) && q !== plan.target_quantity) body.target_quantity = q
  if (Object.keys(body).length > 0 && f.reason.trim() !== '') body.reason = f.reason.trim()
  return body
}

export function buildReassignBody(f: ReassignForm): { new_assignee_id: string; reason: string } {
  return { new_assignee_id: f.new_assignee_id, reason: f.reason.trim() }
}

// ---- actions ----------------------------------------------------------------------------------------------------------

export interface PlanPerms {
  view: boolean
  create: boolean
  update: boolean
  reassign: boolean
  logCreate: boolean
}
export interface ActionState {
  visible: boolean
  enabled: boolean
  reason: string
}
export interface PlanActions {
  logRecord: ActionState
  edit: ActionState
  reassign: ActionState
  cancel: ActionState
}

const DONE_REASON = '완료된 계획은 수정할 수 없습니다.'
const CANCELLED_REASON = '취소된 계획은 읽기 전용입니다.'

/**
 * Action table of SCR-PLAN-01 (ADR-0061): no permission = hidden; not available in this state = visible but disabled with a reason.
 * "실적이 있는 계획 취소" cannot be known on the client (no work-log list on this screen): the 409 of the server is shown instead.
 */
export function planActions(plan: Pick<PlanRecord, 'status'>, perms: PlanPerms): PlanActions {
  const open = isOpen(plan.status)
  const stateReason = plan.status === 'COMPLETED' ? DONE_REASON : plan.status === 'CANCELLED' ? CANCELLED_REASON : plan.status === 'IN_PROGRESS' ? '진행 중인 계획은 수정할 수 없습니다.' : ''
  const logReason = plan.status === 'COMPLETED' ? '완료됨' : plan.status === 'CANCELLED' ? CANCELLED_REASON : stateReason
  const mk = (has: boolean, reason: string): ActionState => ({ visible: has, enabled: has && open, reason: has && !open ? reason : '' })
  return {
    logRecord: mk(perms.logCreate, logReason),
    edit: mk(perms.update, stateReason),
    reassign: mk(perms.reassign, stateReason),
    cancel: mk(perms.update, stateReason),
  }
}

// ---- calendar ---------------------------------------------------------------------------------------------------------

export interface DayCell {
  date: string
  inMonth: boolean
}

const iso = (ms: number) => new Date(ms).toISOString().slice(0, 10)

/** Weeks (Sunday first) covering a month; `month` is 1-12. */
export function monthGrid(year: number, month: number): DayCell[][] {
  const first = Date.UTC(year, month - 1, 1)
  const lead = new Date(first).getUTCDay()
  const days = new Date(Date.UTC(year, month, 0)).getUTCDate()
  const weeks = Math.ceil((lead + days) / 7)
  const start = first - lead * MS_DAY
  const prefix = `${year}-${String(month).padStart(2, '0')}`
  const out: DayCell[][] = []
  for (let w = 0; w < weeks; w++) {
    const row: DayCell[] = []
    for (let d = 0; d < 7; d++) {
      const date = iso(start + (w * 7 + d) * MS_DAY)
      row.push({ date, inMonth: date.startsWith(prefix) })
    }
    out.push(row)
  }
  return out
}

/** First and last day shown by the grid of a month: the `from`/`to` of GET /work-plans (G4). */
export function gridRange(year: number, month: number): { from: string; to: string } {
  const g = monthGrid(year, month).flat()
  return { from: g[0].date, to: g[g.length - 1].date }
}

export function groupByDate(plans: PlanRecord[]): Map<string, PlanRecord[]> {
  const m = new Map<string, PlanRecord[]>()
  for (const p of plans) {
    const list = m.get(p.planned_date)
    if (list) list.push(p)
    else m.set(p.planned_date, [p])
  }
  return m
}

export function shiftMonth(year: number, month: number, delta: number): { year: number; month: number } {
  const idx = year * 12 + (month - 1) + delta
  return { year: Math.floor(idx / 12), month: (idx % 12) + 1 }
}

// ---- display ----------------------------------------------------------------------------------------------------------

export const pctText = (v: number | null): string => (v === null ? '-' : `${v.toFixed(1)}%`)
export const formatNumber = (n: number | null | undefined): string => (n === null || n === undefined ? '-' : n.toLocaleString('ko-KR'))
export const quantityText = (p: Pick<PlanRecord, 'target_quantity' | 'target_unit'>): string =>
  p.target_quantity === null ? '-' : `${formatNumber(p.target_quantity)}${p.target_unit ? ` ${p.target_unit}` : ''}`

/** Field name -> history label of the 변경 이력 table. */
export const HISTORY_FIELD_LABEL: Record<string, string> = {
  planned_date: '예정일',
  target_quantity: '목표작업량',
  expected_cost_amount: '예상비용',
  assignee_id: '담당자',
  status: '상태',
}
export const historyFieldLabel = (f: string): string => HISTORY_FIELD_LABEL[f] ?? f
