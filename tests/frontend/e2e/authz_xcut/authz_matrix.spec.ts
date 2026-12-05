// @trace FR-AUTH-03 FR-AUTH-04 FR-AUTH-12 FR-AUTH-19
// WO-327: cross-cutting permission checks over the W3 screens (cost, harvest, sales, settlement, profit, close, home dashboard).
// MOCK MODE: GET /auth/me and /nav-menu-items are faked at the network boundary (menu/support/fakeBackend.ts, DDL 18 seed permission sets);
// nothing here talks to the real backend. Every other /api/v1 request a blocked role would make is recorded: a blocked role must make none.
// Case ids are the FE cases of docs/traceability/test_cases.csv (current rows; the SCREEN rows still name SCR-ACCOUNT-01..03 - see RESULT-WO-327 section 5).
// One role per test (QA-D-063). Expected visibility is derived from the seed permission set and the route permission, never hard-coded per role.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { installFakeBackend, type RoleCode } from '../menu/support/fakeBackend'
import { expandAllGroups, login, sidebar } from '../menu/support/helpers'
import { heldCodes } from '../menu/support/sidebarRule'
import { installFakeProfit, moneyKeysOf } from '../profit/support/fakeProfit'
import { installFakeSettle } from '../settlement/support/fakeSettle'

