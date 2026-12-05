// @trace FR-HARV-01 FR-HARV-02 FR-HARV-03
// Response shapes of the harvest API (API spec Core v1.26 section 11; backend WO-303): { items, harvest_period, totals }. Parsed strictly at the boundary.
// There is no money key in a harvest record (FR-AUTH-04: the screens show quantities only).
type Obj = Record<string, unknown>
const isObj = (v: unknown): v is Obj => typeof v === 'object' && v !== null && !Array.isArray(v)

export interface HarvestRecord {
  harvest_log_id: string
  crop_cycle_id: string
  harvest_date: string
  raw_harvest_qty: number
  dried_qty: number | null
  processed_qty: number | null
  marketable_qty: number | null
  non_marketable_qty: number | null
  moisture_percent: number | null
  /** The server cancelled it; the list endpoint leaves such rows out, a locally cancelled row carries the mark until the next read. */
  cancelled: boolean
}
export interface HarvestTotals {
  count: number
  raw_harvest_qty: number
  dried_qty: number
  processed_qty: number
  marketable_qty: number
  non_marketable_qty: number
}
export interface HarvestList {
  items: HarvestRecord[]
  period: { start: string; end: string } | null
  totals: HarvestTotals
}
export interface CycleOption {
  crop_cycle_id: string
  status: string
}

const str = (o: Obj, k: string, what: string): string => {
  const v = o[k]
  if (typeof v !== 'string' || v === '') throw new Error(`${what}: ${k} is missing`)
  return v
}
const req = (o: Obj, k: string, what: string): number => {
  const v = o[k]
  if (typeof v !== 'number' || !Number.isFinite(v)) throw new Error(`${what}: ${k} must be a number`)
  return v
}
const opt = (o: Obj, k: string, what: string): number | null => {
  const v = o[k]
  if (v === null || v === undefined) return null
  if (typeof v !== 'number' || !Number.isFinite(v)) throw new Error(`${what}: ${k} must be a number or null`)
  return v
}

export function parseHarvest(v: unknown): HarvestRecord {
  if (!isObj(v)) throw new Error('harvest: unexpected response body')
  const w = 'harvest'
  return {
    harvest_log_id: str(v, 'harvest_log_id', w),
    crop_cycle_id: str(v, 'crop_cycle_id', w),
    harvest_date: str(v, 'harvest_date', w),
    raw_harvest_qty: req(v, 'raw_harvest_qty', w),
    dried_qty: opt(v, 'dried_qty', w),
    processed_qty: opt(v, 'processed_qty', w),
    marketable_qty: opt(v, 'marketable_qty', w),
    non_marketable_qty: opt(v, 'non_marketable_qty', w),
    moisture_percent: opt(v, 'moisture_percent', w),
    cancelled: typeof v.cancelled_at === 'string' && v.cancelled_at !== '',
  }
}

export function parseHarvestList(body: unknown): HarvestList {
  if (!isObj(body) || !Array.isArray(body.items)) throw new Error('harvest-logs: unexpected response body')
  const items = body.items.map(parseHarvest)
  const p = body.harvest_period
  const period = isObj(p) && typeof p.start === 'string' && typeof p.end === 'string' ? { start: p.start, end: p.end } : null
  const t = isObj(body.totals) ? body.totals : {}
  const n = (k: string): number => (typeof t[k] === 'number' ? (t[k] as number) : 0)
  return {
    items,
    period,
    totals: { count: n('count'), raw_harvest_qty: n('raw_harvest_qty'), dried_qty: n('dried_qty'), processed_qty: n('processed_qty'), marketable_qty: n('marketable_qty'), non_marketable_qty: n('non_marketable_qty') },
  }
}

export function parseCycles(body: unknown): CycleOption[] {
  if (!isObj(body) || !Array.isArray(body.items)) throw new Error('crop-cycles: unexpected response body')
  return body.items.filter(isObj).map((o) => ({ crop_cycle_id: str(o, 'crop_cycle_id', 'crop cycle'), status: typeof o.status === 'string' ? o.status : '' }))
}
