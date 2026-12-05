// Network-boundary fake of the cost API for the MOCK-mode E2E of WO-321 (SCR-COST-01/02, FR-COST-01~09, FR-EQUIP-03 and the SCR-COST-01 halves of
// FR-MATERIAL-03 / FR-LABOR-02 / FR-LABOR-03 / FR-EQUIP-02). It follows API spec Core v1.26 section 9 and the REAL backend answers recorded in
// RESULT-WO-301 / RESULT-WO-302 (WO-316 qa-reviewed):
//  - GET /cost-logs  {items,total,limit,offset}; row = cost_log_id, crop_cycle_id, cost_category, cost_detail_code(_id/_name), cost_origin, recognition_basis,
//    allocation_basis, allocation_group_id, amount, subsidy_type_code, subsidy_name, equipment_code_id, incurred_date, is_manual, editable, is_cancelled, updated_at
//  - GET /cost-logs/summary  total by basis (ADR-0098 inclusion table), by_category, cash/management totals, difference, subsidy_breakdown (apart)
//  - POST/PATCH/cancel /cost-logs, POST/PUT/cancel /cost-logs/allocations, POST /cost-logs/subsidies are money endpoints: Idempotency-Key required (400),
//    same key + same body replays the stored answer, same key + other body 409 IDEMPOTENCY_CONFLICT, a new key for the same business content 409 CONFLICT,
//    closed month 409 CLOSED_PERIOD, automatic / allocated rows 409 INVALID_STATE_TRANSITION, FIELD_WORKER 403 (amount keys never answered), subsidy = FARM_OWNER only.
// MOCK: nothing here is the real backend; the real-backend run is tests/frontend/e2e/cost/real.
import type { Page, Route } from '@playwright/test'
import { installFakeBackend, type FakeMembership, type RoleCode } from '../../menu/support/fakeBackend'
import { SEED_PERMISSIONS } from '../../menu/support/seedPermissions'

export type { RoleCode }

export const C1 = '2027-A01-RICE-KOS-TG-0001'
export const C2 = '2027-A02-RICE-KOS-TG-0001'
export const C3 = '2027-A03-GARL-SEO-TG-0001'
export const LEASED_CYCLES = new Set([C2])

const CAT = '90000000-0000-4000-8000-000000000001'
const EQ_CAT = '90000000-0000-4000-8000-000000000002'
const did = (n: number) => `91000000-0000-4000-8000-${String(n).padStart(12, '0')}`
// [id, code, name, parent code]
export const COST_DETAILS: Array<[string, string, string, string | null]> = [
  [did(1), 'MATERIAL', '자재비', null],
  [did(2), 'LABOR', '인건비', null],
  [did(3), 'EQUIPMENT', '장비비', null],
  [did(4), 'POST_HARVEST', '수확후관리비', null],
  [did(5), 'LOGISTICS', '유통비', null],
  [did(6), 'ETC', '기타비용', null],
  [did(11), 'FERTILIZER_COST', '비료비', 'MATERIAL'],
  [did(12), 'LABOR_COST', '인건비', 'LABOR'],
  [did(13), 'EQUIPMENT_COST', '장비비', 'EQUIPMENT'],
  [did(14), 'DRYING_COST', '건조비', 'POST_HARVEST'],
  [did(15), 'TRANSPORT_COST', '운송비', 'LOGISTICS'],
  [did(16), 'OTHER_COST', '기타비용', 'ETC'],
  [did(17), 'WATER_COST', '관수비', 'ETC'],
  [did(18), 'LAND_RENT_COST', '임차료(농지)', 'ETC'],
  [did(21), 'DEPRECIATION_COST', '감가상각비', 'EQUIPMENT_COST'],
  [did(22), 'FUEL_COST', '연료비', 'EQUIPMENT_COST'],
  [did(23), 'REPAIR_COST', '수리비', 'EQUIPMENT_COST'],
  [did(24), 'INSURANCE_COST', '보험료', 'EQUIPMENT_COST'],
  [did(25), 'EQUIPMENT_RENTAL_COST', '임차료', 'EQUIPMENT_COST'],
]
export const D = (code: string) => COST_DETAILS.find((d) => d[1] === code)![0]
const nameOf = (id: string) => COST_DETAILS.find((d) => d[0] === id)?.[2] ?? null
const codeOf = (id: string) => COST_DETAILS.find((d) => d[0] === id)?.[1] ?? null
const rootOf = (code: string): string => {
  const row = COST_DETAILS.find((d) => d[1] === code)!
  return row[3] === null ? row[1] : rootOf(row[3])
}
const EQ_TYPES: Array<[string, string, string, string | null]> = [
  ['92000000-0000-4000-8000-000000000001', 'COMMON', '공통 장비', null],
  ['92000000-0000-4000-8000-000000000002', 'TRACTOR', '트랙터', '92000000-0000-4000-8000-000000000001'],
  ['92000000-0000-4000-8000-000000000003', 'DRONE', '드론', '92000000-0000-4000-8000-000000000001'],
]
export const TRACTOR_ID = EQ_TYPES[1][0]

export interface FRow {
  cost_log_id: string
  crop_cycle_id: string
  cost_category: string
  cost_detail_code_id: string
  cost_origin: 'DIRECT' | 'ALLOCATED'
  recognition_basis: 'CASH' | 'MANAGEMENT'
  allocation_basis: string | null
  allocation_group_id: string | null
  amount: number
  subsidy_type_code: string | null
  subsidy_name: string | null
  source_table: string | null
  equipment_code_id: string | null
  incurred_date: string
  cancelled: boolean
  cancel_reason: string | null
  updated_at: string
}

