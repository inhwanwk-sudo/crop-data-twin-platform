// Shared steps of the SCR-COST-01/02 mock-mode specs (WO-321). Accessible names here are the contract between the specs and the pages.
import { expect, type Locator, type Page } from '@playwright/test'
import { login } from '../../menu/support/helpers'
import { installFakeCost, type FakeCost, type FakeCostOptions, type RoleCode } from './fakeCost'

export type { FakeCost, RoleCode }
export const URL_COST = '/cost'
export const URL_NEW = '/cost/new'

export const region = (page: Page, name: string): Locator => page.getByRole('region', { name })
export const totals = (page: Page) => region(page, '비용 합계')
export const byCategory = (page: Page) => region(page, '비용 항목별 합계')
export const subsidies = (page: Page) => region(page, '보조금(별도 표시)')
export const listRegion = (page: Page) => region(page, '비용 목록')
export const detail = (page: Page) => region(page, '비용 상세')
export const rowOf = (page: Page, name: string | RegExp): Locator => listRegion(page).getByRole('row', { name })
export const tab = (page: Page, name: string): Locator => page.getByRole('tab', { name })

/** Installs the fake, logs in (mock auth) and lands on `url` (default: the cost screen). */
export async function enter(page: Page, role: RoleCode, opts: Partial<FakeCostOptions> & { url?: string } = {}): Promise<FakeCost> {
  const { url, ...rest } = opts
  const fake = await installFakeCost(page, { role, ...rest })
  await login(page, url ?? URL_COST)
  return fake
}

export async function pickCycle(page: Page, cycle: string, button = '조회') {
  await page.getByLabel('작형', { exact: true }).first().selectOption(cycle)
  await page.getByRole('button', { name: button, exact: true }).click()
}

/** Requests of this feature that reached the (fake) API. */
export const costCalls = (fake: FakeCost) => fake.calls.filter((c) => /cost-logs|cost-summary/.test(c))

/** Fills the money field of a form the way a user types it. */
export async function fillAmount(scope: Locator | Page, label: string | RegExp, value: string) {
  await scope.getByLabel(label).fill(value)
}
