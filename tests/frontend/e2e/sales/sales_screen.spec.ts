// @trace FR-SALE-01 FR-SALE-02 FR-SALE-04 FR-SALE-05 FR-SALE-06 FR-SALE-07 FR-AUTH-04
// SCR-SALE-01 (판매 등록), SCR-SALE-02 (판매 목록/확정/수정/판매 취소), SCR-SALE-03 (채널별 순수익 비교).
// MOCK MODE: the sales API, /auth/me and /nav-menu-items are faked at the network boundary (support/fakeSales.ts, shaped after the real backend of
// WO-304/305); login uses the in-repo mock auth adapter. Case ids are the FE cases of docs/traceability/test_cases.csv (current rows, PD-17 re-targeted):
// SCREEN cases SALE-01-05 / 02-04 / 04-06 / 05-03 / 06-06 / 07-13 and ROLE cases SALE-01-06 / 02-05 / 04-07 / 05-04 / 06-07 / 07-14 (one role per test,
// QA-D-063). "Today" is fixed to 2027-05-10 (Asia/Seoul). The real-backend run is real/sales.real.ts (driven outside the repository, see RESULT-WO-323).
import { test, expect, type Locator, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { expandAllGroups, login, sidebar } from '../menu/support/helpers'
import { C1, C2, installFakeSales, S1, S2, S4, TODAY, type FakeSales, type RoleCode } from './support/fakeSales'

const UUID_V4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/
const LIST = '/sales'
const NEW = '/sales/new'
const CHANNELS_URL = '/sales/channels'
const region = (page: Page, name: string) => page.getByRole('region', { name })
const list = (page: Page) => region(page, '판매 목록')
const detail = (page: Page) => region(page, '판매 상세')
const flash = (page: Page, text: string | RegExp) => page.getByRole('status').filter({ hasText: text })

async function enter(page: Page, role: RoleCode, opts: { permissions?: string[]; url?: string; prep?: boolean; meType?: string } = {}) {
  const fake = await installFakeSales(page, { role, permissions: opts.permissions, prep: opts.prep, meType: opts.meType })
  await login(page, opts.url ?? LIST)
  return fake
}
async function pickCycle(page: Page, cycle = C1) {
  await page.getByLabel('작형', { exact: true }).selectOption(cycle)
}
async function openList(page: Page, role: RoleCode, cycle = C1) {
  const fake = await enter(page, role)
  await pickCycle(page, cycle)
  await expect(list(page).getByRole('row').nth(1)).toBeVisible()
  return fake
}
async function pickSale(page: Page, buyer: string) {
  await list(page).getByRole('button', { name: buyer, exact: true }).click()
  await expect(detail(page).getByRole('heading', { level: 2, name: buyer })).toBeVisible()
}
const keysOf = (fake: FakeSales, key: string) => fake.keys[key] ?? []
const salesCalls = (fake: FakeSales) => fake.calls.filter((c) => /\/sales-(logs|orders)/.test(c))

async function fillRegister(form: Locator, v: { cycle?: string; buyer?: string; channel?: string; qty?: string; price?: string; date?: string }) {
  if (v.cycle) await form.getByLabel('작형', { exact: true }).selectOption(v.cycle)
  if (v.buyer !== undefined) await form.getByLabel('구매처', { exact: true }).fill(v.buyer)
  if (v.channel) await form.getByLabel('판매채널', { exact: true }).selectOption(v.channel)
  if (v.date) await form.getByLabel('판매일', { exact: true }).fill(v.date)
  if (v.qty !== undefined) await form.getByLabel('판매수량', { exact: true }).fill(v.qty)
  if (v.price !== undefined) await form.getByLabel('단가(원)', { exact: true }).fill(v.price)
}

// ---- SCR-SALE-01 -----------------------------------------------------------------------------------------------------------------------------
test.describe('SCR-SALE-01 판매 등록', () => {
  test('TC-FR-SALE-01-05-E2E: 화면 흐름 — SCR-SALE-01 (Sidebar → 목록 → 판매 등록 → 검증 → 저장 → 목록 상세)', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER', { url: '/forbidden' })
    await expandAllGroups(page)
    await sidebar(page).getByRole('link', { name: '판매 관리' }).click()
    await expect(page).toHaveURL(/\/sales$/)
    await expect(page.getByRole('heading', { level: 1, name: '판매 목록·확정' })).toBeVisible()
    await page.getByRole('link', { name: '판매 등록' }).click()
    await expect(page).toHaveURL(/\/sales\/new$/)
    await expect(page.getByRole('heading', { level: 1, name: '판매 등록' })).toBeVisible()

    const form = page.getByRole('form', { name: '판매 등록' })
    // required fields are validated before anything is sent
    await form.getByRole('button', { name: '판매 등록' }).click()
    await expect(form.getByText('작형을 선택해 주세요.')).toBeVisible()
    await expect(form.getByText('구매처를 입력해 주세요.')).toBeVisible()
    await expect(form.getByText('판매채널을 선택해 주세요.')).toBeVisible()
    await expect(form.getByText('판매수량을 입력해 주세요.')).toBeVisible()
    await expect(form.getByText('단가를 입력해 주세요.')).toBeVisible()
    expect(salesCalls(fake).filter((c) => c.startsWith('POST'))).toEqual([])
    // the five channel codes of ADR-0100, nothing else
    expect(await form.getByLabel('판매채널').locator('option').allTextContents()).toEqual(['선택하세요', '직판', '공판장', '도매시장', '온라인', '기타'])

    await fillRegister(form, { cycle: C1, buyer: '신안수협', channel: 'AUCTION_MARKET', qty: '1,200', price: '3,100' })
    await expect(form.getByText('잔여 판매가능 수량: 2,000')).toBeVisible()
    await expect(form.getByText('예상 판매금액: 3,720,000원')).toBeVisible()
    await form.getByRole('button', { name: '판매 등록' }).click()

    await expect(page).toHaveURL(/\/sales\?/)
    await expect(flash(page, '판매를 등록했습니다')).toBeVisible()
    await expect(detail(page).getByRole('heading', { level: 2, name: '신안수협' })).toBeVisible()
    await expect(detail(page)).toContainText('대기')
    await expect(detail(page)).toContainText('3,720,000')
    expect(fake.bodies['POST /sales-logs']).toEqual({ crop_cycle_id: C1, buyer_name: '신안수협', sales_channel: 'AUCTION_MARKET', sold_qty: 1200, unit_price_amount: 3100, sold_at: TODAY })
    expect(keysOf(fake, 'POST /sales-logs')).toHaveLength(1)
    expect(keysOf(fake, 'POST /sales-logs')[0]).toMatch(UUID_V4)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-SALE-01-05-E2E: 응답을 못 받고 다시 누르면 같은 Idempotency-Key로 한 번만 등록 / 새 판매는 새 키', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { url: NEW })
    const form = page.getByRole('form', { name: '판매 등록' })
    await fillRegister(form, { cycle: C1, buyer: '신안수협', channel: 'DIRECT', qty: '100', price: '2,000' })
    fake.dropResponseNext = true // the server stores the sale, the answer is lost
    await form.getByRole('button', { name: '판매 등록' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '입력한 내용은 그대로 남아 있습니다' })).toBeVisible()
    await expect(form.getByLabel('판매수량')).toHaveValue('100')
    await form.getByRole('button', { name: '판매 등록' }).click()
    await expect(page).toHaveURL(/\/sales\?/)
    const keys = keysOf(fake, 'POST /sales-logs')
    expect(keys).toHaveLength(2)
    expect(keys[0]).toMatch(UUID_V4)
    expect(keys[1]).toBe(keys[0])
    expect(fake.sales.filter((s) => s.buyer_name === '신안수협')).toHaveLength(1)

    // a new registration afterwards is a new action: new key
    await page.getByRole('link', { name: '판매 등록' }).click()
    const f2 = page.getByRole('form', { name: '판매 등록' })
    await fillRegister(f2, { cycle: C1, buyer: '목포농협', channel: 'ONLINE', qty: '50', price: '2,000' })
    await f2.getByRole('button', { name: '판매 등록' }).click()
    await expect(page).toHaveURL(/\/sales\?/)
    const all = keysOf(fake, 'POST /sales-logs')
    expect(all).toHaveLength(3)
    expect(all[2]).not.toBe(all[0])
  })

  test('TC-FR-SALE-01-05-E2E: 기타 채널은 명칭 필수 / 서버 거절은 표준 안내(마감 월 재오픈 안내·중복·필드 오류)', async ({ page }) => {
    const fake = await enter(page, 'SALES_MANAGER', { url: NEW })
    const form = page.getByRole('form', { name: '판매 등록' })
    await fillRegister(form, { cycle: C1, buyer: '직거래 장터', channel: 'OTHER', qty: '10', price: '2,000' })
    await expect(form.getByLabel('채널 명칭')).toBeVisible()
    await form.getByRole('button', { name: '판매 등록' }).click()
    await expect(form.getByText('채널 명칭을 입력해 주세요.')).toBeVisible()
    expect(fake.calls).not.toContain('POST /sales-logs')
    await form.getByLabel('채널 명칭').fill('직거래 장터')

    // closed month: guidance to the reopen request, not a bare failure; the input stays
    fake.closedMonths.push('2027-05')
    await form.getByRole('button', { name: '판매 등록' }).click()
    const alert = page.getByRole('alert').filter({ hasText: '마감된 기간' })
    await expect(alert).toBeVisible()
    await expect(alert).toContainText('재오픈')
    await expect(form.getByLabel('판매수량')).toHaveValue('10')
    expect(fake.bodies['POST /sales-logs']).toMatchObject({ sales_channel: 'OTHER', sales_channel_name: '직거래 장터' })
    // the rejected action ended: the next try is a new action with a new key
    fake.closedMonths.length = 0
    await form.getByRole('button', { name: '판매 등록' }).click()
    await expect(page).toHaveURL(/\/sales\?/)
    const keys = keysOf(fake, 'POST /sales-logs')
    expect(keys).toHaveLength(2)
    expect(keys[1]).not.toBe(keys[0])

    // duplicate protection (409 CONFLICT) shows the server's reason
    await page.getByRole('link', { name: '판매 등록' }).click()
    const f2 = page.getByRole('form', { name: '판매 등록' })
    await fillRegister(f2, { cycle: C1, buyer: '직거래 장터', channel: 'OTHER', qty: '10', price: '2,000' })
    await f2.getByLabel('채널 명칭').fill('직거래 장터')
    await f2.getByRole('button', { name: '판매 등록' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '같은 내용의 판매가 방금 등록되었습니다' })).toBeVisible()
  })

  test('TC-FR-SALE-01-05-E2E: 준비 계정은 등록 비활성+사유(/auth/me 계정 유형) / 서버 403은 사유 그대로', async ({ page }) => {
    const owner = await enter(page, 'FARM_OWNER', { url: NEW, prep: true })
    const form = page.getByRole('form', { name: '판매 등록' })
    await expect(form.getByRole('button', { name: '판매 등록' })).toBeDisabled()
    await expect(page.getByText('준비 계정에서는 판매를 등록할 수 없습니다')).toBeVisible()
    expect(owner.calls.filter((c) => c.startsWith('POST'))).toEqual([])
  })

  test('TC-FR-SALE-01-05-E2E: 준비 계정 정보가 오래된 세션은 서버의 403 사유를 그대로 보여 준다', async ({ page }) => {
    // the session still says formal account (meType) while the server already refuses: the server's reason is shown as it is
    const fake = await enter(page, 'FARM_MANAGER', { url: NEW, prep: true, meType: 'INDIVIDUAL_FARMER' })
    const form = page.getByRole('form', { name: '판매 등록' })
    await fillRegister(form, { cycle: C1, buyer: '신안수협', channel: 'DIRECT', qty: '10', price: '2,000' })
    await form.getByRole('button', { name: '판매 등록' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '준비 계정에서는 판매를 등록할 수 없습니다' })).toBeVisible()
    expect(keysOf(fake, 'POST /sales-logs')).toHaveLength(1)
  })

  test('TC-FR-SALE-02-04-E2E: 화면 흐름 — SCR-SALE-01 (사전 주문·계약을 함께 등록하면 판매에 연결)', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { url: NEW })
    const form = page.getByRole('form', { name: '판매 등록' })
    await expect(form.getByLabel('주문 수량')).toHaveCount(0)
    await form.getByLabel('사전 주문·계약 정보도 함께 등록').check()
    await fillRegister(form, { cycle: C1, buyer: '광주유통', channel: 'WHOLESALE_MARKET', qty: '300', price: '3,500' })
    await form.getByRole('button', { name: '판매 등록' }).click()
    await expect(form.getByText('주문 수량을 입력해 주세요.')).toBeVisible()
    await expect(form.getByText('주문 단가를 입력해 주세요.')).toBeVisible()
    expect(fake.calls).not.toContain('POST /sales-orders')
    await form.getByLabel('주문 수량').fill('500')
    await form.getByLabel('주문 단가(원)').fill('3,400')
    await form.getByLabel('주문일').fill('2027-04-20')
    await form.getByRole('button', { name: '판매 등록' }).click()
    await expect(page).toHaveURL(/\/sales\?/)
    expect(fake.bodies['POST /sales-orders']).toEqual({ crop_cycle_id: C1, buyer_name: '광주유통', ordered_qty: 500, order_price_amount: 3400, order_date: '2027-04-20' })
    const order = fake.sales.find((s) => s.buyer_name === '광주유통')
    expect(order?.sales_order_id).toMatch(/^a0000000-/)
    expect(fake.bodies['POST /sales-logs']).toMatchObject({ sales_order_id: order?.sales_order_id })
    // the order is optional: a plain sale carries no sales_order_id
    await page.getByRole('link', { name: '판매 등록' }).click()
    const f2 = page.getByRole('form', { name: '판매 등록' })
    await fillRegister(f2, { cycle: C1, buyer: '순천유통', channel: 'DIRECT', qty: '20', price: '3,000' })
    await f2.getByRole('button', { name: '판매 등록' }).click()
    await expect(page).toHaveURL(/\/sales\?/)
    expect(fake.bodies['POST /sales-logs']).not.toHaveProperty('sales_order_id')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-SALE-06-06-E2E: 화면 흐름 — SCR-SALE-01 (작형 선택 → 잔여 판매가능 수량, 초과는 모자란 수량 표시와 저장 비활성, Core 직접 차감)', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { url: NEW })
    const form = page.getByRole('form', { name: '판매 등록' })
    await expect(form.getByText('작형을 선택하면 잔여 판매가능 수량을 보여 드립니다.')).toBeVisible()
    await form.getByLabel('작형', { exact: true }).selectOption(C1)
    await expect(form.getByText('잔여 판매가능 수량: 2,000')).toBeVisible()
    await expect(page.getByText('저장 로트 배분 없이 이 작형의 판매가능 수량에서 바로 차감됩니다')).toBeVisible()
    await fillRegister(form, { buyer: '목포농협', channel: 'DIRECT', qty: '2,200', price: '2,000' })
    await expect(form.getByText('잔여 판매가능 수량보다 200 많습니다.')).toBeVisible()
    await expect(form.getByRole('button', { name: '판매 등록' })).toBeDisabled()
    await form.getByLabel('판매수량').fill('2,000') // exactly the remainder is allowed
    await expect(form.getByRole('button', { name: '판매 등록' })).toBeEnabled()
    // another cycle: its own remainder
    await form.getByLabel('작형', { exact: true }).selectOption(C2)
    await expect(form.getByText('잔여 판매가능 수량: 1,000')).toBeVisible()
    await expect(form.getByText('잔여 판매가능 수량보다 1,000 많습니다.')).toBeVisible() // 2,000 on a cycle with 1,000 left
    await expect(form.getByRole('button', { name: '판매 등록' })).toBeDisabled()
    await form.getByLabel('판매수량', { exact: true }).fill('1,000')
    await expect(form.getByRole('button', { name: '판매 등록' })).toBeEnabled()
    await form.getByLabel('작형', { exact: true }).selectOption(C1)
    await expect(form.getByText('잔여 판매가능 수량: 2,000')).toBeVisible()
    await form.getByLabel('판매수량', { exact: true }).fill('2,000')

    // the remainder changed on the server after the screen loaded (a parallel sale): the server's 422 lands under the quantity field
    fake.sales.push({ ...fake.sales[0], sales_log_id: '90000000-0000-4000-8000-0000000000aa', sold_qty: 500, sales_amount: 1_000_000, buyer_name: '다른 판매', sold_at: '2027-05-07', approval_status: 'PENDING' })
    await form.getByRole('button', { name: '판매 등록' }).click()
    await expect(form.getByText('잔여 판매가능 수량(1500)을 넘었습니다')).toBeVisible()
    expect(fake.sales.filter((s) => s.buyer_name === '목포농협')).toHaveLength(0)

    // Extended lot allocation is shown, not hidden: disabled with the activation notice
    const lot = region(page, '로트 배분 판매 (MVP-Extended 기능)')
    await expect(lot).toContainText('확장 단계에서 활성화')
    await expect(lot.getByLabel('로트 배분 모드')).toBeDisabled()
    expect(await seriousA11yViolations(page)).toEqual([])
  })
})

