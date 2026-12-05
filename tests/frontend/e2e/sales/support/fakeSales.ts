// Network-boundary fake of the sales API for the MOCK-mode E2E of WO-323 (SCR-SALE-01 register, SCR-SALE-02 list/confirm/correct/cancel,
// SCR-SALE-03 channel comparison). It follows API spec Core v1.26 section 11 and the REAL backend behaviour recorded in RESULT-WO-304/305
// (qa-checked in WO-316): the list needs crop_cycle_id (400 without), carries remaining_sellable_qty, numbers are JSON numbers; money endpoints need an
// Idempotency-Key (400 without; same key + same body replays the first answer; same key + other body = 409 IDEMPOTENCY_CONFLICT; a 4xx answer is not
// stored); POST/PATCH/cancel/confirm rules (channel code else 422, OTHER needs sales_channel_name, quantity above the remaining quantity = 422 on
// sold_qty, closed month = 409 CLOSED_PERIOD, identical sale within minutes = 409 CONFLICT, PATCH only PENDING with expected_updated_at,
// a CONFIRMED cancel needs SALES_CANCEL and an unsettled sale, re-confirm = 409 INVALID_STATE_TRANSITION); channel-summary with net_amount.
// FIELD_WORKER, CONSULTANT and SYS_ADMIN hold no SALES permission: every sales call is 403. GET /auth/me and /nav-menu-items come from the WO-010 fake.
// MOCK: nothing here is the real backend; the real-backend run is a separate step (see RESULT-WO-323).
import type { Page, Route } from '@playwright/test'
import { installFakeBackend, type FakeMembership, type RoleCode } from '../../menu/support/fakeBackend'
import { SEED_PERMISSIONS } from '../../menu/support/seedPermissions'

export type { RoleCode }
export const NOW_ISO = '2027-05-10T10:00:00+09:00'
export const TODAY = '2027-05-10'
export const ME = '00000000-0000-4000-8000-0000000000f1'
export const OTHER_USER = '00000000-0000-4000-8000-0000000000f2'
export const C1 = '2027-A01-RICE-KOS-TG-0001' // in progress, marketable 3,800
export const C2 = '2027-A02-RICE-KOS-TG-0001' // in progress, no sales at all
export const C3 = '2026-A01-RICE-KOS-TG-0001' // season closed
export const S1 = '90000000-0000-4000-8000-000000000001' // PENDING direct 1,000 @2,500 (mine)
export const S2 = '90000000-0000-4000-8000-000000000002' // CONFIRMED wholesale 500 @4,000 (settled flag settable)
export const S3 = '90000000-0000-4000-8000-000000000003' // CANCELLED online
export const S4 = '90000000-0000-4000-8000-000000000004' // PENDING auction 300 @3,000 (someone else's)
export const MARKETABLE = 3800

export interface FSale {
  sales_log_id: string
  crop_cycle_id: string
  sales_order_id: string | null
  sold_qty: number
  unit_price_amount: number
  sales_amount: number
  buyer_name: string
  sales_channel: string | null
  quality_grade_detail_id: null
  sold_at: string
  approval_status: 'PENDING' | 'CONFIRMED' | 'CANCELLED'
  approved_by: string | null
  created_at: string
  created_by: string
  updated_at: string
  updated_by: string
}

