// @trace FR-AUTH-28
// QA-D-031 (WO-111c): the farm representative (FARM_OWNER) issues a temporary password to a member of the same farm on SCR-ACCOUNT-01, tab
// 구성원·역할 (ADR-0091 #3, ADR-0169 #1, ADR-0172 #1/#3). Case TC-FR-AUTH-28-04 part ② (corrected 2026-11-20): FARM_OWNER issues to a member of his own
// farm (shown once); a member who also belongs to another farm and a SYS_ADMIN member are disabled with a reason / refused by the server.
// Other owners are never a target (ADR-0172 #1). No clipboard copy exists (ADR-0172 #3, QA-D-039); the password is nowhere but the dialog.
// MOCK MODE: the API is faked at the network boundary (support/fakeFarmBusiness.ts, POST /users/{id}/password-reset).
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { FARM_1, FARM_2, MEMBER_ID, TEMP_PASSWORD, farm, installFakeFarmBusiness, type FakeMember, type RoleCode } from './support/fakeFarmBusiness'
import { ALL_ROLES, FARM_1_NAME, detail, openAccounts, openTab, selectFarm, spyMoney } from './support/helpers'

const MULTI_ID = '00000000-0000-4000-8000-0000000000c3'
const ADMIN_MEMBER_ID = '00000000-0000-4000-8000-0000000000c4'
const INACTIVE_ID = '00000000-0000-4000-8000-0000000000c5'

const NOW = '2026-11-19T09:00:00+00:00'
const member = (id: string, userId: string, name: string, roleCode: string, status: FakeMember['status'] = 'ACTIVE'): Omit<FakeMember, 'farm_business_id'> => ({
  app_user_id: id,
  user_id: userId,
  display_name: name,
  phone_number: '010-****-7777',
  status,
  roles: [{ user_farm_role_id: `r-${userId}`, role_code: roleCode, status: 'ACTIVE', granted_at: NOW }],
})

async function openMembers(page: Page, role: RoleCode = 'FARM_OWNER', extra: { otherFarmUsers?: string[]; withExtraMembers?: boolean } = {}) {
  const rep = { user_id: 'farmer01', username: '김농부', phone_number: '010-****-5678' }
  const fake = await installFakeFarmBusiness(page, {
    role,
    platformAdmin: role === 'SYS_ADMIN',
    farms: [farm({ farm_business_id: FARM_1, business_name: FARM_1_NAME, representative: rep }), farm({ farm_business_id: FARM_2, business_name: '무안 영농조합 2농장', representative: rep })],
    otherFarmUsers: extra.otherFarmUsers ?? [MULTI_ID],
  })
  if (extra.withExtraMembers !== false) {
    const list = fake.membersOf(FARM_1)
    list.push(
      { farm_business_id: FARM_1, ...member(MULTI_ID, 'multi03', '박다중', 'FARM_MANAGER') },
      { farm_business_id: FARM_1, ...member(ADMIN_MEMBER_ID, 'admin04', '최관리', 'SYS_ADMIN') },
      { farm_business_id: FARM_1, ...member(INACTIVE_ID, 'quit05', '정퇴사', 'FIELD_WORKER', 'INACTIVE') },
    )
  }
  await openAccounts(page)
  await selectFarm(page)
  await openTab(page, '구성원·역할')
  return fake
}

const issueButton = (page: Page, loginId: string) => detail(page).getByRole('button', { name: new RegExp(`\\(${loginId}\\) 임시 비밀번호 발급$`) })
const secretDialog = (page: Page) => page.getByRole('dialog', { name: '임시 비밀번호가 발급되었습니다' })
const confirmDialog = (page: Page) => page.getByRole('dialog', { name: '임시 비밀번호 발급' })

