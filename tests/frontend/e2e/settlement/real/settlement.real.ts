// @trace FR-SETTLE-01 FR-SETTLE-02 FR-SETTLE-03 FR-SETTLE-04 FR-SETTLE-05 FR-SETTLE-06 FR-AUTH-04
// WO-324: SCR-SETTLE-01/02 against the REAL backend (WO-306/307, qa-checked in WO-316) in a throwaway dev schema `test_<hex>`. The driver (outside the
// repository) creates the schema, seeds the users, one in-progress crop cycle and a harvest (marketable 1,000), starts uvicorn and runs this file through its
// own Playwright config; users and ids arrive through the process-env variable E2E_USERS_JSON only (no secret in any file). Supporting evidence for the
// mock-mode cases, no TC-ID claimed. Users: OWNER (FARM_OWNER), SALES (SALES_MANAGER, confirms the sales), ACCOUNT (ACCOUNT_MANAGER, settles and records
// payments), MANAGER (FARM_MANAGER), WORKER (FIELD_WORKER). Scenario 1: 정산 확정 -> 입금 -> 정정 -> 입금 -> 미수금 0 (and the sale confirmer is refused by the server);
// scenario 2: 정산 취소 (owner only, reason) and cancelled = read-only; scenario 3: closed month guidance on a payment; scenario 4: FIELD_WORKER and
// the roles without SETTLEMENT_VIEW are blocked, nothing requested, the API answers 403 also when money is sent.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'
import { apiAs, loginAs, moneyKeys, payload, writes } from '../../qa_w2_gate/support/realHelpers'

const region = (page: Page, name: string) => page.getByRole('region', { name })
const money = (n: number) => n.toLocaleString('ko-KR')
const key = () => ({ 'Idempotency-Key': crypto.randomUUID() })

test.describe.configure({ mode: 'serial' })

const sales: Record<string, string> = {}
const settlements: Record<string, string> = {}

async function newConfirmedSale(request: Parameters<typeof apiAs>[0], tag: string, qty: number, price: number) {
  const { ids } = payload()
  const made = await apiAs(request, 'OWNER', 'POST', '/sales-logs', { crop_cycle_id: ids.cycle, buyer_name: `구매처-${tag}`, sales_channel: 'DIRECT', sold_qty: qty, unit_price_amount: price, sold_at: ids.today }, key())
  expect(made.status).toBe(201)
  const id = made.body.sales_log_id as string
  const confirmed = await apiAs(request, 'SALES', 'POST', `/sales-logs/${id}/confirm`, {}, key())
  expect(confirmed.status).toBe(200)
  sales[tag] = id
  return id
}

