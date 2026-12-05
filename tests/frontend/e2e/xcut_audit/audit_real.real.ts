// @trace FR-AUTH-05 FR-AUTH-25
// WO-502 step 6: six correction / cancel flows of the audit through the REAL screens and the REAL backend in a throwaway dev schema `test_<hex>` (never farm_db
// public). Supporting evidence, no TC-ID claimed (the cases are proven in mock mode: audit_rules.spec.ts / catalog_cases.spec.ts). Flows: 필지 사용 종료,
// 비용 취소, 작업일지 취소, 판매 취소, 역할 회수, 마감 월의 비용 취소(재오픈 안내). Each flow checks R1 (no 삭제 label), R2 (nothing is sent without a reason, the body
// carries it) and R3 (the record is still there with its cancelled state). The driver (xcut_audit/real_driver_502.py) creates the schema, seeds one farm with
// OWNER / ACCOUNT / MEMBER, starts the API and passes users and ids through E2E_USERS_JSON only. No secret is ever written to a file.
import { test, expect, type Page } from '@playwright/test'
import { apiAs, loginAs, payload, writes } from '../qa_w2_gate/support/realHelpers'
import { deleteLabels } from './support/engine'

const region = (page: Page, name: string) => page.getByRole('region', { name })
const flash = (page: Page, text: string | RegExp) => page.getByRole('status').filter({ hasText: text })
const key = () => crypto.randomUUID()
/** Business writes the page made (the login call is not one). */
const sent = (seen: string[]) => seen.filter((x) => /^(POST|PATCH|DELETE) /.test(x) && !/^POST \/auth\//.test(x))
const POLY = { type: 'Polygon', coordinates: [[[126.4, 34.99], [126.401, 34.99], [126.401, 34.991], [126.4, 34.991], [126.4, 34.99]]] }

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const S: Record<string, any> = {}
// eslint-disable-next-line @typescript-eslint/no-explicit-any
async function owner(request: any, method: 'GET' | 'POST' | 'PATCH' | 'PUT', path: string, data?: unknown) {
  const sep = path.includes('?') ? '&' : '?'
  return apiAs(request, 'OWNER', method as 'GET' | 'POST' | 'PATCH', `${path}${sep}farm_business_id=${S.farm}`, data, method === 'GET' ? {} : { 'Idempotency-Key': key() })
}

test.describe.configure({ mode: 'serial' })

test.beforeAll(async ({ request }) => {
  const { ids } = payload()
  S.farm = ids.farm
  const f1 = await owner(request, 'POST', '/fields', { name: '감사논(작형)', location: POLY, area_m2: 3000, soil_type: '식양토' })
  expect(f1.status, JSON.stringify(f1.body)).toBe(201)
  S.field = f1.body.field_id
  const f2 = await owner(request, 'POST', '/fields', { name: '감사밭(종료용)', location: POLY, area_m2: 1000, soil_type: '사양토' })
  expect(f2.status, JSON.stringify(f2.body)).toBe(201)
  S.field2 = f2.body.field_id
  const c1 = await owner(request, 'POST', '/crop-cycles', { field_id: S.field, season_year: 2027, crop_id: ids.crop, variety_id: ids.variety, cultivation_type: 'TRANSPLANT_GENERAL' })
  expect(c1.status, JSON.stringify(c1.body)).toBe(201)
  S.cycle = c1.body.crop_cycle_id
  const cost = (amount: number, date: string) => ({ crop_cycle_id: S.cycle, cost_category: 'ETC', cost_detail_code_id: ids.cost_code, amount, incurred_date: date })
  const k1 = await owner(request, 'POST', '/cost-logs', cost(123000, '2027-04-04'))
  expect(k1.status, JSON.stringify(k1.body)).toBe(201)
  S.cost1 = k1.body.cost_log_id
  const k2 = await owner(request, 'POST', '/cost-logs', cost(77000, '2027-05-20'))
  expect(k2.status, JSON.stringify(k2.body)).toBe(201)
  S.cost2 = k2.body.cost_log_id
  const w = await owner(request, 'POST', '/work-logs', { crop_cycle_id: S.cycle, work_code_id: ids.work_code, log_date: '2027-04-10' })
  expect(w.status, JSON.stringify(w.body)).toBe(201)
  S.work = w.body.work_log_id
  const hv = await owner(request, 'POST', '/harvest-logs', { crop_cycle_id: S.cycle, harvest_date: '2027-04-12', raw_harvest_qty: 5000, marketable_qty: 3800, non_marketable_qty: 1200, moisture_percent: 15 })
  expect(hv.status, JSON.stringify(hv.body)).toBe(201)
  const sale = await owner(request, 'POST', '/sales-logs', { crop_cycle_id: S.cycle, buyer_name: '감사구매처', sold_qty: 100, unit_price_amount: 2000, sold_at: '2027-04-14', sales_channel: 'DIRECT' })
  expect(sale.status, JSON.stringify(sale.body)).toBe(201)
  S.sale = sale.body.sales_log_id
})

/** R2 on a real screen: an empty reason sends nothing; returns the recorded writes. */
async function reasonFlow(page: Page, seen: string[], opener: () => Promise<void>, label: string | RegExp, submit: string | RegExp, why: string) {
  expect(await deleteLabels(page), 'R1 list state').toEqual([])
  await opener()
  expect(await deleteLabels(page), 'R1 opened form').toEqual([])
  const before = seen.length
  await page.getByLabel(label, { exact: typeof label === 'string' }).first().fill('')
  await page.getByRole('button', { name: submit, exact: typeof submit === 'string' }).first().click()
  await page.waitForTimeout(200)
  expect(seen.length, 'R2 nothing is sent without a reason').toBe(before)
  await page.getByLabel(label, { exact: typeof label === 'string' }).first().fill(why)
  await page.getByRole('button', { name: submit, exact: typeof submit === 'string' }).first().click()
}

test('real: 필지 사용 종료 — 사유 필수(전송 0), 목록에서 숨겨지고 취소 포함 보기에 남는다, 물리 삭제 없음 (SCR-FIELD-01)', async ({ page, request }) => {
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'OWNER', '/fields')
  await page.getByRole('row', { name: /감사밭/ }).getByRole('button', { name: '감사밭(종료용)', exact: true }).click()
  const detail = region(page, '필지 상세')
  await reasonFlow(page, seen, () => detail.getByRole('button', { name: '사용 종료', exact: true }).click(), '사용 종료 사유', '사용 종료 확정', '감사 사용 종료')
  await expect(flash(page, '사용 종료했습니다')).toBeVisible()
  expect(sent(seen)).toEqual([`POST /fields/:id/cancel 200`])
  await expect(page.getByRole('row', { name: /감사밭/ })).toHaveCount(0)
  await page.getByLabel('취소 포함').check()
  await page.getByRole('button', { name: '조회', exact: true }).click()
  await expect(page.getByRole('row', { name: /감사밭/ })).toContainText('사용 종료')
  const got = await apiAs(request, 'OWNER', 'GET', `/fields?include_cancelled=true&farm_business_id=${S.farm}`)
  expect(got.status).toBe(200)
  const mine = (got.body.items as Array<Record<string, unknown>>).find((r) => r.field_id === S.field2)
  expect(mine, 'the field is still stored').toBeTruthy()
  expect(mine!.cancelled_at ?? mine!.status, 'the record is kept with its cancel mark').toBeTruthy()
})

