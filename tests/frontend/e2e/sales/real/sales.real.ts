// @trace FR-SALE-01 FR-SALE-02 FR-SALE-04 FR-SALE-05 FR-SALE-06 FR-SALE-07 FR-AUTH-04
// WO-323: SCR-SALE-01/02/03 against the REAL backend (WO-304/305, qa-checked in WO-316) in a throwaway dev schema `test_<hex>`. The driver (outside the
// repository) creates the schema, seeds users, one in-progress crop cycle and a harvest (marketable 1,000) through the real API, starts uvicorn and runs
// this file through its own Playwright config; users and ids arrive through the process-env variable E2E_USERS_JSON only (no secret in any file).
// Supporting evidence for the mock-mode cases, no TC-ID claimed. Scenario: register -> list/detail -> confirm -> channel comparison -> closed month guidance;
// FIELD_WORKER: screens blocked, nothing requested, the API answers 403 also when money is sent.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'
import { apiAs, loginAs, moneyKeys, payload, writes } from '../../qa_w2_gate/support/realHelpers'

const region = (page: Page, name: string) => page.getByRole('region', { name })
const money = (n: number) => n.toLocaleString('ko-KR')

test.describe.configure({ mode: 'serial' })

test('real: 판매 등록 -> 목록·상세 -> 판매 확정 -> 채널 비교 -> 마감 월 안내 (FARM_OWNER)', async ({ page, request }) => {
  const { ids } = payload()
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'OWNER', '/sales/new')
  await expect(page.getByRole('heading', { level: 1, name: '판매 등록' })).toBeVisible()
  const form = page.getByRole('form', { name: '판매 등록' })
  await form.getByLabel('작형', { exact: true }).selectOption(ids.cycle)
  // the remainder on screen is the server's remainder (harvest marketable 1,000, nothing sold yet)
  await expect(form.getByText('잔여 판매가능 수량: 1,000')).toBeVisible()
  await form.getByLabel('구매처', { exact: true }).fill('무안농협')
  await form.getByLabel('판매채널', { exact: true }).selectOption('DIRECT')
  await form.getByLabel('판매수량', { exact: true }).fill('400')
  await form.getByLabel('단가(원)', { exact: true }).fill('2,500')
  await expect(form.getByText(`예상 판매금액: ${money(1_000_000)}원`)).toBeVisible()
  await form.getByRole('button', { name: '판매 등록' }).click()
  await expect(page).toHaveURL(/\/sales\?/)
  await expect(page.getByRole('status').filter({ hasText: '판매를 등록했습니다' })).toBeVisible()
  expect(seen.filter((s) => s.startsWith('POST /sales-logs'))).toEqual(['POST /sales-logs 201'])

  // server truth: one PENDING sale, amount computed by the server, remainder 600
  const got = await apiAs(request, 'OWNER', 'GET', `/sales-logs?crop_cycle_id=${ids.cycle}`)
  expect(got.status).toBe(200)
  expect(got.body.items).toHaveLength(1)
  expect(got.body.items[0]).toMatchObject({ buyer_name: '무안농협', sold_qty: 400, sales_amount: 1_000_000, approval_status: 'PENDING', sales_channel: 'DIRECT' })
  expect(got.body.remaining_sellable_qty).toBe(600)

  const detail = region(page, '판매 상세')
  await expect(detail.getByRole('heading', { level: 2, name: '무안농협' })).toBeVisible()
  await detail.getByRole('button', { name: '판매 확정' }).click()
  await page.getByRole('form', { name: '판매 확정' }).getByRole('button', { name: '확정', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '판매를 확정했습니다' })).toBeVisible()
  expect(seen.filter((s) => s.includes('/confirm'))).toEqual(['POST /sales-logs/:id/confirm 200'])
  const after = await apiAs(request, 'OWNER', 'GET', `/sales-logs?crop_cycle_id=${ids.cycle}`)
  expect(after.body.items[0].approval_status).toBe('CONFIRMED')
  await expect(region(page, '판매 목록').getByRole('row', { name: /무안농협/ })).toContainText('확정')
  expect(await seriousA11yViolations(page)).toEqual([])

  // a second sale over the remainder is stopped on the screen (nothing sent), the exact remainder is accepted by the server
  await page.getByRole('link', { name: '판매 등록' }).click()
  const f2 = page.getByRole('form', { name: '판매 등록' })
  await f2.getByLabel('작형', { exact: true }).selectOption(ids.cycle)
  await expect(f2.getByText('잔여 판매가능 수량: 600')).toBeVisible()
  await f2.getByLabel('구매처', { exact: true }).fill('목포공판장')
  await f2.getByLabel('판매채널', { exact: true }).selectOption('AUCTION_MARKET')
  await f2.getByLabel('판매수량', { exact: true }).fill('700')
  await f2.getByLabel('단가(원)', { exact: true }).fill('3,000')
  await expect(f2.getByText('잔여 판매가능 수량보다 100 많습니다.')).toBeVisible()
  await expect(f2.getByRole('button', { name: '판매 등록' })).toBeDisabled()
  await f2.getByLabel('판매수량', { exact: true }).fill('600')
  await f2.getByRole('button', { name: '판매 등록' }).click()
  await expect(page).toHaveURL(/\/sales\?/)
  const two = await apiAs(request, 'OWNER', 'GET', `/sales-logs?crop_cycle_id=${ids.cycle}`)
  expect(two.body.items).toHaveLength(2)
  expect(two.body.remaining_sellable_qty).toBe(0)

  // channel comparison = the server's numbers (the screen does not recompute)
  await page.getByRole('link', { name: '채널별 순수익 비교' }).click()
  await expect(page.getByRole('heading', { level: 1, name: '채널별 순수익 비교' })).toBeVisible()
  await page.getByLabel('작형', { exact: true }).selectOption(ids.cycle)
  const server = await apiAs(request, 'OWNER', 'GET', `/sales-logs/channel-summary?crop_cycle_id=${ids.cycle}`)
  expect(server.status).toBe(200)
  const table = region(page, '채널별 비교')
  for (const it of server.body.items as Array<{ sales_channel: string; net_amount: number }>) {
    const label = it.sales_channel === 'DIRECT' ? '직판' : '공판장'
    await expect(table.getByRole('row', { name: new RegExp(label) })).toContainText(money(it.net_amount))
  }
  expect(await seriousA11yViolations(page)).toEqual([])

  // closed month: the server's 409 CLOSED_PERIOD becomes the reopen guidance (a sale dated today cannot be registered after the month is closed)
  const month = String(ids.today).slice(0, 7)
  const closed = await apiAs(request, 'OWNER', 'POST', `/farm-businesses/${ids.farm}/close-monthly`, { period_year_month: month }, { 'Idempotency-Key': crypto.randomUUID() })
  expect(closed.status).toBe(201)
  await page.getByRole('link', { name: '판매 목록' }).click()
  await expect(page.getByRole('heading', { level: 1, name: '판매 목록·확정' })).toBeVisible()
  await page.getByLabel('작형', { exact: true }).selectOption(ids.cycle)
  await region(page, '판매 목록').getByRole('button', { name: '목포공판장', exact: true }).click()
  await region(page, '판매 상세').getByRole('button', { name: '판매 취소', exact: true }).click()
  const cancel = page.getByRole('form', { name: '판매 취소' })
  await cancel.getByLabel('취소 사유').fill('마감 월 확인')
  await cancel.getByRole('button', { name: '판매 취소 실행' }).click()
  const alert = page.getByRole('alert').filter({ hasText: '마감된 기간' })
  await expect(alert).toBeVisible()
  await expect(alert).toContainText('재오픈')
})