const rid = (n: number) => `c0000000-0000-4000-8000-${String(n).padStart(12, '0')}`
export const R_MANUAL = rid(1) // C1 OTHER_COST 100,000 2027-05-10 (manual, MANAGEMENT)
export const R_AUTO_MAT = rid(2) // C1 FERTILIZER_COST 50,000 management (input_usage)
export const R_AUTO_PURCHASE = rid(3) // C1 FERTILIZER_COST 70,000 CASH (material_stock_txn)
export const R_AUTO_LABOR = rid(4) // C1 LABOR_COST 80,000 management (labor_usage)
export const R_AUTO_EQUIP = rid(5) // C1 EQUIPMENT_COST 30,000 (equipment_usage)
export const R_ALLOC_1 = rid(6) // group G1, C1 share 60,000
export const R_ALLOC_2 = rid(7) // group G1, C2 share 40,000
export const R_SUBSIDY = rid(8) // C1 subsidy OPERATING_OFFSET 20,000
export const R_CLOSED = rid(9) // C1 OTHER_COST 10,000 2027-04-15 (closed month 2027-04)
export const R_DEPR = rid(10) // C1 DEPRECIATION_COST 120,000 (management only), tractor
export const R_RENT = rid(11) // C1 EQUIPMENT_RENTAL_COST 45,000, tractor
export const G1 = 'd0000000-0000-4000-8000-000000000001'
export const CLOSED_MONTH = '2027-04'

const T0 = '2027-05-10T01:00:00+00:00'
export function seedRows(): FRow[] {
  const base = { cost_origin: 'DIRECT' as const, recognition_basis: 'MANAGEMENT' as const, allocation_basis: null, allocation_group_id: null, subsidy_type_code: null, subsidy_name: null, source_table: null, equipment_code_id: null, cancelled: false, cancel_reason: null, updated_at: T0 }
  return [
    { ...base, cost_log_id: R_MANUAL, crop_cycle_id: C1, cost_category: 'ETC', cost_detail_code_id: D('OTHER_COST'), amount: 100000, incurred_date: '2027-05-10' },
    { ...base, cost_log_id: R_AUTO_MAT, crop_cycle_id: C1, cost_category: 'MATERIAL', cost_detail_code_id: D('FERTILIZER_COST'), amount: 50000, incurred_date: '2027-05-09', source_table: 'input_usage' },
    { ...base, cost_log_id: R_AUTO_PURCHASE, crop_cycle_id: C1, cost_category: 'MATERIAL', cost_detail_code_id: D('FERTILIZER_COST'), amount: 70000, incurred_date: '2027-05-02', recognition_basis: 'CASH', source_table: 'material_stock_txn' },
    { ...base, cost_log_id: R_AUTO_LABOR, crop_cycle_id: C1, cost_category: 'LABOR', cost_detail_code_id: D('LABOR_COST'), amount: 80000, incurred_date: '2027-05-09', source_table: 'labor_usage' },
    { ...base, cost_log_id: R_AUTO_EQUIP, crop_cycle_id: C1, cost_category: 'EQUIPMENT', cost_detail_code_id: D('EQUIPMENT_COST'), amount: 30000, incurred_date: '2027-05-09', source_table: 'equipment_usage' },
    { ...base, cost_log_id: R_ALLOC_1, crop_cycle_id: C1, cost_category: 'ETC', cost_detail_code_id: D('WATER_COST'), cost_origin: 'ALLOCATED', allocation_basis: 'AREA', allocation_group_id: G1, amount: 60000, incurred_date: '2027-05-05' },
    { ...base, cost_log_id: R_ALLOC_2, crop_cycle_id: C2, cost_category: 'ETC', cost_detail_code_id: D('WATER_COST'), cost_origin: 'ALLOCATED', allocation_basis: 'AREA', allocation_group_id: G1, amount: 40000, incurred_date: '2027-05-05' },
    { ...base, cost_log_id: R_SUBSIDY, crop_cycle_id: C1, cost_category: 'ETC', cost_detail_code_id: '', amount: 20000, incurred_date: '2027-05-06', subsidy_type_code: 'OPERATING_OFFSET', subsidy_name: '영농 자재 지원금' },
    { ...base, cost_log_id: R_CLOSED, crop_cycle_id: C1, cost_category: 'ETC', cost_detail_code_id: D('OTHER_COST'), amount: 10000, incurred_date: '2027-04-15' },
    { ...base, cost_log_id: R_DEPR, crop_cycle_id: C1, cost_category: 'EQUIPMENT', cost_detail_code_id: D('DEPRECIATION_COST'), amount: 120000, incurred_date: '2027-05-01', source_table: 'equipment_code', equipment_code_id: TRACTOR_ID },
    { ...base, cost_log_id: R_RENT, crop_cycle_id: C1, cost_category: 'EQUIPMENT', cost_detail_code_id: D('EQUIPMENT_RENTAL_COST'), amount: 45000, incurred_date: '2027-05-03', source_table: 'equipment_code', equipment_code_id: TRACTOR_ID },
  ]
}

export const err = (status: number, code: string, message: string, fields: Array<{ field: string; code: string; message: string }> = []) => ({
  status,
  body: { error_code: code, message, field_errors: fields, correlation_id: 'fake-' + code.toLowerCase() },
})
const fe = (field: string, code: string, message: string) => [{ field, code, message }]

const AMOUNT_KEYS = /(^amount$|_amount$|_total$|^holding_costs$|^subsidy_breakdown$|^by_category$)/
/** The real backend strips every money key for FIELD_WORKER (and this role gets 403 on the cost endpoints anyway). */
function stripMoney(v: unknown): unknown {
  if (Array.isArray(v)) return v.map(stripMoney)
  if (v && typeof v === 'object') return Object.fromEntries(Object.entries(v).filter(([k]) => !AMOUNT_KEYS.test(k)).map(([k, x]) => [k, stripMoney(x)]))
  return v
}

