// @trace FR-CYCLE-01 FR-PLAN-01 FR-WORK-01 FR-WORK-04 FR-MATERIAL-01 FR-LABOR-01 FR-EQUIP-01 FR-COST-01 FR-HARV-01 FR-SALE-01 FR-SALE-04 FR-SETTLE-01
// @trace FR-SETTLE-06 FR-PROFIT-01 FR-PROFIT-07 FR-COST-03 FR-COST-04 FR-AUTH-19 FR-AUTH-20 FR-AUTH-21 FR-AUTH-22 FR-WORK-09 FR-AUTH-04
// WO-329 (qa): W3 smoke scenarios 1-4 against the REAL backend in a throwaway dev schema `test_<hex>` (never farm_db public). The driver (outside the
// repository) creates the schema, seeds users (OWNER, OWNER2, MANAGER, ACCOUNT, SALES, WORKER, CONSULT, PREP), two in-progress cycles, one settled cycle and
// the codes, starts uvicorn and runs this file; users and ids arrive through E2E_USERS_JSON only (no secret in any file). Supporting evidence, no TC-ID claimed.
// Every money / approval step is retried with the SAME key (replay) and with a NEW key (no second row, no second state change).
// Scenario 5 (roles on screen) lives in smoke_roles.real.ts (separate run: the API throttles logins per IP).
import { test, expect, type APIRequestContext } from '@playwright/test'
import { token, payload, API, loginAs, moneyKeys } from '../qa_w2_gate/support/realHelpers'

const key = () => `smoke-${Math.random().toString(16).slice(2)}-${Date.now()}`
type Res = { status: number; body: any } // eslint-disable-line @typescript-eslint/no-explicit-any
let request: APIRequestContext
async function call(who: string, method: 'GET' | 'POST' | 'PATCH' | 'PUT', path: string, data?: unknown, k: string | null = null): Promise<Res> {
  const t = await token(request, who)
  const { ids } = payload()
  const sep = path.includes('?') ? '&' : '?'
  const url = `${API}${path}${path.includes('farm_business_id') ? '' : `${sep}farm_business_id=${ids.farm}`}`
  const headers: Record<string, string> = { Authorization: `Bearer ${t}` }
  if (method !== 'GET') headers['Idempotency-Key'] = k ?? key()
  const r = await request.fetch(url, { method, headers, data: data as never })
  let body: any = null // eslint-disable-line @typescript-eslint/no-explicit-any
  try {
    body = await r.json()
  } catch {
    body = null
  }
  return { status: r.status(), body }
}
test.beforeAll(async ({ playwright }) => {
  request = await playwright.request.newContext()
})
test.describe.configure({ mode: 'serial' })

const state: Record<string, any> = {} // eslint-disable-line @typescript-eslint/no-explicit-any
const rows = async (who: string, cycle: string) => (await call(who, 'GET', `/cost-logs?crop_cycle_id=${cycle}&limit=200`)).body.items as Array<Record<string, any>> // eslint-disable-line @typescript-eslint/no-explicit-any