test('real: 정산 확정(회계 담당) -> 입금 -> 정정 -> 입금 -> 미수금 0, 판매 확정자는 서버가 거절 (ACCOUNT)', async ({ page, request }) => {
  const { ids } = payload()
  await newConfirmedSale(request, 'A', 500, 4000) // 2,000,000
  await newConfirmedSale(request, 'B', 300, 4000) // 1,200,000
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'ACCOUNT', '/settlements')
  await expect(page.getByRole('heading', { level: 1, name: '정산 확정' })).toBeVisible()
  const list = region(page, '정산 목록')
  await expect(list.getByRole('button', { name: /정산 확정 대기 - 구매처-A/ })).toBeVisible()
  await expect(list.getByRole('row', { name: /구매처-A/ })).toContainText(money(2_000_000))
  await list.getByRole('button', { name: /구매처-A/ }).click()
  const detail = region(page, '정산 상세')
  await expect(detail.getByRole('heading', { level: 2, name: /구매처-A/ })).toBeVisible()
  await expect(detail).toContainText('다른 사용자') // the sale was confirmed by the sales manager, not by this user
  await detail.getByRole('button', { name: '정산 확정', exact: true }).click()
  const form = page.getByRole('form', { name: '정산 확정' })
  await form.getByRole('button', { name: '확정', exact: true }).click()
  await expect(form.getByText('수수료를 입력해 주세요.')).toBeVisible()
  await form.getByLabel('수수료(원)', { exact: true }).fill('100,000')
  await form.getByLabel('운송비(원)', { exact: true }).fill('50,000')
  await expect(form.getByText(`예상 정산금액: ${money(1_850_000)}원`)).toBeVisible()
  await form.getByRole('button', { name: '확정', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '정산을 확정했습니다' })).toBeVisible()
  expect(seen.filter((s) => s.includes('/settlement'))).toEqual(['POST /sales-logs/:id/settlement 201'])
  // the settlement amount on screen is the server's
  await expect(detail).toContainText(new RegExp(`정산금액\\s*${money(1_850_000)}원`))
  await expect(detail).toContainText(new RegExp(`미수금\\s*${money(1_850_000)}원`))
  const href = await detail.getByRole('link', { name: '입금 기록' }).getAttribute('href')
  const id = new URL(href as string, 'http://x').searchParams.get('settlement_id') as string
  expect(id).toMatch(/^[0-9a-f-]{36}$/)
  settlements.A = id
  const server = await apiAs(request, 'ACCOUNT', 'GET', `/settlements/${id}?farm_business_id=${ids.farm}`)
  expect(server.status).toBe(200)
  expect(server.body).toMatchObject({ approval_status: 'CONFIRMED', settlement_amount: 1_850_000, commission_amount: 100_000, transport_cost_amount: 50_000, paid_total: 0, receivable_amount: 1_850_000 })
  expect(await seriousA11yViolations(page)).toEqual([])

  // separated approval on the server: the confirmer of the sale cannot settle it, whatever the screen shows
  const refused = await apiAs(request, 'SALES', 'POST', `/sales-logs/${sales.B}/settlement`, { commission_amount: 0, transport_cost_amount: 0, other_deduction_amount: 0 }, key())
  expect(refused.status).toBe(403)

  // payments: 입금 기록 link -> SCR-SETTLE-02 (same session), record 1,000,000
  await detail.getByRole('link', { name: '입금 기록' }).click()
  await expect(page.getByRole('heading', { level: 1, name: '입금 기록·미수금' })).toBeVisible()
  const pay = region(page, '입금 상세')
  await expect(pay).toContainText(new RegExp(`미수금\\s*${money(1_850_000)}원`))
  await pay.getByRole('button', { name: '입금 기록', exact: true }).click()
  const f1 = page.getByRole('form', { name: '입금 기록' })
  await f1.getByLabel('입금액(원)').fill('1,000,000')
  await f1.getByLabel('결제수단').fill('계좌이체')
  await f1.getByRole('button', { name: '입금 저장' }).click()
  await expect(page.getByRole('status').filter({ hasText: '입금을 기록했습니다' })).toBeVisible()
  await expect(pay).toContainText(new RegExp(`입금 합계\\s*${money(1_000_000)}원`))
  await expect(pay).toContainText(new RegExp(`미수금\\s*${money(850_000)}원`))
  expect(seen.filter((s) => s.includes('/payments'))).toEqual(['POST /settlements/:id/payments 201'])
  const once = await apiAs(request, 'ACCOUNT', 'GET', `/settlements/${id}?farm_business_id=${ids.farm}`)
  expect(once.body).toMatchObject({ paid_total: 1_000_000, receivable_amount: 850_000 })
  expect(once.body.payments).toHaveLength(1)

  // correction with a reason (expected_updated_at), then the rest -> receivable 0
  const history = region(page, '입금 이력')
  const row = history.getByRole('row', { name: /계좌이체/ })
  await row.getByRole('button', { name: '더보기' }).click()
  await row.getByRole('button', { name: '입금 수정', exact: true }).click()
  const edit = page.getByRole('form', { name: '입금 수정' })
  await edit.getByLabel('입금액(원)').fill('900,000')
  await edit.getByRole('button', { name: '수정 저장' }).click()
  await expect(edit.getByText('수정 사유를 입력해 주세요.')).toBeVisible()
  await edit.getByLabel('수정 사유').fill('입금 금액 오기입')
  await edit.getByRole('button', { name: '수정 저장' }).click()
  await expect(page.getByRole('status').filter({ hasText: '입금을 정정했습니다' })).toBeVisible()
  await expect(pay).toContainText(new RegExp(`미수금\\s*${money(950_000)}원`))
  expect(seen.filter((s) => s.startsWith('PATCH'))).toEqual(['PATCH /payments/:id 200'])
  await pay.getByRole('button', { name: '입금 기록', exact: true }).click()
  const f2 = page.getByRole('form', { name: '입금 기록' })
  await f2.getByLabel('입금액(원)').fill('950,000')
  await f2.getByLabel('결제수단').fill('현금')
  await f2.getByRole('button', { name: '입금 저장' }).click()
  await expect(page.getByRole('status').filter({ hasText: '입금을 기록했습니다' })).toBeVisible()
  await expect(pay).toContainText(new RegExp(`미수금\\s*0원`))
  await expect(pay).toContainText('완납')
  await expect(pay.getByRole('button', { name: '입금 기록', exact: true })).toBeDisabled()
  const done = await apiAs(request, 'ACCOUNT', 'GET', `/settlements/${id}?farm_business_id=${ids.farm}`)
  expect(done.body).toMatchObject({ paid_total: 1_850_000, receivable_amount: 0, over_amount: 0 })
  expect(done.body.payments).toHaveLength(2)
  await expect(region(page, '정산별 미수금').getByRole('row', { name: /구매처-A/ })).toContainText('완납')
  expect(await seriousA11yViolations(page)).toEqual([])

  // a payment with live payments blocks the settlement cancel on the screen of SCR-SETTLE-01 (and on the server)
  const blocked = await apiAs(request, 'OWNER', 'POST', `/settlements/${id}/cancel`, { reason: '입금 있는 정산' }, key())
  expect(blocked.status).toBe(409)
})

