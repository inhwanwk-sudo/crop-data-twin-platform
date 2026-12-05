// Network-boundary fake of the profit and dashboard API for the MOCK-mode E2E of WO-325 (SCR-PROFIT-01 profit detail, SCR-HOME-PC-01 home dashboard).
// Shapes follow API spec Core v1.26 section 13 and the REAL backend of WO-308 (profit-summary: both bases in one view, subsidy_breakdown, breakeven_*,
// target_gap, confirmation_status/label, data_notice, loss_factors always []) and WO-309 (dashboard/metrics: keys of a view the role does not hold are ABSENT;
// dashboard/worker: money-free). Permission rules mirror the seed: PROFIT_VIEW = FARM_OWNER, FARM_MANAGER, SALES_MANAGER, ACCOUNT_MANAGER; the worker
// dashboard needs WORK_LOG_VIEW; /approvals/pending needs SALES_VIEW. Everything else is 403 and a 403 body carries no money key.
// MOCK: nothing here is the real backend; the real-backend run is real/profit.real.ts (driven outside the repository, see RESULT-WO-325).
import type { Page, Route } from '@playwright/test'
import { installFakeBackend, type RoleCode } from '../../menu/support/fakeBackend'
import { SEED_PERMISSIONS } from '../../menu/support/seedPermissions'

export type { RoleCode }
export const NOW_ISO = '2027-05-10T10:00:00+09:00'
export const FULL = '2027-A01-RICE-KOS-TG-0001' // partly confirmed, targets set, subsidies of all three kinds
export const EMPTY = '2027-A02-RICE-KOS-TG-0001' // no cost and no sales (NO_DATA)
export const COSTONLY = '2027-A03-RICE-KOS-TG-0001' // cost only (NO_SALES): rate null, breakeven unavailable
export const DONE = '2026-A01-RICE-KOS-TG-0001' // every sale settled (CONFIRMED), no target
export const S1 = '90000000-0000-4000-8000-000000000001'

type Basis = 'CASH' | 'MANAGEMENT'
interface Fig {
  cost: number
  sales: number
  other: number
  asset: number
  net: number
  rate: number | null
  be?: { qty: number; price: number; unit: number } | null
}
const FIG: Record<string, Record<Basis, Fig>> = {
  [FULL]: {
    CASH: { cost: 4_000_000, sales: 9_000_000, other: 300_000, asset: 500_000, net: 5_300_000, rate: 58.9, be: { qty: 1_777.78, price: 1_052.63, unit: 2_250 } },
    MANAGEMENT: { cost: 5_200_000, sales: 9_000_000, other: 300_000, asset: 500_000, net: 4_100_000, rate: 45.6, be: { qty: 2_311.11, price: 1_368.42, unit: 2_250 } },
  },
  [EMPTY]: {
    CASH: { cost: 0, sales: 0, other: 0, asset: 0, net: 0, rate: null },
    MANAGEMENT: { cost: 0, sales: 0, other: 0, asset: 0, net: 0, rate: null },
  },
  [COSTONLY]: {
    CASH: { cost: 700_000, sales: 0, other: 0, asset: 0, net: -700_000, rate: null },
    MANAGEMENT: { cost: 900_000, sales: 0, other: 0, asset: 0, net: -900_000, rate: null },
  },
  [DONE]: {
    CASH: { cost: 2_000_000, sales: 6_000_000, other: 0, asset: 0, net: 4_000_000, rate: 66.7, be: { qty: 800, price: 666.67, unit: 2_500 } },
    MANAGEMENT: { cost: 2_500_000, sales: 6_000_000, other: 0, asset: 0, net: 3_500_000, rate: 58.3, be: { qty: 1_000, price: 833.33, unit: 2_500 } },
  },
}
// [status, label, live sales, confirmed sales, settled sales]
const STATUS: Record<string, [string, string, number, number, number]> = {
  [FULL]: ['PARTIALLY_CONFIRMED', '예상손익(부분확정)', 3, 2, 1],
  [EMPTY]: ['PROVISIONAL', '예상손익', 0, 0, 0],
  [COSTONLY]: ['PROVISIONAL', '예상손익', 0, 0, 0],
  [DONE]: ['CONFIRMED', '확정', 2, 2, 2],
}
const NOTICE: Record<string, { code: string; message: string } | null> = {
  [FULL]: null,
  [EMPTY]: { code: 'NO_DATA', message: '비용과 판매 데이터가 없습니다' },
  [COSTONLY]: { code: 'NO_SALES', message: '판매 데이터가 없습니다. 판매가 등록되면 손익이 계산됩니다' },
  [DONE]: null,
}
export const REASONS: Record<string, string> = {
  NO_CONFIRMED_SALES: '확정된 판매가 없어 손익분기를 계산할 수 없습니다',
  ZERO_QTY: '확정 판매수량이 0이라 손익분기를 계산할 수 없습니다',
  NO_COST: '총비용이 0 이하라 손익분기를 계산할 수 없습니다',
  NON_POSITIVE_PRICE: '실현 단가가 0 이하라 손익분기 수량을 계산할 수 없습니다',
}

