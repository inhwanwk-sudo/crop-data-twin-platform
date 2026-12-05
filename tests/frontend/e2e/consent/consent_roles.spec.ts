// @trace FR-CONSENT-01 FR-CONSENT-02 FR-CONSENT-03 FR-CONSENT-04
// ROLE cases of WO-115 (ADR-0057/0061/0031/0041, DDL 18 seed): CONSENT_VIEW = FARM_OWNER + ACCOUNT_MANAGER (tab and history),
// CONSENT_MANAGE = FARM_OWNER only (policy save, grant, revoke). No permission = not shown at all; unavailable in the current
// state = visible, disabled, with the reason. A role that may not open SCR-ACCOUNT-01 ends on /forbidden before any consent call;
// the SYS_ADMIN opens the screen (global view) but holds no CONSENT_* seed: no tab, no consent request. The permission is read in
// THE SELECTED account (a user may be owner of one and account manager of another). MOCK MODE (see consent_screens.spec.ts).
import { test, expect, type Page } from '@playwright/test'
import { openAccounts } from '../farm_business/support/helpers'
import type { RoleCode } from '../farm_business/support/fakeFarmBusiness'
import { logRow } from './support/fakeConsent'
import { ALL_ROLES, FARM_1, FARM_2, MANAGES, OPENS, SEES_TAB, TAB, a11y, as, detail, expectForbidden, install, openConsent, openTab, panel, section, selectFarm, spyMoney, type Env } from './support/helpers'

const ANON = '익명통계 활용 동의'
const AI = 'AI 학습 활용 동의'
const has = (list: readonly string[], role: string) => list.includes(role)
const READ_ONLY_NOTE = '조회만 가능합니다. 데이터 이용 범위와 동의 변경은 대표자(농장주)만 할 수 있습니다.'

/** Seed: ANONYMOUS_STATISTICS granted (revoke is the available action), AI_TRAINING never answered (grant is). */
const SEED = { rows: { [FARM_1]: [logRow({ consent_type: 'ANONYMOUS_STATISTICS', action: 'GRANT' })] } }

/** Enters the screen as `role`; returns true when the consent tab is open. Roles that cannot see it are checked here. */
async function enter(page: Page, role: RoleCode): Promise<{ open: boolean; env: Env }> {
  const env = await install(page, as(role), SEED)
  if (has(SEES_TAB, role)) {
    await openConsent(page)
    return { open: true, env }
  }
  await openAccounts(page)
  if (!has(OPENS, role)) {
    await expectForbidden(page, env)
    return { open: false, env }
  }
  // SYS_ADMIN: the screen opens, there is no consent tab and nothing about consent is requested
  await expect(page.getByRole('heading', { level: 1, name: '영농경영계정 관리' })).toBeVisible()
  await selectFarm(page)
  await expect(detail(page).getByRole('tab', { name: TAB })).toHaveCount(0)
  await expect(page.getByRole('heading', { name: '데이터 이용 범위' })).toHaveCount(0)
  expect(env.consent.calls).toEqual([])
  return { open: false, env }
}

function roleCase(tc: string, title: string, run: (page: Page, role: RoleCode, env: Env) => Promise<void>) {
  for (const role of ALL_ROLES) {
    test(`${tc}-E2E: 화면 권한 — ${title}: ${role}`, async ({ page }) => {
      const money = spyMoney(page)
      const { open, env } = await enter(page, role)
      if (open) await run(page, role, env)
      expect(money).toEqual([]) // price / payment / profit are never requested by this screen (FIELD_WORKER included)
      expect(env.consent.writes).toEqual([]) // looking never writes
      await a11y(page)
    })
  }
}

