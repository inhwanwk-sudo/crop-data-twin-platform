// @trace FR-AUTH-13 FR-AUTH-04 FR-MENU-01
// WO-010b: GET /auth/me against the REAL backend (WO-003b, ADR-0162) in a throwaway dev schema. Supporting evidence,
// no TC-ID claimed. Run with frontend/playwright.real.config.ts; users come from E2E_USERS_JSON (throwaway users of the
// dev schema, passed only through the process environment, never written to a file):
// {"users": {"OWNER": {"user_id","password"}, "WORKER": {...}, "NOAFF": {...}, "MULTI": {...}, "CONSULT": {...}}}
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../support/a11y'

declare const process: { env: Record<string, string | undefined> }
type Creds = { user_id: string; password: string }
const users = (): Record<string, Creds> => JSON.parse(process.env.E2E_USERS_JSON ?? '{"users":{}}').users

async function loginAs(page: Page, who: string, redirect?: string) {
  const c = users()[who]
  if (!c) throw new Error(`E2E_USERS_JSON has no user ${who}`)
  await page.goto(redirect ? `/login?redirect=${encodeURIComponent(redirect)}` : '/login')
  await page.getByLabel('사용자 ID').fill(c.user_id)
  await page.getByLabel('비밀번호', { exact: true }).fill(c.password)
  await page.getByRole('button', { name: '로그인' }).click()
  await expect(page).not.toHaveURL(/\/login/)
}
const nav = (page: Page) => page.getByRole('navigation', { name: '주 메뉴' })

test('real /auth/me: FARM_OWNER lands on the home page inside the shell and sees 설정 > 메뉴 관리', async ({ page }) => {
  const bodies: Array<{ status: number; body: Record<string, unknown> }> = []
  page.on('response', async (r) => {
    if (r.url().endsWith('/api/v1/auth/me')) bodies.push({ status: r.status(), body: (await r.json()) as Record<string, unknown> })
  })
  await loginAs(page, 'OWNER')
  await expect(page).toHaveURL(/\/$/)
  await expect(nav(page)).toBeVisible()
  await expect(page.getByRole('banner')).toContainText('로그아웃')
  await nav(page).getByRole('button', { name: '설정' }).click()
  await expect(nav(page).getByRole('link', { name: '메뉴 관리' })).toBeVisible()
  expect(bodies).toHaveLength(1)
  expect(bodies[0].status).toBe(200)
  expect(Object.keys(bodies[0].body).sort()).toEqual(['memberships', 'user'])
  const text = JSON.stringify(bodies[0].body)
  expect(text).not.toMatch(/"(password|password_hash|access_token|refresh_token|unit_price)"|판매단가/i) // permission NAMES only
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real /auth/me: FIELD_WORKER has no 설정 group and a direct /settings/menu entry ends on the forbidden screen', async ({ page }) => {
  await loginAs(page, 'WORKER', '/settings/menu')
  await expect(page).toHaveURL(/\/forbidden/)
  await expect(page.getByRole('heading', { level: 1, name: '접근 권한이 없습니다' })).toBeVisible()
  await expect(nav(page).getByRole('button', { name: '설정' })).toHaveCount(0)
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real /auth/me: a user without any farm sees the no-affiliation explanation and no menu', async ({ page }) => {
  await loginAs(page, 'NOAFF')
  await expect(page.getByRole('heading', { level: 1, name: '소속된 농가가 없습니다' })).toBeVisible()
  await expect(nav(page)).toHaveCount(0)
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real /auth/me: two farms with different roles - the selector switches the permissions in force', async ({ page }) => {
  await loginAs(page, 'MULTI')
  const select = page.getByLabel('농가 선택')
  await expect(select).toBeVisible()
  const options = await select.locator('option').allTextContents()
  expect(options).toHaveLength(2)
  let withSettings = 0
  for (const label of options) {
    await select.selectOption({ label })
    await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => r(null)))) // let the Sidebar re-render
    const n = await nav(page).getByRole('button', { name: '설정' }).count()
    withSettings += n
  }
  expect(withSettings).toBe(1) // owner in exactly one of the two farms
})

test('real /auth/me: CONSULTANT follows the server list (READ_ONLY, no 설정)', async ({ page }) => {
  await loginAs(page, 'CONSULT')
  await expect(nav(page)).toBeVisible()
  await expect(nav(page).getByRole('button', { name: '설정' })).toHaveCount(0)
})
