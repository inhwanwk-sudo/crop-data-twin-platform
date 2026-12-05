// WO-008b: login against the REAL backend (/api/v1/auth/*, WO-003, ADR-0160/0161) in a throwaway dev schema.
// No FR/TC claimed (foundation). Run with frontend/playwright.real.config.ts; credentials come from env vars.
import { test, expect } from '@playwright/test'

declare const process: { env: Record<string, string | undefined> }
const USER = process.env.E2E_USER_ID ?? ''
const PASS = process.env.E2E_PASSWORD ?? ''

test.beforeAll(() => {
  if (!USER || !PASS) throw new Error('E2E_USER_ID and E2E_PASSWORD must be set for the real-backend run')
})

async function fill(page: import('@playwright/test').Page, id: string, pw: string) {
  await page.getByLabel('사용자 ID').fill(id)
  await page.getByLabel('비밀번호', { exact: true }).fill(pw)
}

test('real backend: wrong password shows the fixed 401 sentence and stays on /login', async ({ page }) => {
  await page.goto('/login')
  await fill(page, USER, 'definitely-wrong-1')
  await page.getByRole('button', { name: '로그인' }).click()
  await expect(page.getByRole('alert')).toHaveText('사용자 ID 또는 비밀번호가 맞지 않습니다')
  await expect(page).toHaveURL(/\/login/)
})

test('real backend: login succeeds with the ADR-0161 body and leaves /login; reload ends the in-memory session', async ({ page }) => {
  const responses: Array<{ status: number; body: Record<string, unknown> }> = []
  page.on('response', async (r) => {
    if (r.url().endsWith('/api/v1/auth/login') && r.request().method() === 'POST') {
      responses.push({ status: r.status(), body: (await r.json()) as Record<string, unknown> })
    }
  })
  await page.goto('/login')
  await fill(page, USER, PASS)
  await page.getByRole('button', { name: '로그인' }).click()
  await expect(page).not.toHaveURL(/\/login/)
  expect(responses).toHaveLength(1)
  expect(responses[0].status).toBe(200)
  expect(Object.keys(responses[0].body).sort()).toEqual(['access_token', 'expires_in', 'refresh_token', 'token_type'])
  expect(responses[0].body.token_type).toBe('Bearer')
  expect(responses[0].body.expires_in).toBe(900)
  const stored = await page.evaluate(() => JSON.stringify([{ ...localStorage }, { ...sessionStorage }]))
  // vue-router keeps its own scroll-position key in sessionStorage; tokens must not be stored anywhere.
  expect(stored).not.toContain(String(responses[0].body.access_token))
  expect(stored).not.toContain(String(responses[0].body.refresh_token))
  await page.reload()
  await expect(page).toHaveURL(/\/login/)
})
