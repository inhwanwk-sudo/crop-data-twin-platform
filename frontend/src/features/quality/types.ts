// @trace FR-QUAL-01 FR-QUAL-03 FR-QUAL-04 FR-QUAL-06
// Response shapes of the quality API (API spec Extended v1.10 section 4; backend WO-405 / WO-406, qa-reviewed in WO-416). Parsed strictly at the boundary. Every number is read
// as a JSON number or a plain numeric text (RESULT-WO-423: the backend may send Decimal as text). There is no money field on these screens.
type Obj = Record<string, unknown>
const isObj = (v: unknown): v is Obj => typeof v === 'object' && v !== null && !Array.isArray(v)

export interface GradeView {
  detail_id: string
  detail_code: string
  detail_name: string
  review_status: string
  /** false = the quantitative criteria of the grade are not confirmed (FR-QUAL-06): shown as such, never as a final value. */
  is_confirmed: boolean
}
export interface QualityTest {
  quality_test_id: string
  harvest_log_id: string
  crop_cycle_id: string
  test_date: string
  moisture_percent: number
  defect_rate: number | null
  marketable_rate: number | null
  whole_grain_rate: number | null
  official_grade: GradeView | null
  buyer_grade: GradeView | null
  updated_at: string | null
  cancelled: boolean
  cancel_reason: string | null
}
export interface TestList {
  items: QualityTest[]
  total: number
}
export interface Kpi {
  marketable_rate_pct: number | null
  defect_rate_pct: number | null
  raw_total: number
  harvest_count: number
  marketable_missing: number
  non_marketable_missing: number
  /** 'NO_HARVEST' when no rate can be computed. */
  null_reason: string | null
}
export interface Sample {
  test_count: number
  marketable_rate_avg: number | null
  defect_rate_avg: number | null
  whole_grain_rate_avg: number | null
  moisture_avg: number | null
}
export interface Rates {
  kpi: Kpi
  sample: Sample
}
export type GradeType = 'OFFICIAL' | 'BUYER'
export type ApprovalStatus = 'PENDING' | 'APPROVED' | 'REJECTED'
export interface GradeChange {
  history_id: string
  quality_test_id: string
  crop_cycle_id: string | null
  test_date: string | null
  grade_type: GradeType
  previous_grade_detail_id: string | null
  new_grade_detail_id: string | null
  previous_grade_code: string | null
  new_grade_code: string | null
  reason: string
  approval_status: ApprovalStatus
  requested_by: string | null
  requested_at: string | null
  approved_by: string | null
  approved_at: string | null
}
export interface ChangeList {
  items: GradeChange[]
  total: number
}
export interface Decision extends GradeChange {
  /** ADR-0105: an approval never changes the price of a sale that is already registered. */
  affects_existing_sales: boolean
}
export interface CycleOption {
  crop_cycle_id: string
  status: string
}
export interface HarvestOption {
  harvest_log_id: string
  harvest_date: string
  raw_harvest_qty: number
}

const str = (o: Obj, k: string, what: string): string => {
  const v = o[k]
  if (typeof v !== 'string' || v === '') throw new Error(`${what}: ${k} is missing`)
  return v
}
const strOrNull = (o: Obj, k: string): string | null => (typeof o[k] === 'string' && o[k] !== '' ? (o[k] as string) : null)
const toNum = (v: unknown): number | null => {
  const n = typeof v === 'string' && /^-?\d+(\.\d+)?$/.test(v.trim()) ? Number(v) : v
  return typeof n === 'number' && Number.isFinite(n) ? n : null
}
const numLike = (o: Obj, k: string, what: string): number => {
  const n = toNum(o[k])
  if (n === null) throw new Error(`${what}: ${k} must be a number`)
  return n
}
const numOrNull = (o: Obj, k: string, what: string): number | null => (o[k] === null || o[k] === undefined ? null : numLike(o, k, what))
const numOr0 = (o: Obj, k: string): number => toNum(o[k]) ?? 0

function parseGrade(v: unknown): GradeView | null {
  if (!isObj(v)) return null
  const status = typeof v.review_status === 'string' ? v.review_status : ''
  return {
    detail_id: str(v, 'detail_id', 'grade'),
    detail_code: typeof v.detail_code === 'string' ? v.detail_code : '',
    detail_name: strOrNull(v, 'detail_name') ?? (typeof v.detail_code === 'string' ? v.detail_code : ''),
    review_status: status,
    is_confirmed: typeof v.is_confirmed === 'boolean' ? v.is_confirmed : status === 'APPROVED',
  }
}

