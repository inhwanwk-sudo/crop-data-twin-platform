// Network-boundary fake of the settlement and payment API for the MOCK-mode E2E of WO-324 (SCR-SETTLE-01 정산 확정, SCR-SETTLE-02 입금 기록/미수금).
// It follows API spec Core v1.26 section 12 and the REAL backend behaviour recorded in RESULT-WO-306/307 (qa-checked in WO-316): the pending list is
// GET /approvals/pending?type=SETTLEMENT_CONFIRM (needs SALES_VIEW, leaves out the sales the caller confirmed himself); POST /sales-logs/{id}/settlement
// creates the settlement already CONFIRMED (deductions required, settlement_amount server computed and never read, the sale's confirmer gets 403);
// POST /settlements/{id}/cancel (reason required, a live payment = 409 CONFLICT, CONFIRMED needs SETTLEMENT_CANCEL); GET /settlements/{id} with
// paid_total / receivable_amount / over_amount / payments; POST /settlements/{id}/payments (201 + warnings on overpayment, an identical payment within
// minutes = 409 CONFLICT), PATCH /payments/{id} (reason + expected_updated_at, stale = 409 CONCURRENT_UPDATE), POST /payments/{id}/cancel.
// Money endpoints need an Idempotency-Key (400 without; same key + same body replays the first answer; same key + other body = 409 IDEMPOTENCY_CONFLICT;
// a 4xx answer is not stored). A closed month answers 409 CLOSED_PERIOD (by the sale's sold_at for settlements, by paid_at for payments).
// FIELD_WORKER, FARM_MANAGER, CONSULTANT and SYS_ADMIN hold no SETTLEMENT permission and SALES_MANAGER only SETTLEMENT_CONFIRM: every call is checked by permission.
// GET /auth/me and /nav-menu-items come from the WO-010 fake. MOCK: nothing here is the real backend (the real run is real/settlement.real.ts).
import type { Page, Route } from '@playwright/test'
import { installFakeBackend, type FakeMembership, type RoleCode } from '../../menu/support/fakeBackend'
import { SEED_PERMISSIONS } from '../../menu/support/seedPermissions'

export type { RoleCode }
export const NOW_ISO = '2027-05-10T10:00:00+09:00'
export const TODAY = '2027-05-10'
export const ME = '00000000-0000-4000-8000-0000000000f1'
export const OTHER_USER = '00000000-0000-4000-8000-0000000000f2'
export const FARM = 'farm-1'
export const C1 = '2027-A01-RICE-KOS-TG-0001'

// sales waiting for the settlement step (confirmed by somebody else unless noted)
export const SALE_A = '90000000-0000-4000-8000-000000000001' // 대구청과 500, 2,000,000, sold 2027-05-03
export const SALE_B = '90000000-0000-4000-8000-000000000002' // 무안농협 1,000, 2,500,000, sold 2027-04-10 (April can be closed)
export const SALE_OWN = '90000000-0000-4000-8000-000000000003' // 목포공판장 300, 750,000, confirmed by the signed-in user (listed only with listOwn)
// settlements that already exist
export const ST_PART = 'b0000000-0000-4000-8000-000000000001' // CONFIRMED 1,500,000, paid 1,000,000 (P1 600,000 + P2 400,000), receivable 500,000
export const ST_PAID = 'b0000000-0000-4000-8000-000000000002' // CONFIRMED 1,000,000, paid in full (P3)
export const ST_EMPTY = 'b0000000-0000-4000-8000-000000000003' // CONFIRMED 800,000, no payment (cancellable)
export const ST_CANCELLED = 'b0000000-0000-4000-8000-000000000004' // CANCELLED
export const ST_PENDING = 'b0000000-0000-4000-8000-000000000005' // PENDING (data migration only), cancellable with SETTLEMENT_CONFIRM
export const ST_APRIL = 'b0000000-0000-4000-8000-000000000006' // CONFIRMED, its sale was sold in 2027-04 (closed month tests)
export const P1 = 'c0000000-0000-4000-8000-000000000001'
export const P2 = 'c0000000-0000-4000-8000-000000000002'
export const P3 = 'c0000000-0000-4000-8000-000000000003'

