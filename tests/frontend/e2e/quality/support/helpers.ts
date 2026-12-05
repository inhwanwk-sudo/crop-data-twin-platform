import { expect, type Locator, type Page } from '@playwright/test'
import { login } from '../../menu/support/helpers'
import { C1, installFakeQuality, type FakeQuality, type RoleCode } from './fakeQuality'

export const LIST = '/quality'
export const CHANGES = '/quality/grade-changes'
export const TODAY = '2027-10-20'

/** What a screen of this WO must never show a FIELD_WORKER (no money field exists on these screens; the words guard the notice text and the KPI cards). */
export const MONEY_WORDS = /판매단가|판매 단가 \d|입금액|손익|순이익|원가/
export const MONEY_KEYS = ['unit_price', 'sales_amount', 'paid_amount', 'profit', 'cost_amount']

/** Fixed "today", fake backend of the role, mock login, land on `url`. */
export async function enter(page: Page, url: string, role: RoleCode = 'FARM_OWNER', permissions?: string[], businessType?: string): Promise<FakeQuality> {
  await page.clock.setFixedTime(new Date('2027-10-20T03:00:00+09:00'))
  const fake = await installFakeQuality(page, { role, permissions, businessType })
  await login(page, url)
  return fake
}

export const qualityCalls = (fake: FakeQuality) => fake.calls.filter((c) => /quality|harvest-logs|code-/.test(c))
export const qualityWrites = (fake: FakeQuality) => fake.writes.filter((w) => /quality/.test(w.key))
export const createPosts = (fake: FakeQuality) => fake.writes.filter((w) => w.key === 'POST /quality-tests')
export const patches = (fake: FakeQuality) => fake.writes.filter((w) => w.key.startsWith('PATCH /quality-tests/'))
export const cancels = (fake: FakeQuality) => fake.writes.filter((w) => /^POST \/quality-tests\/[^/]+\/cancel$/.test(w.key))
export const requests = (fake: FakeQuality) => fake.writes.filter((w) => /^POST \/quality-tests\/[^/]+\/grade-changes$/.test(w.key))
export const decisions = (fake: FakeQuality, kind?: 'approve' | 'reject') =>
  fake.writes.filter((w) => new RegExp(`^POST /quality-grade-changes/[^/]+/${kind ?? '(approve|reject)'}$`).test(w.key))

export const region = (page: Page, name: string) => page.getByRole('region', { name, exact: true })

/** SCR-QUAL-01: the list heading is on screen and the cycle choices are loaded. */
export async function qualityReady(page: Page) {
  await expect(page.getByRole('heading', { level: 1, name: '품질 관리' })).toBeVisible()
  await expect(page.getByLabel('작형', { exact: true }).locator(`option[value="${C1}"]`)).toBeAttached()
}
/** SCR-QUAL-01 with a cycle chosen: wait for the first answer of the list. */
export async function pickCycle(page: Page, cycle: string = C1) {
  await page.getByLabel('작형', { exact: true }).selectOption(cycle)
  await expect(region(page, '품질검사 목록')).toBeVisible()
}
export const testRow = (page: Page, date: string) => region(page, '품질검사 목록').getByRole('row').filter({ hasText: date })
export const openTest = (page: Page, date: string) => testRow(page, date).getByRole('button', { name: date, exact: true }).click()
export const testDetail = (page: Page) => region(page, '품질검사 상세')

/** SCR-QUAL-02: the heading and the first list answer are on screen. */
export async function changesReady(page: Page) {
  await expect(page.getByRole('heading', { level: 1, name: '품질등급 변경 승인' })).toBeVisible()
  await expect(region(page, '승인 대기 목록')).toBeVisible()
}
export const changeRow = (page: Page, text: string) => region(page, '승인 대기 목록').getByRole('row').filter({ hasText: text })
export const openChange = (page: Page, date: string, kind: string) => changeRow(page, date).filter({ hasText: kind }).getByRole('button').first().click()
export const changeDetail = (page: Page) => region(page, '등급 변경 상세')
export const approveButton = (page: Page): Locator => changeDetail(page).getByRole('button', { name: '승인', exact: true })
export const rejectButton = (page: Page): Locator => changeDetail(page).getByRole('button', { name: '반려', exact: true })

/** Client-side navigation (a full page.goto would drop the in-memory session of the mock login and land on /login). */
export async function goInApp(page: Page, url: string) {
  await page.waitForLoadState('networkidle')
  await page.evaluate((u) => {
    window.history.pushState({}, '', u)
    window.dispatchEvent(new PopStateEvent('popstate'))
  }, url)
}

/** The notice about existing sales (ADR-0105): approving never changes the price of a sale that is already registered. */
export const NO_PRICE_CHANGE = /기존 판매 단가는 바뀌지 않습니다|이미 등록된 판매 건의 단가는 바뀌지 않습니다/