const view = (cycle: string, basis: Basis) => {
  const f = FIG[cycle][basis]
  const be = f.be
  const reason = be ? null : 'NO_CONFIRMED_SALES'
  const hasTarget = cycle === FULL
  return {
    basis,
    total_cost_amount: f.cost,
    total_sales_amount: f.sales,
    other_income_amount: f.other,
    asset_investment_amount: f.asset,
    net_profit_amount: f.net,
    profit_rate_pct: f.rate,
    profit_rate_reason: f.rate === null ? 'NO_SALES' : null,
    breakeven_qty_kg: be ? be.qty : null,
    breakeven_price_per_kg: be ? be.price : null,
    realized_unit_price: be ? be.unit : null,
    breakeven_unavailable_reason: reason,
    breakeven_unavailable_message: reason ? REASONS[reason] : null,
    target_gap: hasTarget
      ? {
          status: 'SET',
          harvest: { target_qty_kg: 3000, actual_qty_kg: 3800, gap_qty_kg: 800, gap_pct: 26.7 },
          profit: { target_amount: 5_000_000, actual_amount: f.net, gap_amount: f.net - 5_000_000, gap_pct: Math.round(((f.net - 5_000_000) / 5_000_000) * 1000) / 10 },
        }
      : {
          status: 'TARGET_NOT_SET',
          harvest: { target_qty_kg: null, actual_qty_kg: 0, gap_qty_kg: null, gap_pct: null },
          profit: { target_amount: null, actual_amount: f.net, gap_amount: null, gap_pct: null },
          message: '목표 미설정',
        },
  }
}

export interface FakeProfitOptions {
  role: RoleCode
  /** Pending approvals answered by /approvals/pending (default: by role). */
  approvals?: Array<Record<string, unknown>>
}
export interface FakeProfit {
  calls: string[]
  urls: string[]
  /** Raw JSON text of every answered profit / dashboard / approvals call (money-key checks). */
  bodies: string[]
  /** Next /profit-summary GET answers this status (one shot). */
  failNextRead: number | null
  /** Next recalculate answers this status (one shot). */
  failNextRecalc: number | null
  /** Next /dashboard/metrics answers 500 (one shot). */
  failNextMetrics: boolean
  /** Next /approvals/pending answers 500 (one shot). */
  failNextApprovals: boolean
  /** Milliseconds recalculate answers late. */
  recalcDelayMs: number
  recalcCount: number
  /** loss_factors the profit read returns: [] without Extended rows, the 5-key object (WO-407 shape) with them. */
  lossFactors: unknown
}

const err = (status: number, code: string, message: string) => ({ status, body: { error_code: code, message, field_errors: [], correlation_id: 'fake-' + code.toLowerCase() } })
/** The server's loss_factors object (WO-407; QA-D-088): quantities in kg, amounts as Decimal strings (JSON), the disaster estimate flagged. */
export const LOSS_OBJECT = { storage_loss_qty: '50.000', storage_loss_amount: '62197.50', unit_cost_per_kg: '1243.95', disaster_estimated_loss_amount: '250000', disaster_is_estimate: true }
export const PERMISSION_DENIED = err(403, 'PERMISSION_DENIED', '권한이 없습니다')

