import { expect, type Page } from '@playwright/test'
import { login } from '../../menu/support/helpers'
import { C1, installFakeDisaster, PNG, type FakeDisaster, type RoleCode } from './fakeDisaster'

export const LIST = '/disaster'
export const NEW = '/m/disaster/new'
export const TODAY = '2027-10-20'

/** A key that must never appear in what a FIELD_WORKER sends or receives (ADR-0176 #2). */
export const MONEY_KEYS = ['estimated_loss_amount', 'total_estimated_loss_amount', 'disaster_estimated_loss_amount']
export const MONEY_WORDS = /손실추정액|손실액|손실 합계|재해 손실 합계/

/** Fixed "today" (the date field defaults to it), fake backend of the role, mock login, land on `url`. */
export async function enter(page: Page, url: string, role: RoleCode = 'FARM_OWNER', permissions?: string[]): Promise<FakeDisaster> {
  await page.clock.setFixedTime(new Date('2027-10-20T03:00:00+09:00'))
  const fake = await installFakeDisaster(page, { role, permissions })
  await login(page, url)
  return fake
}

export const disasterCalls = (fake: FakeDisaster) => fake.calls.filter((c) => /disaster|files/.test(c))
export const disasterWrites = (fake: FakeDisaster) => fake.writes.filter((w) => /disaster-logs/.test(w.key))
export const createPosts = (fake: FakeDisaster) => fake.writes.filter((w) => w.key === 'POST /disaster-logs')
export const patches = (fake: FakeDisaster) => fake.writes.filter((w) => w.key.startsWith('PATCH /disaster-logs/'))
export const cancels = (fake: FakeDisaster) => fake.writes.filter((w) => /^POST \/disaster-logs\/[^/]+\/cancel$/.test(w.key))
export const photoPosts = (fake: FakeDisaster) => fake.writes.filter((w) => /^POST \/disaster-logs\/[^/]+\/evidence-photos$/.test(w.key))

export const region = (page: Page, name: string) => page.getByRole('region', { name, exact: true })

/** A tiny valid PNG as a Playwright file payload (each call a different name). */
let n = 0
export const png = (name?: string) => ({ name: name ?? `evidence-${++n}.png`, mimeType: 'image/png', buffer: PNG })
export const pngs = (count: number) => Array.from({ length: count }, () => png())

/** Mobile form: wait until the codes and cycles are loaded. */
export async function formReady(page: Page) {
  await expect(page.getByRole('heading', { level: 1, name: '재해 기록 입력' })).toBeVisible()
  await expect(page.getByLabel('작형', { exact: true }).locator(`option[value="${C1}"]`)).toBeAttached()
  await expect(page.getByRole('radio', { name: '태풍', exact: true })).toBeAttached()
}

export const cause = (page: Page, name: string) => page.getByRole('radio', { name, exact: true })
export const save = (page: Page) => page.getByRole('button', { name: '저장', exact: true })
export const albumInput = (page: Page) => page.getByLabel('앨범에서 선택', { exact: true })
export const cameraInput = (page: Page) => page.getByLabel('사진 촬영', { exact: true })

/** Fill the five required inputs of the mobile form (cycle, cause, area; the date defaults to today) and attach `photos` photos. */
export async function fillRequired(page: Page, opts: { cycle?: string; cause?: string; area?: string; photos?: number } = {}) {
  await page.getByLabel('작형', { exact: true }).selectOption(opts.cycle ?? C1)
  await cause(page, opts.cause ?? '태풍').check()
  await page.getByLabel('피해면적(㎡)', { exact: true }).fill(opts.area ?? '1200')
  const count = opts.photos ?? 1
  if (count > 0) await albumInput(page).setInputFiles(pngs(count))
}

/** PC list: wait until the first answer is on screen. */
export async function listReady(page: Page) {
  await expect(page.getByRole('heading', { level: 1, name: '재해 관리' })).toBeVisible()
  await expect(region(page, '재해 기록')).toBeVisible()
}
export const openRow = (page: Page, date: string, cause?: string) => {
  const row = region(page, '재해 기록').getByRole('row').filter({ hasText: date }).filter({ hasText: cause ?? '' })
  return row.getByRole('button', { name: date, exact: true }).click()
}
export const detail = (page: Page) => region(page, '재해 기록 상세')

/** Client-side navigation (a full page.goto would drop the in-memory session of the mock login and land on /login). */
export async function goInApp(page: Page, url: string) {
  await page.waitForLoadState('networkidle') // let the page we are leaving finish its own navigation and first reads
  await page.evaluate((u) => {
    window.history.pushState({}, '', u)
    window.dispatchEvent(new PopStateEvent('popstate'))
  }, url)
}
/** The last list request (GET /disaster-logs?...) the fake saw. */
export const lastList = (fake: FakeDisaster) => fake.urls.filter((u) => u.startsWith('/api/v1/disaster-logs?')).at(-1) ?? ''
