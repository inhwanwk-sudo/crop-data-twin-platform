// @trace FR-STORE-01 FR-STORE-02 FR-STORE-03 FR-STORE-04 FR-AUTH-04
// Response shapes of the storage API (API spec Extended v1.10 section 5; backend WO-407 / WO-408, qa-reviewed in WO-416). Parsed strictly at the boundary. Quantities and amounts
// arrive as a number OR as JSON text (the real backend sends Decimal sums as text, probe of WO-423), so every figure is read with `numLike`. The stock of a lot is the SERVER's sum
// of its events: the page never adds events up (ADR-0003), and the pending disposal quantity is its own figure (not part of the balance). A viewer without the money right never
// gets the loss amount or the unit cost out of the parser, even if a misbehaving server sent them: the API is the real judge, this is defense in depth (FR-AUTH-04, ADR-0176 #2).
import { parseTitle } from './rules'

type Obj = Record<string, unknown>
const isObj = (v: unknown): v is Obj => typeof v === 'object' && v !== null && !Array.isArray(v)

export type Channel = 'MOBILE' | 'PC'
export type TxnType = 'INBOUND' | 'OUTBOUND' | 'LOSS' | 'DISPOSAL' | 'TRANSFER' | 'ADJUSTMENT'
export type Approval = 'PENDING' | 'APPROVED' | 'REJECTED'
export const TXN_TYPES: readonly TxnType[] = ['INBOUND', 'OUTBOUND', 'LOSS', 'DISPOSAL', 'TRANSFER', 'ADJUSTMENT']
const APPROVALS: readonly Approval[] = ['PENDING', 'APPROVED', 'REJECTED']

