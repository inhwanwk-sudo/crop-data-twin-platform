import { expect, type Locator, type Page } from '@playwright/test'
import { login } from '../../menu/support/helpers'
import { S_OK, installFakeRisk, type FakeRisk, type RoleCode } from './fakeRisk'

export const LIST = '/market-risk'
export const SOURCES = '/master/data-sources'
export const mobileUrl = (riskId: string, notificationId?: string) => `/m/market-risks/${riskId}${notificationId ? `?notification_id=${notificationId}` : ''}`

/** Keys / words that must never appear on the wire or on the page of a role without the money right (ADR-0176 #2). */
export const MONEY_KEYS = ['market_price', 'internal_cost_per_kg', 'target_price', 'reference_gap', 'total_cost_amount']
export const MONEY_WORDS = /시장가격|내부원가|목표가|차이율/

export const ALL_ROLES: RoleCode[] = ['FARM_OWNER', 'FARM_MANAGER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'CONSULTANT', 'SYS_ADMIN', 'FIELD_WORKER']
/** MARKET_RISK_VIEW (DDL 18 seed): who may open the screens. */
export const VIEW_ROLES: RoleCode[] = ['FARM_OWNER', 'FARM_MANAGER', 'SALES_MANAGER']
/** MARKET_RISK_CREATE: who may record, correct, decide and cancel. */
export const CREATE_ROLES: RoleCode[] = ['FARM_OWNER', 'SALES_MANAGER']
/** DATA_SOURCE_VIEW: who may read the registry (everybody but FIELD_WORKER). */
export const SOURCE_VIEW_ROLES: RoleCode[] = ['FARM_OWNER', 'FARM_MANAGER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'CONSULTANT', 'SYS_ADMIN']
/** DATA_SOURCE_MANAGE. */
export const SOURCE_MANAGE_ROLES: RoleCode[] = ['FARM_OWNER', 'SYS_ADMIN']

/** Fixed "today", fake backend of the role, mock login, land on `url`. */
export async function enter(page: Page, url: string, role: RoleCode = 'FARM_OWNER', permissions?: string[], prepare?: (fake: FakeRisk) => void): Promise<FakeRisk> {
  await page.clock.setFixedTime(new Date('2027-10-20T03:00:00+09:00'))
  const fake = await installFakeRisk(page, { role, permissions })
  prepare?.(fake) // e.g. the API is already unreachable when the screen first loads
  await login(page, url)
  return fake
}

export const region = (page: Page, name: string) => page.getByRole('region', { name, exact: true })
export const list = (page: Page) => region(page, '시장위험 기록')
export const detail = (page: Page) => region(page, '시장위험 기록 상세')
export const form = (page: Page) => page.getByRole('form', { name: '시장위험 기록 입력' })
export const filters = (page: Page) => region(page, '시장위험 필터')
export const kpi = (page: Page) => region(page, '시장위험 요약')
export const badges = (scope: Locator) => scope.locator('.src-badge')

export const riskCalls = (fake: FakeRisk) => fake.calls.filter((c) => /market-risks|unit-cost/.test(c))
export const riskWrites = (fake: FakeRisk) => fake.writes.filter((w) => /market-risks/.test(w.key))
export const createPosts = (fake: FakeRisk) => fake.writes.filter((w) => w.key === 'POST /market-risks')
export const patches = (fake: FakeRisk) => fake.writes.filter((w) => w.key.startsWith('PATCH /market-risks/'))
export const cancels = (fake: FakeRisk) => fake.writes.filter((w) => /^POST \/market-risks\/[^/]+\/cancel$/.test(w.key))
export const sourcePosts = (fake: FakeRisk) => fake.writes.filter((w) => w.key === 'POST /data-sources')
export const sourcePatches = (fake: FakeRisk) => fake.writes.filter((w) => w.key.startsWith('PATCH /data-sources/'))
export const readMarks = (fake: FakeRisk) => fake.writes.filter((w) => /^PATCH \/me\/notifications\/[^/]+\/read$/.test(w.key))

/** PC list: wait until the first answer is on screen. */
export async function listReady(page: Page) {
  await expect(page.getByRole('heading', { level: 1, name: '시장위험' })).toBeVisible()
  await expect(list(page)).toBeVisible()
  await expect(list(page).getByRole('row')).not.toHaveCount(0)
}
/** The row button of a record is named by its observation date; several rows of one date are told apart by their text. */
export const openRow = (page: Page, date: string, text?: string | RegExp) =>
  list(page).getByRole('row').filter({ hasText: date }).filter({ hasText: text ?? '' }).getByRole('button', { name: date, exact: true }).click()

/** The registration form: wait until the crops and cycles are loaded. */
export async function openForm(page: Page) {
  await page.getByRole('button', { name: '시장위험 기록', exact: true }).click()
  await expect(form(page)).toBeVisible()
  await expect(form(page).getByLabel('작물', { exact: true }).locator('option', { hasText: '양파' })).toBeAttached()
}
export const f = (page: Page, label: string) => form(page).getByLabel(label, { exact: true })
export const saveButton = (page: Page) => form(page).getByRole('button', { name: '저장', exact: true })

/** Fill the required inputs of the registration form. */
export async function fillRequired(page: Page, o: { crop?: string; price?: string; /** source_id */ source?: string; memo?: string; type?: string; level?: string } = {}) {
  await f(page, '작물').selectOption({ label: o.crop ?? '벼' })
  await f(page, '시장가격(원/kg)').fill(o.price ?? '1200')
  await f(page, '가격 출처').selectOption(o.source ?? S_OK)
  await f(page, '가격 출처 메모').fill(o.memo ?? '10월 셋째 주 도매시세')
  await f(page, '위험유형').selectOption({ label: o.type ?? '가격 하락' })
  await f(page, '위험등급').selectOption({ label: o.level ?? '보통' })
}

/** The reason dialog (native <dialog>): its heading names the action. */
export const dialog = (page: Page, name: string | RegExp) => page.getByRole('dialog', { name })

export const sourceBadgeText = (s: { name: string; license: string; status: string }) => `${s.name} · ${s.license} · ${s.status}`
