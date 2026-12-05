// @trace FR-SETTLE-01 FR-SETTLE-03 FR-AUTH-13 FR-AUTH-06
// WO-330: ADR-0179 against the REAL backend (WO-314) in a throwaway dev schema `test_<hex>`. The driver (outside the repository) creates the schema, seeds the users
// (OWNER, SALES, ACCOUNT, MANAGER, WORKER of a formal farm; PREP = FARM_OWNER of a FARM_STARTUP_PREP farm), one in-progress crop cycle and a harvest (marketable
// 1,000), starts uvicorn and runs this folder through its own Playwright config; users and ids arrive through E2E_USERS_JSON only (no secret in any file).
// Supporting evidence for the mock-mode cases (spec settlement_list.spec.ts), no TC-ID claimed. Scenarios: 1) a settlement made through the API shows in a fresh
// browser (no local memory) with the server's amounts, the server filters work, a cancelled one shows only on the cancelled filter; 2) the receivable table and
// the server total of SCR-SETTLE-02 equal the API list; 3) the preparation account sees the money buttons disabled up front (cost, sales) without any extra read.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'
import { apiAs, loginAs, payload } from '../../qa_w2_gate/support/realHelpers'

const region = (page: Page, name: string) => page.getByRole('region', { name })
const money = (n: number) => n.toLocaleString('ko-KR')
const key = () => ({ 'Idempotency-Key': crypto.randomUUID() })

test.describe.configure({ mode: 'serial' })

const made: Record<string, { sale: string; settlement: string }> = {}

async function settledSale(request: Parameters<typeof apiAs>[0], tag: string, qty: number, price: number, pay = 0) {
  const { ids } = payload()
  const sale = await apiAs(request, 'OWNER', 'POST', '/sales-logs', { crop_cycle_id: ids.cycle, buyer_name: `목록-${tag}`, sales_channel: 'DIRECT', sold_qty: qty, unit_price_amount: price, sold_at: ids.today }, key())
  expect(sale.status).toBe(201)
  const saleId = sale.body.sales_log_id as string
  expect((await apiAs(request, 'SALES', 'POST', `/sales-logs/${saleId}/confirm`, {}, key())).status).toBe(200)
  const st = await apiAs(request, 'ACCOUNT', 'POST', `/sales-logs/${saleId}/settlement`, { commission_amount: 10_000, transport_cost_amount: 0, other_deduction_amount: 0 }, key())
  expect(st.status).toBe(201)
  const id = st.body.settlement_log_id as string
  if (pay > 0) expect((await apiAs(request, 'ACCOUNT', 'POST', `/settlements/${id}/payments`, { paid_amount: pay, paid_at: ids.today, payment_method: '계좌이체' }, key())).status).toBe(201)
  made[tag] = { sale: saleId, settlement: id }
  return id
}

