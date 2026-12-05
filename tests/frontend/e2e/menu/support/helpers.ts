import { expect, type Locator, type Page } from '@playwright/test'

export const MENU_URL = '/settings/menu'
/**
 * A shell page every role may open. After login the app lands on '/', the WO-008 placeholder that is not wrapped in
 * the shell yet (shared-file change request in RESULT-WO-010), so specs log in through a redirect to a shell page.
 */
export const SHELL_LANDING = '/forbidden'

/** Mock-mode login (farmer01 is the in-repo mock sample user). The role comes from the installed fake backend. */
export async function login(page: Page, redirect?: string) {
  await page.goto(redirect ? `/login?redirect=${encodeURIComponent(redirect)}` : '/login')
  await page.getByLabel('사용자 ID').fill('farmer01')
  await page.getByLabel('비밀번호', { exact: true }).fill('password1')
  await page.getByRole('button', { name: '로그인' }).click()
  await expect(page).not.toHaveURL(/\/login/)
}

export function sidebar(page: Page): Locator {
  return page.getByRole('navigation', { name: '주 메뉴' })
}

/** On narrow viewports the Sidebar is a drawer behind the header button. */
export async function openSidebar(page: Page) {
  const toggle = page.getByRole('button', { name: '메뉴 열기' })
  if (await toggle.isVisible()) {
    if ((await toggle.getAttribute('aria-expanded')) !== 'true') await toggle.click()
  }
  await expect(sidebar(page)).toBeVisible()
}

/** Expands every collapsed group (ADR-0151: groups start collapsed). */
export async function expandAllGroups(page: Page) {
  await openSidebar(page)
  const toggles = sidebar(page).locator('button[aria-expanded]')
  const n = await toggles.count()
  for (let i = 0; i < n; i++) {
    const t = toggles.nth(i)
    if ((await t.getAttribute('aria-expanded')) === 'false') await t.click()
  }
}

/** Every leaf entry in the Sidebar (link or not-yet-built disabled entry), after expandAllGroups. */
export function sidebarLeaves(page: Page): Locator {
  return sidebar(page).locator('li.nav-leaf')
}
