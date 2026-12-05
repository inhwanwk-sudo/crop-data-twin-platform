// @trace FR-AUTH-13 FR-AUTH-04 FR-MENU-01 FR-AUTH-16
// WO-111b (ADR-0171 #3, ADR-0163): the shell lets a platform SYS_ADMIN WITHOUT any farm membership use the global screens (its
// /auth/me.global_permissions is not empty) instead of stopping at the "no affiliation" notice; farm-bound screens still need an active
// farm; ordinary roles (global_permissions []) are unchanged; a failed /auth/me grants nothing. MOCK MODE: /auth/me and the nav menu are
// faked at the network boundary (menu/support/fakeBackend.ts + meContract.ts). No TC- prefix: supporting evidence, claims no defined case.
// Every test runs on desktop 1280x800 and mobile 390x844 with axe serious/critical = 0.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../support/a11y'
import { installFakeBackend } from './menu/support/fakeBackend'
import { expandAllGroups, login, openSidebar, sidebar } from './menu/support/helpers'

const NO_FARM_NOTICE = '소속된 농가가 없습니다'
const NEEDS_FARM = '농가를 선택해야 하는 화면입니다'

async function a11y(page: Page) {
  expect(await seriousA11yViolations(page)).toEqual([])
}

test.describe('shell: global access of the platform SYS_ADMIN (ADR-0171)', () => {
  test('SYS_ADMIN without a farm: home is inside the shell with the Sidebar and an explanation, not the no-affiliation notice', async ({ page }) => {
    const fake = await installFakeBackend(page, { role: 'SYS_ADMIN', memberships: [] })
    await login(page)
    await expect(page).toHaveURL(/\/$/)
    await openSidebar(page)
    await expect(page.getByRole('heading', { level: 1, name: '로그인되었습니다' })).toBeVisible()
    await expect(page.getByText('시스템 관리자(소속 농가 없음)로 로그인했습니다')).toBeVisible()
    await expect(page.getByText(NO_FARM_NOTICE)).toHaveCount(0)
    await expect(page.getByRole('banner')).toContainText('김농부')
    await expect(page.getByRole('banner').getByText('무안 영농조합 1농장')).toHaveCount(0) // no farm to show or switch
    expect(fake.calls.filter((c) => c === 'GET /auth/me')).toHaveLength(1)
    await a11y(page)
  })

  test('SYS_ADMIN without a farm: the Sidebar lists exactly the screens of the global codes (no farm-bound entry)', async ({ page }) => {
    await installFakeBackend(page, { role: 'SYS_ADMIN', memberships: [] })
    await login(page)
    await expandAllGroups(page)
    const nav = sidebar(page)
    await expect(nav.getByRole('link', { name: '메뉴 관리' })).toHaveCount(1) // NAV_MENU_MANAGE is global
    await expect(nav.getByRole('link', { name: '계정/권한 관리' })).toHaveCount(0) // ACCOUNT_MANAGE is farm-bound (not in global_permissions)
    await expect(nav.getByRole('link', { name: '필지 관리' })).toHaveCount(0)
    await a11y(page)
  })

  for (const [path, label] of [
    ['/settings/menu', 'SCR-MENU-01'],
    ['/admin/otp-providers', 'SCR-MASTER-05'],
    ['/master/codes', 'SCR-MASTER-01'],
    ['/master/data-sources', 'SCR-MASTER-04'],
    ['/authority/roles', 'SCR-AUTHROLE-01'],
    ['/admin/users', 'SCR-ACCOUNT-06'],
  ] as const) {
    test(`SYS_ADMIN without a farm may open the global screen ${label} (${path}) by URL`, async ({ page }) => {
      await installFakeBackend(page, { role: 'SYS_ADMIN', memberships: [] })
      await login(page, path)
      await expect(page).toHaveURL(new RegExp(`${path}$`))
      await expect(page.getByRole('heading', { level: 1, name: '접근 권한이 없습니다' })).toHaveCount(0)
      await expect(page.getByRole('heading', { level: 1, name: NEEDS_FARM })).toHaveCount(0)
      await expect(page.getByText(NO_FARM_NOTICE)).toHaveCount(0)
    })
  }

  test('SYS_ADMIN without a farm is refused on farm-bound screens with the "needs a farm" explanation (ADR-0163)', async ({ page }) => {
    await installFakeBackend(page, { role: 'SYS_ADMIN', memberships: [] })
    for (const path of ['/fields', '/account/invitations']) {
      await login(page, path)
      await expect(page).toHaveURL(/\/forbidden/)
      await expect(page.getByRole('heading', { level: 1, name: NEEDS_FARM })).toBeVisible()
      await page.goto('/login') // mock-mode tokens live in memory: the next round starts from a fresh login
    }
    await a11y(page)
  })

  test('SYS_ADMIN WITH a farm membership: the farm is shown and farm codes + global codes both apply', async ({ page }) => {
    await installFakeBackend(page, { role: 'SYS_ADMIN' })
    await login(page)
    await expect(page.getByRole('banner')).toContainText('무안 영농조합 1농장')
    await expect(page.getByText('시스템 관리자(소속 농가 없음)')).toHaveCount(0)
    await expandAllGroups(page)
    await expect(sidebar(page).getByRole('link', { name: '메뉴 관리' })).toHaveCount(1)
    await a11y(page)
  })

  test('ordinary role without any farm keeps the no-affiliation notice (global_permissions is empty)', async ({ page }) => {
    await installFakeBackend(page, { role: 'FARM_OWNER', memberships: [] })
    await login(page)
    await expect(page.getByRole('heading', { level: 1, name: NO_FARM_NOTICE })).toBeVisible()
    await expect(sidebar(page)).toHaveCount(0)
    await a11y(page)
  })

  test('ordinary role with a farm is refused on a global-only screen (OTP provider admin is SYS_ADMIN only)', async ({ page }) => {
    await installFakeBackend(page, { role: 'FARM_OWNER' })
    await login(page, '/admin/otp-providers')
    await expect(page).toHaveURL(/\/forbidden/)
    await expect(page.getByRole('heading', { level: 1, name: '접근 권한이 없습니다' })).toBeVisible()
  })

  test('/auth/me fails: SYS_ADMIN gets no global access either (fail-closed, retry offered)', async ({ page }) => {
    const fake = await installFakeBackend(page, { role: 'SYS_ADMIN', memberships: [], meFails: 500 })
    await login(page, '/settings/menu')
    await expect(page).toHaveURL(/\/forbidden/)
    await expect(page.getByRole('heading', { level: 1, name: '권한 정보를 확인하지 못했습니다' })).toBeVisible()
    await expect(page.getByText(NO_FARM_NOTICE)).toHaveCount(0) // an error is not "no affiliation"
    fake.meFails = null
    await page.getByRole('button', { name: '다시 시도' }).first().click()
    await expect(page).toHaveURL(/\/settings\/menu$/)
    await expect(page.getByRole('heading', { level: 1, name: '메뉴 관리' })).toBeVisible()
    await a11y(page)
  })
})