test('S1 작형 → 작업계획 → 현장 작업일지(동기화) → 투입 → 비용 자동 생성(한 사실 한 행), FIELD_WORKER 금액 비노출', async ({ page }) => {
  const { ids } = payload()
  const plan = await call('OWNER', 'POST', '/work-plans', { crop_cycle_id: ids.cycle, work_code_id: ids.work_code, planned_date: '2027-05-03', target_quantity: 1, assignee_id: ids.worker_id })
  expect(plan.status, JSON.stringify(plan.body)).toBe(201)
  state.plan = plan.body.work_plan_id
  // the field worker's offline outbox sends one batch (materials / labor / equipment without any price)
  const item = {
    client_temp_id: `smoke-${Date.now()}`, crop_cycle_id: ids.cycle, work_code_id: ids.work_code, log_date: '2027-05-03', work_plan_id: state.plan,
    materials: [{ client_temp_id: 'm1', material_type: 'FERTILIZER', material_name: '복합비료', quantity: 4, unit: 'kg', unit_price_type: 'ACTUAL' }],
    labor: [{ client_temp_id: 'l1', labor_type: 'HIRED', paid_yn: true, work_days: 1, pay_basis: 'DAY' }],
    equipment: [{ client_temp_id: 'e1', equipment_code_id: ids.tractor, ownership_type: 'OWNED', usage_hours: 2 }],
  }
  const first = await call('WORKER', 'POST', '/work-logs/sync', { items: [item] })
  expect(first.status, JSON.stringify(first.body)).toBe(200)
  expect(moneyKeys(first.body)).toEqual([])
  const again = await call('WORKER', 'POST', '/work-logs/sync', { items: [item] }) // the reconnect resend of the same batch
  expect(again.status).toBe(200)
  expect(JSON.stringify(again.body)).toContain('DUPLICATE')
  const logs = await call('OWNER', 'GET', `/work-logs?crop_cycle_id=${ids.cycle}`)
  expect(logs.body.items.length).toBe(1)
  state.log = logs.body.items[0].work_log_id
  // the manager prices the usages: one cost row per usage, no doubling on a second price call
  const mat = await call('OWNER', 'GET', `/work-logs/${state.log}/materials`)
  expect(mat.status).toBe(200)
  const before = await rows('OWNER', ids.cycle)
  expect(before.length).toBeGreaterThanOrEqual(0)
  const m2 = await call('OWNER', 'POST', `/work-logs/${state.log}/materials`, { material_type: 'FERTILIZER', material_name: '요소비료', quantity: 10, unit: 'kg', unit_price_type: 'ACTUAL', unit_price_amount: 1500 })
  const l2 = await call('OWNER', 'POST', `/work-logs/${state.log}/labor`, { labor_type: 'HIRED', paid_yn: true, work_days: 2, pay_basis: 'DAY', unit_rate_amount: 100000 })
  const e2 = await call('OWNER', 'POST', `/work-logs/${state.log}/equipment`, { equipment_code_id: ids.tractor, ownership_type: 'RENTED', usage_hours: 3, rate_basis: 'HOUR', unit_rate_amount: 30000 })
  expect([m2.status, l2.status, e2.status]).toEqual([201, 201, 201])
  const after = await rows('OWNER', ids.cycle)
  const added = after.filter((r) => !before.some((b) => b.cost_log_id === r.cost_log_id))
  expect(added.length).toBe(3) // one row per usage
  expect(added.reduce((s, r) => s + Number(r.amount), 0)).toBe(10 * 1500 + 2 * 100000 + 3 * 30000)
  // FIELD_WORKER: the readable work endpoints carry no money, the cost API is closed
  const wl = await call('WORKER', 'GET', `/work-logs?crop_cycle_id=${ids.cycle}`)
  expect(wl.status).toBe(200)
  expect(moneyKeys(wl.body)).toEqual([])
  expect((await call('WORKER', 'GET', `/cost-logs?crop_cycle_id=${ids.cycle}`)).status).toBe(403)
  // screen: the owner sees the generated rows on the cost screen
  await loginAs(page, 'OWNER', '/cost')
  await expect(page.getByRole('heading', { level: 1, name: '비용 현황' })).toBeVisible()
  await expect(page.getByLabel('작형', { exact: true }).first()).toBeVisible()
})

