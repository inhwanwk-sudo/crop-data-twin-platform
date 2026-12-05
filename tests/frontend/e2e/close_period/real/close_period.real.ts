// @trace FR-AUTH-20 FR-AUTH-21 FR-AUTH-22 FR-WORK-09 FR-AUTH-04
// WO-326: SCR-CLOSE-01 / SCR-CLOSE-02 against the REAL backend (WO-310, qa-checked in WO-316; close-status = ADR-0177) in a throwaway dev schema `test_<hex>`.
// The driver (outside the repository) creates the schema, seeds users (OWNER, OWNER2, MANAGER, WORKER, SALES), one farm, a work log dated 2027-03 and two crop
// cycles (IN_PROGRESS, SETTLED) directly, starts uvicorn and runs this file through its own Playwright config; users and ids arrive through the process-env
// variable E2E_USERS_JSON only (no secret in any file). Supporting evidence for the mock-mode cases, no TC-ID claimed.
// Scenario: month close (FARM_OWNER) -> correction of a closed work log refused with the reopen guidance (FARM_MANAGER) -> reopen request from SCR-CLOSE-01
// -> own request cannot be approved -> approval by the other owner -> the correction is accepted; season close and its reopening; blocked roles.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'
import { apiAs, loginAs, payload, writes } from '../../qa_w2_gate/support/realHelpers'

declare const process: { env: Record<string, string | undefined> }
const region = (page: Page, name: string) => page.getByRole('region', { name })
const flash = (page: Page, text: string | RegExp) => page.getByRole('status').filter({ hasText: text })
const key = () => `wo326-${Math.random().toString(16).slice(2)}-${Date.now()}`
const sidebarLink = async (page: Page, name: string) => {
  const nav = page.getByRole('navigation', { name: '주 메뉴' })
  const toggles = nav.locator('button[aria-expanded]')
  for (let i = 0; i < (await toggles.count()); i++) if ((await toggles.nth(i).getAttribute('aria-expanded')) === 'false') await toggles.nth(i).click()
  await nav.getByRole('link', { name }).click()
}
async function lookup(page: Page, month: string) {
  await page.getByLabel('마감연월', { exact: true }).fill(month)
  await region(page, '월 마감').getByRole('button', { name: '조회' }).click()
  await expect(region(page, '월 마감').getByText(`${month} 월 마감 상태`)).toBeVisible()
}

test.describe.configure({ mode: 'serial' })

