// @trace FR-WORK-05 FR-WORK-06 FR-WORK-07 FR-WORK-08 FR-WORK-10
// Response shapes of the work-log API (API spec Core v1.26 section 5; backend WO-203/209/210, qa-reviewed in WO-216). Parsed strictly at
// the boundary: another shape is an error, never "empty". Photos are handled by `file_id` only (ADR-0084/0157): no path or key is read.
type Obj = Record<string, unknown>
const isObj = (v: unknown): v is Obj => typeof v === 'object' && v !== null && !Array.isArray(v)

export interface PlanComparison {
  planned_date: string | null
  target_quantity: number | null
  target_unit: string | null
  plan_status: string
  actual_log_count: number
  actual_total_qty: number | null
  diff_qty: number | null
  achievement_pct: number | null
}
export interface ConflictEntry {
  local: unknown
  server: unknown
}
export interface WorkLog {
  work_log_id: string
  crop_cycle_id: string
  work_plan_id: string | null
  work_code_id: string | null
  work_code: string | null
  work_name: string | null
  user_id: string | null
  log_date: string
  is_exception_work: boolean
  category: string | null
  details: string | null
  actual_qty: number | null
  actual_unit: string | null
  sync_status: string
  /** {field: {local, server}} while a sync conflict waits for the administrator (ADR-0148); null otherwise. */
  sync_conflict_data: Record<string, ConflictEntry> | null
  out_of_plan: boolean
  plan_comparison: PlanComparison | null
  /** Optimistic-lock stamp (`expected_updated_at`). */
  updated_at: string
  cancelled_at: string | null
  cancel_reason: string | null
}
export interface HistoryRecord {
  history_id: string
  work_log_id: string
  changed_field: string
  before_value: string | null
  after_value: string | null
  change_reason: string
  changed_by: string | null
  changed_at: string
}
export type PhotoChannel = 'MOBILE' | 'PC'
export interface Photo {
  file_id: string
  work_log_id: string
  description: string | null
  upload_channel: PhotoChannel
  created_at: string
  created_by: string | null
}
export interface CycleOption {
  crop_cycle_id: string
  /** Needed to look up the names of the people assigned to the cycle (GET /fields/{id}/assignments). */
  field_id: string | null
  status: string
}
export interface Cascade {
  materials: number
  labor: number
  equipment: number
  photos: number
  plan_reverted: boolean
}

function obj(v: unknown, what: string): Obj {
  if (!isObj(v)) throw new Error(`${what}: unexpected response body`)
  return v
}
function reqStr(o: Obj, k: string, what: string): string {
  const v = o[k]
  if (typeof v !== 'string' || v === '') throw new Error(`${what}: ${k} missing`)
  return v
}
function textField(o: Obj, k: string, what: string): string {
  if (typeof o[k] !== 'string') throw new Error(`${what}: ${k} missing`)
  return o[k] as string
}
const optStr = (v: unknown): string | null => (typeof v === 'string' ? v : null)
const optNum = (v: unknown): number | null => (typeof v === 'number' && Number.isFinite(v) ? v : null)
function reqNum(o: Obj, k: string, what: string): number {
  const v = o[k]
  if (typeof v !== 'number' || !Number.isFinite(v)) throw new Error(`${what}: ${k} missing`)
  return v
}
function items(body: unknown, what: string): Obj[] {
  const o = obj(body, what)
  if (!Array.isArray(o.items) || !o.items.every(isObj)) throw new Error(`${what}: items missing`)
  return o.items as Obj[]
}

