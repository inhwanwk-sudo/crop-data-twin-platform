// @trace FR-AUTH-26 FR-AUTH-27 FR-AUTH-15 FR-FIELD-01 FR-CYCLE-01 FR-WORK-01 FR-WORK-04 FR-MATERIAL-01 FR-LABOR-01 FR-EQUIP-01 FR-COST-01 FR-HARV-01
// @trace FR-SALE-01 FR-SALE-03 FR-SALE-04 FR-SETTLE-01 FR-SETTLE-06 FR-PROFIT-01 FR-PROFIT-04 FR-PROFIT-07 FR-STORE-04 FR-DISASTER-02 FR-STORE-03
// @trace FR-AUTH-19 FR-AUTH-20 FR-AUTH-21 FR-AUTH-22 FR-WORK-09 FR-AUTH-04 FR-MENU-01
// WO-503 (qa): ONE continuous chain against the REAL backend in a throwaway dev schema `test_<hex>` (never farm_db public): a brand-new user signs up with the
// stub OTP, opens a preparation account (FARM_STARTUP_PREP), registers a field and a crop cycle, is refused on money routes until the account is converted, then
// the same crop cycle runs through work (offline outbox), usages -> costs, harvest -> sale -> confirm -> settlement -> payment, profit (cash / management,
// breakeven), the month close with the six refused writes, and the reopen request / approval. A second crop cycle carries the Extended variants (lot allocation
// sale, disposal approval, disaster) whose losses must reach the profit screen as loss_factors without touching the net profit.
// The driver (outside the repository) creates the schema, seeds MANAGER / SALES / ACCOUNT / WORKER (phones verified) and the code ids, installs a stub SMS sender
// that writes the OTP to a scratch file (path in E2E_OTP_FILE), starts uvicorn and runs this file; users and ids arrive through E2E_USERS_JSON only.
// Supporting evidence, no TC-ID claimed. Every money / approval step is retried with the SAME key (replay) and a NEW key (no second row, no second state change).
import { test, expect, type APIRequestContext, type Page } from '@playwright/test'
import { readFileSync } from 'node:fs'
import { expandAllGroups, sidebarLeaves } from '../menu/support/helpers'
import { payload, API, moneyKeys } from '../qa_w2_gate/support/realHelpers'

declare const process: { env: Record<string, string | undefined> }
declare const Buffer: { from(s: string, enc: string): unknown }
const JPEG_B64 = '/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAA0JCgsKCA0LCgsODg0PEyAVExISEyccHhcgLikxMC4pLSwzOko+MzZGNywtQFdBRkxOUlNSMj5aYVpQYEpRUk//2wBDAQ4ODhMREyYVFSZPNS01T09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT0//wAARCAAeACgDASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwCeiiivPOcKKKKACiiigAooooAKKKKACiiigD//2Q=='

const key = () => `w5chain-${Math.random().toString(16).slice(2)}-${Date.now()}`
const fmt = (n: number) => n.toLocaleString('ko-KR', { maximumFractionDigits: 2 })
const won = (n: number) => `${fmt(n)}원`
const region = (page: Page, name: string) => page.getByRole('region', { name })
const flash = (page: Page, text: string | RegExp) => page.getByRole('status').filter({ hasText: text })
type Res = { status: number; body: any } // eslint-disable-line @typescript-eslint/no-explicit-any
type Cred = { user_id: string; password: string }

// The brand-new owner exists only inside this run: random id and password are made here and kept in memory, never written anywhere.
const rnd = () => Math.random().toString(16).slice(2, 10)
const NEW: Cred = { user_id: `w5n${rnd()}`, password: `Pw-${rnd()}${rnd()}-1aA` }
const NEW_PHONE = `010${String(Math.floor(10000000 + Math.random() * 89999999))}`
const creds = (who: string): Cred => (who === 'NEW' ? NEW : payload().users[who])

let request: APIRequestContext
const tokens = new Map<string, string>()
async function token(who: string): Promise<string> {
  const hit = tokens.get(who)
  if (hit) return hit
  const r = await request.post(`${API}/auth/login`, { data: creds(who) })
  expect(r.status(), `login ${who}`).toBe(200)
  const v = (await r.json()).access_token as string
  tokens.set(who, v)
  return v
}
const S: Record<string, any> = {} // eslint-disable-line @typescript-eslint/no-explicit-any
async function call(who: string, method: 'GET' | 'POST' | 'PATCH' | 'PUT', path: string, data?: unknown, k: string | null = null, multipart?: Record<string, unknown>): Promise<Res> {
  const t = await token(who)
  const sep = path.includes('?') ? '&' : '?'
  const url = `${API}${path}${path.includes('farm_business_id') || !S.farm ? '' : `${sep}farm_business_id=${S.farm}`}`
  const headers: Record<string, string> = { Authorization: `Bearer ${t}` }
  if (method !== 'GET') headers['Idempotency-Key'] = k ?? key()
  const r = await request.fetch(url, { method, headers, ...(multipart ? { multipart: multipart as never } : { data: data as never }) })
  let body: any = null // eslint-disable-line @typescript-eslint/no-explicit-any
  try {
    body = await r.json()
  } catch {
    body = null
  }
  return { status: r.status(), body }
}
async function login(page: Page, who: string, redirect: string) {
  const c = creds(who)
  await page.goto(`/login?redirect=${encodeURIComponent(redirect)}`)
  await page.getByLabel('사용자 ID').fill(c.user_id)
  await page.getByLabel('비밀번호', { exact: true }).fill(c.password)
  await page.getByRole('button', { name: '로그인' }).click()
  await expect(page).not.toHaveURL(/\/login/)
}
const costRows = async (cycle: string) => (await call('NEW', 'GET', `/cost-logs?crop_cycle_id=${cycle}&limit=200`)).body.items as Array<Record<string, any>> // eslint-disable-line @typescript-eslint/no-explicit-any
const liveSum = (rows: Array<Record<string, any>>) => rows.filter((r) => !r.cancelled_at && r.status !== 'CANCELLED').reduce((s, r) => s + Number(r.amount), 0) // eslint-disable-line @typescript-eslint/no-explicit-any
const profit = async (cycle: string, basis = 'MANAGEMENT') => (await call('NEW', 'GET', `/crop-cycles/${cycle}/profit-summary?basis=${basis}`)).body
const SETTLE0 = { commission_amount: 0, transport_cost_amount: 0, other_deduction_amount: 0 }

