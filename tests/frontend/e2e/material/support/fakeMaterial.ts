// Network-boundary fake of the material API for the MOCK-mode E2E of WO-225 (SCR-MATERIAL-01 and the material rows of SCR-WORK-M-01).
// It follows API spec Core v1.26 section 6 DOM-06 and the real backend behaviour recorded in RESULT-WO-205/206/209/216:
// stock list with safety_status (OK/LOW/UNIT_CHECK/NO_BASELINE) and transactions, POST /materials/stock (PURCHASE/INBOUND/
// ADJUSTMENT, DISPOSAL 422, ADJUSTMENT needs reason, COST_NOT_ATTRIBUTED / UNIT_PRICE_MISSING / NEGATIVE_STOCK warnings),
// safety stocks (409 on the same key+unit+start, PATCH = new row + old row closed, reason required), usage create/patch
// (quantity 0 = cancel correction, closed cycle 409 CLOSED_PERIOD, FIELD_WORKER sending a price = 403, money fields absent from
// FIELD_WORKER responses, GET usages needs MATERIAL_VIEW), cost summary. GET /auth/me and /nav-menu-items come from the WO-010 fake.
// MOCK: nothing here is the real backend; the real-backend run is a separate step (see RESULT-WO-225).
import type { Page, Route } from '@playwright/test'
import { installFakeBackend, type FakeMembership, type RoleCode } from '../../menu/support/fakeBackend'
import { SEED_PERMISSIONS } from '../../menu/support/seedPermissions'

export type { RoleCode }
export const NOW_ISO = '2027-05-10T10:00:00+09:00'
export const TODAY = '2027-05-10'
export const C1 = '2027-A01-RICE-KOS-TG-0001'
export const C3 = '2026-A01-RICE-KOS-TG-0001' // season closed
export const L1 = '60000000-0000-4000-8000-000000000001' // C1, 2027-05-09 시비
export const L2 = '60000000-0000-4000-8000-000000000002' // C1, 2027-05-10 방제
export const L3 = '60000000-0000-4000-8000-000000000003' // C3 (closed)
export const U1 = '70000000-0000-4000-8000-000000000001' // L1 요소비료 30 kg @1500
export const U2 = '70000000-0000-4000-8000-000000000002' // L1 볍씨 0 (cancelled)
export const U3 = '70000000-0000-4000-8000-000000000003' // L3 요소비료 5 kg (closed cycle)

interface FTxn {
  stock_txn_id: string
  material_type: string
  material_name: string
  txn_type: string
  txn_qty: number
  unit: string
  unit_price_amount: number | null
  txn_date: string
  related_input_usage_id: string | null
  note: string | null
}
interface FSafety {
  material_safety_stock_id: string
  material_type: string
  material_name: string
  unit: string
  min_qty: number
  effective_start_date: string
  effective_end_date: string | null
  reason: string | null
}
interface FUsage {
  input_usage_id: string
  work_log_id: string
  material_type: string
  material_name: string
  quantity: number
  unit: string
  unit_price_type: string
  unit_price_amount: number | null
  fertilizer_detail: unknown
  pesticide_detail: unknown
  created_at: string
}

export interface FakeMaterialOptions {
  role: RoleCode
  /** Replaces the permission list of /auth/me (e.g. MATERIAL_MANAGE without MATERIAL_CREATE). */
  permissions?: string[]
  memberships?: FakeMembership[]
}
export interface FakeMaterial {
  txns: FTxn[]
  safety: FSafety[]
  usages: FUsage[]
  calls: string[]
  urls: string[]
  /** Parsed JSON body of POST/PATCH by `METHOD /path` (last wins). */
  bodies: Record<string, unknown>
  /** Every POST/PATCH body in order, by `METHOD /path`. */
  allBodies: Record<string, unknown[]>
  /** The material API fails like a dead network until set back to false. */
  offline: boolean
  /** Next write fails with this response (one shot). */
  failNext: { status: number; body: unknown } | null
  /** The next write is processed by the "server" but its response is lost (the client sees a network failure). */
  dropResponseNext: boolean
  /** Treat this month (YYYY-MM) as closed for usage corrections. */
  closedMonths: string[]
}

