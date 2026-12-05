// @trace FR-LABOR-01 FR-LABOR-02 FR-LABOR-03 FR-LABOR-04 FR-LABOR-05 FR-AUTH-04
// Response shapes of the labor API (API spec Core v1.26 section 7; backend WO-207). Parsed strictly at the boundary: another shape
// is an error, never "empty". Money keys the server leaves out (FIELD_WORKER, ADR-0176) stay undefined, never 0.

export interface RateRecord {
  labor_rate_id: string
  farm_business_id: string | null
  labor_type: string
  standard_daily_rate: number
  effective_start_date: string
  effective_end_date: string | null
  created_at: string
}

export type PayBasis = 'DAY' | 'JOB'

export interface UsageWarning {
  code: string
  message: string
}

export interface UsageRecord {
  labor_usage_id: string
  work_log_id: string
  worker_id: string | null
  labor_type: string
  pay_basis: PayBasis
  paid_yn: boolean
  work_hours: number | null
  work_days: number | null
  unit_rate_amount: number | null | undefined
  cash_cost_amount: number | null | undefined
  management_cost_amount: number | null | undefined
  is_cancelled: boolean
  warnings: UsageWarning[]
  updated_at: string | null
}

export interface TypeSummary {
  labor_type: string
  usage_count: number
  work_days: number
  cash_cost_amount: number | undefined
  management_cost_amount: number | undefined
}

export interface SummaryRecord {
  crop_cycle_id: string
  usage_count: number
  cash_cost_amount: number | undefined
  management_cost_amount: number | undefined
  difference_amount: number | undefined
  by_labor_type: TypeSummary[]
}

type Obj = Record<string, unknown>
const isObj = (v: unknown): v is Obj => typeof v === 'object' && v !== null && !Array.isArray(v)
function obj(v: unknown, what: string): Obj {
  if (!isObj(v)) throw new Error(`Unexpected ${what}`)
  return v
}
function str(r: Obj, k: string, what: string): string {
  if (typeof r[k] !== 'string') throw new Error(`Unexpected ${what}.${k}`)
  return r[k] as string
}
function num(r: Obj, k: string, what: string): number {
  if (typeof r[k] !== 'number') throw new Error(`Unexpected ${what}.${k}`)
  return r[k] as number
}
const numOrNull = (r: Obj, k: string, what: string): number | null => (r[k] === null || r[k] === undefined ? null : num(r, k, what))
/** undefined = key absent (hidden by the server); null = present and empty. */
const moneyOpt = (r: Obj, k: string, what: string): number | null | undefined => (k in r ? numOrNull(r, k, what) : undefined)
const moneyNum = (r: Obj, k: string, what: string): number | undefined => (k in r && r[k] !== null ? num(r, k, what) : undefined)
function list(body: unknown, what: string): Obj[] {
  const r = obj(body, what)
  if (!Array.isArray(r.items)) throw new Error(`Unexpected ${what}`)
  return r.items.map((i) => obj(i, what))
}

export function parseRate(body: unknown): RateRecord {
  const r = obj(body, 'labor rate')
  return {
    labor_rate_id: str(r, 'labor_rate_id', 'labor rate'),
    farm_business_id: typeof r.farm_business_id === 'string' ? r.farm_business_id : null,
    labor_type: str(r, 'labor_type', 'labor rate'),
    standard_daily_rate: num(r, 'standard_daily_rate', 'labor rate'),
    effective_start_date: str(r, 'effective_start_date', 'labor rate'),
    effective_end_date: typeof r.effective_end_date === 'string' ? r.effective_end_date : null,
    created_at: typeof r.created_at === 'string' ? r.created_at : '',
  }
}
export function parseRates(body: unknown): RateRecord[] {
  return list(body, 'labor rate list').map(parseRate)
}

/** GET /farm-businesses/{id}: labor_hours_per_day (null = not set, the default applies). */
export function parseFarmHours(body: unknown): number | null {
  const r = obj(body, 'farm business')
  return typeof r.labor_hours_per_day === 'number' ? r.labor_hours_per_day : null
}

export function parseUpdatedAt(body: unknown): string | null {
  const r = obj(body, 'farm business')
  return typeof r.updated_at === 'string' ? r.updated_at : null
}

export function parseUsage(body: unknown): UsageRecord {
  const r = obj(body, 'labor usage')
  const basis = r.pay_basis
  if (basis !== 'DAY' && basis !== 'JOB') throw new Error('Unexpected labor usage.pay_basis')
  const warnings = Array.isArray(r.warnings)
    ? r.warnings.filter(isObj).map((w) => ({ code: typeof w.code === 'string' ? w.code : '', message: typeof w.message === 'string' ? w.message : '' }))
    : []
  return {
    labor_usage_id: str(r, 'labor_usage_id', 'labor usage'),
    work_log_id: str(r, 'work_log_id', 'labor usage'),
    worker_id: typeof r.worker_id === 'string' ? r.worker_id : null,
    labor_type: str(r, 'labor_type', 'labor usage'),
    pay_basis: basis,
    paid_yn: r.paid_yn === true,
    work_hours: numOrNull(r, 'work_hours', 'labor usage'),
    work_days: numOrNull(r, 'work_days', 'labor usage'),
    unit_rate_amount: moneyOpt(r, 'unit_rate_amount', 'labor usage'),
    cash_cost_amount: moneyOpt(r, 'cash_cost_amount', 'labor usage'),
    management_cost_amount: moneyOpt(r, 'management_cost_amount', 'labor usage'),
    is_cancelled: r.is_cancelled === true,
    warnings,
    updated_at: typeof r.updated_at === 'string' ? r.updated_at : null,
  }
}
export function parseUsages(body: unknown): UsageRecord[] {
  return list(body, 'labor usage list').map(parseUsage)
}

export function parseSummary(body: unknown): SummaryRecord {
  const r = obj(body, 'labor summary')
  if (!Array.isArray(r.by_labor_type)) throw new Error('Unexpected labor summary.by_labor_type')
  return {
    crop_cycle_id: str(r, 'crop_cycle_id', 'labor summary'),
    usage_count: num(r, 'usage_count', 'labor summary'),
    cash_cost_amount: moneyNum(r, 'cash_cost_amount', 'labor summary'),
    management_cost_amount: moneyNum(r, 'management_cost_amount', 'labor summary'),
    difference_amount: moneyNum(r, 'difference_amount', 'labor summary'),
    by_labor_type: r.by_labor_type.map((t) => {
      const o = obj(t, 'labor summary type')
      return {
        labor_type: str(o, 'labor_type', 'labor summary type'),
        usage_count: num(o, 'usage_count', 'labor summary type'),
        work_days: num(o, 'work_days', 'labor summary type'),
        cash_cost_amount: moneyNum(o, 'cash_cost_amount', 'labor summary type'),
        management_cost_amount: moneyNum(o, 'management_cost_amount', 'labor summary type'),
      }
    }),
  }
}