test('real: FIELD_WORKER - 판매 화면 차단·요청 0건, API는 금액을 보내도 403', async ({ page, request }) => {
  const { ids } = payload()
  const urls: string[] = []
  page.on('request', (r) => {
    const u = new URL(r.url())
    if (/\/api\/v1\/(sales-logs|sales-orders)/.test(u.pathname)) urls.push(u.pathname)
  })
  for (const path of ['/sales', '/sales/new', '/sales/channels']) {
    await loginAs(page, 'WORKER', path)
    await expect(page).toHaveURL(/\/forbidden/)
    await page.context().clearCookies()
  }
  expect(urls).toEqual([])
  const list = await apiAs(request, 'WORKER', 'GET', `/sales-logs?crop_cycle_id=${ids.cycle}`)
  expect(list.status).toBe(403)
  expect(moneyKeys(list.body)).toEqual([])
  const sent = await apiAs(request, 'WORKER', 'POST', '/sales-logs', { crop_cycle_id: ids.cycle, buyer_name: 'x', sales_channel: 'DIRECT', sold_qty: 1, unit_price_amount: 1000, sold_at: ids.today }, { 'Idempotency-Key': crypto.randomUUID() })
  expect(sent.status).toBe(403)
  expect((await apiAs(request, 'WORKER', 'GET', `/sales-logs/channel-summary?crop_cycle_id=${ids.cycle}`)).status).toBe(403)
})