const OPS = { today_plan_count: 2, delayed_plan_count: 1, open_plan_count: 6, work_log_count: 14 }
const rollup = (name: string | null, key: string, type: string, n: number, f: number) => ({
  group_key: key, group_type: type, name, cycle_count: n,
  total_cost_amount: 4_000_000 * f, total_sales_amount: 9_000_000 * f, other_income_amount: 300_000 * f, asset_investment_amount: 500_000 * f,
  net_profit_amount: 5_300_000 * f, profit_rate_pct: 58.9, settled_amount: 6_000_000 * f, received_amount: 4_000_000 * f, outstanding_amount: 2_000_000 * f,
  confirmation_status: 'PARTIALLY_CONFIRMED', confirmation_label: '예상손익(부분확정)',
  plan_total_count: 10 * f, plan_completed_count: 4 * f, plan_delayed_count: 1 * f, work_log_count: 7 * f,
})
const FINANCE_KEYS = ['total_sales_amount', 'other_income_amount', 'asset_investment_amount', 'net_profit_amount', 'profit_rate_pct', 'confirmation_status', 'confirmation_label', 'settled_amount', 'received_amount', 'outstanding_amount']
const OPS_KEYS = ['plan_total_count', 'plan_completed_count', 'plan_delayed_count', 'work_log_count']
const ROLE_VIEWS: Record<string, string[]> = {
  FARM_OWNER: ['FINANCE', 'COST', 'OPERATIONS', 'APPROVALS'], FARM_MANAGER: ['COST', 'OPERATIONS'], SALES_MANAGER: ['FINANCE', 'COST'], ACCOUNT_MANAGER: ['FINANCE', 'COST'],
}
const ROLE_NAME: Record<string, string> = { FARM_OWNER: 'OWNER', FARM_MANAGER: 'MANAGER', SALES_MANAGER: 'SALES', ACCOUNT_MANAGER: 'ACCOUNTING' }
function project(row: Record<string, unknown>, views: string[]) {
  const keep = new Set(['group_key', 'group_type', 'name', 'cycle_count'])
  if (views.includes('COST') || views.includes('FINANCE')) keep.add('total_cost_amount')
  if (views.includes('FINANCE')) FINANCE_KEYS.forEach((k) => keep.add(k))
  if (views.includes('OPERATIONS')) OPS_KEYS.forEach((k) => keep.add(k))
  return Object.fromEntries(Object.entries(row).filter(([k]) => keep.has(k)))
}