const err = (status: number, code: string, message: string, fields: Array<{ field: string; code: string; message: string }> = []) => ({
  status,
  body: { error_code: code, message, field_errors: fields, correlation_id: 'fake-' + code.toLowerCase() },
})
const fe = (field: string, code: string, message: string) => [{ field, code, message }]
const keyOf = (name: string) => name.normalize('NFKC').toLowerCase().replace(/\s+/g, '')

export async function installFakeMaterial(page: Page, opts: FakeMaterialOptions): Promise<FakeMaterial> {
  await page.clock.setFixedTime(new Date(NOW_ISO))
  await installFakeBackend(page, { role: opts.role, memberships: opts.memberships })
  const perms = new Set(opts.permissions ?? SEED_PERMISSIONS[opts.role] ?? [])
  if (opts.permissions) {
    await page.route('**/api/v1/auth/me', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          user: { app_user_id: '00000000-0000-4000-8000-0000000000f1', user_id: 'farmer01', display_name: '김농부', status: 'ACTIVE', primary_role_code: opts.role },
          global_permissions: [],
          memberships: [{ farm_business_id: 'farm-1', farm_name: '무안 영농조합 1농장', role_code: opts.role, data_scope: opts.role === 'FIELD_WORKER' ? 'ASSIGNED_FIELDS' : 'ALL_FARM', permissions: opts.permissions }],
        }),
      })
    })
  }
  const has = (c: string) => perms.has(c)
  const fw = opts.role === 'FIELD_WORKER'
  const txn = (n: number, t: Partial<FTxn> & Pick<FTxn, 'material_type' | 'material_name' | 'txn_type' | 'txn_qty' | 'unit'>): FTxn => ({
    stock_txn_id: `80000000-0000-4000-8000-${String(n).padStart(12, '0')}`, unit_price_amount: null, txn_date: '2027-04-20', related_input_usage_id: null, note: null, ...t,
  })
  const fake: FakeMaterial = {
    txns: [
      txn(1, { material_type: 'FERTILIZER', material_name: '요소비료', txn_type: 'INBOUND', txn_qty: 100, unit: 'kg', txn_date: '2027-04-20' }),
      txn(2, { material_type: 'FERTILIZER', material_name: '요소비료', txn_type: 'USAGE_DEDUCTION', txn_qty: -30, unit: 'kg', txn_date: '2027-05-09', related_input_usage_id: U1 }),
      txn(3, { material_type: 'SEED', material_name: '볍씨', txn_type: 'INBOUND', txn_qty: 50, unit: 'kg', txn_date: '2027-04-10' }),
      txn(4, { material_type: 'PESTICIDE', material_name: '살충제A', txn_type: 'PURCHASE', txn_qty: 10, unit: 'L', txn_date: '2027-04-15', unit_price_amount: 12000 }),
      txn(5, { material_type: 'OTHER', material_name: '비닐', txn_type: 'INBOUND', txn_qty: 3, unit: '롤', txn_date: '2027-03-01' }),
    ],
    safety: [
      { material_safety_stock_id: 's1', material_type: 'FERTILIZER', material_name: '요소비료', unit: 'kg', min_qty: 100, effective_start_date: '2027-01-01', effective_end_date: null, reason: null },
      { material_safety_stock_id: 's2', material_type: 'SEED', material_name: '볍씨', unit: 'kg', min_qty: 20, effective_start_date: '2027-01-01', effective_end_date: null, reason: null },
      { material_safety_stock_id: 's3', material_type: 'PESTICIDE', material_name: '살충제A', unit: 'kg', min_qty: 5, effective_start_date: '2027-01-01', effective_end_date: null, reason: null },
    ],
    usages: [
      { input_usage_id: U1, work_log_id: L1, material_type: 'FERTILIZER', material_name: '요소비료', quantity: 30, unit: 'kg', unit_price_type: 'ACTUAL', unit_price_amount: 1500, fertilizer_detail: { npk_ratio: '21-0-0', application_method: '살포', application_amount_per_area: 20 }, pesticide_detail: null, created_at: '2027-05-09T01:00:00+00:00' },
      { input_usage_id: U2, work_log_id: L1, material_type: 'SEED', material_name: '볍씨', quantity: 0, unit: 'kg', unit_price_type: 'ACTUAL', unit_price_amount: 2000, fertilizer_detail: null, pesticide_detail: null, created_at: '2027-05-09T02:00:00+00:00' },
      { input_usage_id: U3, work_log_id: L3, material_type: 'FERTILIZER', material_name: '요소비료', quantity: 5, unit: 'kg', unit_price_type: 'ACTUAL', unit_price_amount: 1500, fertilizer_detail: null, pesticide_detail: null, created_at: '2026-06-01T01:00:00+00:00' },
    ],
    calls: [],
    urls: [],
    bodies: {},
    allBodies: {},
    offline: false,
    failNext: null,
    dropResponseNext: false,
    closedMonths: [],
  }
  const cycles = [
    { crop_cycle_id: C1, status: 'IN_PROGRESS' },
    { crop_cycle_id: C3, status: 'CLOSED' },
  ]
  const workLogs = [
    { work_log_id: L1, crop_cycle_id: C1, log_date: '2027-05-09', work_name: '시비', details: null },
    { work_log_id: L2, crop_cycle_id: C1, log_date: '2027-05-10', work_name: '방제', details: null },
    { work_log_id: L3, crop_cycle_id: C3, log_date: '2026-06-01', work_name: '시비', details: null },
  ]
  let seq = 100
  const json = (route: Route, status: number, body: unknown) => route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
  const fail = (route: Route, e: { status: number; body: unknown }) => json(route, e.status, e.body)
  const denied = (route: Route) => fail(route, err(403, 'PERMISSION_DENIED', '권한이 없습니다'))
  const blank = (v: unknown) => typeof v !== 'string' || v.trim() === ''

  const balance = (type: string, key: string, unit: string) =>
    fake.txns.filter((t) => t.material_type === type && keyOf(t.material_name) === key && t.unit === unit).reduce((s, t) => s + t.txn_qty, 0)
  const openBaselines = (type: string, key: string) => fake.safety.filter((s) => s.material_type === type && keyOf(s.material_name) === key && s.effective_end_date === null)
  const status = (type: string, key: string, unit: string, bal: number) => {
    const b = openBaselines(type, key)
    if (b.length === 0) return { status: 'NO_BASELINE', min: null as number | null }
    const same = b.find((x) => x.unit === unit)
    if (!same) return { status: 'UNIT_CHECK', min: null }
    return { status: bal < same.min_qty ? 'LOW' : 'OK', min: same.min_qty }
  }
  const stockView = (url: URL) => {
    const wantType = url.searchParams.get('material_type')
    const wantKey = url.searchParams.get('material_name_key')
    const groups = new Map<string, { type: string; name: string; key: string; unit: string }>()
    for (const t of fake.txns) {
      const k = `${t.material_type}|${keyOf(t.material_name)}|${t.unit}`
      if (!groups.has(k)) groups.set(k, { type: t.material_type, name: t.material_name, key: keyOf(t.material_name), unit: t.unit })
    }
    const items = [...groups.values()]
      .filter((g) => (!wantType || g.type === wantType) && (!wantKey || g.key === keyOf(wantKey)))
      .map((g) => {
        const bal = balance(g.type, g.key, g.unit)
        const st = status(g.type, g.key, g.unit, bal)
        const rows = fake.txns.filter((t) => t.material_type === g.type && keyOf(t.material_name) === g.key && t.unit === g.unit)
        const byType: Record<string, number> = {}
        for (const r of rows) byType[r.txn_type] = (byType[r.txn_type] ?? 0) + r.txn_qty
        return { material_type: g.type, material_name: g.name, material_name_key: g.key, unit: g.unit, balance_qty: bal, qty_by_txn_type: byType, safety_status: st.status, min_qty: st.min, last_txn_date: rows.map((r) => r.txn_date).sort().at(-1) ?? null }
      })
    const transactions = fake.txns
      .filter((t) => (!wantType || t.material_type === wantType) && (!wantKey || keyOf(t.material_name) === keyOf(wantKey)))
      .map((t) => ({ ...t, material_name_key: keyOf(t.material_name) }))
      .sort((a, b) => (a.txn_date < b.txn_date ? 1 : -1))
    return { items, transactions }
  }
  const usageOut = (u: FUsage, warnings: unknown[] = []) => {
    const cancelled = u.quantity === 0
    const base = {
      input_usage_id: u.input_usage_id, work_log_id: u.work_log_id, material_type: u.material_type, material_name: u.material_name, material_name_key: keyOf(u.material_name),
      quantity: u.quantity, unit: u.unit, unit_price_type: u.unit_price_type, is_cancelled: cancelled,
      fertilizer_detail: u.fertilizer_detail, pesticide_detail: u.pesticide_detail, stock_qty: cancelled ? 0 : -u.quantity, created_at: u.created_at, updated_at: '2027-05-10T01:00:00+00:00', warnings,
    }
    if (fw) return base
    return { ...base, unit_price_amount: u.unit_price_amount, total_cost_amount: cancelled ? 0 : u.unit_price_amount === null ? null : u.quantity * u.unit_price_amount, cost_log_id: 'c', cost_amount: cancelled ? 0 : (u.unit_price_amount ?? 0) * u.quantity }
  }
  const logOf = (id: string) => workLogs.find((l) => l.work_log_id === id)
  const closedFor = (logId: string) => {
    const l = logOf(logId)
    if (!l) return false
    return l.crop_cycle_id === C3 || fake.closedMonths.includes(l.log_date.slice(0, 7))
  }
  const sync = (u: FUsage) => {
    const row = fake.txns.find((t) => t.related_input_usage_id === u.input_usage_id)
    const qty = -u.quantity
    if (row) row.txn_qty = qty
    else fake.txns.push({ stock_txn_id: `80000000-0000-4000-8000-${String(++seq).padStart(12, '0')}`, material_type: u.material_type, material_name: u.material_name, txn_type: 'USAGE_DEDUCTION', txn_qty: qty, unit: u.unit, unit_price_amount: u.unit_price_amount, txn_date: logOf(u.work_log_id)?.log_date ?? TODAY, related_input_usage_id: u.input_usage_id, note: null })
  }
  const costSummary = (cycle: string) => {
    const ids = workLogs.filter((l) => l.crop_cycle_id === cycle).map((l) => l.work_log_id)
    const list = fake.usages.filter((u) => ids.includes(u.work_log_id) && u.quantity > 0)
    const bySource: Record<string, { amount: number; count: number }> = {}
    const byType: Record<string, number> = {}
    const byMonth: Record<string, number> = {}
    let total = 0
    for (const u of list) {
      const amt = (u.unit_price_amount ?? 0) * u.quantity
      const src = u.unit_price_amount === null ? 'UNKNOWN' : u.unit_price_type
      bySource[src] = { amount: (bySource[src]?.amount ?? 0) + amt, count: (bySource[src]?.count ?? 0) + 1 }
      byType[u.material_type] = (byType[u.material_type] ?? 0) + amt
      const m = (logOf(u.work_log_id)?.log_date ?? TODAY).slice(0, 7)
      byMonth[m] = (byMonth[m] ?? 0) + amt
      total += amt
    }
    const mismatch = cycle === C3
    return {
      crop_cycle_id: cycle,
      management_basis: { total_amount: total, usage_count: list.length, by_price_source: bySource, by_material_type: byType, by_month: byMonth, source_check: { cost_log_total: total, input_usage_total: mismatch ? total + 100 : total, matches: !mismatch } },
      cash_basis: { total_amount: cycle === C1 ? 100000 : 0, purchase_count: cycle === C1 ? 1 : 0, by_month: cycle === C1 ? { '2027-04': 100000 } : {} },
    }
  }

  await page.route(/\/api\/v1\/(materials|work-logs|material-usages|crop-cycles)/, async (route) => {
    const req = route.request()
    const url = new URL(req.url())
    const path = url.pathname.replace('/api/v1', '')
    const key = `${req.method()} ${path}`
    fake.calls.push(key)
    fake.urls.push(url.pathname + url.search)
    if (fake.offline) return route.abort('failed')
    const write = req.method() !== 'GET'
    if (write && fake.failNext) {
      const f = fake.failNext
      fake.failNext = null
      return fail(route, f)
    }
    const body = (write ? (req.postDataJSON() ?? {}) : {}) as Record<string, unknown>
    if (write) {
      fake.bodies[key] = body
      ;(fake.allBodies[key] ??= []).push(body)
    }
    const respond = (status: number, payload: unknown) => {
      if (write && fake.dropResponseNext) {
        fake.dropResponseNext = false
        return route.abort('failed')
      }
      return json(route, status, payload)
    }

    if (req.method() === 'GET' && path === '/crop-cycles') return has('CROP_CYCLE_VIEW') ? json(route, 200, { items: cycles }) : denied(route)
    if (req.method() === 'GET' && path === '/work-logs') {
      if (!has('WORK_LOG_VIEW')) return denied(route)
      return json(route, 200, { items: workLogs.filter((l) => l.crop_cycle_id === url.searchParams.get('crop_cycle_id')) })
    }

    // ---- stock -----------------------------------------------------------------------------------------------------
    if (req.method() === 'GET' && path === '/materials/stock') return has('MATERIAL_MANAGE') ? json(route, 200, stockView(url)) : denied(route)
    if (req.method() === 'POST' && path === '/materials/stock') {
      if (!has('MATERIAL_MANAGE')) return denied(route)
      if (body.txn_type === 'DISPOSAL' || body.txn_type === 'USAGE_DEDUCTION') return fail(route, err(422, 'UNPROCESSABLE', '이 거래구분은 기록할 수 없습니다', fe('txn_type', 'not_allowed', '폐기는 폐기 화면에서만 기록됩니다')))
      if (!['SEED', 'FERTILIZER', 'PESTICIDE', 'OTHER'].includes(String(body.material_type))) return fail(route, err(422, 'UNPROCESSABLE', '대분류는 4종만 허용됩니다', fe('material_type', 'invalid_choice', '대분류는 SEED·FERTILIZER·PESTICIDE·OTHER 중 하나입니다')))
      if (blank(body.material_name) || blank(body.unit)) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', fe(blank(body.material_name) ? 'material_name' : 'unit', 'required', '필수 입력입니다')))
      if (body.txn_type === 'ADJUSTMENT' && blank(body.reason)) return fail(route, err(400, 'VALIDATION_FAILED', '재고 조정에는 사유가 필요합니다', fe('reason', 'required', '재고 조정에는 사유(reason)가 필요합니다')))
      if (typeof body.txn_qty !== 'number' || body.txn_qty === 0) return fail(route, err(400, 'VALIDATION_FAILED', '수량을 확인해 주세요', fe('txn_qty', 'invalid_quantity', '수량은 0이 아니어야 합니다')))
      if (body.txn_type !== 'ADJUSTMENT' && (body.txn_qty as number) < 0) return fail(route, err(400, 'VALIDATION_FAILED', '수량을 확인해 주세요', fe('txn_qty', 'invalid_quantity', '구매·입고 수량은 0보다 커야 합니다')))
      if (body.unit_price_amount !== undefined && fw) return fail(route, err(403, 'PERMISSION_DENIED', '금액 입력 권한이 없습니다', fe('unit_price_amount', 'money_not_allowed', '금액 입력 권한이 없습니다')))
      const t = txn(++seq, { material_type: String(body.material_type), material_name: String(body.material_name).trim(), txn_type: String(body.txn_type), txn_qty: Number(body.txn_qty), unit: String(body.unit), txn_date: typeof body.txn_date === 'string' ? body.txn_date : TODAY, unit_price_amount: typeof body.unit_price_amount === 'number' ? body.unit_price_amount : null, note: typeof body.reason === 'string' ? body.reason : null })
      fake.txns.push(t)
      const warnings: unknown[] = []
      if (t.txn_type === 'PURCHASE' && !body.crop_cycle_id) warnings.push({ code: 'COST_NOT_ATTRIBUTED', message: '작형 미지정: 구매 비용이 기록되지 않았습니다(공동비용 배분 대상).' })
      if (t.txn_type === 'PURCHASE' && body.crop_cycle_id && t.unit_price_amount === null) warnings.push({ code: 'UNIT_PRICE_MISSING', message: '단가가 없어 구매 비용이 0으로 기록되었습니다.' })
      const k = keyOf(t.material_name)
      const bal = balance(t.material_type, k, t.unit)
      if (bal < 0) warnings.push({ code: 'NEGATIVE_STOCK', message: '재고가 부족합니다(음수 재고).', balance_qty: bal, unit: t.unit })
      return respond(201, { stock_txn_id: t.stock_txn_id, farm_business_id: 'farm-1', material_type: t.material_type, material_name: t.material_name, material_name_key: k, txn_type: t.txn_type, txn_qty: t.txn_qty, unit: t.unit, txn_date: t.txn_date, balance_qty: bal, safety_status: status(t.material_type, k, t.unit, bal).status, warnings })
    }

    // ---- safety stock ----------------------------------------------------------------------------------------------
    if (req.method() === 'GET' && path === '/materials/safety-stocks') return has('MATERIAL_MANAGE') ? json(route, 200, { items: fake.safety.filter((s) => s.effective_end_date === null).map((s) => ({ ...s, material_name_key: keyOf(s.material_name) })) }) : denied(route)
    if (req.method() === 'POST' && path === '/materials/safety-stocks') {
      if (!has('MATERIAL_MANAGE')) return denied(route)
      if (typeof body.min_qty !== 'number' || body.min_qty < 0) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', fe('min_qty', 'invalid', '기준 수량은 0 이상이어야 합니다')))
      const start = typeof body.effective_start_date === 'string' ? body.effective_start_date : TODAY
      const k = keyOf(String(body.material_name))
      if (fake.safety.some((s) => s.material_type === body.material_type && keyOf(s.material_name) === k && s.unit === body.unit && s.effective_start_date === start))
        return fail(route, err(409, 'CONFLICT', '같은 품목·단위의 기준이 같은 시작일에 이미 있습니다'))
      const row: FSafety = { material_safety_stock_id: `s${++seq}`, material_type: String(body.material_type), material_name: String(body.material_name).trim(), unit: String(body.unit), min_qty: body.min_qty, effective_start_date: start, effective_end_date: null, reason: null }
      fake.safety.push(row)
      return respond(201, { ...row, material_name_key: k })
    }
    const mSafety = /^\/materials\/safety-stocks\/([^/]+)$/.exec(path)
    if (req.method() === 'PATCH' && mSafety) {
      if (!has('MATERIAL_MANAGE')) return denied(route)
      const old = fake.safety.find((s) => s.material_safety_stock_id === mSafety[1])
      if (!old) return fail(route, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다'))
      if (blank(body.reason)) return fail(route, err(400, 'VALIDATION_FAILED', '사유를 입력해 주세요', fe('reason', 'required', '변경 사유는 필수입니다')))
      if (typeof body.min_qty !== 'number' || body.min_qty < 0) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', fe('min_qty', 'invalid', '기준 수량은 0 이상이어야 합니다')))
      if (old.effective_end_date !== null) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '이미 종료된 기준입니다'))
      old.effective_end_date = '2027-05-09'
      const row: FSafety = { ...old, material_safety_stock_id: `s${++seq}`, min_qty: body.min_qty, effective_start_date: TODAY, effective_end_date: null, reason: String(body.reason) }
      fake.safety.push(row)
      return respond(200, { ...row, material_name_key: keyOf(row.material_name) })
    }

    // ---- cost summary ----------------------------------------------------------------------------------------------
    if (req.method() === 'GET' && path === '/materials/cost-summary') {
      if (!has('MATERIAL_VIEW')) return denied(route)
      return json(route, 200, costSummary(String(url.searchParams.get('crop_cycle_id'))))
    }

    // ---- usages ----------------------------------------------------------------------------------------------------
    const mLog = /^\/work-logs\/([^/]+)\/materials$/.exec(path)
    if (mLog && req.method() === 'GET') {
      if (!has('MATERIAL_VIEW')) return denied(route)
      return json(route, 200, { items: fake.usages.filter((u) => u.work_log_id === mLog[1]).map((u) => usageOut(u)) })
    }
    if (mLog && req.method() === 'POST') {
      if (!has('MATERIAL_CREATE')) return denied(route)
      if (!logOf(mLog[1])) return fail(route, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다'))
      if (fw && ('unit_price_amount' in body || 'unit_price' in body)) return fail(route, err(403, 'PERMISSION_DENIED', '현장 작업자는 단가·일당·금액을 입력할 수 없습니다. 금액은 서버가 계산합니다.', fe('unit_price_amount', 'money_not_allowed', '금액 입력 권한이 없습니다')))
      if (!['SEED', 'FERTILIZER', 'PESTICIDE', 'OTHER'].includes(String(body.material_type))) return fail(route, err(422, 'UNPROCESSABLE', '대분류는 4종만 허용됩니다', fe('material_type', 'invalid_choice', '대분류는 SEED·FERTILIZER·PESTICIDE·OTHER 중 하나입니다')))
      if (blank(body.material_name) || blank(body.unit) || typeof body.quantity !== 'number' || body.quantity <= 0) return fail(route, err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', fe(typeof body.quantity !== 'number' || body.quantity <= 0 ? 'quantity' : 'material_name', 'invalid', '입력값을 확인해 주세요')))
      if (closedFor(mLog[1])) return fail(route, err(409, 'CLOSED_PERIOD', '마감된 기간입니다'))
      const u: FUsage = { input_usage_id: `70000000-0000-4000-8000-${String(++seq).padStart(12, '0')}`, work_log_id: mLog[1], material_type: String(body.material_type), material_name: String(body.material_name).trim(), quantity: Number(body.quantity), unit: String(body.unit), unit_price_type: String(body.unit_price_type ?? 'ACTUAL'), unit_price_amount: typeof body.unit_price_amount === 'number' ? body.unit_price_amount : null, fertilizer_detail: body.fertilizer_detail ?? null, pesticide_detail: body.pesticide_detail ?? null, created_at: '2027-05-10T01:00:00+00:00' }
      fake.usages.push(u)
      sync(u)
      const warnings: unknown[] = []
      if (u.unit_price_amount === null) warnings.push({ code: 'UNIT_PRICE_MISSING', message: '단가가 없어 자재비가 0으로 기록되었습니다.' })
      const bal = balance(u.material_type, keyOf(u.material_name), u.unit)
      const tracked = fake.txns.some((t) => t.material_type === u.material_type && keyOf(t.material_name) === keyOf(u.material_name) && t.unit === u.unit && t.txn_type !== 'USAGE_DEDUCTION')
      if (tracked && bal < 0) warnings.push({ code: 'NEGATIVE_STOCK', message: '재고가 부족합니다(음수 재고). 입고·구매 기록을 확인하세요.', balance_qty: bal, unit: u.unit })
      return respond(201, usageOut(u, warnings))
    }
    const mUse = /^\/material-usages\/([^/]+)$/.exec(path)
    if (mUse && req.method() === 'PATCH') {
      if (!has('MATERIAL_CREATE')) return denied(route)
      const u = fake.usages.find((x) => x.input_usage_id === mUse[1])
      if (!u) return fail(route, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다'))
      if (blank(body.reason)) return fail(route, err(400, 'VALIDATION_FAILED', '사유를 입력해 주세요', fe('reason', 'required', '정정 사유는 필수입니다')))
      if (fw && ('unit_price_amount' in body)) return fail(route, err(403, 'PERMISSION_DENIED', '현장 작업자는 단가·일당·금액을 입력할 수 없습니다.', fe('unit_price_amount', 'money_not_allowed', '금액 입력 권한이 없습니다')))
      if (closedFor(u.work_log_id)) return fail(route, err(409, 'CLOSED_PERIOD', '마감된 기간입니다'))
      if (u.quantity === 0) return fail(route, err(409, 'INVALID_STATE_TRANSITION', '이미 취소된 투입은 고칠 수 없습니다'))
      if (!('quantity' in body) && !('unit' in body) && !('unit_price_type' in body) && !('unit_price_amount' in body)) return fail(route, err(400, 'VALIDATION_FAILED', '수정할 값이 없습니다', fe('quantity', 'nothing_to_change', '수정할 값이 없습니다')))
      if (typeof body.quantity === 'number') u.quantity = body.quantity
      if (typeof body.unit === 'string') u.unit = body.unit
      if (typeof body.unit_price_type === 'string') u.unit_price_type = body.unit_price_type
      if ('unit_price_amount' in body) u.unit_price_amount = typeof body.unit_price_amount === 'number' ? body.unit_price_amount : null
      sync(u)
      return respond(200, usageOut(u, u.quantity > 0 && u.unit_price_amount === null ? [{ code: 'UNIT_PRICE_MISSING', message: '단가가 없어 자재비가 0으로 기록되었습니다.' }] : []))
    }
    return json(route, 404, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다').body)
  })
  return fake
}
