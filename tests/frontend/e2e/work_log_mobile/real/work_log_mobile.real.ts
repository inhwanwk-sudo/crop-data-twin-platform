// @trace FR-WORK-01 FR-WORK-03 FR-WORK-04
// WO-229 (qa): SCR-WORK-M-01 / SCR-WORK-M-02 against the REAL backend (WO-203/204/209) in a throwaway dev schema - the three scenarios
// WO-223 carried over: online registration, offline save -> reconnect -> DUPLICATE on resend, server conflict -> manager review.
// Supporting evidence, no TC-ID claimed (the TC cases are proven in mock mode, work_log_offline/work_log_conflicts specs). `*.real.ts` is not
// picked up by the default config; run through a driver that creates the dev schema, seeds rows and starts the API (QA-WO-229 section 2).
// Users/ids come from E2E_USERS_JSON (process environment only): {"users": {"WORKER": {"user_id","password"}, "OWNER": {...}}, "ids": {...}}.
import { test, expect, type Page, type APIRequestContext } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'

declare const process: { env: Record<string, string | undefined> }
type Creds = { user_id: string; password: string }
const payload = () => JSON.parse(process.env.E2E_USERS_JSON ?? '{"users":{},"ids":{}}') as { users: Record<string, Creds>; ids: Record<string, string> }
const API = 'http://127.0.0.1:8000/api/v1'

async function loginAs(page: Page, who: string, redirect: string) {
  const c = payload().users[who]
  await page.goto(`/login?redirect=${encodeURIComponent(redirect)}`)
  await page.getByLabel('사용자 ID').fill(c.user_id)
  await page.getByLabel('비밀번호', { exact: true }).fill(c.password)
  await page.getByRole('button', { name: '로그인' }).click()
  await expect(page).not.toHaveURL(/\/login/)
}
async function token(request: APIRequestContext, who: string): Promise<string> {
  const c = payload().users[who]
  const r = await request.post(`${API}/auth/login`, { data: { user_id: c.user_id, password: c.password } })
  expect(r.status()).toBe(200)
  return (await r.json()).access_token
}
/** Server-side truth: the farm's work logs as the OWNER sees them. */
async function serverLogs(request: APIRequestContext): Promise<Array<Record<string, any>>> {
  const t = await token(request, 'OWNER')
  const r = await request.get(`${API}/work-logs?farm_business_id=${payload().ids.farm}`, { headers: { Authorization: `Bearer ${t}` } })
  expect(r.status()).toBe(200)
  const body = await r.json()
  return Array.isArray(body) ? body : (body.items ?? body.data ?? [])
}
async function formReady(page: Page) {
  await expect(page.getByRole('heading', { level: 1, name: '작업일지 입력' })).toBeVisible()
  await expect(page.getByLabel('작업코드')).toBeEnabled()
  await expect(page.getByLabel('작업코드').locator('option')).not.toHaveCount(1)
}
const syncCalls = (page: Page, seen: Array<{ status: number; body: any }>) =>
  page.on('response', async (r) => {
    if (new URL(r.url()).pathname === '/api/v1/work-logs/sync' && r.request().method() === 'POST') {
      try {
        seen.push({ status: r.status(), body: await r.json() })
      } catch {
        seen.push({ status: r.status(), body: null })
      }
    }
  })
const saveButton = (page: Page) => page.getByRole('button', { name: /^(저장|임시저장)$/ })
const status = (page: Page) => page.getByRole('status').filter({ hasText: /저장|전송|검토/ })

test.describe.configure({ mode: 'serial' })

