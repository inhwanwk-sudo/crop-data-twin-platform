// @trace FR-AUTH-13
// SCR-COMMON-01 (로그인) finishing for W1: login success is not access to a farm (no-affiliation notice with the invitation
// guidance), the forced password change after a temporary-password login, direct-URL guards. MOCK MODE: /auth/me and the nav menu
// are faked at the network boundary; login uses the in-repo mock auth adapter.
import { test, expect } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { SHELL_LANDING, login, openSidebar } from '../menu/support/helpers'
import { installFakeBackend } from '../menu/support/fakeBackend'
import { installAccountFake } from '../account/support/fakeAccount'
import { PASSWORD_CHANGE, ROLES, expectForbidden, loginAs } from '../account/support/helpers'

test.describe('SCR-COMMON-01 로그인', () => {
  test('TC-FR-AUTH-13-07-E2E: 화면 흐름 — SCR-COMMON-01 (로그인 → 소속 있으면 홈·Sidebar, 소속 없으면 초대 안내, 임시 비밀번호는 변경 화면; 대상 화면 확정: SCR-COMMON-01)', async ({ page }) => {
    test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
    // Authentication, affiliation and authorization are separate: a successful login with no affiliation grants no farm screen.
    await installFakeBackend(page, { role: 'FARM_OWNER', memberships: [] })
    await login(page, ROLES)
    await expect(page.getByRole('heading', { level: 1, name: '소속된 농가가 없습니다' })).toBeVisible()
    await expect(page.getByText('받은 초대 링크를 열어 초대를 수락해 주세요')).toBeVisible()
    await expect(page.getByText('초대는 발송 후 6일 동안 유효합니다')).toBeVisible()
    await expect(page.getByText('초대를 받지 못했다면 농가 대표자(농장주)에게 초대를 요청해 주세요')).toBeVisible()
    await expect(page.getByRole('navigation', { name: '주 메뉴' })).toHaveCount(0)
    await expect(page.getByRole('heading', { level: 1, name: '역할/권한 관리' })).toHaveCount(0)
    expect(await seriousA11yViolations(page)).toEqual([])
    await page.getByRole('banner').getByRole('button', { name: '로그아웃' }).click()
    await expect(page).toHaveURL(/\/login/)
    // The sign-up entry sits next to the login button, always shown.
    await expect(page.getByRole('link', { name: '회원가입' })).toBeVisible()

    // With an affiliation the user lands inside the shell.
    const p2 = await page.context().newPage()
    await installFakeBackend(p2, { role: 'FARM_MANAGER' })
    await login(p2, SHELL_LANDING)
    await openSidebar(p2)
    await expect(p2.getByRole('heading', { name: '소속된 농가가 없습니다' })).toHaveCount(0)
    // A logged-in user opening /login is sent home.
    await p2.evaluate(() => {
      history.pushState({}, '', '/login')
      window.dispatchEvent(new PopStateEvent('popstate'))
    })
    await expect(p2).not.toHaveURL(/\/login/)
    await p2.close()

    // Temporary password: login succeeds but the only reachable screen is the password change.
    await installFakeBackend(page, { role: 'FARM_OWNER' })
    await loginAs(page, 'temp01', 'temppass1', ROLES)
    await expect(page).toHaveURL(new RegExp(`${PASSWORD_CHANGE}$`))
    await expect(page.getByRole('heading', { level: 1, name: '비밀번호 변경' })).toBeVisible()
  })

  test('TC-FR-AUTH-13-08-E2E: 화면 권한 — 로그인 성공은 농가 데이터 접근권한이 아니다(비로그인 직접 URL은 로그인으로, 권한 없는 역할은 차단)', async ({ page }) => {
    test.slow() // QA-D-033: multi-role login loop inside one test; triple the budget so parallel load cannot time it out (assertions unchanged)
    // Anonymous: protected URL -> login with redirect, and the target opens after login.
    const fake = (await installAccountFake(page, { role: 'FARM_OWNER' })).base
    await page.goto(ROLES)
    await expect(page).toHaveURL(/\/login\?redirect=(%2F|\/)authority(%2F|\/)roles/)
    expect(fake.calls).not.toContain('GET /auth/me')
    // The same screen, different roles after login: FARM_OWNER gets in, FIELD_WORKER/CONSULTANT/SALES_MANAGER do not.
    for (const role of ['FARM_OWNER', 'FIELD_WORKER', 'CONSULTANT', 'SALES_MANAGER'] as const) {
      const p = await page.context().newPage()
      await installAccountFake(p, { role })
      await login(p, ROLES)
      if (role === 'FARM_OWNER') {
        await expect(p.getByRole('heading', { level: 1, name: '역할/권한 관리' })).toBeVisible()
      } else {
        await expectForbidden(p)
        await expect(p.getByRole('heading', { level: 1, name: '역할/권한 관리' })).toHaveCount(0)
      }
      await p.close()
    }
    // A user with two farms: the per-farm role decides (FIELD_WORKER in the active farm is not enough for the screen).
    const p = await page.context().newPage()
    await installAccountFake(p, {
      role: 'FIELD_WORKER',
      memberships: [
        { farm_business_id: 'farm-1', farm_name: '가 농장', role_code: 'FIELD_WORKER' },
        { farm_business_id: 'farm-2', farm_name: '나 농장', role_code: 'FARM_OWNER' },
      ],
    })
    await login(p, ROLES)
    await expectForbidden(p)
    await p.close()
  })
})
