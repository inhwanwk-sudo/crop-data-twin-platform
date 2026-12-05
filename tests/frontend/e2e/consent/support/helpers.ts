import { expect, type Locator, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'
import { FARM_1, FARM_2, farm, installFakeFarmBusiness, type Fake, type FakeOptions, type RoleCode } from '../../farm_business/support/fakeFarmBusiness'
import { ACCOUNTS_URL, ALL_ROLES, FARM_1_NAME, detail, openAccounts, openTab, selectFarm, spyMoney } from '../../farm_business/support/helpers'
import { installFakeConsent, type ConsentSeed, type FakeConsent } from './fakeConsent'

export { ACCOUNTS_URL, ALL_ROLES, FARM_1, FARM_1_NAME, FARM_2, detail, openTab, selectFarm, spyMoney }
export const TAB = '데이터 이용 동의'
/** Roles that open SCR-ACCOUNT-01 (ACCOUNT_MANAGE holders + the SYS_ADMIN global view); CONSENT_VIEW = FARM_OWNER, ACCOUNT_MANAGER. */
export const OPENS = ['FARM_OWNER', 'ACCOUNT_MANAGER', 'SYS_ADMIN'] as const
export const SEES_TAB = ['FARM_OWNER', 'ACCOUNT_MANAGER'] as const
export const MANAGES = ['FARM_OWNER'] as const

export interface Env {
  fb: Fake
  consent: FakeConsent
}

export function as(role: RoleCode, extra: Partial<FakeOptions> = {}): FakeOptions {
  const rep = { user_id: 'farmer01', username: '김농부', phone_number: '010-****-5678' }
  return {
    role,
    platformAdmin: role === 'SYS_ADMIN',
    farms: [farm({ farm_business_id: FARM_1, business_name: FARM_1_NAME, representative: rep }), farm({ farm_business_id: FARM_2, business_name: '무안 영농조합 2농장', representative: rep })],
    ...extra,
  }
}

export async function install(page: Page, options: FakeOptions, seed: ConsentSeed = {}): Promise<Env> {
  const fb = await installFakeFarmBusiness(page, options)
  const consent = await installFakeConsent(page, fb, seed)
  return { fb, consent }
}

/** Logs in, opens SCR-ACCOUNT-01, selects the first account and its consent tab. */
export async function openConsent(page: Page, name = FARM_1_NAME) {
  await openAccounts(page)
  await expect(page.getByRole('heading', { level: 1, name: '영농경영계정 관리' })).toBeVisible()
  await selectFarm(page, name)
  await openTab(page, TAB)
  await expect(panel(page).getByRole('heading', { level: 3, name: '데이터 이용 범위' })).toBeVisible()
}

export const panel = (page: Page): Locator => detail(page).getByRole('tabpanel')
export const section = (page: Page, title: string): Locator => panel(page).getByRole('region', { name: title })
export const historyTable = (page: Page): Locator => panel(page).getByRole('table', { name: '동의 이력' })

export async function a11y(page: Page) {
  expect(await seriousA11yViolations(page)).toEqual([])
}

export async function expectForbidden(page: Page, env: Env) {
  await expect(page).toHaveURL(/\/forbidden/)
  await expect(page.getByRole('heading', { level: 1, name: '접근 권한이 없습니다' })).toBeVisible()
  expect(env.consent.calls).toEqual([])
}