test('real: 월 마감(FARM_OWNER) — 조회 → 확인 창 → 마감 실행, 서버에 마감 1건', async ({ page, request }) => {
  const { ids } = payload()
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'OWNER', '/close')
  await expect(page.getByRole('heading', { level: 1, name: '월마감·시즌마감' })).toBeVisible()
  await lookup(page, ids.month)
  await expect(region(page, '월 마감').getByText('열림', { exact: true })).toBeVisible()
  await region(page, '월 마감').getByRole('button', { name: '월 마감 실행' }).click()
  await page.getByRole('form', { name: '월 마감 확인' }).getByRole('button', { name: '마감 실행', exact: true }).click()
  await expect(flash(page, `${ids.month} 월을 마감했습니다`)).toBeVisible()
  await expect(region(page, '월 마감').getByText('마감됨', { exact: true })).toBeVisible()
  await expect(region(page, '월 마감').getByRole('button', { name: '월 마감 실행' })).toBeDisabled()
  expect(seen.filter((s) => s.includes('close-monthly'))).toEqual(['POST /farm-businesses/:id/close-monthly 201'])
  const st = await apiAs(request, 'OWNER', 'GET', `/farm-businesses/${ids.farm}/close-status?month=${ids.month}`)
  expect(st.status).toBe(200)
  expect(st.body).toMatchObject({ month: ids.month, monthly_closed: true })
  expect(st.body.monthly_close_period_id).toBeTruthy()
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real: 마감 월의 작업일지 정정은 재오픈 안내로 거부되고 재오픈 요청 작성까지 이어진다 (FARM_MANAGER)', async ({ page, request }) => {
  const { ids } = payload()
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'MANAGER', '/work-logs')
  const list = region(page, '작업일지 목록')
  await expect(list.getByRole('row').nth(1)).toBeVisible()
  await list.getByRole('row').nth(1).getByRole('button').first().click()
  const panel = region(page, '작업일지 상세')
  await panel.getByRole('button', { name: '정정', exact: true }).click()
  const form = page.getByRole('form', { name: '작업일지 정정' })
  await form.getByLabel('작업내용').fill('마감 뒤 정정 시도')
  await form.getByLabel('정정 사유').fill('오기')
  await form.getByRole('button', { name: '정정 저장' }).click()
  const guide = page.getByRole('alert').filter({ hasText: '재오픈' })
  await expect(guide).toBeVisible()
  await expect(guide).toContainText('마감')
  await expect(page.getByText('저장에 실패했습니다')).toHaveCount(0)
  expect(seen.some((s) => /PATCH \/work-logs\/:id 409/.test(s))).toBe(true)
  // the server refuses the same thing with 409 CLOSED_PERIOD (not a permission error)
  const got = await apiAs(request, 'MANAGER', 'GET', `/work-logs/${ids.work_log}`)
  expect(got.status).toBe(200)
  const patched = await apiAs(request, 'MANAGER', 'PATCH', `/work-logs/${ids.work_log}`, { details: 'x', reason: 'y', expected_updated_at: got.body.updated_at })
  expect(patched.status).toBe(409)
  expect(patched.body.error_code).toBe('CLOSED_PERIOD')

  // the way on: Sidebar 마감 관리 -> the month is closed -> 재오픈 요청 (FARM_MANAGER holds no execute button)
  await form.getByRole('button', { name: '돌아가기' }).click()
  await sidebarLink(page, '마감 관리')
  await expect(page.getByRole('heading', { level: 1, name: '월마감·시즌마감' })).toBeVisible()
  await lookup(page, ids.month)
  await expect(region(page, '월 마감').getByText('마감됨', { exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: '월 마감 실행' })).toHaveCount(0)
  await region(page, '월 마감').getByRole('link', { name: '재오픈 요청' }).click()
  const req = page.getByRole('form', { name: '재오픈 요청 작성' })
  await expect(req.getByText(`${ids.month} 월 마감`)).toBeVisible()
  await req.getByLabel('재오픈 사유').fill('3월 작업일지 정정 필요')
  await req.getByRole('button', { name: '요청 등록' }).click()
  await expect(flash(page, '재오픈 요청을 등록했습니다')).toBeVisible()
  expect(seen.filter((s) => s.includes('reopen-requests'))).toContain('POST /close-periods/:id/reopen-requests 201')
  const waiting = await apiAs(request, 'MANAGER', 'GET', `/close-periods/reopen-requests?farm_business_id=${ids.farm}&status=REQUESTED`)
  expect(waiting.status).toBe(200)
  expect(waiting.body.items).toHaveLength(1)
  expect(waiting.body.items[0]).toMatchObject({ period_year_month: ids.month, request_reason: '3월 작업일지 정정 필요' })
  // FARM_MANAGER may not approve: no button, the server says 403 too
  await region(page, '재오픈 요청 목록').getByRole('button', { name: ids.month, exact: true }).click()
  await expect(region(page, '재오픈 요청 상세').getByRole('button', { name: '재오픈 승인' })).toHaveCount(0)
  const denied = await apiAs(request, 'MANAGER', 'POST', `/close-periods/${waiting.body.items[0].close_period_id}/reopen`, { reason: 'x' }, { 'Idempotency-Key': key() })
  expect(denied.status).toBe(403)
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real: 대표자 승인 — 목록 → 상세 → 사유 필수 → 재오픈 승인 → 월이 다시 열리고 정정이 저장된다 (FARM_OWNER)', async ({ page, request }) => {
  const { ids } = payload()
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'OWNER', '/close/reopen')
  await expect(page.getByRole('heading', { level: 1, name: '마감 재오픈 요청·승인' })).toBeVisible()
  await region(page, '재오픈 요청 목록').getByRole('button', { name: ids.month, exact: true }).click()
  const detail = region(page, '재오픈 요청 상세')
  await expect(detail).toContainText('3월 작업일지 정정 필요')
  await detail.getByRole('button', { name: '재오픈 승인' }).click()
  await expect(detail.getByText('승인 사유를 입력해 주세요.')).toBeVisible()
  await detail.getByLabel('승인 사유').fill('정정 필요 확인')
  await detail.getByRole('button', { name: '재오픈 승인' }).click()
  await expect(flash(page, '재오픈을 승인했습니다')).toBeVisible()
  expect(seen.filter((s) => s.endsWith('/reopen 200') || s.includes('/reopen '))).toEqual(['POST /close-periods/:id/reopen 200'])
  await expect(region(page, '재오픈 요청 목록').getByRole('button', { name: ids.month, exact: true })).toHaveCount(0)
  const st = await apiAs(request, 'OWNER', 'GET', `/farm-businesses/${ids.farm}/close-status?month=${ids.month}`)
  expect(st.body).toMatchObject({ monthly_closed: false, monthly_close_period_id: null })
  // the correction that was refused is accepted now
  const got = await apiAs(request, 'MANAGER', 'GET', `/work-logs/${ids.work_log}`)
  const patched = await apiAs(request, 'MANAGER', 'PATCH', `/work-logs/${ids.work_log}`, { details: '재오픈 뒤 정정', reason: '오기 정정', expected_updated_at: got.body.updated_at })
  expect(patched.status).toBe(200)
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real: 본인이 올린 재오픈 요청은 본인이 승인할 수 없고 다른 대표자가 승인한다 (FARM_OWNER 2명)', async ({ page, browser, request }) => {
  const { ids } = payload()
  await loginAs(page, 'OWNER', '/close')
  await lookup(page, ids.month)
  await region(page, '월 마감').getByRole('button', { name: '월 마감 실행' }).click()
  await page.getByRole('form', { name: '월 마감 확인' }).getByRole('button', { name: '마감 실행', exact: true }).click()
  await expect(flash(page, `${ids.month} 월을 마감했습니다`)).toBeVisible()
  await region(page, '월 마감').getByRole('link', { name: '재오픈 요청' }).click()
  const req = page.getByRole('form', { name: '재오픈 요청 작성' })
  await req.getByLabel('재오픈 사유').fill('대표자 본인 요청')
  await req.getByRole('button', { name: '요청 등록' }).click()
  await expect(flash(page, '재오픈 요청을 등록했습니다')).toBeVisible()
  await region(page, '재오픈 요청 목록').getByRole('button', { name: ids.month, exact: true }).click()
  const detail = region(page, '재오픈 요청 상세')
  await expect(detail.getByRole('button', { name: '재오픈 승인' })).toBeDisabled()
  await expect(detail.getByText('요청자 본인은 같은 요청을 승인할 수 없습니다')).toBeVisible()
  const waiting = await apiAs(request, 'OWNER', 'GET', `/close-periods/reopen-requests?farm_business_id=${ids.farm}&status=REQUESTED`)
  const self = await apiAs(request, 'OWNER', 'POST', `/close-periods/${waiting.body.items[0].close_period_id}/reopen`, { reason: 'x' }, { 'Idempotency-Key': key() })
  expect(self.status).toBe(403)

  const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 }, locale: 'ko-KR' })
  const other = await ctx.newPage()
  await loginAs(other, 'OWNER2', '/close/reopen')
  await region(other, '재오픈 요청 목록').getByRole('button', { name: ids.month, exact: true }).click()
  const d2 = region(other, '재오픈 요청 상세')
  await d2.getByLabel('승인 사유').fill('다른 대표자 승인')
  await expect(d2.getByRole('button', { name: '재오픈 승인' })).toBeEnabled()
  await d2.getByRole('button', { name: '재오픈 승인' }).click()
  await expect(flash(other, '재오픈을 승인했습니다')).toBeVisible()
  await ctx.close()
  const st = await apiAs(request, 'OWNER', 'GET', `/farm-businesses/${ids.farm}/close-status?month=${ids.month}`)
  expect(st.body.monthly_closed).toBe(false)
})