export interface FakeSalesOptions {
  role: RoleCode
  /** Replaces the permission list of /auth/me. */
  permissions?: string[]
  memberships?: FakeMembership[]
  /** GET /farm-businesses/{id} answers FARM_STARTUP_PREP and the server refuses every money write with 403. */
  prep?: boolean
  /** The account type /auth/me reports (ADR-0179); default follows `prep`. Set INDIVIDUAL_FARMER with prep=true to model a session that is behind the server. */
  meType?: string
}
export interface FakeSales {
  sales: FSale[]
  calls: string[]
  urls: string[]
  /** Parsed JSON body of POST/PATCH by `METHOD /path` (last wins). */
  bodies: Record<string, unknown>
  allBodies: Record<string, unknown[]>
  /** Idempotency-Key header of every POST/PATCH by `METHOD /path`, in order (undefined = header missing). */
  keys: Record<string, Array<string | undefined>>
  /** The sales API fails like a dead network until set back to false. */
  offline: boolean
  /** Next write fails with this response (one shot; it is not stored under its key). */
  failNext: { status: number; body: unknown } | null
  /** The next write is processed by the "server" but its response is lost: the client sees a network failure. */
  dropResponseNext: boolean
  /** Milliseconds every write answers late (for in-flight / double-click tests). */
  writeDelayMs: number
  /** YYYY-MM treated as closed for sold_at. */
  closedMonths: string[]
  /** Sale ids whose settlement is CONFIRMED (cancel of the sale = 409). */
  settled: Set<string>
  /** Channel-summary override (null = computed from the sales). */
  summaryFails: boolean
  /** Number of channel-summary reads. */
  summaryReads: number
}

const err = (status: number, code: string, message: string, fields: Array<{ field: string; code: string; message: string }> = []) => ({
  status,
  body: { error_code: code, message, field_errors: fields, correlation_id: 'fake-' + code.toLowerCase() },
})
const fe = (field: string, code: string, message: string) => [{ field, code, message }]
const CHANNELS = ['DIRECT', 'AUCTION_MARKET', 'WHOLESALE_MARKET', 'ONLINE', 'OTHER']
const money = (n: number) => Math.round(n * 100) / 100

