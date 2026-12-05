// @trace FR-SALE-01 FR-SALE-02 FR-SALE-04 FR-SALE-05 FR-SALE-06 FR-SALE-07
// Response shapes of the sales API (API spec Core v1.26 section 11 DOM-16; backend WO-304 sales, WO-305 confirm and channel summary, qa-checked in
// WO-316) and of the crop-cycle lookup. Parsed strictly at the boundary: a body of another shape is a load error, never an empty list. Field names are
// the API field names. Numbers arrive as JSON numbers (Decimal -> float on the server); a numeric string is accepted too.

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
function num(o: Obj, k: string, what: string): number {
  const v = o[k]
  const n = typeof v === 'number' ? v : typeof v === 'string' && v.trim() !== '' ? Number(v) : Number.NaN
  if (!Number.isFinite(n)) throw new Error(`Unexpected ${what}.${k}`)
  return n
}

/** One sale (sales_log row). approval_status: PENDING / CONFIRMED / CANCELLED. */
export interface SaleRow {
  sales_log_id: string
  crop_cycle_id: string
  sales_order_id: string | null
  sold_qty: number
  unit_price_amount: number
  sales_amount: number
  buyer_name: string | null
  sales_channel: string | null
  sold_at: string
  approval_status: string
  approved_by: string | null
  created_by: string | null
  /** The optimistic lock of a correction (sent back as expected_updated_at). */
  updated_at: string
}

export interface SaleList {
  items: SaleRow[]
  total: number
  limit: number
  offset: number
  /** Marketable harvest minus the live (not cancelled) sales of the cycle, computed by the server. */
  remaining_sellable_qty: number
}

export type SaleSaved = SaleRow & { remaining_sellable_qty: number | null }

function parseSale(v: unknown): SaleRow {
  const o = obj(v, 'sale')
  return {
    sales_log_id: str(o, 'sales_log_id', 'sale'),
    crop_cycle_id: str(o, 'crop_cycle_id', 'sale'),
    sales_order_id: optStr(o.sales_order_id),
    sold_qty: num(o, 'sold_qty', 'sale'),
    unit_price_amount: num(o, 'unit_price_amount', 'sale'),
    sales_amount: num(o, 'sales_amount', 'sale'),
    buyer_name: optStr(o.buyer_name),
    sales_channel: optStr(o.sales_channel),
    sold_at: str(o, 'sold_at', 'sale'),
    approval_status: str(o, 'approval_status', 'sale'),
    approved_by: optStr(o.approved_by),
    created_by: optStr(o.created_by),
    updated_at: str(o, 'updated_at', 'sale'),
  }
}

export function parseSaleList(body: unknown): SaleList {
  const o = obj(body, 'sale list')
  if (!Array.isArray(o.items)) throw new Error('Unexpected sale list.items')
  return {
    items: o.items.map(parseSale),
    total: num(o, 'total', 'sale list'),
    limit: num(o, 'limit', 'sale list'),
    offset: num(o, 'offset', 'sale list'),
    remaining_sellable_qty: num(o, 'remaining_sellable_qty', 'sale list'),
  }
}

export function parseSaleOne(body: unknown): SaleSaved {
  const o = obj(body, 'sale')
  const r = o.remaining_sellable_qty
  return { ...parseSale(o), remaining_sellable_qty: typeof r === 'number' ? r : null }
}

export function parseOrderId(body: unknown): string {
  return str(obj(body, 'sales order'), 'sales_order_id', 'sales order')
}

export interface ChannelItem {
  sales_channel: string
  sales_count: number
  sold_qty: number
  sales_amount: number
  avg_unit_price: number
  deduction_amount: number
  net_amount: number
}
export interface ChannelSummary {
  crop_cycle_id: string
  items: ChannelItem[]
}

export function parseChannelSummary(body: unknown): ChannelSummary {
  const o = obj(body, 'channel summary')
  if (!Array.isArray(o.items)) throw new Error('Unexpected channel summary.items')
  return {
    crop_cycle_id: str(o, 'crop_cycle_id', 'channel summary'),
    items: o.items.map((raw) => {
      const i = obj(raw, 'channel item')
      return {
        sales_channel: str(i, 'sales_channel', 'channel item'),
        sales_count: num(i, 'sales_count', 'channel item'),
        sold_qty: num(i, 'sold_qty', 'channel item'),
        sales_amount: num(i, 'sales_amount', 'channel item'),
        avg_unit_price: num(i, 'avg_unit_price', 'channel item'),
        deduction_amount: num(i, 'deduction_amount', 'channel item'),
        net_amount: num(i, 'net_amount', 'channel item'),
      }
    }),
  }
}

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

