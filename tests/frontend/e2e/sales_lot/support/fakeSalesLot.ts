// Network-boundary fake of the lot-allocation sales API for the MOCK-mode E2E of WO-426 (SCR-SALE-01 lot area, SCR-SALE-02 allocation list/correction/cancel).
// It layers on the W3 sales fake (support of tests/frontend/e2e/sales) and answers, BEFORE it, everything about the lot cycle LOTC plus the three lot reads,
// shaped after the REAL backend of WO-409 / WO-407 (qa-checked in WO-416, RESULT-WO-409): GET /storage-lots (STORAGE_VIEW; SALES_MANAGER has none -> 403),
// GET /sales-logs/allocation-suggestion (SALES_VIEW, FIFO by stored_at, read only, 403 for a prep account), GET /sales-logs/{id}/allocations (SALES_VIEW; an
// empty list for a sale without allocations), POST/PATCH/cancel with `allocations`: order of checks = closed period (409 CLOSED_PERIOD) first, then
// 422 on allocations (missing for a lot cycle, duplicate lot, sum mismatch), then 409 CONFLICT when a lot holds less than asked. Stock is DERIVED
// (initial quantity minus the allocations of live sales minus outside movements), as on the server. Every other request falls through to the W3 fake.
// MOCK: nothing here is the real backend; the real-backend run is a separate step (tests/frontend/e2e/sales_lot/real).
import type { Page, Route } from '@playwright/test'
import { SEED_PERMISSIONS } from '../../menu/support/seedPermissions'
import { C1, C2, C3, ME, TODAY, installFakeSales, type FakeSales, type FakeSalesOptions, type FSale } from '../../sales/support/fakeSales'

export { C1, C2, C3, ME, TODAY }
export type { FakeSales, FSale }
export const LOTC = '2027-A03-RICE-KOS-TG-0001' // lot cycle: marketable 3,000, two lots
export const LOT_A = 'b0000000-0000-4000-8000-00000000000a' // stored 2027-04-01, 900 in, 300 held by SL1 -> 600 left
export const LOT_B = 'b0000000-0000-4000-8000-00000000000b' // stored 2027-04-10, 500 in -> 500 left
export const SL1 = '91000000-0000-4000-8000-000000000001' // PENDING lot sale of 300 from LOT_A (mine)
export const SL2 = '91000000-0000-4000-8000-000000000002' // CANCELLED lot sale (read only)
export const MARKETABLE_LOT = 3000
const UUID_V4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/
export const isUuidV4 = (s: string | undefined): boolean => typeof s === 'string' && UUID_V4.test(s)

interface Lot {
  storage_lot_id: string
  lot_code: string
  location: string
  stored_at: string
  initial: number
}
interface Alloc {
  allocation_id: string
  sales_log_id: string
  storage_lot_id: string
  qty: number
}
export interface FakeLotOptions extends FakeSalesOptions {
  /** Quantities and ids of the lot reads are Decimal strings ("600.0000") instead of numbers (the server shows both forms in places). */
  decimalStrings?: boolean
}
export interface FakeLot {
  w3: FakeSales
  /** Every request this fake saw, "METHOD /path". */
  calls: string[]
  /** Idempotency-Key of each write by "METHOD /path" (undefined = header missing). */
  keys: Record<string, Array<string | undefined>>
  bodies: Record<string, Array<Record<string, unknown>>>
  lotSales: FSale[]
  /** Stock of a lot right now (derived like the server). */
  balance(lotId: string): number
  /** Quantity another user took out of a lot outside this screen (a parallel sale): the screen's numbers get stale. */
  takeOutside(lotId: string, qty: number): void
  allocationsOf(saleId: string): Array<{ storage_lot_id: string; qty: number }>
  offline: boolean
  failNext: { status: number; body: unknown } | null
  dropResponseNext: boolean
  writeDelayMs: number
  closedMonths: string[]
  suggestions: number
  lotReads: number
  /** When true GET /storage-lots answers 500 (lots cannot be known). */
  lotsFail: boolean
}

