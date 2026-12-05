// @trace FR-MATERIAL-01 FR-MATERIAL-03 FR-MATERIAL-04 FR-MATERIAL-07 FR-MATERIAL-08 FR-AUTH-04
// WO-232 (qa): SCR-MATERIAL-01 against the REAL backend (WO-205/208) in a throwaway dev schema - the carried-over WO-225 scenario: inbound -> safety
// stock -> usage history / material cost, and the FIELD_WORKER money rules judged on real response bodies. Supporting evidence, no TC-ID claimed
// (the TC cases are proven in mock mode, material_screen.spec.ts). Run through the driver (QA-WO-232 section 2).
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'
import { apiAs, loginAs, moneyKeys, payload, writes } from '../../qa_w2_gate/support/realHelpers'

const region = (page: Page, name: string) => page.getByRole('region', { name })
const list = (page: Page) => region(page, '자재 재고 목록')
const detail = (page: Page) => region(page, '자재 상세')

test.describe.configure({ mode: 'serial' })

test('real: 입고 등록 -> 잔량이 서버 값과 일치 -> 안전재고 기준 설정(부족 표시) -> 투입 이력·자재비 (FARM_OWNER)', async ({ page, request }) => {
  const { ids } = payload()
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'OWNER', '/materials')
  await expect(page.getByRole('heading', { level: 1, name: '자재 재고 관리' })).toBeVisible()

  await page.getByRole('button', { name: '입고 등록', exact: true }).click()
  const form = page.getByRole('form', { name: '입고 등록' })
  await form.getByLabel('거래구분').selectOption('INBOUND')
  await form.getByLabel('대분류').selectOption('FERTILIZER')
  await form.getByLabel('자재명').fill('요소비료')
  await form.getByLabel('수량').fill('100')
  await form.getByLabel('단위').fill('kg')
  await form.getByRole('button', { name: '저장' }).click()
  await expect(page.getByRole('status').filter({ hasText: /등록했습니다/ })).toBeVisible()
  expect(seen.filter((s) => s.startsWith('POST /materials/stock'))).toEqual(['POST /materials/stock 201'])

  // the balance on screen is the server's balance (inbound 100 + the seeded usage deduction)
  const stock = await apiAs(request, 'OWNER', 'GET', `/materials/stock?farm_business_id=${ids.farm}`)
  expect(stock.status).toBe(200)
  const item = stock.body.items.find((i: any) => i.material_name === '요소비료') // eslint-disable-line @typescript-eslint/no-explicit-any
  expect(item, 'stock row of 요소비료').toBeTruthy()
  expect(Number(item.balance_qty)).toBe(100 + stock.body.transactions.filter((t: any) => t.txn_type === 'USAGE_DEDUCTION').reduce((a: number, t: any) => a + Number(t.txn_qty), 0)) // eslint-disable-line @typescript-eslint/no-explicit-any
  await expect(list(page).getByRole('row', { name: /요소비료/ })).toContainText(`${Number(item.balance_qty)} kg`)

  // safety stock: a baseline above the balance shows 부족 (and the server holds it)
  await list(page).getByRole('button', { name: '요소비료', exact: true }).click()
  await detail(page).getByRole('button', { name: '기준 수량 설정' }).click()
  const sf = page.getByRole('form', { name: '기준 수량 설정' })
  await sf.getByLabel('기준 수량').fill('500')
  await sf.getByRole('button', { name: '기준 저장' }).click()
  await expect(page.getByRole('status').filter({ hasText: /기준 수량을 (설정|변경)했습니다/ })).toBeVisible()
  await expect(list(page).getByRole('row', { name: /요소비료/ })).toContainText('부족')
  // server state (the tokens live in memory only, so a reload would sign out): the stock API reports the same shortage
  const after = await apiAs(request, 'OWNER', 'GET', `/materials/stock?farm_business_id=${ids.farm}`)
  expect(Number(after.body.items.find((i: any) => i.material_name === '요소비료').min_qty)).toBe(500) // eslint-disable-line @typescript-eslint/no-explicit-any
  const safety = await apiAs(request, 'OWNER', 'GET', `/materials/safety-stocks?farm_business_id=${ids.farm}`)
  expect(JSON.stringify(safety.body)).toContain('500')
  expect(await seriousA11yViolations(page)).toEqual([])

  // usage history + material cost of the seeded log (10 kg x 1,500 = 15,000), managers only
  await page.getByRole('tab', { name: '투입 이력·자재비' }).click()
  await page.getByLabel('작형', { exact: true }).selectOption(ids.cycle)
  const logSelect = page.getByLabel('작업일지', { exact: true })
  await expect(logSelect.locator('option')).not.toHaveCount(1)
  const label = (await logSelect.locator('option').allTextContents()).find((t) => t.includes('2027-05-09'))
  expect(label, 'the seeded log is selectable').toBeTruthy()
  await logSelect.selectOption({ label: label! })
  await expect(region(page, '투입 이력').getByRole('row', { name: /요소비료/ })).toContainText('15,000')
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real: FIELD_WORKER - 재고 화면 차단, 자재 응답에 금액 키 없음, 금액을 보내면 403', async ({ page, request }) => {
  const { ids } = payload()
  const urls: string[] = []
  page.on('request', (r) => {
    const u = new URL(r.url())
    if (u.pathname.startsWith('/api/v1/materials')) urls.push(u.pathname)
  })
  await loginAs(page, 'WORKER', '/materials')
  await expect(page).toHaveURL(/\/forbidden/)
  expect(urls).toEqual([])
  // response bodies (not the UI): the worker's own log with a usage row has no money key
  const log = await apiAs(request, 'WORKER', 'POST', '/work-logs', { crop_cycle_id: ids.cycle, work_code_id: ids.wc_base, log_date: '2027-05-11' })
  expect(log.status).toBe(201)
  const lid = log.body.work_log_id
  const body = { material_type: 'FERTILIZER', material_name: '복합비료', quantity: 1, unit: 'kg', unit_price_type: 'ACTUAL' }
  const ok = await apiAs(request, 'WORKER', 'POST', `/work-logs/${lid}/materials`, body)
  expect(ok.status).toBe(201)
  expect(moneyKeys(ok.body)).toEqual([])
  // the worker holds no MATERIAL_VIEW: the usage list is not offered at all (the mobile screen never requests it)
  expect((await apiAs(request, 'WORKER', 'GET', `/work-logs/${lid}/materials`)).status).toBe(403)
  // someone else's log: no existence oracle for usage rows either
  expect((await apiAs(request, 'WORKER', 'GET', `/work-logs/${ids.usage_log}/materials`)).status).toBe(403)
  // the stock API is not for the worker, and a price in the body is refused (ADR-0176 item 2)
  expect((await apiAs(request, 'WORKER', 'GET', `/materials/stock?farm_business_id=${ids.farm}`)).status).toBe(403)
  const sent = await apiAs(request, 'WORKER', 'POST', `/work-logs/${lid}/materials`, { ...body, unit_price_amount: 999999 })
  expect(sent.status).toBe(403)
})