test('real: 비용 취소 — 사유 필수, 취소 행은 합계에서 빠지고 취소 포함 보기에 남는다 (SCR-COST-01)', async ({ page, request }) => {
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'OWNER', '/cost')
  await page.getByLabel('작형', { exact: true }).first().selectOption(S.cycle)
  await page.getByRole('button', { name: '조회', exact: true }).click()
  await region(page, '비용 목록').getByRole('row', { name: /123,000원/ }).getByRole('button').first().click()
  await reasonFlow(page, seen, () => region(page, '비용 상세').getByRole('button', { name: '비용 취소', exact: true }).click(), '취소 사유', '취소 확정', '감사 비용 취소')
  await expect(flash(page, '비용을 취소했습니다')).toBeVisible()
  expect(sent(seen)).toEqual([`POST /cost-logs/:id/cancel 200`])
  await expect(region(page, '비용 목록').getByRole('row', { name: /123,000원/ })).toHaveCount(0)
  await page.getByLabel('취소된 비용 포함').check()
  await page.getByRole('button', { name: '조회', exact: true }).click()
  await expect(region(page, '비용 목록').getByRole('row', { name: /123,000원.*취소/ })).toHaveCount(1)
  const rows = await apiAs(request, 'OWNER', 'GET', `/cost-logs?crop_cycle_id=${S.cycle}&include_cancelled=true&limit=200&farm_business_id=${S.farm}`)
  const mine = (rows.body.items as Array<Record<string, unknown>>).find((r) => r.cost_log_id === S.cost1)
  expect(mine, 'still stored').toBeTruthy()
  expect(mine!.cancelled_at ?? mine!.status).toBeTruthy()
})

test('real: 작업일지 기록 취소 — 사유 필수, 일지는 취소됨으로 남는다 (SCR-WORK-01)', async ({ page, request }) => {
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'OWNER', '/work-logs')
  await region(page, '작업일지 목록').getByRole('button').first().click()
  await reasonFlow(page, seen, () => region(page, '작업일지 상세').getByRole('button', { name: '기록 취소', exact: true }).click(), '취소 사유', '기록 취소 확정', '감사 일지 취소')
  await expect(flash(page, '작업일지를 취소했습니다')).toBeVisible()
  expect(sent(seen)).toEqual([`POST /work-logs/:id/cancel 200`])
  await expect(region(page, '작업일지 상세')).toContainText('취소됨')
  const got = await apiAs(request, 'OWNER', 'GET', `/work-logs/${S.work}?farm_business_id=${S.farm}`)
  expect(got.status).toBe(200)
  expect(got.body.cancelled_at, 'the log is kept with its cancel mark').toBeTruthy()
})