// ---- SCR-SALE-02 -----------------------------------------------------------------------------------------------------------------------------
test.describe('SCR-SALE-02 판매 목록/확정', () => {
  test('TC-FR-SALE-04-06-E2E: 화면 흐름 — SCR-SALE-02 (작형 필터 → 목록·상세 → 판매 확정, 같은 동작은 한 번만)', async ({ page }) => {
    const fake = await enter(page, 'SALES_MANAGER')
    // before a cycle is picked the screen shows only the account (ADR-0062), no sales are requested
    await expect(page.getByText('무안 영농조합 1농장').first()).toBeVisible()
    await expect(page.getByText('작형을 선택하면 판매 목록을 볼 수 있습니다.')).toBeVisible()
    expect(salesCalls(fake)).toEqual([])
    await pickCycle(page)
    for (const h of ['판매일', '작형', '구매처', '판매채널', '판매수량', '단가', '판매금액', '상태']) await expect(list(page).getByRole('columnheader', { name: h, exact: true })).toBeAttached()
    await expect(list(page).getByRole('row', { name: /무안농협/ })).toContainText('2,500,000')
    await expect(list(page).getByRole('row', { name: /대구청과/ })).toContainText('확정')
    expect(fake.urls.some((u) => u.startsWith('/api/v1/sales-logs?') && u.includes(`crop_cycle_id=${C1}`))).toBe(true)

    await pickSale(page, '무안농협')
    await expect(detail(page)).toContainText('직판')
    await expect(detail(page)).toContainText('대기')
    await detail(page).getByRole('button', { name: '판매 확정' }).click()
    const form = page.getByRole('form', { name: '판매 확정' })
    await expect(form).toContainText('확정 후에는 수정할 수 없고')
    fake.writeDelayMs = 500
    await form.getByRole('button', { name: '확정', exact: true }).dblclick()
    await expect(flash(page, '판매를 확정했습니다')).toBeVisible()
    expect(fake.calls.filter((c) => c === `POST /sales-logs/${S1}/confirm`)).toHaveLength(1) // a double click is one request
    expect(keysOf(fake, `POST /sales-logs/${S1}/confirm`)[0]).toMatch(UUID_V4)
    expect(fake.sales.find((s) => s.sales_log_id === S1)?.approval_status).toBe('CONFIRMED')
    await expect(list(page).getByRole('row', { name: /무안농협/ })).toContainText('확정')
    await expect(detail(page).getByRole('button', { name: '판매 확정' })).toHaveCount(0)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-SALE-04-06-E2E: 확정 응답을 못 받고 다시 누르면 같은 키(이중 확정 없음) / 이미 확정됨·마감 월·동시 수정은 다음 행동 안내', async ({ page }) => {
    const fake = await openList(page, 'FARM_OWNER')
    await pickSale(page, '무안농협')
    await detail(page).getByRole('button', { name: '판매 확정' }).click()
    const form = page.getByRole('form', { name: '판매 확정' })
    fake.dropResponseNext = true
    await form.getByRole('button', { name: '확정', exact: true }).click()
    await expect(page.getByRole('alert').filter({ hasText: '입력한 내용은 그대로 남아 있습니다' })).toBeVisible()
    await form.getByRole('button', { name: '확정', exact: true }).click()
    await expect(flash(page, '판매를 확정했습니다')).toBeVisible()
    const keys = keysOf(fake, `POST /sales-logs/${S1}/confirm`)
    expect(keys).toHaveLength(2)
    expect(keys[1]).toBe(keys[0])

    // somebody else already confirmed S4: the server says so, the list is refreshed and the next step is named
    await pickSale(page, '목포공판장')
    await detail(page).getByRole('button', { name: '판매 확정' }).click()
    const f2 = page.getByRole('form', { name: '판매 확정' })
    fake.sales.find((s) => s.sales_log_id === S4)!.approval_status = 'CONFIRMED'
    await f2.getByRole('button', { name: '확정', exact: true }).click()
    await expect(page.getByRole('alert').filter({ hasText: '이미 확정된 판매입니다' })).toBeVisible()
    await expect(page.getByRole('alert')).toContainText('목록을 새로 불러왔습니다')
    await expect(list(page).getByRole('row', { name: /목포공판장/ })).toContainText('확정')
    await expect(detail(page).getByRole('button', { name: '판매 확정' })).toHaveCount(0)

    // closed month on a pending sale: the reopen guidance
    fake.sales.push({ ...fake.sales[0], sales_log_id: '90000000-0000-4000-8000-0000000000bb', buyer_name: '4월 판매', sold_at: '2027-04-10', approval_status: 'PENDING', sold_qty: 10, sales_amount: 25000 })
    fake.closedMonths.push('2027-04')
    await page.getByRole('button', { name: '조회', exact: true }).click()
    await pickSale(page, '4월 판매')
    await detail(page).getByRole('button', { name: '판매 확정' }).click()
    await page.getByRole('form', { name: '판매 확정' }).getByRole('button', { name: '확정', exact: true }).click()
    const closed = page.getByRole('alert').filter({ hasText: '마감된 기간' })
    await expect(closed).toBeVisible()
    await expect(closed).toContainText('재오픈')
  })

  test('TC-FR-SALE-04-06-E2E: 준비 계정은 판매 확정 비활성+사유', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { prep: true })
    await pickCycle(page)
    await pickSale(page, '무안농협')
    await expect(detail(page).getByRole('button', { name: '판매 확정' })).toBeDisabled()
    await expect(detail(page)).toContainText('준비 계정에서는 판매를 처리할 수 없습니다')
    expect(fake.calls.filter((c) => c.startsWith('POST'))).toEqual([])
  })

  test('TC-FR-SALE-07-13-E2E: 화면 흐름 — SCR-SALE-02 (대기 건 수정: 사유 필수·expected_updated_at, 확정 건은 수정 비활성+사유)', async ({ page }) => {
    const fake = await openList(page, 'FARM_OWNER')
    await pickSale(page, '무안농협')
    await detail(page).getByRole('button', { name: '수정', exact: true }).click()
    const form = page.getByRole('form', { name: '판매 수정' })
    await form.getByRole('button', { name: '수정 저장' }).click()
    await expect(form.getByText('수정할 값을 바꿔 주세요.')).toBeVisible()
    await form.getByLabel('판매수량').fill('900')
    await form.getByRole('button', { name: '수정 저장' }).click()
    await expect(form.getByText('수정 사유를 입력해 주세요.')).toBeVisible()
    expect(fake.calls).not.toContain(`PATCH /sales-logs/${S1}`)
    await form.getByLabel('수정 사유').fill('계량 오기입')
    await form.getByRole('button', { name: '수정 저장' }).click()
    await expect(flash(page, '판매를 수정했습니다')).toBeVisible()
    expect(fake.bodies[`PATCH /sales-logs/${S1}`]).toEqual({ sold_qty: 900, reason: '계량 오기입', expected_updated_at: '2027-05-02T01:00:00+00:00' })
    expect(keysOf(fake, `PATCH /sales-logs/${S1}`)[0]).toMatch(UUID_V4)
    await expect(list(page).getByRole('row', { name: /무안농협/ })).toContainText('2,250,000')

    // a quantity above the remainder (excluding this sale) is stopped before sending, naming the shortage
    await detail(page).getByRole('button', { name: '수정', exact: true }).click()
    const again = page.getByRole('form', { name: '판매 수정' })
    await again.getByLabel('판매수량').fill('3,500')
    await again.getByLabel('수정 사유').fill('x')
    await again.getByRole('button', { name: '수정 저장' }).click()
    await expect(again.getByText(/잔여 판매가능 수량보다 \d+ 많습니다/)).toBeVisible()
    await again.getByRole('button', { name: '닫기' }).click()

    // concurrent edit: the server's 409 asks to reload; the stale form is not silently overwritten
    await detail(page).getByRole('button', { name: '수정', exact: true }).click()
    const stale = page.getByRole('form', { name: '판매 수정' })
    fake.sales.find((s) => s.sales_log_id === S1)!.updated_at = '2027-05-10T02:00:00+00:00'
    await stale.getByLabel('구매처').fill('무안농협 본점')
    await stale.getByLabel('수정 사유').fill('상호 변경')
    await stale.getByRole('button', { name: '수정 저장' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '다른 곳에서 먼저 수정되었습니다' })).toBeVisible()
    await expect(page.getByRole('alert')).toContainText('새로 불러왔습니다')

    // confirmed: edit stays visible, disabled, with the reason
    await pickSale(page, '대구청과')
    await expect(detail(page).getByRole('button', { name: '수정', exact: true })).toBeDisabled()
    await expect(detail(page)).toContainText('확정된 판매는 수정할 수 없습니다')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-SALE-07-13-E2E: 판매 취소(삭제 아님): 사유 필수, 확정 건은 대표만·정산 확정 시 409 안내, 취소 건은 읽기 전용', async ({ page }) => {
    const fake = await openList(page, 'FARM_OWNER')
    await expect(page.getByRole('button', { name: /삭제/ })).toHaveCount(0)
    await pickSale(page, '목포공판장')
    await detail(page).getByRole('button', { name: '판매 취소', exact: true }).click()
    const form = page.getByRole('form', { name: '판매 취소' })
    await expect(form).toContainText('삭제가 아닙니다')
    await form.getByRole('button', { name: '판매 취소 실행' }).click()
    await expect(form.getByText('취소 사유를 입력해 주세요.')).toBeVisible()
    await form.getByLabel('취소 사유').fill('구매 철회')
    await form.getByRole('button', { name: '판매 취소 실행' }).click()
    await expect(flash(page, '판매를 취소했습니다')).toBeVisible()
    expect(fake.bodies[`POST /sales-logs/${S4}/cancel`]).toEqual({ reason: '구매 철회' })
    expect(keysOf(fake, `POST /sales-logs/${S4}/cancel`)[0]).toMatch(UUID_V4)
    await expect(list(page).getByRole('row', { name: /목포공판장/ })).toContainText('취소')
    // cancelled = read only
    await expect(detail(page).getByRole('button', { name: '판매 취소', exact: true })).toHaveCount(0)
    await expect(detail(page).getByRole('button', { name: '판매 확정' })).toHaveCount(0)
    await expect(detail(page).getByRole('button', { name: '수정', exact: true })).toBeDisabled()

    // confirmed + settled: 409, the next step is "정산 취소 먼저"
    fake.settled.add(S2)
    await pickSale(page, '대구청과')
    await detail(page).getByRole('button', { name: '판매 취소', exact: true }).click()
    const f2 = page.getByRole('form', { name: '판매 취소' })
    await f2.getByLabel('취소 사유').fill('반품')
    await f2.getByRole('button', { name: '판매 취소 실행' }).click()
    const alert = page.getByRole('alert').filter({ hasText: '확정된 정산이 연결되어 있습니다' })
    await expect(alert).toBeVisible()
    await expect(alert).toContainText('정산')
    expect(fake.sales.find((s) => s.sales_log_id === S2)?.approval_status).toBe('CONFIRMED')
    // after the settlement is cancelled the same form cancels the sale (a new action: new key)
    fake.settled.delete(S2)
    await f2.getByRole('button', { name: '판매 취소 실행' }).click()
    await expect(flash(page, '판매를 취소했습니다')).toBeVisible()
    const keys = keysOf(fake, `POST /sales-logs/${S2}/cancel`)
    expect(keys).toHaveLength(2)
    expect(keys[1]).not.toBe(keys[0])
  })

  test('TC-FR-SALE-07-13-E2E: 필터(상태·기간)와 취소된 건 표시 / 확장 영역(배분 내역)은 비활성+사유', async ({ page }) => {
    await openList(page, 'FARM_OWNER')
    await expect(list(page).getByRole('row', { name: /온라인몰/ })).toContainText('취소')
    await page.getByLabel('상태', { exact: true }).selectOption('PENDING')
    await page.getByRole('button', { name: '조회', exact: true }).click()
    await expect(list(page).getByRole('row', { name: /온라인몰/ })).toHaveCount(0)
    await expect(list(page).getByRole('row', { name: /대구청과/ })).toHaveCount(0)
    await expect(list(page).getByRole('row', { name: /무안농협/ })).toBeVisible()
    await page.getByLabel('판매일 시작').fill('2027-05-05')
    await page.getByRole('button', { name: '조회', exact: true }).click()
    await expect(list(page).getByRole('row', { name: /무안농협/ })).toHaveCount(0)
    await expect(list(page).getByRole('row', { name: /목포공판장/ })).toBeVisible()
    await page.getByRole('button', { name: '초기화', exact: true }).click()
    await expect(page.getByLabel('작형', { exact: true })).toHaveValue('')
    await expect(page.getByText('작형을 선택하면 판매 목록을 볼 수 있습니다.')).toBeVisible()
    await pickCycle(page, C2)
    await expect(list(page)).toContainText('판매 건이 없습니다')
    await pickCycle(page)
    await pickSale(page, '대구청과')
    const alloc = detail(page).getByRole('button', { name: '배분 내역' })
    await expect(alloc).toBeDisabled()
    await expect(detail(page)).toContainText('확장 단계에서 활성화')
  })

  test('TC-FR-SALE-07-13-E2E: 목록 오류는 안내와 다시 시도 / 승인 대기에서 온 링크(?sales_log_id)는 그 판매를 연다', async ({ page }) => {
    const fake = await enter(page, 'SALES_MANAGER', { url: `/sales?crop_cycle_id=${C1}&sales_log_id=${S4}` })
    await expect(detail(page).getByRole('heading', { level: 2, name: '목포공판장' })).toBeVisible()
    await expect(page.getByLabel('작형', { exact: true })).toHaveValue(C1)
    fake.offline = true
    await page.getByRole('button', { name: '조회', exact: true }).click()
    await expect(page.getByRole('alert').filter({ hasText: '판매 목록을 불러오지 못했습니다' })).toBeVisible()
    fake.offline = false
    await page.getByRole('button', { name: '다시 시도' }).click()
    await expect(list(page).getByRole('row', { name: /무안농협/ })).toBeVisible()
  })
})