test.beforeAll(async ({ playwright }) => {
  request = await playwright.request.newContext()
})
test.describe.configure({ mode: 'serial' })

test('① 가입(OTP 스텁) → 준비 계정 → 필지·작형 등록 → 금액 경로 거부 → 정식 전환 → 같은 호출 성공 → 구성원 초대·배정', async ({ page }) => {
  const { ids } = payload()
  const otp = () => JSON.parse(readFileSync(process.env.E2E_OTP_FILE as string, 'utf-8')) as Record<string, string>
  // a wrong code is refused, the right one gives a signup token; a second sign-up with the same id is refused
  const send = await request.post(`${API}/auth/otp/send`, { data: { phone_number: NEW_PHONE } })
  expect(send.status()).toBe(200)
  const bad = await request.post(`${API}/auth/otp/verify`, { data: { phone_number: NEW_PHONE, code: '000000' } })
  expect(bad.status()).toBeGreaterThanOrEqual(400)
  expect(bad.status()).toBeLessThan(500)
  const code = otp()[NEW_PHONE]
  expect(code).toMatch(/^\d{6}$/)
  const ver = await request.post(`${API}/auth/otp/verify`, { data: { phone_number: NEW_PHONE, code } })
  expect(ver.status()).toBe(200)
  const signup_token = (await ver.json()).signup_token
  const body = { user_id: NEW.user_id, username: 'W5신규농가', phone_number: NEW_PHONE, signup_token, password: NEW.password, terms_agreed: true, privacy_agreed: true }
  expect((await request.post(`${API}/auth/signup`, { data: body })).status()).toBe(201)
  expect((await request.post(`${API}/auth/signup`, { data: body })).status()).toBeGreaterThanOrEqual(400) // the token is used up / the id exists

  // preparation account: a field and a crop cycle can be registered, money cannot be written
  const farm = await call('NEW', 'POST', '/farm-businesses', { business_name: 'W5 영농준비', business_type: 'FARM_STARTUP_PREP' })
  expect(farm.status, JSON.stringify(farm.body)).toBe(201)
  S.farm = farm.body.farm_business_id
  const poly = { type: 'Polygon', coordinates: [[[126.4, 34.99], [126.401, 34.99], [126.401, 34.991], [126.4, 34.991], [126.4, 34.99]]] }
  const f1 = await call('NEW', 'POST', '/fields', { name: '1번 논', location: poly, area_m2: 3000, soil_type: '식양토' })
  expect(f1.status, JSON.stringify(f1.body)).toBe(201)
  S.field = f1.body.field_id
  const cyc = { field_id: S.field, season_year: 2027, crop_id: ids.crop, variety_id: ids.variety, cultivation_type: 'TRANSPLANT_GENERAL' }
  const c1 = await call('NEW', 'POST', '/crop-cycles', cyc)
  expect(c1.status, JSON.stringify(c1.body)).toBe(201)
  S.cycle = c1.body.crop_cycle_id as string
  expect(S.cycle).toMatch(/^2027-A\d{2}-RICE-.+-TRANSPLANT_GENERAL-0001$/) // one human-readable id from here to the profit (ADR-0006)
  const cost1 = { crop_cycle_id: S.cycle, cost_category: 'ETC', cost_detail_code_id: ids.cost_code, amount: 1000, incurred_date: '2027-05-04' }
  const refused = await call('NEW', 'POST', '/cost-logs', cost1)
  expect(refused.status, JSON.stringify(refused.body)).toBe(403)
  // (reads by a preparation account: the criteria name writes only - FR-AUTH-06 / ADR-0176 - so nothing is asserted about GET, the answer is below 500)
  expect((await call('NEW', 'GET', `/cost-logs?crop_cycle_id=${S.cycle}`)).status).toBeLessThan(500)
  // conversion (once), then the SAME call passes
  const conv = await call('NEW', 'POST', `/farm-businesses/${S.farm}/convert`, { business_type: 'INDIVIDUAL_FARMER' })
  expect(conv.status, JSON.stringify(conv.body)).toBe(200)
  expect((await call('NEW', 'POST', `/farm-businesses/${S.farm}/convert`, { business_type: 'INDIVIDUAL_FARMER' })).status).toBe(409)
  expect((await call('NEW', 'POST', '/cost-logs', cost1)).status).toBe(201)
  expect((await call('NEW', 'GET', `/crop-cycles/${S.cycle}`)).body.crop_cycle_id).toBe(S.cycle) // the id did not change with the conversion

  // members: the owner invites by phone, each invitee accepts; the worker is assigned to the cycle
  for (const [who, role] of [['MANAGER', 'FARM_MANAGER'], ['SALES', 'SALES_MANAGER'], ['ACCOUNT', 'ACCOUNT_MANAGER'], ['WORKER', 'FIELD_WORKER']] as const) {
    const inv = await call('NEW', 'POST', `/farm-businesses/${S.farm}/invitations`, { invited_phone_number: ids.phones[who], invited_role_code: role })
    expect(inv.status, `${who}: ${JSON.stringify(inv.body)}`).toBe(201)
    const acc = await call(who, 'POST', `/invitations/${inv.body.invitation_id}/accept`, {})
    expect(acc.status, `${who}: ${JSON.stringify(acc.body)}`).toBe(200)
  }
  const asg = await call('NEW', 'POST', `/fields/${S.field}/assignments`, { user_id: creds('WORKER').user_id, crop_cycle_id: S.cycle })
  expect(asg.status, JSON.stringify(asg.body)).toBe(201)
  // screen: the new owner logs in and sees the final sidebar (25) ; the roles see theirs (FM 21, FW 8, SM 8, AM 10: rule output of WO-429)
  await login(page, 'NEW', '/forbidden')
  await expandAllGroups(page)
  await expect(sidebarLeaves(page)).toHaveCount(25)
})