test('real: 판매 취소 — 사유 필수, 판매는 취소 상태로 남는다 (SCR-SALE-02)', async ({ page, request }) => {
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'OWNER', '/sales')
  await page.getByLabel('작형', { exact: true }).selectOption(S.cycle)
  await region(page, '판매 목록').getByRole('button', { name: '감사구매처', exact: true }).click()
  await reasonFlow(page, seen, () => region(page, '판매 상세').getByRole('button', { name: '판매 취소', exact: true }).click(), '취소 사유', '판매 취소 실행', '감사 판매 취소')
  await expect(flash(page, '판매를 취소했습니다')).toBeVisible()
  expect(sent(seen)).toEqual([`POST /sales-logs/:id/cancel 200`])
  await expect(region(page, '판매 목록').getByRole('row', { name: /감사구매처/ })).toContainText('취소')
  const got = await apiAs(request, 'OWNER', 'GET', `/sales-logs?crop_cycle_id=${S.cycle}&include_cancelled=true&limit=200&farm_business_id=${S.farm}`)
  expect(got.status).toBe(200)
  const mine = (got.body.items as Array<Record<string, unknown>>).find((r) => r.sales_log_id === S.sale)
  expect(mine, 'the sale is still stored').toBeTruthy()
  expect(JSON.stringify(mine), 'the sale is kept as CANCELLED').toMatch(/CANCELLED|"cancelled_at":"/)
})

test('real: 역할 회수 — 사유 필수, 회수된 역할 행은 이력으로 남는다 (SCR-ACCOUNT-01 구성원·역할)', async ({ page, request }) => {
  const { ids } = payload()
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'OWNER', '/account/farm-businesses')
  await page.getByRole('region', { name: '영농경영계정 목록' }).getByRole('row').nth(1).getByRole('button').first().click()
  const detail = page.getByRole('region', { name: '영농경영계정 상세' })
  await detail.getByRole('tab', { name: '구성원·역할' }).click()
  const line = detail.getByRole('list', { name: '구성원·역할 목록' }).getByRole('listitem').filter({ hasText: ids.member_name })
  await expect(line).toHaveCount(1)
  await reasonFlow(page, seen, () => line.getByRole('button', { name: '역할 회수' }).click(), '회수 사유', '회수 확정', '감사 역할 회수')
  await expect(line).toContainText('회수됨')
  expect(sent(seen)).toEqual([`POST /users/:id/roles/:id/revoke 200`])
  const members = await apiAs(request, 'OWNER', 'GET', `/farm-businesses/${S.farm}/members`)
  expect(members.status).toBe(200)
  expect(JSON.stringify(members.body), 'the revoked role stays as history (status REVOKED)').toContain('"status":"REVOKED"')
})

test('real: 마감된 월의 비용 취소 — 서버 409 CLOSED_PERIOD, 화면은 재오픈 요청 절차를 안내하고 기록은 그대로 (SCR-COST-01)', async ({ page, request }) => {
  const close = await owner(request, 'POST', `/farm-businesses/${S.farm}/close-monthly`, { period_year_month: '2027-05' })
  expect(close.status, JSON.stringify(close.body)).toBeLessThan(300)
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'OWNER', '/cost')
  await page.getByLabel('작형', { exact: true }).first().selectOption(S.cycle)
  await page.getByRole('button', { name: '조회', exact: true }).click()
  await region(page, '비용 목록').getByRole('row', { name: /77,000원/ }).getByRole('button').first().click()
  await region(page, '비용 상세').getByRole('button', { name: '비용 취소', exact: true }).click()
  await page.getByLabel('취소 사유', { exact: true }).fill('마감 월 취소 시도')
  await page.getByRole('button', { name: '취소 확정', exact: true }).click()
  await expect(page.getByRole('alert').filter({ hasText: '재오픈' }).first()).toBeVisible()
  expect(seen.filter((s) => /^POST \/cost-logs\/:id\/cancel/.test(s))).toEqual([`POST /cost-logs/:id/cancel 409`])
  const rows = await apiAs(request, 'OWNER', 'GET', `/cost-logs?crop_cycle_id=${S.cycle}&limit=200&farm_business_id=${S.farm}`)
  const mine = (rows.body.items as Array<Record<string, unknown>>).find((r) => r.cost_log_id === S.cost2)
  expect(mine, 'the closed-month cost is unchanged and live').toBeTruthy()
  expect(mine!.cancelled_at ?? null).toBeNull()
})
