import { expect, type Page } from '@playwright/test'
import { login } from '../../menu/support/helpers'
import { C1, installFakeGrowth, type FakeGrowth, type RoleCode } from './fakeGrowth'

export const LIST = '/growth'
export const SUMMARY = '/growth/summary'
export const NEW = '/m/growth/new'
export const TODAY = '2027-10-20'

export const MONEY_KEY = /(price|cost|revenue|paid|profit|amount|loss)/i

/** Fixed "today" (the date field defaults to it), fake backend of the role, mock login, land on `url`. */
export async function enter(page: Page, url: string, role: RoleCode = 'FARM_OWNER', permissions?: string[]): Promise<FakeGrowth> {
  await page.clock.setFixedTime(new Date('2027-10-20T03:00:00+09:00'))
  const fake = await installFakeGrowth(page, { role, permissions })
  await login(page, url)
  return fake
}

export const growthWrites = (fake: FakeGrowth) => fake.writes.filter((w) => /growth-observations/.test(w.key))
export const region = (page: Page, name: string) => page.getByRole('region', { name, exact: true })

export async function pickCycle(page: Page, cycle: string) {
  await page.getByLabel('작형', { exact: true }).selectOption(cycle)
  await page.getByRole('button', { name: '조회' }).click()
}
export async function listReady(page: Page) {
  await expect(page.getByRole('heading', { level: 1, name: '생육조사 현황' })).toBeVisible()
  await expect(region(page, '생육조사 기록')).toBeVisible()
}
export async function openRow(page: Page, date: string, nth = 0) {
  await region(page, '생육조사 기록').getByRole('button', { name: date, exact: true }).nth(nth).click()
}

/** Mobile form: wait until the cycle and the stage options are loaded. */
export async function formReady(page: Page) {
  await expect(page.getByRole('heading', { level: 1, name: '생육조사 입력' })).toBeVisible()
  await expect(page.getByLabel('작형', { exact: true }).locator(`option[value="${C1}"]`)).toBeAttached()
  await expect(page.getByLabel('생육단계', { exact: true }).locator('option', { hasText: '출수기' })).toBeAttached()
}
export interface MobileValues {
  stage?: string
  height?: string
  tillers?: string
  leaf?: string
  headingDate?: string
  headingRate?: string
  ripening?: string
  lodging?: '예' | '아니오'
  method?: string
}
export async function fillGrowth(page: Page, v: MobileValues = {}) {
  if (v.stage) await page.getByLabel('생육단계', { exact: true }).selectOption({ label: v.stage })
  if (v.height !== undefined) await page.getByLabel('초장(cm)').fill(v.height)
  if (v.tillers !== undefined) await page.getByLabel('분얼수').fill(v.tillers)
  if (v.leaf !== undefined) await page.getByLabel('엽색').fill(v.leaf)
  if (v.headingDate !== undefined) await page.getByLabel('출수일').fill(v.headingDate)
  if (v.headingRate !== undefined) await page.getByLabel('출수율(%)').fill(v.headingRate)
  if (v.ripening) await page.getByLabel('등숙상태').selectOption({ label: v.ripening })
  if (v.lodging) await page.getByRole('radio', { name: v.lodging }).check({ force: true })
  if (v.method !== undefined) await page.getByLabel('측정 방법').fill(v.method)
}
declare const Buffer: { from(data: string, encoding: string): never }
export const png = { name: 'leaf.png', mimeType: 'image/png', buffer: Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64') }