test('real: 다른 사용자가 확정한 정산이 새 브라우저의 목록에 서버 금액으로 보이고, 서버 필터·취소 필터가 동작한다 (ACCOUNT)', async ({ page, request }) => {
  const { ids } = payload()
  await settledSale(request, 'A', 20, 25_000, 100_000) // 500,000 (small quantities: the harvest holds 1,000 for every spec of this folder) - 10,000 = 490,000, paid 100,000
  await settledSale(request, 'X', 10, 20_000) // 200,000 - 10,000 = 190,000, cancelled below
  expect((await apiAs(request, 'OWNER', 'POST', `/settlements/${made.X.settlement}/cancel`, { reason: '목록 확인용 취소' }, key())).status).toBe(200)

  const urls: string[] = []
  page.on('request', (r) => {
    const u = new URL(r.url())
    if (u.pathname.includes('/settlements') || u.pathname.includes('/farm-businesses/')) urls.push(u.pathname + u.search)
  })
  await loginAs(page, 'ACCOUNT', '/settlements') // a fresh browser context: nothing is remembered locally
  const list = region(page, '정산 목록')
  const row = list.getByRole('row', { name: /목록-A/ })
  await expect(row).toBeVisible()
  await expect(row).toContainText(money(500_000)) // sales amount
  await expect(row).toContainText(money(490_000)) // settlement amount (server computed)
  await expect(row).toContainText('확정')
  // cancelled: left out of the settlements by default (its sale waits for a new settlement again, as the pending row "정산 확정 대기 - 목록-X")
  await expect(list.getByRole('button', { name: /^목록-X \(/ })).toHaveCount(0)
  expect(await page.evaluate(() => Object.keys(window.localStorage).filter((k) => k.startsWith('settlement.')))).toEqual([])
  expect(urls.some((u) => u.startsWith(`/api/v1/farm-businesses/${ids.farm}/settlements`))).toBe(true)
  expect(urls.filter((u) => /\/api\/v1\/settlements\/[0-9a-f-]{36}/.test(u))).toEqual([]) // the list is not read row by row

  await row.getByRole('button').click()
  const detail = region(page, '정산 상세')
  await expect(detail).toContainText(new RegExp(`정산금액\\s*${money(490_000)}원`))
  await expect(detail).toContainText(new RegExp(`입금 합계\\s*${money(100_000)}원`))
  await expect(detail).toContainText(new RegExp(`미수금\\s*${money(390_000)}원`))

  // server filters
  await page.getByLabel('정산 상태', { exact: true }).selectOption('CANCELLED')
  await page.getByRole('button', { name: '조회', exact: true }).click()
  await expect(list.getByRole('row', { name: /목록-X/ })).toBeVisible()
  await expect(list.getByRole('row', { name: /목록-A/ })).toHaveCount(0)
  expect(urls.some((u) => u.includes('status=CANCELLED'))).toBe(true)
  await page.getByLabel('정산 상태', { exact: true }).selectOption('CONFIRMED')
  await page.getByLabel('작형', { exact: true }).selectOption(ids.cycle)
  await page.getByRole('button', { name: '조회', exact: true }).click()
  await expect(list.getByRole('row', { name: /목록-A/ })).toBeVisible()
  await expect(list.getByRole('button', { name: /목록-X/ })).toHaveCount(0)
  expect(urls.some((u) => u.includes('status=CONFIRMED') && u.includes(`crop_cycle_id=${ids.cycle}`))).toBe(true)
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real: SCR-SETTLE-02 미수금 표와 서버 전체 건수는 API 목록과 같다 (ACCOUNT)', async ({ page, request }) => {
  const { ids } = payload()
  const api = await apiAs(request, 'ACCOUNT', 'GET', `/farm-businesses/${ids.farm}/settlements?include_cancelled=true`)
  expect(api.status).toBe(200)
  await loginAs(page, 'ACCOUNT', '/settlements/payments')
  const table = region(page, '정산별 미수금')
  const a = table.getByRole('row', { name: /목록-A/ })
  await expect(a).toContainText(money(490_000))
  await expect(a).toContainText(money(100_000))
  await expect(a).toContainText(money(390_000))
  await expect(a).toContainText('미수')
  await expect(table.getByRole('row', { name: /목록-X/ })).toContainText('취소')
  await expect(region(page, '미수금 요약')).toContainText(`서버 전체 ${api.body.total}건`)
  await expect(page.getByLabel('정산 번호', { exact: true })).toHaveCount(0)
  await table.getByRole('button', { name: /목록-A/ }).click()
  const pay = region(page, '입금 상세')
  await expect(pay).toContainText(new RegExp(`미수금\\s*${money(390_000)}원`))
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real: 정산 목록 API 권한 — FARM_MANAGER·SALES_MANAGER·FIELD_WORKER는 403 (금액 없음)', async ({ request }) => {
  const { ids } = payload()
  // (the screens' direct-URL block for these roles is already covered by settlement.real.ts; the API logins are throttled per IP, so no extra UI login here)
  for (const who of ['MANAGER', 'SALES', 'WORKER']) {
    const r = await apiAs(request, who, 'GET', `/farm-businesses/${ids.farm}/settlements`)
    expect(r.status).toBe(403)
    expect(JSON.stringify(r.body)).not.toMatch(/settlement_amount|receivable|paid_total/)
  }
})

test('real: 준비 계정 — /auth/me에 계정 유형, 비용·판매 저장 버튼이 처음부터 비활성+사유, 농장 정보를 따로 읽지 않는다 (PREP)', async ({ page, request }) => {
  const { ids } = payload()
  const me = await apiAs(request, 'PREP', 'GET', '/auth/me')
  expect(me.status).toBe(200)
  expect(me.body.memberships.map((m: { business_type: string }) => m.business_type)).toEqual(['FARM_STARTUP_PREP'])
  const formal = await apiAs(request, 'OWNER', 'GET', '/auth/me')
  expect(formal.body.memberships.map((m: { business_type: string }) => m.business_type)).toEqual([expect.not.stringMatching(/FARM_STARTUP_PREP/)])

  const posts: string[] = []
  const farmReads: string[] = []
  page.on('request', (r) => {
    const u = new URL(r.url())
    if (r.method() !== 'GET' && u.pathname.startsWith('/api/v1/') && !u.pathname.includes('/auth/')) posts.push(`${r.method()} ${u.pathname}`)
    if (u.pathname === `/api/v1/farm-businesses/${ids.prep_farm}`) farmReads.push(u.pathname)
  })
  await loginAs(page, 'PREP', '/cost/new')
  await expect(page.getByRole('form', { name: '기타 비용 등록' }).getByRole('button', { name: '저장', exact: true })).toBeDisabled()
  await expect(page.getByText('준비 계정에서는 비용을 등록할 수 없습니다')).toBeVisible()
  await page.context().clearCookies() // a reload ends the in-memory session: sign in again
  await loginAs(page, 'PREP', '/sales/new')
  await expect(page.getByRole('form', { name: '판매 등록' }).getByRole('button', { name: '판매 등록' })).toBeDisabled()
  await expect(page.getByText('준비 계정에서는 판매를 등록할 수 없습니다')).toBeVisible()
  expect(posts).toEqual([])
  expect(farmReads).toEqual([])
})
