// @trace FR-SALE-03 FR-SALE-08
// Response shapes of the lot-allocation sales API (API spec Extended v1.10 section 6; backend WO-409, qa-checked in WO-416) and of the storage-lot list
// (WO-407). Parsed strictly at the boundary: a body of another shape is a load error, never an empty list. Quantities arrive as JSON numbers; a
// Decimal string ("600.0000") is accepted too (QA: WO-423 found money/quantity serialisation differing between endpoints).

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
/** A JSON number or a plain decimal string; anything else is a shape error. */
export function qtyOf(v: unknown, what: string): number {
  const n = typeof v === 'number' ? v : typeof v === 'string' && /^-?\d+(\.\d+)?$/.test(v.trim()) ? Number(v) : Number.NaN
  if (!Number.isFinite(n)) throw new Error(`Unexpected ${what}`)
  return n
}
function arr(o: Obj, k: string, what: string): unknown[] {
  const v = o[k]
  if (!Array.isArray(v)) throw new Error(`Unexpected ${what}.${k}`)
  return v
}

/** One live storage lot of a cycle with its stock (balance = sum of the stock events, computed by the server). */
export interface LotOption {
  storage_lot_id: string
  lot_code: string
  location: string | null
  stored_at: string | null
  balance_qty: number
  unit: string | null
}

/** GET /storage-lots?crop_cycle_id= (STORAGE_VIEW). Cancelled lots are left out. */
export function parseLotList(body: unknown): LotOption[] {
  const o = obj(body, 'storage lots')
  return arr(o, 'items', 'storage lots')
    .map((raw) => obj(raw, 'storage lot'))
    .filter((l) => optStr(l.cancelled_at) === null)
    .map((l) => ({
      storage_lot_id: str(l, 'storage_lot_id', 'storage lot'),
      lot_code: optStr(l.lot_code) ?? str(l, 'storage_lot_id', 'storage lot'),
      location: optStr(l.location),
      stored_at: optStr(l.stored_at),
      balance_qty: qtyOf(l.balance_qty, 'storage lot.balance_qty'),
      unit: optStr(l.unit),
    }))
}

export interface SuggestionItem {
  rank: number
  storage_lot_id: string
  lot_code: string
  location: string | null
  stored_at: string | null
  balance_qty: number
  suggested_qty: number
}
export interface Suggestion {
  crop_cycle_id: string
  requested_qty: number
  suggested_total_qty: number
  shortage_qty: number
  items: SuggestionItem[]
}

/** GET /sales-logs/allocation-suggestion (SALES_VIEW): FIFO suggestion, read only. */
export function parseSuggestion(body: unknown): Suggestion {
  const o = obj(body, 'suggestion')
  return {
    crop_cycle_id: str(o, 'crop_cycle_id', 'suggestion'),
    requested_qty: qtyOf(o.requested_qty, 'suggestion.requested_qty'),
    suggested_total_qty: qtyOf(o.suggested_total_qty, 'suggestion.suggested_total_qty'),
    shortage_qty: qtyOf(o.shortage_qty, 'suggestion.shortage_qty'),
    items: arr(o, 'items', 'suggestion').map((raw, i) => {
      const it = obj(raw, 'suggestion item')
      return {
        rank: typeof it.rank === 'number' ? it.rank : i + 1,
        storage_lot_id: str(it, 'storage_lot_id', 'suggestion item'),
        lot_code: optStr(it.lot_code) ?? str(it, 'storage_lot_id', 'suggestion item'),
        location: optStr(it.location),
        stored_at: optStr(it.stored_at),
        balance_qty: qtyOf(it.balance_qty, 'suggestion item.balance_qty'),
        suggested_qty: qtyOf(it.suggested_qty, 'suggestion item.suggested_qty'),
      }
    }),
  }
}

export interface AllocationRow {
  allocation_id: string
  storage_lot_id: string
  allocated_qty: number
  lot_code: string
  location: string | null
  stored_at: string | null
  /** The lot's stock now (after this sale's own take-out). */
  balance_qty: number
  lot_cancelled: boolean
}
export interface AllocationList {
  sales_log_id: string
  items: AllocationRow[]
  total: number
  total_allocated_qty: number
}

/** GET /sales-logs/{id}/allocations (SALES_VIEW). Only quantities: no unit price or amount. */
export function parseAllocations(body: unknown): AllocationList {
  const o = obj(body, 'allocations')
  const items = arr(o, 'items', 'allocations').map((raw) => {
    const r = obj(raw, 'allocation')
    return {
      allocation_id: str(r, 'allocation_id', 'allocation'),
      storage_lot_id: str(r, 'storage_lot_id', 'allocation'),
      allocated_qty: qtyOf(r.allocated_qty, 'allocation.allocated_qty'),
      lot_code: optStr(r.lot_code) ?? str(r, 'storage_lot_id', 'allocation'),
      location: optStr(r.location),
      stored_at: optStr(r.stored_at),
      balance_qty: qtyOf(r.balance_qty ?? 0, 'allocation.balance_qty'),
      lot_cancelled: r.lot_cancelled === true,
    }
  })
  return {
    sales_log_id: str(o, 'sales_log_id', 'allocations'),
    items,
    total: typeof o.total === 'number' ? o.total : items.length,
    total_allocated_qty: o.total_allocated_qty === undefined ? items.reduce((a, i) => a + i.allocated_qty, 0) : qtyOf(o.total_allocated_qty, 'allocations.total_allocated_qty'),
  }
}