// ---- SCR-SALE-03 -----------------------------------------------------------------------------------------------------------------------------
test.describe('SCR-SALE-03 채널별 순수익 비교', () => {
  test('TC-FR-SALE-05-03-E2E: 화면 흐름 — SCR-SALE-03 (작형 선택 → 채널별 비교 표·막대, 채널 행 → 판매 목록, 빈 상태, 오류 재시도)', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    await page.getByRole('link', { name: '채널별 순수익 비교' }).click()
    await expect(page).toHaveURL(/\/sales\/channels$/)
    await expect(page.getByRole('heading', { level: 1, name: '채널별 순수익 비교' })).toBeVisible()
    await expect(page.getByText('작형을 선택하면 채널별 순수익을 비교할 수 있습니다.')).toBeVisible()
    expect(fake.calls).not.toContain('GET /sales-logs/channel-summary')
    await pickCycle(page)
    const table = region(page, '채널별 비교')
    for (const h of ['판매채널', '판매 건수', '판매수량', '판매금액', '평균 단가', '정산 공제', '순수익']) await expect(table.getByRole('columnheader', { name: h, exact: true })).toBeAttached()
    // server numbers, shown as they are: wholesale 500 x 4,000 = 2,000,000 - 500,000 deduction = 1,500,000; direct 1,000 x 2,500; auction 300 x 3,000
    await expect(table.getByRole('row', { name: /도매시장/ })).toContainText('1,500,000')
    await expect(table.getByRole('row', { name: /도매시장/ })).toContainText('500,000')
    await expect(table.getByRole('row', { name: /직판/ })).toContainText('2,500,000')
    // sorted by net profit, largest first; the cancelled online sale is not in the comparison
    const first = await table.getByRole('row').nth(1).innerText()
    expect(first).toContain('직판')
    await expect(table.getByRole('row', { name: /온라인/ })).toHaveCount(0)
    // the bar chart carries the same numbers as text
    const bars = region(page, '순수익 막대')
    await expect(bars).toContainText('직판')
    await expect(bars).toContainText('2,500,000')
    // no unexplained "vs last year" figure (ADR-0060)
    await expect(page.getByText('전년')).toHaveCount(0)
    expect(await seriousA11yViolations(page)).toEqual([])

    // a channel row opens that channel's sales on SCR-SALE-02
    await table.getByRole('button', { name: '도매시장', exact: true }).click()
    await expect(page).toHaveURL(/\/sales\?/)
    await expect(page).toHaveURL(/channel=WHOLESALE_MARKET/)
    await expect(list(page).getByRole('row', { name: /대구청과/ })).toBeVisible()
    await expect(list(page).getByRole('row', { name: /무안농협/ })).toHaveCount(0)

    // empty cycle and a failing read
    await page.goBack()
    await pickCycle(page, C2)
    await expect(page.getByText('채널별 판매 기록이 없습니다')).toBeVisible()
    fake.summaryFails = true
    await pickCycle(page, C1)
    await expect(page.getByRole('alert').filter({ hasText: '채널별 비교를 불러오지 못했습니다' })).toBeVisible()
    fake.summaryFails = false
    await page.getByRole('button', { name: '다시 시도' }).click()
    await expect(table.getByRole('row', { name: /직판/ })).toBeVisible()
    // secondary action: profit detail (SCR-PROFIT-01 may not exist yet: then it is disabled with a reason, never missing)
    await expect(page.getByText('손익 상세 보기').first()).toBeVisible()
  })
})