test('② 작업계획 → 오프라인 작업일지 동기화(재전송 중복 0) → 자재·인력·장비 투입 → 비용 한 사실 한 행, 수정이 비용에 연쇄, FIELD_WORKER 금액 0', async ({ page }) => {
  const plan = await call('NEW', 'POST', '/work-plans', { crop_cycle_id: S.cycle, work_code_id: payload().ids.work_code, planned_date: '2027-05-03', target_quantity: 1, assignee_id: payload().ids.worker_id })
  expect(plan.status, JSON.stringify(plan.body)).toBe(201)
  const item = {
    client_temp_id: `w5-${Date.now()}`, crop_cycle_id: S.cycle, work_code_id: payload().ids.work_code, log_date: '2027-05-03', work_plan_id: plan.body.work_plan_id,
    materials: [{ client_temp_id: 'm1', material_type: 'FERTILIZER', material_name: '복합비료', quantity: 4, unit: 'kg', unit_price_type: 'ACTUAL' }],
    labor: [{ client_temp_id: 'l1', labor_type: 'HIRED', paid_yn: true, work_days: 1, pay_basis: 'DAY' }],
    equipment: [{ client_temp_id: 'e1', equipment_code_id: payload().ids.tractor, ownership_type: 'OWNED', usage_hours: 2 }],
  }
  expect((await call('NEW', 'GET', `/crop-cycles/${S.cycle}`)).body.status).toBe('PLANNED')
  const first = await call('WORKER', 'POST', '/work-logs/sync', { items: [item] })
  expect(first.status, JSON.stringify(first.body)).toBe(200)
  expect(first.body.results[0].status).toBe('SYNCED')
  expect((await call('NEW', 'GET', `/crop-cycles/${S.cycle}`)).body.status).toBe('IN_PROGRESS') // the first work log starts the cycle (ADR-0010)
  expect(moneyKeys(first.body)).toEqual([])
  const again = await call('WORKER', 'POST', '/work-logs/sync', { items: [item] }) // the recovery resends the whole batch
  expect(again.body.results[0].status).toBe('DUPLICATE')
  const logs = await call('NEW', 'GET', `/work-logs?crop_cycle_id=${S.cycle}`)
  expect(logs.body.items.length).toBe(1)
  S.log = logs.body.items[0].work_log_id
  // the contradicting resend is kept for review, never overwritten (ADR-0018)
  const clash = await call('WORKER', 'POST', '/work-logs/sync', { items: [{ ...item, details: '현장에서 고친 값' }] })
  expect(clash.body.results[0].status).toBe('CONFLICT')
  expect((await call('NEW', 'GET', `/work-logs?crop_cycle_id=${S.cycle}`)).body.items.length).toBe(1)
  // pricing: one cost row per usage, the sum is derived by hand from the request values
  const before = await costRows(S.cycle)
  const m = await call('NEW', 'POST', `/work-logs/${S.log}/materials`, { material_type: 'FERTILIZER', material_name: '요소비료', quantity: 10, unit: 'kg', unit_price_type: 'ACTUAL', unit_price_amount: 1500 })
  const l = await call('NEW', 'POST', `/work-logs/${S.log}/labor`, { labor_type: 'HIRED', paid_yn: true, work_days: 2, pay_basis: 'DAY', unit_rate_amount: 100000 })
  const e = await call('NEW', 'POST', `/work-logs/${S.log}/equipment`, { equipment_code_id: payload().ids.tractor, ownership_type: 'RENTED', usage_hours: 3, rate_basis: 'HOUR', unit_rate_amount: 30000 })
  expect([m.status, l.status, e.status]).toEqual([201, 201, 201])
  const after = await costRows(S.cycle)
  const added = after.filter((r) => !before.some((b) => b.cost_log_id === r.cost_log_id))
  expect(added.length).toBe(3)
  expect(liveSum(added)).toBe(10 * 1500 + 2 * 100000 + 3 * 30000)
  // edits cascade: labor 2 -> 3 days (300,000), material 10 -> 20 kg (30,000), still one row each
  const lu = l.body.labor_usage_id, mu = m.body.input_usage_id
  expect((await call('NEW', 'PATCH', `/labor-usages/${lu}`, { work_days: 3, reason: '정정' })).status).toBe(200)
  expect((await call('NEW', 'PATCH', `/material-usages/${mu}`, { quantity: 20, reason: '정정' })).status).toBe(200)
  const edited = await costRows(S.cycle)
  expect(edited.length).toBe(after.length) // an edit adds no row
  expect(liveSum(edited) - liveSum(before)).toBe(20 * 1500 + 3 * 100000 + 3 * 30000)
  S.cost_total = 1000 + 20 * 1500 + 3 * 100000 + 3 * 30000 // 1,000 (step 1) + 30,000 + 300,000 + 90,000 = 421,000
  expect(liveSum(edited)).toBe(S.cost_total)
  // FIELD_WORKER: readable work endpoints carry no money, the cost API is closed
  const wl = await call('WORKER', 'GET', `/work-logs?crop_cycle_id=${S.cycle}`)
  expect(wl.status).toBe(200)
  expect(moneyKeys(wl.body)).toEqual([])
  for (const p of [`/work-logs/${S.log}`, `/work-logs/${S.log}/materials`, `/work-logs/${S.log}/labor`, `/work-logs/${S.log}/equipment`]) {
    const r = await call('WORKER', 'GET', p)
    expect(r.status, p).toBeLessThan(500)
    expect(moneyKeys(r.body), p).toEqual([])
  }
  expect((await call('WORKER', 'GET', `/cost-logs?crop_cycle_id=${S.cycle}`)).status).toBe(403)
  await login(page, 'NEW', '/cost')
  await expect(page.getByRole('heading', { level: 1, name: '비용 현황' })).toBeVisible()
  await login(page, 'WORKER', '/forbidden')
  await expandAllGroups(page)
  await expect(sidebarLeaves(page)).toHaveCount(8)
})

