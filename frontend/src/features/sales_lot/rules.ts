// @trace FR-SALE-03 FR-SALE-08
// Pure rules of the lot-allocation area of SCR-SALE-01 (register) and SCR-SALE-02 (correct, cancel, allocation list): which lots can still be taken
// from, whether the allocation rows add up to the sale quantity, what the FIFO suggestion fills in, the request body. The server stays the final judge
// (sum, lot balance, lot belongs to the cycle, closed period); this only tells the user early. Quantities are compared in 1/10000 units so
// 0.1 + 0.2 style float noise never decides a validation. No money is handled here: the allocation area has no unit price or amount.
import type { AllocationRow, LotOption, Suggestion } from './types'

export const SCALE = 10_000
export const units = (n: number): number => Math.round(n * SCALE)
const NUM_RE = /^-?\d+(\.\d+)?$/
/** Plain decimal text (thousands commas allowed); anything else is NaN. */
export function parseQty(text: string): number {
  const t = text.trim().replace(/,/g, '')
  return NUM_RE.test(t) ? Number(t) : Number.NaN
}
export function formatQty(n: number | null | undefined): string {
  if (n === null || n === undefined || !Number.isFinite(n)) return '-'
  return n.toLocaleString('ko-KR', { maximumFractionDigits: 4 })
}
/** A number as input text (no thousands separator, no float noise). */
export const qtyText = (n: number): string => String(Math.round(n * SCALE) / SCALE)

/** A probe quantity larger than any stock: the FIFO suggestion then lists every lot that holds stock (used when the lot list itself is not readable). */
export const LOT_PROBE_QTY = 999_999_999_999

export interface LotRow {
  /** Local key of the row (stable across edits, not sent). */
  key: number
  storage_lot_id: string
  qty: string
}
export interface LotAllocationBody {
  storage_lot_id: string
  allocated_qty: number
}
/** What the host page needs: is the lot mode on, may it save, why not, and the body part. */
export interface LotState {
  active: boolean
  ok: boolean
  reason: string
  allocations: LotAllocationBody[]
  /** Edit only: the allocations differ from the stored ones. */
  changed: boolean
}
export const NO_LOT: LotState = { active: false, ok: true, reason: '', allocations: [], changed: false }

export const MSG = {
  needQty: '판매수량을 먼저 입력해 주세요.',
  needRows: '배분할 로트와 수량을 입력해 주세요.',
  needLot: '로트를 선택해 주세요.',
  needAllocQty: '배분 수량을 입력해 주세요.',
  positive: '배분 수량은 0보다 큰 숫자로 입력해 주세요.',
  duplicate: '같은 로트를 두 번 배분할 수 없습니다.',
  noLots: '배분 가능한 로트가 없습니다.',
  suggestNote: '제안은 조회만 하며 재고는 바뀌지 않습니다. 내용을 확인·수정한 뒤 판매를 등록해야 재고가 차감됩니다.',
  restore: '판매를 취소하면 배분한 로트 재고가 복원됩니다.',
  editNote: '배분을 바꾸면 로트별 차이만큼 재고가 다시 계산됩니다. 합계는 판매수량과 같아야 합니다.',
  prepSuggest: '준비 계정에서는 제안을 조회할 수 없습니다. 정식 계정으로 전환한 뒤 이용해 주세요.',
} as const

/** What a lot can still give: its stock plus what this very sale already holds of it (edit). */
export function availableOf(lot: LotOption, own: Readonly<Record<string, number>> = {}): number {
  return (units(lot.balance_qty) + units(own[lot.storage_lot_id] ?? 0)) / SCALE
}

const isBlank = (r: LotRow) => r.storage_lot_id === '' && r.qty.trim() === ''

export interface Evaluation {
  state: LotState
  rowErrors: Record<number, string>
  /** Sum of the valid quantities. */
  sum: number
  /** Sum minus sale quantity (null while the sale quantity is not a number). */
  diff: number | null
  /** One line for the user: the sum against the sale quantity. */
  summary: string
}

