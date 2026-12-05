// @trace FR-AUTH-20 FR-AUTH-21 FR-AUTH-22 FR-WORK-09
// Response shapes of the close-period API (API spec Core v1.26 section 14; backend WO-310, qa-checked in WO-316; close-status = ADR-0177 item 2).
// Parsed strictly at the boundary: a body of another shape is a load error, never an empty screen. Field names are the API field names.
// No money field exists in any of these responses.

type Obj = Record<string, unknown>
const isObj = (v: unknown): v is Obj => typeof v === 'object' && v !== null && !Array.isArray(v)

function obj(v: unknown, what: string): Obj {
  if (!isObj(v)) throw new Error(`Unexpected ${what}`)
  return v
}
function str(o: Obj, k: string, what: string): string {
  const v = o[k]
  if (typeof v !== 'string') throw new Error(`Unexpected ${what}.${k}`)
  return v
}
const optStr = (v: unknown): string | null => (typeof v === 'string' ? v : null)
function bool(o: Obj, k: string, what: string): boolean {
  const v = o[k]
  if (typeof v !== 'boolean') throw new Error(`Unexpected ${what}.${k}`)
  return v
}
function num(o: Obj, k: string, what: string): number {
  const v = o[k]
  if (typeof v !== 'number' || !Number.isFinite(v)) throw new Error(`Unexpected ${what}.${k}`)
  return v
}

export type CloseType = 'MONTHLY_CLOSE' | 'SEASON_CLOSE'

/** GET /farm-businesses/{id}/close-status?month=YYYY-MM (ADR-0177 item 2). */
export interface SeasonClosed {
  crop_cycle_id: string
  close_period_id: string
  closed_at: string | null
}
export interface CloseStatus {
  farm_business_id: string
  month: string
  monthly_closed: boolean
  monthly_close_period_id: string | null
  closed_at: string | null
  season_closed_cycles: SeasonClosed[]
}
export function parseCloseStatus(body: unknown): CloseStatus {
  const o = obj(body, 'close status')
  if (!Array.isArray(o.season_closed_cycles)) throw new Error('Unexpected close status.season_closed_cycles')
  return {
    farm_business_id: optStr(o.farm_business_id) ?? '',
    month: str(o, 'month', 'close status'),
    monthly_closed: bool(o, 'monthly_closed', 'close status'),
    monthly_close_period_id: optStr(o.monthly_close_period_id),
    closed_at: optStr(o.closed_at),
    season_closed_cycles: o.season_closed_cycles.map((raw) => {
      const s = obj(raw, 'season closed cycle')
      return { crop_cycle_id: str(s, 'crop_cycle_id', 'season closed cycle'), close_period_id: str(s, 'close_period_id', 'season closed cycle'), closed_at: optStr(s.closed_at) }
    }),
  }
}

/** A close_period row as the four POST endpoints return it. */
export interface ClosePeriod {
  close_period_id: string
  farm_business_id: string
  crop_cycle_id: string | null
  close_type: CloseType
  period_year_month: string | null
  is_active: boolean
  closed_at: string | null
  reopen_requested_at: string | null
  reopen_requested_by: string | null
  reopen_request_reason: string | null
}
function closeType(o: Obj, what: string): CloseType {
  const t = str(o, 'close_type', what)
  if (t !== 'MONTHLY_CLOSE' && t !== 'SEASON_CLOSE') throw new Error(`Unexpected ${what}.close_type`)
  return t
}
export function parsePeriod(body: unknown): ClosePeriod {
  const o = obj(body, 'close period')
  return {
    close_period_id: str(o, 'close_period_id', 'close period'),
    farm_business_id: optStr(o.farm_business_id) ?? '',
    crop_cycle_id: optStr(o.crop_cycle_id),
    close_type: closeType(o, 'close period'),
    period_year_month: optStr(o.period_year_month),
    is_active: bool(o, 'is_active', 'close period'),
    closed_at: optStr(o.closed_at),
    reopen_requested_at: optStr(o.reopen_requested_at),
    reopen_requested_by: optStr(o.reopen_requested_by),
    reopen_request_reason: optStr(o.reopen_request_reason),
  }
}

/** One waiting request of GET /close-periods/reopen-requests?status=REQUESTED (RESULT-WO-310 section 6). */
export interface ReopenRequest {
  close_period_id: string
  close_type: CloseType
  period_year_month: string | null
  crop_cycle_id: string | null
  requested_by: string
  request_reason: string
  requested_at: string
  closed_at: string | null
}
export interface ReopenList {
  items: ReopenRequest[]
  total: number
  limit: number
  offset: number
}
export function parseReopenList(body: unknown): ReopenList {
  const o = obj(body, 'reopen requests')
  if (!Array.isArray(o.items)) throw new Error('Unexpected reopen requests.items')
  return {
    items: o.items.map((raw) => {
      const r = obj(raw, 'reopen request')
      return {
        close_period_id: str(r, 'close_period_id', 'reopen request'),
        close_type: closeType(r, 'reopen request'),
        period_year_month: optStr(r.period_year_month),
        crop_cycle_id: optStr(r.crop_cycle_id),
        requested_by: str(r, 'requested_by', 'reopen request'),
        request_reason: optStr(r.request_reason) ?? '',
        requested_at: str(r, 'requested_at', 'reopen request'),
        closed_at: optStr(r.closed_at),
      }
    }),
    total: num(o, 'total', 'reopen requests'),
    limit: num(o, 'limit', 'reopen requests'),
    offset: num(o, 'offset', 'reopen requests'),
  }
}

/** GET /crop-cycles: only the id and the status are needed. */
export interface CycleOption {
  crop_cycle_id: string
  status: string
}
export function parseCycles(body: unknown): CycleOption[] {
  const o = obj(body, 'crop cycles')
  if (!Array.isArray(o.items)) throw new Error('Unexpected crop cycles.items')
  return o.items.map((raw) => {
    const c = obj(raw, 'crop cycle')
    return { crop_cycle_id: str(c, 'crop_cycle_id', 'crop cycle'), status: optStr(c.status) ?? '' }
  })
}

/** GET /farm-businesses/{id}: only the account type is needed (to tell a preparation account, FR-AUTH-06). */
export function parseFarmType(body: unknown): string {
  return str(obj(body, 'farm business'), 'business_type', 'farm business')
}