test('③ 수확 → 판매 → 판매 확정(SALES) → 정산 확정(ACCOUNT, 확정자 ≠ 정산자) → 입금, 재시도(같은 키·새 키) 이중 처리 0, 부분 확정 표시', async () => {
  const hv = await call('NEW', 'POST', '/harvest-logs', { crop_cycle_id: S.cycle, harvest_date: '2027-05-10', raw_harvest_qty: 5000, dried_qty: 4200, processed_qty: 4000, marketable_qty: 3800, non_marketable_qty: 200, moisture_percent: 21.5 })
  expect(hv.status, JSON.stringify(hv.body)).toBe(201)
  const sale = (n: string, qty: number, price: number, at = '2027-05-12') => ({ crop_cycle_id: S.cycle, buyer_name: n, sold_qty: qty, unit_price_amount: price, sold_at: at, sales_channel: 'DIRECT' })
  expect((await call('MANAGER', 'POST', '/sales-logs', sale('초과', 3801, 1))).status).toBeGreaterThanOrEqual(400) // above the marketable quantity
  const k = key()
  const s1 = await call('MANAGER', 'POST', '/sales-logs', sale('체인구매', 3000, 2500), k)
  expect(s1.status, JSON.stringify(s1.body)).toBe(201)
  S.sale1 = s1.body.sales_log_id
  expect((await call('MANAGER', 'POST', '/sales-logs', sale('체인구매', 3000, 2500), k)).body.sales_log_id).toBe(S.sale1)
  expect((await call('MANAGER', 'POST', '/sales-logs', sale('체인구매', 3000, 2500))).status).toBeGreaterThanOrEqual(409) // a new key for the same fact
  expect((await call('NEW', 'GET', `/sales-logs?crop_cycle_id=${S.cycle}`)).body.items.filter((x: any) => x.buyer_name === '체인구매').length).toBe(1) // eslint-disable-line @typescript-eslint/no-explicit-any
  expect((await call('SALES', 'POST', `/sales-logs/${S.sale1}/confirm`, {})).status).toBe(200)
  expect((await call('SALES', 'POST', `/sales-logs/${S.sale1}/confirm`, {})).status).toBe(409)
  const deduct = { commission_amount: 300000, transport_cost_amount: 100000, other_deduction_amount: 100000 }
  expect((await call('SALES', 'POST', `/sales-logs/${S.sale1}/settlement`, deduct)).status).toBe(403) // the confirmer cannot settle
  const ks = key()
  const st = await call('ACCOUNT', 'POST', `/sales-logs/${S.sale1}/settlement`, deduct, ks)
  expect(st.status, JSON.stringify(st.body)).toBe(201)
  expect(Number(st.body.settlement_amount)).toBe(3000 * 2500 - 500000)
  S.settlement = st.body.settlement_log_id
  expect((await call('ACCOUNT', 'POST', `/sales-logs/${S.sale1}/settlement`, deduct, ks)).body.settlement_log_id).toBe(S.settlement)
  expect((await call('ACCOUNT', 'POST', `/sales-logs/${S.sale1}/settlement`, deduct, key())).status).toBe(409)
  // even 1 won: the owner who confirms cannot settle; the partial state is shown while one confirmed sale has no settlement
  const s2 = await call('MANAGER', 'POST', '/sales-logs', sale('1원판매', 1, 1))
  expect(s2.status).toBe(201)
  expect((await call('NEW', 'POST', `/sales-logs/${s2.body.sales_log_id}/confirm`, {})).status).toBe(200)
  expect((await call('NEW', 'POST', `/sales-logs/${s2.body.sales_log_id}/settlement`, SETTLE0)).status).toBe(403)
  const part = await profit(S.cycle)
  expect(part.confirmation_status).toBe('PARTIALLY_CONFIRMED')
  expect(String(part.confirmation_label)).toMatch(/부분|예상/)
  expect((await call('ACCOUNT', 'POST', `/sales-logs/${s2.body.sales_log_id}/settlement`, SETTLE0)).status).toBe(201)
  expect((await profit(S.cycle)).confirmation_status).toBe('CONFIRMED')
  // a third confirmed-but-unsettled sale stays for the closing scene (settlement write after the close)
  const s3 = await call('MANAGER', 'POST', '/sales-logs', sale('마감전미정산', 1, 1, '2027-05-14'))
  expect(s3.status).toBe(201)
  S.sale3 = s3.body.sales_log_id
  expect((await call('SALES', 'POST', `/sales-logs/${S.sale3}/confirm`, {})).status).toBe(200)
  // payments 4,000,000 + 3,000,000 (June, so the May close does not touch them); the repeated payment is refused
  const pay = (amount: number, day: string, k2?: string) => call('NEW', 'POST', `/settlements/${S.settlement}/payments`, { paid_amount: amount, paid_at: day, payment_method: '계좌이체' }, k2 ?? key())
  const kp = key()
  expect((await pay(4_000_000, '2027-06-01', kp)).status).toBe(201)
  expect((await pay(4_000_000, '2027-06-01', kp)).status).toBe(201) // replay of the stored answer
  expect((await pay(4_000_000, '2027-06-01')).status).toBe(409) // new key, same fact
  expect((await pay(3_000_000, '2027-06-20')).status).toBe(201)
  const list = await call('ACCOUNT', 'GET', `/farm-businesses/${S.farm}/settlements?crop_cycle_id=${S.cycle}`)
  const mine = list.body.items.find((x: any) => x.settlement_log_id === S.settlement) // eslint-disable-line @typescript-eslint/no-explicit-any
  expect(Number(mine.paid_total)).toBe(7_000_000)
  expect(Number(mine.receivable_amount)).toBe(0)
  // FIELD_WORKER: no money route answers
  for (const p of [`/sales-logs?crop_cycle_id=${S.cycle}`, `/farm-businesses/${S.farm}/settlements?crop_cycle_id=${S.cycle}`, `/crop-cycles/${S.cycle}/profit-summary`]) {
    const r = await call('WORKER', 'GET', p)
    expect(r.status, p).toBe(403)
    expect(moneyKeys(r.body)).toEqual([])
  }
})