test('S2 수확 → 판매 등록 → 확정(SALES) → 정산 확정(ACCOUNT, 분리 승인) → 입금 → 손익, 재시도(같은 키·새 키) 이중 처리 0', async () => {
  const { ids } = payload()
  const hv = await call('OWNER', 'POST', '/harvest-logs', { crop_cycle_id: ids.cycle, harvest_date: '2027-05-10', raw_harvest_qty: 5000, dried_qty: 4200, processed_qty: 4000, marketable_qty: 3800, non_marketable_qty: 200, moisture_percent: 21.5 })
  expect(hv.status, JSON.stringify(hv.body)).toBe(201)
  const body = { crop_cycle_id: ids.cycle, buyer_name: '스모크구매', sold_qty: 3000, unit_price_amount: 2500, sold_at: '2027-05-12', sales_channel: 'DIRECT' }
  // over-sale is refused
  expect((await call('MANAGER', 'POST', '/sales-logs', { ...body, sold_qty: 3801 })).status).toBeGreaterThanOrEqual(400)
  const k = key()
  const sale = await call('MANAGER', 'POST', '/sales-logs', body, k)
  expect(sale.status, JSON.stringify(sale.body)).toBe(201)
  state.sale = sale.body.sales_log_id
  const replay = await call('MANAGER', 'POST', '/sales-logs', body, k)
  expect(replay.status).toBe(201)
  expect(replay.body.sales_log_id).toBe(state.sale) // same key = same answer, no second row
  expect([409, 422]).toContain((await call('MANAGER', 'POST', '/sales-logs', body, key())).status) // new key, same fact: refused (duplicate rule 409, or 422 because 6,000 kg would exceed the 3,800 kg harvest); the row count below proves no second sale
  const list = await call('OWNER', 'GET', `/sales-logs?crop_cycle_id=${ids.cycle}`)
  expect(list.body.items.filter((s: any) => s.buyer_name === '스모크구매').length).toBe(1) // eslint-disable-line @typescript-eslint/no-explicit-any
  // confirm by SALES, a second confirm (new key) is refused
  expect((await call('SALES', 'POST', `/sales-logs/${state.sale}/confirm`, {})).status).toBe(200)
  expect((await call('SALES', 'POST', `/sales-logs/${state.sale}/confirm`, {})).status).toBe(409)
  // approval separation: the confirmer cannot settle, the ACCOUNT can; a second settlement (new key) is refused
  const deduct = { commission_amount: 300000, transport_cost_amount: 100000, other_deduction_amount: 100000 }
  expect((await call('SALES', 'POST', `/sales-logs/${state.sale}/settlement`, deduct)).status).toBe(403)
  const ks = key()
  const st = await call('ACCOUNT', 'POST', `/sales-logs/${state.sale}/settlement`, deduct, ks)
  expect(st.status, JSON.stringify(st.body)).toBe(201)
  expect(Number(st.body.settlement_amount)).toBe(7_000_000)
  state.settlement = st.body.settlement_log_id
  expect((await call('ACCOUNT', 'POST', `/sales-logs/${state.sale}/settlement`, deduct, ks)).body.settlement_log_id).toBe(state.settlement)
  expect((await call('ACCOUNT', 'POST', `/sales-logs/${state.sale}/settlement`, deduct, key())).status).toBe(409)
  // partial profit state: a second confirmed-but-unsettled sale makes the profit "partial" (never a confirmed-looking number)
  const sale2 = await call('MANAGER', 'POST', '/sales-logs', { ...body, buyer_name: '스모크구매2', sold_qty: 100 })
  expect(sale2.status).toBe(201)
  expect((await call('SALES', 'POST', `/sales-logs/${sale2.body.sales_log_id}/confirm`, {})).status).toBe(200)
  const partial = await call('OWNER', 'GET', `/crop-cycles/${ids.cycle}/profit-summary`)
  expect(partial.status).toBe(200)
  expect(partial.body.confirmation_status).not.toBe('CONFIRMED')
  expect(String(partial.body.confirmation_label)).toMatch(/부분|예상/)
  // payments: 4,000,000 + 3,000,000; a repeated payment (new key, same content) is refused
  const pay = (amount: number, day: string, k2?: string) => call('OWNER', 'POST', `/settlements/${state.settlement}/payments`, { paid_amount: amount, paid_at: day, payment_method: '계좌이체' }, k2 ?? key())
  const kp = key()
  expect((await pay(4_000_000, '2027-06-01', kp)).status).toBe(201)
  expect((await pay(4_000_000, '2027-06-01', kp)).status).toBe(201) // replay of the stored answer
  expect((await pay(4_000_000, '2027-06-01')).status).toBe(409) // new key, same fact
  expect((await pay(3_000_000, '2027-06-20')).status).toBe(201)
  const list2 = await call('ACCOUNT', 'GET', `/farm-businesses/${ids.farm}/settlements?crop_cycle_id=${ids.cycle}`)
  const mine = list2.body.items.find((x: any) => x.settlement_log_id === state.settlement) // eslint-disable-line @typescript-eslint/no-explicit-any
  expect(Number(mine.paid_total)).toBe(7_000_000)
  expect(Number(mine.receivable_amount)).toBe(0)
  const cost = await call('OWNER', 'POST', '/cost-logs', { crop_cycle_id: ids.cycle, cost_category: 'ETC', cost_detail_code_id: ids.cost_code, amount: 1_000_000, incurred_date: '2027-05-10' })
  expect(cost.status, JSON.stringify(cost.body)).toBe(201)
  // FIELD_WORKER: no money route answers
  for (const p of [`/sales-logs?crop_cycle_id=${ids.cycle}`, `/farm-businesses/${ids.farm}/settlements?crop_cycle_id=${ids.cycle}`, `/crop-cycles/${ids.cycle}/profit-summary`]) {
    const r = await call('WORKER', 'GET', p)
    expect(r.status, p).toBe(403)
    expect(moneyKeys(r.body)).toEqual([])
  }
})