export interface FSettlement {
  settlement_log_id: string
  sales_log_id: string
  commission_amount: number
  transport_cost_amount: number
  other_deduction_amount: number
  settlement_amount: number
  approval_status: 'PENDING' | 'CONFIRMED' | 'CANCELLED'
  approved_by: string | null
  created_at: string
  updated_at: string
  /** buyer of the linked sale (the list answer carries it, ADR-0179). */
  buyer_name: string
  /** the linked sale (not part of the API row; the fake needs it for the closed-month rule and the pending list). */
  sale: { crop_cycle_id: string; sold_at: string; sales_amount: number }
}
export interface FPayment {
  payment_log_id: string
  settlement_log_id: string
  paid_amount: number
  paid_at: string
  payment_method: string
  created_at: string
  updated_at: string
  cancelled_at: string | null
  cancelled_by: string | null
  cancel_reason: string | null
}
interface FPending {
  sales_log_id: string
  crop_cycle_id: string
  buyer_name: string
  sold_qty: number
  sales_amount: number
  sold_at: string
  confirmed_by: string
  requested_at: string
}

export interface FakeSettleOptions {
  role: RoleCode
  /** Replaces the permission list of /auth/me. */
  permissions?: string[]
  memberships?: FakeMembership[]
  /** GET /farm-businesses/{id} answers FARM_STARTUP_PREP and the server refuses every money write with 403. */
  prep?: boolean
  /** The account type /auth/me reports (ADR-0179); default follows `prep`. Set INDIVIDUAL_FARMER with prep=true to model a session that is behind the server. */
  meType?: string
}
export interface FakeSettle {
  pending: FPending[]
  settlements: FSettlement[]
  payments: FPayment[]
  calls: string[]
  urls: string[]
  bodies: Record<string, unknown>
  allBodies: Record<string, unknown[]>
  /** Idempotency-Key header of every write by `METHOD /path`, in order (undefined = header missing). */
  keys: Record<string, Array<string | undefined>>
  offline: boolean
  failNext: { status: number; body: unknown } | null
  /** The next write is processed by the "server" but its response is lost: the client sees a network failure. */
  dropResponseNext: boolean
  writeDelayMs: number
  /** YYYY-MM treated as closed (sold_at month for settlements, paid_at month for payments). */
  closedMonths: string[]
  /** The pending list also holds the sales the signed-in user confirmed himself (the real server leaves them out). */
  listOwn: boolean
}

const err = (status: number, code: string, message: string, fields: Array<{ field: string; code: string; message: string }> = []) => ({
  status,
  body: { error_code: code, message, field_errors: fields, correlation_id: 'fake-' + code.toLowerCase() },
})
const fe = (field: string, code: string, message: string) => [{ field, code, message }]
const money = (n: number) => Math.round(n * 100) / 100

