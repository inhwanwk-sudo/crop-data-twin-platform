// Network-boundary fake of the storage API for the MOCK-mode E2E of WO-425 (SCR-STORE-01, SCR-STORE-02, SCR-STORE-03 PC; SCR-STORE-M-01 mobile; FR-STORE-01, 02, 03, 04).
// It follows API spec Extended v1.10 section 5 and the REAL backend behaviour recorded in RESULT-WO-407 and RESULT-WO-408 (self-reported, qa-reviewed in QA-WO-416):
//  - Stock is the SUM of the events (never a stored column); a DISPOSAL counts only when APPROVED; the pending disposal quantity is a separate figure of the lot.
//  - POST /storage-lots (JSON), PATCH (lot_code/location + reason; initial_qty = 400), POST .../cancel {reason} (409 when an event other than INBOUND exists),
//    POST .../transactions (INBOUND/LOSS/ADJUSTMENT, reason required), POST .../transfers (two rows, other lot of the SAME cycle: else 422), balance below zero = 409 with
//    field_errors[insufficient_stock] and the missing quantity in the message, entry limit = 409 with field_errors[exceeds_entry_limit].
//  - POST /storage-lots/{id}/disposals is multipart (txn_qty, txn_date, reason, channel, evidence_photos 1..5) and stores a PENDING DISPOSAL; the balance does not move.
//  - POST /inventory-txns/{id}/approve | reject are IdempotentRoute (Idempotency-Key required, replay = the first answer, same key + other body = 409 IDEMPOTENCY_CONFLICT,
//    4xx answers are not stored), requester != approver (403), PENDING only (409), closed month first (409 CLOSED_PERIOD), preparation account (403), shortage 409.
//  - GET /approvals/pending: type STORAGE_DISPOSAL items {type, target_id (= inventory_txn_id), title, crop_cycle_id, requested_at, requested_by}; the server leaves the caller's OWN
//    requests out (ADR-0056); an item carries no lot id, quantity, reason or photo (the screen reads them from the lot's transactions).
//  - A FIELD_WORKER never gets a money key (storage_loss_amount, unit_cost_per_kg) in a response, sends none (a sent one is 403), lists only assigned cycles (C1) and corrects /
//    adjusts / cancels only the lots they created.
// MOCK: nothing here is the real backend; the real-backend run is storage/real/*.real.ts.
import type { Page, Route } from '@playwright/test'
import { installFakeBackend, type FakeMembership, type RoleCode } from '../../menu/support/fakeBackend'
import { SEED_PERMISSIONS } from '../../menu/support/seedPermissions'

export type { RoleCode }

export const C1 = '2027-A01-RICE-KOS-TG-0001'
export const C2 = '2027-A02-GARL-SEO-TG-0001'
export const ME = '00000000-0000-4000-8000-0000000000f1' // the logged-in user of every fake (see menu/support/fakeBackend.ts)
export const OTHER = '00000000-0000-4000-8000-0000000000a2'
export const TODAY = '2027-10-20'
export const FARM = 'farm-1'

export const LOT_A = '70000000-0000-4000-8000-00000000000a' // C1 LOT-A, by OTHER: every event type, balance 730, pending 100 (+ a REJECTED one)
export const LOT_B = '70000000-0000-4000-8000-00000000000b' // C1 LOT-B, by OTHER: balance 520 (500 in + 20 transferred from LOT-A), pending 600 (more than the balance)
export const LOT_MINE = '70000000-0000-4000-8000-00000000000c' // C1 LOT-MINE, by ME: balance 200, an own pending disposal of 10
export const LOT_ZERO = '70000000-0000-4000-8000-00000000000d' // C1 LOT-ZERO, by OTHER: balance 0 (not selectable for a disposal)
export const LOT_C2 = '70000000-0000-4000-8000-00000000000e' // C2 LOT-C2, by OTHER: balance 400
export const LOT_CLOSED = '70000000-0000-4000-8000-00000000000f' // C1 LOT-OLD in the closed month 2027-06, by OTHER

export const SALE_1 = '80000000-0000-4000-8000-000000000001'

// pending disposals
export const P_OTHER = '71000000-0000-4000-8000-000000000001' // LOT-A 100 kg by OTHER, 2 MOBILE photos, balance covers it
export const P_SHORT = '71000000-0000-4000-8000-000000000002' // LOT-B 600 kg by OTHER, more than the balance 520
export const P_OWN = '71000000-0000-4000-8000-000000000003' // LOT-MINE 10 kg by ME (the server leaves it out of the pending list)
export const P_FULL = '71000000-0000-4000-8000-000000000004' // LOT-A 5 kg by OTHER, 5 photos (3 PC): nothing more can be added
export const P_PC3 = '71000000-0000-4000-8000-000000000005' // LOT-A 7 kg by OTHER, 3 PC photos: the PC channel is full, the total is not
export const P_CLOSED = '71000000-0000-4000-8000-000000000006' // LOT-OLD 3 kg by OTHER in the closed month

const TXN_TYPES = ['INBOUND', 'OUTBOUND', 'LOSS', 'DISPOSAL', 'TRANSFER', 'ADJUSTMENT'] as const
export type TxnType = (typeof TXN_TYPES)[number]
export type Approval = 'PENDING' | 'APPROVED' | 'REJECTED' | null

export interface FLot {
  storage_lot_id: string
  crop_cycle_id: string
  lot_code: string
  location: string | null
  initial_qty: number
  unit: string
  stored_at: string
  created_at: string
  created_by: string
  updated_at: string
  cancelled_at: string | null
  cancel_reason: string | null
}
export interface FTxn {
  inventory_txn_id: string
  storage_lot_id: string
  txn_type: TxnType
  txn_qty: number
  txn_date: string
  reason: string | null
  approval_status: Approval
  approved_by: string | null
  counterpart_storage_lot_id: string | null
  related_sales_log_id: string | null
  created_at: string
  created_by: string
  /** Fixed order of creation (ISO text with a running second counter), the list is ordered by it. */
}
export interface FPhoto {
  file_id: string
  inventory_txn_id: string
  upload_channel: 'MOBILE' | 'PC'
  created_at: string
  created_by: string
}

