// @trace FR-PLAN-01 FR-PLAN-02 FR-PLAN-04 FR-PLAN-05
// Response shapes of the work-plan API (API spec Core v1.26 section 4; backend WO-202/203/211) and of the lookups the screens
// need (crop cycles, work codes, assignments). List bodies are `{"items":[...]}`. Parsed strictly at the boundary: a body of
// another shape is an error (shown as a load failure), never "empty list". Field names are the API field names.

export type PlanStatus = 'PLANNED' | 'DELAYED' | 'COMPLETED' | 'CANCELLED' | 'IN_PROGRESS'

export interface PlanRecord {
  work_plan_id: string
  crop_cycle_id: string
  work_code_id: string
  work_code: string | null
  work_name: string | null
  planned_date: string
  target_quantity: number | null
  target_unit: string | null
  /** undefined = the server left it out (FIELD_WORKER: a cost estimate is not shown). */
  expected_cost_amount: number | null | undefined
  assignee_id: string | null
  status: string
}

export interface HistoryRecord {
  history_id: string
  changed_field: string
  before_value: string | null
  after_value: string | null
  reason: string | null
  changed_by: string | null
  changed_at: string
}

export interface KpiRecord {
  crop_cycle_id: string
  scope: string
  total_plans: number
  completed_count: number
  delayed_count: number
  on_time_count: number
  cancelled_excluded: number
  completion_rate_pct: number | null
  delay_rate_pct: number | null
  on_time_rate_pct: number | null
}

export interface OverdueRecord {
  work_plan_id: string
  crop_cycle_id: string
  work_code: string | null
  work_name: string | null
  planned_date: string
  assignee_id: string | null
  status: string
  overdue_days: number
  field_id: string | null
}

export interface CycleOption {
  crop_cycle_id: string
  field_id: string
  status: string
}

export interface WorkCodeOption {
  work_code_id: string
  work_code: string
  work_name: string
}

export interface Candidate {
  app_user_id: string
  user_id: string
  username: string
  crop_cycle_id: string
}

type Obj = Record<string, unknown>
const isObj = (v: unknown): v is Obj => typeof v === 'object' && v !== null && !Array.isArray(v)

function items(body: unknown, what: string): Obj[] {
  if (!isObj(body) || !Array.isArray(body.items) || !body.items.every(isObj)) throw new Error(`${what}: unexpected response body`)
  return body.items as Obj[]
}
function reqStr(o: Obj, k: string, what: string): string {
  const v = o[k]
  if (typeof v !== 'string' || v === '') throw new Error(`${what}: ${k} missing`)
  return v
}
const optStr = (v: unknown): string | null => (typeof v === 'string' ? v : null)
const optNum = (v: unknown): number | null => (typeof v === 'number' && Number.isFinite(v) ? v : null)
function reqNum(o: Obj, k: string, what: string): number {
  const v = o[k]
  if (typeof v !== 'number' || !Number.isFinite(v)) throw new Error(`${what}: ${k} missing`)
  return v
}

export function parsePlans(body: unknown): PlanRecord[] {
  return items(body, 'work-plans').map((o) => ({
    work_plan_id: reqStr(o, 'work_plan_id', 'work plan'),
    crop_cycle_id: reqStr(o, 'crop_cycle_id', 'work plan'),
    work_code_id: optStr(o.work_code_id) ?? '',
    work_code: optStr(o.work_code),
    work_name: optStr(o.work_name),
    planned_date: reqStr(o, 'planned_date', 'work plan'),
    target_quantity: optNum(o.target_quantity),
    target_unit: optStr(o.target_unit),
    expected_cost_amount: 'expected_cost_amount' in o ? optNum(o.expected_cost_amount) : undefined,
    assignee_id: optStr(o.assignee_id),
    status: reqStr(o, 'status', 'work plan'),
  }))
}

export function parseHistory(body: unknown): HistoryRecord[] {
  return items(body, 'history').map((o) => ({
    history_id: reqStr(o, 'history_id', 'history'),
    changed_field: reqStr(o, 'changed_field', 'history'),
    before_value: optStr(o.before_value),
    after_value: optStr(o.after_value),
    reason: optStr(o.reason),
    changed_by: optStr(o.changed_by),
    changed_at: optStr(o.changed_at) ?? '',
  }))
}

const rate = (o: Obj, k: string): number | null => (o[k] === null ? null : reqNum(o, k, 'kpi'))

export function parseKpi(body: unknown): KpiRecord {
  if (!isObj(body)) throw new Error('kpi: unexpected response body')
  return {
    crop_cycle_id: reqStr(body, 'crop_cycle_id', 'kpi'),
    scope: optStr(body.scope) ?? 'ALL_PLANS',
    total_plans: reqNum(body, 'total_plans', 'kpi'),
    completed_count: reqNum(body, 'completed_count', 'kpi'),
    delayed_count: reqNum(body, 'delayed_count', 'kpi'),
    on_time_count: reqNum(body, 'on_time_count', 'kpi'),
    cancelled_excluded: reqNum(body, 'cancelled_excluded', 'kpi'),
    completion_rate_pct: rate(body, 'completion_rate_pct'),
    delay_rate_pct: rate(body, 'delay_rate_pct'),
    on_time_rate_pct: rate(body, 'on_time_rate_pct'),
  }
}

export function parseOverdue(body: unknown): OverdueRecord[] {
  return items(body, 'overdue').map((o) => ({
    work_plan_id: reqStr(o, 'work_plan_id', 'overdue'),
    crop_cycle_id: reqStr(o, 'crop_cycle_id', 'overdue'),
    work_code: optStr(o.work_code),
    work_name: optStr(o.work_name),
    planned_date: reqStr(o, 'planned_date', 'overdue'),
    assignee_id: optStr(o.assignee_id),
    status: reqStr(o, 'status', 'overdue'),
    overdue_days: optNum(o.overdue_days) ?? 0,
    field_id: optStr(o.field_id),
  }))
}

export function parseCycles(body: unknown): CycleOption[] {
  return items(body, 'crop-cycles').map((o) => ({
    crop_cycle_id: reqStr(o, 'crop_cycle_id', 'crop cycle'),
    field_id: reqStr(o, 'field_id', 'crop cycle'),
    status: optStr(o.status) ?? '',
  }))
}

export function parseWorkCodes(body: unknown): WorkCodeOption[] {
  return items(body, 'work-codes')
    .filter((o) => o.is_active !== false)
    .map((o) => ({
      work_code_id: reqStr(o, 'work_code_id', 'work code'),
      work_code: optStr(o.work_code) ?? '',
      work_name: optStr(o.work_name) ?? optStr(o.work_code) ?? '',
    }))
}

/** Current assignments of a field -> candidates per cycle (the server re-checks the real rule on save). */
export function parseCandidates(body: unknown): Candidate[] {
  return items(body, 'assignments')
    .filter((o) => o.is_current !== false)
    .map((o) => ({
      app_user_id: reqStr(o, 'app_user_id', 'assignment'),
      user_id: optStr(o.user_id) ?? '',
      username: optStr(o.username) ?? optStr(o.user_id) ?? '',
      crop_cycle_id: reqStr(o, 'crop_cycle_id', 'assignment'),
    }))
}