export async function installFakeSales(page: Page, opts: FakeSalesOptions): Promise<FakeSales> {
  await page.clock.setFixedTime(new Date(NOW_ISO))
  await installFakeBackend(page, { role: opts.role, memberships: opts.memberships, businessType: opts.meType ?? (opts.prep ? 'FARM_STARTUP_PREP' : undefined) })
  const perms = new Set(opts.permissions ?? SEED_PERMISSIONS[opts.role] ?? [])
  if (opts.permissions) {
    await page.route('**/api/v1/auth/me', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          user: { app_user_id: ME, user_id: 'farmer01', display_name: '김농부', status: 'ACTIVE', primary_role_code: opts.role },
          global_permissions: [],
          memberships: [{ farm_business_id: 'farm-1', farm_name: '무안 영농조합 1농장', business_type: opts.meType ?? (opts.prep ? 'FARM_STARTUP_PREP' : 'INDIVIDUAL_FARMER'), role_code: opts.role, data_scope: 'ALL_FARM', permissions: opts.permissions }],
        }),
      })
    })
  }
  const has = (c: string) => perms.has(c)
  const sale = (id: string, p: Partial<FSale> & Pick<FSale, 'sold_qty' | 'unit_price_amount' | 'buyer_name' | 'sales_channel' | 'sold_at' | 'approval_status'>): FSale => ({
    sales_log_id: id, crop_cycle_id: C1, sales_order_id: null, sales_amount: money(p.sold_qty * p.unit_price_amount), quality_grade_detail_id: null, approved_by: null,
    created_at: '2027-05-02T01:00:00+00:00', created_by: ME, updated_at: '2027-05-02T01:00:00+00:00', updated_by: ME, ...p,
  })
  const fake: FakeSales = {
    sales: [
      sale(S1, { sold_qty: 1000, unit_price_amount: 2500, buyer_name: '무안농협', sales_channel: 'DIRECT', sold_at: '2027-05-01', approval_status: 'PENDING' }),
      sale(S2, { sold_qty: 500, unit_price_amount: 4000, buyer_name: '대구청과', sales_channel: 'WHOLESALE_MARKET', sold_at: '2027-05-03', approval_status: 'CONFIRMED', approved_by: ME }),
      sale(S3, { sold_qty: 200, unit_price_amount: 3000, buyer_name: '온라인몰', sales_channel: 'ONLINE', sold_at: '2027-05-04', approval_status: 'CANCELLED' }),
      sale(S4, { sold_qty: 300, unit_price_amount: 3000, buyer_name: '목포공판장', sales_channel: 'AUCTION_MARKET', sold_at: '2027-05-06', approval_status: 'PENDING', created_by: OTHER_USER }),
    ],
    calls: [],
    urls: [],
    bodies: {},
    allBodies: {},
    keys: {},
    offline: false,
    failNext: null,
    dropResponseNext: false,
    writeDelayMs: 0,
    closedMonths: [],
    settled: new Set<string>(),
    summaryFails: false,
    summaryReads: 0,
  }
  const cycles = [
    { crop_cycle_id: C1, status: 'IN_PROGRESS' },
    { crop_cycle_id: C2, status: 'IN_PROGRESS' },
    { crop_cycle_id: C3, status: 'CLOSED' },
  ]
  const marketable = (c: string) => (c === C1 ? MARKETABLE : c === C2 ? 1000 : 0)
  const live = (c: string, except?: string) => fake.sales.filter((s) => s.crop_cycle_id === c && s.approval_status !== 'CANCELLED' && s.sales_log_id !== except)
  const remaining = (c: string, except?: string) => marketable(c) - live(c, except).reduce((a, s) => a + s.sold_qty, 0)
  const orders: Array<{ sales_order_id: string; crop_cycle_id: string }> = []
  let seq = 100
  let tick = 0
  const stamp = () => `2027-05-10T01:00:${String(10 + ++tick).padStart(2, '0')}+00:00`
  const json = (route: Route, status: number, body: unknown) => route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
  const fail = (route: Route, e: { status: number; body: unknown }) => json(route, e.status, e.body)
  const denied = (route: Route) => fail(route, err(403, 'PERMISSION_DENIED', '권한이 없습니다'))
  const blank = (v: unknown) => typeof v !== 'string' || v.trim() === ''
  const sellOut = (s: FSale) => ({ ...s, remaining_sellable_qty: remaining(s.crop_cycle_id) })
  const stored = new Map<string, { fingerprint: string; status: number; body: unknown }>()

  await page.route(/\/api\/v1\/(sales-logs|sales-orders|crop-cycles|farm-businesses)/, async (route) => {
    const req = route.request()
    const url = new URL(req.url())
    const path = url.pathname.replace('/api/v1', '')
    const key = `${req.method()} ${path}`
    fake.calls.push(key)
    fake.urls.push(url.pathname + url.search)
    if (fake.offline) return route.abort('failed')
    const write = req.method() !== 'GET'
    const body = (write ? (req.postDataJSON() ?? {}) : {}) as Record<string, unknown>
    const idem = req.headers()['idempotency-key']
    if (write) {
      fake.bodies[key] = body
      ;(fake.allBodies[key] ??= []).push(body)
      ;(fake.keys[key] ??= []).push(idem)
      if (fake.writeDelayMs > 0) await new Promise((r) => setTimeout(r, fake.writeDelayMs))
    }
    if (write && fake.failNext) {
      const f = fake.failNext
      fake.failNext = null
      return fail(route, f)
    }
    // Money endpoints (0.5.3): the key is required, a replay answers the first result, another body under the same key is a conflict.
    const moneyWrite = write && /^\/sales-logs(\/|$)/.test(path)
    const finish = (status: number, payload: unknown) => {
      if (moneyWrite && status < 400 && idem) stored.set(`${key}|${idem}`, { fingerprint: JSON.stringify(body), status, body: payload })
      if (write && fake.dropResponseNext) {
        fake.dropResponseNext = false
        return route.abort('failed')
      }
      return json(route, status, payload)
    }
    if (moneyWrite) {
      if (!idem) return fail(route, err(400, 'VALIDATION_FAILED', 'Idempotency-Key 헤더가 필요합니다'))
      const hit = stored.get(`${key}|${idem}`)
      if (hit) {
        if (hit.fingerprint !== JSON.stringify(body)) return fail(route, err(409, 'IDEMPOTENCY_CONFLICT', '같은 키로 다른 내용이 전송되었습니다'))
        return json(route, hit.status, hit.body) // replay: nothing is processed again
      }
    }

    if (req.method() === 'GET' && path === '/crop-cycles') return has('CROP_CYCLE_VIEW') ? json(route, 200, { items: cycles }) : denied(route)

    const mFarm = /^\/farm-businesses\/([^/]+)$/.exec(path)
    if (req.method() === 'GET' && mFarm) {
      if (!has('ACCOUNT_MANAGE')) return denied(route)
      return json(route, 200, {
        farm_business_id: mFarm[1], business_name: '무안 영농조합 1농장', business_type: opts.prep ? 'FARM_STARTUP_PREP' : 'INDIVIDUAL_FARMER', is_active: true,
        representative: { user_id: null, username: null, phone_number: null }, verification_status: 'APPROVED', created_at: '2027-01-01T00:00:00+00:00', updated_at: '2027-01-01T00:00:00+00:00',
      })
    }

    // ---- reads ----------------------------------------------------------------------------------------------------------
    if (req.method() === 'GET' && path === '/sales-logs/channel-summary') {
      if (!has('SALES_VIEW')) return denied(route)
      fake.summaryReads++
      if (fake.summaryFails) return fail(route, err(500, 'INTERNAL_ERROR', '서버 오류'))
      const c = url.searchParams.get('crop_cycle_id')
      if (!c) return fail(route, err(400, 'INVALID_QUERY', 'crop_cycle_id가 필요합니다', fe('crop_cycle_id', 'required', '작형(crop_cycle_id)을 지정하세요')))
      const by = new Map<string, { n: number; qty: number; amount: number; ded: number }>()
      for (const s of live(c)) {
        const ch = s.sales_channel ?? 'UNSPECIFIED'
        const cur = by.get(ch) ?? { n: 0, qty: 0, amount: 0, ded: 0 }
        cur.n += 1
        cur.qty += s.sold_qty
        cur.amount += s.sales_amount
        if (s.sales_log_id === S2) cur.ded += 500000 // the confirmed wholesale sale carries a settlement deduction
        by.set(ch, cur)
      }
      const items = [...by.entries()]
        .map(([ch, v]) => ({ sales_channel: ch, sales_count: v.n, sold_qty: v.qty, sales_amount: v.amount, avg_unit_price: money(v.amount / v.qty), deduction_amount: v.ded, net_amount: v.amount - v.ded }))
        .sort((a, b) => b.net_amount - a.net_amount || a.sales_channel.localeCompare(b.sales_channel))
      return json(route, 200, { crop_cycle_id: c, items })
    }
    if (req.method() === 'GET' && path === '/sales-logs') {
      if (!has('SALES_VIEW')) return denied(route)
      const c = url.searchParams.get('crop_cycle_id')
      if (!c) return fail(route, err(400, 'INVALID_QUERY', 'crop_cycle_id가 필요합니다', fe('crop_cycle_id', 'required', '작형(crop_cycle_id)을 지정하세요')))
      const all = url.searchParams.get('include_cancelled') === 'true'
      const limit = Number(url.searchParams.get('limit') ?? 100)
      const offset = Number(url.searchParams.get('offset') ?? 0)
      const rows = fake.sales.filter((s) => s.crop_cycle_id === c && (all || s.approval_status !== 'CANCELLED')).sort((a, b) => (a.sold_at < b.sold_at ? -1 : a.sold_at > b.sold_at ? 1 : a.sales_log_id.localeCompare(b.sales_log_id)))
      return json(route, 200, { items: rows.slice(offset, offset + limit), total: rows.length, limit, offset, remaining_sellable_qty: remaining(c) })
    }

    // ---- orders ---------------------------------------------------------------------------------------------------------
    if (req.method() === 'POST' && path === '/sales-orders') {
      if (!has('SALES_CREATE')) return denied(route)
      if (opts.prep) return fail(route, err(403, 'PERMISSION_DENIED', '준비 계정에서는 판매를 등록할 수 없습니다. 정식 계정으로 전환해 주세요.'))
      if (typeof body.ordered_qty !== 'number' || body.ordered_qty <= 0) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', fe('ordered_qty', 'invalid', '주문 수량은 0보다 커야 합니다')))
      const id = `a0000000-0000-4000-8000-${String(++seq).padStart(12, '0')}`
      orders.push({ sales_order_id: id, crop_cycle_id: String(body.crop_cycle_id) })
      return finish(201, { sales_order_id: id, crop_cycle_id: body.crop_cycle_id, buyer_name: body.buyer_name, ordered_qty: body.ordered_qty, order_price_amount: body.order_price_amount, order_date: body.order_date ?? TODAY, status: 'OPEN' })
    }

    // ---- sales writes ---------------------------------------------------------------------------------------------------
    const closed = (day: string, cycle: string) => fake.closedMonths.includes(day.slice(0, 7)) || cycle === C3
    if (req.method() === 'POST' && path === '/sales-logs') {
      if (!has('SALES_CREATE')) return denied(route)
      if (opts.prep) return fail(route, err(403, 'PERMISSION_DENIED', '준비 계정에서는 판매를 등록할 수 없습니다. 정식 계정으로 전환해 주세요.'))
      const c = String(body.crop_cycle_id ?? '')
      if (!cycles.some((x) => x.crop_cycle_id === c)) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', fe('crop_cycle_id', 'required', '작형을 선택해 주세요')))
      if (blank(body.buyer_name)) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', fe('buyer_name', 'required', '구매처는 필수 입력입니다')))
      if (typeof body.sold_qty !== 'number' || body.sold_qty <= 0) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', fe('sold_qty', 'invalid', '판매수량은 0보다 커야 합니다')))
      if (typeof body.unit_price_amount !== 'number' || body.unit_price_amount < 0) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', fe('unit_price_amount', 'invalid', '단가를 확인해 주세요')))
      if (typeof body.sales_channel !== 'string') return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', fe('sales_channel', 'required', '판매채널은 필수입니다')))
      if (!CHANNELS.includes(body.sales_channel)) return fail(route, err(422, 'UNPROCESSABLE', '판매채널 코드가 목록에 없습니다', fe('sales_channel', 'unknown_channel', 'DIRECT·AUCTION_MARKET·WHOLESALE_MARKET·ONLINE·OTHER 중에서 고르세요')))
      if (body.sales_channel === 'OTHER' && blank(body.sales_channel_name)) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', fe('sales_channel_name', 'required', '기타 채널은 명칭이 필요합니다')))
      const day = String(body.sold_at ?? TODAY)
      if (closed(day, c)) return fail(route, err(409, 'CLOSED_PERIOD', '마감된 기간입니다'))
      if (body.sales_order_id && !orders.some((o) => o.sales_order_id === body.sales_order_id && o.crop_cycle_id === c)) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', fe('sales_order_id', 'invalid_order', '이 작형의 유효한 주문이 아닙니다')))
      if (body.sold_qty > remaining(c)) return fail(route, err(422, 'UNPROCESSABLE', '판매 가능 수량을 넘었습니다', fe('sold_qty', 'exceeds_remaining', `잔여 판매가능 수량(${remaining(c)})을 넘었습니다`)))
      if (fake.sales.some((s) => s.crop_cycle_id === c && s.approval_status !== 'CANCELLED' && s.buyer_name === String(body.buyer_name).trim() && s.sold_qty === body.sold_qty && s.unit_price_amount === body.unit_price_amount && s.sold_at === day && s.created_at.startsWith('2027-05-10')))
        return fail(route, err(409, 'CONFLICT', '같은 내용의 판매가 방금 등록되었습니다. 목록을 확인하세요(중복 등록 방지).'))
      const s = sale(`90000000-0000-4000-8000-${String(++seq).padStart(12, '0')}`, {
        crop_cycle_id: c, sold_qty: body.sold_qty, unit_price_amount: body.unit_price_amount, buyer_name: String(body.buyer_name).trim(), sales_channel: body.sales_channel, sold_at: day, approval_status: 'PENDING',
        sales_order_id: typeof body.sales_order_id === 'string' ? body.sales_order_id : null, created_at: stamp(), updated_at: stamp(),
      })
      fake.sales.push(s)
      return finish(201, sellOut(s))
    }

    const mRow = /^\/sales-logs\/([^/]+)(\/confirm|\/cancel)?$/.exec(path)
    if (write && mRow) {
      const s = fake.sales.find((x) => x.sales_log_id === mRow[1])
      const action = mRow[2]
      const need = action === '/confirm' ? 'SALES_CONFIRM' : 'SALES_CREATE'
      if (!has(need)) return denied(route)
      if (opts.prep) return fail(route, err(403, 'PERMISSION_DENIED', '준비 계정에서는 판매를 처리할 수 없습니다. 정식 계정으로 전환해 주세요.'))
      if (!s) return fail(route, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다'))
      if (action !== '/confirm' && !has('SALES_CONFIRM') && s.created_by !== ME) return fail(route, err(403, 'PERMISSION_DENIED', '본인이 등록한 판매만 고치거나 취소할 수 있습니다'))
      if (closed(s.sold_at, s.crop_cycle_id)) return fail(route, err(409, 'CLOSED_PERIOD', '마감된 기간입니다'))

      if (action === '/confirm') {
        if (s.approval_status !== 'PENDING') return fail(route, err(409, 'INVALID_STATE_TRANSITION', `이미 ${s.approval_status === 'CONFIRMED' ? '확정' : '취소'}된 판매입니다`))
        s.approval_status = 'CONFIRMED'
        s.approved_by = ME
        s.updated_at = stamp()
        return finish(200, sellOut(s))
      }
      if (action === '/cancel') {
        if (blank(body.reason)) return fail(route, err(400, 'VALIDATION_FAILED', '사유를 입력해 주세요', fe('reason', 'required', '취소 사유는 필수입니다')))
        if (s.approval_status === 'CANCELLED') return fail(route, err(409, 'INVALID_STATE_TRANSITION', '이미 취소된 판매입니다'))
        if (s.approval_status === 'CONFIRMED') {
          if (!has('SALES_CANCEL')) return denied(route)
          if (fake.settled.has(s.sales_log_id)) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '확정된 정산이 연결되어 있습니다. 정산을 먼저 취소하세요.'))
        }
        s.approval_status = 'CANCELLED'
        s.updated_at = stamp()
        return finish(200, sellOut(s))
      }
      // PATCH
      if (req.method() !== 'PATCH') return fail(route, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다'))
      if (blank(body.reason)) return fail(route, err(400, 'VALIDATION_FAILED', '사유를 입력해 주세요', fe('reason', 'required', '정정 사유는 필수입니다')))
      if (typeof body.expected_updated_at !== 'string') return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', fe('expected_updated_at', 'required', '수정 기준 시각이 필요합니다')))
      if (s.approval_status !== 'PENDING') return fail(route, err(409, 'INVALID_STATE_TRANSITION', '대기 상태의 판매만 수정할 수 있습니다'))
      if (body.expected_updated_at !== s.updated_at) return fail(route, err(409, 'CONCURRENT_UPDATE', '다른 곳에서 먼저 수정되었습니다'))
      if (typeof body.sold_qty === 'number' && body.sold_qty > remaining(s.crop_cycle_id, s.sales_log_id)) return fail(route, err(422, 'UNPROCESSABLE', '판매 가능 수량을 넘었습니다', fe('sold_qty', 'exceeds_remaining', `잔여 판매가능 수량(${remaining(s.crop_cycle_id, s.sales_log_id)})을 넘었습니다`)))
      if (typeof body.sold_qty === 'number') s.sold_qty = body.sold_qty
      if (typeof body.unit_price_amount === 'number') s.unit_price_amount = body.unit_price_amount
      if (typeof body.buyer_name === 'string') s.buyer_name = body.buyer_name
      if (typeof body.sales_channel === 'string') s.sales_channel = body.sales_channel
      if (typeof body.sold_at === 'string') s.sold_at = body.sold_at
      s.sales_amount = money(s.sold_qty * s.unit_price_amount)
      s.updated_at = stamp()
      return finish(200, sellOut(s))
    }
    return json(route, 404, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다').body)
  })
  return fake
}