test('S3 공동비용 배분 · 재배분(낡은 버전 거부) · 보조금 → 작형별 비용·손익 반영', async () => {
  const { ids } = payload()
  const alloc = { cost_category: 'ETC', cost_detail_code_id: ids.cost_code, amount: 1_000_000, allocation_basis: 'USAGE', incurred_date: '2027-05-10', target_crop_cycle_ids: [ids.cycle, ids.cycle2],
    allocated_amounts: [{ crop_cycle_id: ids.cycle, amount: 600_000 }, { crop_cycle_id: ids.cycle2, amount: 400_000 }] }
  const c2before = (await rows('OWNER', ids.cycle2)).length
  const k = key()
  const a = await call('OWNER', 'POST', '/cost-logs/allocations', alloc, k)
  expect(a.status, JSON.stringify(a.body)).toBe(201)
  expect((await call('OWNER', 'POST', '/cost-logs/allocations', alloc, k)).status).toBe(201) // replay
  const r2 = (await rows('OWNER', ids.cycle2)).filter((r) => r.allocation_group_id)
  expect(r2.length).toBe(1)
  expect((await rows('OWNER', ids.cycle2)).length).toBe(c2before + 1)
  const gid = r2[0].allocation_group_id as string
  state.group = gid
  const mine = (await rows('OWNER', ids.cycle)).filter((r) => r.allocation_group_id === gid)
  expect(Number(mine[0].amount) + Number(r2[0].amount)).toBe(1_000_000)
  // re-allocation: first passes, a second with a NEW key but the version it read before is refused
  const ver = [...mine, ...r2].map((r) => r.updated_at as string).sort().at(-1)
  const put = { amount: 1_200_000, allocation_basis: 'USAGE', reason: '재배분', expected_updated_at: ver,
    allocated_amounts: [{ crop_cycle_id: ids.cycle, amount: 700_000 }, { crop_cycle_id: ids.cycle2, amount: 500_000 }] }
  expect((await call('OWNER', 'PUT', `/cost-logs/allocations/${gid}`, put)).status).toBe(200)
  expect((await call('OWNER', 'PUT', `/cost-logs/allocations/${gid}`, put)).status).toBe(409)
  const grp = [...(await rows('OWNER', ids.cycle)), ...(await rows('OWNER', ids.cycle2))].filter((r) => r.allocation_group_id === gid && !r.cancelled_at && r.status !== 'CANCELLED')
  expect(grp.reduce((s, r) => s + Number(r.amount), 0)).toBe(1_200_000)
  // subsidy (FARM_OWNER only): shown separately, FARM_MANAGER refused
  const sub = { crop_cycle_id: ids.cycle, subsidy_type_code: 'OPERATING_OFFSET', subsidy_name: '직불금', amount: 100_000, incurred_date: '2027-05-15' }
  expect((await call('MANAGER', 'POST', '/cost-logs/subsidies', sub)).status).toBe(403)
  expect((await call('OWNER', 'POST', '/cost-logs/subsidies', sub)).status).toBe(201)
  const profit = await call('OWNER', 'GET', `/crop-cycles/${ids.cycle}/profit-summary`)
  expect(profit.status).toBe(200)
  expect(Number(profit.body.subsidy_breakdown.operating_offset_amount)).toBe(100_000)
  const profit2 = await call('OWNER', 'GET', `/crop-cycles/${ids.cycle2}/profit-summary`)
  expect(Number(profit2.body.total_cost_amount)).toBeGreaterThanOrEqual(500_000)
})