test('③′ 같은 농가 두 번째 작형(Extended 변형): 로트 → 배분 판매(새 키 이중 처리 0) → 폐기 요청·승인(요청자≠승인자) → 재해 → loss_factors', async ({ page }) => {
  const { ids } = payload()
  const f2 = await call('NEW', 'POST', '/fields', { name: '2번 논', location: { type: 'Polygon', coordinates: [[[126.5, 34.99], [126.501, 34.99], [126.501, 34.991], [126.5, 34.991], [126.5, 34.99]]] }, area_m2: 2000, soil_type: '식양토' })
  expect(f2.status).toBe(201)
  const c2 = await call('NEW', 'POST', '/crop-cycles', { field_id: f2.body.field_id, season_year: 2027, crop_id: ids.crop, variety_id: ids.variety, cultivation_type: 'TRANSPLANT_GENERAL' })
  expect(c2.status, JSON.stringify(c2.body)).toBe(201)
  S.cycle2 = c2.body.crop_cycle_id
  const tr = await call('NEW', 'POST', `/crop-cycles/${S.cycle2}/transitions`, { new_status: 'IN_PROGRESS', reason: '정식 시작' }) // a lot needs a running cycle
  expect(tr.status, JSON.stringify(tr.body)).toBe(200)
  expect((await call('NEW', 'POST', '/harvest-logs', { crop_cycle_id: S.cycle2, harvest_date: '2027-05-10', raw_harvest_qty: 2200, marketable_qty: 2000, non_marketable_qty: 200, moisture_percent: 15 })).status).toBe(201)
  const lot = await call('NEW', 'POST', '/storage-lots', { crop_cycle_id: S.cycle2, lot_code: `W5-${rnd()}`, location: '창고 A', initial_qty: 800, unit: 'kg', stored_at: '2027-05-10' })
  expect(lot.status, JSON.stringify(lot.body)).toBe(201)
  S.lot = lot.body.storage_lot_id
  const bal = async () => Number(((await call('NEW', 'GET', `/storage-lots?crop_cycle_id=${S.cycle2}`)).body.items as any[]).find((x) => x.storage_lot_id === S.lot).balance_qty) // eslint-disable-line @typescript-eslint/no-explicit-any
  expect(await bal()).toBe(800)
  const base = { crop_cycle_id: S.cycle2, buyer_name: '로트구매', sold_qty: 300, unit_price_amount: 2000, sold_at: '2027-05-12', sales_channel: 'DIRECT' }
  expect((await call('MANAGER', 'POST', '/sales-logs', base)).status).toBe(422) // a cycle with a lot sells through allocation only (ADR-0055)
  const withAlloc = { ...base, allocations: [{ storage_lot_id: S.lot, allocated_qty: 300 }] }
  const k = key()
  const s = await call('MANAGER', 'POST', '/sales-logs', withAlloc, k)
  expect(s.status, JSON.stringify(s.body)).toBe(201)
  expect((await call('MANAGER', 'POST', '/sales-logs', withAlloc, k)).body.sales_log_id).toBe(s.body.sales_log_id)
  expect((await call('MANAGER', 'POST', '/sales-logs', withAlloc)).status).toBe(409)
  expect(await bal()).toBe(500) // taken once
  expect((await call('SALES', 'POST', `/sales-logs/${s.body.sales_log_id}/confirm`, {})).status).toBe(200)
  expect((await call('SALES', 'POST', `/sales-logs/${s.body.sales_log_id}/confirm`, {})).status).toBe(409)
  expect((await call('ACCOUNT', 'POST', `/sales-logs/${s.body.sales_log_id}/settlement`, SETTLE0)).status).toBe(201)
  expect((await call('ACCOUNT', 'POST', `/sales-logs/${s.body.sales_log_id}/settlement`, SETTLE0)).status).toBe(409)
  expect(await bal()).toBe(500)
  // disposal: the manager asks with a photo, the same manager cannot approve, the owner approves once
  const disp = await call('MANAGER', 'POST', `/storage-lots/${S.lot}/disposals`, undefined, null, {
    txn_qty: '50', txn_date: '2027-05-11', reason: '변질로 폐기', channel: 'PC', evidence_photos: { name: 'a.jpg', mimeType: 'image/jpeg', buffer: Buffer.from(JPEG_B64, 'base64') },
  })
  expect(disp.status, JSON.stringify(disp.body)).toBe(201)
  const tid = disp.body.inventory_txn_id
  expect(await bal()).toBe(500) // pending: not in the stock yet
  expect((await call('MANAGER', 'POST', `/inventory-txns/${tid}/approve`, {})).status).toBe(403)
  const ka = key()
  expect((await call('NEW', 'POST', `/inventory-txns/${tid}/approve`, {}, ka)).status).toBe(200)
  expect((await call('NEW', 'POST', `/inventory-txns/${tid}/approve`, {}, ka)).status).toBe(200) // replay
  expect((await call('NEW', 'POST', `/inventory-txns/${tid}/approve`, {})).status).toBe(409) // new key
  expect(await bal()).toBe(450)
  // disaster with an estimate (owner) -> profit loss_factors
  const dis = await call('NEW', 'POST', '/disaster-logs', undefined, null, {
    crop_cycle_id: S.cycle2, disaster_detail_id: ids.typhoon, start_date: '2027-05-11', damaged_area_m2: '500', estimated_loss_amount: '750000',
    evidence_photos: { name: 'd.jpg', mimeType: 'image/jpeg', buffer: Buffer.from(JPEG_B64, 'base64') },
  })
  expect(dis.status, JSON.stringify(dis.body)).toBe(201)
  const p2 = await profit(S.cycle2)
  const lf = p2.loss_factors
  expect(Array.isArray(lf)).toBe(false) // the server sends ONE object here (QA-D-088, fixed in WO-434)
  expect(Number(lf.disaster_estimated_loss_amount)).toBe(750000)
  expect(Number(lf.storage_loss_qty)).toBe(50)
  expect(Number(p2.total_sales_amount)).toBe(300 * 2000)
  expect(Number(p2.net_profit_amount)).toBe(Number(p2.total_sales_amount) - Number(p2.total_cost_amount)) // the loss is shown, never subtracted again (ADR-0055)
  // the screen shows exactly that object in Korean (WO-429 follow-up QA-D-088)
  await login(page, 'NEW', `/profit?crop_cycle_id=${S.cycle2}`)
  await page.getByLabel('손익 기준', { exact: true }).selectOption('MANAGEMENT')
  const LOSS = '손실 요인(MVP-Extended 기능)'
  const row = (label: string) => region(page, LOSS).getByRole('listitem').filter({ hasText: label })
  await expect(region(page, '손익 요약').getByRole('listitem').filter({ hasText: '순이익' })).toContainText(won(Number(p2.net_profit_amount)))
  await expect(row('저장 손실 수량')).toContainText(`${fmt(Number(lf.storage_loss_qty))} kg`)
  await expect(row('재해 손실 추정액')).toContainText(won(Number(lf.disaster_estimated_loss_amount)))
  expect(await region(page, LOSS).innerText()).not.toMatch(/storage_loss|disaster_|unit_cost|is_estimate/)
  // FIELD_WORKER is refused the Extended money reads
  expect((await call('WORKER', 'GET', `/crop-cycles/${S.cycle2}/profit-summary`)).status).toBe(403)
})

