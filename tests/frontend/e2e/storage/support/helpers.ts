import { expect, type Page } from '@playwright/test'
import { login } from '../../menu/support/helpers'
import { C1, installFakeStorage, LOT_A, PNG, type FakeStorage, type RoleCode } from './fakeStorage'

export const LIST = '/storage'
export const DETAIL = (lotId: string) => `/storage/lots/${lotId}`
export const APPROVAL = '/storage/disposals'
export const MOBILE = '/m/storage/disposal/new'
export const TODAY = '2027-10-20'

/** Keys / words that must never appear in what a FIELD_WORKER sends, receives or reads (ADR-0176 #2). */
export const MONEY_KEYS = ['storage_loss_amount', 'unit_cost_per_kg']
export const MONEY_WORDS = /손실액|kg당 생산원가|생산원가/

/** Fixed "today" (the date fields default to it), fake backend of the role, mock login, land on `url`. */
export async function enter(page: Page, url: string, role: RoleCode = 'FARM_OWNER', permissions?: string[], businessType?: string): Promise<FakeStorage> {
  await page.clock.setFixedTime(new Date('2027-10-20T03:00:00+09:00'))
  const fake = await installFakeStorage(page, { role, permissions, businessType })
  await login(page, url)
  return fake
}

export const storageCalls = (fake: FakeStorage) => fake.calls.filter((c) => /storage-lots|inventory-txns|storage-loss|approvals|files/.test(c))
export const post = (fake: FakeStorage, re: RegExp) => fake.writes.filter((w) => re.test(w.key))
export const lotPosts = (fake: FakeStorage) => post(fake, /^POST \/storage-lots$/)
export const lotPatches = (fake: FakeStorage) => post(fake, /^PATCH \/storage-lots\/[^/]+$/)
export const lotCancels = (fake: FakeStorage) => post(fake, /^POST \/storage-lots\/[^/]+\/cancel$/)
export const txnPosts = (fake: FakeStorage) => post(fake, /^POST \/storage-lots\/[^/]+\/transactions$/)
export const transferPosts = (fake: FakeStorage) => post(fake, /^POST \/storage-lots\/[^/]+\/transfers$/)
export const disposalPosts = (fake: FakeStorage) => post(fake, /^POST \/storage-lots\/[^/]+\/disposals$/)
export const photoPosts = (fake: FakeStorage) => post(fake, /^POST \/inventory-txns\/[^/]+\/evidence-photos$/)
export const approvePosts = (fake: FakeStorage) => post(fake, /^POST \/inventory-txns\/[^/]+\/approve$/)
export const rejectPosts = (fake: FakeStorage) => post(fake, /^POST \/inventory-txns\/[^/]+\/reject$/)
export const decidePosts = (fake: FakeStorage) => [...approvePosts(fake), ...rejectPosts(fake)]

export const region = (page: Page, name: string) => page.getByRole('region', { name, exact: true })
export const form = (page: Page, name: string) => page.getByRole('form', { name, exact: true })

/** A tiny valid PNG as a Playwright file payload (each call a different name). */
let n = 0
export const png = (name?: string) => ({ name: name ?? `evidence-${++n}.png`, mimeType: 'image/png', buffer: PNG })
export const pngs = (count: number) => Array.from({ length: count }, () => png())

/** Client-side navigation (a full page.goto would drop the in-memory session of the mock login and land on /login). */
export async function goInApp(page: Page, url: string) {
  await page.waitForLoadState('networkidle')
  await page.evaluate((u) => {
    window.history.pushState({}, '', u)
    window.dispatchEvent(new PopStateEvent('popstate'))
  }, url)
}

// ---- SCR-STORE-01 -----------------------------------------------------------------------------------------------------
export async function listReady(page: Page) {
  await expect(page.getByRole('heading', { level: 1, name: '저장 관리' })).toBeVisible()
  await expect(page.getByLabel('작형', { exact: true }).locator(`option[value="${C1}"]`)).toBeAttached()
}
/** Pick the cycle and wait for its lots. */
export async function pickCycle(page: Page, cycle: string = C1) {
  await page.getByLabel('작형', { exact: true }).selectOption(cycle)
  await expect(region(page, '저장 로트')).toBeVisible()
  await expect(region(page, '저장 로트').getByRole('row').nth(1)).toBeVisible()
}
export const lotRow = (page: Page, code: string) => region(page, '저장 로트').getByRole('row').filter({ hasText: code })
export const entryForm = (page: Page) => form(page, '저장 로트 입고 등록')

// ---- SCR-STORE-02 -----------------------------------------------------------------------------------------------------
export async function detailReady(page: Page) {
  await expect(page.getByRole('heading', { level: 1, name: '로트 상세·재고 사건' })).toBeVisible()
  await expect(region(page, '재고 사건 이력')).toBeVisible()
  await expect(region(page, '재고 사건 이력').getByRole('row').nth(1)).toBeVisible()
}
/** The 잔량 value of the summary (the 입고량 can show the same number: select it by its label). */
export const summaryBalance = (page: Page) => region(page, '로트 요약').locator('xpath=.//dt[normalize-space()="잔량"]/following-sibling::dd[1]')
export const eventRow = (page: Page, text: string | RegExp) => region(page, '재고 사건 이력').getByRole('row').filter({ hasText: text })

// ---- SCR-STORE-03 -----------------------------------------------------------------------------------------------------
export async function approvalReady(page: Page) {
  await expect(page.getByRole('heading', { level: 1, name: '폐기 승인' })).toBeVisible()
  await expect(region(page, '폐기 승인 대기')).toBeVisible()
}
export const pendingRow = (page: Page, text: string | RegExp) => region(page, '폐기 승인 대기').getByRole('row').filter({ hasText: text })
export const approvalDetail = (page: Page) => region(page, '폐기 승인 상세')
/** Open the detail of a pending row (its first cell is a button named by the lot code). */
export async function openPending(page: Page, lotCode: string, qtyText: string) {
  await pendingRow(page, lotCode).filter({ hasText: qtyText }).getByRole('button').first().click()
  await expect(approvalDetail(page)).toBeVisible()
}

// ---- SCR-STORE-M-01 ---------------------------------------------------------------------------------------------------
export const albumInput = (page: Page) => page.getByLabel('앨범에서 선택', { exact: true })
export const cameraInput = (page: Page) => page.getByLabel('사진 촬영', { exact: true })
export const requestButton = (page: Page) => page.getByRole('button', { name: '폐기 승인 요청', exact: true })
export async function mobileReady(page: Page) {
  await expect(page.getByRole('heading', { level: 1, name: '폐기 등록' })).toBeVisible()
  await expect(page.getByLabel('로트', { exact: true }).locator(`option[value="${LOT_A}"]`)).toBeAttached()
}
/** Fill the required inputs of the mobile form (lot, quantity, reason; the date defaults to today) and attach `photos` photos. */
export async function fillDisposal(page: Page, opts: { lot?: string; qty?: string; reason?: string; photos?: number } = {}) {
  await page.getByLabel('로트', { exact: true }).selectOption(opts.lot ?? LOT_A)
  await page.getByLabel('폐기수량(kg)', { exact: true }).fill(opts.qty ?? '40')
  await page.getByLabel('폐기사유', { exact: true }).fill(opts.reason ?? '곰팡이 발생')
  const count = opts.photos ?? 1
  if (count > 0) await albumInput(page).setInputFiles(pngs(count))
}