let seq = 0
const stamp = () => `2027-10-01T01:${String(Math.floor(++seq / 60) % 60).padStart(2, '0')}:${String(seq % 60).padStart(2, '0')}+00:00`
const lot = (p: Partial<FLot> & Pick<FLot, 'storage_lot_id' | 'crop_cycle_id' | 'lot_code' | 'initial_qty' | 'created_by'>): FLot => ({
  location: '창고 A',
  unit: 'kg',
  stored_at: '2027-09-01',
  created_at: stamp(),
  updated_at: '2027-10-01T01:00:00+00:00',
  cancelled_at: null,
  cancel_reason: null,
  ...p,
})
let txnSeq = 0
const txn = (p: Partial<FTxn> & Pick<FTxn, 'storage_lot_id' | 'txn_type' | 'txn_qty' | 'created_by'> & { id?: string }): FTxn => {
  const { id, ...rest } = p
  return {
    inventory_txn_id: id ?? `72000000-0000-4000-8000-${String(++txnSeq).padStart(12, '0')}`,
    txn_date: '2027-09-01',
    reason: null,
    approval_status: null,
    approved_by: null,
    counterpart_storage_lot_id: null,
    related_sales_log_id: null,
    created_at: stamp(),
    ...rest,
  }
}
let photoSeq = 0
const photo = (txnId: string, ch: 'MOBILE' | 'PC', by: string): FPhoto => ({
  file_id: `a1000000-0000-4000-8000-${String(++photoSeq).padStart(12, '0')}`,
  inventory_txn_id: txnId,
  upload_channel: ch,
  created_at: '2027-10-01T01:00:00+00:00',
  created_by: by,
})

export function seedWorld(): { lots: FLot[]; txns: FTxn[]; photos: FPhoto[] } {
  const lots = [
    lot({ storage_lot_id: LOT_A, crop_cycle_id: C1, lot_code: 'LOT-A', location: '창고 A', initial_qty: 1000, created_by: OTHER, stored_at: '2027-09-01' }),
    lot({ storage_lot_id: LOT_B, crop_cycle_id: C1, lot_code: 'LOT-B', location: '창고 B', initial_qty: 500, created_by: OTHER, stored_at: '2027-09-05' }),
    lot({ storage_lot_id: LOT_MINE, crop_cycle_id: C1, lot_code: 'LOT-MINE', location: '창고 C', initial_qty: 200, created_by: ME, stored_at: '2027-10-10' }),
    lot({ storage_lot_id: LOT_ZERO, crop_cycle_id: C1, lot_code: 'LOT-ZERO', location: '창고 D', initial_qty: 100, created_by: OTHER, stored_at: '2027-09-10' }),
    lot({ storage_lot_id: LOT_C2, crop_cycle_id: C2, lot_code: 'LOT-C2', location: '창고 E', initial_qty: 400, created_by: OTHER, stored_at: '2027-09-12' }),
    lot({ storage_lot_id: LOT_CLOSED, crop_cycle_id: C1, lot_code: 'LOT-OLD', location: '창고 F', initial_qty: 50, created_by: OTHER, stored_at: '2027-06-10' }),
  ]
  const txns = [
    // LOT-A: 1000 in, -200 out (sale), -50 loss, -30 approved disposal, -20 transfer to LOT-B, +10 adjustment = 710; pending 100 + 5 + 7, rejected 3
    txn({ storage_lot_id: LOT_A, txn_type: 'INBOUND', txn_qty: 1000, created_by: OTHER, txn_date: '2027-09-01' }),
    txn({ storage_lot_id: LOT_A, txn_type: 'OUTBOUND', txn_qty: 200, created_by: OTHER, txn_date: '2027-09-20', related_sales_log_id: SALE_1, reason: '판매 배분' }),
    txn({ storage_lot_id: LOT_A, txn_type: 'LOSS', txn_qty: 50, created_by: OTHER, txn_date: '2027-09-25', reason: '건조 감모' }),
    txn({ storage_lot_id: LOT_A, txn_type: 'DISPOSAL', txn_qty: 30, created_by: OTHER, txn_date: '2027-09-28', reason: '곰팡이', approval_status: 'APPROVED', approved_by: ME, id: '71000000-0000-4000-8000-0000000000a1' }),
    txn({ storage_lot_id: LOT_A, txn_type: 'TRANSFER', txn_qty: -20, created_by: OTHER, txn_date: '2027-09-29', reason: '창고 정리', counterpart_storage_lot_id: LOT_B }),
    txn({ storage_lot_id: LOT_A, txn_type: 'ADJUSTMENT', txn_qty: 10, created_by: OTHER, txn_date: '2027-09-30', reason: '실사 정정' }),
    txn({ storage_lot_id: LOT_A, txn_type: 'DISPOSAL', txn_qty: 100, created_by: OTHER, txn_date: '2027-10-19', reason: '병해로 폐기', approval_status: 'PENDING', id: P_OTHER }),
    txn({ storage_lot_id: LOT_A, txn_type: 'DISPOSAL', txn_qty: 5, created_by: OTHER, txn_date: '2027-10-18', reason: '쥐 피해', approval_status: 'PENDING', id: P_FULL }),
    txn({ storage_lot_id: LOT_A, txn_type: 'DISPOSAL', txn_qty: 7, created_by: OTHER, txn_date: '2027-10-17', reason: '습기 피해', approval_status: 'PENDING', id: P_PC3 }),
    txn({ storage_lot_id: LOT_A, txn_type: 'DISPOSAL', txn_qty: 3, created_by: OTHER, txn_date: '2027-10-01', reason: '오염', approval_status: 'REJECTED', approved_by: ME, id: '71000000-0000-4000-8000-0000000000a2' }),
    // LOT-B: 500 in, +20 from LOT-A = 520; pending 600
    txn({ storage_lot_id: LOT_B, txn_type: 'INBOUND', txn_qty: 500, created_by: OTHER, txn_date: '2027-09-05' }),
    txn({ storage_lot_id: LOT_B, txn_type: 'TRANSFER', txn_qty: 20, created_by: OTHER, txn_date: '2027-09-29', reason: '창고 정리', counterpart_storage_lot_id: LOT_A }),
    txn({ storage_lot_id: LOT_B, txn_type: 'DISPOSAL', txn_qty: 600, created_by: OTHER, txn_date: '2027-10-19', reason: '수분 과다', approval_status: 'PENDING', id: P_SHORT }),
    // LOT-MINE: 200 in; own pending 10
    txn({ storage_lot_id: LOT_MINE, txn_type: 'INBOUND', txn_qty: 200, created_by: ME, txn_date: '2027-10-10' }),
    txn({ storage_lot_id: LOT_MINE, txn_type: 'DISPOSAL', txn_qty: 10, created_by: ME, txn_date: '2027-10-19', reason: '내가 요청한 폐기', approval_status: 'PENDING', id: P_OWN }),
    // LOT-ZERO: 100 in, 100 loss = 0
    txn({ storage_lot_id: LOT_ZERO, txn_type: 'INBOUND', txn_qty: 100, created_by: OTHER, txn_date: '2027-09-10' }),
    txn({ storage_lot_id: LOT_ZERO, txn_type: 'LOSS', txn_qty: 100, created_by: OTHER, txn_date: '2027-09-15', reason: '전량 감모' }),
    // C2
    txn({ storage_lot_id: LOT_C2, txn_type: 'INBOUND', txn_qty: 400, created_by: OTHER, txn_date: '2027-09-12' }),
    // closed month
    txn({ storage_lot_id: LOT_CLOSED, txn_type: 'INBOUND', txn_qty: 50, created_by: OTHER, txn_date: '2027-06-10' }),
    txn({ storage_lot_id: LOT_CLOSED, txn_type: 'DISPOSAL', txn_qty: 3, created_by: OTHER, txn_date: '2027-06-12', reason: '오래된 폐기', approval_status: 'PENDING', id: P_CLOSED }),
  ]
  const photos = [
    photo(P_OTHER, 'MOBILE', OTHER),
    photo(P_OTHER, 'MOBILE', OTHER),
    photo('71000000-0000-4000-8000-0000000000a1', 'MOBILE', OTHER),
    photo(P_SHORT, 'MOBILE', OTHER),
    photo(P_OWN, 'MOBILE', ME),
    ...Array.from({ length: 2 }, () => photo(P_FULL, 'MOBILE', OTHER)),
    ...Array.from({ length: 3 }, () => photo(P_FULL, 'PC', OTHER)),
    ...Array.from({ length: 3 }, () => photo(P_PC3, 'PC', OTHER)),
    photo(P_CLOSED, 'MOBILE', OTHER),
  ]
  return { lots, txns, photos }
}

