// @trace FR-CYCLE-01 FR-CYCLE-03 FR-CYCLE-06 FR-CYCLE-07 FR-CYCLE-08
// Row shapes of the crop-cycle API (API spec Core v1.26 section 3; backend WO-201: `crop_cycle.*` plus the code names
// `crop_code`, `variety_code` and the review statuses of the variety and the cultivation type). Responses are validated at
// the boundary: a body of another shape throws instead of rendering half-filled screens.

export const STATUSES = ['PLANNED', 'IN_PROGRESS', 'HARVESTED', 'SETTLED', 'CLOSED', 'CANCELLED', 'FAILED'] as const
export type CycleStatus = (typeof STATUSES)[number]

/** FR-CYCLE-03: 계획/진행/수확완료/정산완료/종료/취소/실패. */
export const STATUS_LABEL: Record<CycleStatus, string> = {
  PLANNED: '계획',
  IN_PROGRESS: '진행',
  HARVESTED: '수확완료',
  SETTLED: '정산완료',
  CLOSED: '종료',
  CANCELLED: '취소',
  FAILED: '실패',
}

export type ReviewStatus = 'DRAFT' | 'REVIEWED' | 'APPROVED' | 'DEPRECATED'

export interface CycleRecord {
  crop_cycle_id: string
  farm_business_id: string | null
  field_id: string
  field_plot_id: string | null
  plot_code: string | null
  season_year: number
  crop_id: string
  variety_id: string | null
  cultivation_type: string
  cycle_seq: number
  cultivation_area_m2: number | null
  status: CycleStatus
  planned_start_date: string | null
  actual_start_date: string | null
  end_date: string | null
  target_harvest_qty: number | null
  /** `undefined` = the server did not send it (FIELD_WORKER never gets a profit figure, FR-AUTH-04); `null` = no target set. */
  target_revenue_amount: number | null | undefined
  crop_code: string
  variety_code: string | null
  variety_review_status: ReviewStatus | null
  cultivation_type_review_status: ReviewStatus | null
}

export interface HistoryRecord {
  history_id: string
  previous_status: string | null
  new_status: string
  reason: string | null
  changed_by: string | null
  changed_at: string
}

type Obj = Record<string, unknown>
const isObj = (v: unknown): v is Obj => typeof v === 'object' && v !== null && !Array.isArray(v)

function items(body: unknown, what: string): Obj[] {
  if (!isObj(body) || !Array.isArray(body.items)) throw new Error(`Unexpected ${what} list`)
  return body.items.map((x) => {
    if (!isObj(x)) throw new Error(`Unexpected ${what} row`)
    return x
  })
}
function reqStr(o: Obj, k: string, what: string): string {
  const v = o[k]
  if (typeof v !== 'string' || v === '') throw new Error(`Unexpected ${what}.${k}`)
  return v
}
const optStr = (v: unknown): string | null => (typeof v === 'string' ? v : null)
function reqInt(o: Obj, k: string, what: string): number {
  const v = o[k]
  if (typeof v !== 'number' || !Number.isInteger(v)) throw new Error(`Unexpected ${what}.${k}`)
  return v
}
/** NUMERIC columns arrive as numbers (Decimal -> float) or numeric strings; null stays null, garbage is an error. */
function optNum(o: Obj, k: string, what: string): number | null {
  const v = o[k]
  if (v === null || v === undefined) return null
  const n = typeof v === 'number' ? v : typeof v === 'string' && v.trim() !== '' ? Number(v) : Number.NaN
  if (!Number.isFinite(n)) throw new Error(`Unexpected ${what}.${k}`)
  return n
}
const review = (v: unknown): ReviewStatus | null => (v === 'DRAFT' || v === 'REVIEWED' || v === 'APPROVED' || v === 'DEPRECATED' ? v : null)

export function parseCycle(raw: unknown): CycleRecord {
  if (!isObj(raw)) throw new Error('Unexpected cycle')
  const status = raw.status
  if (typeof status !== 'string' || !(STATUSES as readonly string[]).includes(status)) throw new Error('Unexpected cycle.status')
  return {
    crop_cycle_id: reqStr(raw, 'crop_cycle_id', 'cycle'),
    farm_business_id: optStr(raw.farm_business_id),
    field_id: reqStr(raw, 'field_id', 'cycle'),
    field_plot_id: optStr(raw.field_plot_id),
    plot_code: optStr(raw.plot_code),
    season_year: reqInt(raw, 'season_year', 'cycle'),
    crop_id: reqStr(raw, 'crop_id', 'cycle'),
    variety_id: optStr(raw.variety_id),
    cultivation_type: reqStr(raw, 'cultivation_type', 'cycle'),
    cycle_seq: typeof raw.cycle_seq === 'number' ? raw.cycle_seq : 0,
    cultivation_area_m2: optNum(raw, 'cultivation_area_m2', 'cycle'),
    status: status as CycleStatus,
    planned_start_date: optStr(raw.planned_start_date),
    actual_start_date: optStr(raw.actual_start_date),
    end_date: optStr(raw.end_date),
    target_harvest_qty: optNum(raw, 'target_harvest_qty', 'cycle'),
    target_revenue_amount: 'target_revenue_amount' in raw ? optNum(raw, 'target_revenue_amount', 'cycle') : undefined,
    crop_code: reqStr(raw, 'crop_code', 'cycle'),
    variety_code: optStr(raw.variety_code),
    variety_review_status: review(raw.variety_review_status),
    cultivation_type_review_status: review(raw.cultivation_type_review_status),
  }
}

export function parseCycles(body: unknown): CycleRecord[] {
  return items(body, 'crop-cycles').map(parseCycle)
}

export function parseHistory(body: unknown): HistoryRecord[] {
  return items(body, 'history').map((o) => ({
    history_id: reqStr(o, 'history_id', 'history'),
    previous_status: optStr(o.previous_status),
    new_status: reqStr(o, 'new_status', 'history'),
    reason: optStr(o.reason),
    changed_by: optStr(o.changed_by),
    changed_at: reqStr(o, 'changed_at', 'history'),
  }))
}