export function parseTest(v: unknown): QualityTest {
  if (!isObj(v)) throw new Error('quality test: unexpected response body')
  const w = 'quality test'
  return {
    quality_test_id: str(v, 'quality_test_id', w),
    harvest_log_id: str(v, 'harvest_log_id', w),
    crop_cycle_id: str(v, 'crop_cycle_id', w),
    test_date: str(v, 'test_date', w),
    moisture_percent: numLike(v, 'moisture_percent', w),
    defect_rate: numOrNull(v, 'defect_rate', w),
    marketable_rate: numOrNull(v, 'marketable_rate', w),
    whole_grain_rate: numOrNull(v, 'whole_grain_rate', w),
    official_grade: parseGrade(v.official_grade),
    buyer_grade: parseGrade(v.buyer_grade),
    updated_at: strOrNull(v, 'updated_at'),
    cancelled: typeof v.cancelled_at === 'string' && v.cancelled_at !== '',
    cancel_reason: strOrNull(v, 'cancel_reason'),
  }
}
export function parseTestList(v: unknown): TestList {
  if (!isObj(v) || !Array.isArray(v.items)) throw new Error('quality list: unexpected response body')
  const items = v.items.map(parseTest)
  return { items, total: typeof v.total === 'number' ? v.total : items.length }
}

export function parseRates(v: unknown): Rates {
  if (!isObj(v)) throw new Error('quality rates: unexpected response body')
  const w = 'quality rates'
  const s = isObj(v.sample_rates) ? v.sample_rates : {}
  return {
    kpi: {
      marketable_rate_pct: numOrNull(v, 'marketable_rate_pct', w),
      defect_rate_pct: numOrNull(v, 'defect_rate_pct', w),
      raw_total: numOr0(v, 'raw_harvest_qty_total'),
      harvest_count: numOr0(v, 'harvest_count'),
      marketable_missing: numOr0(v, 'marketable_missing_count'),
      non_marketable_missing: numOr0(v, 'non_marketable_missing_count'),
      null_reason: strOrNull(v, 'null_reason'),
    },
    sample: {
      test_count: numOr0(s, 'test_count'),
      marketable_rate_avg: numOrNull(s, 'marketable_rate_avg', w),
      defect_rate_avg: numOrNull(s, 'defect_rate_avg', w),
      whole_grain_rate_avg: numOrNull(s, 'whole_grain_rate_avg', w),
      moisture_avg: numOrNull(s, 'moisture_avg', w),
    },
  }
}

export function parseChange(v: unknown): GradeChange {
  if (!isObj(v)) throw new Error('grade change: unexpected response body')
  const w = 'grade change'
  const type = v.grade_type
  if (type !== 'OFFICIAL' && type !== 'BUYER') throw new Error(`${w}: grade_type is unknown`)
  const st = v.approval_status
  if (st !== 'PENDING' && st !== 'APPROVED' && st !== 'REJECTED') throw new Error(`${w}: approval_status is unknown`)
  return {
    history_id: str(v, 'history_id', w),
    quality_test_id: str(v, 'quality_test_id', w),
    crop_cycle_id: strOrNull(v, 'crop_cycle_id'),
    test_date: strOrNull(v, 'test_date'),
    grade_type: type,
    previous_grade_detail_id: strOrNull(v, 'previous_grade_detail_id'),
    new_grade_detail_id: strOrNull(v, 'new_grade_detail_id'),
    previous_grade_code: strOrNull(v, 'previous_grade_code'),
    new_grade_code: strOrNull(v, 'new_grade_code'),
    reason: typeof v.reason === 'string' ? v.reason : '',
    approval_status: st,
    requested_by: strOrNull(v, 'requested_by') ?? strOrNull(v, 'changed_by'),
    requested_at: strOrNull(v, 'requested_at') ?? strOrNull(v, 'changed_at'),
    approved_by: strOrNull(v, 'approved_by'),
    approved_at: strOrNull(v, 'approved_at'),
  }
}
export function parseChangeList(v: unknown): ChangeList {
  if (!isObj(v) || !Array.isArray(v.items)) throw new Error('grade change list: unexpected response body')
  const items = v.items.map(parseChange)
  return { items, total: typeof v.total === 'number' ? v.total : items.length }
}
export function parseDecision(v: unknown): Decision {
  const c = parseChange(v)
  const flag = isObj(v) ? v.affects_existing_sales : undefined
  return { ...c, affects_existing_sales: flag === true }
}

export function parseCycles(v: unknown): CycleOption[] {
  if (!isObj(v) || !Array.isArray(v.items)) throw new Error('cycle list: unexpected response body')
  return v.items.filter(isObj).map((x) => ({ crop_cycle_id: str(x, 'crop_cycle_id', 'cycle'), status: strOrNull(x, 'status') ?? '' }))
}
export function parseHarvests(v: unknown): HarvestOption[] {
  if (!isObj(v) || !Array.isArray(v.items)) throw new Error('harvest list: unexpected response body')
  return v.items
    .filter(isObj)
    .filter((x) => !(typeof x.cancelled_at === 'string' && x.cancelled_at !== ''))
    .map((x) => ({ harvest_log_id: str(x, 'harvest_log_id', 'harvest'), harvest_date: str(x, 'harvest_date', 'harvest'), raw_harvest_qty: numOr0(x, 'raw_harvest_qty') }))
}
