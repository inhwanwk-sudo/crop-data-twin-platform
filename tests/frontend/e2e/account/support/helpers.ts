import { expect, type Page } from '@playwright/test'
import { openSidebar, sidebar } from '../../menu/support/helpers'
import type { RoleCode } from '../../menu/support/fakeBackend'

export const ALL_ROLES: RoleCode[] = ['FARM_OWNER', 'FARM_MANAGER', 'FIELD_WORKER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'CONSULTANT', 'SYS_ADMIN']

export const SIGNUP = '/signup'
export const PASSWORD_CHANGE = '/password-change'
export const USERS = '/admin/users'
export const ROLES = '/authority/roles'
export const OTP_PROVIDERS = '/admin/otp-providers'

/** Mock-mode login with any of the in-repo mock users (farmer01/password1, temp01/temppass1). */
export async function loginAs(page: Page, userId: string, password: string, redirect?: string) {
  await page.goto(redirect ? `/login?redirect=${encodeURIComponent(redirect)}` : '/login')
  await page.getByLabel('사용자 ID').fill(userId)
  await page.getByLabel('비밀번호', { exact: true }).fill(password)
  await page.getByRole('button', { name: '로그인' }).click()
}

/** Opens a Sidebar entry by group and leaf name (groups start collapsed, ADR-0151). */
export async function goViaSidebar(page: Page, group: string, leaf: string) {
  await openSidebar(page)
  const g = sidebar(page).getByRole('button', { name: group })
  if ((await g.getAttribute('aria-expanded')) !== 'true') await g.click()
  await sidebar(page).getByRole('link', { name: leaf, exact: true }).click()
}

/** True when the Sidebar has a leaf (link or disabled entry) with this name, after expanding every group. */
export async function sidebarHasLeaf(page: Page, leaf: string): Promise<boolean> {
  await openSidebar(page)
  const toggles = sidebar(page).locator('button[aria-expanded]')
  for (let i = 0; i < (await toggles.count()); i++) {
    const t = toggles.nth(i)
    if ((await t.getAttribute('aria-expanded')) === 'false') await t.click()
  }
  return (await sidebar(page).getByText(leaf, { exact: true }).count()) > 0
}

export async function expectForbidden(page: Page) {
  await expect(page).toHaveURL(/\/forbidden/)
  await expect(page.getByRole('heading', { level: 1, name: '접근 권한이 없습니다' })).toBeVisible()
}