const ROLES: RoleCode[] = ['FARM_OWNER', 'FARM_MANAGER', 'FIELD_WORKER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'SYS_ADMIN', 'CONSULTANT']

interface Screen {
  id: string
  path: string
  permission: string
  h1: string
  /** Sidebar leaf label, when the screen has one. */
  menu?: string
}
/** The W3 screens and the permission their route requires (frontend/src/features/<name>/routes.ts). */
const W3: Screen[] = [
  { id: 'SCR-COST-01', path: '/cost', permission: 'COST_VIEW', h1: '비용 현황', menu: '비용 관리' },
  { id: 'SCR-COST-02', path: '/cost/new', permission: 'COST_CREATE', h1: '비용 등록' },
  { id: 'SCR-HARV-01', path: '/harvest', permission: 'HARVEST_VIEW', h1: '수확 현황 조회', menu: '수확 관리' },
  { id: 'SCR-SALE-02', path: '/sales', permission: 'SALES_VIEW', h1: '판매 목록·확정', menu: '판매 관리' },
  { id: 'SCR-SALE-01', path: '/sales/new', permission: 'SALES_CREATE', h1: '판매 등록' },
  { id: 'SCR-SALE-03', path: '/sales/channels', permission: 'SALES_VIEW', h1: '채널별 순수익 비교' },
  { id: 'SCR-SETTLE-01', path: '/settlements', permission: 'SETTLEMENT_VIEW', h1: '정산 확정', menu: '정산 관리' },
  { id: 'SCR-SETTLE-02', path: '/settlements/payments', permission: 'SETTLEMENT_VIEW', h1: '입금 기록·미수금' },
  { id: 'SCR-PROFIT-01', path: '/profit', permission: 'PROFIT_VIEW', h1: '작형별 손익 상세', menu: '손익 분석' },
  { id: 'SCR-CLOSE-01', path: '/close', permission: 'CLOSE_PERIOD_REOPEN_REQUEST', h1: '월마감·시즌마감', menu: '마감 관리' },
]
const MONEY_MENUS = ['비용 관리', '판매 관리', '정산 관리', '손익 분석']
const APPROVAL_SCREENS = W3.filter((s) => ['SCR-SALE-02', 'SCR-SETTLE-01', 'SCR-SETTLE-02', 'SCR-CLOSE-01'].includes(s.id))
const MONEY_SCREENS = W3.filter((s) => ['SCR-COST-01', 'SCR-COST-02', 'SCR-SALE-02', 'SCR-SALE-01', 'SCR-SALE-03', 'SCR-SETTLE-01', 'SCR-SETTLE-02', 'SCR-PROFIT-01'].includes(s.id))

/** Data requests the app made (everything under /api/v1 except the two calls the fake answers): a blocked screen must make none. */
function watchData(page: Page): string[] {
  const seen: string[] = []
  page.on('request', (r) => {
    const u = new URL(r.url())
    if (u.pathname.startsWith('/api/v1/') && !/\/(auth\/me|nav-menu-items)/.test(u.pathname)) seen.push(`${r.method()} ${u.pathname}`)
  })
  return seen
}
const holds = (role: RoleCode, code: string) => heldCodes(role).has(code)
/**
 * Client-side navigation to `path` (the access token lives in memory, so page.goto would end the session): pushState + popstate makes vue-router
 * run its guards exactly as a typed URL inside the app does.
 */
async function openInApp(page: Page, path: string) {
  await page.evaluate((p) => {
    window.history.pushState({}, '', p)
    window.dispatchEvent(new PopStateEvent('popstate', { state: {} }))
  }, path)
}

// ---- ROLE: FR-AUTH-12 - effective access is the intersection (role x route permission), every role x every W3 screen ---------------------------------
test.describe('ROLE AUTH-12-03: 역할 x W3 화면 전수 (메뉴·직접 URL)', () => {
  for (const role of ROLES) {
    test(`TC-FR-AUTH-12-03-E2E: ${role} — W3 화면 ${W3.length}개의 직접 URL은 권한 교집합대로 열리거나 차단된다`, async ({ page }) => {
      test.slow()
      await installFakeBackend(page, { role })
      await login(page, '/forbidden')
      for (const screen of W3) {
        await openInApp(page, screen.path)
        if (holds(role, screen.permission)) {
          await expect(page.getByRole('heading', { level: 1, name: screen.h1 }), `${role} ${screen.id}`).toBeVisible()
        } else {
          await expect(page, `${role} ${screen.id}`).toHaveURL(/\/forbidden/)
          await expect(page.getByRole('heading', { level: 1, name: screen.h1 })).toHaveCount(0)
        }
      }
    })
    test(`TC-FR-AUTH-12-03-E2E: ${role} — Sidebar에는 권한 있는 W3 메뉴만 있고 권한 없는 메뉴는 숨겨진다(비활성 표시 아님)`, async ({ page }) => {
      await installFakeBackend(page, { role })
      await login(page, '/forbidden')
      await expandAllGroups(page)
      for (const s of W3.filter((x) => x.menu)) {
        await expect(sidebar(page).getByText(s.menu!, { exact: true }), `${role} ${s.menu}`).toHaveCount(holds(role, s.permission) ? 1 : 0)
      }
      expect(await seriousA11yViolations(page)).toEqual([])
    })
  }
})

// ---- ROLE: FR-AUTH-03 - approval actions are separate permissions (sale / settlement / close) ------------------------------------------------------
test.describe('ROLE AUTH-03-03: 승인 화면(판매 확정·정산 확정·마감)은 별도 권한', () => {
  for (const role of ROLES) {
    test(`TC-FR-AUTH-03-03-E2E: ${role} — 승인 화면 ${APPROVAL_SCREENS.length}개는 권한 코드가 있을 때만 열리고, 없으면 메뉴 없음·직접 URL 차단·데이터 요청 0`, async ({ page }) => {
      test.slow()
      await installFakeBackend(page, { role })
      const seen = watchData(page)
      await login(page, '/forbidden')
      const blocked: Screen[] = []
      for (const screen of APPROVAL_SCREENS) {
        await openInApp(page, screen.path)
        if (holds(role, screen.permission)) await expect(page.getByRole('heading', { level: 1, name: screen.h1 }), `${role} ${screen.id}`).toBeVisible()
        else {
          blocked.push(screen)
          await expect(page, `${role} ${screen.id}`).toHaveURL(/\/forbidden/)
          if (screen.menu) {
            await expandAllGroups(page)
            await expect(sidebar(page).getByText(screen.menu, { exact: true })).toHaveCount(0)
          }
        }
      }
      // a blocked approval screen is never fetched; paths shared with an allowed screen are excluded by exact match
      const allowedPaths = new Set(APPROVAL_SCREENS.filter((s) => !blocked.includes(s)).map((s) => s.path))
      for (const s of blocked) {
        if (allowedPaths.has(s.path)) continue
        expect(seen.filter((c) => c.endsWith(s.path)), `${role} ${s.id}`).toEqual([])
      }
    })
  }
  test('TC-FR-AUTH-03-03-E2E: 판매 확정·정산 확정·마감 실행은 서로 다른 권한 코드이고 현장작업자는 어느 것도 갖지 않는다', async () => {
    for (const code of ['SALES_CONFIRM', 'SETTLEMENT_CONFIRM', 'CLOSE_PERIOD_CLOSE']) expect(holds('FIELD_WORKER', code), code).toBe(false)
    expect(holds('FARM_OWNER', 'CLOSE_PERIOD_CLOSE')).toBe(true)
    expect(holds('FARM_MANAGER', 'CLOSE_PERIOD_CLOSE')).toBe(false) // season/month close is the owner's (ADR-0102)
    expect(holds('SALES_MANAGER', 'SALES_CONFIRM')).toBe(true)
    expect(holds('ACCOUNT_MANAGER', 'SETTLEMENT_CONFIRM')).toBe(true)
  })
})

// ---- ROLE: FR-AUTH-04 - FIELD_WORKER never reaches money screens, and nothing is requested ------------------------------------------------------
test.describe('ROLE AUTH-04-03: 현장작업자는 금액 화면에 닿지 않는다', () => {
  for (const role of ROLES) {
    test(`TC-FR-AUTH-04-03-E2E: ${role} — 금액 화면 중 권한 없는 화면은 메뉴 없음·직접 URL 차단·요청 0${role === 'FIELD_WORKER' ? '(전부 차단)' : ''}`, async ({ page }) => {
      test.slow()
      await installFakeBackend(page, { role })
      const seen = watchData(page)
      await login(page, '/forbidden')
      const blocked = MONEY_SCREENS.filter((s) => !holds(role, s.permission))
      if (role === 'FIELD_WORKER') expect(blocked.length).toBe(MONEY_SCREENS.length)
      const allowedPaths = new Set(MONEY_SCREENS.filter((s) => !blocked.includes(s)).map((s) => s.path))
      for (const screen of blocked) {
        await openInApp(page, screen.path)
        await expect(page, `${role} ${screen.id}`).toHaveURL(/\/forbidden/)
      }
      for (const s of blocked) if (!allowedPaths.has(s.path)) expect(seen.filter((c) => c.endsWith(s.path)), `${role} ${s.id}`).toEqual([])
      await expandAllGroups(page)
      for (const m of MONEY_MENUS) {
        const need = W3.find((s) => s.menu === m)!.permission
        await expect(sidebar(page).getByText(m, { exact: true })).toHaveCount(holds(role, need) ? 1 : 0)
      }
      if (role === 'FIELD_WORKER') await expect(page.getByText(/\d{1,3}(,\d{3})+원/)).toHaveCount(0)
    })
  }
})

// ---- ACCEPT: FR-AUTH-04 - FIELD_WORKER: no money widget, no money menu ------------------------------------------------------------------------------
test.describe('ACCEPT AUTH-04-05: 현장작업자 화면에서도 금액이 보이지 않는다', () => {
  test('TC-FR-AUTH-04-05-E2E: FIELD_WORKER 홈 대시보드(작업 현황)에 금액·손익 위젯과 금액 메뉴가 없고, 응답에도 금액 키가 없다', async ({ page }) => {
    const fake = await installFakeProfit(page, { role: 'FIELD_WORKER' })
    await login(page, '/dashboard')
    await expect(page.getByRole('heading', { level: 1, name: '홈 대시보드' })).toBeVisible()
    for (const t of ['총매출', '총비용', '순이익', '수익률', '정산', '미수금', '손익']) await expect(page.locator('main')).not.toContainText(t)
    await expect(page.getByText(/\d{1,3}(,\d{3})+원/)).toHaveCount(0)
    await expandAllGroups(page)
    for (const m of MONEY_MENUS) await expect(sidebar(page).getByText(m, { exact: true })).toHaveCount(0)
    expect(fake.urls.filter((u) => /dashboard\/metrics|profit-summary|approvals\/pending/.test(u))).toEqual([])
    expect(moneyKeysOf(fake.bodies)).toEqual([])
  })
  test('TC-FR-AUTH-04-05-E2E: FIELD_WORKER 모바일 홈(SCR-HOME-M-01)에도 금액이 없고, 손익 화면 직접 URL은 차단되며 금액 요청이 없다', async ({ page }) => {
    await installFakeBackend(page, { role: 'FIELD_WORKER' })
    const seen = watchData(page)
    await login(page, '/m/home')
    await expect(page.getByText(/\d{1,3}(,\d{3})+원/)).toHaveCount(0)
    await openInApp(page, '/profit')
    await expect(page).toHaveURL(/\/forbidden/)
    expect(seen.filter((c) => /profit|cost-|sales-|settlement|payments/.test(c))).toEqual([])
  })
})

// ---- ROLE: FR-AUTH-19 - sale confirmer and settlement confirmer are never the same person --------------------------------------------------------
test.describe('ROLE AUTH-19-03: 분리 승인 — 정산 확정 버튼', () => {
  for (const role of ROLES) {
    const view = holds(role, 'SETTLEMENT_VIEW')
    test(`TC-FR-AUTH-19-03-E2E: ${role} — ${view ? '타인이 확정한 판매는 정산 확정 가능, 본인이 확정한 판매는 비활성+사유' : '정산 화면 접근 차단(메뉴 없음·요청 0)'}`, async ({ page }) => {
      const fake = await installFakeSettle(page, { role })
      fake.listOwn = true
      await login(page, '/settlements')
      if (!view) {
        await expect(page).toHaveURL(/\/forbidden/)
        expect(fake.calls.filter((c) => /settlements|approvals|sales-logs/.test(c))).toEqual([])
        return
      }
      const list = page.getByRole('region', { name: '정산 목록' })
      const detail = page.getByRole('region', { name: '정산 상세' })
      await list.getByRole('button', { name: /정산 확정 대기 - 대구청과/ }).click()
      await expect(detail.getByRole('button', { name: '정산 확정', exact: true })).toBeEnabled()
      await list.getByRole('button', { name: /정산 확정 대기 - 목포공판장/ }).click()
      await expect(detail).toContainText('판매를 확정한 본인은 정산을 확정할 수 없습니다')
      await expect(detail.getByRole('button', { name: '정산 확정', exact: true })).toBeDisabled()
      expect(fake.calls.filter((c) => c.startsWith('POST'))).toEqual([])
    })
  }
})

// ---- SCREEN: flows (the SCREEN rows still name SCR-ACCOUNT-01..03; the flow checked is the W3 cross-cut, see RESULT-WO-327 section 5) ----------------
test.describe('SCREEN: 횡단 권한 화면 흐름', () => {
  test('TC-FR-AUTH-03-02-E2E: 대표 — Sidebar → 승인 화면(판매 확정·정산 확정·마감)으로 이동하며 각 화면이 열린다', async ({ page }) => {
    await installFakeBackend(page, { role: 'FARM_OWNER' })
    await login(page, '/forbidden')
    for (const [menu, h1] of [['판매 관리', '판매 목록·확정'], ['정산 관리', '정산 확정'], ['마감 관리', '월마감·시즌마감']] as const) {
      await expandAllGroups(page)
      await sidebar(page).getByRole('link', { name: menu }).click()
      await expect(page.getByRole('heading', { level: 1, name: h1 })).toBeVisible()
    }
    expect(await seriousA11yViolations(page)).toEqual([])
  })
  test('TC-FR-AUTH-04-02-E2E: 현장작업자 — 로그인하면 역할별 홈(/dashboard)의 금액 없는 작업 현황으로 들어간다', async ({ page }) => {
    const fake = await installFakeProfit(page, { role: 'FIELD_WORKER' })
    await login(page)
    await expect(page).toHaveURL(/\/dashboard$/)
    await expect(page.getByRole('heading', { level: 1, name: '홈 대시보드' })).toBeVisible()
    await expect(page.getByRole('region', { name: '오늘 할 일' })).toBeVisible()
    expect(fake.urls.filter((u) => u.includes('/dashboard/worker'))).toHaveLength(1)
    expect(fake.urls.filter((u) => /dashboard\/metrics|approvals\/pending|profit-summary/.test(u))).toEqual([])
  })
  test('TC-FR-AUTH-12-02-E2E: 농장 관리자 — 로그인 → 역할별 홈 → 권한이 없는 정산 화면 URL은 차단되고 허용된 화면은 열린다', async ({ page }) => {
    await installFakeProfit(page, { role: 'FARM_MANAGER' })
    await login(page)
    await expect(page).toHaveURL(/\/dashboard$/)
    await openInApp(page, '/settlements')
    await expect(page).toHaveURL(/\/forbidden/)
    await openInApp(page, '/cost')
    await expect(page.getByRole('heading', { level: 1, name: '비용 현황' })).toBeVisible()
  })
  test('TC-FR-AUTH-19-02-E2E: 계정 담당 — 정산 확정은 판매를 확정한 본인이 아닌 사용자만, 본인 판매는 선택 시 사유와 함께 비활성', async ({ page }) => {
    const fake = await installFakeSettle(page, { role: 'ACCOUNT_MANAGER' })
    fake.listOwn = true
    await login(page, '/settlements')
    await page.getByRole('region', { name: '정산 목록' }).getByRole('button', { name: /목포공판장/ }).click()
    await expect(page.getByRole('region', { name: '정산 상세' }).getByRole('button', { name: '정산 확정', exact: true })).toBeDisabled()
    await expect(page.getByRole('region', { name: '정산 상세' })).toContainText('본인')
  })
})
