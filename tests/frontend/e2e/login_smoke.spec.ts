// WO-008 login smoke (SCR-COMMON-01) in mock-API mode. No FR/TC claimed: names carry no TC- prefix.
import { test, expect } from '@playwright/test'
import { seriousA11yViolations } from '../support/a11y'

const FAIL = '사용자 ID 또는 비밀번호가 맞지 않습니다'

async function fill(page: import('@playwright/test').Page, id: string, pw: string) {
  await page.getByLabel('사용자 ID').fill(id)
  await page.getByLabel('비밀번호', { exact: true }).fill(pw)
}

test.beforeEach(async ({ page }) => {
  await page.goto('/login')
})

test('login screen: no header/menu, CI wordmark, login disabled until valid input', async ({ page }) => {
  await expect(page.getByText('무안지역 영농경영플랫폼')).toBeVisible()
  await expect(page.getByText('Crop Data Twin Platform')).toBeVisible()
  await expect(page.locator('header, nav')).toHaveCount(0)
  const login = page.getByRole('button', { name: '로그인' })
  await expect(login).toBeDisabled()
  await expect(page.getByText('사용자 ID와 비밀번호를 입력하면 로그인할 수 있습니다')).toBeVisible()
  await fill(page, 'farmer01', 'password1')
  await expect(login).toBeEnabled()
})

test('field errors appear under the field on blur and are linked via aria-describedby', async ({ page }) => {
  const id = page.getByLabel('사용자 ID')
  await id.fill('AB')
  await id.blur()
  await expect(id).toHaveAttribute('aria-invalid', 'true')
  const describedBy = await id.getAttribute('aria-describedby')
  expect(describedBy).toBeTruthy()
  await expect(page.locator(`#${describedBy}`)).toContainText('4~20')
})

test('wrong credentials show the fixed sentence (does not reveal account existence)', async ({ page }) => {
  await fill(page, 'farmer01', 'wrongpass1')
  await page.getByRole('button', { name: '로그인' }).click()
  await expect(page.getByRole('alert')).toHaveText(FAIL)
  await expect(page).toHaveURL(/\/login/)
})

test('locked account shows the 15-minute notice and blocks the inputs (423)', async ({ page }) => {
  await fill(page, 'locked01', 'password1')
  await page.getByRole('button', { name: '로그인' }).click()
  await expect(page.getByRole('alert')).toHaveText('계정이 잠겼습니다. 15분 뒤 다시 시도하세요')
  await expect(page.getByLabel('사용자 ID')).toBeDisabled()
  await expect(page.getByLabel('비밀번호', { exact: true })).toBeDisabled()
  await expect(page.getByRole('button', { name: '로그인' })).toBeDisabled()
})

test('rate limited shows the retry-later notice (429)', async ({ page }) => {
  await fill(page, 'ratelimit01', 'password1')
  await page.getByRole('button', { name: '로그인' }).click()
  await expect(page.getByRole('alert')).toHaveText('잠시 후 다시 시도하세요')
})

test('successful login leaves /login and the access token is not persisted in web storage', async ({ page }) => {
  await fill(page, 'farmer01', 'password1')
  await page.getByRole('button', { name: '로그인' }).click()
  await expect(page).not.toHaveURL(/\/login/)
  const stored = await page.evaluate(() => JSON.stringify({ ...localStorage }) + JSON.stringify({ ...sessionStorage }))
  expect(stored).not.toMatch(/token/i)
})

test('anonymous deep link is redirected to /login with the target preserved', async ({ page }) => {
  await page.goto('/')
  await expect(page).toHaveURL(/\/login\?redirect=(%2F|\/)$/)
})

test('password visibility toggle works and exposes pressed state', async ({ page }) => {
  const pw = page.getByLabel('비밀번호', { exact: true })
  const toggle = page.getByRole('button', { name: '비밀번호 표시' })
  await expect(pw).toHaveAttribute('type', 'password')
  await toggle.click()
  await expect(pw).toHaveAttribute('type', 'text')
  await expect(page.getByRole('button', { name: '비밀번호 숨기기' })).toHaveAttribute('aria-pressed', 'true')
})

test('touch targets are at least 44px on the mobile project', async ({ page }, info) => {
  test.skip(info.project.name !== 'mobile-chromium', 'mobile-only rule (spec row 11)')
  for (const loc of [page.getByLabel('사용자 ID'), page.getByLabel('비밀번호', { exact: true }), page.getByRole('button', { name: '로그인' }), page.getByRole('link', { name: '회원가입' })]) {
    const box = await loc.boundingBox()
    expect(box!.height).toBeGreaterThanOrEqual(44)
  }
})

test('no serious/critical axe violations', async ({ page }) => {
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('layout: desktop centers login + sign-up side by side; mobile stacks them', async ({ page }, info) => {
  const login = await page.getByRole('button', { name: '로그인' }).boundingBox()
  const signup = await page.getByRole('link', { name: '회원가입' }).boundingBox()
  if (info.project.name === 'desktop-chromium') {
    expect(Math.abs(login!.y - signup!.y)).toBeLessThan(8)
    expect(signup!.x).toBeGreaterThan(login!.x)
  } else {
    expect(signup!.y).toBeGreaterThan(login!.y + login!.height - 1)
  }
})
