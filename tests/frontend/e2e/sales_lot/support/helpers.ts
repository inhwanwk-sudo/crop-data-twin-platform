// Shared helpers of the WO-426 mock-mode specs (login through the in-repo mock auth adapter; the role comes from the installed fake backend).
import { expect, type Locator, type Page } from '@playwright/test'
import { login } from '../../menu/support/helpers'
import { installFakeSalesLot, LOTC, type FakeLot, type FakeLotOptions } from './fakeSalesLot'

export type { FakeLot }
export const NEW = '/sales/new'
export const LIST = '/sales'
export const region = (page: Page, name: string) => page.getByRole('region', { name, exact: true })
export const lotRegion = (page: Page) => region(page, '로트 배분 판매')
export const legacyRegion = (page: Page) => region(page, '로트 배분 판매 (MVP-Extended 기능)')
export const detail = (page: Page) => region(page, '판매 상세')
export const registerForm = (page: Page) => page.getByRole('form', { name: '판매 등록' })
export const submitButton = (page: Page) => registerForm(page).getByRole('button', { name: '판매 등록' })

export async function enterLot(page: Page, role: FakeLotOptions['role'], opts: Partial<FakeLotOptions> & { url?: string } = {}): Promise<FakeLot> {
  const { url, ...rest } = opts
  const fake = await installFakeSalesLot(page, { role, ...rest })
  await login(page, url ?? LIST)
  return fake
}
/** Register page of a lot cycle with the lot area ready. */
export async function openRegister(page: Page, role: FakeLotOptions['role'] = 'FARM_OWNER', opts: Partial<FakeLotOptions> = {}): Promise<FakeLot> {
  const fake = await enterLot(page, role, { ...opts, url: NEW })
  await registerForm(page).getByLabel('작형', { exact: true }).selectOption(LOTC)
  await expect(lotRegion(page)).toBeVisible()
  return fake
}
export async function fillSale(page: Page, v: { buyer?: string; channel?: string; qty?: string; price?: string }) {
  const f = registerForm(page)
  if (v.buyer !== undefined) await f.getByLabel('구매처', { exact: true }).fill(v.buyer)
  if (v.channel) await f.getByLabel('판매채널', { exact: true }).selectOption(v.channel)
  if (v.qty !== undefined) await f.getByLabel('판매수량', { exact: true }).fill(v.qty)
  if (v.price !== undefined) await f.getByLabel('단가(원)', { exact: true }).fill(v.price)
}
/** Row i (1-based) of the lot input table: choose the lot and type the quantity. */
export async function setRow(area: Locator, i: number, lotId: string | null, qty: string | null) {
  if (lotId !== null) await area.getByLabel(`배분 로트 ${i}`, { exact: true }).selectOption(lotId)
  if (qty !== null) await area.getByLabel(`배분 수량 ${i}`, { exact: true }).fill(qty)
}
export const posts = (fake: FakeLot, path = '/sales-logs') => fake.calls.filter((c) => c === `POST ${path}`)
