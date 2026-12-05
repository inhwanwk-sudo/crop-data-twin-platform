// @trace FR-SALE-03 FR-SALE-08 FR-AUTH-04
// WO-426: role paths of the lot-allocation sales screens against the REAL backend (see sales_lot_owner.real.ts for the seeded scene). SALES_MANAGER holds no
// STORAGE_VIEW: the lot list is refused (403) and the screen learns the lots from the FIFO suggestion read (SALES_VIEW), then registers by allocations.
// ACCOUNT_MANAGER (SALES_VIEW) reads the allocation list but has no register/correct/cancel. FIELD_WORKER: screens blocked, nothing requested, and the API
// answers 403 to the suggestion, the allocation list and a sale with allocations, with no money in any body. Supporting evidence, no TC-ID claimed.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'
import { apiAs, loginAs, moneyKeys, payload, writes } from '../../qa_w2_gate/support/realHelpers'

const region = (page: Page, name: string) => page.getByRole('region', { name, exact: true })

test.describe.configure({ mode: 'serial' })

test('real: SALES_MANAGER — 로트 목록 403, 제안 조회로 로트를 알아 배분 등록, ACCOUNT_MANAGER — 배분 내역 조회만', async ({ page, request }) => {
  const { ids } = payload()
  const seen: string[] = []
  writes(page, seen)
  const refused = await apiAs(request, 'SALES', 'GET', `/storage-lots?crop_cycle_id=${ids.cycle}`)
  expect(refused.status).toBe(403)

  await loginAs(page, 'SALES', '/sales/new')
  const form = page.getByRole('form', { name: '판매 등록' })
  await form.getByLabel('작형', { exact: true }).selectOption(ids.cycle)
  const area = region(page, '로트 배분 판매')
  await expect(area).toBeVisible()
  await expect(area.getByLabel('배분 로트 1', { exact: true }).locator('option')).toHaveCount(3) // placeholder + 2 lots
  await form.getByLabel('구매처', { exact: true }).fill('목포공판장')
  await form.getByLabel('판매채널', { exact: true }).selectOption('DIRECT')
  await form.getByLabel('판매수량', { exact: true }).fill('400')
  await form.getByLabel('단가(원)', { exact: true }).fill('2,900')
  await area.getByRole('button', { name: '오래된 입고분부터 제안' }).click()
  await expect(area.getByLabel('배분 로트 1', { exact: true })).toHaveValue(ids.lotA)
  await expect(area.getByLabel('배분 수량 1', { exact: true })).toHaveValue('400')
  await form.getByRole('button', { name: '판매 등록' }).click()
  await expect(page).toHaveURL(/\/sales\?/)
  expect(seen.filter((s) => s.startsWith('POST /sales-logs'))).toEqual(['POST /sales-logs 201'])
  expect(await seriousA11yViolations(page)).toEqual([])

  const list = await apiAs(request, 'SALES', 'GET', `/sales-logs?crop_cycle_id=${ids.cycle}`)
  const sale = list.body.items.find((s: { buyer_name: string }) => s.buyer_name === '목포공판장')
  expect(sale).toBeTruthy()

  // ACCOUNT_MANAGER: the allocation list is readable, no write button, no register screen
  await page.context().clearCookies()
  await loginAs(page, 'ACCOUNT', `/sales?crop_cycle_id=${ids.cycle}&sales_log_id=${sale.sales_log_id}`)
  const detail = region(page, '판매 상세')
  await expect(detail.getByRole('heading', { level: 2, name: '목포공판장' })).toBeVisible()
  await detail.getByRole('button', { name: '배분 내역', exact: true }).click()
  await expect(detail.getByRole('region', { name: '배분 내역 목록' })).toContainText('배분 합계 400')
  await expect(detail.getByRole('button', { name: '수정', exact: true })).toHaveCount(0)
  await expect(detail.getByRole('button', { name: '판매 취소', exact: true })).toHaveCount(0)
  await page.context().clearCookies()
  await loginAs(page, 'ACCOUNT', '/sales/new')
  await expect(page).toHaveURL(/\/forbidden/)
})

test('real: FIELD_WORKER — 판매·로트 배분 화면 차단·요청 0건, API는 제안·배분 내역·배분 판매 모두 403(금액 없음)', async ({ page, request }) => {
  const { ids } = payload()
  const urls: string[] = []
  page.on('request', (r) => {
    const u = new URL(r.url())
    if (/\/api\/v1\/(sales-logs|sales-orders|storage-lots)/.test(u.pathname)) urls.push(u.pathname)
  })
  for (const path of ['/sales', '/sales/new']) {
    await loginAs(page, 'WORKER', path)
    await expect(page).toHaveURL(/\/forbidden/)
    await page.context().clearCookies()
  }
  expect(urls).toEqual([])
  const sug = await apiAs(request, 'WORKER', 'GET', `/sales-logs/allocation-suggestion?crop_cycle_id=${ids.cycle}&sold_qty=100`)
  expect(sug.status).toBe(403)
  expect(moneyKeys(sug.body)).toEqual([])
  const own = await apiAs(request, 'OWNER', 'GET', `/sales-logs?crop_cycle_id=${ids.cycle}`)
  const anySale = own.body.items[0]
  const al = await apiAs(request, 'WORKER', 'GET', `/sales-logs/${anySale.sales_log_id}/allocations`)
  expect(al.status).toBe(403)
  expect(moneyKeys(al.body)).toEqual([])
  const sent = await apiAs(request, 'WORKER', 'POST', '/sales-logs', { crop_cycle_id: ids.cycle, buyer_name: 'x', sales_channel: 'DIRECT', sold_qty: 10, unit_price_amount: 1000, sold_at: ids.today, allocations: [{ storage_lot_id: ids.lotA, allocated_qty: 10 }] }, { 'Idempotency-Key': crypto.randomUUID() })
  expect(sent.status).toBe(403)
  expect(moneyKeys(sent.body)).toEqual([])
})