test.describe('ROLE: SCR-ACCOUNT-01 데이터 이용 동의 탭', () => {
  roleCase('TC-FR-CONSENT-01-07', '이용 범위 저장은 CONSENT_MANAGE(대표자)만, 조회는 CONSENT_VIEW', async (page, role) => {
    await expect(panel(page).getByText('현재 설정: 자가 전용 (기본값)')).toBeVisible()
    if (has(MANAGES, role)) {
      await expect(panel(page).getByRole('combobox', { name: '데이터 이용 범위' })).toBeEnabled()
      await expect(panel(page).getByRole('button', { name: '이용 범위 저장' })).toBeVisible()
      await expect(panel(page).getByText(READ_ONLY_NOTE)).toHaveCount(0)
    } else {
      await expect(panel(page).getByRole('combobox', { name: '데이터 이용 범위' })).toHaveCount(0)
      await expect(panel(page).getByRole('button', { name: '이용 범위 저장' })).toHaveCount(0)
      await expect(panel(page).getByText(READ_ONLY_NOTE)).toBeVisible()
    }
  })

  roleCase('TC-FR-CONSENT-02-07', '익명통계 동의 부여·철회는 CONSENT_MANAGE(대표자)만, 상태는 CONSENT_VIEW', async (page, role) => {
    const s = section(page, ANON)
    await expect(s.getByText('현재 상태: 동의함')).toBeVisible()
    if (has(MANAGES, role)) {
      await expect(s.getByRole('button', { name: '동의 부여' })).toBeDisabled() // already granted: visible, disabled, with the reason
      await expect(s.getByText('이미 동의한 상태입니다. 동의를 바꾸려면 먼저 철회해 주세요.')).toBeVisible()
      await expect(s.getByRole('button', { name: '동의 철회' })).toBeEnabled()
    } else {
      await expect(s.getByRole('button', { name: '동의 부여' })).toHaveCount(0)
      await expect(s.getByRole('button', { name: '동의 철회' })).toHaveCount(0)
    }
    // the history (grant time, handler) is readable for every viewer
    await expect(panel(page).getByRole('table', { name: '동의 이력' }).locator('tbody tr')).toHaveCount(1)
  })

  roleCase('TC-FR-CONSENT-03-07', '철회는 CONSENT_MANAGE(대표자)만, 이력은 읽기 전용', async (page, role) => {
    if (has(MANAGES, role)) {
      await section(page, ANON).getByRole('button', { name: '동의 철회' }).click()
      await expect(section(page, ANON).getByLabel('철회 사유')).toBeVisible()
      await expect(section(page, ANON).getByRole('button', { name: '철회 확정' })).toBeEnabled()
    } else {
      await expect(panel(page).getByRole('button', { name: /철회/ })).toHaveCount(0)
      await expect(panel(page).getByLabel('철회 사유')).toHaveCount(0)
    }
    // history table: never an action, for any role
    await expect(panel(page).getByRole('table', { name: '동의 이력' }).getByRole('button')).toHaveCount(0)
  })

  roleCase('TC-FR-CONSENT-04-06', 'AI 학습 동의는 익명통계와 별도 항목, 부여·철회는 CONSENT_MANAGE(대표자)만', async (page, role) => {
    const s = section(page, AI)
    await expect(section(page, ANON)).toBeVisible()
    await expect(s.getByText('현재 상태: 미동의')).toBeVisible()
    if (has(MANAGES, role)) {
      await expect(s.getByRole('button', { name: '동의 부여' })).toBeEnabled()
      await expect(s.getByRole('button', { name: '동의 철회' })).toBeDisabled()
      await expect(s.getByText('동의한 상태에서만 철회할 수 있습니다.')).toBeVisible()
    } else {
      await expect(s.getByRole('button', { name: '동의 부여' })).toHaveCount(0)
      await expect(s.getByRole('button', { name: '동의 철회' })).toHaveCount(0)
    }
  })

  test('TC-FR-CONSENT-01-07-E2E: 화면 권한 — 권한은 선택한 계정 기준(한 계정은 대표자, 다른 계정은 계정관리자)', async ({ page }) => {
    const money = spyMoney(page)
    const env = await install(
      page,
      as('FARM_OWNER', { memberships: [{ farm_business_id: FARM_1, role_code: 'FARM_OWNER' }, { farm_business_id: FARM_2, role_code: 'ACCOUNT_MANAGER' }] }),
      SEED,
    )
    await openConsent(page)
    await expect(panel(page).getByRole('button', { name: '이용 범위 저장' })).toBeVisible()
    await expect(section(page, ANON).getByRole('button', { name: '동의 철회' })).toBeEnabled()
    await selectFarm(page, '무안 영농조합 2농장')
    await openTab(page, TAB)
    await expect(panel(page).getByText('현재 설정: 자가 전용 (기본값)')).toBeVisible()
    await expect(panel(page).getByText(READ_ONLY_NOTE)).toBeVisible()
    await expect(panel(page).getByRole('button', { name: '이용 범위 저장' })).toHaveCount(0)
    await expect(panel(page).getByRole('button', { name: /동의 (부여|철회)/ })).toHaveCount(0)
    expect(env.consent.calls.filter((c) => c.includes('farm-2'))).toEqual(['GET /farm-businesses/farm-2/data-policy', 'GET /farm-businesses/farm-2/consents'])
    expect(money).toEqual([])
    await a11y(page)
  })

  test('TC-FR-CONSENT-04-06-E2E: 화면 권한 — 조회 권한이 서버에서 거부되면(403) 안내만 보이고 조작은 없다', async ({ page }) => {
    // the UI hint says view, the API says no (permission changed meanwhile): the server wins, the text says why
    await install(page, as('ACCOUNT_MANAGER'), SEED)
    await page.route('**/api/v1/farm-businesses/*/consents', (route) =>
      route.fulfill({ status: 403, contentType: 'application/json', body: JSON.stringify({ error_code: 'PERMISSION_DENIED', message: '접근 권한이 없습니다', field_errors: [], correlation_id: 'c' }) }),
    )
    await openAccounts(page)
    await selectFarm(page)
    await openTab(page, TAB)
    await expect(panel(page).getByText('접근 권한이 없습니다')).toBeVisible()
    await expect(panel(page).getByRole('button', { name: /동의 (부여|철회)|이용 범위 저장/ })).toHaveCount(0)
    await a11y(page)
  })
})
