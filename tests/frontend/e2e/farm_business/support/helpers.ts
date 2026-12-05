import { expect, type Locator, type Page } from '@playwright/test'
import { login, openSidebar, sidebar } from '../../menu/support/helpers'

export const ACCOUNTS_URL = '/account/farm-businesses'
export const NEW_URL = '/account/farm-businesses/new'
export const ALL_ROLES = ['FARM_OWNER', 'SYS_ADMIN', 'FARM_MANAGER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'CONSULTANT', 'FIELD_WORKER'] as const
/** Roles that open SCR-ACCOUNT-01: ACCOUNT_MANAGE (FARM_OWNER, ACCOUNT_MANAGER) or the SYS_ADMIN global view (role gate). */
export const OPEN_ROLES = ['FARM_OWNER', 'ACCOUNT_MANAGER', 'SYS_ADMIN'] as const
export const FARM_1_NAME = '무안 영농조합 1농장'

export const listRegion = (page: Page): Locator => page.getByRole('region', { name: '영농경영계정 목록' })
export const detail = (page: Page): Locator => page.getByRole('region', { name: '영농경영계정 상세' })
export const rowOf = (page: Page, name: string): Locator => listRegion(page).getByRole('row').filter({ hasText: name })

export async function openAccounts(page: Page, url = ACCOUNTS_URL) {
  await login(page, url)
}

export async function expectScreen(page: Page) {
  await expect(page).toHaveURL(new RegExp(`${ACCOUNTS_URL}$`))
  await expect(page.getByRole('heading', { level: 1, name: '영농경영계정 관리' })).toBeVisible()
}

export async function selectFarm(page: Page, name = FARM_1_NAME) {
  await rowOf(page, name).getByRole('button', { name }).click()
  await expect(detail(page).getByRole('heading', { level: 2, name })).toBeVisible()
}

export async function openTab(page: Page, name: string) {
  await detail(page).getByRole('tab', { name }).click()
  await expect(detail(page).getByRole('tab', { name })).toHaveAttribute('aria-selected', 'true')
}

/** Sidebar leaf of the group row SCR-ACCOUNT (계정/권한 관리). */
export async function sidebarHasAccounts(page: Page): Promise<boolean> {
  await openSidebar(page)
  const group = sidebar(page).getByRole('button', { name: '기준정보관리' })
  if ((await group.getAttribute('aria-expanded')) === 'false') await group.click()
  return (await sidebar(page).getByRole('link', { name: '계정/권한 관리' }).count()) > 0
}

/** Requests that would carry price/payment/profit data: never made by these screens. */
export function spyMoney(page: Page): string[] {
  const hits: string[] = []
  page.on('request', (r) => {
    if (/\/api\/v1\/(sales|settlements|profit|payments|cost)/.test(r.url())) hits.push(r.url())
  })
  return hits
}
