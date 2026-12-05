// @trace FR-AUTH-04 FR-AUTH-05 FR-MENU-01 FR-PROFIT-05
// WO-329 (qa): W3 smoke scenario 5 (roles on screen) against the REAL backend in a throwaway dev schema `test_<hex>` (never farm_db public).
// For FARM_OWNER, FARM_MANAGER, FIELD_WORKER, SALES_MANAGER, ACCOUNT_MANAGER: the real Sidebar leaf count equals the rule of sidebarRule.ts (W1_SNAPSHOT where it
// has the role), every money / approval screen the role does not hold is blocked on a direct URL (no API read of its data), and a FIELD_WORKER session never
// receives a money key. Users and ids arrive through E2E_USERS_JSON only (no secret in any file). Supporting evidence, no TC-ID claimed.
import { test, expect, type Page } from '@playwright/test'
import { token, payload, API, loginAs, moneyKeys } from '../qa_w2_gate/support/realHelpers'
import { expandAllGroups, sidebarLeaves } from '../menu/support/helpers'
import { W1_SNAPSHOT, expectedLeafCount, heldCodes } from '../menu/support/sidebarRule'

const ROLES: Array<[string, string]> = [
  ['OWNER', 'FARM_OWNER'],
  ['MANAGER', 'FARM_MANAGER'],
  ['WORKER', 'FIELD_WORKER'],
  ['SALES', 'SALES_MANAGER'],
  ['ACCOUNT', 'ACCOUNT_MANAGER'],
]
// direct URL -> permission the route requires (frontend/src/features/*/routes.ts)
const SCREENS: Array<[string, string]> = [
  ['/cost', 'COST_VIEW'],
  ['/sales', 'SALES_VIEW'],
  ['/settlements', 'SETTLEMENT_VIEW'],
  ['/settlements/payments', 'SETTLEMENT_VIEW'],
  ['/profit', 'PROFIT_VIEW'],
  ['/close', 'CLOSE_PERIOD_REOPEN_REQUEST'],
  ['/close/reopen', 'CLOSE_PERIOD_REOPEN_REQUEST'],
  ['/harvest', 'HARVEST_VIEW'],
]
const MONEY_PATHS = /(cost-logs|sales-logs|settlements|profit-summary|dashboard\/metrics|approvals\/pending)/

// The access token lives in memory only, so `page.goto` would end the session: enter the URL inside the app (vue-router guards run as for a typed URL).
async function openInApp(page: Page, path: string) {
  await page.evaluate((p) => {
    window.history.pushState({}, '', p)
    window.dispatchEvent(new PopStateEvent('popstate', { state: {} }))
  }, path)
}

test.describe.configure({ mode: 'serial' })

for (const [who, roleCode] of ROLES) {
  test(`S5 ${roleCode}: 사이드바 규칙 값, 권한 없는 화면 직접 URL 차단(데이터 요청 0)`, async ({ page }) => {
    const apiPaths: string[] = []
    page.on('request', (r) => {
      const u = new URL(r.url())
      if (u.pathname.startsWith('/api/v1/')) apiPaths.push(u.pathname + u.search)
    })
    await loginAs(page, who, '/')
    await expandAllGroups(page)
    const leaves = await sidebarLeaves(page).count()
    expect(leaves, `${roleCode} sidebar leaves`).toBe(expectedLeafCount(roleCode))
    if (W1_SNAPSHOT[roleCode] !== undefined) expect(leaves).toBe(W1_SNAPSHOT[roleCode])
    const held = heldCodes(roleCode)
    for (const [url, code] of SCREENS) {
      apiPaths.length = 0
      await openInApp(page, url)
      if (held.has(code)) {
        await expect(page, `${roleCode} ${url}`).not.toHaveURL(/\/forbidden/)
      } else {
        await expect(page, `${roleCode} ${url}`).toHaveURL(/\/forbidden/)
        expect(apiPaths.filter((p) => MONEY_PATHS.test(p)), `${roleCode} ${url} data requests`).toEqual([])
      }
    }
  })
}

test('S5 FIELD_WORKER: 읽을 수 있는 응답 본문에 금액 키 0, 금전 라우트는 403 (본문 확인)', async ({ playwright }) => {
  const { ids } = payload()
  const request = await playwright.request.newContext()
  const t = await token(request, 'WORKER')
  const get = async (p: string) => {
    const r = await request.get(`${API}${p}${p.includes('?') ? '&' : '?'}farm_business_id=${ids.farm}`, { headers: { Authorization: `Bearer ${t}` } })
    let body: unknown = null
    try {
      body = await r.json()
    } catch {
      body = null
    }
    return { status: r.status(), body }
  }
  for (const p of ['/harvest-logs', '/dashboard/worker', '/work-plans', '/work-logs', '/crop-cycles', `/farm-businesses/${ids.farm}/close-status?month=2027-05`, '/auth/me']) {
    const r = await get(p)
    expect(r.status, p).toBeLessThan(400)
    expect(moneyKeys(r.body), p).toEqual([])
  }
  for (const p of ['/cost-logs', '/sales-logs', `/farm-businesses/${ids.farm}/settlements`, `/crop-cycles/${ids.cycle}/profit-summary`, '/dashboard/metrics', '/cost-logs/summary']) {
    const r = await get(p)
    expect(r.status, p).toBe(403)
    expect(moneyKeys(r.body), p).toEqual([])
  }
})