test('real: 정산 취소는 농장 대표만(사유 필수) / 회계 담당은 안내만 / 취소 건은 읽기 전용 (OWNER, ACCOUNT)', async ({ page, request }) => {
  const { ids } = payload()
  // ACCOUNT settles the second sale on the screen; OWNER cancels it
  await loginAs(page, 'ACCOUNT', '/settlements')
  const list = region(page, '정산 목록')
  await list.getByRole('button', { name: /구매처-B/ }).click()
  const detail = region(page, '정산 상세')
  await detail.getByRole('button', { name: '정산 확정', exact: true }).click()
  const form = page.getByRole('form', { name: '정산 확정' })
  await form.getByLabel('수수료(원)', { exact: true }).fill('0')
  await form.getByLabel('운송비(원)', { exact: true }).fill('0')
  await form.getByRole('button', { name: '확정', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '정산을 확정했습니다' })).toBeVisible()
  const href = await detail.getByRole('link', { name: '입금 기록' }).getAttribute('href')
  const id = new URL(href as string, 'http://x').searchParams.get('settlement_id') as string
  settlements.B = id
  // ACCOUNT_MANAGER holds no SETTLEMENT_CANCEL: no button, the reason is told
  await expect(detail.getByRole('button', { name: '정산 취소', exact: true })).toHaveCount(0)
  await expect(detail).toContainText('농장 대표')
  const forbidden = await apiAs(request, 'ACCOUNT', 'POST', `/settlements/${id}/cancel`, { reason: '권한 없음' }, key())
  expect(forbidden.status).toBe(403)

  await page.context().clearCookies()
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'OWNER', `/settlements?settlement_id=${id}`)
  const od = region(page, '정산 상세')
  await expect(od).toContainText('확정')
  seen.length = 0 // the login itself is not what this step asserts
  await od.getByRole('button', { name: '정산 취소', exact: true }).click()
  const cancel = page.getByRole('form', { name: '정산 취소' })
  await cancel.getByRole('button', { name: '정산 취소 실행' }).click()
  await expect(cancel.getByText('취소 사유를 입력해 주세요.')).toBeVisible()
  expect(seen).toEqual([])
  await cancel.getByLabel('취소 사유').fill('수수료 협의 전 확정')
  await cancel.getByRole('button', { name: '정산 취소 실행' }).click()
  await expect(page.getByRole('status').filter({ hasText: '정산을 취소했습니다' })).toBeVisible()
  expect(seen).toEqual(['POST /settlements/:id/cancel 200'])
  await expect(od.getByRole('button', { name: '정산 취소', exact: true })).toHaveCount(0)
  await expect(od.getByRole('link', { name: '입금 기록' })).toHaveCount(0)
  const got = await apiAs(request, 'OWNER', 'GET', `/settlements/${id}?farm_business_id=${ids.farm}`)
  expect(got.body.approval_status).toBe('CANCELLED')
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real: 마감된 월의 입금 기록은 재오픈 안내 (ACCOUNT)', async ({ page, request }) => {
  const { ids } = payload()
  await newConfirmedSale(request, 'C', 100, 4000) // 400,000
  const made = await apiAs(request, 'ACCOUNT', 'POST', `/sales-logs/${sales.C}/settlement`, { commission_amount: 0, transport_cost_amount: 0, other_deduction_amount: 0 }, key())
  expect(made.status).toBe(201)
  const id = made.body.settlement_log_id as string
  const month = String(ids.today).slice(0, 7)
  const closed = await apiAs(request, 'OWNER', 'POST', `/farm-businesses/${ids.farm}/close-monthly`, { period_year_month: month }, key())
  expect(closed.status).toBe(201)
  await loginAs(page, 'ACCOUNT', `/settlements/payments?settlement_id=${id}`)
  const pay = region(page, '입금 상세')
  await pay.getByRole('button', { name: '입금 기록', exact: true }).click()
  const f = page.getByRole('form', { name: '입금 기록' })
  await f.getByLabel('입금액(원)').fill('100,000')
  await f.getByLabel('결제수단').fill('계좌이체')
  await f.getByRole('button', { name: '입금 저장' }).click()
  const alert = page.getByRole('alert').filter({ hasText: '마감된 기간' })
  await expect(alert).toBeVisible()
  await expect(alert).toContainText('입금일')
  await expect(alert).toContainText('재오픈')
  await expect(f.getByLabel('입금액(원)')).toHaveValue('100,000')
  const server = await apiAs(request, 'ACCOUNT', 'GET', `/settlements/${id}?farm_business_id=${ids.farm}`)
  expect(server.body.payments).toHaveLength(0)
})