export interface FakeCostOptions {
  role: RoleCode
  permissions?: string[]
  memberships?: FakeMembership[]
  rows?: FRow[]
  /** The account type /auth/me reports (ADR-0179); default INDIVIDUAL_FARMER. FARM_STARTUP_PREP = preparation account. */
  businessType?: string
}
export interface FakeCost {
  rows: FRow[]
  /** `METHOD /path` of every request of this feature (ids kept). */
  calls: string[]
  /** Every request URL (path + query). */
  urls: string[]
  /** Write requests in order: method, path, Idempotency-Key and parsed body. */
  writes: Array<{ method: string; path: string; key: string | null; body: Record<string, unknown> }>
  /** Months (YYYY-MM) that are closed: any write dated in them is 409 CLOSED_PERIOD. */
  closedMonths: Set<string>
  /** The next write fails once: 'lost' = the server stores it but the answer never arrives (network error), else the given standard error. */
  failNext: { status: number; body: unknown } | 'lost' | null
  /** Wait this long (ms) before answering a write: lets a test click twice while the first request is open. */
  writeDelayMs: number
  /** Number of rows ever created by a write (a replay does not create). */
  created: number
}

export async function installFakeCost(page: Page, opts: FakeCostOptions): Promise<FakeCost> {
  await installFakeBackend(page, { role: opts.role, memberships: opts.memberships, businessType: opts.businessType })
  const perms = new Set(opts.permissions ?? SEED_PERMISSIONS[opts.role] ?? [])
  if (opts.permissions) {
    await page.route('**/api/v1/auth/me', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          user: { app_user_id: '00000000-0000-4000-8000-0000000000f1', user_id: 'farmer01', display_name: '김농부', status: 'ACTIVE', primary_role_code: opts.role },
          global_permissions: [],
          memberships: [{ farm_business_id: 'farm-1', farm_name: '무안 영농조합 1농장', business_type: opts.businessType ?? 'INDIVIDUAL_FARMER', role_code: opts.role, data_scope: opts.role === 'FIELD_WORKER' ? 'ASSIGNED_FIELDS' : 'ALL_FARM', permissions: opts.permissions }],
        }),
      })
    })
  }
  const has = (c: string) => perms.has(c)
  const isOwner = opts.role === 'FARM_OWNER'
  const fw = opts.role === 'FIELD_WORKER'
  const fake: FakeCost = { rows: opts.rows ?? seedRows(), calls: [], urls: [], writes: [], closedMonths: new Set([CLOSED_MONTH]), failNext: null, writeDelayMs: 0, created: 0 }
  const json = (route: Route, status: number, body: unknown) => route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(fw ? stripMoney(body) : body) })
  const fail = (route: Route, e: { status: number; body: unknown }) => json(route, e.status, e.body)
  const denied = (route: Route) => fail(route, err(403, 'PERMISSION_DENIED', '권한이 없습니다'))
  const idem = new Map<string, { sig: string; status: number; body: unknown }>()
  let tick = 0
  let seq = 100
  const now = () => `2027-05-11T0${Math.min(9, ++tick)}:00:00+00:00`

  const present = (r: FRow) => {
    const manual = r.cost_origin === 'DIRECT' && (r.source_table === null || r.source_table === 'equipment_code')
    return {
      cost_log_id: r.cost_log_id,
      crop_cycle_id: r.crop_cycle_id,
      cost_category: r.cost_category,
      cost_detail_code_id: r.cost_detail_code_id || null, // a subsidy has no cost item (real backend answer)
      cost_detail_code: codeOf(r.cost_detail_code_id),
      cost_detail_name: nameOf(r.cost_detail_code_id),
      cost_origin: r.cost_origin,
      recognition_basis: r.recognition_basis,
      allocation_basis: r.allocation_basis,
      allocation_group_id: r.allocation_group_id,
      amount: r.amount,
      subsidy_type_code: r.subsidy_type_code,
      subsidy_name: r.subsidy_name,
      source_table: r.source_table === 'equipment_code' ? null : r.source_table,
      source_id: null,
      equipment_code_id: r.equipment_code_id,
      incurred_date: r.incurred_date,
      is_manual: manual,
      editable: manual && !r.cancelled,
      is_cancelled: r.cancelled,
      cancelled_at: r.cancelled ? T0 : null,
      cancelled_by: null,
      cancel_reason: r.cancel_reason,
      created_at: T0,
      updated_at: r.updated_at,
    }
  }
  const included = (r: FRow, basis: 'CASH' | 'MANAGEMENT') => {
    if (r.cancelled || r.subsidy_type_code) return false
    if (r.source_table === 'labor_usage') return basis === 'MANAGEMENT'
    if (r.cost_category === 'MATERIAL') return r.recognition_basis === basis
    if (codeOf(r.cost_detail_code_id) === 'DEPRECIATION_COST') return basis === 'MANAGEMENT'
    return true
  }
  const LABOR_CASH = 30000 // labor_usage.cash_cost_amount of C1 (family labor is 0 in cash)
  const total = (cycle: string, basis: 'CASH' | 'MANAGEMENT') => {
    const mine = fake.rows.filter((r) => r.crop_cycle_id === cycle && included(r, basis))
    const byCat = new Map<string, number>()
    for (const r of mine) byCat.set(r.cost_category, (byCat.get(r.cost_category) ?? 0) + r.amount)
    if (basis === 'CASH' && cycle === C1) byCat.set('LABOR', (byCat.get('LABOR') ?? 0) + LABOR_CASH)
    const sum = [...byCat.values()].reduce((a, b) => a + b, 0)
    return { sum, byCat, count: mine.length }
  }
  const summary = (cycle: string, basis: 'CASH' | 'MANAGEMENT') => {
    const cash = total(cycle, 'CASH')
    const mgmt = total(cycle, 'MANAGEMENT')
    const chosen = basis === 'CASH' ? cash : mgmt
    const order = ['MATERIAL', 'LABOR', 'EQUIPMENT', 'POST_HARVEST', 'LOGISTICS', 'ETC']
    const sub: Record<string, number> = {}
    for (const r of fake.rows) if (r.crop_cycle_id === cycle && !r.cancelled && r.subsidy_type_code) sub[r.subsidy_type_code] = (sub[r.subsidy_type_code] ?? 0) + r.amount
    return {
      crop_cycle_id: cycle,
      basis,
      total_amount: chosen.sum,
      row_count: chosen.count,
      by_category: order.filter((c) => chosen.byCat.has(c)).map((c) => ({ cost_category: c, amount: chosen.byCat.get(c)! })),
      cash_total_amount: cash.sum,
      management_total_amount: mgmt.sum,
      difference_amount: mgmt.sum - cash.sum,
      subsidy_breakdown: sub,
      subsidy_total_amount: Object.values(sub).reduce((a, b) => a + b, 0),
    }
  }
  const group = (gid: string) => {
    const rs = fake.rows.filter((r) => r.allocation_group_id === gid)
    const first = rs[0]
    return {
      allocation_group_id: gid,
      cost_category: first.cost_category,
      cost_detail_code_id: first.cost_detail_code_id,
      cost_detail_code: codeOf(first.cost_detail_code_id),
      allocation_basis: first.allocation_basis,
      recognition_basis: first.recognition_basis,
      incurred_date: first.incurred_date,
      amount: rs.reduce((a, r) => a + r.amount, 0),
      live_amount: rs.filter((r) => !r.cancelled).reduce((a, r) => a + r.amount, 0),
      is_cancelled: rs.every((r) => r.cancelled),
      updated_at: rs.map((r) => r.updated_at).sort().at(-1),
      items: rs.map(present),
    }
  }
  const monthOf = (d: string) => d.slice(0, 7)
  const closedFor = (...days: string[]) => days.some((d) => fake.closedMonths.has(monthOf(d)))
  const closedErr = err(409, 'CLOSED_PERIOD', '마감된 월의 기록입니다. 마감 해제(재오픈) 요청이 필요합니다.')
  const cents = (n: number) => Math.round(n * 100)
  const validAmount = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v) && v > 0 && v < 1e12 && Math.abs(cents(v) - v * 100) < 1e-6

  const handleWrite = (route: Route, method: string, path: string, body: Record<string, unknown>): { status: number; body: unknown } | null => {
    let m: RegExpExecArray | null
    if (path === '/cost-logs' && method === 'POST') {
      if (!has('COST_CREATE')) return err(403, 'PERMISSION_DENIED', '권한이 없습니다')
      const e: Array<{ field: string; code: string; message: string }> = []
      if (!validAmount(body.amount)) e.push(...fe('amount', 'invalid', '금액은 0보다 큰 숫자(소수 2자리까지)여야 합니다'))
      if (typeof body.incurred_date !== 'string') e.push(...fe('incurred_date', 'required', '발생일을 입력하세요'))
      if ('vat_amount' in body || 'tax_amount' in body) return err(400, 'VALIDATION_FAILED', '부가세 필드는 받지 않습니다', fe('vat_amount', 'extra_forbidden', '허용하지 않는 필드입니다'))
      if (e.length) return err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', e)
      const cycle = String(body.crop_cycle_id)
      const detail = String(body.cost_detail_code_id)
      const code = codeOf(detail)
      if (!code) return err(422, 'UNPROCESSABLE', '비용 항목 코드가 아닙니다', fe('cost_detail_code_id', 'invalid_value', '비용 항목 코드(COST_CATEGORY 상세)가 아닙니다'))
      if (code === 'LAND_RENT_COST' && !LEASED_CYCLES.has(cycle)) return err(422, 'UNPROCESSABLE', '임차료(LAND_RENT_COST)는 임대 필지의 작형에만 기록할 수 있습니다', fe('cost_detail_code_id', 'invalid_value', '임차료(LAND_RENT_COST)는 임대 필지의 작형에만 기록할 수 있습니다'))
      if (closedFor(String(body.incurred_date))) return closedErr
      const dup = fake.rows.find((r) => !r.cancelled && !r.subsidy_type_code && r.crop_cycle_id === cycle && r.cost_detail_code_id === detail && r.amount === body.amount && r.incurred_date === body.incurred_date && r.cost_origin === 'DIRECT')
      if (dup) return err(409, 'CONFLICT', '같은 작형·항목·금액·발생일의 비용이 이미 등록되어 있습니다. 중복 등록을 확인하세요.')
      const row: FRow = { cost_log_id: rid(++seq), crop_cycle_id: cycle, cost_category: rootOf(code), cost_detail_code_id: detail, cost_origin: 'DIRECT', recognition_basis: 'MANAGEMENT', allocation_basis: null, allocation_group_id: null, amount: body.amount as number, subsidy_type_code: null, subsidy_name: null, source_table: typeof body.equipment_code_id === 'string' ? 'equipment_code' : null, equipment_code_id: typeof body.equipment_code_id === 'string' ? body.equipment_code_id : null, incurred_date: String(body.incurred_date), cancelled: false, cancel_reason: null, updated_at: now() }
      fake.rows.push(row)
      fake.created += 1
      return { status: 201, body: present(row) }
    }
    if (path === '/cost-logs/subsidies' && method === 'POST') {
      if (!has('COST_CREATE')) return err(403, 'PERMISSION_DENIED', '권한이 없습니다')
      if (!isOwner) return err(403, 'PERMISSION_DENIED', '보조금은 농장 대표(FARM_OWNER)만 등록할 수 있습니다')
      const e: Array<{ field: string; code: string; message: string }> = []
      if (!['OPERATING_OFFSET', 'INCOME_OFFSET', 'ASSET_INVESTMENT'].includes(String(body.subsidy_type_code))) e.push(...fe('subsidy_type_code', 'invalid_value', '보조금 유형은 3종 중 하나입니다'))
      if (typeof body.subsidy_name !== 'string' || !body.subsidy_name.trim()) e.push(...fe('subsidy_name', 'required', '보조금 명칭을 입력하세요'))
      if (!validAmount(body.amount)) e.push(...fe('amount', 'invalid', '금액은 0보다 큰 숫자(소수 2자리까지)여야 합니다'))
      if (e.length) return err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', e)
      const day = typeof body.incurred_date === 'string' ? body.incurred_date : '2027-05-12'
      if (closedFor(day)) return closedErr
      const dup = fake.rows.find((r) => !r.cancelled && r.subsidy_type_code === body.subsidy_type_code && r.subsidy_name === body.subsidy_name && r.amount === body.amount && r.incurred_date === day && r.crop_cycle_id === body.crop_cycle_id)
      if (dup) return err(409, 'CONFLICT', '같은 작형·유형·명칭·금액·발생일의 보조금이 이미 등록되어 있습니다. 중복 등록을 확인하세요.')
      const row: FRow = { cost_log_id: rid(++seq), crop_cycle_id: String(body.crop_cycle_id), cost_category: 'ETC', cost_detail_code_id: '', cost_origin: 'DIRECT', recognition_basis: 'MANAGEMENT', allocation_basis: null, allocation_group_id: null, amount: body.amount as number, subsidy_type_code: String(body.subsidy_type_code), subsidy_name: String(body.subsidy_name), source_table: null, equipment_code_id: null, incurred_date: day, cancelled: false, cancel_reason: null, updated_at: now() }
      fake.rows.push(row)
      fake.created += 1
      return { status: 201, body: present(row) }
    }
    if (path === '/cost-logs/allocations' && method === 'POST') {
      if (!has('COST_CREATE')) return err(403, 'PERMISSION_DENIED', '권한이 없습니다')
      const targets = Array.isArray(body.target_crop_cycle_ids) ? (body.target_crop_cycle_ids as string[]) : []
      const shares = Array.isArray(body.allocated_amounts) ? (body.allocated_amounts as Array<{ crop_cycle_id: string; amount: number }>) : null
      const e: Array<{ field: string; code: string; message: string }> = []
      if (!validAmount(body.amount)) e.push(...fe('amount', 'invalid', '금액은 0보다 큰 숫자(소수 2자리까지)여야 합니다'))
      if (!['AREA', 'PERIOD', 'USAGE'].includes(String(body.allocation_basis))) e.push(...fe('allocation_basis', 'invalid_value', '배분 기준은 AREA, PERIOD, USAGE 중 하나입니다'))
      if (targets.length < 2) e.push(...fe('target_crop_cycle_ids', 'too_short', '대상 작형은 2개 이상이어야 합니다'))
      if (e.length) return err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', e)
      if (shares && shares.reduce((a, s) => a + cents(s.amount), 0) !== cents(body.amount as number)) return err(422, 'UNPROCESSABLE', '배분 합계가 금액과 다릅니다', fe('allocated_amounts', 'sum_mismatch', '배분 합계가 금액과 다릅니다'))
      const day = typeof body.incurred_date === 'string' ? body.incurred_date : '2027-05-12'
      if (closedFor(day)) return closedErr
      const detail = String(body.cost_detail_code_id)
      const dup = fake.rows.find((r) => !r.cancelled && r.allocation_group_id && r.cost_detail_code_id === detail && r.incurred_date === day && group(r.allocation_group_id).live_amount === body.amount)
      if (dup) return err(409, 'CONFLICT', '같은 대상·항목·발생일·기준·총액의 배분이 이미 있습니다. 중복 등록을 확인하세요.')
      const gid = `d0000000-0000-4000-8000-${String(++seq).padStart(12, '0')}`
      const stamp = now()
      for (const c of targets) {
        const share = shares?.find((s) => s.crop_cycle_id === c)?.amount ?? (body.amount as number) / targets.length
        fake.rows.push({ cost_log_id: rid(++seq), crop_cycle_id: c, cost_category: rootOf(codeOf(detail) ?? 'ETC'), cost_detail_code_id: detail, cost_origin: 'ALLOCATED', recognition_basis: 'MANAGEMENT', allocation_basis: String(body.allocation_basis), allocation_group_id: gid, amount: share, subsidy_type_code: null, subsidy_name: null, source_table: null, equipment_code_id: null, incurred_date: day, cancelled: false, cancel_reason: null, updated_at: stamp })
      }
      fake.created += 1
      return { status: 201, body: group(gid) }
    }
    if ((m = /^\/cost-logs\/allocations\/([^/]+)$/.exec(path)) && method === 'PUT') {
      if (!has('COST_CREATE')) return err(403, 'PERMISSION_DENIED', '권한이 없습니다')
      const gid = m[1]
      const rs = fake.rows.filter((r) => r.allocation_group_id === gid)
      if (rs.length === 0) return denied2()
      if (typeof body.reason !== 'string' || !body.reason.trim()) return err(400, 'VALIDATION_FAILED', '사유는 필수입니다', fe('reason', 'required', '사유(reason)는 필수입니다'))
      if (typeof body.expected_updated_at !== 'string') return err(400, 'VALIDATION_FAILED', 'expected_updated_at 이 필요합니다', fe('expected_updated_at', 'required', '읽어 온 버전이 필요합니다'))
      if (closedFor(rs[0].incurred_date)) return closedErr
      if (body.expected_updated_at !== group(gid).updated_at) return err(409, 'CONCURRENT_UPDATE', '다른 곳에서 먼저 수정되었습니다. 새로고침 후 다시 시도하세요.')
      const shares = Array.isArray(body.allocated_amounts) ? (body.allocated_amounts as Array<{ crop_cycle_id: string; amount: number }>) : null
      if (!validAmount(body.amount)) return err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', fe('amount', 'invalid', '금액은 0보다 큰 숫자여야 합니다'))
      const targets = Array.isArray(body.target_crop_cycle_ids) ? (body.target_crop_cycle_ids as string[]) : rs.filter((r) => r.amount > 0).map((r) => r.crop_cycle_id)
      if (shares && shares.reduce((a, s) => a + cents(s.amount), 0) !== cents(body.amount as number)) return err(422, 'UNPROCESSABLE', '배분 합계가 금액과 다릅니다', fe('allocated_amounts', 'sum_mismatch', '배분 합계가 금액과 다릅니다'))
      const stamp = now()
      for (const r of rs) {
        if (!targets.includes(r.crop_cycle_id)) r.amount = 0 // out of the group: the row stays at 0 (never deleted)
      }
      for (const c of targets) {
        const share = shares?.find((s) => s.crop_cycle_id === c)?.amount ?? (body.amount as number) / targets.length
        const row = rs.find((r) => r.crop_cycle_id === c)
        if (row) row.amount = share
        else fake.rows.push({ ...rs[0], cost_log_id: rid(++seq), crop_cycle_id: c, amount: share })
      }
      for (const r of fake.rows.filter((r) => r.allocation_group_id === gid)) {
        r.allocation_basis = String(body.allocation_basis)
        r.updated_at = stamp
      }
      return { status: 200, body: group(gid) }
    }
    if ((m = /^\/cost-logs\/allocations\/([^/]+)\/cancel$/.exec(path)) && method === 'POST') {
      if (!has('COST_CREATE')) return err(403, 'PERMISSION_DENIED', '권한이 없습니다')
      const gid = m[1]
      const rs = fake.rows.filter((r) => r.allocation_group_id === gid)
      if (rs.length === 0) return denied2()
      if (typeof body.reason !== 'string' || !body.reason.trim()) return err(400, 'VALIDATION_FAILED', '사유는 필수입니다', fe('reason', 'required', '사유(reason)는 필수입니다'))
      if (closedFor(rs[0].incurred_date)) return closedErr
      if (rs.every((r) => r.cancelled)) return err(409, 'INVALID_STATE_TRANSITION', '이미 취소된 배분입니다')
      const stamp = now()
      for (const r of rs) {
        r.cancelled = true
        r.cancel_reason = String(body.reason)
        r.updated_at = stamp
      }
      return { status: 200, body: group(gid) }
    }
    if ((m = /^\/cost-logs\/([^/]+)$/.exec(path)) && method === 'PATCH') {
      if (!has('COST_CREATE')) return err(403, 'PERMISSION_DENIED', '권한이 없습니다')
      const r = fake.rows.find((x) => x.cost_log_id === m![1])
      if (!r) return denied2()
      if (typeof body.reason !== 'string' || !body.reason.trim()) return err(400, 'VALIDATION_FAILED', '사유는 필수입니다', fe('reason', 'required', '사유(reason)는 필수입니다'))
      if (r.cancelled) return err(409, 'INVALID_STATE_TRANSITION', '이미 취소된 비용은 정정할 수 없습니다. 취소는 되돌릴 수 없습니다.')
      if (r.cost_origin === 'ALLOCATED') return err(409, 'INVALID_STATE_TRANSITION', '배분된 비용은 직접 정정·취소할 수 없습니다. 배분(PUT /cost-logs/allocations/{allocation_group_id})을 정정하세요.')
      if (r.source_table !== null && r.source_table !== 'equipment_code') return err(409, 'INVALID_STATE_TRANSITION', '자재·인력·장비 사용에서 자동 생성된 비용은 직접 정정·취소할 수 없습니다. 원천 사용 기록을 정정하세요.')
      const newDate = typeof body.incurred_date === 'string' ? body.incurred_date : r.incurred_date
      if (closedFor(r.incurred_date, newDate)) return closedErr
      if (typeof body.expected_updated_at === 'string' && body.expected_updated_at !== r.updated_at) return err(409, 'CONCURRENT_UPDATE', '다른 곳에서 먼저 수정되었습니다. 새로고침 후 다시 시도하세요.')
      if ('amount' in body && !validAmount(body.amount)) return err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', fe('amount', 'invalid', '금액은 0보다 큰 숫자(소수 2자리까지)여야 합니다'))
      if (typeof body.cost_detail_code_id === 'string') {
        const code = codeOf(body.cost_detail_code_id)
        if (!code) return err(422, 'UNPROCESSABLE', '비용 항목 코드가 아닙니다', fe('cost_detail_code_id', 'invalid_value', '비용 항목 코드가 아닙니다'))
        r.cost_detail_code_id = body.cost_detail_code_id
        r.cost_category = rootOf(code)
      }
      if (typeof body.amount === 'number') r.amount = body.amount
      r.incurred_date = newDate
      r.updated_at = now()
      return { status: 200, body: present(r) }
    }
    if ((m = /^\/cost-logs\/([^/]+)\/cancel$/.exec(path)) && method === 'POST') {
      if (!has('COST_CREATE')) return err(403, 'PERMISSION_DENIED', '권한이 없습니다')
      const r = fake.rows.find((x) => x.cost_log_id === m![1])
      if (!r) return denied2()
      if (typeof body.reason !== 'string' || !body.reason.trim()) return err(400, 'VALIDATION_FAILED', '사유는 필수입니다', fe('reason', 'required', '사유(reason)는 필수입니다'))
      if (r.cancelled) return err(409, 'INVALID_STATE_TRANSITION', '이미 취소된 비용은 정정할 수 없습니다. 취소는 되돌릴 수 없습니다.')
      if (r.cost_origin === 'ALLOCATED') return err(409, 'INVALID_STATE_TRANSITION', '배분된 비용은 직접 정정·취소할 수 없습니다. 배분 묶음을 취소하세요.')
      if (r.source_table !== null && r.source_table !== 'equipment_code') return err(409, 'INVALID_STATE_TRANSITION', '자재·인력·장비 사용에서 자동 생성된 비용은 직접 정정·취소할 수 없습니다. 원천 사용 기록을 정정하세요.')
      if (closedFor(r.incurred_date)) return closedErr
      r.cancelled = true
      r.cancel_reason = String(body.reason)
      r.updated_at = now()
      return { status: 200, body: present(r) }
    }
    return null
  }
  const denied2 = () => err(403, 'PERMISSION_DENIED', '접근 권한이 없습니다')

  await page.route(/\/api\/v1\/(crop-cycles|code-categories|code-details|cost-logs|materials\/cost-summary|labor\/cost-summary|equipment\/cost-summary)/, async (route) => {
    const req = route.request()
    const url = new URL(req.url())
    const path = url.pathname.replace('/api/v1', '')
    const method = req.method()
    fake.calls.push(`${method} ${path}`)
    fake.urls.push(url.pathname + url.search)
    const write = method !== 'GET'
    if (write) {
      const body = (req.postDataJSON() ?? {}) as Record<string, unknown>
      const key = req.headers()['idempotency-key'] ?? null
      fake.writes.push({ method, path, key, body })
      if (!has('COST_VIEW') && !has('COST_CREATE')) return denied(route)
      if (key === null) return fail(route, err(400, 'VALIDATION_FAILED', 'Idempotency-Key 헤더가 필요합니다', fe('Idempotency-Key', 'required', 'Idempotency-Key 헤더가 필요합니다')))
      const sig = `${method} ${path} ${JSON.stringify(body)}`
      const seen = idem.get(key)
      if (seen) {
        if (seen.sig !== sig) return fail(route, err(409, 'IDEMPOTENCY_CONFLICT', '같은 Idempotency-Key 로 다른 요청이 들어왔습니다. 새 요청으로 다시 시도하세요.'))
        return json(route, seen.status, seen.body) // replay: nothing is created again
      }
      if (fake.writeDelayMs > 0) await new Promise((r) => setTimeout(r, fake.writeDelayMs))
      if (fw && Object.keys(body).some((k) => /amount/.test(k))) return fail(route, err(403, 'PERMISSION_DENIED', '금액은 입력할 수 없습니다'))
      if (fake.failNext && fake.failNext !== 'lost') {
        const f = fake.failNext
        fake.failNext = null
        return fail(route, f)
      }
      const out = handleWrite(route, method, path, body)
      if (!out) return route.continue()
      if (out.status < 400) idem.set(key, { sig, status: out.status, body: out.body }) // 4xx answers are not stored (ADR-0157)
      if (fake.failNext === 'lost') {
        fake.failNext = null
        return route.abort('internetdisconnected')
      }
      return json(route, out.status, out.body)
    }

    if (path === '/crop-cycles') {
      if (!has('CROP_CYCLE_VIEW')) return denied(route)
      return json(route, 200, { items: [{ crop_cycle_id: C1, field_id: 'f1', status: 'IN_PROGRESS' }, { crop_cycle_id: C2, field_id: 'f2', status: 'IN_PROGRESS' }, { crop_cycle_id: C3, field_id: 'f3', status: 'PLANNED' }] })
    }
    if (path === '/code-categories') {
      if (!has('CODE_MASTER_VIEW')) return denied(route)
      const g = url.searchParams.get('group')
      const all = [{ category_id: CAT, category_group: 'COST_CATEGORY', category_code: 'COST_CATEGORY', category_name: '비용항목', description: null, is_active: true }, { category_id: EQ_CAT, category_group: 'EQUIPMENT_TYPE', category_code: 'EQUIPMENT_TYPE', category_name: '장비 분류', description: null, is_active: true }]
      return json(route, 200, { items: g ? all.filter((c) => c.category_group === g) : all })
    }
    if (path === '/code-details') {
      if (!has('CODE_MASTER_VIEW')) return denied(route)
      const cat = url.searchParams.get('category_id')
      const mk = (cid: string, rows: Array<[string, string, string, string | null]>) => rows.map(([id, code, name, parent]) => ({ category_id: cid, detail_id: id, parent_detail_id: parent ? (rows.find((r) => r[1] === parent || r[0] === parent)?.[0] ?? null) : null, detail_code: code, detail_name: name, confidence_level: 'A', review_status: 'APPROVED', is_active: true }))
      return json(route, 200, { items: cat === EQ_CAT ? mk(EQ_CAT, EQ_TYPES) : mk(CAT, COST_DETAILS) })
    }
    if (path === '/cost-logs') {
      if (!has('COST_VIEW')) return denied(route)
      const q = url.searchParams
      const cycle = q.get('crop_cycle_id')
      if (!cycle) return fail(route, err(400, 'VALIDATION_FAILED', 'crop_cycle_id is required', fe('crop_cycle_id', 'required', '작형(crop_cycle_id)을 지정하세요')))
      let rows = fake.rows.filter((r) => r.crop_cycle_id === cycle)
      if (q.get('include_cancelled') !== 'true') rows = rows.filter((r) => !r.cancelled)
      if (q.get('date_from')) rows = rows.filter((r) => r.incurred_date >= q.get('date_from')!)
      if (q.get('date_to')) rows = rows.filter((r) => r.incurred_date <= q.get('date_to')!)
      if (q.get('cost_category')) rows = rows.filter((r) => r.cost_category === q.get('cost_category'))
      if (q.get('recognition_basis')) rows = rows.filter((r) => r.recognition_basis === q.get('recognition_basis'))
      rows = [...rows].sort((a, b) => b.incurred_date.localeCompare(a.incurred_date) || a.cost_log_id.localeCompare(b.cost_log_id))
      return json(route, 200, { items: rows.map(present), total: rows.length, limit: 100, offset: 0 })
    }
    if (path === '/cost-logs/summary') {
      if (!has('COST_VIEW')) return denied(route)
      const cycle = url.searchParams.get('crop_cycle_id')
      if (!cycle) return fail(route, err(400, 'VALIDATION_FAILED', 'crop_cycle_id is required', fe('crop_cycle_id', 'required', '작형(crop_cycle_id)을 지정하세요')))
      return json(route, 200, summary(cycle, url.searchParams.get('basis') === 'CASH' ? 'CASH' : 'MANAGEMENT'))
    }
    if (path === '/materials/cost-summary') {
      if (!has('MATERIAL_VIEW')) return denied(route)
      return json(route, 200, {
        crop_cycle_id: url.searchParams.get('crop_cycle_id'),
        management_basis: { total_amount: 50000, usage_count: 1, by_price_source: { ACTUAL: { amount: 30000, count: 1 }, STANDARD: { amount: 20000, count: 1 } }, by_material_type: { FERTILIZER: 50000 }, by_month: { '2027-05': 50000 }, source_check: { cost_log_total: 50000, input_usage_total: 50000, matches: true } },
        cash_basis: { total_amount: 70000, purchase_count: 1, by_month: { '2027-05': 70000 } },
      })
    }
    if (path === '/labor/cost-summary') {
      if (!has('LABOR_VIEW')) return denied(route)
      return json(route, 200, {
        crop_cycle_id: url.searchParams.get('crop_cycle_id'),
        usage_count: 2,
        cash_cost_amount: LABOR_CASH,
        management_cost_amount: 80000,
        difference_amount: 50000,
        by_labor_type: [
          { labor_type: 'HIRED', usage_count: 1, work_days: 1, cash_cost_amount: 30000, management_cost_amount: 30000 },
          { labor_type: 'FAMILY', usage_count: 1, work_days: 1, cash_cost_amount: 0, management_cost_amount: 50000 },
        ],
      })
    }
    if (path === '/equipment/cost-summary') {
      if (!has('EQUIPMENT_VIEW')) return denied(route)
      const cycle = url.searchParams.get('crop_cycle_id')
      if (cycle) {
        return json(route, 200, {
          crop_cycle_id: cycle,
          totals: { usage_count: 2, usage_hours: 5, usage_area_m2: 1000, total_cost_amount: 30000 },
          by_ownership: [{ ownership_type: 'OWNED', usage_count: 1, usage_hours: 3, usage_area_m2: 0, total_cost_amount: 30000 }],
          by_rate_basis: [{ rate_basis: 'HOUR', usage_count: 1, usage_hours: 3, usage_area_m2: 0, total_cost_amount: 30000 }],
          by_equipment: [{ equipment_code_id: TRACTOR_ID, equipment_code: 'TRACTOR', equipment_name: '트랙터', usage_count: 1, usage_hours: 3, usage_area_m2: 0, total_cost_amount: 30000 }],
        })
      }
      // FR-EQUIP-03: holding costs of a machine (or all) and a period; the five ADR-0053 items, rental apart from the owned items
      const eq = url.searchParams.get('equipment_code_id')
      const from = url.searchParams.get('period_from')
      const to = url.searchParams.get('period_to')
      const mine = fake.rows.filter((r) => !r.cancelled && r.source_table === 'equipment_code' && (!eq || r.equipment_code_id === eq) && (!from || r.incurred_date >= from) && (!to || r.incurred_date <= to))
      const codes = ['DEPRECIATION_COST', 'FUEL_COST', 'REPAIR_COST', 'INSURANCE_COST', 'EQUIPMENT_RENTAL_COST']
      const items = codes.map((c) => {
        const rs = mine.filter((r) => codeOf(r.cost_detail_code_id) === c)
        return { cost_detail_code: c, cost_detail_name: nameOf(D(c)), kind: c === 'EQUIPMENT_RENTAL_COST' ? 'RENTAL' : 'OWNED', amount: rs.reduce((a, r) => a + r.amount, 0), row_count: rs.length }
      })
      const owned = items.filter((i) => i.kind === 'OWNED').reduce((a, i) => a + i.amount, 0)
      const rental = items.filter((i) => i.kind === 'RENTAL').reduce((a, i) => a + i.amount, 0)
      return json(route, 200, { farm_business_id: 'farm-1', equipment_code_id: eq, period_from: from, period_to: to, holding_costs: items, owned_holding_total: owned, rental_total: rental, holding_total: owned + rental, usage: { usage_count: 1, usage_hours: 3, usage_area_m2: 0, total_cost_amount: 30000, by_ownership: [] } })
    }
    return route.continue()
  })
  return fake
}
