import { expect, type Page } from '@playwright/test'
import { login } from '../../menu/support/helpers'
import { C1, installFakePest, type FakePest, type RoleCode } from './fakePest'

export const LIST = '/pest'
export const REVIEW = '/pest/ai-reviews'
export const NEW = '/m/pest/new'
export const TODAY = '2027-10-20'

export const MONEY_KEY = /(price|cost|revenue|paid|profit|amount|rate)/i
export const REFERENCE_BANNER = '참고용 — 확정 진단·처방이 아닙니다'

/** Fixed "today" (the date field defaults to it), fake backend of the role, mock login, land on `url`. */
export async function enter(page: Page, url: string, role: RoleCode = 'FARM_OWNER', permissions?: string[]): Promise<FakePest> {
  await page.clock.setFixedTime(new Date('2027-10-20T03:00:00+09:00'))
  const fake = await installFakePest(page, { role, permissions })
  await login(page, url)
  return fake
}

export const pestWrites = (fake: FakePest) => fake.writes.filter((w) => /pest-logs|ai-responses/.test(w.key))
export const roleRegion = (page: Page, name: string) => page.getByRole('region', { name, exact: true })

/** PC list: the account-wide list is loaded on entry; choose a cycle and read again. */
export async function pickCycle(page: Page, cycle: string) {
  await page.getByLabel('작형', { exact: true }).selectOption(cycle)
  await page.getByRole('button', { name: '조회' }).click()
}
export async function listReady(page: Page) {
  await expect(page.getByRole('heading', { level: 1, name: '병해충 발생 현황' })).toBeVisible()
  await expect(roleRegion(page, '병해충 발생 기록')).toBeVisible()
}
export async function openRow(page: Page, date: string, nth = 0) {
  await roleRegion(page, '병해충 발생 기록').getByRole('button', { name: date, exact: true }).nth(nth).click()
}

/** Mobile form: wait until the cycle and the pest options are loaded. */
export async function formReady(page: Page) {
  await expect(page.getByRole('heading', { level: 1, name: '병해충 발생 입력' })).toBeVisible()
  await expect(page.getByLabel('작형', { exact: true }).locator(`option[value="${C1}"]`)).toBeAttached()
  await expect(page.getByLabel('병해충', { exact: true }).locator('option', { hasText: '도열병' })).toBeAttached()
}
export async function fillMobile(page: Page, opts: { pest?: string; severity?: '낮음' | '보통' | '높음'; area?: string; action?: string } = {}) {
  await page.getByLabel('병해충', { exact: true }).selectOption({ label: opts.pest ?? '도열병' })
  await page.getByRole('radio', { name: opts.severity ?? '보통' }).check({ force: true })
  if (opts.area) await page.getByLabel('피해면적(㎡)').fill(opts.area)
  if (opts.action) await page.getByLabel('조치내용').fill(opts.action)
}
declare const Buffer: { from(data: string, encoding: string): never }
export const png = { name: 'leaf.png', mimeType: 'image/png', buffer: Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64') }
