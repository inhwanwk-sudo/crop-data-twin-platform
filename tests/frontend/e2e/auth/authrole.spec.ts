// @trace FR-AUTH-16 FR-AUTH-18
// SCR-AUTHROLE-01 (역할/권한 관리, PC) read-only part: role list with data scope, permission codes per role, the five data
// scope kinds. Role grant/revoke on this screen belongs to WO-112 (PD-32). MOCK MODE: /role-permissions, /role-data-scopes and
// /auth/me are faked at the network boundary (account/support/fakeAccount.ts, DDL 18 seed sets).
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { SEED_PERMISSIONS } from '../menu/support/seedPermissions'
import { SHELL_LANDING, login } from '../menu/support/helpers'
import { installAccountFake } from '../account/support/fakeAccount'
import { ALL_ROLES, ROLES, expectForbidden, goViaSidebar } from '../account/support/helpers'

const region = (page: Page, name: string) => page.getByRole('region', { name })
const ALLOWED = ['FARM_OWNER', 'SYS_ADMIN']

test.describe('SCR-AUTHROLE-01 역할/권한 관리(조회)', () => {
  test('TC-FR-AUTH-16-02-E2E: 화면 흐름 — SCR-AUTHROLE-01 (Permission 코드 {도메인}_{동작} 목록을 역할별로 조회; 대상 화면 확정: SCR-AUTHROLE-01)', async ({ page }) => {
    const fake = await installAccountFake(page, { role: 'FARM_OWNER' })
    await login(page, SHELL_LANDING)
    await goViaSidebar(page, '기준정보관리', '사용자·권한')
    await expect(page).toHaveURL(/\/authority\/roles$/)
    await expect(page.getByRole('heading', { level: 1, name: '역할/권한 관리' })).toBeVisible()

    // Both matrices are read with the active farm (account scope); the screen is read-only here.
    await expect.poll(() => fake.calls).toContain('GET /role-permissions?farm_business_id=farm-1')
    expect(fake.calls).toContain('GET /role-data-scopes?farm_business_id=farm-1')
    const list = region(page, '역할 목록')
    await expect(list.getByRole('row')).toHaveCount(8) // header + 7 roles
    await list.getByRole('button', { name: '현장작업자' }).click()
    const d = region(page, '역할 상세')
    await expect(d.getByRole('heading', { level: 2, name: '현장작업자' })).toBeVisible()
    await expect(d.getByText('FIELD_WORKER', { exact: true })).toBeVisible()
    // Permission codes follow {domain}_{action}; the list is exactly the seed set of the role.
    const codes = SEED_PERMISSIONS.FIELD_WORKER
    const table = d.getByRole('table', { name: '권한 코드' })
    await expect(table.getByRole('row')).toHaveCount(codes.length + 1)
    for (const c of codes) {
      expect(c).toMatch(/^[A-Z]+(_[A-Z]+)+$/)
      await expect(table.getByRole('cell', { name: c, exact: true })).toBeVisible()
    }
    // No financial permission for FIELD_WORKER is displayed (FR-AUTH-04): the seed has none.
    await expect(table.getByText(/PROFIT|SALES_VIEW|SETTLEMENT|COST_VIEW/)).toHaveCount(0)
    await list.getByRole('button', { name: '농장주' }).click()
    await expect(d.getByRole('table', { name: '권한 코드' }).getByRole('row')).toHaveCount(SEED_PERMISSIONS.FARM_OWNER.length + 1)
    // Read-only: no grant/revoke controls on this part of the screen.
    await expect(page.getByRole('button', { name: /역할 (부여|회수)/ })).toHaveCount(0)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  // TC-FR-AUTH-02-02 (corrected 2026-11-20), SCR-AUTHROLE-01 part (WO-111c, QA-WO-119 §1): the access judgement is shown as the COMBINATION of role +
  // account (farm) scope + data scope: every role's row names its Data Scope, its detail shows the scope with its meaning and exactly the seed permission
  // codes, and both matrices are read for the active account (farm_business_id). The SCR-ACCOUNT-01 part (list filtered by the user's affiliation, SYS_ADMIN
  // read-only over all) is claimed by the TC-FR-AUTH-02-02-E2E tests of farm_business/account_screens.spec.ts.
  test('TC-FR-AUTH-02-02-E2E: 화면 흐름 — SCR-AUTHROLE-01 역할별 권한 코드·데이터 범위 조합 표시(역할+농장 범위+데이터 범위)', async ({ page }) => {
    test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
    const fake = await installAccountFake(page, { role: 'FARM_OWNER' })
    await login(page, SHELL_LANDING)
    await goViaSidebar(page, '기준정보관리', '사용자·권한')
    await expect(page.getByRole('heading', { level: 1, name: '역할/권한 관리' })).toBeVisible()
    // Account (farm) scope: both reads name the active account.
    await expect.poll(() => fake.calls).toContain('GET /role-permissions?farm_business_id=farm-1')
    expect(fake.calls).toContain('GET /role-data-scopes?farm_business_id=farm-1')

    const SCOPE: Record<string, string> = {
      FARM_OWNER: 'ALL_FARM', FARM_MANAGER: 'ALL_FARM', SYS_ADMIN: 'ALL_FARM', FIELD_WORKER: 'ASSIGNED_FIELDS', SALES_MANAGER: 'SALES_DATA', ACCOUNT_MANAGER: 'FINANCIAL_DATA', CONSULTANT: 'READ_ONLY',
    }
    const list = region(page, '역할 목록')
    const d = region(page, '역할 상세')
    for (const role of ALL_ROLES) {
      const row = list.getByRole('row').filter({ has: page.getByRole('cell', { name: role, exact: true }) })
      await expect(row).toContainText(SCOPE[role]) // role x data scope
      await expect(row.getByRole('cell').nth(3)).toHaveText(String(SEED_PERMISSIONS[role].length)) // role x permission count
      await row.getByRole('button').click()
      await expect(d.getByText(role, { exact: true })).toBeVisible()
      await expect(d.getByText(new RegExp(`^${SCOPE[role]} \\(`))).toBeVisible()
      const table = d.getByRole('table', { name: '권한 코드' })
      await expect(table.getByRole('row')).toHaveCount(SEED_PERMISSIONS[role].length + 1)
      // The financial codes belong to the roles whose Data Scope allows them; FIELD_WORKER (ASSIGNED_FIELDS) holds none (FR-AUTH-04).
      if (role === 'FIELD_WORKER') await expect(table.getByText(/PROFIT|SALES_VIEW|SETTLEMENT|COST_VIEW/)).toHaveCount(0)
    }
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-AUTH-16-03-E2E: 화면 권한 — SCR-AUTHROLE-01 은 AUTH_ROLE_GRANT(FARM_OWNER·SYS_ADMIN)만; 다른 5개 역할은 직접 URL 차단·요청 없음', async ({ page }) => {
    test.slow() // QA-D-033: the 5-7 role login loop runs inside this one test; triple the budget so parallel load cannot time it out (assertions unchanged)
    for (const role of ALL_ROLES) {
      const p = await page.context().newPage()
      const fake = await installAccountFake(p, { role })
      await login(p, ROLES)
      if (ALLOWED.includes(role)) {
        await expect(p.getByRole('heading', { level: 1, name: '역할/권한 관리' })).toBeVisible()
      } else {
        await expectForbidden(p)
        expect(fake.calls.filter((c) => c.includes('/role-permissions') || c.includes('/role-data-scopes'))).toEqual([])
      }
      await p.close()
    }
  })

  test('TC-FR-AUTH-18-03-E2E: 화면 흐름 — SCR-AUTHROLE-01 (Data Scope 5종 ALL_FARM/ASSIGNED_FIELDS/SALES_DATA/FINANCIAL_DATA/READ_ONLY 와 역할별 매핑 조회)', async ({ page }) => {
    await installAccountFake(page, { role: 'SYS_ADMIN' })
    await login(page, ROLES)
    const scopes = region(page, '데이터 범위 종류')
    for (const s of ['ALL_FARM', 'ASSIGNED_FIELDS', 'SALES_DATA', 'FINANCIAL_DATA', 'READ_ONLY']) {
      await expect(scopes.getByRole('cell', { name: s, exact: true })).toBeVisible()
    }
    await expect(scopes.getByRole('row')).toHaveCount(6)
    // Mapping role -> scope, as the seed (ADR-0041).
    const list = region(page, '역할 목록')
    const expected: Record<string, string> = {
      농장주: 'ALL_FARM', 농장관리자: 'ALL_FARM', 시스템관리자: 'ALL_FARM', 현장작업자: 'ASSIGNED_FIELDS', 판매담당자: 'SALES_DATA', 회계담당자: 'FINANCIAL_DATA', 컨설턴트: 'READ_ONLY',
    }
    for (const [label, scope] of Object.entries(expected)) {
      await expect(list.getByRole('row').filter({ has: page.getByRole('button', { name: label, exact: true }) })).toContainText(scope)
    }
    // SYS_ADMIN opens the user account search from here.
    await expect(page.getByRole('link', { name: '사용자 계정 조회' })).toBeVisible()
  })

  test('TC-FR-AUTH-18-04-E2E: 화면 권한 — Data Scope 매핑 조회도 FARM_OWNER·SYS_ADMIN 만(FIELD_WORKER 포함 다른 역할은 요청 자체를 하지 않음)', async ({ page }) => {
    test.slow() // QA-D-033: the 5-7 role login loop runs inside this one test; triple the budget so parallel load cannot time it out (assertions unchanged)
    for (const role of ALL_ROLES.filter((r) => !ALLOWED.includes(r))) {
      const p = await page.context().newPage()
      const fake = await installAccountFake(p, { role })
      await login(p, ROLES)
      await expectForbidden(p)
      expect(fake.calls.filter((c) => c.includes('/role-data-scopes'))).toEqual([])
      await p.close()
    }
    // A server refusal on an allowed role is explained, never an empty matrix that looks like "no permissions".
    const fake = await installAccountFake(page, { role: 'FARM_OWNER' })
    fake.failNext['GET /role-data-scopes'] = { status: 403, error_code: 'PERMISSION_DENIED', message: '권한이 없습니다' }
    await login(page, ROLES)
    await expect(page.getByRole('alert').filter({ hasText: '역할·권한 정보를 불러오지 못했습니다' })).toBeVisible()
    await expect(page.getByRole('table', { name: '권한 코드' })).toHaveCount(0)
  })
})
