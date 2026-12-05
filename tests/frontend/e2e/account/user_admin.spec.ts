// @trace FR-AUTH-28 FR-AUTH-29
// SCR-ACCOUNT-06 (사용자 계정 관리, PC, SYS_ADMIN only): search, temporary password (shown once), unlock; plus the forced
// password change screen after a temporary-password login (ADR-0165). MOCK MODE: the account APIs and /auth/me are faked at
// the network boundary (support/fakeAccount.ts); the temporary-password login is the in-repo mock user temp01/temppass1.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { SHELL_LANDING, login } from '../menu/support/helpers'
import { U_INACTIVE, U_LOCKED, U_OWNER, installAccountFake } from './support/fakeAccount'
import { ALL_ROLES, PASSWORD_CHANGE, USERS, expectForbidden, goViaSidebar, loginAs } from './support/helpers'

const region = (page: Page, name: string) => page.getByRole('region', { name })

async function search(page: Page, fields: { userId?: string; username?: string; phone?: string }) {
  if (fields.userId !== undefined) await page.getByLabel('사용자ID', { exact: true }).fill(fields.userId)
  if (fields.username !== undefined) await page.getByLabel('사용자이름', { exact: true }).fill(fields.username)
  if (fields.phone !== undefined) await page.getByLabel('휴대폰번호', { exact: true }).fill(fields.phone)
  await page.getByRole('button', { name: '조회', exact: true }).click()
}

async function openUsers(page: Page, role: 'SYS_ADMIN' = 'SYS_ADMIN') {
  const fake = await installAccountFake(page, { role })
  await login(page, SHELL_LANDING)
  await goViaSidebar(page, '기준정보관리', '사용자·권한')
  await page.getByRole('link', { name: '사용자 계정 조회' }).click()
  await expect(page).toHaveURL(/\/admin\/users$/)
  return fake
}

