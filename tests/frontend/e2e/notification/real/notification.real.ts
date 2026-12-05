// @trace FR-PLAN-06
// WO-232 (qa, carried over from WO-227; copy of tests/frontend/e2e-real/notification_real.spec.ts run through the QA driver): SCR-NOTIF-01 / SCR-NOTIF-M-02 against the REAL backend (WO-211, qa WO-216) in a throwaway dev schema. Supporting
// evidence, no TC-ID claimed. The browser push API is a stub (no push service is ever called); the server side (list, read,
// push-config, subscription register / list / release) is real. Users come from E2E_USERS_JSON (process environment only), the two
// notifications of WORKER are seeded by the driver; VAPID_PUBLIC_KEY (a public sample key) must be set for the API.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'
import { installBrowserStub, stubState } from '../support/fakeNotif'
import { apiAs } from '../../qa_w2_gate/support/realHelpers'

declare const process: { env: Record<string, string | undefined> }
type Creds = { user_id: string; password: string }
const users = (): Record<string, Creds> => JSON.parse(process.env.E2E_USERS_JSON ?? '{"users":{}}').users

async function loginAs(page: Page, who: string, redirect: string) {
  const c = users()[who]
  if (!c) throw new Error(`E2E_USERS_JSON has no user ${who}`)
  await page.goto(`/login?redirect=${encodeURIComponent(redirect)}`)
  await page.getByLabel('사용자 ID').fill(c.user_id)
  await page.getByLabel('비밀번호', { exact: true }).fill(c.password)
  await page.getByRole('button', { name: '로그인' }).click()
  await expect(page).not.toHaveURL(/\/login/)
}

test('real: 알림함 목록·읽음 처리와 푸시 구독 등록·해제 (FIELD_WORKER)', async ({ page }) => {
  await installBrowserStub(page)
  const seen: string[] = []
  page.on('response', (r) => {
    if (r.url().includes('/api/v1/me/')) seen.push(`${r.request().method()} ${new URL(r.url()).pathname.replace('/api/v1', '')} ${r.status()}`)
  })
  await loginAs(page, 'WORKER', '/notifications')
  const rows = page.getByRole('list', { name: '알림 목록' }).getByRole('listitem')
  await expect(rows).toHaveCount(2)
  await expect(rows.first()).toContainText('새 알림')
  const target = rows.filter({ hasText: '지연' }).first()
  await target.getByRole('button').click()
  await expect(target).not.toContainText('새 알림')
  await expect.poll(() => seen.filter((s) => /^PATCH \/me\/notifications\/.+\/read 200$/.test(s)).length).toBe(1) // the mark is shown at once, the PATCH answers a moment later
  expect(await seriousA11yViolations(page)).toEqual([])

  await page.locator('#main-content').getByRole('link', { name: '알림 설정' }).click()
  await expect(page.getByText('미구독')).toBeVisible()
  await page.getByRole('button', { name: '알림 받기 켜기' }).click()
  await expect(page.getByText('구독 중')).toBeVisible()
  expect(seen).toContain('GET /me/push-config 200')
  expect(seen.some((s) => /^POST \/me\/push-subscriptions 201$/.test(s))).toBe(true)
  expect((await stubState(page)).subscribeCalls).toHaveLength(1)
  await expect(page.getByRole('list', { name: '구독된 기기' })).toContainText('push.example.test') // host label from the real server
  expect(await seriousA11yViolations(page)).toEqual([])

  await page.getByRole('button', { name: '알림 받기 끄기' }).click()
  await expect(page.getByText('미구독')).toBeVisible()
  expect(seen.some((s) => /^DELETE \/me\/push-subscriptions\/.+ 204$/.test(s))).toBe(true)
  expect((await stubState(page)).unsubscribeCalls).toBe(1)
  await expect(page.getByText('구독된 기기가 없습니다')).toBeVisible()
})

test('real: 알림은 본인 것만 - 다른 사용자(FARM_OWNER)의 알림함은 비어 있고, 남의 알림 읽음 처리는 거절된다', async ({ page, request }) => {
  await installBrowserStub(page)
  const mine = await apiAs(request, 'WORKER', 'GET', '/me/notifications')
  expect(mine.status).toBe(200)
  const items: Array<{ notification_id: string }> = Array.isArray(mine.body) ? mine.body : mine.body.items
  expect(items.length).toBeGreaterThanOrEqual(2)
  const owners = await apiAs(request, 'OWNER', 'GET', '/me/notifications')
  expect(owners.status).toBe(200)
  const theirs: unknown[] = Array.isArray(owners.body) ? owners.body : owners.body.items
  expect(theirs).toHaveLength(0)
  const steal = await apiAs(request, 'OWNER', 'PATCH', `/me/notifications/${items[0].notification_id}/read`)
  expect([403, 404]).toContain(steal.status)
  await loginAs(page, 'OWNER', '/notifications')
  await expect(page.getByRole('list', { name: '알림 목록' }).getByRole('listitem')).toHaveCount(0)
  expect(await seriousA11yViolations(page)).toEqual([])
})