test.describe('SCR-ACCOUNT-01 구성원·역할 탭 — 임시 비밀번호 발급(FARM_OWNER)', () => {
  test('TC-FR-AUTH-28-04-E2E: ② FARM_OWNER 가 자기 농가 구성원에게 임시 비밀번호 발급(1회 표시·복사 버튼 없음·저장소/URL/콘솔 흔적 없음), 다른 농가 소속·SYS_ADMIN·다른 농장주는 발급 불가', async ({ page }) => {
    const money = spyMoney(page)
    const consoleText: string[] = []
    page.on('console', (m) => consoleText.push(m.text()))
    const urls: string[] = []
    page.on('framenavigated', (f) => urls.push(f.url()))
    await page.addInitScript(() => {
      const w = window as unknown as { __clip: string[] }
      w.__clip = []
      try {
        Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: async (t: string) => void w.__clip.push(t) } })
      } catch {
        /* a browser that refuses to redefine it: the no-copy-button assertion still holds */
      }
    })
    const fake = await openMembers(page)
    const p = detail(page)

    // Which members can be a target: an ordinary member of the same farm only; owners and SYS_ADMIN are disabled WITH the reason (ADR-0057/0061).
    await expect(issueButton(page, 'member02')).toBeEnabled()
    await expect(issueButton(page, 'multi03')).toBeEnabled() // "also in another farm" is not in the member list: the server judges (below)
    for (const owner of ['owner02', 'farmer01']) {
      await expect(issueButton(page, owner)).toBeDisabled()
    }
    await expect(p.getByText('농장주(대표자 포함)에게는 발급할 수 없습니다').first()).toBeVisible()
    await expect(issueButton(page, 'admin04')).toBeDisabled()
    await expect(p.getByText('시스템 관리자 계정에는 발급할 수 없습니다')).toBeVisible()
    await expect(issueButton(page, 'quit05')).toBeDisabled()
    await expect(p.getByText('활동 중인 구성원에게만 발급할 수 있습니다')).toBeVisible()
    await expect(issueButton(page, 'owner02')).toHaveAccessibleDescription(/농장주\(대표자 포함\)에게는 발급할 수 없습니다/)
    expect(await seriousA11yViolations(page)).toEqual([])

    // Confirmation first: cancel sends nothing.
    await issueButton(page, 'member02').click()
    await expect(confirmDialog(page)).toContainText('member02')
    await expect(confirmDialog(page)).toContainText('기존 비밀번호와 로그인 세션이 모두 무효')
    await confirmDialog(page).getByRole('button', { name: '취소' }).click()
    await expect(confirmDialog(page)).toHaveCount(0)
    expect(fake.calls.filter((c) => c.endsWith('/password-reset'))).toEqual([])

    // Issue: shown ONCE, selectable text, no copy button anywhere, nothing stored.
    await issueButton(page, 'member02').click()
    await confirmDialog(page).getByRole('button', { name: '발급', exact: true }).click()
    await expect(secretDialog(page)).toBeVisible()
    await expect(secretDialog(page)).toContainText(TEMP_PASSWORD)
    await expect(secretDialog(page)).toContainText('다시 볼 수 없습니다')
    await expect(page.getByRole('button', { name: /복사|copy/i })).toHaveCount(0)
    expect(fake.issued).toEqual([MEMBER_ID])
    expect(fake.writes.find((w) => w.call.endsWith('/password-reset'))?.body).toEqual({}) // no body: the server makes the password
    expect(await seriousA11yViolations(page)).toEqual([]) // with the dialog open
    const stored = await page.evaluate(() => JSON.stringify({ l: { ...localStorage }, s: { ...sessionStorage }, c: document.cookie, u: location.href }))
    expect(stored).not.toContain(TEMP_PASSWORD)

    // Closing removes it from the DOM for good; re-reading the list or switching tabs does not bring it back.
    await secretDialog(page).getByRole('button', { name: '닫기' }).click()
    await expect(secretDialog(page)).toHaveCount(0)
    expect(await page.content()).not.toContain(TEMP_PASSWORD)
    await openTab(page, '계정 정보')
    await openTab(page, '구성원·역할')
    expect(await page.content()).not.toContain(TEMP_PASSWORD)
    expect(await page.evaluate(() => (window as unknown as { __clip: string[] }).__clip)).toEqual([])
    expect(consoleText.join('\n')).not.toContain(TEMP_PASSWORD)
    expect(urls.join('\n')).not.toContain(TEMP_PASSWORD)

    // A member who also belongs to another farm: the server refuses (403) and the text says who can receive one; no password is shown.
    await issueButton(page, 'multi03').click()
    await confirmDialog(page).getByRole('button', { name: '발급', exact: true }).click()
    await expect(p.getByRole('alert').filter({ hasText: '다른 농가에도 소속된 구성원' })).toBeVisible()
    await expect(secretDialog(page)).toHaveCount(0)
    expect(fake.issued).toEqual([MEMBER_ID])

    // Another failure of the server (409 inactive) is explained too, and a network-level failure is a plain retry text.
    fake.failNext = { status: 409, body: { error_code: 'INVALID_STATE_TRANSITION', message: '비활성 계정', field_errors: [], correlation_id: 'c' } }
    await issueButton(page, 'member02').click()
    await confirmDialog(page).getByRole('button', { name: '발급', exact: true }).click()
    await expect(p.getByRole('alert').filter({ hasText: '활동 중이 아닌 계정에는 임시 비밀번호를 발급할 수 없습니다' })).toBeVisible()

    expect(money).toEqual([]) // price / payment / profit are never requested here
    expect(consoleText.join('\n')).not.toContain(TEMP_PASSWORD)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('supplement: Esc closes the one-time dialog and the password is gone (focus returns to the page)', async ({ page }) => {
    test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
    await openMembers(page, 'FARM_OWNER', { withExtraMembers: false })
    await issueButton(page, 'member02').click()
    await confirmDialog(page).getByRole('button', { name: '발급', exact: true }).click()
    await expect(secretDialog(page)).toContainText(TEMP_PASSWORD)
    await page.keyboard.press('Escape')
    await expect(secretDialog(page)).toHaveCount(0)
    expect(await page.content()).not.toContain(TEMP_PASSWORD)
  })

  // Who sees the button: only the representative path (ACCOUNT_PASSWORD_RESET in THIS farm, not the platform administrator, who uses SCR-ACCOUNT-06).
  for (const role of ALL_ROLES) {
    test(`supplement: 임시 비밀번호 발급 버튼 노출 — ${role}`, async ({ page }) => {
      const opens = role === 'FARM_OWNER' || role === 'SYS_ADMIN' || role === 'ACCOUNT_MANAGER'
      const rep = { user_id: 'owner02', username: '이대표', phone_number: '010-****-5678' }
      const fake = await installFakeFarmBusiness(page, {
        role,
        platformAdmin: role === 'SYS_ADMIN',
        farms: [farm({ farm_business_id: FARM_1, business_name: FARM_1_NAME, representative: rep })],
      })
      await openAccounts(page)
      if (!opens) {
        await expect(page).toHaveURL(/\/forbidden/)
        expect(fake.calls.filter((c) => c.endsWith('/password-reset'))).toEqual([])
        return
      }
      await selectFarm(page)
      if (role === 'ACCOUNT_MANAGER') {
        await expect(detail(page).getByRole('tab', { name: '구성원·역할' })).toHaveCount(0) // no member list at all (AUTH_ROLE_GRANT)
        return
      }
      await openTab(page, '구성원·역할')
      await expect(detail(page).getByRole('list', { name: '구성원·역할 목록' })).toBeVisible()
      const buttons = detail(page).getByRole('button', { name: /임시 비밀번호 발급$/ })
      if (role === 'FARM_OWNER') await expect(buttons.first()).toBeVisible()
      else await expect(buttons).toHaveCount(0) // the platform SYS_ADMIN issues on SCR-ACCOUNT-06 (to representatives)
      expect(await seriousA11yViolations(page)).toEqual([])
    })
  }
})