export function evaluate(
  rows: readonly LotRow[],
  soldQtyText: string,
  lots: readonly LotOption[],
  opts: { own?: Readonly<Record<string, number>>; initial?: readonly LotRow[] } = {},
): Evaluation {
  const own = opts.own ?? {}
  const byId = new Map(lots.map((l) => [l.storage_lot_id, l]))
  const rowErrors: Record<number, string> = {}
  const seen = new Set<string>()
  const body: LotAllocationBody[] = []
  let sumUnits = 0
  for (const r of rows) {
    if (isBlank(r)) continue
    if (r.storage_lot_id === '') {
      rowErrors[r.key] = MSG.needLot
      continue
    }
    if (seen.has(r.storage_lot_id)) rowErrors[r.key] = MSG.duplicate
    seen.add(r.storage_lot_id)
    if (r.qty.trim() === '') {
      rowErrors[r.key] ??= MSG.needAllocQty
      continue
    }
    const q = parseQty(r.qty)
    if (!(q > 0)) {
      rowErrors[r.key] ??= MSG.positive
      continue
    }
    const lot = byId.get(r.storage_lot_id)
    if (lot) {
      const avail = availableOf(lot, own)
      const over = units(q) - units(avail)
      if (over > 0) rowErrors[r.key] ??= `이 로트의 재고 잔량(${formatQty(avail)})보다 ${formatQty(over / SCALE)} 많습니다.`
    }
    sumUnits += units(q)
    body.push({ storage_lot_id: r.storage_lot_id, allocated_qty: q })
  }
  const sum = sumUnits / SCALE
  const sold = parseQty(soldQtyText)
  const soldOk = soldQtyText.trim() !== '' && sold > 0
  const diff = soldOk ? (sumUnits - units(sold)) / SCALE : null
  let reason = ''
  if (Object.keys(rowErrors).length > 0) reason = '배분 입력을 확인해 주세요.'
  else if (!soldOk) reason = MSG.needQty
  else if (body.length === 0) reason = MSG.needRows
  else if (diff !== null && diff !== 0) reason = `배분 합계(${formatQty(sum)})가 판매수량(${formatQty(sold)})과 ${formatQty(Math.abs(diff))} ${diff > 0 ? '많습니다' : '모자랍니다'}.`
  const summary = soldOk ? `배분 합계 ${formatQty(sum)} / 판매수량 ${formatQty(sold)}` : `배분 합계 ${formatQty(sum)}`
  const changed = opts.initial ? allocationsChanged(opts.initial, rows) : false
  return { state: { active: true, ok: reason === '', reason, allocations: body, changed }, rowErrors, sum, diff, summary }
}

/** True when the rows hold other lots or quantities than the initial ones (blank rows ignored). */
export function allocationsChanged(initial: readonly LotRow[], now: readonly LotRow[]): boolean {
  const map = (rs: readonly LotRow[]) => {
    const m = new Map<string, number>()
    for (const r of rs) if (!isBlank(r) && r.storage_lot_id !== '') m.set(r.storage_lot_id, (m.get(r.storage_lot_id) ?? 0) + units(parseQty(r.qty) || 0))
    return m
  }
  const a = map(initial)
  const b = map(now)
  if (a.size !== b.size) return true
  for (const [k, v] of a) if (b.get(k) !== v) return true
  return false
}

/** The suggestion as input rows: only the input fields are filled, nothing is sent. */
export function rowsFromSuggestion(s: Suggestion, nextKey: () => number): LotRow[] {
  return s.items.filter((i) => i.suggested_qty > 0).map((i) => ({ key: nextKey(), storage_lot_id: i.storage_lot_id, qty: qtyText(i.suggested_qty) }))
}
export function suggestionNote(s: Suggestion): string {
  if (s.items.length === 0) return MSG.noLots
  const base = `제안 결과: ${s.items.length}개 로트에서 ${formatQty(s.suggested_total_qty)} 배분 가능`
  return s.shortage_qty > 0 ? `${base}. 부족 수량 ${formatQty(s.shortage_qty)}: 재고가 모자랍니다.` : `${base}.`
}

/** Rows of an existing sale's allocations (edit start). */
export function rowsFromAllocations(items: readonly AllocationRow[], nextKey: () => number): LotRow[] {
  return items.filter((i) => i.allocated_qty > 0).map((i) => ({ key: nextKey(), storage_lot_id: i.storage_lot_id, qty: qtyText(i.allocated_qty) }))
}
export function ownOf(items: readonly AllocationRow[]): Record<string, number> {
  const m: Record<string, number> = {}
  for (const i of items) m[i.storage_lot_id] = (m[i.storage_lot_id] ?? 0) + i.allocated_qty
  return m
}
/** Lots known from the list plus the lots a sale already holds (a lot can be missing from a reduced list). */
export function mergeLots(lots: readonly LotOption[], items: readonly AllocationRow[]): LotOption[] {
  const out = [...lots]
  for (const i of items) {
    if (!out.some((l) => l.storage_lot_id === i.storage_lot_id)) {
      out.push({ storage_lot_id: i.storage_lot_id, lot_code: i.lot_code, location: i.location, stored_at: i.stored_at, balance_qty: i.balance_qty, unit: null })
    }
  }
  return out
}
/** Lots a row may pick: its own choice plus every lot no other row uses. */
export function choicesFor(lots: readonly LotOption[], rows: readonly LotRow[], row: LotRow): LotOption[] {
  const used = new Set(rows.filter((r) => r.key !== row.key && r.storage_lot_id !== '').map((r) => r.storage_lot_id))
  return lots.filter((l) => !used.has(l.storage_lot_id))
}
/** The request body part: only in lot mode. */
export function withAllocations(body: Record<string, unknown>, lot: LotState): Record<string, unknown> {
  return lot.active ? { ...body, allocations: lot.allocations.map((a) => ({ ...a })) } : body
}
export function lotLabel(l: Pick<LotOption, 'lot_code' | 'stored_at' | 'balance_qty'>): string {
  return `${l.lot_code}${l.stored_at ? ` (입고 ${l.stored_at.slice(0, 10)})` : ''} · 잔량 ${formatQty(l.balance_qty)}`
}
