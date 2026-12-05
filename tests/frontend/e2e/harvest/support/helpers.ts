import { expect, type Page } from '@playwright/test'
import { login } from '../../menu/support/helpers'
import { C1, installFakeHarvest, type FakeHarvest, type RoleCode } from './fakeHarvest'

export const LIST = '/harvest'
export const NEW = '/m/harvest/new'
export const TODAY = '2027-10-20'

export const MONEY_KEY = /(price|cost|revenue|paid|profit|amount|rate)/i

/** Fixed "today" (the date field defaults to it), fake backend of the role, mock login, land on `url`. */
export async function enter(page: Page, url: string, role: RoleCode = 'FARM_OWNER', permissions?: string[]): Promise<FakeHarvest> {
  await page.clock.setFixedTime(new Date('2027-10-20T03:00:00+09:00'))
  const fake = await installFakeHarvest(page, { role, permissions })
  await login(page, url)
  return fake
}

export const harvestCalls = (fake: FakeHarvest) => fake.calls.filter((c) => /harvest-logs/.test(c))
export const harvestWrites = (fake: FakeHarvest) => fake.writes.filter((w) => /harvest-logs/.test(w.key))

/** PC list: choose a cycle and read it. */
export async function pickCycle(page: Page, cycle: string) {
  await page.getByLabel('작형', { exact: true }).selectOption(cycle)
  await page.getByRole('button', { name: '조회' }).click()
}

export const roleRegion = (page: Page, name: string) => page.getByRole('region', { name, exact: true })

/** Mobile form: the three required inputs. */
export async function fillRequired(page: Page, raw: string, moisture = '21.5') {
  await page.getByLabel('원물수확량', { exact: true }).fill(raw)
  await page.getByLabel('수분율(%)', { exact: true }).fill(moisture)
}
export async function openStages(page: Page) {
  const t = page.getByRole('button', { name: '단계별 수량' })
  if ((await t.getAttribute('aria-expanded')) !== 'true') await t.click()
}
export async function formReady(page: Page) {
  await expect(page.getByRole('heading', { level: 1, name: '수확 기록 입력' })).toBeVisible()
  await expect(page.getByLabel('작형', { exact: true }).locator(`option[value="${C1}"]`)).toBeAttached()
}