test('real 1: 온라인 등록 - FIELD_WORKER 가 /m/work/new 에서 저장하면 서버에 1건, 금액 키 없음', async ({ page, request }) => {
  const ids = payload().ids
  const seen: Array<{ status: number; body: any }> = []
  syncCalls(page, seen)
  const before = (await serverLogs(request)).length
  await loginAs(page, 'WORKER', '/m/work/new')
  await formReady(page)
  await page.getByLabel('작형').selectOption(ids.cycle)
  await page.getByLabel('작업코드').selectOption(ids.work_code)
  await page.getByLabel('작업 내용(메모)').fill('실연동 온라인 등록')
  const t0 = Date.now()
  await saveButton(page).click()
  await expect(status(page)).toContainText('저장되었습니다')
  // NFR-WORK-01 W2 measurement (scripted, not human time): saving = click -> "저장되었습니다" on the real backend
  test.info().annotations.push({ type: 'nfr-work-01-save-ms', description: String(Date.now() - t0) })
  expect(seen).toHaveLength(1)
  expect(seen[0].status).toBe(200)
  expect(seen[0].body.results[0].status).toBe('SYNCED')
  const after = await serverLogs(request)
  expect(after.length).toBe(before + 1)
  const mine = after.find((l) => l.details === '실연동 온라인 등록')
  expect(mine).toBeTruthy()
  expect(JSON.stringify(mine)).not.toMatch(/unit_price|wage|amount/)
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real 2: 오프라인 저장 -> 재연결 -> 자동 전송 1건, 같은 요청 재전송은 DUPLICATE 이고 서버는 1건', async ({ page, context, request }) => {
  const ids = payload().ids
  const seen: Array<{ status: number; body: any }> = []
  syncCalls(page, seen)
  const before = (await serverLogs(request)).length
  await loginAs(page, 'WORKER', '/m/work/new')
  await formReady(page)
  await page.getByLabel('작형').selectOption(ids.cycle)
  await page.getByLabel('작업코드').selectOption(ids.work_code)
  await page.getByLabel('작업 내용(메모)').fill('실연동 오프라인 입력')
  let sentBody: any = null
  await page.route('**/api/v1/work-logs/sync', async (route, req) => {
    sentBody ??= req.postDataJSON()
    await route.continue()
  })
  await context.setOffline(true)
  await expect(page.getByText('오프라인입니다')).toBeVisible()
  await page.getByRole('button', { name: '임시저장' }).click()
  await expect(status(page)).toContainText('임시 저장되었습니다')
  const t1 = Date.now()
  await context.setOffline(false)
  await expect.poll(async () => (await serverLogs(request)).length, { timeout: 30_000, intervals: [100] }).toBe(before + 1)
  // NFR-WORK-02 W2 measurement: reconnect -> the record is on the server (polling granularity 100 ms + one GET)
  test.info().annotations.push({ type: 'nfr-work-02-reconnect-to-server-ms', description: String(Date.now() - t1) })
  await expect(page.getByRole('region', { name: '최근 기록' })).toContainText('동기화 완료')
  expect(seen.filter((s) => s.body?.results?.[0]?.status === 'SYNCED')).toHaveLength(1)
  expect(sentBody?.items).toHaveLength(1)
  // The same item again (same client_temp_id): DUPLICATE, still one record.
  const t = await token(request, 'WORKER')
  const dup = await request.post(`${API}/work-logs/sync`, { headers: { Authorization: `Bearer ${t}` }, data: sentBody })
  expect(dup.status()).toBe(200)
  const dupBody = await dup.json()
  expect(dupBody.results[0].status).toBe('DUPLICATE')
  expect(dupBody.summary.duplicate).toBe(1)
  expect((await serverLogs(request)).length).toBe(before + 1)
})

test('real 3: 서버와 상충하는 동기화는 CONFLICT - 서버 값 유지, 폰에는 관리자 검토 대기·해결 버튼 없음', async ({ page, request }) => {
  const ids = payload().ids
  await loginAs(page, 'WORKER', '/m/work/new')
  await formReady(page)
  await page.getByLabel('작형').selectOption(ids.cycle)
  await page.getByLabel('작업코드').selectOption(ids.work_code)
  await page.getByLabel('작업 내용(메모)').fill('내 폰의 메모(충돌)')
  const wt = await token(request, 'WORKER')
  await page.route('**/api/v1/work-logs/sync', async (route, req) => {
    // "Meanwhile" the server got the same key (cycle + date + code + client_temp_id) with other content, as from a second device.
    const body = req.postDataJSON()
    const other = { items: body.items.map((i: any) => ({ ...i, details: '서버에 먼저 들어간 메모' })) }
    const pre = await request.post(`${API}/work-logs/sync`, { headers: { Authorization: `Bearer ${wt}` }, data: other })
    expect(pre.status()).toBe(200)
    await route.continue()
  })
  const seen: Array<{ status: number; body: any }> = []
  syncCalls(page, seen)
  const before = (await serverLogs(request)).length
  await saveButton(page).click()
  await expect(status(page)).toContainText('관리자 검토')
  expect(seen.map((s) => s.body?.results?.[0]?.status)).toContain('CONFLICT')
  const logs = await serverLogs(request)
  expect(logs.length).toBe(before + 1) // one record, not two (no last-write-wins duplicate)
  const kept = logs.find((l) => l.details === '서버에 먼저 들어간 메모')
  expect(kept, 'server value kept').toBeTruthy()
  expect(kept!.sync_status).toBe('SYNC_FAILED')
  await page.getByRole('link', { name: '동기화 상태' }).click()
  const card = page.getByRole('list', { name: '동기화 목록' }).getByRole('listitem').filter({ hasText: '관리자 검토 대기' })
  await expect(card).toHaveCount(1)
  await card.getByText('비교 보기').click()
  await expect(card.getByRole('table', { name: '로컬 값과 서버 값 비교' })).toContainText('내 폰의 메모(충돌)')
  await expect(card.getByRole('button', { name: /서버 값 유지|로컬 값 유지|다시 보내기|덮어쓰기/ })).toHaveCount(0)
  expect(await seriousA11yViolations(page)).toEqual([])
})