// ---- ROLE cases (one role per test) ---------------------------------------------------------------------------------------------------------
const ALL: RoleCode[] = ['FARM_OWNER', 'FARM_MANAGER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'FIELD_WORKER', 'CONSULTANT', 'SYS_ADMIN']
const NO_SALES: RoleCode[] = ['FIELD_WORKER', 'CONSULTANT', 'SYS_ADMIN']

async function expectBlocked(page: Page, fake: FakeSales) {
  await expect(page).toHaveURL(/\/forbidden/)
  expect(salesCalls(fake)).toEqual([]) // nothing about sales was even requested
  await expect(page.getByText('판매금액')).toHaveCount(0)
  await expect(page.getByText('단가')).toHaveCount(0)
}

test.describe('ROLE SALE-01-06 / 06-07: 판매 등록(SCR-SALE-01) 접근', () => {
  for (const role of ALL) {
    const allowed = ['FARM_OWNER', 'FARM_MANAGER', 'SALES_MANAGER'].includes(role)
    test(`TC-FR-SALE-01-06-E2E: ${role} — 판매 등록 화면 ${allowed ? '진입 가능' : '직접 URL 차단'}`, async ({ page }) => {
      const fake = await enter(page, role, { url: NEW })
      if (allowed) {
        await expect(page.getByRole('form', { name: '판매 등록' })).toBeVisible()
      } else {
        await expectBlocked(page, fake)
        await expandAllGroups(page)
        const entry = sidebar(page).getByRole('link', { name: '판매 관리' })
        // AccountManager sees the list (SALES_VIEW) but not the register screen
        await expect(entry).toHaveCount(role === 'ACCOUNT_MANAGER' ? 1 : 0)
      }
    })
  }
  for (const role of ['FARM_OWNER', 'FARM_MANAGER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'FIELD_WORKER'] as RoleCode[]) {
    const allowed = role !== 'ACCOUNT_MANAGER' && role !== 'FIELD_WORKER'
    test(`TC-FR-SALE-06-07-E2E: ${role} — 잔여 판매가능 수량·판매 등록 버튼 ${allowed ? '표시' : '미노출'}`, async ({ page }) => {
      const fake = await enter(page, role, { url: allowed ? NEW : LIST })
      if (allowed) {
        await page.getByRole('form', { name: '판매 등록' }).getByLabel('작형', { exact: true }).selectOption(C1)
        await expect(page.getByText('잔여 판매가능 수량: 2,000')).toBeVisible()
      } else if (role === 'ACCOUNT_MANAGER') {
        await pickCycle(page)
        await expect(list(page).getByRole('row', { name: /무안농협/ })).toBeVisible()
        await expect(page.getByRole('link', { name: '판매 등록' })).toHaveCount(0)
      } else {
        await expectBlocked(page, fake)
      }
    })
  }
})

test.describe('ROLE SALE-02-05: 주문·계약 연결 입력(SCR-SALE-01)', () => {
  for (const role of ['FARM_OWNER', 'FARM_MANAGER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'FIELD_WORKER'] as RoleCode[]) {
    const allowed = role !== 'ACCOUNT_MANAGER' && role !== 'FIELD_WORKER'
    test(`TC-FR-SALE-02-05-E2E: ${role} — 사전 주문·계약 입력 ${allowed ? '가능' : '차단'}`, async ({ page }) => {
      const fake = await enter(page, role, { url: NEW })
      if (allowed) await expect(page.getByLabel('사전 주문·계약 정보도 함께 등록')).toBeVisible()
      else {
        await expectBlocked(page, fake)
        expect(fake.calls.filter((c) => c.includes('sales-orders'))).toEqual([])
      }
    })
  }
})

test.describe('ROLE SALE-04-07: 판매 확정 버튼(SCR-SALE-02)', () => {
  for (const role of ALL) {
    const view = !NO_SALES.includes(role)
    const confirmer = role === 'FARM_OWNER' || role === 'SALES_MANAGER'
    test(`TC-FR-SALE-04-07-E2E: ${role} — ${confirmer ? '판매 확정 버튼 노출' : view ? '조회만(확정 버튼 없음)' : '메뉴 없음·직접 URL 차단'}`, async ({ page }) => {
      const fake = await enter(page, role)
      if (!view) {
        await expectBlocked(page, fake)
        await expandAllGroups(page)
        await expect(sidebar(page).getByRole('link', { name: '판매 관리' })).toHaveCount(0)
        return
      }
      await pickCycle(page)
      await pickSale(page, '무안농협')
      const btn = detail(page).getByRole('button', { name: '판매 확정' })
      if (confirmer) await expect(btn).toBeEnabled()
      else await expect(btn).toHaveCount(0)
    })
  }
})

test.describe('ROLE SALE-05-04: 채널별 순수익 비교(SCR-SALE-03)', () => {
  for (const role of ALL) {
    const view = !NO_SALES.includes(role)
    test(`TC-FR-SALE-05-04-E2E: ${role} — ${view ? '조회 가능' : '직접 URL 차단(요청·금액 0)'}`, async ({ page }) => {
      const responses: string[] = []
      page.on('response', async (r) => {
        if (r.url().includes('/api/v1/sales-logs')) responses.push(await r.text().catch(() => ''))
      })
      const fake = await enter(page, role, { url: CHANNELS_URL })
      if (view) {
        await pickCycle(page)
        await expect(region(page, '채널별 비교').getByRole('row', { name: /직판/ })).toBeVisible()
      } else {
        await expectBlocked(page, fake)
        expect(responses.filter((t) => /sales_amount|net_amount|unit_price_amount/.test(t))).toEqual([]) // no money body ever fetched
      }
    })
  }
})

test.describe('ROLE SALE-07-14: 수정·판매 취소 버튼(SCR-SALE-02)', () => {
  for (const role of ALL) {
    test(`TC-FR-SALE-07-14-E2E: ${role} — 수정·판매 취소 노출 규칙`, async ({ page }) => {
      const fake = await enter(page, role)
      if (NO_SALES.includes(role)) {
        await expectBlocked(page, fake)
        return
      }
      await pickCycle(page)
      const writer = role !== 'ACCOUNT_MANAGER'
      // PENDING sale registered by the signed-in user
      await pickSale(page, '무안농협')
      if (writer) {
        await expect(detail(page).getByRole('button', { name: '수정', exact: true })).toBeEnabled()
        await expect(detail(page).getByRole('button', { name: '판매 취소', exact: true })).toBeEnabled()
      } else {
        await expect(detail(page).getByRole('button', { name: '수정', exact: true })).toHaveCount(0)
        await expect(detail(page).getByRole('button', { name: '판매 취소', exact: true })).toHaveCount(0)
      }
      // CONFIRMED sale: cancelling is the owner's (SALES_CANCEL); everybody else sees the note, not the button
      await pickSale(page, '대구청과')
      const cancel = detail(page).getByRole('button', { name: '판매 취소', exact: true })
      if (role === 'FARM_OWNER') await expect(cancel).toBeEnabled()
      else await expect(cancel).toHaveCount(0)
      if (writer) {
        await expect(detail(page).getByRole('button', { name: '수정', exact: true })).toBeDisabled()
        if (role !== 'FARM_OWNER') await expect(detail(page)).toContainText('농장 대표')
      }
    })
  }
})