test.describe('SCR-ACCOUNT-06 사용자 계정 관리', () => {
  test('TC-FR-AUTH-29-03-E2E: 화면 흐름 — SCR-ACCOUNT-06 (Sidebar 사용자·권한 → 사용자 계정 → 조건 조회 → 상세, 전화번호 마스킹, 농가 미지정 호출)', async ({ page }) => {
    const fake = await openUsers(page)
    await expect(page.getByRole('heading', { level: 1, name: '사용자 계정 관리' })).toBeVisible()
    // Before searching: guidance, the search button is disabled with a reason, nothing is requested (no "list everybody").
    await expect(page.getByText('검색 조건을 입력하세요')).toBeVisible()
    const run = page.getByRole('button', { name: '조회', exact: true })
    await expect(run).toBeDisabled()
    await expect(page.getByText('사용자ID, 사용자이름, 휴대폰번호 중 하나 이상을 입력하세요')).toBeVisible()
    expect(fake.calls.filter((c) => c.startsWith('GET /users'))).toEqual([])
    await expect(page.getByRole('region', { name: '사용자 상세' })).toHaveCount(0)

    // Search by user id (partial match): only the filled condition is sent, never a farm id (SYS_ADMIN global call).
    await search(page, { userId: 'lock' })
    const results = region(page, '검색 결과')
    for (const h of ['사용자ID', '사용자이름', '휴대폰번호', '상태']) await expect(results.getByRole('columnheader', { name: h })).toBeAttached()
    await expect(results.getByRole('row', { name: new RegExp(U_LOCKED.user_id) })).toBeVisible()
    await expect(results.getByRole('row', { name: new RegExp(U_OWNER.user_id) })).toHaveCount(0)
    expect(fake.calls.filter((c) => c.startsWith('GET /users'))).toEqual(['GET /users?user_id=lock'])
    // Phone numbers come masked and stay masked.
    await expect(results.getByText('010-****-2222')).toBeVisible()
    expect(await page.content()).not.toMatch(/010-?\d{4}-?2222/)

    // Detail panel: read-only fields from the list response.
    await results.getByRole('button', { name: U_LOCKED.user_id }).click()
    const d = region(page, '사용자 상세')
    await expect(d.getByRole('heading', { level: 2, name: U_LOCKED.user_id })).toBeVisible()
    await expect(d.getByText(U_LOCKED.username)).toBeVisible()
    await expect(d.getByText('잠김', { exact: true })).toBeVisible()
    await expect(d.getByText('010-****-2222')).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])

    // Other conditions and no result.
    await page.getByLabel('사용자ID', { exact: true }).fill('')
    await search(page, { username: '박', phone: '' })
    await expect(results.getByRole('row', { name: new RegExp(U_OWNER.user_id) })).toBeVisible()
    await page.getByLabel('사용자이름', { exact: true }).fill('')
    await search(page, { phone: '010-9999' })
    await expect(page.getByText('검색 결과가 없습니다')).toBeVisible()
    expect(fake.calls).toContain('GET /users?phone_number=010-9999')
    // A server failure is shown, the form stays usable.
    fake.failNext['GET /users'] = { status: 500, error_code: 'INTERNAL_ERROR', message: '서버 오류' }
    await search(page, { phone: '010-9999' })
    await expect(page.getByRole('alert').filter({ hasText: '사용자 목록을 불러오지 못했습니다' })).toBeVisible()
  })

  test('TC-FR-AUTH-29-04-E2E: 화면 권한 — SCR-ACCOUNT-06 은 SYS_ADMIN 만(다른 6개 역할은 진입 링크 비노출, 직접 URL 차단, GET /users 요청 없음)', async ({ page }) => {
    test.slow() // QA-D-033: the 5-7 role login loop runs inside this one test; triple the budget so parallel load cannot time it out (assertions unchanged)
    for (const role of ALL_ROLES) {
      const p = await page.context().newPage()
      const fake = await installAccountFake(p, { role })
      await login(p, USERS)
      if (role === 'SYS_ADMIN') {
        await expect(p.getByRole('heading', { level: 1, name: '사용자 계정 관리' })).toBeVisible()
      } else {
        await expectForbidden(p)
        expect(fake.calls.filter((c) => c.startsWith('GET /users'))).toEqual([])
        // The entry link on SCR-AUTHROLE-01 is for SYS_ADMIN only.
        if (role === 'FARM_OWNER') {
          await goViaSidebar(p, '기준정보관리', '사용자·권한')
          await expect(p.getByRole('link', { name: '사용자 계정 조회' })).toHaveCount(0)
        }
      }
      await p.close()
    }
  })

  test('TC-FR-AUTH-28-04-E2E: 화면 흐름 — SCR-ACCOUNT-06 임시 비밀번호 발급(1회 표시)·잠금 해제 → 임시 비밀번호 로그인 → 비밀번호 변경 → 재로그인 (대상 화면 확정: SCR-ACCOUNT-06 + 비밀번호 변경 화면)', async ({ page }) => {
    const fake = await openUsers(page)
    await search(page, { userId: 'o' })
    await region(page, '검색 결과').getByRole('button', { name: U_OWNER.user_id }).click()
    const d = region(page, '사용자 상세')
    await expect(d.getByRole('button', { name: '임시 비밀번호 발급' })).toBeEnabled()

    // Issue: confirmation first (sessions are revoked), then the password is shown once.
    await d.getByRole('button', { name: '임시 비밀번호 발급' }).click()
    const confirm = page.getByRole('dialog', { name: '임시 비밀번호 발급' })
    await expect(confirm).toContainText('기존 비밀번호와 로그인 세션이 모두 무효')
    expect(fake.calls.filter((c) => c.includes('password-reset'))).toEqual([])
    await confirm.getByRole('button', { name: '취소' }).click()
    expect(fake.calls.filter((c) => c.includes('password-reset'))).toEqual([])
    await d.getByRole('button', { name: '임시 비밀번호 발급' }).click()
    await page.getByRole('dialog', { name: '임시 비밀번호 발급' }).getByRole('button', { name: '발급', exact: true }).click()
    const shown = page.getByRole('dialog', { name: '임시 비밀번호가 발급되었습니다' })
    await expect(shown.getByText('TempPass1234')).toBeVisible()
    await expect(shown).toContainText('이 창을 닫으면 다시 볼 수 없습니다')
    expect(fake.bodies['POST /users/{id}/password-reset']).toHaveLength(1)
    await shown.getByRole('button', { name: '닫기' }).click()
    await expect(page.getByText('TempPass1234')).toHaveCount(0)
    expect(await page.content()).not.toContain('TempPass1234') // gone from the DOM, not retrievable again
    expect(await page.evaluate(() => JSON.stringify({ ...localStorage, ...sessionStorage }))).not.toContain('TempPass1234')

    // Unlock: only for a locked account (disabled with a reason otherwise); the row turns normal.
    await region(page, '검색 결과').getByRole('button', { name: U_OWNER.user_id }).click()
    await expect(d.getByRole('button', { name: '잠금 해제' })).toBeDisabled()
    await expect(d.getByText('잠겨 있지 않은 계정입니다')).toBeVisible()
    await page.getByLabel('사용자ID', { exact: true }).fill('lock')
    await page.getByRole('button', { name: '조회', exact: true }).click()
    await region(page, '검색 결과').getByRole('button', { name: U_LOCKED.user_id }).click()
    await d.getByRole('button', { name: '잠금 해제' }).click()
    await expect(page.getByRole('status').filter({ hasText: '잠금을 해제했습니다' })).toBeVisible()
    await expect(d.getByRole('button', { name: '잠금 해제' })).toBeDisabled()
    await expect(d.getByText('정상', { exact: true })).toBeVisible()
    expect(fake.calls.some((c) => c.startsWith('POST /admin/users/') && c.endsWith('/unlock'))).toBe(true)

    // Temporary-password login: every route leads to the change screen (outside the shell) until it is changed.
    await page.getByRole('banner').getByRole('button', { name: '로그아웃' }).click()
    await loginAs(page, 'temp01', 'temppass1')
    await expect(page).toHaveURL(new RegExp(`${PASSWORD_CHANGE}$`))
    await expect(page.getByRole('heading', { level: 1, name: '비밀번호 변경' })).toBeVisible()
    await expect(page.getByText('임시 비밀번호로 로그인했습니다. 비밀번호를 변경해야 다른 화면을 사용할 수 있습니다')).toBeVisible()
    await expect(page.locator('nav')).toHaveCount(0)
    await page.evaluate(() => {
      history.pushState({}, '', '/')
      window.dispatchEvent(new PopStateEvent('popstate'))
    })
    await expect(page).toHaveURL(new RegExp(`${PASSWORD_CHANGE}$`))
    await page.evaluate(() => {
      history.pushState({}, '', '/admin/users')
      window.dispatchEvent(new PopStateEvent('popstate'))
    })
    await expect(page).toHaveURL(new RegExp(`${PASSWORD_CHANGE}$`))

    const save = page.getByRole('button', { name: '비밀번호 변경', exact: true })
    await expect(save).toBeDisabled()
    await page.getByLabel('현재 비밀번호', { exact: true }).fill('wrong-password')
    await page.getByLabel('새 비밀번호', { exact: true }).fill('short')
    await page.getByLabel('새 비밀번호', { exact: true }).blur()
    await expect(page.getByText('새 비밀번호는 8자 이상 입력해 주세요')).toBeVisible()
    await page.getByLabel('새 비밀번호', { exact: true }).fill('brand-new-pass1')
    await save.click()
    await expect(page.getByText('현재 비밀번호가 맞지 않습니다')).toBeVisible()
    await page.getByLabel('현재 비밀번호', { exact: true }).fill('TempPass1234')
    await page.getByLabel('새 비밀번호', { exact: true }).fill('TempPass1234')
    await page.getByLabel('새 비밀번호', { exact: true }).blur()
    await expect(page.getByText('새 비밀번호는 현재 비밀번호와 달라야 합니다')).toBeVisible()
    await expect(save).toBeDisabled() // the same password is never sent
    expect(await seriousA11yViolations(page)).toEqual([])
    await page.getByLabel('새 비밀번호', { exact: true }).fill('brand-new-pass1')
    await save.click()
    // 204: all refresh tokens are revoked server-side, the client signs in again.
    await expect(page).toHaveURL(/\/login/)
    await expect(page.getByText('비밀번호가 변경되었습니다. 새 비밀번호로 다시 로그인해 주세요')).toBeVisible()
    expect(fake.bodies['POST /auth/password/change'].at(-1)).toEqual({ current_password: 'TempPass1234', new_password: 'brand-new-pass1' })
    await loginAs(page, 'farmer01', 'password1')
    await expect(page).not.toHaveURL(/\/(login|password-change)/)
  })

  test('TC-FR-AUTH-28-05-E2E: 화면 권한 — 임시 비밀번호 발급·잠금 해제는 SYS_ADMIN 화면에서만(다른 6개 역할 차단), 불가한 대상은 비활성+사유, 서버 거부(403)는 사유 안내', async ({ page }) => {
    test.slow() // QA-D-033: the 5-7 role login loop runs inside this one test; triple the budget so parallel load cannot time it out (assertions unchanged)
    for (const role of ALL_ROLES.filter((r) => r !== 'SYS_ADMIN')) {
      const p = await page.context().newPage()
      const fake = await installAccountFake(p, { role })
      await login(p, USERS)
      await expectForbidden(p)
      expect(fake.calls.filter((c) => c.includes('password-reset') || c.includes('/unlock'))).toEqual([])
      await p.close()
    }
    const fake = await openUsers(page)
    await search(page, { userId: '0' }) // quit0003 (inactive)
    await region(page, '검색 결과').getByRole('button', { name: U_INACTIVE.user_id }).click()
    const d = region(page, '사용자 상세')
    await expect(d.getByRole('button', { name: '임시 비밀번호 발급' })).toBeDisabled()
    await expect(d.getByText('비활성 계정에는 임시 비밀번호를 발급할 수 없습니다')).toBeVisible()
    await expect(d.getByRole('button', { name: '잠금 해제' })).toBeDisabled()
    // Not a farm representative: the server answers 403 and the screen explains who can receive a temporary password.
    await page.getByLabel('사용자ID', { exact: true }).fill('owner')
    await page.getByRole('button', { name: '조회', exact: true }).click()
    await region(page, '검색 결과').getByRole('button', { name: U_OWNER.user_id }).click()
    fake.failNext['POST /users/{id}/password-reset'] = { status: 403, error_code: 'PERMISSION_DENIED', message: '접근 권한이 없습니다' }
    await d.getByRole('button', { name: '임시 비밀번호 발급' }).click()
    await page.getByRole('dialog', { name: '임시 비밀번호 발급' }).getByRole('button', { name: '발급', exact: true }).click()
    await expect(page.getByRole('alert').filter({ hasText: '이 계정에는 임시 비밀번호를 발급할 수 없습니다' })).toBeVisible()
    await expect(page.getByRole('alert').filter({ hasText: '농가 대표자' })).toBeVisible()
    await expect(page.getByText('TempPass1234')).toHaveCount(0)
  })
})