test('④ 손익 조회(현금/경영원가)·손익분기가 서버 값과 같고 화면에 그대로 보인다, 로트·재해 없는 작형은 loss_factors == []', async ({ page }) => {
  const cash = await profit(S.cycle, 'CASH')
  const mgmt = await profit(S.cycle, 'MANAGEMENT')
  for (const p of [cash, mgmt]) {
    expect(Number(p.total_sales_amount)).toBe(3000 * 2500 + 1 + 1) // three sales: 7,500,000 + 1 + 1 (hand derived)
    expect(Number(p.net_profit_amount)).toBe(Number(p.total_sales_amount) - Number(p.total_cost_amount))
    expect(p.loss_factors).toEqual([])
  }
  expect(Number(mgmt.total_cost_amount)).toBe(S.cost_total) // 421,000 = what the usages and the one direct cost made
  await login(page, 'NEW', `/profit?crop_cycle_id=${S.cycle}`)
  const card = (label: string) => region(page, '손익 요약').getByRole('listitem').filter({ hasText: label })
  await page.getByLabel('손익 기준', { exact: true }).selectOption('CASH')
  await expect(card('총매출')).toContainText(won(Number(cash.total_sales_amount)))
  await expect(card('총비용')).toContainText(won(Number(cash.total_cost_amount)))
  await expect(card('순이익')).toContainText(won(Number(cash.net_profit_amount)))
  await page.getByLabel('손익 기준', { exact: true }).selectOption('MANAGEMENT')
  await expect(card('총비용')).toContainText(won(Number(mgmt.total_cost_amount)))
  await expect(card('순이익')).toContainText(won(Number(mgmt.net_profit_amount)))
  await expect(region(page, '손익분기')).toContainText('확정된 판매만 사용합니다')
  if (mgmt.breakeven_price_per_kg !== null) await expect(region(page, '손익분기')).toContainText(`${fmt(Number(mgmt.breakeven_price_per_kg))} 원/kg`)
  await expect(region(page, '손실 요인(MVP-Extended 기능)').getByRole('listitem')).toHaveCount(0)
})