export interface WriteRecord {
  key: string
  /** JSON body or the text fields of a multipart body. */
  body: Record<string, unknown>
  /** File parts of a multipart body, with the part name. */
  files: Array<{ name: string; filename: string; bytes: number }>
  headers: Record<string, string>
}

export interface FakeOptions {
  role: RoleCode
  permissions?: string[]
  memberships?: FakeMembership[]
  /** Account type of /auth/me (FARM_STARTUP_PREP = preparation account). */
  businessType?: string
}
export interface FakeStorage {
  lots: FLot[]
  txns: FTxn[]
  photos: FPhoto[]
  /** `METHOD /path` of every storage-related request. */
  calls: string[]
  /** Every request URL (path + query). */
  urls: string[]
  writes: WriteRecord[]
  /** Every response body (as text) the fake sent for the storage endpoints: what a role can see on the wire. */
  responses: string[]
  failNext: { status: number; body: unknown } | null
  /** true = the storage API fails like a dead network until set back to false. */
  offline: boolean
  /** The next write is processed by the server but its answer never arrives (lost response). */
  loseNextWriteResponse: boolean
  /** Months (YYYY-MM) that are closed. */
  closedMonths: string[]
  /** Milliseconds the server takes to answer an approve / reject (to hold a double click inside the request). */
  decideDelayMs: number
  /** A misbehaving server that sends money keys to a FIELD_WORKER anyway (proves the screen never shows them). */
  leakMoney: boolean
  /** A server that lists the caller's own pending disposals too (the real one never does; proves the screen disables them anyway). */
  listOwnPending: boolean
  /** Idempotency-Key -> stored answer of that call (approve / reject / photo). */
  keyed: Map<string, { fp: string; status: number; body: unknown }>
  /** Marketable quantity per cycle (the entry limit is this minus what the live lots took in). */
  marketable: Record<string, number>
  /** Balance of a lot = sum of its events (what the real server computes). */
  balanceOf: (lotId: string) => number
}

export const err = (status: number, code: string, message: string, fields: Array<{ field: string; code: string; message: string }> = []) => ({
  status,
  body: { error_code: code, message, field_errors: fields, correlation_id: 'fake-' + code.toLowerCase() },
})
const fe = (field: string, code: string, message: string) => ({ field, code, message })

declare const Buffer: { from(data: string, encoding: string): any } // eslint-disable-line @typescript-eslint/no-explicit-any

/** Minimal multipart reader over the latin1 text of the body: text fields and file parts (name, filename, size in bytes). */
export function parseMultipart(raw: string, contentType: string): { fields: Record<string, string>; files: WriteRecord['files'] } {
  const out = { fields: {} as Record<string, string>, files: [] as WriteRecord['files'] }
  const m = /boundary=(?:"([^"]+)"|([^;]+))/.exec(contentType)
  if (!raw || !m) return out
  const boundary = `--${m[1] ?? m[2]}`
  for (const part of raw.split(boundary).slice(1)) {
    if (part.startsWith('--')) break
    const split = part.indexOf('\r\n\r\n')
    if (split < 0) continue
    const head = part.slice(0, split)
    const body = part.slice(split + 4, part.length - 2)
    const name = /name="([^"]*)"/.exec(head)?.[1] ?? ''
    const filename = /filename="([^"]*)"/.exec(head)?.[1]
    if (filename !== undefined) out.files.push({ name, filename, bytes: body.length })
    else out.fields[name] = decodeURIComponent(escape(body))
  }
  return out
}

export const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==', 'base64')

const signed = (t: FTxn): number => {
  switch (t.txn_type) {
    case 'INBOUND':
    case 'ADJUSTMENT':
    case 'TRANSFER':
      return t.txn_qty
    case 'OUTBOUND':
    case 'LOSS':
      return -t.txn_qty
    case 'DISPOSAL':
      return t.approval_status === 'APPROVED' ? -t.txn_qty : 0
  }
}