export async function installFakeSettle(page: Page, opts: FakeSettleOptions): Promise<FakeSettle> {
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
          memberships: [{ farm_business_id: FARM, farm_name: '무안 영농조합 1농장', business_type: opts.meType ?? (opts.prep ? 'FARM_STARTUP_PREP' : 'INDIVIDUAL_FARMER'), role_code: opts.role, data_scope: 'ALL_FARM', permissions: opts.permissions }],
        }),
      })
    })
  }
  const has = (c: string) => perms.has(c)
  const pend = (id: string, p: Partial<FPending> & Pick<FPending, 'buyer_name' | 'sold_qty' | 'sales_amount' | 'sold_at'>): FPending => ({
    sales_log_id: id, crop_cycle_id: C1, confirmed_by: OTHER_USER, requested_at: '2027-05-04T01:00:00+00:00', ...p,
  })
  const settle = (id: string, sale: string, p: Partial<FSettlement> & Pick<FSettlement, 'settlement_amount' | 'approval_status'>): FSettlement => ({
    settlement_log_id: id, sales_log_id: sale, commission_amount: 0, transport_cost_amount: 0, other_deduction_amount: 0, approved_by: OTHER_USER, buyer_name: '',
    created_at: '2027-05-05T01:00:00+00:00', updated_at: '2027-05-05T01:00:00+00:00', sale: { crop_cycle_id: C1, sold_at: '2027-05-03', sales_amount: p.settlement_amount }, ...p,
  })
  const pay = (id: string, st: string, amount: number, paidAt: string, method: string, created: string): FPayment => ({
    payment_log_id: id, settlement_log_id: st, paid_amount: amount, paid_at: paidAt, payment_method: method, created_at: created, updated_at: created,
    cancelled_at: null, cancelled_by: null, cancel_reason: null,
  })
  const fake: FakeSettle = {
    pending: [
      pend(SALE_A, { buyer_name: '대구청과', sold_qty: 500, sales_amount: 2_000_000, sold_at: '2027-05-03' }),
      pend(SALE_B, { buyer_name: '무안농협', sold_qty: 1000, sales_amount: 2_500_000, sold_at: '2027-04-10', requested_at: '2027-04-12T01:00:00+00:00' }),
      pend(SALE_OWN, { buyer_name: '목포공판장', sold_qty: 300, sales_amount: 750_000, sold_at: '2027-05-06', confirmed_by: ME, requested_at: '2027-05-07T01:00:00+00:00' }),
    ],
    settlements: [
      settle(ST_PART, '90000000-0000-4000-8000-0000000000a1', { buyer_name: '청주농협', settlement_amount: 1_500_000, commission_amount: 400_000, transport_cost_amount: 100_000, approval_status: 'CONFIRMED', sale: { crop_cycle_id: C1, sold_at: '2027-05-02', sales_amount: 2_000_000 } }),
      settle(ST_PAID, '90000000-0000-4000-8000-0000000000a2', { buyer_name: '광주유통', settlement_amount: 1_000_000, approval_status: 'CONFIRMED' }),
      settle(ST_EMPTY, '90000000-0000-4000-8000-0000000000a3', { buyer_name: '순천농협', settlement_amount: 800_000, approval_status: 'CONFIRMED' }),
      settle(ST_CANCELLED, '90000000-0000-4000-8000-0000000000a4', { buyer_name: '여수수협', settlement_amount: 600_000, approval_status: 'CANCELLED' }),
      settle(ST_PENDING, '90000000-0000-4000-8000-0000000000a5', { buyer_name: '진도농협', settlement_amount: 500_000, approval_status: 'PENDING', approved_by: null }),
      settle(ST_APRIL, '90000000-0000-4000-8000-0000000000a6', { buyer_name: '목포수협', settlement_amount: 700_000, approval_status: 'CONFIRMED', sale: { crop_cycle_id: C1, sold_at: '2027-04-10', sales_amount: 700_000 } }),
    ],
    payments: [
      pay(P1, ST_PART, 600_000, '2027-05-05', '계좌이체', '2027-05-05T02:00:00+00:00'),
      pay(P2, ST_PART, 400_000, '2027-05-06', '현금', '2027-05-06T02:00:00+00:00'),
      pay(P3, ST_PAID, 1_000_000, '2027-05-07', '계좌이체', '2027-05-07T02:00:00+00:00'),
    ],
    calls: [], urls: [], bodies: {}, allBodies: {}, keys: {}, offline: false, failNext: null, dropResponseNext: false, writeDelayMs: 0, closedMonths: [], listOwn: false,
  }
  let seq = 100
  let tick = 0
  const stamp = () => `2027-05-10T01:00:${String(10 + ++tick).padStart(2, '0')}+00:00`
  const json = (route: Route, status: number, body: unknown) => route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
  const fail = (route: Route, e: { status: number; body: unknown }) => json(route, e.status, e.body)
  const denied = (route: Route) => fail(route, err(403, 'PERMISSION_DENIED', '권한이 없습니다'))
  const blank = (v: unknown) => typeof v !== 'string' || v.trim() === ''
  const live = (st: string) => fake.payments.filter((p) => p.settlement_log_id === st && p.cancelled_at === null)
  const paidTotal = (st: FSettlement) => money(live(st.settlement_log_id).reduce((a, p) => a + p.paid_amount, 0))
  const view = (st: FSettlement, includeCancelled = false) => {
    const { sale: _sale, ...row } = st
    const paid = paidTotal(st)
    return {
      ...row, paid_total: paid, receivable_amount: money(st.settlement_amount - paid), over_amount: Math.max(0, money(paid - st.settlement_amount)),
      payments: fake.payments.filter((p) => p.settlement_log_id === st.settlement_log_id && (includeCancelled || p.cancelled_at === null)),
    }
  }
  const row = (st: FSettlement) => {
    const { sale: _sale, ...r } = st
    return { ...r, calculation: { sales_amount: st.sale.sales_amount, commission_amount: st.commission_amount, transport_cost_amount: st.transport_cost_amount, other_deduction_amount: st.other_deduction_amount, deduction_total: money(st.commission_amount + st.transport_cost_amount + st.other_deduction_amount), settlement_amount: st.settlement_amount, formula: 'sales_amount - commission_amount - transport_cost_amount - other_deduction_amount' } }
  }
  const warnings = (st: FSettlement) => {
    const over = money(paidTotal(st) - st.settlement_amount)
    return over > 0 ? [{ code: 'PAYMENT_EXCEEDS_SETTLEMENT', detail: { over_amount: over } }] : []
  }
  const paymentOut = (p: FPayment, st: FSettlement) => ({ ...p, paid_total: paidTotal(st), receivable_amount: money(st.settlement_amount - paidTotal(st)), warnings: warnings(st) })
  const closed = (day: string) => fake.closedMonths.includes(day.slice(0, 7))
  const stored = new Map<string, { fingerprint: string; status: number; body: unknown }>()

  await page.route(/\/api\/v1\/(approvals|sales-logs|settlements|payments|crop-cycles|farm-businesses)/, async (route) => {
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
    const moneyWrite = write && !/^\/payments\/[^/]+\/cancel$/.test(path) // the payment cancel is not an idempotent route (RESULT-WO-307 5-8)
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
        return json(route, hit.status, hit.body)
      }
    }

    if (req.method() === 'GET' && path === '/crop-cycles') return has('CROP_CYCLE_VIEW') ? json(route, 200, { items: [{ crop_cycle_id: C1, status: 'IN_PROGRESS' }] }) : denied(route)
    // GET /farm-businesses/{id}/settlements (ADR-0179 decision 1, RESULT-WO-314): SETTLEMENT_VIEW; cancelled rows are left out unless include_cancelled or status=CANCELLED.
    const mList = /^\/farm-businesses\/([^/]+)\/settlements$/.exec(path)
    if (req.method() === 'GET' && mList) {
      if (!has('SETTLEMENT_VIEW')) return denied(route)
      if (opts.prep) return fail(route, err(403, 'PERMISSION_DENIED', '준비 계정(FARM_STARTUP_PREP)은 정식 영농경영계정으로 전환한 뒤 이용할 수 있습니다')) // the real server blocks the list of a preparation account (WO-314)
      const cycle = url.searchParams.get('crop_cycle_id')
      const status = url.searchParams.get('status')
      const withCancelled = url.searchParams.get('include_cancelled') === 'true' || status === 'CANCELLED'
      const limit = Number(url.searchParams.get('limit') ?? 100)
      const offset = Number(url.searchParams.get('offset') ?? 0)
      const all = fake.settlements
        .filter((s) => (cycle === null || s.sale.crop_cycle_id === cycle) && (status === null || s.approval_status === status) && (withCancelled || s.approval_status !== 'CANCELLED'))
        .slice()
        .sort((a, b) => b.created_at.localeCompare(a.created_at))
      const items = all.slice(offset, offset + limit).map((st) => {
        const v = view(st)
        return {
          settlement_log_id: st.settlement_log_id, sales_log_id: st.sales_log_id, crop_cycle_id: st.sale.crop_cycle_id, approval_status: st.approval_status, approved_by: st.approved_by,
          commission_amount: st.commission_amount, transport_cost_amount: st.transport_cost_amount, other_deduction_amount: st.other_deduction_amount, settlement_amount: st.settlement_amount,
          sales_amount: st.sale.sales_amount, sold_at: st.sale.sold_at, buyer_name: st.buyer_name, created_at: st.created_at, updated_at: st.updated_at,
          paid_total: v.paid_total, receivable_amount: v.receivable_amount, over_amount: v.over_amount,
        }
      })
      return json(route, 200, { items, total: all.length, limit, offset })
    }
    const mFarm = /^\/farm-businesses\/([^/]+)$/.exec(path)
    if (req.method() === 'GET' && mFarm) {
      if (!has('ACCOUNT_MANAGE')) return denied(route)
      return json(route, 200, {
        farm_business_id: mFarm[1], business_name: '무안 영농조합 1농장', business_type: opts.prep ? 'FARM_STARTUP_PREP' : 'INDIVIDUAL_FARMER', is_active: true,
        representative: { user_id: null, username: null, phone_number: null }, verification_status: 'APPROVED', created_at: '2027-01-01T00:00:00+00:00', updated_at: '2027-01-01T00:00:00+00:00',
      })
    }
    const prepRefused = () => fail(route, err(403, 'PERMISSION_DENIED', '준비 계정에서는 정산·입금을 처리할 수 없습니다. 정식 계정으로 전환해 주세요.'))
    const live409 = (sale: string) => fake.settlements.some((s) => s.sales_log_id === sale && s.approval_status !== 'CANCELLED')

    // ---- reads ----------------------------------------------------------------------------------------------------------
    if (req.method() === 'GET' && path === '/approvals/pending') {
      if (!has('SALES_VIEW')) return denied(route)
      const type = url.searchParams.get('type')
      const cycle = url.searchParams.get('crop_cycle_id')
      const canSettle = has('SETTLEMENT_CONFIRM')
      const items = !canSettle || (type && type !== 'SETTLEMENT_CONFIRM')
        ? []
        : fake.pending
            .filter((p) => !live409(p.sales_log_id) && (cycle === null || p.crop_cycle_id === cycle) && (fake.listOwn || p.confirmed_by !== ME))
            .map((p) => ({ type: 'SETTLEMENT_CONFIRM', target_id: p.sales_log_id, title: `정산 확정 대기 - ${p.buyer_name} ${p.sold_qty}`, crop_cycle_id: p.crop_cycle_id, amount: p.sales_amount, requested_at: p.requested_at, requested_by: p.confirmed_by }))
      return json(route, 200, { items, total: items.length, limit: 100, offset: 0 })
    }
    const mSt = /^\/settlements\/([^/]+)$/.exec(path)
    if (req.method() === 'GET' && mSt) {
      if (!has('SETTLEMENT_VIEW')) return denied(route)
      const st = fake.settlements.find((s) => s.settlement_log_id === mSt[1])
      if (!st) return fail(route, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다'))
      return json(route, 200, view(st, url.searchParams.get('include_cancelled') === 'true'))
    }

    // ---- settlement confirm ---------------------------------------------------------------------------------------------
    const mSale = /^\/sales-logs\/([^/]+)\/settlement$/.exec(path)
    if (req.method() === 'POST' && mSale) {
      if (!has('SETTLEMENT_CONFIRM')) return denied(route)
      if (opts.prep) return prepRefused()
      const sale = fake.pending.find((p) => p.sales_log_id === mSale[1])
      if (!sale) return fail(route, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다'))
      if (sale.confirmed_by === ME) return fail(route, err(403, 'PERMISSION_DENIED', '판매를 확정한 사람은 같은 판매의 정산을 확정할 수 없습니다(분리 승인).'))
      const f: Record<string, string> = {}
      const missing = (k: string, label: string) => {
        if (typeof body[k] !== 'number') f[k] = `${label}을 숫자로 입력하세요`
        else if ((body[k] as number) < 0) f[k] = `${label}은 0 이상이어야 합니다`
      }
      missing('commission_amount', '수수료')
      missing('transport_cost_amount', '운송비')
      missing('other_deduction_amount', '기타공제액')
      if (Object.keys(f).length > 0) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', Object.entries(f).map(([k, m]) => ({ field: k, code: 'invalid', message: m }))))
      const total = money((body.commission_amount as number) + (body.transport_cost_amount as number) + (body.other_deduction_amount as number))
      if (closed(sale.sold_at)) return fail(route, err(409, 'CLOSED_PERIOD', '마감된 기간입니다'))
      if (live409(sale.sales_log_id)) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '이미 정산된 판매입니다'))
      if (total > sale.sales_amount) return fail(route, err(422, 'UNPROCESSABLE', '공제 합계가 판매금액을 넘습니다', fe('other_deduction_amount', 'exceeds_sales_amount', '공제 합계가 판매금액을 넘을 수 없습니다')))
      const st = settle(`b0000000-0000-4000-8000-${String(++seq).padStart(12, '0')}`, sale.sales_log_id, {
        buyer_name: sale.buyer_name, settlement_amount: money(sale.sales_amount - total), commission_amount: body.commission_amount as number, transport_cost_amount: body.transport_cost_amount as number,
        other_deduction_amount: body.other_deduction_amount as number, approval_status: 'CONFIRMED', approved_by: ME, created_at: stamp(), updated_at: stamp(),
        sale: { crop_cycle_id: sale.crop_cycle_id, sold_at: sale.sold_at, sales_amount: sale.sales_amount },
      })
      fake.settlements.push(st)
      return finish(201, row(st))
    }

    // ---- settlement cancel ----------------------------------------------------------------------------------------------
    const mCancel = /^\/settlements\/([^/]+)\/cancel$/.exec(path)
    if (req.method() === 'POST' && mCancel) {
      const st = fake.settlements.find((s) => s.settlement_log_id === mCancel[1])
      if (!st) return fail(route, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다'))
      if (!has(st.approval_status === 'CONFIRMED' ? 'SETTLEMENT_CANCEL' : 'SETTLEMENT_CONFIRM')) return denied(route)
      if (opts.prep) return prepRefused()
      if (blank(body.reason)) return fail(route, err(400, 'VALIDATION_FAILED', '사유를 입력해 주세요', fe('reason', 'required', '취소 사유는 필수입니다')))
      if (closed(st.sale.sold_at)) return fail(route, err(409, 'CLOSED_PERIOD', '마감된 기간입니다'))
      if (st.approval_status === 'CANCELLED') return fail(route, err(409, 'INVALID_STATE_TRANSITION', '이미 취소된 정산입니다'))
      if (live(st.settlement_log_id).length > 0) return fail(route, err(409, 'CONFLICT', '입금 기록이 있는 정산은 취소할 수 없습니다. 입금을 먼저 취소하세요.'))
      st.approval_status = 'CANCELLED'
      st.updated_at = stamp()
      return finish(200, row(st))
    }

    // ---- payments -------------------------------------------------------------------------------------------------------
    const mPays = /^\/settlements\/([^/]+)\/payments$/.exec(path)
    if (req.method() === 'POST' && mPays) {
      if (!has('SETTLEMENT_CREATE')) return denied(route)
      if (opts.prep) return prepRefused()
      const st = fake.settlements.find((s) => s.settlement_log_id === mPays[1])
      if (!st) return fail(route, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다'))
      const f: Array<{ field: string; code: string; message: string }> = []
      if (typeof body.paid_amount !== 'number' || body.paid_amount <= 0) f.push({ field: 'paid_amount', code: 'invalid', message: '입금액은 0보다 커야 합니다' })
      if (typeof body.paid_at !== 'string' || !/^\d{4}-\d{2}-\d{2}/.test(body.paid_at)) f.push({ field: 'paid_at', code: 'invalid', message: '입금일을 확인해 주세요' })
      if (blank(body.payment_method)) f.push({ field: 'payment_method', code: 'required', message: '결제수단은 필수입니다' })
      if (f.length > 0) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', f))
      if (closed(String(body.paid_at))) return fail(route, err(409, 'CLOSED_PERIOD', '마감된 기간입니다'))
      if (st.approval_status !== 'CONFIRMED') return fail(route, err(409, 'INVALID_STATE_TRANSITION', `확정된 정산에만 입금을 기록할 수 있습니다(현재 ${st.approval_status}).`))
      if (live(st.settlement_log_id).some((p) => p.paid_amount === body.paid_amount && p.paid_at === String(body.paid_at).slice(0, 10) && p.payment_method === String(body.payment_method).trim() && p.created_at.startsWith('2027-05-10')))
        return fail(route, err(409, 'CONFLICT', '같은 금액·입금일·방법의 입금이 방금 기록되었습니다. 중복 입력이면 다시 보내지 마세요.'))
      const p = pay(`c0000000-0000-4000-8000-${String(++seq).padStart(12, '0')}`, st.settlement_log_id, body.paid_amount as number, String(body.paid_at).slice(0, 10), String(body.payment_method).trim(), stamp())
      fake.payments.push(p)
      return finish(201, paymentOut(p, st))
    }
    const mPay = /^\/payments\/([^/]+)(\/cancel)?$/.exec(path)
    if (write && mPay) {
      const p = fake.payments.find((x) => x.payment_log_id === mPay[1])
      if (!has('SETTLEMENT_CREATE')) return denied(route)
      if (opts.prep) return prepRefused()
      if (!p) return fail(route, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다'))
      const st = fake.settlements.find((s) => s.settlement_log_id === p.settlement_log_id)!
      if (blank(body.reason)) return fail(route, err(400, 'VALIDATION_FAILED', '사유를 입력해 주세요', fe('reason', 'required', '사유는 필수입니다')))
      if (mPay[2]) {
        if (closed(p.paid_at)) return fail(route, err(409, 'CLOSED_PERIOD', '마감된 기간입니다'))
        if (p.cancelled_at) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '이미 취소된 입금입니다'))
        p.cancelled_at = stamp()
        p.cancelled_by = ME
        p.cancel_reason = String(body.reason)
        p.updated_at = p.cancelled_at
        return finish(200, paymentOut(p, st))
      }
      if (req.method() !== 'PATCH') return fail(route, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다'))
      if (typeof body.expected_updated_at !== 'string') return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', fe('expected_updated_at', 'required', '수정 기준 시각이 필요합니다')))
      const f: Array<{ field: string; code: string; message: string }> = []
      if ('paid_amount' in body && (typeof body.paid_amount !== 'number' || body.paid_amount <= 0)) f.push({ field: 'paid_amount', code: 'invalid', message: '입금액은 0보다 커야 합니다' })
      if (f.length > 0) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', f))
      if (!('paid_amount' in body || 'paid_at' in body || 'payment_method' in body)) return fail(route, err(400, 'VALIDATION_FAILED', '바뀐 값이 없습니다', fe('paid_amount', 'no_change', '수정할 값을 바꿔 주세요')))
      if (closed(p.paid_at) || (typeof body.paid_at === 'string' && closed(body.paid_at))) return fail(route, err(409, 'CLOSED_PERIOD', '마감된 기간입니다'))
      if (p.cancelled_at) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '취소된 입금은 수정할 수 없습니다'))
      if (body.expected_updated_at !== p.updated_at) return fail(route, err(409, 'CONCURRENT_UPDATE', '다른 곳에서 먼저 수정되었습니다'))
      if (typeof body.paid_amount === 'number') p.paid_amount = body.paid_amount
      if (typeof body.paid_at === 'string') p.paid_at = body.paid_at.slice(0, 10)
      if (typeof body.payment_method === 'string') p.payment_method = body.payment_method.trim()
      p.updated_at = stamp()
      return finish(200, paymentOut(p, st))
    }
    return json(route, 404, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다').body)
  })
  return fake
}