test('⑤ 월마감(화면) → 6종 쓰기 전부 409+재오픈 안내·변경 0 → 다른 달 영향 0 → 재오픈 요청·승인(요청자≠승인자, 사유 필수) → 쓰기 성공', async ({ page }) => {
  const month = '2027-05'
  const settledSale = S.sale1
  const closedRows = async () => ({
    sales: (await call('NEW', 'GET', `/sales-logs?crop_cycle_id=${S.cycle}&limit=200`)).body.items.length,
    cost: liveSum(await costRows(S.cycle)),
    logs: (await call('NEW', 'GET', `/work-logs?crop_cycle_id=${S.cycle}`)).body.items.length,
  })
  const before = await closedRows()
  await login(page, 'NEW', '/close')
  await expect(page.getByRole('heading', { level: 1, name: '월마감·시즌마감' })).toBeVisible()
  await page.getByLabel('마감연월', { exact: true }).fill(month)
  await region(page, '월 마감').getByRole('button', { name: '조회' }).click()
  await region(page, '월 마감').getByRole('button', { name: '월 마감 실행' }).click()
  await page.getByRole('form', { name: '월 마감 확인' }).getByRole('button', { name: '마감 실행', exact: true }).click()
  await expect(flash(page, `${month} 월을 마감했습니다`)).toBeVisible()
  expect((await call('NEW', 'POST', `/farm-businesses/${S.farm}/close-monthly`, { period_year_month: month })).status).toBe(409) // a second close
  const st = await call('NEW', 'GET', `/farm-businesses/${S.farm}/close-status?month=${month}`)
  expect(st.body).toMatchObject({ month, monthly_closed: true })
  const cp = st.body.monthly_close_period_id as string
  const attempts: Record<string, Res> = {
    work: await call('NEW', 'POST', '/work-logs', { crop_cycle_id: S.cycle, work_code_id: payload().ids.work_code, log_date: '2027-05-20' }),
    usage: await call('NEW', 'POST', `/work-logs/${S.log}/materials`, { material_type: 'FERTILIZER', material_name: '마감후', quantity: 1, unit: 'kg', unit_price_type: 'ACTUAL', unit_price_amount: 100 }),
    cost: await call('NEW', 'POST', '/cost-logs', { crop_cycle_id: S.cycle, cost_category: 'ETC', cost_detail_code_id: payload().ids.cost_code, amount: 1, incurred_date: '2027-05-21' }),
    sale: await call('MANAGER', 'POST', '/sales-logs', { crop_cycle_id: S.cycle, buyer_name: '마감후', sold_qty: 1, unit_price_amount: 1, sold_at: '2027-05-13', sales_channel: 'DIRECT' }),
    settlement: await call('ACCOUNT', 'POST', `/sales-logs/${S.sale3}/settlement`, SETTLE0),
    payment: await call('NEW', 'POST', `/settlements/${S.settlement}/payments`, { paid_amount: 1, paid_at: '2027-05-22', payment_method: '현금' }),
    offline: await call('WORKER', 'POST', '/work-logs/sync', { items: [{ client_temp_id: `late-${Date.now()}`, crop_cycle_id: S.cycle, work_code_id: payload().ids.work_code, log_date: '2027-05-25' }] }),
  }
  for (const [name, r] of Object.entries(attempts)) {
    if (name === 'offline') {
      expect(r.status).toBe(200) // an offline item fails by itself, the batch answers 200
      expect(r.body.results[0].status, name).toBe('ERROR')
      expect(r.body.results[0].error.error_code, name).toBe('CLOSED_PERIOD')
      expect(String(r.body.results[0].error.message), name).toContain('재오픈')
      continue
    }
    expect(r.status, `${name}: ${JSON.stringify(r.body)}`).toBe(409)
    expect(r.body.error_code, name).toBe('CLOSED_PERIOD')
    expect(String(r.body.message), name).toContain('재오픈') // guides to the reopen procedure (FR-WORK-09)
  }
  expect(await closedRows()).toEqual(before) // the refused calls changed nothing
  // another month is untouched
  expect((await call('NEW', 'POST', '/cost-logs', { crop_cycle_id: S.cycle, cost_category: 'ETC', cost_detail_code_id: payload().ids.cost_code, amount: 1, incurred_date: '2027-06-10' })).status).toBe(201)
  // an Extended write dated in the closed month is refused as well (cycle 2)
  const ext = await call('NEW', 'POST', '/growth-observations', { crop_cycle_id: S.cycle2, growth_stage_detail_id: payload().ids.growth_stage, observed_date: '2027-05-12', plant_height_cm: 12 })
  expect(ext.status, JSON.stringify(ext.body)).toBe(409)
  expect(ext.body.error_code).toBe('CLOSED_PERIOD')
  // reopen: the manager asks, the manager cannot approve, the owner needs a reason, then a second approval is refused
  expect((await call('MANAGER', 'POST', `/close-periods/${cp}/reopen-requests`, { reason: '정정 필요' })).status).toBe(201)
  expect((await call('MANAGER', 'POST', `/close-periods/${cp}/reopen`, { reason: '본인 승인' })).status).toBe(403)
  await login(page, 'NEW', '/close/reopen')
  await region(page, '재오픈 요청 목록').getByRole('button', { name: month, exact: true }).click()
  const detail = region(page, '재오픈 요청 상세')
  await detail.getByRole('button', { name: '재오픈 승인' }).click()
  await expect(detail.getByText('승인 사유를 입력해 주세요.')).toBeVisible()
  await detail.getByLabel('승인 사유').fill('정정 필요 확인')
  await detail.getByRole('button', { name: '재오픈 승인' }).click()
  await expect(flash(page, '재오픈을 승인했습니다')).toBeVisible()
  expect((await call('NEW', 'POST', `/close-periods/${cp}/reopen`, { reason: '재승인' })).status).toBe(409)
  const ok = await call('NEW', 'POST', '/cost-logs', { crop_cycle_id: S.cycle, cost_category: 'ETC', cost_detail_code_id: payload().ids.cost_code, amount: 1, incurred_date: '2027-05-21' })
  expect(ok.status, JSON.stringify(ok.body)).toBe(201)
  // the owner asks for his own reopen: the screen disables the approval with its reason and the server says 403
  const close2 = await call('NEW', 'POST', `/farm-businesses/${S.farm}/close-monthly`, { period_year_month: month })
  expect(close2.status, JSON.stringify(close2.body)).toBe(201)
  const cp2 = (await call('NEW', 'GET', `/farm-businesses/${S.farm}/close-status?month=${month}`)).body.monthly_close_period_id as string
  expect((await call('NEW', 'POST', `/close-periods/${cp2}/reopen-requests`, { reason: '대표자 본인 요청' })).status).toBe(201)
  await login(page, 'NEW', '/close/reopen')
  await region(page, '재오픈 요청 목록').getByRole('button', { name: month, exact: true }).click()
  const d2 = region(page, '재오픈 요청 상세')
  await expect(d2.getByRole('button', { name: '재오픈 승인' })).toBeDisabled()
  await expect(d2.getByText('요청자 본인은 같은 요청을 승인할 수 없습니다')).toBeVisible()
  expect((await call('NEW', 'POST', `/close-periods/${cp2}/reopen`, { reason: 'x' })).status).toBe(403)
  expect((await call('NEW', 'GET', `/farm-businesses/${S.farm}/close-status?month=${month}`)).body.monthly_closed).toBe(true) // still closed
  expect(settledSale).toBeTruthy()
})