export async function installFakeProfit(page: Page, opts: FakeProfitOptions): Promise<FakeProfit> {
  await page.clock.setFixedTime(new Date(NOW_ISO))
  await installFakeBackend(page, { role: opts.role })
  const perms = new Set(SEED_PERMISSIONS[opts.role] ?? [])
  const has = (c: string) => perms.has(c)
  const fake: FakeProfit = {
    calls: [], urls: [], bodies: [], failNextRead: null, failNextRecalc: null, failNextMetrics: false, failNextApprovals: false, recalcDelayMs: 0, recalcCount: 0, lossFactors: [],
  }
  const json = (route: Route, status: number, body: unknown) => {
    fake.bodies.push(JSON.stringify(body))
    return route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
  }
  const fail = (route: Route, e: { status: number; body: unknown }) => json(route, e.status, e.body)
  const stamp = { v: 0 }

  await page.route(/\/api\/v1\/(crop-cycles|dashboard|approvals)/, async (route) => {
    const req = route.request()
    const url = new URL(req.url())
    const path = url.pathname.replace('/api/v1', '')
    const key = `${req.method()} ${path}`
    fake.calls.push(key)
    fake.urls.push(url.pathname + url.search)

    if (req.method() === 'GET' && path === '/crop-cycles') {
      if (!has('CROP_CYCLE_VIEW')) return fail(route, PERMISSION_DENIED)
      return json(route, 200, { items: [FULL, EMPTY, COSTONLY, DONE].map((c) => ({ crop_cycle_id: c, status: 'IN_PROGRESS' })) })
    }

    const mp = /^\/crop-cycles\/([^/]+)\/profit-summary(\/recalculate)?$/.exec(path)
    if (mp) {
      const recalc = Boolean(mp[2])
      if (!has('PROFIT_VIEW')) return fail(route, PERMISSION_DENIED)
      const cycle = decodeURIComponent(mp[1])
      if (!FIG[cycle]) return fail(route, err(404, 'NOT_FOUND', '작형을 찾을 수 없습니다'))
      const basis = (url.searchParams.get('basis') ?? url.searchParams.get('profit_basis') ?? 'MANAGEMENT') as Basis
      if (recalc) {
        fake.recalcCount += 1
        if (fake.recalcDelayMs > 0) await new Promise((r) => setTimeout(r, fake.recalcDelayMs))
        if (fake.failNextRecalc !== null) {
          const s = fake.failNextRecalc
          fake.failNextRecalc = null
          return fail(route, err(s, 'INTERNAL_ERROR', '재계산에 실패했습니다'))
        }
        stamp.v += 1
      } else if (fake.failNextRead !== null) {
        const s = fake.failNextRead
        fake.failNextRead = null
        return fail(route, err(s, 'INTERNAL_ERROR', '서버 오류'))
      }
      const [status, label, sales, confirmed, settled] = STATUS[cycle]
      const f = FIG[cycle]
      return json(route, 200, {
        crop_cycle_id: cycle,
        profit_basis: basis,
        ...view(cycle, basis),
        subsidy_breakdown: cycle === FULL ? { operating_offset_amount: 200_000, income_offset_amount: 300_000, asset_investment_amount: 500_000 } : { operating_offset_amount: 0, income_offset_amount: 0, asset_investment_amount: 0 },
        confirmation_status: status,
        confirmation_label: label,
        sales_count: sales,
        confirmed_sales_count: confirmed,
        settled_sales_count: settled,
        settled_amount: settled > 0 ? 6_000_000 : 0,
        received_amount: settled > 0 ? 4_000_000 : 0,
        outstanding_amount: settled > 0 ? 2_000_000 : 0,
        data_notice: NOTICE[cycle],
        loss_factors: fake.lossFactors,
        by_basis: { CASH: view(cycle, 'CASH'), MANAGEMENT: view(cycle, 'MANAGEMENT') },
        basis_comparison: { cost_difference_amount: f.MANAGEMENT.cost - f.CASH.cost, net_profit_difference_amount: f.CASH.net - f.MANAGEMENT.net },
        calculated_at: `2027-05-10T01:00:${String(10 + stamp.v).padStart(2, '0')}+00:00`,
      })
    }

    if (req.method() === 'GET' && path === '/dashboard/metrics') {
      if (!has('PROFIT_VIEW')) return fail(route, PERMISSION_DENIED)
      if (fake.failNextMetrics) {
        fake.failNextMetrics = false
        return fail(route, err(500, 'INTERNAL_ERROR', '서버 오류'))
      }
      const views = ROLE_VIEWS[opts.role] ?? []
      const scope = url.searchParams.get('scope') ?? 'farm_business'
      const year = Number(url.searchParams.get('period') ?? 2027)
      const k = year === 2027 ? 1 : 0.5
      const whole = rollup(null, 'farm-1', 'farm_business', 3, k)
      const groups =
        scope === 'field'
          ? [rollup('A01 필지', 'f-1', 'field', 2, k * 0.75), rollup('A02 필지', 'f-2', 'field', 1, k * 0.25)]
          : scope === 'crop'
            ? [rollup('벼', 'c-1', 'crop', 3, k)]
            : [whole]
      const out: Record<string, unknown> = {
        farm_business_id: 'farm-1', scope, period: year, basis: url.searchParams.get('basis') ?? 'MANAGEMENT',
        role_view: ROLE_NAME[opts.role], views: [...views].sort(), cycle_count: 3,
        totals: Object.fromEntries(Object.entries(project(whole, views)).filter(([key2]) => !['group_key', 'group_type', 'name'].includes(key2))),
        groups: groups.map((g) => project(g, views)),
      }
      if (views.includes('OPERATIONS')) out.operations = OPS
      if (views.includes('APPROVALS')) out.approvals = { pending_sales_confirm_count: 1, pending_settlement_count: 1 }
      if (views.includes('FINANCE')) out.extended = { loss_factors: [] }
      return json(route, 200, out)
    }

    if (req.method() === 'GET' && path === '/dashboard/worker') {
      if (!has('WORK_LOG_VIEW')) return fail(route, PERMISSION_DENIED)
      return json(route, 200, {
        role_view: 'WORKER',
        cycles: [{ crop_cycle_id: FULL, field_id: 'f-1', field_name: 'A01 필지', crop_name: '벼', status: 'IN_PROGRESS' }],
        plans: [
          { work_plan_id: 'p1', crop_cycle_id: FULL, planned_date: '2027-05-10', status: 'PLANNED', work_code: 'WC-WEED', work_name: '제초', target_quantity: 1, target_unit: 'ha' },
          { work_plan_id: 'p2', crop_cycle_id: FULL, planned_date: '2027-05-12', status: 'PLANNED', work_code: 'WC-IRRIG', work_name: '물대기', target_quantity: null, target_unit: null },
        ],
        today_plans: [{ work_plan_id: 'p1', crop_cycle_id: FULL, planned_date: '2027-05-10', status: 'PLANNED', work_code: 'WC-WEED', work_name: '제초', target_quantity: 1, target_unit: 'ha' }],
        today_plan_count: 1,
        my_work_log_count: 5,
      })
    }

    if (req.method() === 'GET' && path === '/approvals/pending') {
      if (!has('SALES_VIEW')) return fail(route, PERMISSION_DENIED)
      if (fake.failNextApprovals) {
        fake.failNextApprovals = false
        return fail(route, err(500, 'INTERNAL_ERROR', '서버 오류'))
      }
      const sale = { type: 'SALES_CONFIRM', target_id: S1, title: '판매 확정 대기 - 무안농협 1000', crop_cycle_id: FULL, requested_at: '2027-05-09T01:00:00+00:00', requested_by: 'u2' }
      const settle = { type: 'SETTLEMENT_CONFIRM', target_id: S1, title: '정산 확정 대기 - 대구청과 500', crop_cycle_id: FULL, requested_at: '2027-05-09T02:00:00+00:00', requested_by: 'u2' }
      const byRole: Record<string, Array<Record<string, unknown>>> = { FARM_OWNER: [sale, settle], FARM_MANAGER: [], SALES_MANAGER: [sale], ACCOUNT_MANAGER: [settle] }
      const items = opts.approvals ?? byRole[opts.role] ?? []
      return json(route, 200, { items, total: items.length, limit: 100, offset: 0 })
    }
    return route.fallback()
  })
  return fake
}

/** Money-looking keys (any depth) of the recorded JSON bodies: the FIELD_WORKER exposure check. */
export function moneyKeysOf(bodies: string[]): string[] {
  const re = /(price|cost|revenue|paid|profit|amount|rate_pct|sales|settled|received|outstanding|breakeven)/i
  const found = new Set<string>()
  const walk = (n: unknown) => {
    if (Array.isArray(n)) n.forEach(walk)
    else if (n && typeof n === 'object') {
      for (const [k, v] of Object.entries(n as Record<string, unknown>)) {
        if (re.test(k) && !/(_ids?$|^work_)/.test(k)) found.add(k)
        walk(v)
      }
    }
  }
  bodies.forEach((b) => walk(JSON.parse(b)))
  return [...found]
}