const err = (status: number, code: string, message: string, fields: Array<{ field: string; code: string; message: string }> = []) => ({
  status,
  body: { error_code: code, message, field_errors: fields, correlation_id: 'fake-' + code.toLowerCase() },
})
const fe = (field: string, code: string, message: string) => [{ field, code, message }]
const q4 = (n: number) => Math.round(n * 10000) / 10000
const money = (n: number) => Math.round(n * 100) / 100
const fmt = (n: number) => String(q4(n))

export async function installFakeSalesLot(page: Page, opts: FakeLotOptions): Promise<FakeLot> {
  const w3 = await installFakeSales(page, opts)
  const perms = new Set(opts.permissions ?? SEED_PERMISSIONS[opts.role] ?? [])
  const has = (c: string) => perms.has(c)
  const lots: Lot[] = [
    { storage_lot_id: LOT_A, lot_code: 'LOT-20270401-001', location: '1동 저온창고', stored_at: '2027-04-01', initial: 900 },
    { storage_lot_id: LOT_B, lot_code: 'LOT-20270410-002', location: '2동 저온창고', stored_at: '2027-04-10', initial: 500 },
  ]
  const allocs: Alloc[] = []
  const outside = new Map<string, number>()
  let seq = 500
  let tick = 0
  const stamp = () => `2027-05-10T02:00:${String(10 + ++tick).padStart(2, '0')}+00:00`
  const lotSale = (id: string, p: Pick<FSale, 'sold_qty' | 'unit_price_amount' | 'buyer_name' | 'sales_channel' | 'sold_at' | 'approval_status'>): FSale => ({
    sales_log_id: id, crop_cycle_id: LOTC, sales_order_id: null, sales_amount: money(p.sold_qty * p.unit_price_amount), quality_grade_detail_id: null, approved_by: null,
    created_at: '2027-05-02T01:00:00+00:00', created_by: ME, updated_at: '2027-05-02T01:00:00+00:00', updated_by: ME, ...p,
  })
  const fake: FakeLot = {
    w3,
    calls: [],
    keys: {},
    bodies: {},
    lotSales: [
      lotSale(SL1, { sold_qty: 300, unit_price_amount: 2800, buyer_name: '신안수협', sales_channel: 'AUCTION_MARKET', sold_at: '2027-05-02', approval_status: 'PENDING' }),
      lotSale(SL2, { sold_qty: 100, unit_price_amount: 2800, buyer_name: '목포상회', sales_channel: 'DIRECT', sold_at: '2027-05-03', approval_status: 'CANCELLED' }),
    ],
    balance: (id) => {
      const lot = lots.find((l) => l.storage_lot_id === id)
      if (!lot) return 0
      const held = allocs.filter((a) => a.storage_lot_id === id && fake.lotSales.find((s) => s.sales_log_id === a.sales_log_id)?.approval_status !== 'CANCELLED').reduce((n, a) => n + a.qty, 0)
      return q4(lot.initial - held - (outside.get(id) ?? 0))
    },
    takeOutside: (id, qty) => outside.set(id, (outside.get(id) ?? 0) + qty),
    allocationsOf: (sid) => allocs.filter((a) => a.sales_log_id === sid).map((a) => ({ storage_lot_id: a.storage_lot_id, qty: a.qty })),
    offline: false,
    failNext: null,
    dropResponseNext: false,
    writeDelayMs: 0,
    closedMonths: [],
    suggestions: 0,
    lotReads: 0,
    lotsFail: false,
  }
  allocs.push({ allocation_id: 'c0000000-0000-4000-8000-000000000001', sales_log_id: SL1, storage_lot_id: LOT_A, qty: 300 })
  allocs.push({ allocation_id: 'c0000000-0000-4000-8000-000000000002', sales_log_id: SL2, storage_lot_id: LOT_A, qty: 100 })

  const num = (n: number): number | string => (opts.decimalStrings ? n.toFixed(4) : n)
  const live = (except?: string) => fake.lotSales.filter((s) => s.approval_status !== 'CANCELLED' && s.sales_log_id !== except)
  const remaining = (except?: string) => MARKETABLE_LOT - live(except).reduce((n, s) => n + s.sold_qty, 0)
  const json = (route: Route, status: number, body: unknown) => route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
  const fail = (route: Route, e: { status: number; body: unknown }) => json(route, e.status, e.body)
  const denied = (route: Route) => fail(route, err(403, 'PERMISSION_DENIED', '권한이 없습니다'))
  const blank = (v: unknown) => typeof v !== 'string' || v.trim() === ''
  const stored = new Map<string, { fingerprint: string; status: number; body: unknown }>()
  const lotJson = (l: Lot) => ({
    storage_lot_id: l.storage_lot_id, crop_cycle_id: LOTC, lot_code: l.lot_code, location: l.location, initial_qty: num(l.initial), unit: 'kg', stored_at: l.stored_at,
    balance_qty: num(fake.balance(l.storage_lot_id)), pending_disposal_qty: num(0), created_at: '2027-04-01T00:00:00+00:00', created_by: ME, updated_at: '2027-04-01T00:00:00+00:00',
    cancelled_at: null, cancelled_by: null, cancel_reason: null,
  })
  const saleOut = (s: FSale) => {
    const rows = fake.allocationsOf(s.sales_log_id)
    return { ...s, remaining_sellable_qty: remaining(), allocations: rows.filter((r) => r.qty > 0).map((r) => ({ storage_lot_id: r.storage_lot_id, allocated_qty: r.qty })) }
  }

  /** Validates `allocations` against the stock; `own` = what the sale already holds (edit). Returns the error or null. */
  const checkAllocations = (raw: unknown, sold: number, own: Record<string, number> = {}) => {
    if (!Array.isArray(raw) || raw.length === 0) return err(422, 'UNPROCESSABLE', '이 작형은 저장 로트가 있어 로트 배분이 필요합니다', fe('allocations', 'allocations_required', '로트 배분(allocations)이 필요합니다'))
    const ids = raw.map((r) => String((r as { storage_lot_id?: unknown }).storage_lot_id))
    if (new Set(ids).size !== ids.length) return err(422, 'UNPROCESSABLE', '같은 저장 로트를 두 번 배분할 수 없습니다.', fe('allocations', 'duplicate_lot', '같은 저장 로트를 두 번 배분할 수 없습니다.'))
    const total = q4(raw.reduce((n: number, r) => n + Number((r as { allocated_qty?: unknown }).allocated_qty), 0))
    if (total !== q4(sold)) return err(422, 'UNPROCESSABLE', '배분 합계 불일치', fe('allocations', 'sum_mismatch', `배분 수량 합계(${fmt(total)})가 판매수량(${fmt(sold)})과 같아야 합니다.`))
    for (const r of raw as Array<{ storage_lot_id: string; allocated_qty: number }>) {
      const lot = lots.find((l) => l.storage_lot_id === r.storage_lot_id)
      if (!lot) return err(422, 'UNPROCESSABLE', '이 작형의 저장 로트가 아닙니다', fe('allocations', 'invalid_lot', '이 작형의 유효한 저장 로트가 아닙니다.'))
      const avail = q4(fake.balance(lot.storage_lot_id) + (own[lot.storage_lot_id] ?? 0))
      if (r.allocated_qty > avail) return err(409, 'CONFLICT', '저장 로트 재고 부족', fe('allocations', 'exceeds_lot_balance', `저장 로트 ${lot.lot_code}의 재고 잔량(${fmt(avail)})을 넘는 배분입니다(요청 ${fmt(r.allocated_qty)}).`))
    }
    return null
  }
  const closed = (day: string) => fake.closedMonths.includes(day.slice(0, 7))

  await page.route(/\/api\/v1\/(sales-logs|storage-lots|crop-cycles)/, async (route) => {
    const req = route.request()
    const url = new URL(req.url())
    const path = url.pathname.replace('/api/v1', '')
    const method = req.method()
    const key = `${method} ${path}`
    const write = method !== 'GET'
    const body = (write ? (req.postDataJSON() ?? {}) : {}) as Record<string, unknown>
    const mine =
      path === '/storage-lots' ||
      path === '/sales-logs/allocation-suggestion' ||
      /^\/sales-logs\/[^/]+\/allocations$/.test(path) ||
      (method === 'GET' && path === '/crop-cycles') ||
      (method === 'GET' && path === '/sales-logs' && url.searchParams.get('crop_cycle_id') === LOTC) ||
      (method === 'POST' && path === '/sales-logs' && (body.crop_cycle_id === LOTC || body.allocations !== undefined)) ||
      (write && fake.lotSales.some((s) => path.startsWith(`/sales-logs/${s.sales_log_id}`)))
    if (!mine) return route.fallback()
    fake.calls.push(key)
    if (fake.offline) return route.abort('failed')
    const idem = req.headers()['idempotency-key']
    if (write) {
      ;(fake.bodies[key] ??= []).push(body)
      ;(fake.keys[key] ??= []).push(idem)
      if (fake.writeDelayMs > 0) await new Promise((r) => setTimeout(r, fake.writeDelayMs))
      if (fake.failNext) {
        const f = fake.failNext
        fake.failNext = null
        return fail(route, f)
      }
    }
    const finish = (status: number, payload: unknown) => {
      if (write && status < 400 && idem) stored.set(`${key}|${idem}`, { fingerprint: JSON.stringify(body), status, body: payload })
      if (write && fake.dropResponseNext) {
        fake.dropResponseNext = false
        return route.abort('failed')
      }
      return json(route, status, payload)
    }
    if (write) {
      if (!idem) return fail(route, err(400, 'VALIDATION_FAILED', 'Idempotency-Key 헤더가 필요합니다'))
      const hit = stored.get(`${key}|${idem}`)
      if (hit) {
        if (hit.fingerprint !== JSON.stringify(body)) return fail(route, err(409, 'IDEMPOTENCY_CONFLICT', '같은 키로 다른 내용이 전송되었습니다'))
        return json(route, hit.status, hit.body)
      }
    }

    // ---- reads ----------------------------------------------------------------------------------------------------------
    if (method === 'GET' && path === '/crop-cycles') {
      if (!has('CROP_CYCLE_VIEW')) return denied(route)
      return json(route, 200, { items: [{ crop_cycle_id: C1, status: 'IN_PROGRESS' }, { crop_cycle_id: C2, status: 'IN_PROGRESS' }, { crop_cycle_id: C3, status: 'CLOSED' }, { crop_cycle_id: LOTC, status: 'IN_PROGRESS' }] })
    }
    if (method === 'GET' && path === '/storage-lots') {
      fake.lotReads++
      if (!has('STORAGE_VIEW')) return denied(route)
      if (fake.lotsFail) return fail(route, err(500, 'INTERNAL_ERROR', '서버 오류'))
      const c = url.searchParams.get('crop_cycle_id')
      const items = c === LOTC ? lots.map(lotJson) : []
      return json(route, 200, { items, total: items.length, limit: 100, offset: 0 })
    }
    if (method === 'GET' && path === '/sales-logs/allocation-suggestion') {
      if (!has('SALES_VIEW')) return denied(route)
      if (opts.prep) return fail(route, err(403, 'PERMISSION_DENIED', '준비 계정에서는 조회할 수 없습니다'))
      const c = url.searchParams.get('crop_cycle_id')
      const sq = Number(url.searchParams.get('sold_qty'))
      if (!c) return fail(route, err(400, 'VALIDATION_FAILED', 'crop_cycle_id가 필요합니다', fe('crop_cycle_id', 'required', '작형(crop_cycle_id)을 지정하세요')))
      if (!(sq > 0)) return fail(route, err(400, 'VALIDATION_FAILED', 'sold_qty', fe('sold_qty', 'invalid_value', '판매수량(sold_qty)은 0보다 큰 숫자여야 합니다')))
      fake.suggestions++
      let left = sq
      const items: unknown[] = []
      const order = c === LOTC ? [...lots].sort((a, b) => (a.stored_at < b.stored_at ? -1 : 1)) : []
      for (const l of order) {
        const bal = fake.balance(l.storage_lot_id)
        if (bal <= 0 || left <= 0) continue
        const take = Math.min(bal, left)
        left = q4(left - take)
        items.push({ rank: items.length + 1, storage_lot_id: l.storage_lot_id, lot_code: l.lot_code, location: l.location, stored_at: l.stored_at, balance_qty: num(bal), suggested_qty: num(take) })
      }
      return json(route, 200, { crop_cycle_id: c, requested_qty: num(sq), suggested_total_qty: num(q4(sq - left)), shortage_qty: num(q4(left)), items })
    }
    const mAlloc = /^\/sales-logs\/([^/]+)\/allocations$/.exec(path)
    if (method === 'GET' && mAlloc) {
      if (!has('SALES_VIEW')) return denied(route)
      const rows = allocs.filter((a) => a.sales_log_id === mAlloc[1] && a.qty > 0)
      const items = rows.map((a) => {
        const l = lots.find((x) => x.storage_lot_id === a.storage_lot_id) as Lot
        return {
          allocation_id: a.allocation_id, sales_log_id: a.sales_log_id, storage_lot_id: a.storage_lot_id, allocated_qty: num(a.qty), created_at: '2027-05-02T01:00:00+00:00',
          lot_code: l.lot_code, location: l.location, unit: 'kg', stored_at: l.stored_at, initial_qty: num(l.initial), balance_qty: num(fake.balance(l.storage_lot_id)), lot_cancelled: false,
        }
      })
      return json(route, 200, { sales_log_id: mAlloc[1], items, total: items.length, limit: 100, offset: 0, total_allocated_qty: num(q4(items.reduce((n, i) => n + Number(i.allocated_qty), 0))) })
    }
    if (method === 'GET' && path === '/sales-logs') {
      if (!has('SALES_VIEW')) return denied(route)
      const all = url.searchParams.get('include_cancelled') === 'true'
      const limit = Number(url.searchParams.get('limit') ?? 100)
      const offset = Number(url.searchParams.get('offset') ?? 0)
      const rows = fake.lotSales.filter((s) => all || s.approval_status !== 'CANCELLED').sort((a, b) => (a.sold_at < b.sold_at ? -1 : a.sold_at > b.sold_at ? 1 : a.sales_log_id.localeCompare(b.sales_log_id)))
      return json(route, 200, { items: rows.slice(offset, offset + limit), total: rows.length, limit, offset, remaining_sellable_qty: remaining() })
    }

    // ---- writes ---------------------------------------------------------------------------------------------------------
    if (method === 'POST' && path === '/sales-logs') {
      if (!has('SALES_CREATE')) return denied(route)
      if (opts.prep) return fail(route, err(403, 'PERMISSION_DENIED', '준비 계정에서는 판매를 등록할 수 없습니다. 정식 계정으로 전환해 주세요.'))
      const day = String(body.sold_at ?? TODAY)
      if (closed(day)) return fail(route, err(409, 'CLOSED_PERIOD', '마감된 기간입니다'))
      if (body.crop_cycle_id !== LOTC) return fail(route, err(422, 'UNPROCESSABLE', '이 작형에는 저장 로트가 없습니다', fe('allocations', 'no_lots', '이 작형에는 저장 로트가 없어 배분을 보낼 수 없습니다.')))
      if (blank(body.buyer_name)) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', fe('buyer_name', 'required', '구매처는 필수 입력입니다')))
      if (typeof body.sold_qty !== 'number' || body.sold_qty <= 0) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', fe('sold_qty', 'invalid', '판매수량은 0보다 커야 합니다')))
      if (typeof body.unit_price_amount !== 'number' || body.unit_price_amount <= 0) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', fe('unit_price_amount', 'invalid', '단가를 확인해 주세요')))
      const bad = checkAllocations(body.allocations, body.sold_qty)
      if (bad) return fail(route, bad)
      const s = lotSale(`91000000-0000-4000-8000-${String(++seq).padStart(12, '0')}`, {
        sold_qty: body.sold_qty, unit_price_amount: body.unit_price_amount, buyer_name: String(body.buyer_name).trim(), sales_channel: String(body.sales_channel ?? 'DIRECT'), sold_at: day, approval_status: 'PENDING',
      })
      s.created_at = stamp()
      s.updated_at = stamp()
      fake.lotSales.push(s)
      for (const r of body.allocations as Array<{ storage_lot_id: string; allocated_qty: number }>) allocs.push({ allocation_id: `c0000000-0000-4000-8000-${String(++seq).padStart(12, '0')}`, sales_log_id: s.sales_log_id, storage_lot_id: r.storage_lot_id, qty: r.allocated_qty })
      return finish(201, saleOut(s))
    }
    const mRow = /^\/sales-logs\/([^/]+)(\/cancel)?$/.exec(path)
    if (write && mRow) {
      const s = fake.lotSales.find((x) => x.sales_log_id === mRow[1])
      if (!s) return fail(route, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다'))
      if (!has('SALES_CREATE')) return denied(route)
      if (opts.prep) return fail(route, err(403, 'PERMISSION_DENIED', '준비 계정에서는 판매를 처리할 수 없습니다. 정식 계정으로 전환해 주세요.'))
      if (closed(s.sold_at)) return fail(route, err(409, 'CLOSED_PERIOD', '마감된 기간입니다'))
      if (mRow[2]) {
        if (blank(body.reason)) return fail(route, err(400, 'VALIDATION_FAILED', '사유를 입력해 주세요', fe('reason', 'required', '취소 사유는 필수입니다')))
        if (s.approval_status === 'CANCELLED') return fail(route, err(409, 'INVALID_STATE_TRANSITION', '이미 취소된 판매입니다'))
        s.approval_status = 'CANCELLED'
        s.updated_at = stamp()
        return finish(200, saleOut(s))
      }
      if (method !== 'PATCH') return fail(route, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다'))
      if (blank(body.reason)) return fail(route, err(400, 'VALIDATION_FAILED', '사유를 입력해 주세요', fe('reason', 'required', '정정 사유는 필수입니다')))
      if (typeof body.expected_updated_at !== 'string') return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', fe('expected_updated_at', 'required', '수정 기준 시각이 필요합니다')))
      if (s.approval_status !== 'PENDING') return fail(route, err(409, 'INVALID_STATE_TRANSITION', '대기 상태의 판매만 수정할 수 있습니다'))
      if (body.expected_updated_at !== s.updated_at) return fail(route, err(409, 'CONCURRENT_UPDATE', '다른 곳에서 먼저 수정되었습니다'))
      const sold = typeof body.sold_qty === 'number' ? body.sold_qty : s.sold_qty
      const own: Record<string, number> = {}
      for (const a of allocs.filter((x) => x.sales_log_id === s.sales_log_id)) own[a.storage_lot_id] = a.qty
      const bad = checkAllocations(body.allocations, sold, own)
      if (bad) return fail(route, bad)
      for (const a of allocs.filter((x) => x.sales_log_id === s.sales_log_id)) a.qty = 0 // lots left out go to 0, the row stays (history)
      for (const r of body.allocations as Array<{ storage_lot_id: string; allocated_qty: number }>) {
        const row = allocs.find((x) => x.sales_log_id === s.sales_log_id && x.storage_lot_id === r.storage_lot_id)
        if (row) row.qty = r.allocated_qty
        else allocs.push({ allocation_id: `c0000000-0000-4000-8000-${String(++seq).padStart(12, '0')}`, sales_log_id: s.sales_log_id, storage_lot_id: r.storage_lot_id, qty: r.allocated_qty })
      }
      s.sold_qty = sold
      if (typeof body.unit_price_amount === 'number') s.unit_price_amount = body.unit_price_amount
      if (typeof body.buyer_name === 'string') s.buyer_name = body.buyer_name
      if (typeof body.sales_channel === 'string') s.sales_channel = body.sales_channel
      s.sales_amount = money(s.sold_qty * s.unit_price_amount)
      s.updated_at = stamp()
      return finish(200, saleOut(s))
    }
    return route.fallback()
  })
  return fake
}
