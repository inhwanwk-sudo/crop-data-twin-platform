// @trace FR-MENU-01
// SCR-MENU-01 + Sidebar against the REAL backend (WO-009 nav_menu API, WO-003 auth, WO-004 authz) in a throwaway
// dev schema. Not matched by the default `*.spec.ts` pattern; run with a config whose testMatch is `**/*.real.ts`
// (RESULT-WO-010 gives the command). Users come from the E2E_USERS_JSON env var (throwaway users of the dev schema, never committed):
// {"users": {"FARM_OWNER": {"user_id","password"}, "SYS_ADMIN": {...}, "FARM_MANAGER": {...}, "FIELD_WORKER": {...}}}
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'
import { expandAllGroups, sidebar, sidebarLeaves } from '../support/helpers'
import { SEEDED_SUBMENUS, W1_SNAPSHOT, expectedGroupCount, expectedLeafCount } from '../support/sidebarRule'

declare const process: { env: Record<string, string | undefined> }
type Creds = { user_id: string; password: string }
const users = (): Record<string, Creds> => JSON.parse(process.env.E2E_USERS_JSON ?? '{"users":{}}').users

async function loginAs(page: Page, role: string, redirect: string) {
  const c = users()[role]
  await page.goto(`/login?redirect=${encodeURIComponent(redirect)}`)
  await page.getByLabel('사용자 ID').fill(c.user_id)
  await page.getByLabel('비밀번호', { exact: true }).fill(c.password)
  await page.getByRole('button', { name: '로그인' }).click()
  await expect(page).not.toHaveURL(/\/login/)
}

for (const role of ['FARM_OWNER', 'SYS_ADMIN']) {
  test(`TC-FR-MENU-01-11-E2E (real API): ${role} 등록 → 수정 → 사용중지, Sidebar 반영`, async ({ page }) => {
    await loginAs(page, role, '/settings/menu')
    await expect(page.getByRole('heading', { level: 1, name: '메뉴 관리' })).toBeVisible()
    await expect(page.getByRole('row').filter({ has: page.getByRole('button', { name: /수정/ }) })).toHaveCount(7)

    const name = `실연동${role.slice(0, 2)}${Date.now() % 100000}`
    await page.getByRole('tab', { name: '하위메뉴 관리' }).click()
    await page.getByRole('button', { name: '하위메뉴 등록' }).click()
    await page.getByLabel('소속 그룹').selectOption({ label: '설정' })
    await page.getByLabel('하위메뉴명').fill(name)
    await page.getByLabel('연결 Screen 접두사').fill('SCR-REALTEST')
    await page.getByLabel('정렬순서').fill('90')
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.getByRole('status')).toContainText('등록했습니다')
    await expect(page.getByRole('row', { name })).toBeVisible()

    // Server-side duplicate check is shown under the field.
    await page.getByRole('button', { name: '하위메뉴 등록' }).click()
    await page.getByLabel('소속 그룹').selectOption({ label: '설정' })
    await page.getByLabel('하위메뉴명').fill(name)
    await page.getByLabel('정렬순서').fill('91')
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.getByLabel('하위메뉴명')).toHaveAttribute('aria-invalid', 'true')
    await page.getByRole('button', { name: '취소', exact: true }).click()

    await page.getByRole('row', { name }).getByRole('button', { name: /수정/ }).click()
    await page.getByLabel('정렬순서').fill('95')
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.getByRole('status')).toContainText('수정했습니다')
    await expect(page.getByRole('row', { name })).toContainText('95')

    await expandAllGroups(page)
    await expect(sidebar(page).getByText(name)).toBeVisible() // appears in the Sidebar as a "not built yet" entry

    await page.getByRole('row', { name }).getByRole('button', { name: /더보기/ }).click()
    await page.getByRole('menuitem', { name: '사용중지' }).click()
    const dialog = page.getByRole('dialog', { name: /사용중지/ })
    await dialog.getByRole('button', { name: '사용중지' }).click()
    await expect(dialog.getByLabel('사유')).toHaveAttribute('aria-invalid', 'true')
    await dialog.getByLabel('사유').fill('실연동 검증 종료')
    await dialog.getByRole('button', { name: '사용중지' }).click()
    await expect(page.getByRole('status')).toContainText('사용중지했습니다')
    await expect(page.getByRole('row', { name })).toHaveCount(0)
    await expandAllGroups(page)
    await expect(sidebar(page).getByText(name)).toHaveCount(0)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

}

for (const role of ['FARM_MANAGER', 'FIELD_WORKER']) {
  test(`TC-FR-MENU-01-12-E2E (real API): ${role} 메뉴 관리 비노출 + URL 직접 진입 차단`, async ({ page }) => {
    await loginAs(page, role, '/settings/menu')
    await expect(page).toHaveURL(/\/forbidden/)
    await expect(page.getByRole('heading', { level: 1, name: '접근 권한이 없습니다' })).toBeVisible()
    await expandAllGroups(page)
    await expect(sidebar(page).getByText('메뉴 관리')).toHaveCount(0)
    await expect(sidebar(page).getByRole('button', { name: '설정' })).toHaveCount(0)
    await expect(sidebarLeaves(page)).toHaveCount(expectedLeafCount(role)) // 26 minus the screens this role lacks the route permission for (rule, QA-D-034)
    expect(await seriousA11yViolations(page)).toEqual([])
  })
}

// TC-FR-MENU-01-15 (corrected 2026-11-20, QA-D-034): visible sub-menus = seeded 26 - sub-menus whose screen route needs a permission the role
// lacks; a group emptied that way disappears. The W1 snapshot (FARM_OWNER 25, SYS_ADMIN 24, FARM_MANAGER 22, FIELD_WORKER 22) is checked too.
for (const role of ['FARM_OWNER', 'SYS_ADMIN', 'FARM_MANAGER', 'FIELD_WORKER']) {
  test(`TC-FR-MENU-01-15-E2E (real API): ${role} Sidebar 하위 메뉴 수 = 시드 26 - 권한 없는 화면 항목`, async ({ page }) => {
    const served: number[] = []
    page.on('response', async (r) => {
      if (r.request().method() === 'GET' && /\/api\/v1\/nav-menu-items$/.test(r.url()) && r.ok()) {
        const body = (await r.json()) as { items: Array<{ children: unknown[] }> }
        served.push(body.items.reduce((n, g) => n + g.children.length, 0))
      }
    })
    await loginAs(page, role, '/forbidden')
    await expandAllGroups(page)
    const expected = expectedLeafCount(role)
    expect(expected).toBe(W1_SNAPSHOT[role])
    await expect(sidebar(page).locator('button[aria-expanded]')).toHaveCount(expectedGroupCount(role))
    await expect(sidebarLeaves(page)).toHaveCount(expected)
    expect(served[0]).toBe(SEEDED_SUBMENUS) // the real GET /nav-menu-items answer is not permission-filtered (earlier tests only add/deactivate their own row)
    if (role !== 'SYS_ADMIN') await expect(sidebar(page).getByText('OTP 발송 사업자')).toHaveCount(0)
    else await expect(sidebar(page).getByText('OTP 발송 사업자')).toHaveCount(1)
  })
}