test('real: 정산 화면 접근 차단 - FARM_MANAGER·SALES_MANAGER·FIELD_WORKER는 메뉴·요청 0, API는 금액을 보내도 403', async ({ page, request }) => {
  const { ids } = payload()
  const urls: string[] = []
  page.on('request', (r) => {
    const u = new URL(r.url())
    if (/\/api\/v1\/(settlements|payments|approvals)/.test(u.pathname) || /\/sales-logs\/[^/]+\/settlement/.test(u.pathname)) urls.push(u.pathname)
  })
  for (const who of ['MANAGER', 'SALES', 'WORKER']) {
    for (const path of ['/settlements', '/settlements/payments']) {
      await loginAs(page, who, path)
      await expect(page).toHaveURL(/\/forbidden/)
      await page.context().clearCookies()
    }
  }
  expect(urls).toEqual([])
  const read = await apiAs(request, 'WORKER', 'GET', `/settlements/${settlements.A}?farm_business_id=${ids.farm}`)
  expect(read.status).toBe(403)
  expect(moneyKeys(read.body)).toEqual([])
  const pending = await apiAs(request, 'WORKER', 'GET', '/approvals/pending?type=SETTLEMENT_CONFIRM')
  // QA-D-066 closed (ADR-0063 item 4): without an approval permission the server answers 200 with an EMPTY list, never 403 and never an item or an amount.
  expect(pending.status).toBe(200)
  expect(pending.body.items).toEqual([])
  expect(pending.body.total).toBe(0)
  expect(moneyKeys(pending.body)).toEqual([])
  const sent = await apiAs(request, 'WORKER', 'POST', `/settlements/${settlements.A}/payments`, { paid_amount: 1000, paid_at: ids.today, payment_method: '현금' }, key())
  expect(sent.status).toBe(403)
  const settle = await apiAs(request, 'WORKER', 'POST', `/sales-logs/${sales.A}/settlement`, { commission_amount: 1, transport_cost_amount: 1, other_deduction_amount: 0 }, key())
  expect(settle.status).toBe(403)
})