export async function installFakeStorage(page: Page, opts: FakeOptions): Promise<FakeStorage> {
  await installFakeBackend(page, { role: opts.role, memberships: opts.memberships, businessType: opts.businessType })
  const perms = new Set(opts.permissions ?? SEED_PERMISSIONS[opts.role] ?? [])
  if (opts.permissions) {
    await page.route('**/api/v1/auth/me', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          user: { app_user_id: ME, user_id: 'farmer01', display_name: '김농부', status: 'ACTIVE', primary_role_code: opts.role },
          global_permissions: [],
          memberships: [{ farm_business_id: FARM, farm_name: '무안 영농조합 1농장', business_type: opts.businessType ?? 'INDIVIDUAL_FARMER', role_code: opts.role, data_scope: opts.role === 'FIELD_WORKER' ? 'ASSIGNED_FIELDS' : 'ALL_FARM', permissions: opts.permissions }],
        }),
      })
    })
  }
  const has = (c: string) => perms.has(c)
  const worker = opts.role === 'FIELD_WORKER'
  const prep = opts.businessType === 'FARM_STARTUP_PREP'
  const seed = seedWorld()
  const fake: FakeStorage = {
    lots: seed.lots,
    txns: seed.txns,
    photos: seed.photos,
    calls: [],
    urls: [],
    writes: [],
    responses: [],
    failNext: null,
    offline: false,
    loseNextWriteResponse: false,
    closedMonths: ['2027-06'],
    decideDelayMs: 0,
    leakMoney: false,
    listOwnPending: false,
    keyed: new Map(),
    marketable: { [C1]: 5000, [C2]: 1000 },
    balanceOf: (id) => fake.txns.filter((t) => t.storage_lot_id === id).reduce((a, t) => a + signed(t), 0),
  }
  const lotById = (id: string) => fake.lots.find((l) => l.storage_lot_id === id)
  const pendingOf = (id: string) => fake.txns.filter((t) => t.storage_lot_id === id && t.txn_type === 'DISPOSAL' && t.approval_status === 'PENDING').reduce((a, t) => a + t.txn_qty, 0)
  const live = (l: FLot) => l.cancelled_at === null
  const assigned = (cycle: string) => !worker || cycle === C1
  const json = (route: Route, status: number, body: unknown) => {
    fake.responses.push(JSON.stringify(body))
    return route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
  }
  const fail = (route: Route, e: { status: number; body: unknown }) => json(route, e.status, e.body)
  const denied = (route: Route) => fail(route, err(403, 'PERMISSION_DENIED', '접근 권한이 없습니다'))
  const closedErr = () => err(409, 'CLOSED_PERIOD', '마감된 월의 기록입니다. 마감 해제(재오픈) 요청이 필요합니다.')
  const isClosed = (d: string) => fake.closedMonths.includes(d.slice(0, 7))
  const fmt = (n: number) => String(Number(n.toFixed(3)))
  const shortage = (balance: number, wanted: number) => {
    const msg = `재고 잔량이 부족합니다. 현재 잔량 ${fmt(balance)}, 요청 ${fmt(wanted)}, 부족 수량 ${fmt(wanted - balance)}`
    return err(409, 'CONFLICT', msg, [fe('txn_qty', 'insufficient_stock', msg)])
  }
  const nums = (v: unknown): number | null => {
    if (typeof v === 'number') return Number.isFinite(v) ? v : null
    if (typeof v === 'string' && v.trim() !== '' && Number.isFinite(Number(v))) return Number(v)
    return null
  }
  const isDate = (v: unknown): v is string => typeof v === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(v)
  const hideMoney = <T extends Record<string, unknown>>(o: T): Record<string, unknown> => {
    if (!worker || fake.leakMoney) return o
    const { storage_loss_amount: _a, unit_cost_per_kg: _b, ...rest } = o
    return rest
  }
  const presentLot = (l: FLot) => ({
    storage_lot_id: l.storage_lot_id,
    crop_cycle_id: l.crop_cycle_id,
    lot_code: l.lot_code,
    location: l.location,
    initial_qty: l.initial_qty,
    unit: l.unit,
    stored_at: l.stored_at,
    balance_qty: live(l) ? fake.balanceOf(l.storage_lot_id) : 0,
    pending_disposal_qty: pendingOf(l.storage_lot_id),
    created_at: l.created_at,
    created_by: l.created_by,
    updated_at: l.updated_at,
    cancelled_at: l.cancelled_at,
    cancelled_by: l.cancelled_at ? ME : null,
    cancel_reason: l.cancel_reason,
  })
  const photosOf = (id: string) => fake.photos.filter((p) => p.inventory_txn_id === id).map((p) => ({ file_id: p.file_id, upload_channel: p.upload_channel, created_at: p.created_at, created_by: p.created_by }))
  const presentTxn = (t: FTxn) => {
    const { ...rest } = t
    return t.txn_type === 'DISPOSAL' ? { ...rest, evidence_photos: photosOf(t.inventory_txn_id) } : rest
  }
  const roomOf = (cycle: string) => (fake.marketable[cycle] ?? 0) - fake.lots.filter((l) => l.crop_cycle_id === cycle && live(l)).reduce((a, l) => a + fake.txns.filter((t) => t.storage_lot_id === l.storage_lot_id && t.txn_type === 'INBOUND').reduce((s, t) => s + t.txn_qty, 0), 0)
  const entryErr = (room: number, qty: number) => {
    const msg = `입고 한도를 넘습니다. 남은 입고 가능 수량 ${fmt(Math.max(room, 0))}, 요청 ${fmt(qty)} (ADR-0055).`
    return err(409, 'CONFLICT', msg, [fe('initial_qty', 'exceeds_entry_limit', msg)])
  }
  const lossOf = (cycle: string) => {
    const lots = fake.lots.filter((l) => l.crop_cycle_id === cycle && live(l))
    const ts = fake.txns.filter((t) => lots.some((l) => l.storage_lot_id === t.storage_lot_id))
    const loss = ts.filter((t) => t.txn_type === 'LOSS').reduce((a, t) => a + t.txn_qty, 0)
    const disposal = ts.filter((t) => t.txn_type === 'DISPOSAL' && t.approval_status === 'APPROVED').reduce((a, t) => a + t.txn_qty, 0)
    const pending = ts.filter((t) => t.txn_type === 'DISPOSAL' && t.approval_status === 'PENDING').reduce((a, t) => a + t.txn_qty, 0)
    const marketable = fake.marketable[cycle] ?? 0
    const totalCost = cycle === C1 ? 4_300_000 : 1_000_000
    const unit = marketable > 0 ? (totalCost / marketable).toFixed(2) : null
    const amount = marketable > 0 ? (((loss + disposal) * totalCost) / marketable).toFixed(2) : null
    // the real backend sends Decimal as JSON text
    return hideMoney({
      crop_cycle_id: cycle,
      storage_loss_qty: String(loss + disposal),
      loss_qty_by_type: { LOSS: String(loss), DISPOSAL: String(disposal) },
      pending_disposal_qty: String(pending),
      marketable_qty_total: String(marketable),
      lot_count: lots.length,
      unit_cost_per_kg: unit,
      storage_loss_amount: amount,
    })
  }
  const photoCounts = (id: string) => {
    const live = fake.photos.filter((p) => p.inventory_txn_id === id)
    return { total: live.length, pc: live.filter((p) => p.upload_channel === 'PC').length }
  }
  const autoCode = (date: string) => `LOT-${date.replaceAll('-', '')}-${String(fake.lots.filter((l) => l.stored_at === date).length + 1).padStart(3, '0')}`
  const body400 = (errors: Array<{ field: string; code: string; message: string }>) => err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', errors)
  let idSeq = 100

  await page.route(/\/api\/v1\/(crop-cycles|storage-lots|inventory-txns|approvals|files)/, async (route) => {
    const req = route.request()
    const url = new URL(req.url())
    const path = url.pathname.replace('/api/v1', '')
    const key = `${req.method()} ${path}`
    fake.calls.push(key)
    fake.urls.push(url.pathname + url.search)
    const write = req.method() !== 'GET'
    const ct = req.headers()['content-type'] ?? ''
    let body: Record<string, unknown> = {}
    let files: WriteRecord['files'] = []
    if (write && ct.startsWith('multipart/form-data')) {
      const mp = parseMultipart(req.postDataBuffer()?.toString('latin1') ?? '', ct)
      body = mp.fields
      files = mp.files
    } else if (write) {
      body = (req.postDataJSON() ?? {}) as Record<string, unknown>
    }
    if (write) fake.writes.push({ key, body, files, headers: req.headers() })
    const storagePath = path.startsWith('/storage-lots') || path.startsWith('/inventory-txns') || path.includes('/storage-loss') || path.startsWith('/approvals')
    if (fake.offline && storagePath) return route.abort('internetdisconnected')
    if (write && fake.failNext) {
      const f = fake.failNext
      fake.failNext = null
      return fail(route, f)
    }
    // A write whose answer is lost: the server DID process it (the handler below runs), only the answer never arrives.
    const loseAnswer = write && fake.loseNextWriteResponse
    const answer = async (status: number, payload: unknown) => {
      if (loseAnswer) {
        fake.loseNextWriteResponse = false
        return route.abort('connectionreset')
      }
      return json(route, status, payload)
    }
    let m: RegExpExecArray | null

    if (path === '/crop-cycles') {
      return json(route, 200, {
        items: [
          { crop_cycle_id: C1, field_id: 'f1', status: 'IN_PROGRESS' },
          { crop_cycle_id: C2, field_id: 'f2', status: 'IN_PROGRESS' },
        ].filter((c) => assigned(c.crop_cycle_id)),
      })
    }
    if ((m = /^\/files\/([^/]+)$/.exec(path))) {
      if (!has('STORAGE_VIEW')) return denied(route)
      return route.fulfill({ status: 200, contentType: 'image/png', body: PNG })
    }
    if ((m = /^\/crop-cycles\/([^/]+)\/storage-loss$/.exec(path))) {
      if (!has('STORAGE_VIEW') || !assigned(m[1])) return denied(route)
      return json(route, 200, lossOf(m[1]))
    }
    if (path === '/approvals/pending') {
      if (url.searchParams.get('type') && !/STORAGE/.test(url.searchParams.get('type') ?? '')) return json(route, 200, { items: [], total: 0, limit: 100, offset: 0 })
      if (!has('STORAGE_APPROVE')) return json(route, 200, { items: [], total: 0, limit: 100, offset: 0 })
      const items = fake.txns
        .filter((t) => t.txn_type === 'DISPOSAL' && t.approval_status === 'PENDING')
        .filter((t) => (lotById(t.storage_lot_id) ? live(lotById(t.storage_lot_id)!) : false))
        .filter((t) => fake.listOwnPending || t.created_by !== ME)
        .map((t) => {
          const l = lotById(t.storage_lot_id)!
          return { type: 'STORAGE_DISPOSAL', target_id: t.inventory_txn_id, title: `재고 폐기 승인 대기 - ${l.lot_code} ${fmt(t.txn_qty)}kg`, crop_cycle_id: l.crop_cycle_id, requested_at: t.created_at, requested_by: t.created_by }
        })
      return json(route, 200, { items, total: items.length, limit: 100, offset: 0 })
    }

    // ---- storage lots ---------------------------------------------------------------------------------------------
    if (path === '/storage-lots' && req.method() === 'GET') {
      if (!has('STORAGE_VIEW')) return denied(route)
      const cycle = url.searchParams.get('crop_cycle_id')
      if (cycle && !assigned(cycle)) return denied(route)
      const rows = fake.lots.filter((l) => live(l) && assigned(l.crop_cycle_id) && (!cycle || l.crop_cycle_id === cycle))
      rows.sort((a, b) => b.stored_at.localeCompare(a.stored_at))
      return json(route, 200, { items: rows.map(presentLot), total: rows.length, limit: 100, offset: 0 })
    }
    if (path === '/storage-lots' && req.method() === 'POST') {
      if (!has('STORAGE_CREATE')) return denied(route)
      const b = body as Record<string, unknown>
      if (!b.crop_cycle_id) return fail(route, body400([fe('crop_cycle_id', 'required', '작형(crop_cycle_id)은(는) 필수입니다')]))
      const cycle = String(b.crop_cycle_id)
      if (!assigned(cycle)) return denied(route)
      if (worker && ('storage_loss_amount' in b || 'unit_cost_per_kg' in b)) return fail(route, err(403, 'PERMISSION_DENIED', '현장 작업자는 금액을 입력할 수 없습니다.', [fe('storage_loss_amount', 'money_not_allowed', '금액 입력 권한이 없습니다')]))
      const qty = nums(b.initial_qty)
      if (b.initial_qty === undefined || b.initial_qty === null || b.initial_qty === '') return fail(route, body400([fe('initial_qty', 'required', '입고 수량(initial_qty)은(는) 필수입니다')]))
      if (qty === null) return fail(route, body400([fe('initial_qty', 'invalid_number', 'initial_qty 은(는) 숫자여야 합니다')]))
      if (qty <= 0) return fail(route, body400([fe('initial_qty', 'out_of_range', 'initial_qty 은(는) 0보다 큰 수여야 합니다')]))
      if (b.stored_at !== undefined && !isDate(b.stored_at)) return fail(route, body400([fe('stored_at', 'invalid_date', 'stored_at 은(는) YYYY-MM-DD 날짜여야 합니다')]))
      const stored = (b.stored_at as string | undefined) ?? TODAY
      if (isClosed(stored)) return fail(route, closedErr())
      const code = typeof b.lot_code === 'string' && b.lot_code.trim() !== '' ? b.lot_code.trim() : autoCode(stored)
      if (fake.lots.some((l) => live(l) && l.lot_code === code)) return fail(route, err(409, 'CONFLICT', `로트 코드 ${code} 은(는) 이미 사용 중입니다`, [fe('lot_code', 'duplicate', '이미 사용 중인 로트 코드입니다')]))
      const room = roomOf(cycle)
      if (qty > room) return fail(route, entryErr(room, qty))
      const row = lot({ storage_lot_id: `70000000-0000-4000-8000-${String(++idSeq).padStart(12, '0')}`, crop_cycle_id: cycle, lot_code: code, location: typeof b.location === 'string' ? b.location : null, initial_qty: qty, stored_at: stored, created_by: ME })
      fake.lots.push(row)
      const inbound = txn({ storage_lot_id: row.storage_lot_id, txn_type: 'INBOUND', txn_qty: qty, created_by: ME, txn_date: stored })
      fake.txns.push(inbound)
      return answer(201, { ...presentLot(row), inbound_txn_id: inbound.inventory_txn_id })
    }
    if ((m = /^\/storage-lots\/([^/]+)$/.exec(path)) && req.method() === 'PATCH') {
      if (!has('STORAGE_CREATE')) return denied(route)
      const l = lotById(m[1])
      if (!l || !assigned(l.crop_cycle_id)) return denied(route)
      if (worker && l.created_by !== ME) return denied(route)
      if ('initial_qty' in body) return fail(route, body400([fe('initial_qty', 'not_editable', '입고 수량은 정정할 수 없습니다. 잔량 정정은 조정(ADJUSTMENT) 사건으로만 합니다')]))
      const reason = typeof body.reason === 'string' ? body.reason.trim() : ''
      if (!reason) return fail(route, body400([fe('reason', 'required', '사유(reason)는 필수입니다')]))
      if (isClosed(l.stored_at)) return fail(route, closedErr())
      if (!live(l)) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '취소된 로트는 정정할 수 없습니다.'))
      const changes: Record<string, string> = {}
      for (const k of ['lot_code', 'location'] as const) {
        if (!(k in body)) continue
        const v = typeof body[k] === 'string' ? (body[k] as string).trim() : ''
        if (v === '') return fail(route, body400([fe(k, 'blank', `${k} 은(는) 비워 둘 수 없습니다`)]))
        if (v !== l[k]) changes[k] = v
      }
      if (Object.keys(changes).length === 0) return fail(route, body400([fe('reason', 'nothing_to_change', '정정할 내용이 없습니다')]))
      if (changes.lot_code && fake.lots.some((x) => x !== l && live(x) && x.lot_code === changes.lot_code)) return fail(route, err(409, 'CONFLICT', `로트 코드 ${changes.lot_code} 은(는) 이미 사용 중입니다`, [fe('lot_code', 'duplicate', '이미 사용 중인 로트 코드입니다')]))
      Object.assign(l, changes, { updated_at: '2027-10-20T03:00:00+00:00' })
      return answer(200, presentLot(l))
    }
    if ((m = /^\/storage-lots\/([^/]+)\/cancel$/.exec(path)) && req.method() === 'POST') {
      if (!has('STORAGE_CREATE')) return denied(route)
      const l = lotById(m[1])
      if (!l || !assigned(l.crop_cycle_id)) return denied(route)
      if (worker && l.created_by !== ME) return denied(route)
      const reason = typeof body.reason === 'string' ? body.reason.trim() : ''
      if (!reason) return fail(route, body400([fe('reason', 'required', '사유(reason)는 필수입니다')]))
      if (isClosed(l.stored_at)) return fail(route, closedErr())
      if (!live(l)) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '이미 취소된 로트입니다.'))
      if (fake.txns.some((t) => t.storage_lot_id === l.storage_lot_id && t.txn_type !== 'INBOUND') || fake.txns.some((t) => t.txn_type === 'TRANSFER' && t.counterpart_storage_lot_id === l.storage_lot_id)) {
        return fail(route, err(409, 'CONFLICT', '입고 외 재고 사건이나 판매 배분이 있어 로트를 취소할 수 없습니다.'))
      }
      l.cancelled_at = '2027-10-20T03:00:00+00:00'
      l.cancel_reason = reason
      return answer(200, presentLot(l))
    }
    if ((m = /^\/storage-lots\/([^/]+)\/transactions$/.exec(path)) && req.method() === 'GET') {
      if (!has('STORAGE_VIEW')) return denied(route)
      const l = lotById(m[1])
      if (!l || !assigned(l.crop_cycle_id)) return denied(route)
      const items = fake.txns.filter((t) => t.storage_lot_id === l.storage_lot_id)
      return json(route, 200, { items: items.map(presentTxn), total: items.length, limit: 100, offset: 0, balance_qty: live(l) ? fake.balanceOf(l.storage_lot_id) : 0, pending_disposal_qty: pendingOf(l.storage_lot_id) })
    }
    if ((m = /^\/storage-lots\/([^/]+)\/transactions$/.exec(path)) && req.method() === 'POST') {
      if (!has('STORAGE_CREATE')) return denied(route)
      const l = lotById(m[1])
      if (!l || !assigned(l.crop_cycle_id)) return denied(route)
      const b = body as Record<string, unknown>
      for (const k of ['txn_type', 'txn_qty', 'txn_date', 'reason'] as const) {
        if (b[k] === undefined || b[k] === null || (typeof b[k] === 'string' && (b[k] as string).trim() === '')) return fail(route, body400([fe(k, 'required', `${k}은(는) 필수입니다`)]))
      }
      const kind = b.txn_type as string
      if (!['INBOUND', 'LOSS', 'ADJUSTMENT'].includes(kind)) return fail(route, body400([fe('txn_type', 'invalid_choice', '사건 유형은 INBOUND, LOSS, ADJUSTMENT 중 하나입니다.')]))
      const qty = nums(b.txn_qty)
      if (qty === null) return fail(route, body400([fe('txn_qty', 'invalid_number', 'txn_qty 은(는) 숫자여야 합니다')]))
      if (qty === 0 || (qty < 0 && kind !== 'ADJUSTMENT')) return fail(route, body400([fe('txn_qty', 'out_of_range', kind === 'ADJUSTMENT' ? 'txn_qty 은(는) 0이 아닌 수여야 합니다' : 'txn_qty 은(는) 0보다 큰 수여야 합니다')]))
      if (!isDate(b.txn_date)) return fail(route, body400([fe('txn_date', 'invalid_date', 'txn_date 은(는) YYYY-MM-DD 날짜여야 합니다')]))
      if (kind === 'ADJUSTMENT' && worker && l.created_by !== ME) return denied(route)
      if (isClosed(b.txn_date)) return fail(route, closedErr())
      if (!live(l)) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '취소된 로트에는 사건을 기록할 수 없습니다.'))
      const balance = fake.balanceOf(l.storage_lot_id)
      const outgoing = kind === 'LOSS' ? qty : kind === 'ADJUSTMENT' && qty < 0 ? -qty : 0
      if (kind === 'INBOUND') {
        const room = roomOf(l.crop_cycle_id)
        if (qty > room) return fail(route, entryErr(room, qty))
      } else if (outgoing > 0 && balance - outgoing < 0) return fail(route, shortage(balance, outgoing))
      const row = txn({ storage_lot_id: l.storage_lot_id, txn_type: kind as TxnType, txn_qty: qty, created_by: ME, txn_date: b.txn_date, reason: String(b.reason).trim() })
      fake.txns.push(row)
      return answer(201, { ...row, balance_qty: fake.balanceOf(l.storage_lot_id) })
    }
    if ((m = /^\/storage-lots\/([^/]+)\/transfers$/.exec(path)) && req.method() === 'POST') {
      if (!has('STORAGE_CREATE')) return denied(route)
      const l = lotById(m[1])
      if (!l || !assigned(l.crop_cycle_id)) return denied(route)
      const b = body as Record<string, unknown>
      for (const k of ['target_storage_lot_id', 'txn_qty', 'txn_date', 'reason'] as const) {
        if (b[k] === undefined || b[k] === null || (typeof b[k] === 'string' && (b[k] as string).trim() === '')) return fail(route, body400([fe(k, 'required', `${k}은(는) 필수입니다`)]))
      }
      const qty = nums(b.txn_qty)
      if (qty === null || qty <= 0) return fail(route, body400([fe('txn_qty', 'out_of_range', 'txn_qty 은(는) 0보다 큰 수여야 합니다')]))
      if (!isDate(b.txn_date)) return fail(route, body400([fe('txn_date', 'invalid_date', 'txn_date 은(는) YYYY-MM-DD 날짜여야 합니다')]))
      if (isClosed(b.txn_date)) return fail(route, closedErr())
      const target = lotById(String(b.target_storage_lot_id))
      const unavailable = (msg: string) => err(422, 'UNPROCESSABLE', msg, [fe('target_storage_lot_id', 'invalid_target', msg)])
      if (String(b.target_storage_lot_id) === l.storage_lot_id) return fail(route, unavailable('같은 로트로는 이동할 수 없습니다'))
      if (!target) return fail(route, unavailable('도착 로트를 찾을 수 없습니다'))
      if (target.crop_cycle_id !== l.crop_cycle_id) return fail(route, unavailable('같은 작형의 로트로만 이동할 수 있습니다'))
      if (!live(target)) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '취소된 로트로는 이동할 수 없습니다.'))
      const balance = fake.balanceOf(l.storage_lot_id)
      if (balance - qty < 0) return fail(route, shortage(balance, qty))
      const reason = String(b.reason).trim()
      const out = txn({ storage_lot_id: l.storage_lot_id, txn_type: 'TRANSFER', txn_qty: -qty, created_by: ME, txn_date: b.txn_date, reason, counterpart_storage_lot_id: target.storage_lot_id })
      const inn = txn({ storage_lot_id: target.storage_lot_id, txn_type: 'TRANSFER', txn_qty: qty, created_by: ME, txn_date: b.txn_date, reason, counterpart_storage_lot_id: l.storage_lot_id })
      fake.txns.push(out, inn)
      return answer(201, { departure: out, arrival: inn, source_balance_qty: fake.balanceOf(l.storage_lot_id), target_balance_qty: fake.balanceOf(target.storage_lot_id) })
    }

    // ---- disposals -------------------------------------------------------------------------------------------------
    if ((m = /^\/storage-lots\/([^/]+)\/disposals$/.exec(path)) && req.method() === 'POST') {
      if (!has('STORAGE_CREATE')) return denied(route)
      const l = lotById(m[1])
      if (!l || !assigned(l.crop_cycle_id)) return denied(route)
      const b = body as Record<string, string>
      const errors: Array<{ field: string; code: string; message: string }> = []
      if (!b.txn_qty) errors.push(fe('txn_qty', 'required', '폐기 수량(txn_qty)은(는) 필수입니다'))
      else if ((nums(b.txn_qty) ?? 0) <= 0) errors.push(fe('txn_qty', 'out_of_range', 'txn_qty 은(는) 0보다 큰 수여야 합니다'))
      if (!isDate(b.txn_date)) errors.push(fe('txn_date', 'invalid_date', 'txn_date 은(는) YYYY-MM-DD 날짜여야 합니다'))
      if (!b.reason || !b.reason.trim()) errors.push(fe('reason', 'required', '사유(reason)는 필수입니다'))
      if (errors.length) return fail(route, body400(errors))
      if (files.length < 1) return fail(route, body400([fe('evidence_photos', 'required', '증빙사진을 1장 이상 첨부해야 합니다(최대 5장)')]))
      if (files.length > 5) return fail(route, body400([fe('evidence_photos', 'PHOTO_LIMIT', '증빙사진은 최대 5장입니다')]))
      if (worker && ('storage_loss_amount' in b || 'unit_cost_per_kg' in b)) return fail(route, err(403, 'PERMISSION_DENIED', '현장 작업자는 금액을 입력할 수 없습니다.', [fe('storage_loss_amount', 'money_not_allowed', '금액 입력 권한이 없습니다')]))
      if (isClosed(b.txn_date)) return fail(route, closedErr())
      if (!live(l)) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '취소된 로트에는 폐기를 요청할 수 없습니다.'))
      const qty = nums(b.txn_qty) ?? 0
      const balance = fake.balanceOf(l.storage_lot_id)
      if (qty > balance) return fail(route, shortage(balance, qty))
      const row = txn({ storage_lot_id: l.storage_lot_id, txn_type: 'DISPOSAL', txn_qty: qty, created_by: ME, txn_date: b.txn_date, reason: b.reason.trim(), approval_status: 'PENDING' })
      fake.txns.push(row)
      for (let i = 0; i < files.length; i++) fake.photos.push(photo(row.inventory_txn_id, b.channel === 'PC' ? 'PC' : 'MOBILE', ME))
      return answer(201, { ...presentTxn(row), balance_qty: fake.balanceOf(l.storage_lot_id), pending_disposal_qty: pendingOf(l.storage_lot_id) })
    }
    if ((m = /^\/inventory-txns\/([^/]+)\/evidence-photos$/.exec(path)) && req.method() === 'POST') {
      if (!has('STORAGE_CREATE')) return denied(route)
      const t = fake.txns.find((x) => x.inventory_txn_id === m![1])
      const l = t ? lotById(t.storage_lot_id) : undefined
      if (!t || !l || !assigned(l.crop_cycle_id)) return denied(route)
      if (worker && t.created_by !== ME) return denied(route)
      const idem = req.headers()['idempotency-key']
      if (idem && fake.keyed.has(`photo|${idem}`)) {
        const s = fake.keyed.get(`photo|${idem}`)!
        return json(route, s.status, s.body)
      }
      const b = body as Record<string, string>
      if (!b.channel) return fail(route, body400([fe('channel', 'required', '채널(channel)은(는) 필수입니다')]))
      if (!b.description || !b.description.trim()) return fail(route, body400([fe('description', 'required', '설명(description)은(는) 필수입니다')]))
      if (files.length !== 1) return fail(route, body400([fe('file', 'required', '파일(file)은(는) 필수입니다')]))
      if (isClosed(t.txn_date)) return fail(route, closedErr())
      if (t.txn_type !== 'DISPOSAL' || t.approval_status !== 'PENDING') return fail(route, err(409, 'INVALID_STATE_TRANSITION', '승인 대기(PENDING) 폐기 건에만 사진을 추가할 수 있습니다.'))
      const c = photoCounts(t.inventory_txn_id)
      if (b.channel === 'PC' && c.pc >= 3) return fail(route, err(409, 'CONFLICT', 'PC에서는 폐기 건당 사진을 3장까지 등록할 수 있습니다.', [fe('channel', 'PC_PHOTO_LIMIT', 'PC 채널 사진은 3장까지입니다')]))
      if (c.total >= 5) return fail(route, err(409, 'CONFLICT', '폐기 건당 증빙사진은 5장까지 등록할 수 있습니다.', [fe('file', 'PHOTO_LIMIT', '사진은 최대 5장입니다')]))
      const p = photo(t.inventory_txn_id, b.channel === 'PC' ? 'PC' : 'MOBILE', ME)
      fake.photos.push(p)
      const out = { file_id: p.file_id, upload_channel: p.upload_channel, created_at: p.created_at, created_by: p.created_by, description: b.description.trim() }
      if (idem) fake.keyed.set(`photo|${idem}`, { fp: '', status: 201, body: out })
      return answer(201, out)
    }
    if ((m = /^\/inventory-txns\/([^/]+)\/(approve|reject)$/.exec(path)) && req.method() === 'POST') {
      const verb = m[2] as 'approve' | 'reject'
      if (!has('STORAGE_APPROVE')) return denied(route)
      const t = fake.txns.find((x) => x.inventory_txn_id === m![1])
      const l = t ? lotById(t.storage_lot_id) : undefined
      if (!t || !l || !assigned(l.crop_cycle_id)) return denied(route)
      const idem = req.headers()['idempotency-key']
      if (!idem) return fail(route, err(400, 'VALIDATION_FAILED', 'Idempotency-Key 헤더가 필요합니다', [fe('Idempotency-Key', 'required', 'Idempotency-Key 헤더가 필요합니다')]))
      const fp = JSON.stringify(body ?? {})
      const stored = fake.keyed.get(`${key}|${idem}`)
      if (stored) {
        if (stored.fp !== fp) return fail(route, err(409, 'IDEMPOTENCY_CONFLICT', '같은 Idempotency-Key로 다른 내용이 전송되었습니다.'))
        return json(route, stored.status, stored.body) // replay: no side effect
      }
      if (fake.decideDelayMs > 0) await new Promise((r) => setTimeout(r, fake.decideDelayMs))
      const reply = (status: number, payload: unknown) => {
        if (status < 400) fake.keyed.set(`${key}|${idem}`, { fp, status, body: payload })
        return answer(status, payload)
      }
      if (prep) return fail(route, err(403, 'PERMISSION_DENIED', '준비 계정(FARM_STARTUP_PREP)에서는 금전·승인 동작을 할 수 없습니다.'))
      if (isClosed(t.txn_date)) return fail(route, closedErr())
      if (t.txn_type !== 'DISPOSAL' || t.approval_status !== 'PENDING') return fail(route, err(409, 'INVALID_STATE_TRANSITION', `승인 대기(PENDING) 폐기 건만 처리할 수 있습니다(현재 ${t.approval_status ?? t.txn_type}).`))
      if (t.created_by === ME) return fail(route, err(403, 'PERMISSION_DENIED', '폐기를 요청한 사람은 자기 폐기를 승인하거나 반려할 수 없습니다.'))
      if (!live(l)) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '취소된 저장 로트의 폐기 건은 처리할 수 없습니다.'))
      if (verb === 'reject') {
        const reason = typeof body.reason === 'string' ? body.reason.trim() : ''
        if (!reason) return fail(route, body400([fe('reason', 'required', '반려 사유(reason)는 필수입니다')]))
        t.approval_status = 'REJECTED'
        t.approved_by = ME
        return reply(200, { ...presentTxn(t), balance_qty: fake.balanceOf(l.storage_lot_id), pending_disposal_qty: pendingOf(l.storage_lot_id) })
      }
      const balance = fake.balanceOf(l.storage_lot_id)
      if (balance - t.txn_qty < 0) return fail(route, shortage(balance, t.txn_qty))
      t.approval_status = 'APPROVED'
      t.approved_by = ME
      return reply(200, { ...presentTxn(t), balance_qty: fake.balanceOf(l.storage_lot_id), pending_disposal_qty: pendingOf(l.storage_lot_id) })
    }
    return route.continue()
  })
  return fake
}