test('real: 시즌 마감(FARM_OWNER) — 정산완료 작형만 마감 → 재오픈 요청·승인 → 작형이 정산완료로 복원', async ({ page, browser, request }) => {
  const { ids } = payload()
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'OWNER', '/close')
  const table = region(page, '시즌 마감').getByRole('table', { name: '작형 목록' })
  await expect(table).toBeVisible()
  // an in-progress cycle is visible but cannot be closed (reason shown); the settled one can
  await expect(table.getByRole('row').filter({ hasText: ids.cycle_open }).getByRole('button', { name: '시즌 마감' })).toBeDisabled()
  const row = table.getByRole('row').filter({ hasText: ids.cycle_settled })
  await row.getByRole('button', { name: '시즌 마감' }).click()
  await page.getByRole('form', { name: '시즌 마감 확인' }).getByRole('button', { name: '마감 실행', exact: true }).click()
  await expect(flash(page, `작형 ${ids.cycle_settled} 시즌을 마감했습니다`)).toBeVisible()
  await expect(row).toContainText('시즌 마감됨')
  expect(seen.filter((s) => s.includes('close-season'))).toEqual([`POST /crop-cycles/${ids.cycle_settled}/close-season 201`])
  const c = await apiAs(request, 'OWNER', 'GET', `/crop-cycles/${ids.cycle_settled}`)
  expect(c.body.status).toBe('CLOSED')

  // FARM_MANAGER requests the reopening from the closed season row
  const mctx = await browser.newContext({ viewport: { width: 1280, height: 800 }, locale: 'ko-KR' })
  const mgr = await mctx.newPage()
  await loginAs(mgr, 'MANAGER', '/close')
  await expect(region(mgr, '시즌 마감').getByRole('button', { name: '시즌 마감' })).toHaveCount(0)
  await region(mgr, '시즌 마감').getByRole('table', { name: '작형 목록' }).getByRole('row').filter({ hasText: ids.cycle_settled }).getByRole('link', { name: '재오픈 요청' }).click()
  const req = mgr.getByRole('form', { name: '재오픈 요청 작성' })
  await expect(req.getByText(`${ids.cycle_settled} 시즌 마감`)).toBeVisible()
  await req.getByLabel('재오픈 사유').fill('수확량 정정')
  await req.getByRole('button', { name: '요청 등록' }).click()
  await expect(flash(mgr, '재오픈 요청을 등록했습니다')).toBeVisible()
  await mctx.close()

  await loginAs(page, 'OWNER', '/close/reopen')
  await region(page, '재오픈 요청 목록').getByRole('button', { name: ids.cycle_settled, exact: true }).click()
  const detail = region(page, '재오픈 요청 상세')
  await detail.getByLabel('승인 사유').fill('수확량 정정 승인')
  await detail.getByRole('button', { name: '재오픈 승인' }).click()
  await expect(flash(page, '재오픈을 승인했습니다')).toBeVisible()
  const after = await apiAs(request, 'OWNER', 'GET', `/crop-cycles/${ids.cycle_settled}`)
  expect(after.body.status).toBe('SETTLED')
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real: FIELD_WORKER·SALES_MANAGER — 메뉴 비노출, 직접 URL 차단, 마감 API 403', async ({ page, request }) => {
  const { ids } = payload()
  for (const who of ['WORKER', 'SALES']) {
    const seen: string[] = []
    page.on('request', (r) => {
      if (/\/api\/v1\/(close-periods|farm-businesses\/[^/]+\/close-)/.test(r.url())) seen.push(r.url())
    })
    await loginAs(page, who, '/forbidden')
    const nav = page.getByRole('navigation', { name: '주 메뉴' })
    const toggles = nav.locator('button[aria-expanded]')
    for (let i = 0; i < (await toggles.count()); i++) if ((await toggles.nth(i).getAttribute('aria-expanded')) === 'false') await toggles.nth(i).click()
    await expect(nav.getByRole('link', { name: '마감 관리' })).toHaveCount(0)
    await page.evaluate(() => {
      history.pushState({}, '', '/close')
      window.dispatchEvent(new PopStateEvent('popstate', { state: history.state }))
    })
    await expect(page).toHaveURL(/\/forbidden/)
    expect(seen).toEqual([])
    const m = await apiAs(request, who, 'POST', `/farm-businesses/${ids.farm}/close-monthly`, { period_year_month: '2027-06' }, { 'Idempotency-Key': key() })
    expect(m.status).toBe(403)
    await page.context().clearCookies()
  }
})