function parseComparison(v: unknown): PlanComparison | null {
  if (!isObj(v)) return null
  return {
    planned_date: optStr(v.planned_date),
    target_quantity: optNum(v.target_quantity),
    target_unit: optStr(v.target_unit),
    plan_status: optStr(v.plan_status) ?? '',
    actual_log_count: optNum(v.actual_log_count) ?? 0,
    actual_total_qty: optNum(v.actual_total_qty),
    diff_qty: optNum(v.diff_qty),
    achievement_pct: optNum(v.achievement_pct),
  }
}
function parseConflict(v: unknown): Record<string, ConflictEntry> | null {
  if (v === null || v === undefined) return null
  if (!isObj(v)) throw new Error('work log: sync_conflict_data unexpected')
  const out: Record<string, ConflictEntry> = {}
  for (const [k, e] of Object.entries(v)) out[k] = isObj(e) ? { local: e.local, server: e.server } : { local: e, server: undefined }
  return Object.keys(out).length === 0 ? null : out
}

export function parseLog(body: unknown): WorkLog {
  const o = obj(body, 'work log')
  if (typeof o.sync_status !== 'string') throw new Error('work log: sync_status missing')
  return {
    work_log_id: reqStr(o, 'work_log_id', 'work log'),
    crop_cycle_id: reqStr(o, 'crop_cycle_id', 'work log'),
    work_plan_id: optStr(o.work_plan_id),
    work_code_id: optStr(o.work_code_id),
    work_code: optStr(o.work_code),
    work_name: optStr(o.work_name),
    user_id: optStr(o.user_id),
    log_date: reqStr(o, 'log_date', 'work log'),
    is_exception_work: o.is_exception_work === true,
    category: optStr(o.category),
    details: optStr(o.details),
    actual_qty: optNum(o.actual_qty),
    actual_unit: optStr(o.actual_unit),
    sync_status: o.sync_status,
    sync_conflict_data: parseConflict(o.sync_conflict_data),
    out_of_plan: o.out_of_plan === true,
    plan_comparison: parseComparison(o.plan_comparison),
    updated_at: optStr(o.updated_at) ?? '',
    cancelled_at: optStr(o.cancelled_at),
    cancel_reason: optStr(o.cancel_reason),
  }
}
export const parseLogs = (body: unknown): WorkLog[] => items(body, 'work logs').map(parseLog)

export function parseHistory(body: unknown): HistoryRecord[] {
  return items(body, 'work log history').map((o) => ({
    history_id: reqStr(o, 'history_id', 'history'),
    work_log_id: reqStr(o, 'work_log_id', 'history'),
    changed_field: reqStr(o, 'changed_field', 'history'),
    before_value: optStr(o.before_value),
    after_value: optStr(o.after_value),
    change_reason: textField(o, 'change_reason', 'history'),
    changed_by: optStr(o.changed_by),
    changed_at: reqStr(o, 'changed_at', 'history'),
  }))
}

export function parsePhoto(body: unknown): Photo {
  const o = obj(body, 'photo')
  const ch = o.upload_channel
  if (ch !== 'MOBILE' && ch !== 'PC') throw new Error('photo: upload_channel unexpected')
  return {
    file_id: reqStr(o, 'file_id', 'photo'),
    work_log_id: reqStr(o, 'work_log_id', 'photo'),
    description: optStr(o.description),
    upload_channel: ch,
    created_at: optStr(o.created_at) ?? '',
    created_by: optStr(o.created_by),
  }
}
export const parsePhotos = (body: unknown): Photo[] => items(body, 'photos').map(parsePhoto)

export const parseCycles = (body: unknown): CycleOption[] => items(body, 'crop cycles').map((o) => ({ crop_cycle_id: reqStr(o, 'crop_cycle_id', 'crop cycle'), field_id: optStr(o.field_id), status: optStr(o.status) ?? '' }))

export function parseCascadeResult(body: unknown): { log: WorkLog; cascade: Cascade } {
  const o = obj(body, 'cancel result')
  const c = obj(o.cascade, 'cancel result.cascade')
  return {
    log: parseLog(o),
    cascade: { materials: reqNum(c, 'materials', 'cascade'), labor: reqNum(c, 'labor', 'cascade'), equipment: reqNum(c, 'equipment', 'cascade'), photos: reqNum(c, 'photos', 'cascade'), plan_reverted: c.plan_reverted === true },
  }
}