export interface Photo {
  file_id: string
  upload_channel: Channel
  created_at: string | null
}
export interface Lot {
  storage_lot_id: string
  crop_cycle_id: string
  lot_code: string
  location: string | null
  initial_qty: number
  unit: string
  stored_at: string
  /** The server's sum of the events (a cancelled lot has none). */
  balance_qty: number
  /** Pending disposals: shown apart, never part of the balance. */
  pending_disposal_qty: number
  created_by: string | null
  updated_at: string | null
  cancelled: boolean
}
export interface LotList {
  items: Lot[]
  total: number
}
export interface Txn {
  inventory_txn_id: string
  storage_lot_id: string
  txn_type: TxnType
  /** As stored: positive for INBOUND / OUTBOUND / LOSS / DISPOSAL, signed for ADJUSTMENT / TRANSFER. */
  txn_qty: number
  txn_date: string
  reason: string | null
  approval_status: Approval | null
  counterpart_storage_lot_id: string | null
  related_sales_log_id: string | null
  created_at: string | null
  created_by: string | null
  evidence_photos: Photo[]
}
export interface TxnList {
  items: Txn[]
  total: number
  balance_qty: number
  pending_disposal_qty: number
}
/** The answer of an approve / reject: the event and the lot figures after it. */
export interface Decision extends Txn {
  balance_qty: number | null
  pending_disposal_qty: number | null
}
export interface Loss {
  /** LOSS + approved DISPOSAL (a pending or rejected disposal is no loss, ADR-0055). */
  storage_loss_qty: number
  loss_qty: number
  disposal_qty: number
  pending_disposal_qty: number
  marketable_qty_total: number
  lot_count: number
  /** Absent for a viewer without the money right; null = no marketable quantity yet. */
  unit_cost_per_kg?: number | null
  storage_loss_amount?: number | null
}
export interface PendingItem {
  target_id: string
  title: string
  lot_code: string
  qty: number | null
  crop_cycle_id: string
  requested_at: string | null
  requested_by: string | null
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
const strOrNull = (o: Obj, k: string): string | null => (typeof o[k] === 'string' && o[k] !== '' ? (o[k] as string) : null)
/** A number or a plain numeric text. */
const numLike = (o: Obj, k: string, what: string): number => {
  const v = o[k]
  const n = typeof v === 'string' && /^-?\d+(\.\d+)?$/.test(v.trim()) ? Number(v) : v
  if (typeof n !== 'number' || !Number.isFinite(n)) throw new Error(`${what}: ${k} must be a number`)
  return n
}
const numOrNull = (o: Obj, k: string, what: string): number | null => (o[k] === null || o[k] === undefined ? null : numLike(o, k, what))

export function parsePhoto(v: unknown): Photo {
  if (!isObj(v)) throw new Error('photo: unexpected body')
  const ch = v.upload_channel
  if (ch !== 'MOBILE' && ch !== 'PC') throw new Error('photo: upload_channel is unknown')
  return { file_id: str(v, 'file_id', 'photo'), upload_channel: ch, created_at: strOrNull(v, 'created_at') }
}

export function parseLot(v: unknown): Lot {
  if (!isObj(v)) throw new Error('lot: unexpected response body')
  const w = 'lot'
  return {
    storage_lot_id: str(v, 'storage_lot_id', w),
    crop_cycle_id: str(v, 'crop_cycle_id', w),
    lot_code: strOrNull(v, 'lot_code') ?? '',
    location: strOrNull(v, 'location'),
    initial_qty: numLike(v, 'initial_qty', w),
    unit: strOrNull(v, 'unit') ?? 'kg',
    stored_at: strOrNull(v, 'stored_at') ?? '',
    balance_qty: numLike(v, 'balance_qty', w),
    pending_disposal_qty: numLike(v, 'pending_disposal_qty', w),
    created_by: strOrNull(v, 'created_by'),
    updated_at: strOrNull(v, 'updated_at'),
    cancelled: typeof v.cancelled_at === 'string' && v.cancelled_at !== '',
  }
}
export function parseLots(v: unknown): LotList {
  if (!isObj(v) || !Array.isArray(v.items)) throw new Error('lot list: unexpected response body')
  const items = v.items.map(parseLot)
  return { items, total: typeof v.total === 'number' ? v.total : items.length }
}

export function parseTxn(v: unknown): Txn {
  if (!isObj(v)) throw new Error('inventory event: unexpected response body')
  const w = 'inventory event'
  const type = v.txn_type
  if (typeof type !== 'string' || !(TXN_TYPES as readonly string[]).includes(type)) throw new Error(`${w}: txn_type is unknown`)
  const ap = v.approval_status
  if (ap !== null && ap !== undefined && !(APPROVALS as readonly unknown[]).includes(ap)) throw new Error(`${w}: approval_status is unknown`)
  return {
    inventory_txn_id: str(v, 'inventory_txn_id', w),
    storage_lot_id: str(v, 'storage_lot_id', w),
    txn_type: type as TxnType,
    txn_qty: numLike(v, 'txn_qty', w),
    txn_date: strOrNull(v, 'txn_date') ?? '',
    reason: strOrNull(v, 'reason'),
    approval_status: (ap ?? null) as Approval | null,
    counterpart_storage_lot_id: strOrNull(v, 'counterpart_storage_lot_id'),
    related_sales_log_id: strOrNull(v, 'related_sales_log_id'),
    created_at: strOrNull(v, 'created_at'),
    created_by: strOrNull(v, 'created_by'),
    evidence_photos: Array.isArray(v.evidence_photos) ? v.evidence_photos.map(parsePhoto) : [],
  }
}
export function parseTxnList(v: unknown): TxnList {
  if (!isObj(v) || !Array.isArray(v.items)) throw new Error('inventory event list: unexpected response body')
  const items = v.items.map(parseTxn)
  return { items, total: typeof v.total === 'number' ? v.total : items.length, balance_qty: numLike(v, 'balance_qty', 'inventory event list'), pending_disposal_qty: numLike(v, 'pending_disposal_qty', 'inventory event list') }
}
export function parseDecision(v: unknown): Decision {
  const t = parseTxn(v)
  const o = v as Obj
  return { ...t, balance_qty: numOrNull(o, 'balance_qty', 'decision'), pending_disposal_qty: numOrNull(o, 'pending_disposal_qty', 'decision') }
}
/** The answer of a disposal request: the event plus the lot figures (same shape as a decision). */
export const parseDisposal = parseDecision

export function parseLoss(v: unknown, showMoney: boolean): Loss {
  if (!isObj(v)) throw new Error('storage loss: unexpected response body')
  const w = 'storage loss'
  const by = isObj(v.loss_qty_by_type) ? v.loss_qty_by_type : {}
  const loss: Loss = {
    storage_loss_qty: numLike(v, 'storage_loss_qty', w),
    loss_qty: numOrNull(by, 'LOSS', w) ?? 0,
    disposal_qty: numOrNull(by, 'DISPOSAL', w) ?? 0,
    pending_disposal_qty: numLike(v, 'pending_disposal_qty', w),
    marketable_qty_total: numLike(v, 'marketable_qty_total', w),
    lot_count: typeof v.lot_count === 'number' ? v.lot_count : 0,
  }
  if (showMoney) {
    loss.unit_cost_per_kg = numOrNull(v, 'unit_cost_per_kg', w)
    loss.storage_loss_amount = numOrNull(v, 'storage_loss_amount', w)
  }
  return loss
}

const PENDING_TYPES = ['STORAGE_DISPOSAL', 'STORAGE_APPROVE', 'DISPOSAL']
export function parsePending(v: unknown): PendingItem[] {
  if (!isObj(v) || !Array.isArray(v.items)) throw new Error('approvals/pending: unexpected response body')
  return v.items
    .filter(isObj)
    .filter((i) => typeof i.type === 'string' && PENDING_TYPES.includes(i.type))
    .map((i) => {
      const title = typeof i.title === 'string' ? i.title : ''
      const t = parseTitle(title)
      return {
        target_id: str(i, 'target_id', 'approval item'),
        title,
        lot_code: t.lotCode,
        qty: t.qty,
        crop_cycle_id: typeof i.crop_cycle_id === 'string' ? i.crop_cycle_id : '',
        requested_at: strOrNull(i, 'requested_at'),
        requested_by: strOrNull(i, 'requested_by'),
      }
    })
}

export function parseCycles(v: unknown): CycleOption[] {
  if (!isObj(v) || !Array.isArray(v.items)) throw new Error('cycle list: unexpected response body')
  return v.items.filter(isObj).map((x) => ({ crop_cycle_id: str(x, 'crop_cycle_id', 'cycle'), status: strOrNull(x, 'status') ?? '' }))
}
