// @trace FR-AUTH-13 FR-AUTH-04 FR-MENU-01
// WO-010b: the shell learns the user, farms and permissions from GET /auth/me (ADR-0162). MOCK MODE: /auth/me and
// nav-menu are faked at the network boundary (menu/support/fakeBackend.ts, permission sets = DDL 18 seed). Login uses the
// in-repo mock auth adapter. No TC-ID is claimed: TC-FR-AUTH-13-07/08 are bound to SCR-ACCOUNT-* screens that are not
// built yet; these tests are supporting evidence for the shell (names carry no TC- prefix on purpose).
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../support/a11y'
import { installFakeBackend, seedItems, type FakeItem, type RoleCode } from './menu/support/fakeBackend'
import { SEED_PERMISSIONS } from './menu/support/seedPermissions'
import { MENU_URL, expandAllGroups, login, openSidebar, sidebar } from './menu/support/helpers'

const ROLES: RoleCode[] = ['FARM_OWNER', 'SYS_ADMIN', 'FARM_MANAGER', 'FIELD_WORKER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'CONSULTANT']

/** Seed tree + one extra sub-menu per probe permission, so visibility is checked for permissions other than NAV_MENU_MANAGE. */
const PROBES: Array<[string, string]> = [
  ['필지 배정 전용', 'FIELD_ASSIGN'],
  ['코드 조회 전용', 'CODE_MASTER_VIEW'],
  ['계정 생성 전용', 'ACCOUNT_CREATE'],
]
function itemsWithProbes(): FakeItem[] {
  const items = seedItems()
  const group = items.find((i) => i.menu_key === '기준정보관리')!
  PROBES.forEach(([name, code], n) =>
    items.push({
      ...group,
      nav_menu_id: `00000000-0000-4000-8000-00000000b0${n}`,
      parent_id: group.nav_menu_id,
      menu_key: name,
      icon: null,
      screen_prefix: `SCR-PROBE${n}`,
      sort_order: 90 + n,
      permission_code: code,
    }),
  )
  return items
}

async function goHome(page: Page) {
  await login(page) // no redirect: the landing page itself must be inside the shell
  // '/' lands a role with a dashboard permission on the role-specific home (WO-327, STATE memo 99); both are shell pages
  await expect(page).toHaveURL(/\/(dashboard)?$/)
}

test.describe('shell: current user from GET /auth/me', () => {
  test('after login the home page is inside the shell (Sidebar, header, farm and user) and /auth/me is read once, no probe', async ({ page }) => {
    const fake = await installFakeBackend(page, { role: 'FARM_OWNER' })
    await goHome(page)
    await openSidebar(page)
    await expect(page).toHaveURL(/\/dashboard$/) // FARM_OWNER lands on the role-specific home (the placeholder keeps its heading for users without one)
    await expect(page.getByRole('heading', { level: 1, name: '홈 대시보드' })).toBeVisible()
    await expect(page.locator('main')).toHaveCount(1)
    await expect(page.getByRole('banner')).toContainText('무안 영농조합 1농장')
    await expect(page.getByRole('banner')).toContainText('김농부')
    await expect(page.getByRole('banner').getByRole('button', { name: '로그아웃' })).toBeVisible()
    expect(fake.calls.filter((c) => c === 'GET /auth/me')).toHaveLength(1)
    expect(fake.calls.some((c) => c.includes('role-permissions'))).toBe(false)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('logout from the shell header ends the session and returns to the login screen', async ({ page }) => {
    test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
    await installFakeBackend(page, { role: 'FARM_OWNER' })
    await goHome(page)
    await page.getByRole('banner').getByRole('button', { name: '로그아웃' }).click()
    await expect(page).toHaveURL(/\/login/)
    await page.goto('/')
    await expect(page).toHaveURL(/\/login/)
  })

  for (const role of ROLES) {
    test(`${role}: Sidebar shows exactly what the server-computed permission list allows`, async ({ page }) => {
      const perms = new Set(SEED_PERMISSIONS[role])
      await installFakeBackend(page, { role, items: itemsWithProbes() })
      await goHome(page)
      await expandAllGroups(page)
      const nav = sidebar(page)
      for (const [name, code] of PROBES) {
        await expect(nav.getByText(name)).toHaveCount(perms.has(code) ? 1 : 0)
      }
      await expect(nav.getByRole('link', { name: '메뉴 관리' })).toHaveCount(perms.has('NAV_MENU_MANAGE') ? 1 : 0)
      await expect(nav.getByRole('button', { name: '설정' })).toHaveCount(perms.has('NAV_MENU_MANAGE') ? 1 : 0)
      // The home entry now links to the real route (no hard-wired fallback).
      await expect(nav.getByRole('link', { name: '홈', exact: true })).toHaveAttribute('href', '/')
    })
  }

  test('CONSULTANT follows the server list: no ACCOUNT_CREATE although the seed grants it (PD-26.1)', async ({ page }) => {
    await installFakeBackend(page, { role: 'CONSULTANT', items: itemsWithProbes() })
    await goHome(page)
    await expandAllGroups(page)
    await expect(sidebar(page).getByText('계정 생성 전용')).toHaveCount(0)
    await expect(sidebar(page).getByText('코드 조회 전용')).toHaveCount(1) // CODE_MASTER_VIEW is a VIEW permission
  })

  test('FIELD_WORKER: no price/payment/profit text and no sales, settlement or profit request from the shell', async ({ page }) => {
    await installFakeBackend(page, { role: 'FIELD_WORKER' })
    const priced: string[] = []
    page.on('request', (r) => {
      if (/\/api\/v1\/(sales|settlements|profit|payments)/.test(r.url())) priced.push(r.url())
    })
    await goHome(page)
    await expandAllGroups(page)
    expect(priced).toEqual([])
    expect(await page.locator('body').innerText()).not.toMatch(/판매\s*단가|입금액|순이익|수익률/)
  })

  test('several farms: the first is active, the selector switches the farm and the permissions follow', async ({ page }, info) => {
    await installFakeBackend(page, {
      role: 'FARM_OWNER',
      memberships: [
        { farm_business_id: 'farm-1', farm_name: '가 농장', role_code: 'FARM_OWNER' },
        { farm_business_id: 'farm-2', farm_name: '나 농장', role_code: 'FIELD_WORKER' },
      ],
    })
    await goHome(page)
    const select = page.getByLabel('농가 선택')
    await expect(select).toBeVisible()
    await expect(select).toHaveValue('farm-1')
    await openSidebar(page)
    await expect(sidebar(page).getByRole('button', { name: '설정' })).toHaveCount(1) // FARM_OWNER in farm-1
    await select.selectOption('farm-2')
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    await expect(page.getByText('나 농장', { exact: true }).first()).toBeAttached()
    await openSidebar(page)
    await expect(sidebar(page).getByRole('button', { name: '설정' })).toHaveCount(0) // FIELD_WORKER in farm-2
    await select.selectOption('farm-1')
    await openSidebar(page)
    await expect(sidebar(page).getByRole('button', { name: '설정' })).toHaveCount(1)
    expect(await seriousA11yViolations(page)).toEqual([])
    expect(info.project.name).toBeTruthy()
  })

  test('direct URL is judged against the active (first) farm: FIELD_WORKER there is blocked although the user owns another farm', async ({ page }) => {
    await installFakeBackend(page, {
      role: 'FIELD_WORKER',
      memberships: [
        { farm_business_id: 'farm-1', farm_name: '가 농장', role_code: 'FIELD_WORKER' },
        { farm_business_id: 'farm-2', farm_name: '나 농장', role_code: 'FARM_OWNER' },
      ],
    })
    await login(page, MENU_URL)
    await expect(page).toHaveURL(/\/forbidden/)
    await expect(page.getByRole('heading', { level: 1, name: '접근 권한이 없습니다' })).toBeVisible()
  })

  test('no affiliation: an explanation instead of screens, no Sidebar, direct URL shows no screen, logout still works', async ({ page }) => {
    const fake = await installFakeBackend(page, { role: 'FARM_OWNER', memberships: [] })
    await login(page, MENU_URL)
    await expect(page.getByRole('heading', { level: 1, name: '소속된 농가가 없습니다' })).toBeVisible()
    await expect(page.getByRole('navigation', { name: '주 메뉴' })).toHaveCount(0)
    await expect(page.getByRole('heading', { name: '메뉴 관리' })).toHaveCount(0)
    expect(fake.calls.filter((c) => c.startsWith('POST') || c.startsWith('PATCH'))).toEqual([])
    expect(await seriousA11yViolations(page)).toEqual([])
    await page.getByRole('banner').getByRole('button', { name: '로그아웃' }).click()
    await expect(page).toHaveURL(/\/login/)
  })

  test('/auth/me network failure: fail-closed (no permission-gated entries), a visible error with retry, retry recovers', async ({ page }) => {
    const fake = await installFakeBackend(page, { role: 'FARM_OWNER', meFails: 'network' })
    await goHome(page)
    const alert = page.getByRole('alert').filter({ hasText: '권한 정보를 불러오지 못했습니다' })
    await expect(alert).toBeVisible()
    await expandAllGroups(page)
    await expect(sidebar(page).getByRole('button', { name: '설정' })).toHaveCount(0)
    expect(await seriousA11yViolations(page)).toEqual([])

    const close = page.getByRole('button', { name: '메뉴 닫기' }) // phone: the drawer covers the banner
    if (await close.isVisible()) await close.click()
    fake.meFails = null
    await alert.getByRole('button', { name: '다시 시도' }).click()
    await expect(alert).toHaveCount(0)
    await expandAllGroups(page)
    await expect(sidebar(page).getByRole('button', { name: '설정' })).toHaveCount(1)
  })

  test('/auth/me 500 on a direct URL: the guard fails closed to a "could not check permissions" page with retry (not "no affiliation")', async ({ page }) => {
    const fake = await installFakeBackend(page, { role: 'FARM_OWNER', meFails: 500 })
    await login(page, MENU_URL)
    await expect(page).toHaveURL(/\/forbidden/)
    await expect(page.getByRole('heading', { level: 1, name: '권한 정보를 확인하지 못했습니다' })).toBeVisible()
    await expect(page.getByRole('heading', { name: '소속된 농가가 없습니다' })).toHaveCount(0)
    fake.meFails = null
    await page.getByRole('main').getByRole('button', { name: '다시 시도' }).click()
    await expect(page).toHaveURL(/\/settings\/menu$/)
    await expect(page.getByRole('heading', { level: 1, name: '메뉴 관리' })).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('a new login never shows the previous user permissions', async ({ page }) => {
    await installFakeBackend(page, { role: 'FARM_OWNER' })
    await goHome(page)
    await openSidebar(page)
    await expect(sidebar(page).getByRole('button', { name: '설정' })).toHaveCount(1)
    await page.getByRole('banner').getByRole('button', { name: '로그아웃' }).click()
    await expect(page).toHaveURL(/\/login/)
    await page.unrouteAll({ behavior: 'ignoreErrors' })
    await installFakeBackend(page, { role: 'FIELD_WORKER' })
    await login(page)
    await expandAllGroups(page)
    await expect(sidebar(page).getByRole('button', { name: '설정' })).toHaveCount(0)
  })
})