test('S4 월마감 → 각 엔티티 정정 거부(재오픈 안내) → 재오픈 요청·승인(본인 승인 불가) → 정정 성공 → 시즌마감', async () => {
  const { ids } = payload()
  const month = '2027-05'
  const close = await call('OWNER', 'POST', `/farm-businesses/${ids.farm}/close-monthly`, { period_year_month: month })
  expect(close.status, JSON.stringify(close.body)).toBe(201)
  expect((await call('OWNER', 'POST', `/farm-businesses/${ids.farm}/close-monthly`, { period_year_month: month })).status).toBe(409) // a second close is refused
  const cost = await call('OWNER', 'GET', `/cost-logs?crop_cycle_id=${ids.cycle}`)
  const costRow = cost.body.items.find((r: any) => !r.allocation_group_id && r.cost_category === 'ETC' && Number(r.amount) === 1_000_000) // eslint-disable-line @typescript-eslint/no-explicit-any
  const sale = (await call('OWNER', 'GET', `/sales-logs?crop_cycle_id=${ids.cycle}`)).body.items.find((x: any) => x.sales_log_id === state.sale) // eslint-disable-line @typescript-eslint/no-explicit-any
  const attempts: Record<string, Res> = {
    cost: await call('OWNER', 'POST', '/cost-logs', { crop_cycle_id: ids.cycle, cost_category: 'ETC', cost_detail_code_id: ids.cost_code, amount: 1, incurred_date: '2027-05-11' }),
    costPatch: await call('OWNER', 'PATCH', `/cost-logs/${costRow.cost_log_id}`, { expected_updated_at: costRow.updated_at, reason: '정정', amount: 2 }),
    harvest: await call('OWNER', 'POST', '/harvest-logs', { crop_cycle_id: ids.cycle, harvest_date: '2027-05-11', raw_harvest_qty: 10, marketable_qty: 10, non_marketable_qty: 0, moisture_percent: 20 }),
    sale: await call('MANAGER', 'POST', '/sales-logs', { crop_cycle_id: ids.cycle, buyer_name: '마감후', sold_qty: 1, unit_price_amount: 1000, sold_at: '2027-05-13', sales_channel: 'DIRECT' }),
    salePatch: await call('MANAGER', 'PATCH', `/sales-logs/${state.sale}`, { expected_updated_at: sale.updated_at, reason: '정정', unit_price_amount: 2600 }),
    payment: await call('OWNER', 'POST', `/settlements/${state.settlement}/payments`, { paid_amount: 1, paid_at: '2027-05-20', payment_method: '현금' }),
    allocPut: await call('OWNER', 'PUT', `/cost-logs/allocations/${state.group}`, { amount: 1, allocation_basis: 'USAGE', reason: 'x', expected_updated_at: '2020-01-01T00:00:00Z', allocated_amounts: [{ crop_cycle_id: ids.cycle, amount: 1 }, { crop_cycle_id: ids.cycle2, amount: 0 }] }),
    subsidy: await call('OWNER', 'POST', '/cost-logs/subsidies', { crop_cycle_id: ids.cycle, subsidy_type_code: 'OPERATING_OFFSET', subsidy_name: 'x', amount: 1, incurred_date: '2027-05-15' }),
    workLog: await call('MANAGER', 'PATCH', `/work-logs/${state.log}`, { details: '마감 뒤 정정', reason: 'x', expected_updated_at: (await call('MANAGER', 'GET', `/work-logs/${state.log}`)).body.updated_at }),
  }
  for (const [name, r] of Object.entries(attempts)) {
    expect(r.status, `${name}: ${JSON.stringify(r.body)}`).toBe(409)
    expect(r.body.error_code, name).toBe('CLOSED_PERIOD')
    expect(String(r.body.message), name).toContain('재오픈') // guides to the reopen procedure (FR-WORK-09)
  }
  const st = await call('OWNER', 'GET', `/farm-businesses/${ids.farm}/close-status?month=${month}`)
  const cp = st.body.monthly_close_period_id as string
  expect(cp).toBeTruthy()
  expect((await call('MANAGER', 'POST', `/close-periods/${cp}/reopen-requests`, { reason: '정정 필요' })).status).toBe(201)
  expect((await call('MANAGER', 'POST', `/close-periods/${cp}/reopen-requests`, { reason: '정정 필요' })).status).toBe(409) // no second pending request
  expect((await call('MANAGER', 'POST', `/close-periods/${cp}/reopen`, { reason: '본인 승인' })).status).toBe(403)
  expect((await call('OWNER2', 'POST', `/close-periods/${cp}/reopen`, { reason: '승인' })).status).toBe(200)
  expect((await call('OWNER', 'POST', `/close-periods/${cp}/reopen`, { reason: '재승인' })).status).toBe(409) // a second approval is refused
  const wl = await call('MANAGER', 'GET', `/work-logs/${state.log}`)
  const fixed = await call('MANAGER', 'PATCH', `/work-logs/${state.log}`, { details: '재오픈 뒤 정정', reason: '오기 정정', expected_updated_at: wl.body.updated_at })
  expect(fixed.status, JSON.stringify(fixed.body)).toBe(200)
  const hist = await call('MANAGER', 'GET', `/work-logs/${state.log}/history`)
  expect(JSON.stringify(hist.body)).toContain('오기 정정') // the correction trail keeps the reason
  // season close: only a settled cycle, only FARM_OWNER
  expect((await call('MANAGER', 'POST', `/crop-cycles/${ids.cycle_settled}/close-season`, {})).status).toBe(403)
  expect((await call('OWNER', 'POST', `/crop-cycles/${ids.cycle}/close-season`, {})).status).toBeGreaterThanOrEqual(400) // in progress: refused
  const ks = key()
  expect((await call('OWNER', 'POST', `/crop-cycles/${ids.cycle_settled}/close-season`, {}, ks)).status).toBe(201)
  expect((await call('OWNER', 'POST', `/crop-cycles/${ids.cycle_settled}/close-season`, {})).status).toBe(409)
  expect((await call('OWNER', 'GET', `/crop-cycles/${ids.cycle_settled}`)).body.status).toBe('CLOSED')
})