test('권한 마감 — 역할별 최종 사이드바(FM 21, SM 8, AM 10)와 타 농가 접근 거부·무토큰 401', async ({ page }) => {
  const counts: Array<[string, number]> = [['MANAGER', 21], ['SALES', 8], ['ACCOUNT', 10]]
  for (const [who, n] of counts) {
    await login(page, who, '/forbidden')
    await expandAllGroups(page)
    await expect(sidebarLeaves(page), who).toHaveCount(n)
    await page.context().clearCookies()
    await page.evaluate(() => window.localStorage.clear())
  }
  // another farm's owner (seeded with a farm of his own) and no token: refused on the smoke routes, nothing of the new farm is returned
  const q = `farm_business_id=${S.farm}`
  for (const p of [`/crop-cycles/${S.cycle}/profit-summary?${q}`, `/sales-logs?${q}&crop_cycle_id=${S.cycle}`, `/cost-logs?${q}&crop_cycle_id=${S.cycle}`,
    `/farm-businesses/${S.farm}/close-status?month=2027-05`, `/farm-businesses/${S.farm}/settlements`, `/storage-lots?${q}`, `/approvals/pending?${q}`]) {
    const other = await call('OTHER', 'GET', p)
    expect(other.status, p).toBe(403)
    expect(JSON.stringify(other.body), p).not.toContain(S.sale1)
    const anon = await request.get(`${API}${p}`)
    expect(anon.status(), p).toBe(401)
  }
})
